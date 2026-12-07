# Apresentação final, vídeos e ensaio – Fevira

## 1. Preparação do ambiente (checklist do dia)

1. `git pull` e `git checkout v1.0.0` (versão congelada).
2. Backend: ativar o `.venv` e rodar `pip install -r requirements.txt` (só na primeira vez).
3. Frontend: `npm install && npm run build` (só se houver alteração).
4. Recriar os dados de demonstração para a agenda do dia ficar atualizada: `cd backend && python -m app.seed --reset`.
5. Subir o servidor: `python -m uvicorn app.main:app --port 8000` e abrir `http://localhost:8000`.
6. Conferir `http://localhost:8000/api/saude` (status "ok") e `http://localhost:8000/api/docs`.
7. Deixar abas abertas com os logins de beneficiária, unidade parceira e administrador (navegadores ou janelas
   anônimas diferentes).
8. Plano B: capturas de tela em `docs/evidencias` e gravação prévia do vídeo horizontal.

## 2. Roteiro da demonstração ao vivo (cerca de 10 minutos)

| Tempo | Parte | O que mostrar |
|---|---|---|
| 0:00–1:00 | Problema | Custo dos planos tradicionais, autônomos sem benefício, consulta particular cara |
| 1:00–1:45 | Solução | Página inicial: planos por nível, cores, sem carência e sem fidelidade |
| 1:45–2:45 | Arquitetura | Diagrama de arquitetura: React PWA, FastAPI, SQLite/PostgreSQL, IA scikit-learn, gateway |
| 2:45–4:15 | Beneficiário | Criar conta (validações), perfil de saúde, recomendação da IA, contratar com cartão recusado e aprovado, carteirinha com QR |
| 4:15–5:15 | Rede e agendamento | Filtro por especialidade e distância, escolha de horário, regra de cotas, cancelamento |
| 5:15–6:30 | Componente de IA | Recomendação de unidades (motivos e pontuação) e assistente virtual ("tem cardiologista perto de mim?", "qual é o meu plano?", pergunta fora do escopo) |
| 6:30–7:30 | Unidade parceira | Check-in com o número da carteirinha da Maria, agenda, avaliações |
| 7:30–8:15 | Empresa | Colaborador com senha provisória, fatura corporativa com desconto, PIX |
| 8:15–9:30 | Administrador | Dashboard, CRUD de unidade, relatório em PDF/Excel, logs, rotinas automáticas, Swagger |
| 9:30–10:00 | Encerramento | Testes (91 + 30), LGPD, próximos passos |

Contas e cartões de teste estão no [README](../README.md#contas-de-demonstração).

## 3. Vídeo horizontal (16:9, até 10 minutos)

**Formato:** captura de tela em 1920×1080 com narração e o rosto do apresentador em um canto (opcional). Ferramentas
sugeridas: OBS Studio (gravação) e Clipchamp ou DaVinci Resolve (edição).

**Roteiro:** o mesmo da demonstração (seção 2), com cortes entre os perfis e legendas nos momentos de IA.

| Cena | Duração | Conteúdo | Recurso visual |
|---|---|---|---|
| 1 | 0:40 | Problema | Texto animado com dados do problema sobre fundo verde-pinho |
| 2 | 0:40 | Apresentação do Fevira | Página inicial e cartões de plano |
| 3 | 1:00 | Arquitetura e tecnologias | Diagrama `docs/diagramas/arquitetura.png` |
| 4 | 3:00 | Jornada do beneficiário | Gravação de tela |
| 5 | 1:30 | IA explicada | Recomendações e assistente, com legenda "TF-IDF + filtragem colaborativa" |
| 6 | 1:30 | Parceiro, empresa e admin | Gravação de tela |
| 7 | 0:40 | Qualidade | Terminal com `pytest` e E2E aprovados; Swagger |
| 8 | 0:30 | Encerramento | Logo, integrantes e link do GitHub |

## 4. Vídeo vertical (9:16, Instagram)

**Duração:** 30 a 45 segundos. **Formato:** 1080×1920, celular na vertical usando o Fevira instalado como app.
Marcar **@pryscillabgoncalves** e **@antenorparnaiba**.

| Tempo | Cena | Texto na tela |
|---|---|---|
| 0–3 s | Pessoa preocupada com um boleto de plano de saúde | "Plano de saúde caro e cheio de carência?" |
| 3–8 s | Abrindo o Fevira no celular | "Conheça o Fevira" |
| 8–15 s | Escolhendo o plano e pagando com PIX | "A partir de R$ 269,70, sem carência" |
| 15–22 s | Carteirinha digital com QR Code | "Carteirinha na hora" |
| 22–30 s | Perguntando ao assistente "tem cardiologista perto de mim?" | "IA que encontra o atendimento certo" |
| 30–38 s | Agendando um horário | "Agende em segundos" |
| 38–45 s | Logo e chamada | "Fevira: saúde particular por assinatura. #FabricaDeSoftware" |

Trilha: música livre de direitos (biblioteca do Instagram ou YouTube Audio Library).

## 5. Ensaio técnico realizado

Ensaio executado em 29/11/2026, seguindo a ordem do roteiro, com o script automatizado `e2e/test_navegacao.py`
(30 de 30 etapas aprovadas, sem erros de JavaScript) e a verificação manual das telas.

| Item | Resultado |
|---|---|
| Preparação do ambiente (instalação, banco, servidor) | OK. Banco recriado com `--reset` em cerca de 2 s; servidor pronto em menos de 5 s (incluindo a carga inicial de dados) |
| Banco de dados e serviços (`/api/saude`, Swagger, rotinas) | OK |
| Módulos principais (beneficiário, parceiro, empresa, admin) | OK |
| Componente de IA (recomendações e assistente) | OK; respostas em menos de 0,1 s |
| Sequência da apresentação | Definida conforme a seção 2 |
| Distribuição das falas | Apresentação individual (Felipe Guizzi) |
| Tempo | Roteiro planejado para 10 minutos; cronometrar no ensaio com a fala |
| Riscos técnicos identificados | Mapa depende de internet; agenda do parceiro depende da data do seed; pagamentos são sandbox |
| Mitigações | Usar rede cabeada ou roteador do celular; rodar `seed --reset` no dia; explicar o modo sandbox; capturas de tela como plano B |
