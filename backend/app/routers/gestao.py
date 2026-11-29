"""Dashboard (Sprint 07), relatórios com exportação, logs de auditoria e rotinas administrativas."""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import Response
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from .. import schemas
from ..ai.recomendador import (
    PRECO_CONSULTA_AVULSA,
    PRECO_EXAME_AVULSO,
    PRECO_PRONTO_SOCORRO_AVULSO,
)
from ..core.utils import adicionar_meses, agora
from ..db import get_db
from ..deps import apenas_admin, ip_cliente, usuario_atual
from ..models import (
    Agendamento,
    Assinatura,
    Avaliacao,
    Empresa,
    Fatura,
    InteracaoAssistente,
    LogAuditoria,
    Notificacao,
    Perfil,
    Plano,
    Servico,
    StatusAgendamento,
    StatusAssinatura,
    StatusFatura,
    StatusTicket,
    Ticket,
    Unidade,
    Usuario,
    Utilizacao,
)
from ..services import auditoria, relatorios, rotinas
from ..services.assinaturas import assinatura_vigente, cotas_do_mes, desconto_volume
from ..services.serializacao import agendamento_saida

router = APIRouter(tags=["Gestão"])

MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]


def _ultimos_meses(qtd: int) -> list[datetime]:
    base = agora().replace(day=1, hour=0, minute=0, second=0)
    return [adicionar_meses(base, -i) for i in range(qtd - 1, -1, -1)]


def _rotulo(m: datetime) -> str:
    return f"{MESES[m.month - 1]}/{str(m.year)[2:]}"


def _serie_mensal(registros: list[tuple[datetime, float]], meses: list[datetime]) -> list[float]:
    soma = defaultdict(float)
    for momento, valor in registros:
        soma[(momento.year, momento.month)] += valor
    return [round(soma[(m.year, m.month)], 2) for m in meses]


# ====================================================================== dashboard
@router.get("/api/dashboard", summary="Dashboard do usuário (conteúdo varia por perfil)")
def dashboard(meses: int = Query(6, ge=3, le=12), usuario: Usuario = Depends(usuario_atual),
              db: Session = Depends(get_db)):
    if usuario.perfil == Perfil.ADMIN:
        return _dash_admin(db, meses)
    if usuario.perfil == Perfil.EMPRESA:
        return _dash_empresa(db, usuario, meses)
    if usuario.perfil == Perfil.PARCEIRO:
        return _dash_parceiro(db, usuario)
    return _dash_membro(db, usuario, meses)


def _dash_admin(db: Session, qtd_meses: int) -> dict:
    meses = _ultimos_meses(qtd_meses)
    inicio = meses[0]
    inicio_mes = meses[-1]
    ativas = list(db.scalars(select(Assinatura).where(Assinatura.status == StatusAssinatura.ATIVA)))
    mrr = 0.0
    por_empresa = Counter(a.empresa_id for a in ativas if a.empresa_id)
    for a in ativas:
        desconto = desconto_volume(por_empresa[a.empresa_id]) if a.empresa_id else 0
        mrr += a.plano.preco_mensal * (100 - desconto) / 100

    pagas = db.execute(select(Fatura.paga_em, Fatura.valor).where(
        Fatura.status == StatusFatura.PAGA, Fatura.paga_em >= inicio)).all()
    receita_mes = sum(v for d, v in pagas if d >= inicio_mes)
    ags = db.execute(select(Agendamento.data_hora, Agendamento.status).where(Agendamento.data_hora >= inicio)).all()
    ag_mes = sum(1 for d, _ in ags if inicio_mes <= d < adicionar_meses(inicio_mes, 1))

    faturas_90 = db.execute(select(Fatura.status).where(Fatura.vencimento >= (agora() - timedelta(days=90)).date(),
                                                        Fatura.status != StatusFatura.CANCELADA)).scalars().all()
    inadimplencia = (100 * sum(1 for s in faturas_90 if s == StatusFatura.VENCIDA) / len(faturas_90)) if faturas_90 else 0
    nota = db.scalar(select(func.avg(Avaliacao.nota)))

    por_plano = Counter(a.plano.nome for a in ativas)
    planos = [p.nome for p in db.scalars(select(Plano).order_by(Plano.nivel, Plano.preco_mensal))]

    serie_status = {s: [0] * len(meses) for s in ("REALIZADO", "AGENDADO", "CANCELADO", "FALTOU")}
    indice = {(m.year, m.month): i for i, m in enumerate(meses)}
    for d, s in ags:
        if (d.year, d.month) in indice:
            serie_status[s.value][indice[(d.year, d.month)]] += 1

    uso_por_tipo = Counter(t.value for (t,) in db.execute(
        select(Unidade.tipo).join(Utilizacao, Utilizacao.unidade_id == Unidade.id).where(Utilizacao.data >= inicio)))

    top = db.execute(
        select(Unidade.nome, func.count(Utilizacao.id)).join(Utilizacao, Utilizacao.unidade_id == Unidade.id)
        .where(Utilizacao.data >= inicio).group_by(Unidade.id).order_by(func.count(Utilizacao.id).desc()).limit(5)
    ).all()
    medias = dict(db.execute(select(Unidade.nome, func.avg(Avaliacao.nota))
                             .join(Avaliacao, Avaliacao.unidade_id == Unidade.id).group_by(Unidade.id)).all())

    intencoes = Counter(i for (i,) in db.execute(select(InteracaoAssistente.intencao)
                                                 .where(InteracaoAssistente.criado_em >= inicio)))
    total_ia = sum(intencoes.values())
    resolvidas = total_ia - intencoes.get("nao_entendido", 0)

    return {
        "perfil": "ADMIN",
        "kpis": {
            "beneficiarios_ativos": len(ativas),
            "receita_recorrente_mensal": round(mrr, 2),
            "receita_mes": round(receita_mes, 2),
            "agendamentos_mes": ag_mes,
            "nota_media_rede": round(float(nota), 2) if nota else None,
            "taxa_inadimplencia": round(inadimplencia, 1),
            "tickets_abertos": db.scalar(select(func.count(Ticket.id)).where(
                Ticket.status.in_((StatusTicket.ABERTO, StatusTicket.EM_ATENDIMENTO)))),
            "unidades_ativas": db.scalar(select(func.count(Unidade.id)).where(Unidade.ativo.is_(True))),
            "empresas_clientes": db.scalar(select(func.count(Empresa.id))),
            "interacoes_ia": total_ia,
            "taxa_resolucao_ia": round(100 * resolvidas / total_ia, 1) if total_ia else None,
        },
        "graficos": {
            "meses": [_rotulo(m) for m in meses],
            "receita_mensal": _serie_mensal([(d, v) for d, v in pagas], meses),
            "agendamentos_por_status": serie_status,
            "assinaturas_por_plano": [{"plano": p, "total": por_plano.get(p, 0)} for p in planos],
            "utilizacao_por_tipo_unidade": [{"tipo": t, "total": n} for t, n in uso_por_tipo.most_common()],
            "top_unidades": [{"unidade": n, "atendimentos": q,
                              "nota": round(float(medias[n]), 2) if n in medias else None} for n, q in top],
            "intencoes_ia": [{"intencao": i, "total": n} for i, n in intencoes.most_common(8)],
        },
    }


def _dash_membro(db: Session, usuario: Usuario, qtd_meses: int) -> dict:
    a = assinatura_vigente(db, usuario.id)
    proximos = list(db.scalars(select(Agendamento).where(
        Agendamento.usuario_id == usuario.id, Agendamento.status == StatusAgendamento.AGENDADO,
        Agendamento.data_hora >= agora()).order_by(Agendamento.data_hora).limit(3)))
    pendente = db.scalar(select(Fatura).where(
        Fatura.usuario_id == usuario.id, Fatura.empresa_id.is_(None),
        Fatura.status.in_((StatusFatura.PENDENTE, StatusFatura.VENCIDA))).order_by(Fatura.vencimento))
    meses = _ultimos_meses(qtd_meses)
    usos = list(db.scalars(select(Utilizacao).where(Utilizacao.usuario_id == usuario.id,
                                                    Utilizacao.data >= meses[0])))
    pagos = db.execute(select(Fatura.paga_em, Fatura.valor).where(
        Fatura.usuario_id == usuario.id, Fatura.empresa_id.is_(None), Fatura.status == StatusFatura.PAGA,
        Fatura.paga_em >= meses[0])).all()
    preco = {"CONSULTA": PRECO_CONSULTA_AVULSA, "EXAME": PRECO_EXAME_AVULSO,
             "PRONTO_SOCORRO": PRECO_PRONTO_SOCORRO_AVULSO}
    valor_avulso = sum(preco[u.tipo.value] for u in usos)
    gasto = sum(v for _, v in pagos)
    return {
        "perfil": "MEMBRO",
        "assinatura": {
            "status": a.status.value, "plano": a.plano.nome, "nivel": a.plano.nivel,
            "fim_periodo_em": a.fim_periodo_em, "cancelar_no_fim": a.cancelar_no_fim,
            "empresa": a.empresa.nome_fantasia if a.empresa else None,
        } if a else None,
        "cotas": cotas_do_mes(db, usuario.id, a.plano) if a else [],
        "proximos_agendamentos": [agendamento_saida(x) for x in proximos],
        "fatura_pendente": {"id": pendente.id, "valor": pendente.valor, "vencimento": pendente.vencimento,
                            "status": pendente.status.value, "descricao": pendente.descricao} if pendente else None,
        "notificacoes_nao_lidas": db.scalar(select(func.count(Notificacao.id)).where(
            Notificacao.usuario_id == usuario.id, Notificacao.lida.is_(False))),
        "perfil_saude_preenchido": bool(usuario.perfil_saude and (
            usuario.perfil_saude.condicoes_cronicas or usuario.perfil_saude.especialidades_interesse
            or usuario.perfil_saude.orcamento_mensal)),
        "economia": {"valor_particular_estimado": round(valor_avulso, 2), "valor_pago": round(gasto, 2),
                     "economia": round(valor_avulso - gasto, 2), "atendimentos": len(usos)},
        "graficos": {
            "meses": [_rotulo(m) for m in meses],
            "atendimentos_por_mes": _serie_mensal([(u.data, 1) for u in usos], meses),
            "gasto_por_mes": _serie_mensal(list(pagos), meses),
        },
    }


def _dash_empresa(db: Session, usuario: Usuario, qtd_meses: int) -> dict:
    from .empresas import empresa_saida

    empresa = db.get(Empresa, usuario.empresa_id)
    meses = _ultimos_meses(qtd_meses)
    usos = db.execute(select(Utilizacao.data, Usuario.nome, Utilizacao.tipo)
                      .join(Usuario, Usuario.id == Utilizacao.usuario_id)
                      .where(Usuario.empresa_id == empresa.id, Utilizacao.data >= meses[0])).all()
    status_colab = Counter(a.status.value for a in db.scalars(
        select(Assinatura).where(Assinatura.empresa_id == empresa.id, Assinatura.status != StatusAssinatura.CANCELADA)))
    abertas = db.scalars(select(Fatura).where(Fatura.empresa_id == empresa.id, Fatura.status.in_(
        (StatusFatura.PENDENTE, StatusFatura.VENCIDA))).order_by(Fatura.vencimento)).all()
    pagos = db.execute(select(Fatura.paga_em, Fatura.valor).where(
        Fatura.empresa_id == empresa.id, Fatura.status == StatusFatura.PAGA, Fatura.paga_em >= meses[0])).all()
    return {
        "perfil": "EMPRESA",
        "empresa": empresa_saida(db, empresa),
        "colaboradores_por_status": dict(status_colab),
        "faturas_abertas": [{"id": f.id, "valor": f.valor, "vencimento": f.vencimento, "status": f.status.value,
                             "descricao": f.descricao} for f in abertas],
        "utilizacoes_mes": sum(1 for d, *_ in usos if d >= meses[-1]),
        "top_colaboradores": [{"nome": n, "atendimentos": q} for n, q in Counter(n for _, n, _ in usos).most_common(5)],
        "graficos": {
            "meses": [_rotulo(m) for m in meses],
            "utilizacoes_por_mes": _serie_mensal([(d, 1) for d, *_ in usos], meses),
            "custo_por_mes": _serie_mensal(list(pagos), meses),
            "utilizacao_por_tipo": [{"tipo": t.value, "total": q} for t, q in Counter(t for *_, t in usos).most_common()],
        },
    }


def _dash_parceiro(db: Session, usuario: Usuario) -> dict:
    unidade = usuario.unidade
    if unidade is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Usuário sem unidade vinculada.")
    hoje_ini = agora().replace(hour=0, minute=0, second=0)
    hoje_fim = hoje_ini + timedelta(days=1)
    de_hoje = list(db.scalars(select(Agendamento).where(
        Agendamento.unidade_id == unidade.id, Agendamento.data_hora >= hoje_ini, Agendamento.data_hora < hoje_fim)
        .order_by(Agendamento.data_hora)))
    inicio_mes = hoje_ini.replace(day=1)
    atend_mes = db.scalar(select(func.count(Utilizacao.id)).where(Utilizacao.unidade_id == unidade.id,
                                                                 Utilizacao.data >= inicio_mes))
    finalizados = db.execute(select(Agendamento.status).where(
        Agendamento.unidade_id == unidade.id, Agendamento.data_hora >= hoje_ini - timedelta(days=90),
        Agendamento.status.in_((StatusAgendamento.REALIZADO, StatusAgendamento.FALTOU)))).scalars().all()
    faltas = 100 * sum(1 for s in finalizados if s == StatusAgendamento.FALTOU) / len(finalizados) if finalizados else 0
    nota, qtd = db.execute(select(func.avg(Avaliacao.nota), func.count(Avaliacao.id))
                           .where(Avaliacao.unidade_id == unidade.id)).one()
    dias = [hoje_ini - timedelta(days=i) for i in range(13, -1, -1)]
    usos = Counter(u.date() for (u,) in db.execute(select(Utilizacao.data).where(
        Utilizacao.unidade_id == unidade.id, Utilizacao.data >= dias[0])))
    servicos = Counter(n for (n,) in db.execute(
        select(Servico.nome).join(Agendamento, Agendamento.servico_id == Servico.id)
        .where(Agendamento.unidade_id == unidade.id, Agendamento.data_hora >= hoje_ini - timedelta(days=90))))
    return {
        "perfil": "PARCEIRO",
        "unidade": {"id": unidade.id, "nome": unidade.nome, "tipo": unidade.tipo.value, "nivel_rede": unidade.nivel_rede},
        "kpis": {
            "agendamentos_hoje": len(de_hoje),
            "pendentes_hoje": sum(1 for a in de_hoje if a.status == StatusAgendamento.AGENDADO),
            "atendimentos_mes": atend_mes,
            "nota_media": round(float(nota), 2) if nota else None,
            "total_avaliacoes": qtd,
            "taxa_faltas": round(faltas, 1),
        },
        "agenda_hoje": [agendamento_saida(a) for a in de_hoje],
        "graficos": {
            "dias": [f"{d:%d/%m}" for d in dias],
            "atendimentos_por_dia": [usos.get(d.date(), 0) for d in dias],
            "servicos_mais_procurados": [{"servico": s, "total": q} for s, q in servicos.most_common(6)],
        },
    }


# ====================================================================== relatórios
@router.get("/api/relatorios", summary="Relatórios disponíveis para o meu perfil")
def relatorios_disponiveis(usuario: Usuario = Depends(usuario_atual)):
    permitidos = relatorios.PERMITIDOS.get(usuario.perfil, set())
    return [{"tipo": t, "titulo": titulo} for t, titulo in relatorios.TIPOS.items() if t in permitidos]


@router.get("/api/relatorios/{tipo}", summary="Gerar relatório (JSON, CSV, XLSX ou PDF)")
def gerar_relatorio(
    tipo: str,
    request: Request,
    inicio: date | None = None,
    fim: date | None = None,
    unidade_id: int | None = None,
    plano_id: int | None = None,
    status_: str | None = Query(None, alias="status"),
    formato: str = Query("json", pattern="^(json|csv|xlsx|pdf)$"),
    usuario: Usuario = Depends(usuario_atual),
    db: Session = Depends(get_db),
):
    rel = relatorios.gerar(db, tipo, usuario, inicio, fim, unidade_id, plano_id, status_)
    if formato != "json":
        auditoria.registrar(db, "RELATORIO_EXPORTADO", usuario=usuario, entidade="relatorio",
                            detalhes={"tipo": tipo, "formato": formato, "linhas": len(rel["linhas"])},
                            ip=ip_cliente(request))
        db.commit()
    nome = f"fevira-{tipo}-{agora():%Y%m%d-%H%M}"
    if formato == "csv":
        return Response(relatorios.exportar_csv(rel), media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": f'attachment; filename="{nome}.csv"'})
    if formato == "xlsx":
        return Response(relatorios.exportar_xlsx(rel),
                        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        headers={"Content-Disposition": f'attachment; filename="{nome}.xlsx"'})
    if formato == "pdf":
        return Response(relatorios.exportar_pdf(rel), media_type="application/pdf",
                        headers={"Content-Disposition": f'attachment; filename="{nome}.pdf"'})
    return {**rel, "colunas": [{"chave": c, "rotulo": r} for c, r in rel["colunas"]],
            "resumo": [{"rotulo": r, "valor": v} for r, v in rel["resumo"]]}


# ====================================================================== logs e rotinas
@router.get("/api/admin/logs", response_model=schemas.PaginaLogs, summary="Logs de auditoria (admin)")
def logs(
    q: str | None = Query(None, description="Ação, entidade ou nome do usuário"),
    acao: str | None = None,
    usuario_id: int | None = None,
    inicio: date | None = None,
    fim: date | None = None,
    pagina: int = Query(1, ge=1),
    por_pagina: int = Query(30, ge=1, le=200),
    _: Usuario = Depends(apenas_admin),
    db: Session = Depends(get_db),
):
    consulta = select(LogAuditoria).outerjoin(Usuario, Usuario.id == LogAuditoria.usuario_id)
    if q:
        termo = f"%{q.strip().lower()}%"
        consulta = consulta.where(or_(func.lower(LogAuditoria.acao).like(termo),
                                      func.lower(LogAuditoria.entidade).like(termo),
                                      func.lower(Usuario.nome).like(termo)))
    if acao:
        consulta = consulta.where(LogAuditoria.acao == acao)
    if usuario_id:
        consulta = consulta.where(LogAuditoria.usuario_id == usuario_id)
    if inicio:
        consulta = consulta.where(LogAuditoria.criado_em >= datetime.combine(inicio, datetime.min.time()))
    if fim:
        consulta = consulta.where(LogAuditoria.criado_em < datetime.combine(fim + timedelta(days=1),
                                                                           datetime.min.time()))
    total = db.scalar(select(func.count()).select_from(consulta.subquery()))
    itens = db.scalars(consulta.order_by(LogAuditoria.id.desc()).offset((pagina - 1) * por_pagina).limit(por_pagina))
    return {"total": total, "itens": [
        schemas.LogSaida(id=log.id, usuario_id=log.usuario_id, usuario_nome=log.usuario.nome if log.usuario else None,
                         acao=log.acao, entidade=log.entidade, entidade_id=log.entidade_id, detalhes=log.detalhes,
                         ip=log.ip, criado_em=log.criado_em) for log in itens]}


@router.get("/api/admin/logs/acoes", response_model=list[str], summary="Tipos de ação registrados (admin)")
def acoes_log(_: Usuario = Depends(apenas_admin), db: Session = Depends(get_db)):
    return list(db.scalars(select(LogAuditoria.acao).distinct().order_by(LogAuditoria.acao)))


@router.post("/api/admin/rotinas/executar", summary="Executar rotinas automáticas agora (admin)")
def executar_rotinas(request: Request, admin: Usuario = Depends(apenas_admin), db: Session = Depends(get_db)):
    resultado = rotinas.executar_todas(db)
    auditoria.registrar(db, "ROTINAS_MANUAIS", usuario=admin, detalhes=resultado, ip=ip_cliente(request))
    db.commit()
    return resultado
