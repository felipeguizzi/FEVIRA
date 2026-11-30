"""Assistente virtual do Fevira (componente de IA - processamento de linguagem natural).

Pipeline:
  1. Pré-processamento (minúsculas, remoção de acentos e pontuação).
  2. Classificação de intenção com TF-IDF de n-gramas de caracteres (tolerante a erros de digitação)
     + Regressão Logística multiclasse treinada com frases de exemplo em português.
  3. Extração de entidades simples (especialidade, tipo de unidade, nome de plano).
  4. Geração de resposta contextual consultando os dados reais do usuário no banco
     (plano, cotas, agendamentos, faturas, rede próxima e recomendações).
Se a confiança da classificação for baixa, o assistente pede reformulação e oferece o suporte humano.
"""
from __future__ import annotations

import re
from functools import lru_cache

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.utils import agora, distancia_km
from ..models import (
    Agendamento,
    Fatura,
    Plano,
    Servico,
    StatusAgendamento,
    StatusAssinatura,
    StatusFatura,
    Unidade,
    Usuario,
)
from ..services.assinaturas import assinatura_vigente, cotas_do_mes
from .recomendador import normalizar, recomendar_planos, recomendar_unidades

LIMIAR_CONFIANCA = 0.30

EXEMPLOS: dict[str, list[str]] = {
    "saudacao": ["oi", "ola", "bom dia", "boa tarde", "boa noite", "e ai", "tudo bem", "opa", "oi tudo bem",
                 "olá assistente", "hey"],
    "agradecimento": ["obrigado", "obrigada", "valeu", "muito obrigado", "agradeço", "show obrigado",
                      "perfeito obrigado", "ajudou muito", "obg", "vlw", "brigado"],
    "meu_plano": ["qual é o meu plano", "qual plano eu tenho", "meu plano esta ativo", "status da minha assinatura",
                  "minha assinatura", "quando vence meu plano", "até quando vai meu plano", "meu plano",
                  "plano atual", "minha assinatura esta ativa", "quando renova"],
    "cotas": ["quantas consultas ainda posso fazer", "limite de consultas", "quantos exames tenho",
              "quantas consultas me restam", "uso do mes", "quanto ja usei", "saldo de consultas",
              "cota de exames", "limite do plano", "quantas consultas tenho direito"],
    "proximo_agendamento": ["quando é minha próxima consulta", "tenho consulta marcada", "meus agendamentos",
                            "proximo exame", "qual meu proximo agendamento", "tenho algo agendado",
                            "que horas e minha consulta", "minhas consultas marcadas"],
    "como_agendar": ["como agendo uma consulta", "quero marcar consulta", "marcar exame", "agendar consulta",
                     "como faço para agendar", "quero agendar um exame", "preciso marcar um medico",
                     "marcar horario", "agendamento"],
    "cancelar_agendamento": ["como cancelo uma consulta", "cancelar agendamento", "desmarcar consulta",
                             "quero desmarcar o exame", "posso cancelar", "remarcar consulta",
                             "cancelar exame marcado"],
    "unidades_proximas": ["hospitais perto de mim", "clinicas proximas", "onde tem cardiologista",
                          "laboratorio perto", "quero um dermatologista", "rede credenciada perto",
                          "onde posso ser atendido", "unidades da rede", "hospital mais proximo",
                          "preciso de um ortopedista", "onde faço exame de sangue", "pediatra perto"],
    "recomendacao": ["qual plano é melhor para mim", "me recomende um plano", "qual plano devo escolher",
                     "recomendação", "qual a melhor opção pra mim", "me indique uma clinica",
                     "sugira uma unidade", "o que voce recomenda", "qual unidade combina comigo"],
    "comparar_planos": ["quais planos existem", "diferença entre os planos", "comparar planos",
                        "preço dos planos", "quanto custa o premium", "planos disponiveis",
                        "o que o plano basico cobre", "valores dos planos", "tabela de planos"],
    "upgrade": ["quero mudar de plano", "fazer upgrade", "trocar de plano", "mudar para o premium",
                "fazer downgrade", "como mudo meu plano", "quero um plano melhor", "diminuir meu plano"],
    "carteirinha": ["onde esta minha carteirinha", "carteirinha digital", "como uso a carteirinha",
                    "qr code", "numero da carteirinha", "mostrar carteirinha", "minha carteira do plano"],
    "fatura": ["minha fatura", "boleto", "como pago", "pagamento", "segunda via", "tenho conta em aberto",
               "valor da mensalidade", "pagar com pix", "pagar com cartao", "faturas atrasadas",
               "cobrança"],
    "pronto_socorro": ["tem pronto socorro", "emergencia", "urgencia", "pronto atendimento",
                       "preciso de atendimento urgente", "plano cobre emergencia", "pronto-socorro 24h"],
    "carencia": ["tem carencia", "carência", "quanto tempo para usar", "posso usar hoje",
                 "quando posso começar a usar", "prazo de carencia"],
    "avaliacao": ["como avalio", "avaliar atendimento", "dar nota para clinica", "fazer avaliação",
                  "reclamar do atendimento", "avaliar hospital"],
    "privacidade": ["meus dados estão seguros", "lgpd", "privacidade", "excluir meus dados",
                    "baixar meus dados", "como vocês usam meus dados", "apagar minha conta",
                    "proteção de dados"],
    "empresa": ["plano para empresa", "plano corporativo", "contratar para funcionarios",
                "minha empresa pode contratar", "beneficio para colaboradores", "plano pme",
                "desconto empresa"],
    "suporte": ["falar com atendente", "suporte", "quero falar com uma pessoa", "atendimento humano",
                "abrir chamado", "reclamação", "preciso de ajuda de um humano", "contato", "telefone de contato"],
    "cancelar_plano": ["cancelar meu plano", "quero cancelar a assinatura", "encerrar plano",
                       "cancelar assinatura", "como cancelo o plano"],
}

ESPECIALIDADES_CHAVE = {
    "cardiolog": "Cardiologia", "dermatolog": "Dermatologia", "ortoped": "Ortopedia", "pediatr": "Pediatria",
    "ginecolog": "Ginecologia e Obstetrícia", "obstetr": "Ginecologia e Obstetrícia",
    "oftalmolog": "Oftalmologia", "psiquiatr": "Psiquiatria", "psicolog": "Psicologia",
    "neurolog": "Neurologia", "endocrin": "Endocrinologia", "clinico geral": "Clínica Geral",
    "clinica geral": "Clínica Geral", "sangue": "Exames laboratoriais", "laboratori": "Exames laboratoriais",
    "raio": "Raio-X", "ultrassom": "Ultrassonografia", "ressonancia": "Ressonância Magnética",
    "tomografia": "Tomografia", "nutri": "Nutrição", "pneumolog": "Pneumologia", "urolog": "Urologia",
    "otorrino": "Otorrinolaringologia", "eletrocardiograma": "Eletrocardiograma",
}

SUGESTOES_PADRAO = ["Qual é o meu plano?", "Quantas consultas ainda posso fazer?", "Hospitais perto de mim",
                    "Qual plano é melhor para mim?"]


def _preprocessar(texto: str) -> str:
    return re.sub(r"[^a-z0-9 ]", " ", normalizar(texto))


@lru_cache(maxsize=1)
def modelo() -> Pipeline:
    """Treina (uma única vez por processo) o classificador de intenções."""
    frases, rotulos = [], []
    for intencao, exemplos in EXEMPLOS.items():
        for exemplo in exemplos:
            frases.append(_preprocessar(exemplo))
            rotulos.append(intencao)
    pipeline = Pipeline([
        ("tfidf", TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True)),
        ("clf", LogisticRegression(C=12, max_iter=2000)),
    ])
    pipeline.fit(frases, rotulos)
    return pipeline


def classificar(texto: str) -> tuple[str, float]:
    pipeline = modelo()
    probabilidades = pipeline.predict_proba([_preprocessar(texto)])[0]
    indice = int(probabilidades.argmax())
    return str(pipeline.classes_[indice]), float(probabilidades[indice])


def _especialidade(texto: str) -> str | None:
    t = normalizar(texto)
    for chave, nome in ESPECIALIDADES_CHAVE.items():
        if chave in t:
            return nome
    return None


def _brl(v: float) -> str:
    return f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


# ---------------------------------------------------------------------- respostas
def responder(db: Session, usuario: Usuario, mensagem: str) -> dict:
    intencao, confianca = classificar(mensagem)
    especialidade = _especialidade(mensagem)
    if especialidade and intencao not in ("como_agendar", "cancelar_agendamento"):
        intencao, confianca = "unidades_proximas", max(confianca, 0.6)
    if confianca < LIMIAR_CONFIANCA:
        return {
            "resposta": "Desculpe, não entendi bem sua pergunta. Você pode reformular? Também posso te ajudar "
                        "com plano, consultas, rede credenciada, faturas e carteirinha. Se preferir, abra um "
                        "chamado com nossa equipe de suporte.",
            "intencao": "nao_entendido", "confianca": round(confianca, 3), "sugestoes": SUGESTOES_PADRAO,
            "acoes": [{"rotulo": "Abrir chamado no suporte", "link": "/app/suporte"}],
        }
    manipulador = _MANIPULADORES.get(intencao, _resposta_generica)
    resposta = manipulador(db, usuario, mensagem, especialidade)
    resposta.setdefault("sugestoes", [])
    resposta.setdefault("acoes", [])
    resposta["intencao"] = intencao
    resposta["confianca"] = round(confianca, 3)
    return resposta


def _assinatura_texto(db: Session, usuario: Usuario):
    a = assinatura_vigente(db, usuario.id)
    return a, (a.plano if a else None)


def _saudacao(db, usuario, *_):
    primeiro = usuario.nome.split(" ")[0]
    return {"resposta": f"Olá, {primeiro}! Sou a assistente virtual do Fevira. Posso consultar seu plano, "
                        "suas consultas, a rede credenciada, faturas e recomendar o que combina com você. "
                        "Como posso ajudar?", "sugestoes": SUGESTOES_PADRAO}


def _agradecimento(*_):
    return {"resposta": "Por nada! Se precisar de mais alguma coisa, é só chamar. Cuide-se! 💚",
            "sugestoes": ["Meus agendamentos", "Minha fatura"]}


def _meu_plano(db, usuario, *_):
    a, plano = _assinatura_texto(db, usuario)
    if a is None:
        return {"resposta": "Você ainda não possui um plano. Posso te recomendar o mais adequado ao seu perfil.",
                "sugestoes": ["Qual plano é melhor para mim?", "Comparar planos"],
                "acoes": [{"rotulo": "Ver planos", "link": "/app/planos"}]}
    if a.status == StatusAssinatura.PENDENTE_PAGAMENTO:
        texto = f"Sua adesão ao plano {plano.nome} aguarda o pagamento da primeira fatura para ser ativada."
        return {"resposta": texto, "acoes": [{"rotulo": "Ver faturas", "link": "/app/faturas"}]}
    if a.status == StatusAssinatura.SUSPENSA:
        return {"resposta": f"Seu plano {plano.nome} está suspenso por falta de pagamento. Regularize a fatura "
                            "em aberto para reativar a carteirinha.",
                "acoes": [{"rotulo": "Regularizar fatura", "link": "/app/faturas"}]}
    texto = (f"Você tem o plano {plano.nome} (nível {plano.nivel}), ativo até "
             f"{a.fim_periodo_em:%d/%m/%Y}, com renovação automática.")
    if a.cancelar_no_fim:
        texto = f"Seu plano {plano.nome} está ativo até {a.fim_periodo_em:%d/%m/%Y} e será encerrado nessa data."
    if a.proximo_plano:
        texto += f" A mudança para o plano {a.proximo_plano.nome} será aplicada na renovação."
    if a.empresa:
        texto += f" O plano é oferecido pela empresa {a.empresa.nome_fantasia}."
    return {"resposta": texto, "sugestoes": ["Quantas consultas ainda posso fazer?", "Mostrar carteirinha"],
            "acoes": [{"rotulo": "Ver carteirinha", "link": "/app/carteirinha"}]}


def _cotas(db, usuario, *_):
    a, plano = _assinatura_texto(db, usuario)
    if a is None or a.status != StatusAssinatura.ATIVA:
        return _meu_plano(db, usuario)
    partes = []
    for cota in cotas_do_mes(db, usuario.id, plano):
        nome = "consultas" if cota["categoria"].value == "CONSULTA" else "exames"
        if cota["limite"] is None:
            partes.append(f"{nome}: ilimitadas ({cota['usados']} usadas)")
        else:
            partes.append(f"{nome}: {cota['restantes']} de {cota['limite']} disponíveis")
    return {"resposta": f"Neste mês, no plano {plano.nome}: " + "; ".join(partes) + ".",
            "sugestoes": ["Como agendo uma consulta?", "Fazer upgrade"],
            "acoes": [{"rotulo": "Agendar agora", "link": "/app/rede"}]}


def _proximo_agendamento(db, usuario, *_):
    proximos = list(db.scalars(select(Agendamento).where(
        Agendamento.usuario_id == usuario.id, Agendamento.status == StatusAgendamento.AGENDADO,
        Agendamento.data_hora >= agora()).order_by(Agendamento.data_hora).limit(3)))
    if not proximos:
        return {"resposta": "Você não tem agendamentos futuros. Quer marcar uma consulta ou exame?",
                "acoes": [{"rotulo": "Buscar unidades", "link": "/app/rede"}]}
    linhas = [f"• {ag.servico.nome} em {ag.unidade.nome}, {ag.data_hora:%d/%m/%Y às %H:%M}" for ag in proximos]
    return {"resposta": "Seus próximos agendamentos:\n" + "\n".join(linhas),
            "acoes": [{"rotulo": "Ver agendamentos", "link": "/app/agendamentos"}]}


def _como_agendar(db, usuario, mensagem, especialidade):
    texto = ("Para agendar: 1) acesse Rede credenciada; 2) escolha a unidade (você pode filtrar por especialidade "
             "e distância); 3) selecione o serviço, o dia e um horário disponível; 4) confirme. "
             "Os agendamentos são feitos com no mínimo 1 hora e no máximo 60 dias de antecedência.")
    link = "/app/rede" + (f"?servico={especialidade}" if especialidade else "")
    return {"resposta": texto, "acoes": [{"rotulo": "Ir para a rede credenciada", "link": link}],
            "sugestoes": ["Quantas consultas ainda posso fazer?"]}


def _cancelar_agendamento(*_):
    return {"resposta": "Você pode cancelar em Meus agendamentos, com pelo menos 2 horas de antecedência. "
                        "Ao cancelar dentro do prazo, a cota do mês é devolvida. Faltas sem cancelamento "
                        "consomem a cota.", "acoes": [{"rotulo": "Meus agendamentos", "link": "/app/agendamentos"}]}


def _unidades(db, usuario, mensagem, especialidade):
    a, plano = _assinatura_texto(db, usuario)
    nivel = plano.nivel if plano and a.status == StatusAssinatura.ATIVA else 3
    consulta = select(Unidade).where(Unidade.ativo.is_(True), Unidade.nivel_rede <= nivel)
    if especialidade:
        consulta = consulta.join(Unidade.servicos).where(Servico.nome == especialidade)
    texto_norm = normalizar(mensagem)
    if "hospital" in texto_norm:
        consulta = consulta.where(Unidade.tipo == "HOSPITAL")
    elif "laborat" in texto_norm:
        consulta = consulta.where(Unidade.tipo == "LABORATORIO")
    unidades = list(db.scalars(consulta))
    if usuario.latitude is not None and usuario.longitude is not None:
        unidades.sort(key=lambda u: distancia_km(usuario.latitude, usuario.longitude, u.latitude, u.longitude))
    if not unidades:
        alvo = f" com {especialidade}" if especialidade else ""
        return {"resposta": f"Não encontrei unidades{alvo} cobertas pelo seu plano. Um upgrade pode ampliar "
                            "sua rede.", "acoes": [{"rotulo": "Ver planos", "link": "/app/planos"}]}
    linhas = []
    for u in unidades[:3]:
        dist = ""
        if usuario.latitude is not None and usuario.longitude is not None:
            dist = f" – {distancia_km(usuario.latitude, usuario.longitude, u.latitude, u.longitude):.1f} km"
        linhas.append(f"• {u.nome} ({u.bairro}){dist}")
    cabecalho = f"Unidades{(' com ' + especialidade) if especialidade else ''} cobertas pelo seu plano"
    cabecalho += " mais próximas de você:" if usuario.latitude is not None else ":"
    link = "/app/rede" + (f"?servico={especialidade}" if especialidade else "")
    return {"resposta": cabecalho + "\n" + "\n".join(linhas),
            "acoes": [{"rotulo": "Ver no mapa e agendar", "link": link}]}


def _recomendacao(db, usuario, mensagem, *_):
    texto_norm = normalizar(mensagem)
    _a, plano = _assinatura_texto(db, usuario)
    if any(p in texto_norm for p in ("clinica", "unidade", "hospital", "laboratorio")) and plano:
        rec = recomendar_unidades(db, usuario, limite=3)
        if rec["itens"]:
            linhas = [f"• {i['unidade'].nome} – {i['motivos'][0]}" for i in rec["itens"]]
            return {"resposta": "Com base no seu perfil, histórico e avaliações da rede, recomendo:\n"
                                + "\n".join(linhas),
                    "acoes": [{"rotulo": "Ver recomendações completas", "link": "/app/recomendacoes"}]}
    rec = recomendar_planos(db, usuario)
    melhor = rec["recomendacoes"][0]
    uso = rec["uso_estimado"]
    texto = (f"Estimei que você usa cerca de {uso['consultas_mes']} consultas e {uso['exames_mes']} exames por mês. "
             f"O plano mais adequado é o {melhor['plano'].nome} ({_brl(melhor['plano'].preco_mensal)}/mês), "
             f"com aderência de {melhor['pontuacao']:.0f}/100: {melhor['motivos'][0]}")
    if plano and melhor["plano"].id == plano.id:
        texto += " Você já está no plano ideal para o seu perfil. 👍"
    return {"resposta": texto, "acoes": [{"rotulo": "Ver análise completa", "link": "/app/recomendacoes"}],
            "sugestoes": ["Comparar planos", "Atualizar meu perfil de saúde"]}


def _comparar(db, *_):
    planos = list(db.scalars(select(Plano).where(Plano.ativo.is_(True)).order_by(Plano.nivel, Plano.preco_mensal)))
    linhas = []
    for p in planos:
        cons = "consultas ilimitadas" if p.limite_consultas_mes is None else f"{p.limite_consultas_mes} consultas/mês"
        exa = "exames ilimitados" if p.limite_exames_mes is None else f"{p.limite_exames_mes} exames/mês"
        ps = ", pronto-socorro" if p.inclui_pronto_socorro else ""
        linhas.append(f"• {p.nome}: {_brl(p.preco_mensal)}/mês – {cons}, {exa}{ps}")
    return {"resposta": "Nossos planos (sem carência e sem fidelidade):\n" + "\n".join(linhas),
            "acoes": [{"rotulo": "Comparar em detalhes", "link": "/app/planos"}],
            "sugestoes": ["Qual plano é melhor para mim?"]}


def _upgrade(db, usuario, *_):
    if usuario.empresa_id:
        return {"resposta": "Seu plano é administrado pela sua empresa. Para mudanças, fale com o RH."}
    return {"resposta": "Na tela Planos você pode mudar quando quiser: o upgrade é imediato (você paga só a "
                        "diferença proporcional aos dias restantes) e o downgrade vale a partir da próxima "
                        "renovação, sem multa.", "acoes": [{"rotulo": "Mudar de plano", "link": "/app/planos"}]}


def _carteirinha(db, usuario, *_):
    a, _ = _assinatura_texto(db, usuario)
    complemento = "" if a and a.status == StatusAssinatura.ATIVA else \
        " Ela fica válida assim que seu plano estiver ativo."
    return {"resposta": "Sua carteirinha digital fica no menu Carteirinha. Na recepção, apresente o QR Code "
                        "(ele se renova a cada 10 minutos por segurança) ou informe o número da carteirinha."
                        + complemento, "acoes": [{"rotulo": "Abrir carteirinha", "link": "/app/carteirinha"}]}


def _fatura(db, usuario, *_):
    abertas = list(db.scalars(select(Fatura).where(
        Fatura.usuario_id == usuario.id, Fatura.status.in_((StatusFatura.PENDENTE, StatusFatura.VENCIDA)))
        .order_by(Fatura.vencimento)))
    if not abertas:
        return {"resposta": "Você não tem faturas em aberto. Os pagamentos podem ser feitos por cartão de crédito "
                            "(com renovação automática) ou PIX.",
                "acoes": [{"rotulo": "Histórico de faturas", "link": "/app/faturas"}]}
    f = abertas[0]
    situacao = "vencida" if f.status == StatusFatura.VENCIDA else "em aberto"
    return {"resposta": f"Você tem {len(abertas)} fatura(s) em aberto. A próxima: {f.descricao}, "
                        f"{_brl(f.valor)}, {situacao}, vencimento {f.vencimento:%d/%m/%Y}. "
                        "Você pode pagar com cartão ou PIX.",
            "acoes": [{"rotulo": "Pagar agora", "link": f"/app/pagamento/{f.id}"}]}


def _pronto_socorro(db, usuario, *_):
    _a, plano = _assinatura_texto(db, usuario)
    if plano and plano.inclui_pronto_socorro:
        texto = (f"Sim! O seu plano {plano.nome} inclui pronto-socorro nos hospitais da rede com atendimento 24h. "
                 "Basta apresentar a carteirinha na recepção.")
    elif plano:
        texto = (f"O plano {plano.nome} não inclui pronto-socorro. Os planos Intermediário e Premium incluem. "
                 "Em caso de emergência com risco de vida, ligue 192 (SAMU).")
    else:
        texto = "Os planos Intermediário e Premium incluem pronto-socorro. Em emergências, ligue 192 (SAMU)."
    return {"resposta": texto, "acoes": [{"rotulo": "Hospitais 24h", "link": "/app/rede?tipo=HOSPITAL"}]}


def _carencia(*_):
    return {"resposta": "O Fevira não tem carência: assim que a primeira fatura é paga, o plano é ativado e "
                        "você já pode agendar consultas e exames dentro dos limites mensais do seu plano."}


def _avaliacao(*_):
    return {"resposta": "Depois que um atendimento é realizado, ele aparece em Meus agendamentos com o botão "
                        "Avaliar (nota de 1 a 5 e comentário). As avaliações ajudam outros beneficiários e "
                        "melhoram as recomendações da IA.",
            "acoes": [{"rotulo": "Meus agendamentos", "link": "/app/agendamentos"}]}


def _privacidade(*_):
    return {"resposta": "Seguimos a LGPD: dados sensíveis como o CPF são criptografados, senhas são protegidas com "
                        "hash e todas as operações ficam registradas em log de auditoria. Em Meu perfil você pode "
                        "baixar todos os seus dados ou solicitar a exclusão da conta.",
            "acoes": [{"rotulo": "Meu perfil", "link": "/app/perfil"}]}


def _empresa(*_):
    return {"resposta": "Empresas podem contratar o Fevira como benefício: o gestor cadastra os colaboradores, "
                        "recebe uma fatura única e tem desconto por volume (10% a partir de 10 colaboradores e "
                        "15% a partir de 50). Basta criar uma conta do tipo Empresa.",
            "acoes": [{"rotulo": "Cadastro de empresa", "link": "/cadastro?tipo=empresa"}]}


def _suporte(*_):
    return {"resposta": "Claro! Abra um chamado no Suporte e nossa equipe responde por lá. Você acompanha as "
                        "respostas e recebe notificação a cada atualização.",
            "acoes": [{"rotulo": "Abrir chamado", "link": "/app/suporte"}]}


def _cancelar_plano(db, usuario, *_):
    if usuario.empresa_id:
        return {"resposta": "Seu plano é administrado pela sua empresa. Para cancelar, fale com o RH."}
    return {"resposta": "Você pode cancelar a qualquer momento em Planos, sem multa. O plano continua válido "
                        "até o fim do período já pago e você pode desfazer o cancelamento até lá.",
            "acoes": [{"rotulo": "Gerenciar plano", "link": "/app/planos"}]}


def _resposta_generica(*_):
    return {"resposta": "Posso ajudar com plano, consultas, rede credenciada, faturas e carteirinha.",
            "sugestoes": SUGESTOES_PADRAO}


_MANIPULADORES = {
    "saudacao": _saudacao, "agradecimento": _agradecimento, "meu_plano": _meu_plano, "cotas": _cotas,
    "proximo_agendamento": _proximo_agendamento, "como_agendar": _como_agendar,
    "cancelar_agendamento": _cancelar_agendamento, "unidades_proximas": _unidades,
    "recomendacao": _recomendacao, "comparar_planos": _comparar, "upgrade": _upgrade,
    "carteirinha": _carteirinha, "fatura": _fatura, "pronto_socorro": _pronto_socorro,
    "carencia": _carencia, "avaliacao": _avaliacao, "privacidade": _privacidade, "empresa": _empresa,
    "suporte": _suporte, "cancelar_plano": _cancelar_plano,
}
