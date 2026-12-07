# Histórico de versões – Fevira

## [1.1.1] – Novos preços dos planos
- Mensalidades triplicadas: Básico R$ 269,70, Intermediário R$ 569,70 e Premium R$ 1.049,70.
- Orçamentos dos perfis de demonstração ajustados na mesma proporção, para a recomendação de planos manter o mesmo
  resultado nas contas de exemplo.
- Testes e documentação (requisitos e regras, testes, roteiro de apresentação) atualizados com os novos valores.

## [1.1.0] – Aplicativo Android
- APK para Android gerado automaticamente (Capacitor 8 + GitHub Actions) e publicado no branch `apk`.
- Tela de configuração do servidor no aplicativo, com teste de conexão e validação do endereço.
- Exportações e dados pessoais entregues pelo menu de compartilhamento do Android.
- Backend: CORS para a origem do aplicativo e cabeçalho `Content-Disposition` exposto.
- Publicação de demonstração no Render (`render.yaml`); o aplicativo aceita o endereço do site publicado.

## [1.0.0] – Versão final (Sprint 12, Code Freeze)
- Sistema completo e estável para apresentação: 4 perfis, 79 endpoints, 21 tabelas, componente de IA integrado.
- 91 testes automatizados da API e 30 testes de navegação E2E aprovados.
- Documentação consolidada: README, Manual do Usuário, Manual Técnico, API, requisitos e regras, testes e apresentação.

## [0.11.0] – Preparação para entrega (Sprint 11)
- Manuais do usuário e técnico; revisão de código (lint, organização de imports, remoção de código morto).
- Swagger servido localmente; fontes empacotadas no app; verificação de instalação em Windows e macOS.

## [0.10.0] – Release Candidate (Sprint 10)
- Interface final padronizada; API documentada (OpenAPI/Swagger + `docs/API.md`); README completo.
- Valores monetários no padrão brasileiro em todas as mensagens.

## [0.9.0] – Testes completos (Sprint 09)
- Suíte de testes funcionais, de validação, de permissões e de navegação (Playwright).
- Correções BUG-01 a BUG-11 (ver `docs/TESTES.md`).

## [0.8.0] – Sistema praticamente concluído (Sprint 08)
- Revisão do controle de permissões (backend e frontend), plano corporativo, LGPD (exportação e exclusão).

## [0.7.0] – Sistema quase completo (Sprint 07)
- Dashboards por perfil, 6 relatórios com filtros e exportação CSV/XLSX/PDF, logs de auditoria consultáveis.

## [0.6.0] – Aprimoramento (Sprint 06)
- Módulo 3: IA (recomendações e assistente), notificações, suporte e empresas; melhorias de interface e navegação.

## [0.5.0] – Segundo módulo (Sprint 05)
- Módulo 2: rede credenciada com geolocalização, agendamentos, check-in, histórico e avaliações.

## [0.4.0] – Primeiro módulo (Sprint 04)
- Módulo 1: planos, assinaturas, pagamentos (cartão e PIX) e carteirinha digital.

## [0.3.0] – Estrutura inicial (Sprint 03)
- Banco conectado, login, cadastro, perfis de acesso e CRUD de unidades; execução local.

## [0.2.0] – Arquitetura e modelagem (Sprint 02)
- Arquitetura, diagrama de classes, MER, modelo relacional e banco criado.
