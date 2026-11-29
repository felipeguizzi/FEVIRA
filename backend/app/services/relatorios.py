"""Relatórios gerenciais (Sprint 07) e exportação em CSV, XLSX e PDF."""
from __future__ import annotations

import csv
import io
from datetime import date, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from ..core.utils import agora
from ..models import (
    Agendamento,
    Assinatura,
    Avaliacao,
    Fatura,
    Perfil,
    StatusAgendamento,
    StatusFatura,
    TipoUtilizacao,
    Unidade,
    Usuario,
    Utilizacao,
)

TIPOS = {
    "receita": "Receita (faturas pagas)",
    "inadimplencia": "Inadimplência (faturas vencidas)",
    "assinaturas": "Base de assinaturas",
    "utilizacao": "Utilização da rede credenciada",
    "agendamentos": "Agendamentos",
    "avaliacoes": "Satisfação por unidade",
}
PERMITIDOS = {
    Perfil.ADMIN: set(TIPOS),
    Perfil.EMPRESA: {"utilizacao", "receita", "assinaturas"},
    Perfil.PARCEIRO: {"utilizacao", "agendamentos", "avaliacoes"},
}

ROTULO_STATUS = {
    "PENDENTE_PAGAMENTO": "Aguardando pagamento", "ATIVA": "Ativa", "SUSPENSA": "Suspensa", "CANCELADA": "Cancelada",
    "PENDENTE": "Pendente", "PAGA": "Paga", "VENCIDA": "Vencida", "AGENDADO": "Agendado",
    "REALIZADO": "Realizado", "CANCELADO": "Cancelado", "FALTOU": "Faltou",
}


def _intervalo(inicio: date | None, fim: date | None) -> tuple[datetime, datetime]:
    fim_ = datetime.combine(fim or agora().date(), datetime.min.time()) + timedelta(days=1)
    inicio_ = datetime.combine(inicio, datetime.min.time()) if inicio else fim_ - timedelta(days=90)
    if inicio_ >= fim_:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "A data inicial deve ser anterior à data final.")
    return inicio_, fim_


def _brl(v: float) -> str:
    return f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def gerar(db: Session, tipo: str, usuario: Usuario, inicio: date | None = None, fim: date | None = None,
          unidade_id: int | None = None, plano_id: int | None = None, status_: str | None = None) -> dict:
    if tipo not in TIPOS:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Relatório inexistente.")
    if tipo not in PERMITIDOS.get(usuario.perfil, set()):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Seu perfil não tem acesso a este relatório.")
    if usuario.perfil == Perfil.PARCEIRO:
        unidade_id = usuario.unidade_id
    empresa_id = usuario.empresa_id if usuario.perfil == Perfil.EMPRESA else None
    ini, fim_ = _intervalo(inicio, fim)
    periodo = f"{ini:%d/%m/%Y} a {(fim_ - timedelta(days=1)):%d/%m/%Y}"
    gerador = globals()[f"_rel_{tipo}"]
    dados = gerador(db, ini, fim_, unidade_id=unidade_id, plano_id=plano_id, status_=status_, empresa_id=empresa_id)
    dados.update({"tipo": tipo, "titulo": TIPOS[tipo], "periodo": periodo, "gerado_em": agora(),
                  "gerado_por": usuario.nome})
    return dados


def _rel_receita(db, ini, fim, empresa_id=None, plano_id=None, **_):
    consulta = select(Fatura).where(Fatura.status == StatusFatura.PAGA, Fatura.paga_em >= ini, Fatura.paga_em < fim)
    if empresa_id:
        consulta = consulta.where(Fatura.empresa_id == empresa_id)
    linhas, total, por_tipo = [], 0.0, {}
    for f in db.scalars(consulta.order_by(Fatura.paga_em)):
        planos = sorted({i.plano.nome for i in f.itens})
        if plano_id and plano_id not in {i.plano_id for i in f.itens}:
            continue
        cliente = f.empresa.nome_fantasia if f.empresa else (f.usuario.nome if f.usuario else "-")
        linhas.append({"data": f"{f.paga_em:%d/%m/%Y}", "fatura": f"#{f.id}", "cliente": cliente,
                       "tipo": f.tipo.value.title(), "planos": ", ".join(planos), "valor": _brl(f.valor)})
        total += f.valor
        por_tipo[f.tipo.value.title()] = por_tipo.get(f.tipo.value.title(), 0) + f.valor
    resumo = [("Faturas pagas", str(len(linhas))), ("Receita total", _brl(total)),
              ("Ticket médio", _brl(total / len(linhas)) if linhas else _brl(0))]
    resumo += [(f"Receita - {k}", _brl(v)) for k, v in sorted(por_tipo.items())]
    return {"colunas": [("data", "Pago em"), ("fatura", "Fatura"), ("cliente", "Cliente"), ("tipo", "Tipo"),
                        ("planos", "Plano(s)"), ("valor", "Valor")], "linhas": linhas, "resumo": resumo}


def _rel_inadimplencia(db, ini, fim, **_):
    consulta = select(Fatura).where(Fatura.status == StatusFatura.VENCIDA, Fatura.vencimento >= ini.date(),
                                    Fatura.vencimento < fim.date())
    linhas, total = [], 0.0
    hoje_ = agora().date()
    for f in db.scalars(consulta.order_by(Fatura.vencimento)):
        cliente = f.empresa.nome_fantasia if f.empresa else (f.usuario.nome if f.usuario else "-")
        linhas.append({"vencimento": f"{f.vencimento:%d/%m/%Y}", "fatura": f"#{f.id}", "cliente": cliente,
                       "descricao": f.descricao, "dias": str((hoje_ - f.vencimento).days), "valor": _brl(f.valor)})
        total += f.valor
    return {"colunas": [("vencimento", "Vencimento"), ("fatura", "Fatura"), ("cliente", "Cliente"),
                        ("descricao", "Descrição"), ("dias", "Dias em atraso"), ("valor", "Valor")],
            "linhas": linhas, "resumo": [("Faturas vencidas", str(len(linhas))), ("Valor em aberto", _brl(total))]}


def _rel_assinaturas(db, ini, fim, empresa_id=None, plano_id=None, status_=None, **_):
    consulta = select(Assinatura).where(Assinatura.criado_em < fim)
    if empresa_id:
        consulta = consulta.where(Assinatura.empresa_id == empresa_id)
    if plano_id:
        consulta = consulta.where(Assinatura.plano_id == plano_id)
    if status_:
        consulta = consulta.where(Assinatura.status == status_)
    linhas, contagem = [], {}
    for a in db.scalars(consulta.order_by(Assinatura.criado_em.desc())):
        linhas.append({"beneficiario": a.usuario.nome, "plano": a.plano.nome,
                       "modalidade": f"Corporativa ({a.empresa.nome_fantasia})" if a.empresa else "Individual",
                       "status": ROTULO_STATUS[a.status.value],
                       "inicio": f"{a.inicio_em:%d/%m/%Y}" if a.inicio_em else "-",
                       "renovacao": f"{a.fim_periodo_em:%d/%m/%Y}" if a.fim_periodo_em else "-"})
        contagem[ROTULO_STATUS[a.status.value]] = contagem.get(ROTULO_STATUS[a.status.value], 0) + 1
    resumo = [("Total de assinaturas", str(len(linhas)))] + [(k, str(v)) for k, v in sorted(contagem.items())]
    return {"colunas": [("beneficiario", "Beneficiário"), ("plano", "Plano"), ("modalidade", "Modalidade"),
                        ("status", "Status"), ("inicio", "Início"), ("renovacao", "Próx. renovação")],
            "linhas": linhas, "resumo": resumo}


def _rel_utilizacao(db, ini, fim, empresa_id=None, unidade_id=None, status_=None, **_):
    consulta = select(Utilizacao).where(Utilizacao.data >= ini, Utilizacao.data < fim)
    if unidade_id:
        consulta = consulta.where(Utilizacao.unidade_id == unidade_id)
    if empresa_id:
        consulta = consulta.join(Usuario, Usuario.id == Utilizacao.usuario_id).where(Usuario.empresa_id == empresa_id)
    if status_ and status_ in TipoUtilizacao.__members__:
        consulta = consulta.where(Utilizacao.tipo == status_)
    if empresa_id:
        # LGPD: a empresa vê apenas a quantidade de atendimentos por colaborador, nunca o tipo de
        # serviço, a especialidade ou a unidade (dados de saúde sensíveis).
        por_colaborador: dict[str, list] = {}
        for u in db.scalars(consulta.order_by(Utilizacao.data.desc())):
            registro = por_colaborador.setdefault(u.usuario.nome, [0, u.data])
            registro[0] += 1
        linhas = [{"colaborador": nome, "atendimentos": str(qtd), "ultimo": f"{ultimo:%d/%m/%Y}"}
                  for nome, (qtd, ultimo) in sorted(por_colaborador.items(), key=lambda kv: -kv[1][0])]
        total = sum(qtd for qtd, _ in por_colaborador.values())
        return {"colunas": [("colaborador", "Colaborador"), ("atendimentos", "Atendimentos"),
                            ("ultimo", "Último atendimento")], "linhas": linhas,
                "resumo": [("Atendimentos", str(total)), ("Colaboradores que utilizaram", str(len(linhas)))]}
    linhas, por_tipo, por_unidade = [], {}, {}
    for u in db.scalars(consulta.order_by(Utilizacao.data.desc())):
        linhas.append({"data": f"{u.data:%d/%m/%Y %H:%M}", "beneficiario": u.usuario.nome, "unidade": u.unidade.nome,
                       "tipo": u.tipo.value.replace("_", " ").title(), "descricao": u.descricao})
        por_tipo[u.tipo.value] = por_tipo.get(u.tipo.value, 0) + 1
        por_unidade[u.unidade.nome] = por_unidade.get(u.unidade.nome, 0) + 1
    resumo = [("Atendimentos", str(len(linhas)))]
    resumo += [(t.replace("_", " ").title(), str(n)) for t, n in sorted(por_tipo.items())]
    if por_unidade:
        top = max(por_unidade.items(), key=lambda kv: kv[1])
        resumo.append(("Unidade mais utilizada", f"{top[0]} ({top[1]})"))
    return {"colunas": [("data", "Data"), ("beneficiario", "Beneficiário"), ("unidade", "Unidade"),
                        ("tipo", "Tipo"), ("descricao", "Descrição")], "linhas": linhas, "resumo": resumo}


def _rel_agendamentos(db, ini, fim, unidade_id=None, status_=None, **_):
    consulta = select(Agendamento).where(Agendamento.data_hora >= ini, Agendamento.data_hora < fim)
    if unidade_id:
        consulta = consulta.where(Agendamento.unidade_id == unidade_id)
    if status_ and status_ in StatusAgendamento.__members__:
        consulta = consulta.where(Agendamento.status == status_)
    linhas, contagem = [], {}
    for a in db.scalars(consulta.order_by(Agendamento.data_hora)):
        linhas.append({"data": f"{a.data_hora:%d/%m/%Y %H:%M}", "beneficiario": a.usuario.nome,
                       "unidade": a.unidade.nome, "servico": a.servico.nome,
                       "status": ROTULO_STATUS[a.status.value]})
        contagem[ROTULO_STATUS[a.status.value]] = contagem.get(ROTULO_STATUS[a.status.value], 0) + 1
    finalizados = contagem.get("Realizado", 0) + contagem.get("Faltou", 0)
    resumo = [("Agendamentos", str(len(linhas)))] + [(k, str(v)) for k, v in sorted(contagem.items())]
    if finalizados:
        resumo.append(("Taxa de comparecimento", f"{100 * contagem.get('Realizado', 0) / finalizados:.1f}%"))
    return {"colunas": [("data", "Data/hora"), ("beneficiario", "Beneficiário"), ("unidade", "Unidade"),
                        ("servico", "Serviço"), ("status", "Status")], "linhas": linhas, "resumo": resumo}


def _rel_avaliacoes(db, ini, fim, unidade_id=None, **_):
    consulta = (select(Unidade, func.count(Avaliacao.id), func.avg(Avaliacao.nota),
                       func.sum(case((Avaliacao.nota >= 4, 1), else_=0)))
                .join(Avaliacao, Avaliacao.unidade_id == Unidade.id)
                .where(Avaliacao.criado_em >= ini, Avaliacao.criado_em < fim)
                .group_by(Unidade.id))
    if unidade_id:
        consulta = consulta.where(Unidade.id == unidade_id)
    linhas, total, soma = [], 0, 0.0
    for unidade, qtd, media, positivas in sorted(db.execute(consulta).all(), key=lambda r: -float(r[2])):
        linhas.append({"unidade": unidade.nome, "tipo": unidade.tipo.value.title(), "avaliacoes": str(qtd),
                       "media": f"{float(media):.2f}", "positivas": f"{100 * (positivas or 0) / qtd:.0f}%"})
        total += qtd
        soma += float(media) * qtd
    resumo = [("Avaliações no período", str(total)),
              ("Nota média geral", f"{soma / total:.2f}" if total else "-")]
    return {"colunas": [("unidade", "Unidade"), ("tipo", "Tipo"), ("avaliacoes", "Avaliações"),
                        ("media", "Nota média"), ("positivas", "Notas 4-5")], "linhas": linhas, "resumo": resumo}


# ====================================================================== exportação
def exportar_csv(rel: dict) -> bytes:
    saida = io.StringIO()
    escritor = csv.writer(saida, delimiter=";")
    escritor.writerow([rotulo for _, rotulo in rel["colunas"]])
    for linha in rel["linhas"]:
        escritor.writerow([linha[chave] for chave, _ in rel["colunas"]])
    return ("﻿" + saida.getvalue()).encode("utf-8")  # BOM para abrir corretamente no Excel


def exportar_xlsx(rel: dict) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    wb = Workbook()
    ws = wb.active
    ws.title = rel["tipo"][:31]
    ws.append([f"Fevira - {rel['titulo']}"])
    ws["A1"].font = Font(bold=True, size=14, color="0F766E")
    ws.append([f"Período: {rel['periodo']}  |  Gerado em {rel['gerado_em']:%d/%m/%Y %H:%M} por {rel['gerado_por']}"])
    ws.append([])
    ws.append([rotulo for _, rotulo in rel["colunas"]])
    cabecalho = ws.max_row
    for cel in ws[cabecalho]:
        cel.font = Font(bold=True, color="FFFFFF")
        cel.fill = PatternFill("solid", fgColor="0F766E")
        cel.alignment = Alignment(horizontal="center")
    for linha in rel["linhas"]:
        ws.append([linha[chave] for chave, _ in rel["colunas"]])
    ws.append([])
    for rotulo, valor in rel["resumo"]:
        ws.append([rotulo, valor])
        ws.cell(ws.max_row, 1).font = Font(bold=True)
    for i, (chave, rotulo) in enumerate(rel["colunas"], start=1):
        largura = max([len(rotulo)] + [len(str(linha[chave])) for linha in rel["linhas"]] + [12])
        ws.column_dimensions[ws.cell(cabecalho, i).column_letter].width = min(largura + 2, 60)
    ws.freeze_panes = ws.cell(cabecalho + 1, 1)
    saida = io.BytesIO()
    wb.save(saida)
    return saida.getvalue()


def exportar_pdf(rel: dict) -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.platypus import (
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    saida = io.BytesIO()
    doc = SimpleDocTemplate(saida, pagesize=landscape(A4), leftMargin=1.5 * cm, rightMargin=1.5 * cm,
                            topMargin=1.5 * cm, bottomMargin=1.5 * cm, title=f"Fevira - {rel['titulo']}")
    estilos = getSampleStyleSheet()
    estilos["Title"].textColor = colors.HexColor("#0F766E")
    celula = estilos["BodyText"].clone("celula", fontSize=8, leading=10)
    elementos = [
        Paragraph(f"Fevira — {rel['titulo']}", estilos["Title"]),
        Paragraph(f"Período: {rel['periodo']} · Gerado em {rel['gerado_em']:%d/%m/%Y %H:%M} por {rel['gerado_por']}",
                  estilos["Normal"]),
        Spacer(1, 0.4 * cm),
    ]
    resumo = Table([[Paragraph(f"<b>{r}</b>", celula), Paragraph(str(v), celula)] for r, v in rel["resumo"]],
                   colWidths=[6 * cm, 6 * cm], hAlign="LEFT")
    resumo.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F0FDFA")),
                                ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#99F6E4"))]))
    elementos += [resumo, Spacer(1, 0.5 * cm)]
    if rel["linhas"]:
        dados = [[Paragraph(f"<b>{r}</b>", celula) for _, r in rel["colunas"]]]
        dados += [[Paragraph(str(linha[c]), celula) for c, _ in rel["colunas"]] for linha in rel["linhas"]]
        tabela = Table(dados, repeatRows=1, colWidths=[doc.width / len(rel["colunas"])] * len(rel["colunas"]))
        tabela.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#CCFBF1")),
            ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#CBD5E1")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        elementos.append(tabela)
    else:
        elementos.append(Paragraph("Nenhum registro encontrado para os filtros informados.", estilos["Normal"]))
    doc.build(elementos)
    return saida.getvalue()
