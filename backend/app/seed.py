"""Carga de dados iniciais (planos, serviços, rede credenciada, usuários de demonstração e histórico).

Uso:  python -m app.seed            (popula se o banco estiver vazio)
      python -m app.seed --reset    (apaga e recria todas as tabelas antes de popular)

Todos os nomes de unidades, empresas e pessoas são fictícios.
"""
from __future__ import annotations

import random
import sys
import unicodedata
from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from .core.security import criptografar, hash_busca, hash_senha
from .core.utils import adicionar_meses, agora, competencia
from .db import Base, SessionLocal, criar_tabelas, engine
from .models import (
    Agendamento,
    Assinatura,
    Avaliacao,
    Carteirinha,
    CategoriaServico,
    Empresa,
    Fatura,
    FrequenciaUso,
    InteracaoAssistente,
    ItemFatura,
    LogAuditoria,
    MensagemTicket,
    MetodoPagamento,
    MetodoPagamentoTipo,
    Notificacao,
    Pagamento,
    Perfil,
    PerfilSaude,
    Plano,
    Servico,
    StatusAgendamento,
    StatusAssinatura,
    StatusFatura,
    StatusPagamento,
    StatusTicket,
    Ticket,
    TipoFatura,
    TipoNotificacao,
    TipoUnidade,
    TipoUtilizacao,
    Unidade,
    Usuario,
    Utilizacao,
)

SENHAS = {
    "admin": "Admin@123",
    "membro": "Fevira@123",
    "empresa": "Empresa@123",
    "parceiro": "Parceiro@123",
}

CONSULTAS = ["Clínica Geral", "Cardiologia", "Dermatologia", "Ortopedia", "Pediatria", "Ginecologia e Obstetrícia",
             "Oftalmologia", "Psiquiatria", "Psicologia", "Neurologia", "Endocrinologia", "Pneumologia", "Urologia",
             "Otorrinolaringologia", "Reumatologia", "Nutrição"]
EXAMES = ["Exames laboratoriais", "Raio-X", "Ultrassonografia", "Eletrocardiograma", "Ecocardiograma",
          "Tomografia", "Ressonância Magnética", "Mamografia", "Endoscopia"]

PLANOS = [
    {"nome": "Básico", "slug": "basico", "nivel": 1, "preco_mensal": 269.70, "limite_consultas_mes": 3, "limite_exames_mes": 2,
         "inclui_pronto_socorro": False, "inclui_internacao": False, "inclui_telemedicina": True, "destaque": False,
         "descricao": "Acesso às clínicas e laboratórios essenciais da rede, ideal para consultas de rotina e "
                   "check-ups. Sem carência e sem fidelidade."},
    {"nome": "Intermediário", "slug": "intermediario", "nivel": 2, "preco_mensal": 569.70, "limite_consultas_mes": 6,
         "limite_exames_mes": 6, "inclui_pronto_socorro": True, "inclui_internacao": False, "inclui_telemedicina": True,
         "destaque": True, "descricao": "Inclui hospitais da rede padrão e pronto-socorro 24h, com mais consultas e "
                                  "exames por mês. O melhor custo-benefício para quem usa com frequência."},
    {"nome": "Premium", "slug": "premium", "nivel": 3, "preco_mensal": 1049.70, "limite_consultas_mes": None,
         "limite_exames_mes": 15, "inclui_pronto_socorro": True, "inclui_internacao": True, "inclui_telemedicina": True,
         "destaque": False, "descricao": "Toda a rede credenciada, incluindo hospitais e centros de diagnóstico "
                                   "premium, consultas ilimitadas, pronto-socorro e cobertura de internação."},
]

# nome, tipo, nível, bairro, latitude, longitude, endereço, cep, abre, fecha, PS 24h, serviços, descrição
UNIDADES = [
    ("Hospital Aurora Paulista", "HOSPITAL", 3, "Bela Vista", -23.5629, -46.6544, "Av. Paulista, 1500", "01310200",
     0, 24, True, CONSULTAS[:12] + EXAMES, "Hospital geral de alta complexidade com pronto-socorro 24h, "
     "centro de diagnóstico por imagem e corpo clínico com mais de 30 especialidades."),
    ("Hospital Santa Clara do Ipiranga", "HOSPITAL", 2, "Ipiranga", -23.5866, -46.6097, "Rua Bom Pastor, 820",
     "04203000", 0, 24, True, ["Clínica Geral", "Cardiologia", "Ortopedia", "Pediatria", "Ginecologia e Obstetrícia",
                               "Neurologia", "Exames laboratoriais", "Raio-X", "Tomografia", "Ultrassonografia",
                               "Eletrocardiograma"], "Hospital geral com pronto-socorro adulto e infantil 24h."),
    ("Hospital Bem Viver Tatuapé", "HOSPITAL", 2, "Tatuapé", -23.5403, -46.5763, "Rua Tuiuti, 2100", "03307000",
     0, 24, True, ["Clínica Geral", "Cardiologia", "Ortopedia", "Urologia", "Pneumologia", "Exames laboratoriais",
                   "Raio-X", "Tomografia", "Ressonância Magnética", "Endoscopia"],
     "Referência na zona leste, com UTI, centro cirúrgico e pronto atendimento."),
    ("Hospital Horizonte Santo Amaro", "HOSPITAL", 3, "Santo Amaro", -23.6531, -46.7081, "Av. Adolfo Pinheiro, 950",
     "04734002", 0, 24, True, ["Clínica Geral", "Cardiologia", "Neurologia", "Ortopedia", "Oftalmologia",
                               "Ginecologia e Obstetrícia", "Ressonância Magnética", "Tomografia", "Ecocardiograma",
                               "Mamografia", "Exames laboratoriais"],
     "Hospital premium com maternidade, centro cardiológico e check-up executivo."),
    ("Hospital Nossa Saúde Lapa", "HOSPITAL", 2, "Lapa", -23.5222, -46.7031, "Rua Clélia, 1100", "05042000",
     0, 24, True, ["Clínica Geral", "Pediatria", "Ortopedia", "Otorrinolaringologia", "Exames laboratoriais",
                   "Raio-X", "Ultrassonografia"], "Hospital de bairro com pronto-socorro 24h e pediatria."),
    ("Clínica Vida Plena Pinheiros", "CLINICA", 1, "Pinheiros", -23.5654, -46.6928, "Rua dos Pinheiros, 610",
     "05422001", 7, 20, False, ["Clínica Geral", "Dermatologia", "Ginecologia e Obstetrícia", "Nutrição",
                                "Psicologia"], "Clínica multiprofissional focada em atenção primária e bem-estar."),
    ("Clínica CardioCare Moema", "CLINICA", 2, "Moema", -23.6003, -46.6650, "Av. Ibirapuera, 2300", "04029100",
     7, 19, False, ["Cardiologia", "Eletrocardiograma", "Ecocardiograma", "Endocrinologia", "Nutrição"],
     "Clínica especializada em saúde do coração, com exames cardiológicos no local."),
    ("Clínica Integrar Vila Mariana", "CLINICA", 1, "Vila Mariana", -23.5891, -46.6346, "Rua Domingos de Morais, 1800",
     "04010100", 7, 20, False, ["Clínica Geral", "Psiquiatria", "Psicologia", "Neurologia", "Nutrição"],
     "Saúde mental e cuidado integral, com equipe de psiquiatria e psicologia."),
    ("Clínica Sorriso Kids Perdizes", "CLINICA", 1, "Perdizes", -23.5357, -46.6766, "Rua Cardoso de Almeida, 980",
     "05013001", 8, 18, False, ["Pediatria", "Otorrinolaringologia", "Nutrição", "Psicologia"],
     "Clínica pediátrica com ambiente acolhedor para crianças e adolescentes."),
    ("Clínica OrtoMove Itaim Bibi", "CLINICA", 2, "Itaim Bibi", -23.5846, -46.6770, "Rua Joaquim Floriano, 450",
     "04534002", 7, 19, False, ["Ortopedia", "Reumatologia", "Raio-X", "Ultrassonografia"],
     "Ortopedia, traumatologia e medicina esportiva."),
    ("Clínica Olhar Claro Santana", "CLINICA", 1, "Santana", -23.5022, -46.6253, "Rua Voluntários da Pátria, 2600",
     "02011000", 8, 18, False, ["Oftalmologia", "Clínica Geral"], "Oftalmologia geral e exames de vista."),
    ("Clínica Bem-Estar Mooca", "CLINICA", 1, "Mooca", -23.5574, -46.5994, "Rua da Mooca, 2900", "03104002",
     7, 19, False, ["Clínica Geral", "Cardiologia", "Endocrinologia", "Ginecologia e Obstetrícia", "Urologia"],
     "Clínica de especialidades com agendamento rápido."),
    ("Clínica Derma Prime Jardins", "CLINICA", 3, "Jardins", -23.5672, -46.6631, "Rua Oscar Freire, 720",
     "01426001", 8, 20, False, ["Dermatologia", "Endocrinologia", "Nutrição"],
     "Dermatologia clínica e endocrinologia com atendimento premium."),
    ("Clínica Respira Butantã", "CLINICA", 1, "Butantã", -23.5717, -46.7088, "Av. Corifeu de Azevedo Marques, 500",
     "05581000", 7, 19, False, ["Pneumologia", "Otorrinolaringologia", "Clínica Geral", "Raio-X"],
     "Cuidado respiratório: asma, alergias e doenças pulmonares."),
    ("Clínica NeuroVida Paraíso", "CLINICA", 2, "Paraíso", -23.5747, -46.6413, "Rua Tutóia, 300", "04007000",
     7, 19, False, ["Neurologia", "Psiquiatria", "Eletrocardiograma"], "Neurologia clínica, cefaleias e sono."),
    ("Clínica Mulher & Vida Tucuruvi", "CLINICA", 1, "Tucuruvi", -23.4807, -46.6034, "Av. Tucuruvi, 640",
     "02304002", 7, 19, False, ["Ginecologia e Obstetrícia", "Ultrassonografia", "Mamografia", "Nutrição"],
     "Saúde da mulher: ginecologia, pré-natal e exames de imagem."),
    ("Laboratório Exata Diagnósticos Centro", "LABORATORIO", 1, "República", -23.5442, -46.6424,
     "Av. Ipiranga, 344", "01046010", 6, 18, False, ["Exames laboratoriais"],
     "Coleta de exames laboratoriais com resultados online em até 48h."),
    ("Laboratório Exata Diagnósticos Tatuapé", "LABORATORIO", 1, "Tatuapé", -23.5385, -46.5739,
     "Rua Itapura, 1200", "03310000", 6, 18, False, ["Exames laboratoriais", "Eletrocardiograma"],
     "Unidade de coleta e exames cardiológicos simples."),
    ("Centro de Imagem Visão Moema", "LABORATORIO", 2, "Moema", -23.6035, -46.6611, "Av. Moema, 380", "04077020",
     6, 21, False, ["Raio-X", "Ultrassonografia", "Tomografia", "Mamografia", "Ressonância Magnética"],
     "Diagnóstico por imagem com equipamentos de última geração."),
    ("Centro Diagnóstico Precisão Pinheiros", "LABORATORIO", 3, "Pinheiros", -23.5631, -46.6866,
     "Rua Teodoro Sampaio, 1900", "05405150", 6, 22, False, EXAMES,
     "Centro de diagnóstico completo: laboratório, imagem e endoscopia."),
    ("Laboratório Vital Santo André", "LABORATORIO", 1, "Centro", -23.6639, -46.5383, "Rua das Figueiras, 220",
     "09080300", 6, 17, False, ["Exames laboratoriais", "Raio-X"], "Coleta laboratorial e raio-X no ABC paulista."),
    ("Clínica Saúde Total Osasco", "CLINICA", 1, "Centro", -23.5329, -46.7917, "Av. dos Autonomistas, 1400",
     "06020010", 7, 19, False, ["Clínica Geral", "Pediatria", "Ginecologia e Obstetrícia", "Ortopedia"],
     "Clínica de especialidades em Osasco."),
    ("Hospital Renascer Guarulhos", "HOSPITAL", 2, "Centro", -23.4628, -46.5333, "Av. Tiradentes, 1600",
     "07090000", 0, 24, True, ["Clínica Geral", "Cardiologia", "Ortopedia", "Pediatria", "Exames laboratoriais",
                               "Raio-X", "Tomografia"], "Hospital geral com pronto-socorro em Guarulhos."),
    ("Clínica Equilíbrio Campo Belo", "CLINICA", 2, "Campo Belo", -23.6236, -46.6697, "Rua Vieira de Morais, 900",
     "04617001", 7, 20, False, ["Psicologia", "Psiquiatria", "Nutrição", "Endocrinologia"],
     "Cuidado emocional e nutricional integrado."),
]
CIDADES_ESPECIAIS = {"Laboratório Vital Santo André": "Santo André", "Clínica Saúde Total Osasco": "Osasco",
                     "Hospital Renascer Guarulhos": "Guarulhos"}

NOMES = ["Lucas", "Mariana", "Gabriel", "Juliana", "Rafael", "Camila", "Bruno", "Larissa", "Felipe", "Fernanda",
         "Thiago", "Patrícia", "Gustavo", "Aline", "Rodrigo", "Vanessa", "Diego", "Letícia", "Eduardo", "Renata",
         "Marcelo", "Tatiane", "Leonardo", "Priscila", "André", "Daniela", "Vinícius", "Bianca", "Ricardo", "Natália",
         "Henrique", "Sabrina", "Paulo", "Carolina", "Fábio", "Isabela", "Igor", "Viviane", "Mateus", "Elaine"]
SOBRENOMES = ["Oliveira", "Souza", "Lima", "Pereira", "Ferreira", "Almeida", "Ribeiro", "Carvalho", "Gomes",
              "Martins", "Rocha", "Araújo", "Barbosa", "Cardoso", "Teixeira", "Mendes", "Nunes", "Moreira",
              "Correia", "Dias", "Castro", "Campos", "Freitas", "Vieira", "Monteiro"]
BAIRROS_SP = [("Pinheiros", -23.5670, -46.6920), ("Moema", -23.6010, -46.6640), ("Tatuapé", -23.5400, -46.5770),
              ("Vila Mariana", -23.5880, -46.6360), ("Santana", -23.5030, -46.6250), ("Lapa", -23.5230, -46.7020),
              ("Ipiranga", -23.5870, -46.6100), ("Mooca", -23.5580, -46.6000), ("Butantã", -23.5710, -46.7080),
              ("Bela Vista", -23.5610, -46.6500)]
COMENTARIOS = {
    5: ["Atendimento excelente, médico muito atencioso.", "Pontualidade e estrutura impecáveis.",
        "Recepção rápida e equipe muito educada.", "Melhor clínica que já fui, recomendo!", ""],
    4: ["Bom atendimento, só esperei um pouco além do horário.", "Equipe atenciosa, estrutura boa.",
        "Gostei, voltaria novamente.", ""],
    3: ["Atendimento ok, mas a espera foi longa.", "Médico bom, recepção desorganizada."],
    2: ["Atraso de quase uma hora para ser atendido.", "Estrutura precisa melhorar."],
    1: ["Péssima experiência, remarcaram sem avisar."],
}


def _sem_acento(texto: str) -> str:
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode("ascii")


def _dv(numeros: list[int], pesos: list[int]) -> int:
    resto = sum(n * p for n, p in zip(numeros, pesos, strict=False)) % 11
    return 0 if resto < 2 else 11 - resto


def gerar_cpf(rng: random.Random) -> str:
    base = [rng.randint(0, 9) for _ in range(9)]
    d1 = (sum(n * p for n, p in zip(base, range(10, 1, -1), strict=False)) * 10) % 11 % 10
    d2 = (sum(n * p for n, p in zip([*base, d1], range(11, 1, -1), strict=False)) * 10) % 11 % 10
    return "".join(map(str, [*base, d1, d2]))


def gerar_cnpj(rng: random.Random) -> str:
    base = [rng.randint(0, 9) for _ in range(8)] + [0, 0, 0, 1]
    d1 = _dv(base, [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])
    d2 = _dv([*base, d1], [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])
    return "".join(map(str, [*base, d1, d2]))


class _Seeder:
    def __init__(self, db: Session):
        self.db = db
        self.rng = random.Random(2026)
        self.agora = agora()
        self.cpfs: set[str] = set()
        self.seq_tx = 0

    # ------------------------------------------------------------ utilitários
    def cpf(self) -> str:
        while True:
            c = gerar_cpf(self.rng)
            if c not in self.cpfs and c != c[0] * 11:
                self.cpfs.add(c)
                return c

    def tx(self, prefixo: str) -> str:
        self.seq_tx += 1
        return f"{prefixo}_seed{self.seq_tx:06d}"

    def membro(self, nome: str, email: str, nascimento: date, bairro: tuple, perfil: dict | None = None,
               empresa: Empresa | None = None, criado: datetime | None = None) -> Usuario:
        cpf = self.cpf()
        u = Usuario(nome=nome, email=email, senha_hash=self.hash_membro, perfil=Perfil.MEMBRO,
                    cpf_criptografado=criptografar(cpf), cpf_hash=hash_busca(cpf),
                    telefone=f"119{self.rng.randint(10000000, 99999999)}", data_nascimento=nascimento,
                    cidade="São Paulo", uf="SP", latitude=bairro[1] + self.rng.uniform(-0.004, 0.004),
                    longitude=bairro[2] + self.rng.uniform(-0.004, 0.004), consentimento_lgpd_em=criado or self.agora,
                    empresa_id=empresa.id if empresa else None, criado_em=criado or self.agora)
        dados = perfil or {}
        u.perfil_saude = PerfilSaude(
            frequencia_uso=dados.get("frequencia", FrequenciaUso.MEDIA),
            condicoes_cronicas=",".join(dados.get("condicoes", [])),
            especialidades_interesse=",".join(dados.get("especialidades", [])),
            orcamento_mensal=dados.get("orcamento"), prefere_hospitais=dados.get("hospitais", False))
        self.db.add(u)
        self.db.flush()
        return u

    # ------------------------------------------------------------ etapas
    def catalogo(self):
        self.servicos = {}
        for nome in CONSULTAS:
            self.servicos[nome] = Servico(nome=nome, categoria=CategoriaServico.CONSULTA)
        for nome in EXAMES:
            self.servicos[nome] = Servico(nome=nome, categoria=CategoriaServico.EXAME)
        self.db.add_all(self.servicos.values())
        self.planos = {p["slug"]: Plano(**p, criado_em=self.agora - timedelta(days=240)) for p in PLANOS}
        self.db.add_all(self.planos.values())
        self.unidades = []
        for (nome, tipo, nivel, bairro, lat, lng, end, cep, abre, fecha, ps, servs, desc) in UNIDADES:
            slug = nome.lower().split(" ")[1]
            u = Unidade(nome=nome, tipo=TipoUnidade(tipo), cnpj=gerar_cnpj(self.rng), nivel_rede=nivel,
                        descricao=desc, endereco=end, bairro=bairro, cidade=CIDADES_ESPECIAIS.get(nome, "São Paulo"),
                        uf="SP", cep=cep, latitude=lat, longitude=lng, telefone=f"11{self.rng.randint(30000000, 39999999)}",
                        email=f"contato@{slug}{len(self.unidades) + 1}.saude.br", hora_abertura=abre,
                        hora_fechamento=fecha, capacidade_por_horario=6 if tipo == "HOSPITAL" else 4,
                        pronto_socorro_24h=ps, criado_em=self.agora - timedelta(days=230))
            u.servicos = [self.servicos[s] for s in servs]
            self.unidades.append(u)
        self.db.add_all(self.unidades)
        self.db.flush()

    def usuarios_base(self):
        self.hash_membro = hash_senha(SENHAS["membro"])
        criado = self.agora - timedelta(days=240)
        self.admin = Usuario(nome="Administrador Fevira", email="admin@fevira.com.br",
                             senha_hash=hash_senha(SENHAS["admin"]), perfil=Perfil.ADMIN, criado_em=criado,
                             consentimento_lgpd_em=criado)
        self.hospital = self.unidades[0]
        self.parceiro = Usuario(nome="Recepção Hospital Aurora", email="recepcao@hospitalaurora.com.br",
                                senha_hash=hash_senha(SENHAS["parceiro"]), perfil=Perfil.PARCEIRO,
                                unidade_id=self.hospital.id, criado_em=criado, consentimento_lgpd_em=criado)
        self.db.add_all([self.admin, self.parceiro])
        self.db.flush()

    def assinatura_com_historico(self, usuario: Usuario, plano: Plano, meses: int, empresa: Empresa | None = None,
                                 metodo: bool = True, inicio: datetime | None = None) -> Assinatura:
        """Cria uma assinatura ativa com todas as mensalidades pagas desde o início (períodos mensais)."""
        if inicio is None:
            inicio = adicionar_meses(self.agora, -meses) + timedelta(days=self.rng.randint(1, 20),
                                                                   hours=self.rng.randint(0, 5))
        inicio = inicio.replace(microsecond=0)
        a = Assinatura(usuario_id=usuario.id, plano_id=plano.id, empresa_id=empresa.id if empresa else None,
                       status=StatusAssinatura.ATIVA, inicio_em=inicio, criado_em=inicio)
        self.db.add(a)
        self.db.flush()
        periodo = inicio
        while True:
            if not empresa:
                f = Fatura(usuario_id=usuario.id, tipo=TipoFatura.MENSALIDADE,
                           descricao=f"Mensalidade plano {plano.nome}" + (" - adesão" if periodo == inicio else ""),
                           competencia=competencia(periodo), valor=plano.preco_mensal,
                           vencimento=periodo.date() + timedelta(days=3), status=StatusFatura.PAGA,
                           paga_em=periodo + timedelta(minutes=5), criado_em=periodo)
                f.itens.append(ItemFatura(assinatura_id=a.id, plano_id=plano.id, descricao=f"Plano {plano.nome}",
                                          valor=plano.preco_mensal))
                f.pagamentos.append(Pagamento(metodo=MetodoPagamentoTipo.CARTAO, valor=plano.preco_mensal,
                                              status=StatusPagamento.APROVADO, transacao_id=self.tx("ch"),
                                              final_cartao="1111", bandeira="Visa", recorrente=periodo != inicio,
                                              criado_em=periodo, confirmado_em=periodo + timedelta(minutes=5)))
                self.db.add(f)
            proximo = adicionar_meses(periodo, 1)
            if proximo > self.agora:
                break
            periodo = proximo
        a.fim_periodo_em = proximo
        if metodo and not empresa:
            self.db.add(MetodoPagamento(usuario_id=usuario.id, token_gateway=f"tok_ok_seed{usuario.id:06d}",
                                        bandeira="Visa", final_cartao="1111", validade="12/2030", padrao=True,
                                        criado_em=inicio))
        self.db.add(Carteirinha(usuario_id=usuario.id, numero=f"FEV{usuario.id:013d}", emitida_em=inicio))
        self.db.flush()
        return a

    def historico_atendimentos(self, usuario: Usuario, assinatura: Assinatura, intensidade: float,
                               preferidas: list[Unidade] | None = None):
        plano = assinatura.plano if assinatura.plano else self.db.get(Plano, assinatura.plano_id)
        acessiveis = [u for u in self.unidades if u.nivel_rede <= plano.nivel]
        preferidas = [u for u in (preferidas or []) if u.nivel_rede <= plano.nivel] or acessiveis
        dia = assinatura.inicio_em + timedelta(days=2)
        while dia < self.agora - timedelta(days=1):
            if self.rng.random() < intensidade:
                unidade = self.rng.choice(preferidas if self.rng.random() < 0.7 else acessiveis)
                servico = self.rng.choice(unidade.servicos)
                hora = self.rng.randint(max(unidade.hora_abertura, 7), min(unidade.hora_fechamento, 19) - 1)
                momento = dia.replace(hour=hora, minute=0, second=0)
                if momento.weekday() == 6 and not unidade.pronto_socorro_24h:
                    momento += timedelta(days=1)
                if momento >= self.agora - timedelta(hours=3):
                    break
                sorte = self.rng.random()
                status_ = (StatusAgendamento.REALIZADO if sorte < 0.82 else
                           StatusAgendamento.CANCELADO if sorte < 0.94 else StatusAgendamento.FALTOU)
                ag = Agendamento(usuario_id=usuario.id, unidade_id=unidade.id, servico_id=servico.id,
                                 data_hora=momento, status=status_, criado_em=momento - timedelta(days=self.rng.randint(1, 10)),
                                 lembrete_enviado=True,
                                 cancelado_em=momento - timedelta(days=1) if status_ == StatusAgendamento.CANCELADO else None,
                                 concluido_em=momento + timedelta(hours=1) if status_ != StatusAgendamento.CANCELADO else None)
                self.db.add(ag)
                self.db.flush()
                if status_ == StatusAgendamento.REALIZADO:
                    tipo = TipoUtilizacao.CONSULTA if servico.categoria == CategoriaServico.CONSULTA else TipoUtilizacao.EXAME
                    self.db.add(Utilizacao(usuario_id=usuario.id, unidade_id=unidade.id, agendamento_id=ag.id, tipo=tipo,
                                           descricao=servico.nome, data=momento, registrado_por_id=self.parceiro.id))
                    if self.rng.random() < 0.65:
                        base = 4.6 if unidade.nivel_rede == 3 else 4.2 if unidade.nivel_rede == 2 else 4.0
                        nota = max(1, min(5, round(self.rng.gauss(base, 0.8))))
                        self.db.add(Avaliacao(usuario_id=usuario.id, unidade_id=unidade.id, agendamento_id=ag.id,
                                              nota=nota, comentario=self.rng.choice(COMENTARIOS[nota]),
                                              criado_em=momento + timedelta(hours=self.rng.randint(2, 48))))
            dia += timedelta(days=self.rng.randint(4, 12))
        # pronto-socorro ocasional
        if plano.inclui_pronto_socorro and self.rng.random() < 0.3:
            hosp = self.rng.choice([u for u in acessiveis if u.pronto_socorro_24h])
            self.db.add(Utilizacao(usuario_id=usuario.id, unidade_id=hosp.id, tipo=TipoUtilizacao.PRONTO_SOCORRO,
                                   descricao="Atendimento de pronto-socorro",
                                   data=self.agora - timedelta(days=self.rng.randint(5, 60), hours=self.rng.randint(1, 10)),
                                   registrado_por_id=self.parceiro.id))

    def agendar_futuro(self, usuario: Usuario, unidade: Unidade, servico: str, dias: int, hora: int):
        momento = (self.agora + timedelta(days=dias)).replace(hour=hora, minute=0, second=0)
        if momento.weekday() == 6 and not unidade.pronto_socorro_24h:
            momento += timedelta(days=1)
        self.db.add(Agendamento(usuario_id=usuario.id, unidade_id=unidade.id, servico_id=self.servicos[servico].id,
                                data_hora=momento, status=StatusAgendamento.AGENDADO, criado_em=self.agora - timedelta(days=1)))

    def demonstracao(self):
        p = self.planos
        # ---------------- beneficiários principais (credenciais documentadas no README)
        self.maria = self.membro("Maria Eduarda Silva", "maria@fevira.com.br", date(1988, 3, 14), BAIRROS_SP[0],
                                 {"frequencia": FrequenciaUso.ALTA, "condicoes": ["Hipertensão"],
                                  "especialidades": ["Cardiologia", "Dermatologia"], "orcamento": 1200.0,
                                  "hospitais": True}, criado=self.agora - timedelta(days=200))
        a = self.assinatura_com_historico(self.maria, p["premium"], 6)
        self.historico_atendimentos(self.maria, a, 0.55, [self.unidades[0], self.unidades[6], self.unidades[12],
                                                          self.unidades[19]])
        self.agendar_futuro(self.maria, self.unidades[6], "Cardiologia", 3, 10)
        self.agendar_futuro(self.maria, self.unidades[19], "Exames laboratoriais", 6, 8)

        self.joao = self.membro("João Pedro Santos", "joao@fevira.com.br", date(1979, 9, 2), BAIRROS_SP[2],
                                {"frequencia": FrequenciaUso.MEDIA, "condicoes": ["Diabetes"],
                                 "especialidades": ["Endocrinologia"], "orcamento": 750.0},
                                criado=self.agora - timedelta(days=150))
        a = self.assinatura_com_historico(self.joao, p["intermediario"], 4)
        self.historico_atendimentos(self.joao, a, 0.45, [self.unidades[2], self.unidades[17], self.unidades[11]])
        self.agendar_futuro(self.joao, self.unidades[11], "Endocrinologia", 2, 15)

        self.ana = self.membro("Ana Beatriz Costa", "ana@fevira.com.br", date(1997, 6, 21), BAIRROS_SP[3],
                               {"frequencia": FrequenciaUso.BAIXA, "especialidades": ["Psicologia"],
                                "orcamento": 360.0}, criado=self.agora - timedelta(days=100))
        a = self.assinatura_com_historico(self.ana, p["basico"], 3)
        self.historico_atendimentos(self.ana, a, 0.3, [self.unidades[7], self.unidades[5]])

        # beneficiário sem plano (para demonstrar contratação e recomendação)
        self.membro("Carlos Henrique Rocha", "carlos@fevira.com.br", date(1965, 11, 30), BAIRROS_SP[5],
                    {"frequencia": FrequenciaUso.ALTA, "condicoes": ["Hipertensão", "Colesterol"],
                     "especialidades": ["Cardiologia"], "orcamento": 900.0})

        # beneficiária inadimplente (assinatura suspensa)
        self.lia = self.membro("Lívia Fernandes", "livia@fevira.com.br", date(1991, 1, 9), BAIRROS_SP[6],
                               criado=self.agora - timedelta(days=90))
        inicio_lia = adicionar_meses(self.agora - timedelta(days=12), -2)
        a = self.assinatura_com_historico(self.lia, p["intermediario"], 2, metodo=False, inicio=inicio_lia)
        self.historico_atendimentos(self.lia, a, 0.25)
        # a última mensalidade (gerada há 12 dias) não foi paga: cartão recusado -> vencida -> suspensão
        ultima = self.db.scalar(select(Fatura).where(Fatura.usuario_id == self.lia.id)
                                .order_by(Fatura.criado_em.desc()))
        ultima.status = StatusFatura.VENCIDA
        ultima.paga_em = None
        ultima.pagamentos[0].status = StatusPagamento.RECUSADO
        ultima.pagamentos[0].motivo_recusa = "Saldo/limite insuficiente."
        ultima.pagamentos[0].confirmado_em = None
        a.status = StatusAssinatura.SUSPENSA
        a.suspensa_em = self.agora - timedelta(days=3)
        self.db.add(Notificacao(usuario_id=self.lia.id, tipo=TipoNotificacao.PLANO, titulo="Assinatura suspensa",
                                mensagem="Seu plano foi suspenso por falta de pagamento. Regularize para reativar.",
                                link="/app/faturas", criado_em=self.agora - timedelta(days=3)))

        # ---------------- base sintética de beneficiários (alimenta dashboard e filtragem colaborativa)
        planos_lista = [p["basico"], p["intermediario"], p["intermediario"], p["premium"]]
        for i in range(34):
            nome = f"{NOMES[i % len(NOMES)]} {self.rng.choice(SOBRENOMES)} {self.rng.choice(SOBRENOMES)}"
            email = f"{_sem_acento(NOMES[i % len(NOMES)]).lower()}.{i + 1}@email.com"
            bairro = self.rng.choice(BAIRROS_SP)
            u = self.membro(nome, email, date(self.rng.randint(1955, 2003), self.rng.randint(1, 12), self.rng.randint(1, 28)),
                            bairro, {"frequencia": self.rng.choice(list(FrequenciaUso))},
                            criado=self.agora - timedelta(days=self.rng.randint(30, 220)))
            meses = self.rng.randint(1, 6)
            a = self.assinatura_com_historico(u, self.rng.choice(planos_lista), meses)
            proximas = sorted(self.unidades, key=lambda x: abs(x.latitude - bairro[1]) + abs(x.longitude - bairro[2]))[:4]
            self.historico_atendimentos(u, a, self.rng.uniform(0.15, 0.5), proximas)
            if i % 6 == 0:
                a.cancelar_no_fim = True
            if i % 9 == 0 and a.plano.nivel > 1:
                a.proximo_plano_id = p["basico"].id

        # ---------------- empresa com plano corporativo
        empresa = Empresa(razao_social="Tech Soluções em Software Ltda", nome_fantasia="Tech Soluções",
                          cnpj=gerar_cnpj(self.rng), email="rh@techsolucoes.com.br", telefone="1133224455",
                          plano_id=p["intermediario"].id, criado_em=self.agora - timedelta(days=130))
        self.db.add(empresa)
        self.db.flush()
        gestor = Usuario(nome="Renata Albuquerque", email="rh@techsolucoes.com.br",
                         senha_hash=hash_senha(SENHAS["empresa"]), perfil=Perfil.EMPRESA, empresa_id=empresa.id,
                         telefone="11987654321", criado_em=empresa.criado_em, consentimento_lgpd_em=empresa.criado_em)
        self.db.add(gestor)
        self.db.flush()
        colaboradores = []
        for i in range(12):
            nome = f"{NOMES[(i + 7) % len(NOMES)]} {self.rng.choice(SOBRENOMES)}"
            u = self.membro(nome, f"colaborador{i + 1}@techsolucoes.com.br",
                            date(self.rng.randint(1975, 2001), self.rng.randint(1, 12), self.rng.randint(1, 28)),
                            BAIRROS_SP[i % len(BAIRROS_SP)], empresa=empresa, criado=empresa.criado_em)
            a = self.assinatura_com_historico(u, p["intermediario"], 4, empresa=empresa)
            a.inicio_em = empresa.criado_em + timedelta(days=1)
            colaboradores.append(a)
            self.historico_atendimentos(u, a, 0.25)
        # faturas corporativas mensais pagas (desconto de 10% por volume: 12 colaboradores)
        valor_unit = round(p["intermediario"].preco_mensal * 0.9, 2)
        inicio = empresa.criado_em + timedelta(days=1)
        ciclo = inicio
        while ciclo <= self.agora:
            f = Fatura(usuario_id=gestor.id, empresa_id=empresa.id, tipo=TipoFatura.CORPORATIVA,
                       descricao="Mensalidade corporativa (desconto por volume de 10%)", competencia=competencia(ciclo),
                       valor=round(valor_unit * len(colaboradores), 2), vencimento=ciclo.date() + timedelta(days=3),
                       status=StatusFatura.PAGA, paga_em=ciclo + timedelta(days=1), criado_em=ciclo)
            for a in colaboradores:
                f.itens.append(ItemFatura(assinatura_id=a.id, plano_id=p["intermediario"].id,
                                          descricao="Colaborador - plano Intermediário", valor=valor_unit))
            f.pagamentos.append(Pagamento(metodo=MetodoPagamentoTipo.PIX, valor=f.valor, status=StatusPagamento.APROVADO,
                                          transacao_id=self.tx("pix"), criado_em=ciclo, confirmado_em=ciclo + timedelta(days=1)))
            self.db.add(f)
            ciclo = adicionar_meses(ciclo, 1)
        for a in colaboradores:
            a.fim_periodo_em = ciclo
        # colaborador recém-adicionado aguardando a fatura de adesão
        novo = self.membro("Otávio Nogueira", "colaborador13@techsolucoes.com.br", date(1994, 4, 18), BAIRROS_SP[1],
                           empresa=empresa)
        novo.deve_trocar_senha = True
        self.db.add(Assinatura(usuario_id=novo.id, plano_id=p["intermediario"].id, empresa_id=empresa.id,
                               status=StatusAssinatura.PENDENTE_PAGAMENTO))

        # ---------------- agenda de hoje no Hospital Aurora (demonstração da área do parceiro)
        hoje = self.agora.replace(minute=0, second=0)
        candidatos = [u for u in self.db.scalars(select(Usuario).where(Usuario.perfil == Perfil.MEMBRO))
                      if u.id != self.lia.id]
        ativos = {a.usuario_id for a in self.db.scalars(select(Assinatura).where(
            Assinatura.status == StatusAssinatura.ATIVA, Assinatura.plano_id == p["premium"].id))}
        premium = [u for u in candidatos if u.id in ativos and u.id != self.maria.id]
        for i, hora in enumerate(range(8, 20, 2)):
            if not premium:
                break
            u = premium[i % len(premium)]
            servico = ["Clínica Geral", "Cardiologia", "Exames laboratoriais", "Ortopedia", "Tomografia", "Neurologia"][i % 6]
            self.db.add(Agendamento(usuario_id=u.id, unidade_id=self.hospital.id, servico_id=self.servicos[servico].id,
                                    data_hora=hoje.replace(hour=hora), status=StatusAgendamento.AGENDADO,
                                    criado_em=self.agora - timedelta(days=2)))
        # Maria tem uma consulta hoje no Hospital Aurora (para testar o check-in pela carteirinha)
        hora_maria = min(max(self.agora.hour + 1, 7), 23)
        self.db.add(Agendamento(usuario_id=self.maria.id, unidade_id=self.hospital.id,
                                servico_id=self.servicos["Clínica Geral"].id, data_hora=hoje.replace(hour=hora_maria),
                                status=StatusAgendamento.AGENDADO, criado_em=self.agora - timedelta(days=1)))

        # ---------------- suporte, notificações e assistente
        t = Ticket(usuario_id=self.joao.id, assunto="Dúvida sobre limite de exames", categoria="Plano",
                   status=StatusTicket.RESOLVIDO, criado_em=self.agora - timedelta(days=10),
                   atualizado_em=self.agora - timedelta(days=9))
        t.mensagens = [
            MensagemTicket(autor_id=self.joao.id, texto="O limite de exames do Intermediário renova todo mês?",
                           criado_em=self.agora - timedelta(days=10)),
            MensagemTicket(autor_id=self.admin.id, texto="Olá, João! Sim, as cotas renovam no primeiro dia de cada "
                           "mês. Cancelamentos com 2h de antecedência devolvem a cota.",
                           criado_em=self.agora - timedelta(days=9)),
        ]
        t2 = Ticket(usuario_id=self.maria.id, assunto="Inclusão de clínica de fisioterapia", categoria="Rede",
                    status=StatusTicket.ABERTO, criado_em=self.agora - timedelta(days=1),
                    atualizado_em=self.agora - timedelta(days=1))
        t2.mensagens = [MensagemTicket(autor_id=self.maria.id, texto="Vocês pretendem credenciar clínicas de "
                                       "fisioterapia em Pinheiros?", criado_em=self.agora - timedelta(days=1))]
        self.db.add_all([t, t2])
        for usuario, titulo, msg in [
            (self.maria, "Nova unidade na rede", "O Centro Diagnóstico Precisão Pinheiros agora faz parte da rede Premium."),
            (self.maria, "Lembrete de agendamento", "Cardiologia na Clínica CardioCare Moema em breve."),
            (self.joao, "Bem-vindo ao plano Intermediário", "Seu plano inclui pronto-socorro 24h."),
        ]:
            self.db.add(Notificacao(usuario_id=usuario.id, tipo=TipoNotificacao.REDE, titulo=titulo, mensagem=msg,
                                    link="/app/rede", criado_em=self.agora - timedelta(hours=self.rng.randint(2, 60))))
        perguntas = [("Qual é o meu plano?", "meu_plano"), ("Quantas consultas ainda posso fazer?", "cotas"),
                     ("Tem cardiologista perto de mim?", "unidades_proximas"), ("Qual plano é melhor para mim?", "recomendacao"),
                     ("Como pago com PIX?", "fatura"), ("tem carência?", "carencia"), ("previsão do tempo", "nao_entendido")]
        membros = candidatos[:20]
        for i in range(60):
            pergunta, intencao = perguntas[i % len(perguntas)]
            self.db.add(InteracaoAssistente(usuario_id=membros[i % len(membros)].id, pergunta=pergunta,
                                            resposta="(histórico de demonstração)", intencao=intencao,
                                            confianca=0.2 if intencao == "nao_entendido" else 0.85,
                                            criado_em=self.agora - timedelta(days=self.rng.randint(0, 150))))
        self.db.add(LogAuditoria(usuario_id=self.admin.id, acao="SEED", entidade="sistema",
                                 detalhes='{"descricao": "Carga inicial de dados de demonstração"}'))

    def executar(self):
        self.catalogo()
        self.usuarios_base()
        self.demonstracao()
        self.db.commit()


def popular(db: Session) -> None:
    if db.scalar(select(Plano.id).limit(1)) is not None:
        print("Banco já possui dados; nada a fazer. Use --reset para recriar.")
        return
    _Seeder(db).executar()
    print("Dados de demonstração carregados com sucesso.")


def main() -> None:
    if "--reset" in sys.argv:
        Base.metadata.drop_all(bind=engine)
        print("Tabelas removidas.")
    criar_tabelas()
    with SessionLocal() as db:
        popular(db)


if __name__ == "__main__":
    main()
