# Emendas Impositivas – Câmara Municipal de Cardoso

MVP desenvolvido na disciplina **Projeto de Software** (Análise e Desenvolvimento de Sistemas – UNIFRAN) por **Carol de Souza**, em parceria com a **Câmara Municipal de Cardoso/SP**.

## Problema

O controle das emendas parlamentares impositivas da Câmara era feito em planilhas e papéis, sem uma forma simples de publicá-las. O Tribunal de Contas do Estado de São Paulo e o Ministério Público passaram a exigir a divulgação transparente dessas emendas: autor, valor, beneficiário, finalidade e situação da execução.

## O que o sistema faz

| Requisito | Funcionalidade |
|---|---|
| RF01 | Login dos servidores por e-mail e senha |
| RF02 | Cadastro de emenda impositiva (com autoria coletiva e PDF do projeto) |
| RF03 | Atualização da situação da execução e anexação do PDF |
| RF04 | Painel público, sem login: indicadores, gráficos, filtros, detalhes com o PDF e exportação CSV |
| — | Cadastro de usuários pelo administrador, senha provisória e troca de senha obrigatória no 1º acesso |

**Segurança (RNF01/RNF02):** senhas com hash PBKDF2-SHA256 e salt, bloqueio de 15 minutos após 5 tentativas erradas, sessão de 30 minutos, proteção CSRF, consultas pelo ORM (sem SQL montado à mão), escape automático contra XSS, validação no servidor, controle de acesso por perfil e configurações sensíveis em variáveis de ambiente.

**Acessibilidade (RNF04):** rótulos visíveis, mensagens de erro em texto, botões de no mínimo 44 px, foco visível e situação das emendas indicada por texto, símbolo e cor.

## Tecnologias

- Python 3.12 e Django 5.2 LTS (arquitetura MTV)
- SQLite no desenvolvimento e nos testes; PostgreSQL em produção
- HTML e CSS próprios, responsivos
- GitHub Actions para Integração Contínua

## Como rodar no seu computador

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate   |   Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py carregar_dados_iniciais --com-usuarios-demo
python manage.py runserver
```

Acesse **http://127.0.0.1:8000**. Usuários de demonstração (apenas para testes locais):

| Perfil | E-mail | Senha |
|---|---|---|
| Administrador | admin@exemplo.com | admin1234 |
| Servidor | servidor@exemplo.com | demo1234 |

## Testes

```bash
python manage.py test
```

São testes **unitários** (modelos, validações, formatação e formulários) e de **integração** (requisições completas: painel, login, bloqueio, cadastro com PDF, permissões, troca de senha e carga inicial). Eles rodam automaticamente no GitHub Actions a cada Pull Request e a cada envio para a branch `main`.

## Estrutura

```
config/                  configurações do projeto
emendas/
  models.py              Usuario, Vereador e Emenda
  forms.py               validações no servidor
  views.py               painel público e área interna
  middleware.py          troca de senha obrigatória
  templates/ static/     telas e estilos
  management/commands/   carga das emendas reais
  tests/                 testes unitários e de integração
dados_iniciais/pdfs/     projetos das 9 emendas de 2026 (LOA 2027)
.github/workflows/ci.yml pipeline de Integração Contínua
```

## Dados

As 9 emendas carregadas pelo comando `carregar_dados_iniciais` são públicas e vêm do [portal da Câmara Municipal de Cardoso](https://camaracardoso.sp.gov.br/) e dos documentos oficiais de cada emenda, apresentadas em 08/10/2026 ao Projeto de Lei nº 79/2026 (LOA 2027). Os PDFs foram compactados para o repositório.

## Uso de inteligência artificial

Este projeto foi desenvolvido com apoio de ferramenta de inteligência artificial (Claude, da Anthropic) na geração e revisão de partes do código, dos testes e da documentação. As decisões de escopo, os requisitos, os dados da Câmara Municipal de Cardoso e a validação com o parceiro são da autora, que revisou o conteúdo e é responsável pelo projeto.

## Produção

Defina as variáveis `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=0`, `DJANGO_ALLOWED_HOSTS` e `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST`, e instale `requirements-producao.txt`. Os arquivos enviados (PDFs) devem ser servidos pelo servidor web ou por um serviço de armazenamento.
