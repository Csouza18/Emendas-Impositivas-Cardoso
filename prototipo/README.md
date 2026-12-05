# Protótipo navegável (HTML/JavaScript)

Esta pasta guarda o **protótipo navegável** usado antes da implementação em Django.

## Por que ele existe

O desenvolvimento seguiu duas fases:

1. **Protótipo (Experiências Práticas 1 e 2, até 05/12/2026):** a partir do diagnóstico feito na Câmara Municipal de Cardoso em novembro/2026, as telas e os fluxos foram construídos e validados neste protótipo: menu, cadastro de emenda com PDF, lista, painel público com gráficos, usuários, senha provisória e troca de senha, e a carga das 9 emendas reais (LOA 2027).
2. **Implementação (a partir de 05/12/2026):** com o fluxo validado, o MVP foi implementado em Python/Django na raiz deste repositório, com testes automatizados e Integração Contínua.

Por isso o histórico de commits começa em 05/12/2026: o protótipo existia antes, mas ainda não estava sob controle de versão.

## Como abrir

Abra `index.html` no navegador (Chrome ou Edge), sem instalar nada. Os PDFs das emendas são lidos da pasta `../dados_iniciais/pdfs/`, então abra o arquivo dentro do repositório clonado.

Usuários de demonstração: `admin@exemplo.com` / `admin1234` e `servidor@exemplo.com` / `demo1234`.

> No protótipo, os dados ficam salvos apenas no navegador (localStorage/IndexedDB) e o login é só demonstrativo. Na versão em Django, as senhas ficam no servidor com hash PBKDF2-SHA256.
