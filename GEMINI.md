# Diretrizes do Projeto - Gemini CLI

Este arquivo define as regras e diretrizes para a interação dos agentes de IA com este repositório.

## 1. Idioma
- **Regra:** Todas as respostas, explicações, comentários de código (quando solicitados) e interações devem ser realizados obrigatoriamente em **português brasileiro (pt-BR)**.

## 2. Coordenação de Agentes e Histórico
- **Referência Principal:** [docs/COORDENACAO_AGENTES.md](docs/COORDENACAO_AGENTES.md)
- **Regra:** O agente deve ler e respeitar integralmente o histórico de coordenação, decisões técnicas e planos de ação registrados no arquivo de coordenação.
- **Protocolo de Edição:**
    - Antes de editar arquivos compartilhados ou sensíveis, verifique o estado de liberação no documento de coordenação.
    - Siga o padrão de registro (Backend/Frontend, Estado, Parecer) para manter a rastreabilidade das alterações.
    - Preserve os contratos de API (URLs, métodos HTTP, parâmetros e payloads) e seletores de DOM/IDs de templates, exceto quando houver instrução explícita em contrário no histórico.
- **Restrições de Ambiente:**
    - Não execute `git push` ou comandos de deploy.
    - Validações devem ser feitas preferencialmente em ambiente local/descartável conforme as diretrizes de teste do projeto.

## 3. Estilo e Convenções
- Siga as convenções de código já estabelecidas no projeto (Python/FastAPI no backend, Jinja2/JavaScript no frontend).
- Mantenha a documentação atualizada conforme novas funcionalidades ou correções forem implementadas.
