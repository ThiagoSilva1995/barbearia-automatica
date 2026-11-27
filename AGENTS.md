# Instruções para agentes

## Escopo e comunicação

- Responda sempre em português brasileiro.
- Execute somente o trabalho solicitado. Faça alterações pequenas e direcionadas, sem refatorações, renomeações, reorganizações ou atualizações de dependências não solicitadas.
- Preserve funcionalidades existentes. Problemas encontrados fora do escopo devem ser relatados, sem correção automática.
- Confirme o comportamento no código atual: comentários, documentação e nomes de funções podem não corresponder à implementação. Não invente funcionalidades nem considere um recurso ativo apenas porque existe um arquivo para ele.

## Arquitetura real

O projeto é um monólito Python com FastAPI, páginas Jinja2 renderizadas no servidor e APIs REST. Não há separação completa entre apresentação e negócio: routers também fazem consultas e alterações diretas no banco.

Tecnologias verificadas:

- FastAPI e Starlette; Uvicorn para servir a aplicação.
- SQLAlchemy 2 assíncrono, com `AsyncSession` e `async_sessionmaker`.
- SQLite com `aiosqlite` como padrão em `app/database.py`; caminho alternativo para PostgreSQL com `asyncpg` e `NullPool`.
- Pydantic 2 nos schemas de entrada e saída.
- Jinja2, HTML, JavaScript e CSS; Tailwind por CDN e Font Awesome nos templates base.
- HTTPX para comunicação com a Evolution API de WhatsApp.
- `pytz`, com uso de `America/Sao_Paulo` em horários e automações; também existem chamadas sem fuso explícito. Verifique cada caminho antes de alterar datas.
- Versões das dependências fixadas em `requirements.txt`.
- Dockerfile, Docker Compose e configuração de implantação em `fly.toml`.

Organização:

| Caminho | Responsabilidade |
| --- | --- |
| `app/main.py` | Instância FastAPI, middleware de sessão, arquivos estáticos, registro de routers e inicialização das tarefas periódicas. |
| `app/database.py` | Engine, base declarativa, sessões e dependência `get_db`. |
| `app/config.py` | Declaração adicional de `DATABASE_URL`; confira os consumidores antes de alterar. |
| `app/models/` | Models SQLAlchemy e tabelas associativas. |
| `app/schemas/` | Contratos Pydantic, usados principalmente pelas APIs REST. |
| `app/routers/` | Endpoints HTML e JSON, autenticação, cadastros, agenda, relatórios, fila, notificações e auditoria. |
| `app/services/` | Serviços de agendamento, cadastro, pagamento/estoque, WhatsApp, lembretes, fila, notificações e auditoria. |
| `app/utils/` | Geração de horários, filtragem de conflitos, telefone e formatação de nomes. |
| `app/templates/` | Templates administrativos e públicos; parte relevante do JavaScript está embutida nesses arquivos. |
| `app/static/` | Manifesto, CSS e `js/notificacoes.js`. |
| `app/core/logging_config.py` | Configuração de logs. |
| `migrar_*.py`, `app/atualizar_tabelas.py` | Scripts de evolução do banco; não executar sem autorização explícita. |
| `iniciar_sistema.py`, `app/services/seed_data.py` | Inicialização/inserção de dados; não são verificações sem efeitos colaterais. |

Os models existentes incluem `Cliente`, `Barbeiro`, `Servico`, `Produto`, `Agendamento`, `Configuracao`, `BloqueioHorario`, `FilaEspera`, `Notificacao` e `AuditoriaAgendamento`.

`Agendamento` relaciona cliente e barbeiro e possui relações muitos para muitos com serviços e produtos. `agendamento_produto` registra quantidade. A restrição única de barbeiro/data/hora não garante ausência de sobreposição entre intervalos. Há cascatas de exclusão de clientes para agendamentos e de agendamentos para notificações; avalie esses efeitos antes de qualquer alteração.

## Fluxos existentes

### Autenticação

- `app/routers/auth.py` implementa `/login`, `/logout` e `/home`.
- O login recebe o campo `senha` e grava `is_logged`, `user_role` e `user_name` na sessão. Os papéis existentes são `admin`, `recepcao` e `super_admin`.
- A senha administrativa é consultada em `Configuracao.admin_senha`, com fallback para variável de ambiente e valor padrão no código. Os demais perfis são comparados com variáveis de ambiente. Não reproduza valores de credenciais em respostas ou documentação.
- As sessões usam `SessionMiddleware`. Não há autenticação JWT implementada nesse fluxo, apesar de haver bibliotecas relacionadas nas dependências.
- O cliente acessa `/cliente`, envia telefone para `/cliente/acessar` e é localizado por sufixo normalizado. O cadastro ocorre em `/cliente/cadastrar`; a sessão usa `cliente_id` e `cliente_nome`. O acesso atual não comprova posse do telefone.
- As verificações de autorização não são uniformes entre endpoints. Não presuma que esconder um botão ou proteger `/home` protege as demais rotas. Alguns endpoints aceitam apenas `admin`, mesmo quando a interface mostra opções a `super_admin`.

### Agendamento e pagamento

- Área pública: `/cliente/agendar` consulta profissionais, serviços e horários. O JavaScript de `cliente/agendar.html` usa `fetch` para obter HTML atualizado e substituir a área de horários.
- A geração de slots e a filtragem ficam em `app/utils/horarios.py`, considerando expediente, bloqueios por data, regras de fim de semana, duração e conflitos.
- `/cliente/agendar/confirmar` constrói `AgendamentoCreate` e chama `criar_agendamento` em `app/services/agendamento_service.py`. A duração é calculada a partir dos serviços.
- Consulta, edição e cancelamento públicos usam `/cliente/meus-agendamentos`, `/cliente/editar/{agendamento_id}` e `/cliente/cancelar/{agendamento_id}`.
- Área administrativa: `app/routers/agenda.py` implementa `/agendamentos`, `/marcar-horario`, `/editar-agendamento/{agendamento_id}`, `/remover-agendamento/{agendamento_id}` e `/confirmar-pagamento/{agendamento_id}`.
- A criação administrativa passa `ignorar_regras_horario=True`, permitindo horários fora do expediente e domingos. Preserve essa exceção de negócio, salvo pedido explícito para alterá-la.
- `confirmar_pagamento_e_baixar_estoque` atualiza serviços, duração, produtos/quantidades e estoque, e marca `pago` e `is_confirmed`. É um registro interno de pagamento, sem gateway nesse fluxo.
- As APIs REST são registradas pelos routers com prefixos `/api/clientes` e `/api/agendamentos`. Não pressuponha que suas validações e efeitos colaterais sejam iguais aos das páginas.
- Existem diferenças entre geração de slots, validação ao salvar e edição: buffers, bloqueios, duração e expediente precisam ser verificados no caminho específico. A edição administrativa e o PUT da API não reutilizam integralmente a validação do serviço de criação.

### Notificações, WhatsApp e fila

- `app/services/whatsapp_service.py` envia mensagens pela Evolution API e gera links manuais de WhatsApp.
- O fluxo público tenta enviar mensagens de criação, alteração e cancelamento ao cliente e à barbearia. Há envios aguardados com `await` e outros disparados com `asyncio.create_task`; não trate todos como tarefas desacopladas da resposta.
- `NotificacaoService` persiste notificações internas. `app/routers/notificacoes.py` fornece endpoints sob `/notificacoes`, incluindo `/notificacoes/api/notificacoes`.
- `app/static/js/notificacoes.js` faz polling a cada três segundos para contador, lista e leitura. Esse fluxo não usa WebSocket.
- O `lifespan` inicia o loop de lembretes/aniversários e o verificador de expiração da fila. Os loops aguardam 60 segundos entre ciclos.
- `reminder_service.py` usa flags persistidas para lembretes aproximados de 24 horas, uma hora e 30 minutos, além do envio de aniversário.
- `FilaInteligenteService` contém criação de ofertas, aceite, recusa e expiração. `fila_espera.router` está registrado; não foi encontrada chamada de início da cascata nos fluxos ativos de edição/cancelamento. Não descreva a cascata como automaticamente integrada sem verificar os chamadores.
- Auditoria é implementada em model, serviço e router próprios; sua cobertura varia entre os caminhos de operação.

### Registro e recursos incompletos

- Confira sempre os `include_router` em `app/main.py`. No estado verificado, `admin_bloqueios.py`, `fila_manual.py` e `web_pages_old.py` não são registrados ali; `admin.py` contém apenas um router vazio.
- A página de notificações procura a chave de sessão `user`, diferente das chaves gravadas pelo login, e referencia `notificacoes.html`, ausente nos templates verificados.
- A fila manual referencia os templates ausentes `agendamentos/confirmar_fila.html` e `agendamentos/fila_sucesso.html`.
- Não registre routers, restaure recursos antigos ou crie templates ausentes como efeito incidental de outra tarefa.

## Preservação de contratos

- Preserve caminhos de rotas, métodos HTTP, parâmetros de path/query, nomes de endpoints, redirecionamentos e códigos de resposta, salvo autorização específica para mudar o contrato.
- Preserve IDs HTML, atributos `name`, seletores, classes usadas pelo JavaScript, ações dos formulários e atributos `data-*`. Antes de alterar um elemento, procure seus consumidores nos templates, CSS e JavaScript.
- Preserve os nomes atuais dos campos, inclusive diferenças entre formulários (`servico`, `barbeiro`, `cliente`) e schemas (`servico_ids`, `barbeiro_id`, `cliente_id`).
- Preserve models, nomes de tabelas/colunas, chaves, relacionamentos, flags e formatos persistidos. Não renomeie ou remova estruturas por parecerem redundantes.
- Preserve schemas de entrada/saída, aliases, tipos, formatos de datas/horas, listas, nulabilidade e comportamento documentado da API. Confira também a serialização ORM e os consumidores reais.
- Verifique precedência entre rotas dinâmicas e estáticas antes de mexer no registro ou na ordem das declarações.
- Preservar contratos não significa corrigir silenciosamente defeitos conhecidos: informe o problema e trate somente o que estiver no escopo autorizado.

## Antes de alterar código

1. Leia os arquivos envolvidos e procure definições, imports, chamadores e consumidores, preferencialmente com `rg`.
2. Confira as dependências e versões em `requirements.txt` e os recursos disponíveis no ambiente. Não adicione pacotes nem atualize versões sem necessidade e autorização no escopo.
3. Mapeie impactos em routers, serviços, schemas, models, templates, JavaScript, pagamento/estoque, auditoria, notificações e tarefas periódicas.
4. Revise os limites de transação: `get_db` faz commit ao final quando nenhuma exceção chega à dependência; serviços também fazem commits próprios. Uma exceção capturada na rota pode deixar alterações pendentes. Evite persistência parcial.
5. Avalie concorrência, cascatas, carregamento assíncrono de relacionamentos e fusos horários quando afetados.
6. Implemente a menor mudança suficiente e confira o diff ou o conteúdo dos arquivos alterados antes de concluir.

## Banco, ambiente e segredos

- Não modifique banco de dados, esquema, registros, migrações, variáveis de ambiente ou arquivos sensíveis sem autorização explícita. Isso inclui `.env`, credenciais, chaves e configurações que contenham segredos.
- Nunca exponha segredos de arquivos `.env`, nem em respostas, logs, comandos exibidos, exemplos, documentação ou diffs. Evite imprimir seu conteúdo; quando necessário, confira apenas nomes de variáveis e presença, sem valores.
- Não copie credenciais literais encontradas no código ou na configuração para novos arquivos. Use referências aos nomes das variáveis.
- Não execute scripts de inicialização, seed, migração ou comandos destrutivos como forma de teste.
- Iniciar a aplicação não é uma ação somente de leitura: o `lifespan` chama `create_all` e inicia robôs capazes de enviar WhatsApp. Imports também podem configurar logs. Planeje verificações sem atingir banco real ou integrações externas.
- Para testes com escrita, use exclusivamente ambiente isolado explicitamente autorizado; não altere `.env` nem use dados reais para prepará-lo.

## Testes e entrega

- Execute as verificações relevantes à mudança, respeitando as restrições de banco, ambiente e integrações. Para uma alteração apenas documental, revise conteúdo, referências e escopo dos arquivos, sem iniciar o servidor.
- Antes de escolher comandos, verifique se há interpretador, dependências, testes e configuração disponíveis; não invente um comando de testes do projeto.
- `teste_rapido_24h.py` altera `app/services/reminder_service.py`; não o execute como teste automatizado ou verificação sem escrita.
- Para mudanças de comportamento, verifique os cenários pertinentes: sucesso, entrada inválida, autorização, conflito, duração, pagamento/estoque, resposta da API e interação com o template/JavaScript afetado.
- Use mocks ou substitutos isolados para WhatsApp; não envie mensagens reais para validar código sem autorização explícita.
- Informe o que mudou, quais verificações foram executadas, seus resultados e limitações. Diferencie testes executados de revisão estática. Se não puder testar, explique o impedimento sem declarar sucesso.
