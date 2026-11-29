"""Notificações (RF11) e canal de suporte / chat com a equipe (RF13)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from .. import schemas
from ..core.utils import agora
from ..db import get_db
from ..deps import apenas_admin, ip_cliente, usuario_atual
from ..models import (
    MensagemTicket,
    Notificacao,
    Perfil,
    StatusTicket,
    Ticket,
    TipoNotificacao,
    Usuario,
)
from ..services import auditoria
from ..services.notificacoes import notificar
from ..services.serializacao import ticket_saida

router = APIRouter(tags=["Notificações e suporte"])


# ================================================================ notificações
@router.get("/api/notificacoes", summary="Minhas notificações")
def listar_notificacoes(somente_nao_lidas: bool = False, limite: int = Query(50, ge=1, le=200),
                        usuario: Usuario = Depends(usuario_atual), db: Session = Depends(get_db)):
    consulta = select(Notificacao).where(Notificacao.usuario_id == usuario.id)
    if somente_nao_lidas:
        consulta = consulta.where(Notificacao.lida.is_(False))
    nao_lidas = db.scalar(select(func.count(Notificacao.id)).where(
        Notificacao.usuario_id == usuario.id, Notificacao.lida.is_(False)))
    itens = db.scalars(consulta.order_by(Notificacao.criado_em.desc(), Notificacao.id.desc()).limit(limite))
    return {"nao_lidas": nao_lidas, "itens": [schemas.NotificacaoSaida.model_validate(n) for n in itens]}


@router.post("/api/notificacoes/{notificacao_id}/lida", response_model=schemas.Mensagem,
             summary="Marcar notificação como lida")
def marcar_lida(notificacao_id: int, usuario: Usuario = Depends(usuario_atual), db: Session = Depends(get_db)):
    n = db.get(Notificacao, notificacao_id)
    if n is None or n.usuario_id != usuario.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Notificação não encontrada.")
    n.lida = True
    db.commit()
    return {"mensagem": "Notificação marcada como lida."}


@router.post("/api/notificacoes/lidas", response_model=schemas.Mensagem, summary="Marcar todas como lidas")
def marcar_todas(usuario: Usuario = Depends(usuario_atual), db: Session = Depends(get_db)):
    db.execute(update(Notificacao).where(Notificacao.usuario_id == usuario.id, Notificacao.lida.is_(False))
               .values(lida=True))
    db.commit()
    return {"mensagem": "Todas as notificações foram marcadas como lidas."}


@router.post("/api/admin/notificacoes", response_model=schemas.Mensagem,
             summary="Enviar comunicado (novidades da rede) - admin")
def enviar_comunicado(dados: schemas.NotificacaoEnvio, request: Request, admin: Usuario = Depends(apenas_admin),
                      db: Session = Depends(get_db)):
    consulta = select(Usuario).where(Usuario.ativo.is_(True))
    if dados.perfil:
        consulta = consulta.where(Usuario.perfil == dados.perfil)
    destinatarios = list(db.scalars(consulta))
    for u in destinatarios:
        notificar(db, u, TipoNotificacao.REDE, dados.titulo, dados.mensagem, link=dados.link, email=False)
    auditoria.registrar(db, "COMUNICADO_ENVIADO", usuario=admin, entidade="notificacao",
                        detalhes={"titulo": dados.titulo, "perfil": dados.perfil.value if dados.perfil else "TODOS",
                                  "destinatarios": len(destinatarios)}, ip=ip_cliente(request))
    db.commit()
    return {"mensagem": f"Comunicado enviado para {len(destinatarios)} usuário(s)."}


# ================================================================ suporte
def _ticket_ou_404(db: Session, ticket_id: int, usuario: Usuario) -> Ticket:
    t = db.get(Ticket, ticket_id)
    if t is None or (usuario.perfil != Perfil.ADMIN and t.usuario_id != usuario.id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Chamado não encontrado.")
    return t


@router.get("/api/suporte/tickets", response_model=list[schemas.TicketSaida], summary="Chamados de suporte")
def listar_tickets(status_: StatusTicket | None = Query(None, alias="status"), q: str | None = None,
                   usuario: Usuario = Depends(usuario_atual), db: Session = Depends(get_db)):
    consulta = select(Ticket)
    if usuario.perfil != Perfil.ADMIN:
        consulta = consulta.where(Ticket.usuario_id == usuario.id)
    if status_:
        consulta = consulta.where(Ticket.status == status_)
    if q:
        termo = f"%{q.strip().lower()}%"
        consulta = consulta.join(Usuario, Usuario.id == Ticket.usuario_id).where(
            or_(func.lower(Ticket.assunto).like(termo), func.lower(Usuario.nome).like(termo)))
    return [ticket_saida(t, com_mensagens=False) for t in db.scalars(consulta.order_by(Ticket.atualizado_em.desc()))]


@router.post("/api/suporte/tickets", response_model=schemas.TicketSaida, status_code=201, summary="Abrir chamado")
def abrir_ticket(dados: schemas.TicketEntrada, request: Request, usuario: Usuario = Depends(usuario_atual),
                 db: Session = Depends(get_db)):
    if usuario.perfil == Perfil.ADMIN:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Administradores respondem chamados, não os abrem.")
    t = Ticket(usuario_id=usuario.id, assunto=dados.assunto.strip(), categoria=dados.categoria.strip() or "Geral")
    t.mensagens.append(MensagemTicket(autor_id=usuario.id, texto=dados.mensagem.strip()))
    db.add(t)
    db.flush()
    for admin in db.scalars(select(Usuario).where(Usuario.perfil == Perfil.ADMIN, Usuario.ativo.is_(True))):
        notificar(db, admin, TipoNotificacao.SUPORTE, "Novo chamado de suporte",
                  f"#{t.id} - {t.assunto} ({usuario.nome})", link=f"/app/suporte/{t.id}", email=False)
    auditoria.registrar(db, "TICKET_ABERTO", usuario=usuario, entidade="ticket", entidade_id=t.id,
                        ip=ip_cliente(request))
    db.commit()
    db.refresh(t)
    return ticket_saida(t)


@router.get("/api/suporte/tickets/{ticket_id}", response_model=schemas.TicketSaida, summary="Conversa do chamado")
def detalhar_ticket(ticket_id: int, usuario: Usuario = Depends(usuario_atual), db: Session = Depends(get_db)):
    return ticket_saida(_ticket_ou_404(db, ticket_id, usuario))


@router.post("/api/suporte/tickets/{ticket_id}/mensagens", response_model=schemas.TicketSaida,
             summary="Enviar mensagem no chamado")
def responder_ticket(ticket_id: int, dados: schemas.MensagemTicketEntrada, request: Request,
                     usuario: Usuario = Depends(usuario_atual), db: Session = Depends(get_db)):
    t = _ticket_ou_404(db, ticket_id, usuario)
    if t.status == StatusTicket.RESOLVIDO and usuario.perfil != Perfil.ADMIN:
        t.status = StatusTicket.ABERTO  # reabre ao receber nova mensagem do usuário
    t.mensagens.append(MensagemTicket(autor_id=usuario.id, texto=dados.texto.strip()))
    t.atualizado_em = agora()
    if usuario.perfil == Perfil.ADMIN:
        if t.status == StatusTicket.ABERTO:
            t.status = StatusTicket.EM_ATENDIMENTO
        notificar(db, t.usuario, TipoNotificacao.SUPORTE, "Resposta do suporte",
                  f"Seu chamado #{t.id} ({t.assunto}) recebeu uma resposta.", link=f"/app/suporte/{t.id}")
    auditoria.registrar(db, "TICKET_MENSAGEM", usuario=usuario, entidade="ticket", entidade_id=t.id,
                        ip=ip_cliente(request))
    db.commit()
    db.refresh(t)
    return ticket_saida(t)


@router.patch("/api/suporte/tickets/{ticket_id}", response_model=schemas.TicketSaida,
              summary="Alterar status do chamado (admin)")
def atualizar_ticket(ticket_id: int, dados: schemas.AtualizarTicket, request: Request,
                     admin: Usuario = Depends(apenas_admin), db: Session = Depends(get_db)):
    t = _ticket_ou_404(db, ticket_id, admin)
    t.status = dados.status
    t.atualizado_em = agora()
    if dados.status == StatusTicket.RESOLVIDO:
        notificar(db, t.usuario, TipoNotificacao.SUPORTE, "Chamado resolvido",
                  f"Seu chamado #{t.id} foi marcado como resolvido. Responda se precisar de algo mais.",
                  link=f"/app/suporte/{t.id}")
    auditoria.registrar(db, "TICKET_STATUS", usuario=admin, entidade="ticket", entidade_id=t.id,
                        detalhes={"status": dados.status.value}, ip=ip_cliente(request))
    db.commit()
    db.refresh(t)
    return ticket_saida(t)
