"""Conversão de entidades em respostas da API (campos calculados)."""
from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import schemas
from ..core.security import descriptografar
from ..core.utils import mascarar_cpf
from ..models import Agendamento, Avaliacao, Plano, StatusAgendamento, Unidade, Usuario
from .agenda import pode_cancelar


def usuario_detalhe(u: Usuario) -> schemas.UsuarioDetalhe:
    ps = u.perfil_saude
    perfil_saude = None
    if ps:
        perfil_saude = schemas.PerfilSaudeSaida(
            frequencia_uso=ps.frequencia_uso,
            condicoes_cronicas=[c for c in ps.condicoes_cronicas.split(",") if c],
            especialidades_interesse=[c for c in ps.especialidades_interesse.split(",") if c],
            orcamento_mensal=ps.orcamento_mensal,
            prefere_hospitais=ps.prefere_hospitais,
        )
    return schemas.UsuarioDetalhe(
        id=u.id, nome=u.nome, email=u.email, perfil=u.perfil,
        cpf_mascarado=mascarar_cpf(descriptografar(u.cpf_criptografado)),
        telefone=u.telefone, data_nascimento=u.data_nascimento, cidade=u.cidade, uf=u.uf,
        latitude=u.latitude, longitude=u.longitude, ativo=u.ativo, deve_trocar_senha=u.deve_trocar_senha,
        empresa_id=u.empresa_id, empresa_nome=u.empresa.nome_fantasia if u.empresa else None,
        unidade_id=u.unidade_id, unidade_nome=u.unidade.nome if u.unidade else None,
        consentimento_lgpd_em=u.consentimento_lgpd_em, ultimo_login_em=u.ultimo_login_em,
        criado_em=u.criado_em, perfil_saude=perfil_saude,
    )


def estatisticas_avaliacao(db: Session, unidade_ids: list[int]) -> dict[int, tuple[float, int]]:
    if not unidade_ids:
        return {}
    linhas = db.execute(
        select(Avaliacao.unidade_id, func.avg(Avaliacao.nota), func.count(Avaliacao.id))
        .where(Avaliacao.unidade_id.in_(unidade_ids)).group_by(Avaliacao.unidade_id)
    ).all()
    return {uid: (round(float(media), 2), int(total)) for uid, media, total in linhas}


def planos_por_nivel(db: Session) -> dict[int, Plano]:
    """Plano mais barato que dá acesso a cada nível de rede."""
    resultado: dict[int, Plano] = {}
    for plano in db.scalars(select(Plano).where(Plano.ativo.is_(True)).order_by(Plano.preco_mensal)):
        for nivel in range(1, plano.nivel + 1):
            resultado.setdefault(nivel, plano)
    return resultado


def unidade_saida(
    u: Unidade,
    stats: dict[int, tuple[float, int]] | None = None,
    distancia: float | None = None,
    nivel_usuario: int | None = None,
    minimos: dict[int, Plano] | None = None,
) -> schemas.UnidadeSaida:
    media, total = (stats or {}).get(u.id, (None, 0))
    base = schemas.UnidadeSaida.model_validate(u, from_attributes=True)
    return base.model_copy(update={
        "nota_media": media,
        "total_avaliacoes": total,
        "distancia_km": distancia,
        "plano_minimo": minimos[u.nivel_rede].nome if minimos and u.nivel_rede in minimos else None,
        "coberta_pelo_meu_plano": None if nivel_usuario is None else nivel_usuario >= u.nivel_rede,
    })


def agendamento_saida(a: Agendamento) -> schemas.AgendamentoSaida:
    return schemas.AgendamentoSaida(
        id=a.id, data_hora=a.data_hora, status=a.status, observacoes=a.observacoes, criado_em=a.criado_em,
        cancelado_em=a.cancelado_em, concluido_em=a.concluido_em,
        unidade_id=a.unidade_id, unidade_nome=a.unidade.nome, unidade_tipo=a.unidade.tipo,
        unidade_endereco=f"{a.unidade.endereco} - {a.unidade.bairro}, {a.unidade.cidade}/{a.unidade.uf}",
        servico_id=a.servico_id, servico_nome=a.servico.nome, servico_categoria=a.servico.categoria,
        usuario_id=a.usuario_id, usuario_nome=a.usuario.nome,
        pode_cancelar=pode_cancelar(a),
        pode_avaliar=a.status == StatusAgendamento.REALIZADO and a.avaliacao is None,
        avaliado=a.avaliacao is not None,
    )


def avaliacao_saida(a: Avaliacao) -> schemas.AvaliacaoSaida:
    return schemas.AvaliacaoSaida(
        id=a.id, nota=a.nota, comentario=a.comentario, criado_em=a.criado_em, unidade_id=a.unidade_id,
        unidade_nome=a.unidade.nome, usuario_nome=a.usuario.nome.split(" ")[0],
        servico_nome=a.agendamento.servico.nome if a.agendamento else None,
    )


def ticket_saida(t, com_mensagens: bool = True) -> schemas.TicketSaida:
    return schemas.TicketSaida(
        id=t.id, assunto=t.assunto, categoria=t.categoria, status=t.status, criado_em=t.criado_em,
        atualizado_em=t.atualizado_em, usuario_id=t.usuario_id, usuario_nome=t.usuario.nome,
        mensagens=[
            schemas.MensagemTicketSaida(id=m.id, texto=m.texto, criado_em=m.criado_em, autor_nome=m.autor.nome,
                                        autor_perfil=m.autor.perfil)
            for m in t.mensagens
        ] if com_mensagens else [],
    )
