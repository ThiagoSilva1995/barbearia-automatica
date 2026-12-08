# Coordenação entre Frontend e Backend

## Solicitações ao Backend

### `/admin/bloqueios`

- **Situação atual** — o menu exibe Bloqueios para `admin` e `super_admin`. O router existente aceita apenas `admin` e ainda está fora do registro em `app/main.py`.
- **Backend** — avaliar o registro do router e confirmar os perfis autorizados a listar, cadastrar e remover bloqueios. Confirmar as rotas, os métodos e os campos do formulário que a interface deve preservar.
- **Frontend** — após o aceite, alinhar a visibilidade do link aos perfis autorizados e revisar o formulário e a lista em `app/templates/admin/bloqueios.html`.
- **Confirmação do Backend** — leitura e aceite pendentes. Registrar aqui a decisão sobre os perfis e o contrato da tela.

### `/notificacoes`

- **Situação atual** — “Ver todas” aponta para uma rota registrada. A página consulta a chave de sessão `user` e referencia `notificacoes.html`, que está ausente.
- **Backend** — confirmar os perfis autorizados, a regra de sessão e os dados disponibilizados ao template. Informar quais ações existentes a página poderá usar e suas respostas esperadas.
- **Frontend** — após o aceite e a definição do contrato, preparar o template e revisar o link “Ver todas” e o feedback das ações no sino.
- **Confirmação do Backend** — leitura e aceite pendentes. Registrar aqui a regra de acesso, os dados e as ações disponíveis.

## Edição de arquivos

Antes de iniciar, cada agente registra o arquivo, o responsável e o estado da edição. Ao terminar, atualiza o estado para **Liberado**.

| Arquivo | Responsável pela alteração | Estado |
| --- | --- | --- |
| `app/main.py` | Backend, se aprovar o registro do router | Alterações locais detectadas. Disponibilidade a confirmar. |
| `app/routers/admin_bloqueios.py` | Backend, se precisar ajustar a integração | Disponibilidade a confirmar. |
| `app/routers/notificacoes.py` | Backend, se precisar ajustar a integração | Disponibilidade a confirmar. |
| `app/templates/base.html` | Frontend | Início pendente de aceite e confirmação de disponibilidade. |
| `app/templates/admin/bloqueios.html` | Frontend | Início pendente de aceite e confirmação de disponibilidade. |
| `app/templates/notificacoes.html` | Frontend | Criação pendente de aceite e definição do contrato. |
| `app/static/js/notificacoes.js` | Frontend, após liberação | Alterações locais detectadas. Disponibilidade a confirmar. |

O Frontend aguarda o aceite registrado pelo Backend e a autorização do usuário para implementar. As alterações em Python ficam a cargo do Backend. A validação deve ocorrer fora de produção, sem deploy ou `git push`.


## Parecer do Backend - 2026-11-20

**Estado: leitura técnica concluída; implementação NÃO autorizada nesta revisão.** Este acréscimo atualiza o estado de leitura das solicitações acima e preserva integralmente o registro original do Frontend. As confirmações de permissões e de disponibilidade continuam pendentes de decisão do usuário. O aceite da análise não libera implementação por nenhum dos agentes.

Repositório verificado: `C:\projetos\barbearia-automatica-git`, branch `preparacao/ambiente-seguro`. Análise estática dos arquivos atuais, sem iniciar servidor, acessar dados reais, registrar routers ou executar ações de limpeza/exclusão.

### 1. Coordenação e arquivos compartilhados

O `git status` foi conferido antes desta atualização. Há alterações locais preexistentes em `app/main.py` e `app/static/js/notificacoes.js`; `app/core/auth.py` ainda está sem rastreamento. Também foi detectada alteração em `app/templates/cliente/agendar.html`, que não foi editado pelo Backend nesta revisão. Não atribuir autoria apenas pelo status do Git: confirmar a disponibilidade com o usuário e o Frontend antes de editar.

| Arquivo ou grupo | Situação nesta revisão | Condição para futura alteração |
| --- | --- | --- |
| `docs/COORDENACAO_AGENTES.md` | Backend: acréscimo documental; **Liberado** ao concluir este registro. | Preservar as entradas de ambos os agentes e reler antes de escrever. |
| `app/main.py`, `app/core/auth.py` | Somente leitura; existem mudanças anteriores de autenticação. | Coordenar com o usuário; preservar os `include_router` e as dependências já acrescentadas. |
| `app/routers/admin_bloqueios.py`, `app/routers/notificacoes.py`, `app/services/notificacao_service.py` | Somente leitura; nenhuma correção destas solicitações foi aplicada. | Backend, após aprovação de papéis, contratos e disponibilidade. |
| `app/templates/base.html`, `app/templates/admin/bloqueios.html`, `app/templates/notificacoes.html` | Sem edição pelo Backend nesta revisão; responsabilidades do Frontend registradas acima permanecem. | Frontend, somente após autorização do usuário e confirmação dos contratos. |
| `app/static/js/notificacoes.js` | Somente leitura; há correções anteriores de renderização segura. | Confirmar disponibilidade; preservar `textContent`, criação de elementos e `obterLinkSeguro`. Não reintroduzir HTML dinâmico com dados da API. |

A indicação **Liberado** do documento não libera os arquivos de aplicação. Nenhum arquivo compartilhado de código deve ser alterado com base apenas neste parecer.

### 2. `/admin/bloqueios`: situação verificada e contrato atual

Fontes: `app/main.py` (registro dos routers), `app/routers/admin_bloqueios.py` (`listar_bloqueios`, `adicionar_bloqueio`, `remover_bloqueio`), `app/models/bloqueio.py`, `app/templates/admin/bloqueios.html`, `app/templates/base.html` e `app/utils/horarios.py` (`_obter_periodos_funcionamento`).

- O router existe, mas não é incluído em `app/main.py`. As rotas abaixo são declarações no arquivo; não estão publicadas pela aplicação atual.
- As três funções exigem `is_logged` e `user_role == "admin"`. O menu, no desktop e no mobile, mostra o link para `admin` e `super_admin`. Registrar o router sozinho não resolve essa divergência.
- A página recebe `request` e `bloqueios`, ordenados por `BloqueioHorario.data`. Não há endpoint de edição declarado nesse router.

| Método e URL declarados | Contrato que deve ser preservado |
| --- | --- |
| `GET /admin/bloqueios` | Template `admin/bloqueios.html`; contexto `request`, `bloqueios`. |
| `POST /admin/bloqueios/adicionar` | Formulário: `data`, `tipo`, `inicio_m`, `fim_m`, `inicio_t`, `fim_t`, `motivo`. `data` e `tipo` são obrigatórios na assinatura; os demais são opcionais. |
| `GET /admin/bloqueios/remover/{id}` | Parâmetro de path chamado `id`; remoção por GET no código existente. Sucesso redireciona para `/admin/bloqueios?msg=removido`, com 303. |

O cadastro converte `data` como `YYYY-MM-DD` e horários como `HH:MM`. Os nomes persistidos dos horários são `horario_inicio_manha`, `horario_fim_manha`, `horario_inicio_tarde`, `horario_fim_tarde`; não renomear os campos do formulário para esses nomes. A data possui restrição única. Valores usados pela interface e pelo cálculo de horários: `FECHADO`, `SO_MANHA`, `SO_TARDE`, `PERSONALIZADO`.

Preservar os IDs `tipo-bloqueio` e `campos-personalizados`, a função `toggleHorarios()`, o `onchange`, os nomes dos campos e as ações dos formulários/links. O botão de retorno usa `/admin/configuracoes`; verificar sua compatibilidade com os papéis aprovados antes de mudar navegação.

#### Riscos e dependências de Bloqueios

| Prioridade | Evidência e consequência | Arquivos envolvidos |
| --- | --- | --- |
| Alta | Router não registrado: o menu oferece uma funcionalidade sem rota ativa. | `app/main.py`, `app/routers/admin_bloqueios.py`, `app/templates/base.html`. |
| Alta | `adicionar_bloqueio` captura qualquer exceção, não faz rollback e termina com `msg=sucesso`. Uma entrada inválida pode aparentar sucesso; uma data duplicada também pode deixar a sessão em falha para o commit final de `get_db`. | `app/routers/admin_bloqueios.py`, `app/database.py`, `app/models/bloqueio.py`. |
| Alta | `tipo` é uma string sem validação dos quatro valores. Não há conferência de pares início/fim, ordem dos horários ou sobreposição entre turnos. O gerador pode ignorar um período inválido; tipos desconhecidos seguem o expediente base. | `adicionar_bloqueio`, `_obter_periodos_funcionamento`. |
| Alta | A remoção altera dados por GET. O `confirm()` da interface não protege o servidor contra uma chamada direta. A decisão sobre proteção CSRF e eventual mudança de método precisa ser aprovada; não trocar GET por POST automaticamente. | `remover_bloqueio`, `admin/bloqueios.html`. |
| Média | `super_admin` vê o menu, mas é recusado pelas verificações locais. Usar só a dependência ampla `require_staff_page` e retirar o filtro local abriria acesso também à recepção. | `app/core/auth.py`, router e `base.html`. |
| Média | O texto permite deixar um turno vazio, mas `toggleHorarios()` torna os quatro horários obrigatórios em `PERSONALIZADO`. Isso impede selecionar apenas um turno personalizado. | `admin/bloqueios.html`. |
| Alta | Cadastrar um bloqueio não consulta, cancela ou remarca reservas existentes. O fluxo administrativo mantém a exceção de agendar fora do expediente. Não apresentar o bloqueio como cancelamento automático ou impedimento de todas as operações administrativas. | Router de bloqueios, `app/utils/horarios.py`, `app/services/agendamento_service.py`. |

**Decisão de papéis pendente:** hoje o código do router aceita apenas `admin`. Proposta para avaliação: permitir `admin` e `super_admin` nas três ações, conservando a recepção fora dessa gestão, em acordo com o menu atual. Alternativa: conservar apenas `admin` e ajustar a visibilidade do menu. O usuário deve escolher antes de qualquer alteração; nenhuma ampliação de permissão foi aplicada.

**Plano, somente após autorização:**

1. Confirmar papéis, política para reservas já existentes e contrato de erro/redirecionamento. As recusas locais usam `RedirectResponse` sem status explícito; os sucessos de cadastro/remoção usam 303. Não padronizar códigos silenciosamente.
2. Backend preparar uma autorização central restrita aos papéis aprovados; alinhar as checagens locais para não manter filtros contraditórios. Tratar rollback, duplicidade de data, tipos e intervalos inválidos, preservando URLs, métodos, campos e modelos até decisão específica sobre remoção/CSRF.
3. Revisar a consistência entre salvar bloqueios e confirmar reservas concorrentes. Um bloqueio não deve apagar agendamentos como efeito incidental dessa integração.
4. Só então registrar o router em `app/main.py`, com as dependências adequadas. Frontend ajustar menu, obrigatoriedade por turno e feedback de erro/sucesso de acordo com o contrato aprovado.

### 3. `/notificacoes`: acesso, dados e ações existentes

Fontes: `app/main.py`, `app/core/auth.py` (`require_notifications_access`), `app/routers/auth.py` (chaves gravadas no login), `app/routers/notificacoes.py`, `app/services/notificacao_service.py`, `app/models/notificacao.py`, `app/static/js/notificacoes.js` e `app/templates/base.html`.

- O router está registrado com `require_notifications_access`. A regra atual exige `is_logged is True` e um papel de `admin`, `recepcao` ou `super_admin`; chamadas HTML sem essa sessão são redirecionadas a `/login` com 303 e APIs sem sessão válida recebem 401.
- A URL da página declarada é `GET /notificacoes/`. O menu e o JavaScript usam `/notificacoes`; conferir o comportamento da barra final, preservando os links até decisão de contrato.
- `notificacoes_page` faz uma segunda verificação de `request.session["user"]`. O login grava `is_logged`, `user_role` e `user_name`, não `user`. Assim, a sessão administrativa normal retorna ao login mesmo após passar pela autorização central.
- A página aponta para `app/templates/notificacoes.html`, ausente na árvore verificada. Uma sessão que passe pela checagem adicional ainda encontraria o template ausente.
- O contexto declarado é `request`, `notificacoes` e `user`. A lista usa os objetos ORM `Notificacao`, limitada a 100 na página e ordenada por criação decrescente pelo serviço. Não há paginação por offset/cursor implementada nesse fluxo.

**Proposta mínima de integração, ainda não implementada:** conservar a regra central dos três papéis para leitura, remover a dependência de `user` para autenticação e manter compatibilidade das chaves de contexto. Para apresentação, o Frontend pode usar `request.session.get("user_name")` e `request.session.get("user_role")`, como as páginas existentes. Não introduzir JWT, outro login ou uma nova estrutura de sessão como parte dessa tela. O papel para excluir/limpar precisa de confirmação específica: atualmente os três papéis conseguem chamar essas ações.

#### Contratos JSON atuais

Todos os caminhos da tabela já pertencem ao router registrado. São contratos observados, não autorização para executá-los com dados reais.

| Método e URL | Entrada e resposta observadas |
| --- | --- |
| `GET /notificacoes/api/notificacoes` | Query `limite=10`, `apenas_nao_lidas=false`, `tipo` opcional. Resposta normal: `sucesso: true`, `notificacoes: [...]`; erro capturado pela rota: `sucesso: false`, `erro`. |
| `GET /notificacoes/api/notificacoes/nao-lidas` | Resposta normal: `sucesso: true`, `count`. Erro capturado pela rota: `sucesso: false`, `count: 0`. |
| `POST /notificacoes/api/notificacoes/{notificacao_id}/ler` | Sem corpo obrigatório; sucesso com `sucesso: true` e `mensagem`. Se o serviço retornar falso, a rota usa HTTP 400; exceção não tratada no serviço resulta em 500. |
| `POST /notificacoes/api/notificacoes/ler-todas` | Sem corpo obrigatório; `sucesso: true`, `mensagem`; falha usa 400 ou 500 conforme o caminho atual. |
| `DELETE /notificacoes/api/notificacoes/{notificacao_id}` | `sucesso: true`, `mensagem`; falha usa 400 ou 500 conforme o caminho atual. Não há distinção confiável de ID inexistente no serviço. |
| `POST /notificacoes/api/notificacoes/limpar-antigas` | Query `dias=30`; resposta normal: `sucesso: true`, `mensagem`, `quantidade`; exceção capturada na rota usa 500. |

Os objetos da lista JSON contêm exatamente: `id`, `tipo`, `titulo`, `mensagem`, `icone`, `cor`, `link`, `agendamento_id`, `data_agendamento`, `lida`, `criada_em`, `lida_em`. Timestamps são serializados com `isoformat()` quando presentes. `data_agendamento` é string no formato `YYYY-MM-DD` no model e `agendamento_id` pode ser nulo; não construir links supondo que todo aviso possui um agendamento ativo. `dados_extra` existe como texto JSON no model, mas não é exposto por essa API de listagem.

A coleção é compartilhada: o model não possui destinatário/usuário e o serviço não filtra por quem está logado. Marcar todas como lidas afeta o conjunto compartilhado, não uma caixa individual. Uma personalização por usuário exigiria outro escopo e eventual autorização para alterar o modelo/banco.

#### Riscos e dependências de Notificações

| Prioridade | Evidência e consequência | Arquivos envolvidos |
| --- | --- | --- |
| Alta | Sessão `user` incompatível com o login e template ausente impedem usar a página completa. A API já tem autorização central; não remover essa proteção para fazer a tela funcionar. | `notificacoes_page`, `app/core/auth.py`, futuro `app/templates/notificacoes.html`. |
| Alta | Listagem, contador e limpeza capturam falhas no serviço e devolvem `[]`, `0` ou `0`. A rota pode responder sucesso com lista vazia ou contador zerado apesar de falha de banco. | `NotificacaoService.listar_notificacoes`, `contar_nao_lidas`, `limpar_notificacoes_antigas`, router. |
| Média | Marcar/excluir por ID retornam verdadeiro após executar SQL sem conferir linhas afetadas. Um ID inexistente pode receber `sucesso: true`. | `marcar_como_lida`, `excluir_notificacao`. |
| Alta | `limite` e `dias` não têm limites de domínio nas assinaturas. Um `dias` negativo coloca a data de corte no futuro e pode remover também notificações recentes. Definir limites antes de oferecer limpeza na interface. | `api_listar_notificacoes`, `api_limpar_antigas`, serviço de limpeza. |
| Alta | A recepção atualmente também pode excluir/limpar a coleção compartilhada. Confirmar essa política com o usuário antes de manter ou restringir ações destrutivas. | `require_notifications_access`, router e model. |
| Média | O JavaScript de marcar leitura/marcar todas não verifica `response.ok` nem o campo `sucesso` antes de redirecionar ou zerar o badge. Uma falha HTTP pode parecer sucesso. | `clicarNotificacao`, `marcarTodasComoLidas`. |
| Alta | Algumas respostas de erro incluem `str(e)`, que pode revelar detalhes internos. Planejar erro seguro ao cliente, preservando chaves e combinando qualquer mudança de status com os consumidores. | Router e serviço de notificações. |

Preservar os IDs `container-notificacao`, `sino-notificacao`, `notificacao-badge` e `notificacoes-dropdown`, os seletores usados pelo JavaScript, as URLs e os nomes de query/path. O polling atual ocorre a cada 3 segundos e o dropdown pede 10 avisos não lidos; não há WebSocket nesse fluxo. As correções anteriores de DOM seguro e de validação de links de mesma origem precisam permanecer.

**Plano, somente após autorização:**

1. Confirmar os três papéis para leitura e decidir quais podem excluir/limpar. Registrar qualquer mudança em relação ao acesso atual antes de implementá-la.
2. Backend alinhar a página à sessão já usada pelo sistema e confirmar o contexto acima com o Frontend. A checagem central deve continuar cobrindo página e APIs, com os códigos de autenticação já existentes.
3. Em tarefas pequenas e separadas, definir e tratar falhas reais do serviço, IDs inexistentes, limites de listagem/retensão e mensagens seguras, sem mudar os contratos JSON por efeito incidental da criação do template.
4. Frontend, após liberação, criar exatamente o template esperado e usar as ações existentes aprovadas. Conferir HTTP e `sucesso` antes de apresentar confirmação ou atualizar o badge. Não presumir entrega de WhatsApp ao ler esses avisos internos.

### 4. Testes planejados para essas integrações

Não foram criados ou executados novos testes das duas integrações nesta análise. Depois da aprovação, usar banco descartável, sessões fictícias e mocks de WhatsApp, sem iniciar o lifespan de produção.

- **Bloqueios:** router registrado apenas após autorização; matriz de acesso de visitantes, cliente, `recepcao`, `admin` e `super_admin`; recusa sem escrita; os quatro tipos; formato de data/hora; duplicidade por data; turnos vazios/pares incompletos; ordem/intervalos inválidos; rollback e mensagem de falha; remoção autorizada; manutenção das reservas existentes e da exceção administrativa de expediente; consumidores da agenda pública e IDs do formulário.
- **Notificações:** acesso HTML/JSON por papel; página renderizando com as chaves normais do login; lista vazia e com dados; retorno dos 12 campos; marcação individual/todas; ID inexistente; limites de `limite`/`dias`; falha de banco sem falso sucesso; erro seguro; coleção compartilhada; links e conteúdo tratados com segurança; badge conservado quando a operação falha; template e JavaScript com seletores preservados.
- **Validação conjunta:** revisar o diff de Backend e Frontend, testar o fluxo no ambiente local isolado e só então liberar os arquivos conforme a tabela de responsáveis. Nenhum deploy ou `git push` faz parte desse plano.

### 5. Estado do trabalho Backend anterior a esta solicitação

A proteção da exclusão de clientes contra pagamentos e gravações concorrentes já havia sido implementada antes do pedido de coordenação, em `app/services/coordenacao_agenda.py`, `app/services/admin_service.py`, `app/services/agendamento_service.py`, `app/routers/agenda.py` e `tests/test_auth_access.py`. A execução isolada que já estava em andamento terminou com **162 testes Python aprovados**, incluindo 12 novos. Esse resultado não equivale a validar as duas telas agora analisadas, nem substitui a revisão conjunta de futuras edições do Frontend.

Nenhum desses arquivos de código foi editado após o pedido de coordenação. A única edição desta revisão é o acréscimo neste documento. Não houve commit, `git push`, deploy, alteração de `.env`, migração ou acesso a produção. A integração real PostgreSQL/Python 3.11 e os conflitos ao aumentar duração no pagamento continuam pendentes.


## Trabalho Backend - 2026-11-21: aumento de duração no pagamento

O usuário autorizou continuar após a proposta de bloquear a confirmação quando o aumento da duração conflitar com outra reserva. Este registro trata apenas dessa correção de Backend; as integrações de `/admin/bloqueios` e `/notificacoes` continuam sem autorização de implementação.

| Arquivo | Responsável | Estado |
| --- | --- | --- |
| `app/services/agendamento_service.py` | Backend desta sessão | **Em edição**: conferir o intervalo antes de alterar serviços, estoque e pagamento. |
| `tests/test_auth_access.py` | Backend desta sessão | **Em edição**: regressões do pagamento e concorrência com outras reservas. |
| `docs/COORDENACAO_AGENTES.md` | Backend desta sessão | Registro de início concluído; **Liberado** para leitura e acréscimos coordenados. |

Escopo combinado: validar o intervalo final quando a duração calculada aumentar; ignorar o próprio agendamento; comparar somente reservas do mesmo profissional; permitir término exatamente no início do próximo atendimento. Pagamento sem aumento e redução de duração mantêm o comportamento anterior. A conferência usa data e hora, inclusive em intervalos que atravessam datas, sem alterar o gerador global de slots. As exceções administrativas de expediente, domingos e ausência de buffer de limpeza no pagamento continuam preservadas.

A recusa deve usar o tratamento de erro já existente no painel e na API, com rollback, sem novos campos, mudanças de rotas, templates, JavaScript, banco, migrações ou `.env`. Testes usarão apenas dados fictícios, banco descartável e integrações simuladas. Antes de concluir, registrar o resultado e liberar os dois arquivos de código. Não haverá commit, push ou deploy.

## Frontend - visual do agendamento público - 2026-11-21

| Arquivo | Responsável | Estado |
| --- | --- | --- |
| `app/templates/cliente/base_cliente.html` | Frontend | **Liberado** após ajuste de zoom, cabeçalho e espaçamento. |
| `app/templates/cliente/agendar.html` | Frontend | **Liberado** após ajuste de contraste, hierarquia e grade de horários. |

Validação em memória com Jinja2 e dados fictícios em três estados: sem serviço, sem vagas e com horário selecionado. IDs, nomes dos campos e contrato do formulário conferidos. A visualização em navegador ficou pendente por falha de conexão com o navegador integrado.

## Frontend - visual da lista e da edição de agendamentos do cliente

| Arquivo | Responsável | Estado |
| --- | --- | --- |
| `app/templates/cliente/base_cliente.html` | Frontend | **Liberado** após permitir largura maior apenas na lista. |
| `app/templates/cliente/meus_agendamentos.html` | Frontend | **Liberado** após ajustar cartões, estados e ações. |
| `app/templates/cliente/editar_agendamento.html` | Frontend | **Liberado** após alinhar o formulário ao visual do agendamento público. |

Validação em memória com Jinja2 e dados fictícios para lista vazia, erro, agendamentos futuro, pago e passado, e edição com e sem horário sugerido. Links de ação, nomes dos campos e seleção atual conferidos. A visualização em navegador ficou pendente por falha de conexão com o navegador integrado.

## Frontend - visual da agenda administrativa

| Arquivo | Responsável | Estado |
| --- | --- | --- |
| `app/templates/agendamentos/agendamentos.html` | Frontend | **Liberado** após ajustar filtros, cartões e tabela. As condições das ações em agendamentos pagos foram preservadas. |

Validação em memória com Jinja2 e dados fictícios para agenda vazia, filtros, status, ações, aniversários e destaque. Os blocos JavaScript e os atributos `onclick` foram comparados com a versão anterior. A visualização ficou pendente por falha de conexão com o navegador integrado.

### Cartões compactos para dias com mais agendamentos

`app/templates/agendamentos/agendamentos.html` — Frontend, **Liberado** após compactar os cartões no celular e no tablet. A renderização Jinja2 com 20 marcações fictícias confirmou a ordem dos cartões, a presença dos dados e as ações esperadas para cada status. A conferência visual no navegador segue pendente.

### Atalhos por período na agenda

`app/templates/agendamentos/agendamentos.html` — Frontend, **Liberado** após agrupar os cartões da listagem filtrada por período e incluir atalhos para os grupos. Validação em Jinja2 com 20 marcações fictícias, transições às 12h e 18h e resultados com lista vazia ou uma única marcação. A conferência visual no navegador segue pendente.

## Conclusão Backend - 2026-11-21: duração no pagamento

A correção autorizada foi concluída em `app/services/agendamento_service.py`. Quando a duração calculada aumentar, o pagamento verifica o intervalo completo contra outras reservas do mesmo profissional antes de alterar serviços, produtos, estoque ou flags. O próprio agendamento é excluído da consulta. A comparação considera datas e segundos, inclusive reservas que atravessam a meia-noite. A validação ocorre sob os bloqueios já usados pelas gravações da agenda; conflito gera `ValueError` e rollback.

Permanecem os contratos existentes: painel redireciona com HTTP 303 e query `erro`; API de pagamento responde HTTP 400 com `detail`. Horários adjacentes, outro profissional, domingos e horários fora do expediente continuam permitidos quando não há conflito. Pagamentos sem aumento e com redução de duração conservam o comportamento anterior, inclusive diante de sobreposições preexistentes.

| Arquivo | Responsável | Estado atual, substituindo o registro de início |
| --- | --- | --- |
| `app/services/agendamento_service.py` | Backend desta sessão | **Liberado** após implementação e testes. |
| `tests/test_auth_access.py` | Backend desta sessão | **Liberado** após inclusão de 14 regressões e execução da suíte completa. |
| `docs/COORDENACAO_AGENTES.md` | Compartilhado | **Liberado** para acréscimos coordenados; todos os registros anteriores, inclusive os novos do Frontend, preservados. |

Validação executada na cópia `C:/projetos/barbearia-automatica-git`, branch `preparacao/ambiente-seguro`: `.\.venv\Scripts\python.exe -B -m unittest discover -s tests` terminou com **176 testes aprovados em 324,843 segundos**. A reprodução anterior à correção confirmou pagamento indevido com HTTP 200 em vez de recusa. O resultado final inclui testes de painel/API, conservação de estoque/associações/flags no erro, rollback em chamada direta, horários adjacentes, profissionais diferentes, domingos, redução/manutenção da duração, segundos, virada de dia e concorrência entre pagamento e criação nas duas ordens. Bancos descartáveis, dados fictícios, rede externa bloqueada e integrações simuladas; nenhum servidor real ou lifespan de produção foi iniciado. Houve avisos de depreciação já existentes do Pydantic e de templates. `git diff --check` não apontou problemas.

Limitações: não foi executada integração com PostgreSQL real nem com Python 3.11. A nova conferência de datas é específica do aumento no pagamento; o verificador geral `_checar_conflito` de criação/remarcação ainda filtra a mesma data. Tratar conflitos entre datas nesses outros caminhos exige tarefa própria. Não houve teste visual em navegador nesta etapa.

### Dependência para o Frontend: erro na confirmação de pagamento

**Pendência identificada, sem edição de interface:** `confirmar_pagamento_action`, em `app/routers/agenda.py`, devolve erros para `/confirmar-pagamento/{id}?erro=...`. O template `app/templates/agendamentos/confirmar_pagamento.html` e o `base.html` usado por ele não exibem essa query. Assim, o Backend recusa corretamente o conflito, mas o usuário retorna ao formulário sem ver a explicação.

Recomenda-se combinar com o usuário e reservar o template antes de editá-lo. O Frontend poderá exibir a mensagem de `erro` com escape HTML, preservando formulário, IDs, nomes dos campos, seletores e redirecionamento atuais. Não usar HTML não escapado para o texto recebido pela URL. A API já entrega a explicação em `detail`. Esta anotação não autoriza mudanças automáticas em arquivos compartilhados.

Para rollback desta correção, reverter somente os trechos adicionados para validação da duração no serviço e os 14 testes correspondentes, preservando as correções anteriores e o trabalho do Frontend. Não há alteração de esquema nem migração a desfazer. Revisar o diff seletivamente; não restaurar arquivos inteiros nem descartar outras alterações locais.

Nesta etapa foram editados somente o serviço, o arquivo de testes e este documento. Não houve commit, push, deploy, alteração de `.env`, banco persistente, migração ou produção, nem envio real de WhatsApp. As correções de `/admin/bloqueios` e `/notificacoes` permanecem apenas planejadas.

## Backend - 2026-11-21: validação PostgreSQL e Python 3.11

O usuário autorizou avançar a partir do ponto 1. Esta etapa prepara e executa validações em Python 3.11 e PostgreSQL descartável, sem usar o Compose existente, bancos persistentes, credenciais reais ou `.env`. O Docker Desktop foi iniciado e o Python 3.11.15 foi localizado. O ambiente separado fica em `.venv/compat311`, já excluído do Git por `.venv/`. A imagem PostgreSQL escolhida é `postgres:15-alpine`, conforme o Compose do projeto; isso não confirma a versão do banco de produção.

| Arquivo | Responsável | Estado |
| --- | --- | --- |
| `tests/run_postgresql_validation.py` | Backend desta sessão | **Em edição**: novo executor de integração com banco criado exclusivamente pelo próprio teste. |
| `docs/COORDENACAO_AGENTES.md` | Compartilhado | Registro de início; **Liberado** para acréscimos coordenados. |

Impactos previstos: apenas infraestrutura de testes e este registro; nenhuma mudança inicial no código de aplicação, contratos, templates ou dependências fixadas. A suíte existente continuará sendo executada sem alterações no novo Python. O executor PostgreSQL recusará conexões fornecidas por ambiente, criará seu próprio container local sem volume persistente, limitará a porta ao loopback e removerá somente o container que tiver criado. Os testes não iniciarão o lifespan da aplicação e bloquearão WhatsApp/rede externa no processo Python. Resultados e limitações serão registrados ao concluir.

As decisões de fluxo de autenticação do cliente, permissões das integrações e eventuais mudanças de modelo/banco continuam exigindo definição específica antes da implementação. A autorização de sequência não define essas regras automaticamente.

## Frontend - visual da confirmação de pagamento

`app/templates/agendamentos/confirmar_pagamento.html` — Frontend, **Liberado** após reorganizar a apresentação dos serviços, produtos e valores. A renderização em Jinja2 com dados fictícios confirmou pré-seleção, campos e limites das quantidades. A execução em Node.js confirmou subtotais e total ao trocar serviços e quantidades, com o script original preservado. A conferência visual no navegador e a exibição da mensagem de erro documentada pelo Backend seguem pendentes.

### Mensagem de recusa no pagamento

`app/templates/agendamentos/confirmar_pagamento.html` — Frontend, **Liberado** após exibir a mensagem já devolvida pelo Backend em um alerta acima do formulário. A renderização Jinja2 com dados fictícios confirmou ausência do alerta sem mensagem, exibição em caso de conflito e escape HTML. A conferência no navegador permanece pendente.

## Conclusão Backend - 2026-11-21: ponto 1 validado

Resultado real: **176 testes existentes aprovados em Python 3.11.15 (306,100s)** e **20 testes adicionais aprovados em PostgreSQL 15.18/Python 3.11.15 (30,737s)**. Os testes PostgreSQL observaram a espera da segunda transação em `pg_locks`, usando conexões independentes. Cobertura: criação duplicada/sobreposta/adjacente, remarcação, pagamento repetido, cancelamento, última unidade de estoque entre profissionais, ordem de produtos, aumento de duração, cascata de cliente, estado em cache, rollback e respostas reais de pagamento em HTML/API. Confirmada também a execução simultânea de profissionais diferentes sem exclusão global das gravações.

O container foi criado pelo executor em loopback, com dados em tmpfs e credenciais fictícias; foi removido no `finally`. A conferência posterior por label não encontrou containers da validação. Nenhum banco existente, Compose, `.env`, migração ou código de aplicação foi alterado para obter esses resultados. O workflow e a produção não foram executados. Isso confirma os cenários testados na versão local PostgreSQL 15.18; não confirma a versão ou configuração do banco de produção, que não foi acessado.

`tests/run_postgresql_validation.py` — Backend, **Liberado**. Execução separada da descoberta padrão: `.\.venv\compat311\Scripts\python.exe -B tests/run_postgresql_validation.py`. O executor exige Python 3.11, Docker Desktop local e a imagem `postgres:15-alpine` já disponível; não faz download automático nem aceita URL de conexão externa. Remover somente esse executor e o ambiente ignorado `.venv/compat311` reverte a infraestrutura adicionada, sem alterar a aplicação ou dados persistentes.

## Backend - ponto 2: acesso do cliente por telefone e nascimento

Decisão explícita do usuário: manter acesso rápido com **telefone e data de nascimento**, usando o campo já existente no cadastro; não criar senha adicional nem usar WhatsApp real. Foi informado ao usuário que data de nascimento é previsível e não comprova posse do telefone. Esta combinação não equivale a autenticação forte.

Impactos planejados: exigir os dois campos na entrada, validar telefone completo com DDD (com ou sem código 55 e formatação), comparar nascimento com o registro existente, recusar identificação ambígua e usar mensagem de erro genérica. O pré-cadastro continua disponível para telefone ainda não cadastrado; o cadastro correto continua abrindo a sessão do próprio novo cliente. Nenhum campo, tabela, índice, migração ou `.env` será alterado. Sessões antigas emitidas sem essa verificação precisarão de novo acesso; o Backend guardará somente ID, nome e marcador de autenticação, nunca a data de nascimento no cookie. A fila do cliente também exigirá o marcador, preservando a autorização por destinatário.

| Arquivo | Responsável | Estado |
| --- | --- | --- |
| `app/core/cliente_auth.py` | Backend desta sessão | **Em edição**: novo controle de sessão do cliente. |
| `app/routers/cliente_publico.py`, `app/routers/fila_espera.py` | Backend desta sessão | **Em edição**: validar credenciais e exigir a sessão verificada, preservando URLs e contratos restantes. |
| `tests/test_auth_access.py`, `tests/test_customer_auth.py`, `tests/run_postgresql_validation.py` | Backend desta sessão | **Em edição**: adaptar somente sessões fictícias válidas e acrescentar cenários do novo acesso. |
| `local_dev.py` | Backend desta sessão | **Em edição**: o smoke test fornecerá também o nascimento fictício; isolamento e `.env` preservados. |
| `app/templates/cliente/acesso.html` | Frontend | **Solicitação pendente**: acrescentar nascimento ao formulário conforme contrato abaixo; Backend não editará o template. |

### Solicitação ao Frontend: nascimento no acesso

O usuário aprovou telefone + nascimento nesta conversa. No formulário já existente, manter `POST /cliente/acessar`, o campo `telefone`, o campo oculto `redirect` e os seletores atuais. Acrescentar um campo obrigatório `name="data_nascimento"`, preferencialmente `type="date"`, enviando **YYYY-MM-DD**. Pode usar `autocomplete="bday"`. Não colocar a data em query string, localStorage, analytics ou logs. A página já renderiza a query `erro` com escape; manter esse comportamento. Não alterar o cadastro nem remover sua funcionalidade. Até alinhar formulário e Backend, o acesso apenas com telefone será recusado; não publicar versões desencontradas.

Após reservar o template neste documento, o Frontend pode implementar o campo no escopo explicitamente aprovado pelo usuário. A implementação da mensagem de recusa de pagamento já foi registrada pelo Frontend como liberada e será preservada.

Limitações a acompanhar: nascimento conhecido/adivinhado ainda permite acesso e não há, nesta tarefa, novo limitador distribuído de tentativas. O ponto 3 (conflitos entre datas em criação/remarcação) foi analisado, mas ainda não teve implementação iniciada; a resposta do usuário definiu primeiro o ponto 2.

## Frontend - visual de marcação e edição administrativas

| Arquivo | Responsável | Estado |
| --- | --- | --- |
| `app/templates/marcar_horario.html` | Frontend | **Liberado** após reorganizar os campos e destacar os serviços selecionados. |
| `app/templates/agendamentos/editar_agendamento.html` | Frontend | **Liberado** após aplicar o mesmo padrão visual, preservando os valores atuais do agendamento. |

A comparação dos formulários renderizados em Jinja2 com dados fictícios confirmou rotas, métodos, campos obrigatórios e valores selecionados, inclusive a hora atual fora da lista de sugestões na edição. A marcação mantém a exigência de uma hora sugerida, com prioridade da hora manual quando preenchida. A conferência visual no navegador segue pendente.

`app/templates/marcar_horario.html` — Frontend, **Liberado** após remover a opção de hora manual a pedido do usuário. A revisão estática confirmou que o formulário usa apenas a lista obrigatória `hora` e preserva `POST /marcar-horario`.

## Solicitação ao Backend - disponibilidade na marcação administrativa

- **Regra definida pelo usuário** — recepção e administração podem marcar ao longo do dia escolhido, inclusive fora do expediente oferecido aos clientes. O atendimento precisa caber sem sobreposição com reservas do mesmo barbeiro, considerando a duração dos serviços selecionados. As permissões já existentes da agenda devem ser preservadas.
- **Situação atual** — o GET de `/marcar-horario` calcula uma lista inicial para hoje, a cada 60 minutos, com duração padrão e sem filtrar pelo barbeiro. O formulário não atualiza a lista quando a seleção muda. A geração de sugestões administrativas aplica um intervalo padrão de 10 minutos e a gravação administrativa verifica conflitos sem esse intervalo.
- **Backend** — confirmar um contrato de consulta autenticada por data, barbeiro e serviços, com horários disponíveis em `HH:MM`. Indicar a granularidade disponível e alinhar o critério de disponibilidade com a validação administrativa ao salvar. Definir como a consulta trata atendimentos que cruzam a meia-noite em coordenação com o trabalho sobre conflitos entre datas. Preservar a exceção de expediente da administração e o `POST /marcar-horario`.
- **Frontend** — após aceite e confirmação do contrato, apresentar os horários no padrão visual da área do cliente e atualizar as opções quando a data, o barbeiro ou os serviços mudarem. Preservar o campo `hora` e os demais campos do envio atual. A interface continuará sem hora manual.
- **Estado** — dependência registrada, aceite do Backend e autorização para implementação pendentes. Nenhum arquivo de aplicação alterado neste registro.

### Complemento Backend ao formulário de acesso e pré-cadastro

A consulta de entrada comparará o telefone completo, com DDD, aceitando a representação nacional ou com prefixo 55. Não continuará autenticando por sufixos incompletos. No caminho de novo telefone, o Backend entrega ao template de cadastro `telefone` e **`data_nascimento` em YYYY-MM-DD**, ambos fornecidos pelo próprio visitante. Para evitar que o cliente digite o nascimento duas vezes, solicita-se ao Frontend também reservar `app/templates/cliente/cadastro.html` e preencher o valor inicial do campo existente `name="data_nascimento"` com esse contexto, mantendo escape HTML e todos os demais campos/contratos. Esse preenchimento é apresentação de dado que o próprio usuário acabou de informar; não buscar nem revelar nascimento de cliente existente.

As novas sessões usarão `cliente_id`, `cliente_nome` e `cliente_autenticado: true`. A data não será gravada no cookie. As demais rotas/ações de cadastro e de cliente continuam nos mesmos caminhos. Os testes positivos de sessão são adaptados explicitamente; os novos testes incluem a recusa das sessões antigas sem marcador.


## Backend — revisão de Bloqueios e Notificações em 21/11/2026

A revisão estática confirmou o parecer de 20/11. A integração das duas rotas permanece em planejamento. O Git indicou alterações locais em `app/main.py` e `app/static/js/notificacoes.js`, além de `app/core/auth.py` e deste documento sem rastreamento. Confirmar a disponibilidade desses arquivos com seus responsáveis antes de qualquer implementação.

### Bloqueios

- **Estado e contrato.** `app/routers/admin_bloqueios.py` declara `GET /admin/bloqueios`, `POST /admin/bloqueios/adicionar` e `GET /admin/bloqueios/remover/{id}`. O router está fora de `app/main.py`. As três ações exigem `admin`, enquanto `app/templates/base.html` exibe o link também para `super_admin`. A lista recebe `request` e `bloqueios`. Preservar os campos `data`, `tipo`, `inicio_m`, `fim_m`, `inicio_t`, `fim_t` e `motivo` de `app/templates/admin/bloqueios.html`.
- **Riscos.** O cadastro mascara falhas com redirecionamento de sucesso. Uma data duplicada pode deixar a sessão em falha por falta de rollback. A remoção altera dados por GET. O formulário exige os dois turnos no modo personalizado, embora a tela indique que um turno pode ficar vazio. Os bloqueios participam do cálculo do expediente público. O cadastro de bloqueio não modifica reservas existentes, e a marcação administrativa mantém sua exceção de expediente.
- **Plano.** Confirmar se `super_admin` poderá gerir bloqueios e alinhar menu e autorização sem incluir recepção. Definir o retorno para entrada inválida e data duplicada, validar tipos e intervalos e tratar rollback antes de registrar o router. A decisão sobre mudança de método e proteção contra CSRF deve ser coordenada com o Frontend. Revisar concorrência com reservas e testar papéis, validação, duplicidade e impacto na agenda pública. Arquivos de referência para a validação incluem `app/database.py`, `app/models/bloqueio.py`, `app/utils/horarios.py`, `app/routers/agenda.py` e `app/services/agendamento_service.py`.

### Notificações

- **Estado e contrato.** `app/main.py` registra o router com a autorização de `app/core/auth.py` para `admin`, `recepcao` e `super_admin`. Em `app/routers/notificacoes.py`, a página `GET /notificacoes/` exige também `user`, chave que o login não grava. O template `app/templates/notificacoes.html` está ausente. O contexto declarado inclui `request`, `notificacoes` (até 100 registros) e `user`. Para os dados de apresentação, a sessão existente oferece `user_name` e `user_role`. A tabela de contratos JSON do parecer anterior ainda descreve as ações disponíveis.
- **Riscos.** O estado de leitura é compartilhado e os três papéis podem excluir e limpar notificações. Falhas do serviço podem aparecer como sucesso com lista vazia, contador zerado ou limpeza de zero registros. O sino pode mostrar sucesso ao marcar leitura sem verificar o status HTTP e o campo `sucesso`.
- **Plano.** Alinhar a página à sessão existente em `app/routers/auth.py`, preservar a autorização central e combinar o contexto do novo template e o link «Ver todas» com o Frontend. Usar listagem, contador e marcação individual/coletiva com o contrato atual e feedback baseado na resposta. Confirmar a política de exclusão e limpeza antes de oferecer essas ações na página. Avaliar limites e comunicação de falhas em `app/services/notificacao_service.py`, com referência ao estado compartilhado em `app/models/notificacao.py`. Em `app/templates/base.html` e `app/static/js/notificacoes.js`, preservar seletores, polling e renderização segura. Testar sessão válida e ausente, acesso à URL do menu, estado vazio, falha e sincronização do contador.

As solicitações sobre disponibilidade na marcação administrativa e formulário de acesso do cliente permanecem nos registros anteriores com seus próprios estados. Esta etapa consistiu em conferência de arquivos e status do Git, sem execução de testes, servidor, deploy ou push e sem acesso a banco ou produção.

## Conclusão Backend - ponto 2: telefone e nascimento

Backend implementado, com **191 testes Python aprovados em Python 3.11.15 (177,290s)** e **22 testes PostgreSQL 15.18 aprovados (33,821s)**. Os 15 novos cenários de acesso cobrem credenciais ausentes/incorretas, sessão verificada, telefone com DDD/55, ausência de autenticação por fragmentos, cadastro, saída, sessões antigas, tipos inválidos e preservação do acesso administrativo. O PostgreSQL acrescentou verificação de nascimento correto/incorreto. Container removido ao terminar.

A identificação usa o **par telefone completo + nascimento**. Cadastros com mesmo telefone e nascimentos distintos podem acessar a própria identidade; duplicidade do mesmo par é recusada para evitar seleção arbitrária. O cadastro recebe o nascimento já informado para o preenchimento inicial pelo Frontend. A data não é guardada na sessão. O telefone apenas deixa de autenticar; sessões anteriores sem `cliente_autenticado: true` precisam de novo acesso. Não houve mudança de model, migração, banco persistente ou `.env`. A combinação continua sendo uma verificação simples com dado pessoal previsível, sem comprovação de posse do telefone nem novo limitador distribuído de tentativas.

**Liberados pelo Backend:** `app/core/cliente_auth.py`, `app/routers/cliente_publico.py`, `app/routers/fila_espera.py`, `local_dev.py`, `tests/test_auth_access.py` e `tests/test_customer_auth.py`. `tests/run_postgresql_validation.py` também passou e será reservado novamente abaixo para cenários entre datas. **Pendente com o Frontend:** os campos/preenchimentos de `app/templates/cliente/acesso.html` e `app/templates/cliente/cadastro.html`, conforme contrato registrado. Não publicar a mudança de autenticação sem os formulários alinhados. Nenhum template foi editado pelo Backend.

Rollback da autenticação exige reverter em conjunto somente os trechos de login/sessão nos dois routers, o novo helper e os ajustes correspondentes nos testes e smoke test. Não restaurar routers inteiros: eles contêm correções anteriores de agendamento. Não há alteração de esquema a desfazer.

## Backend - ponto 3: conflitos de agendamentos entre datas

Início autorizado pela sequência solicitada pelo usuário. A análise confirmou filtros por `Agendamento.data == data` na gravação geral e nas sugestões públicas/administrativas. Assim, uma reserva iniciada na véspera pode ficar invisível no próximo dia, e uma nova reserva longa pode invadir o dia seguinte sem ver o atendimento que já está lá.

Impacto planejado: consultar somente as datas que podem alcançar os intervalos candidatos, considerando duração persistida máxima, profissional e exclusão do próprio ID; comparar posições em datas completas. Preservar todas as assinaturas, rotas, formulários, máscaras, passo/limite dos slots e regras de expediente. Manter buffer zero na gravação administrativa, dez minutos na área pública e o buffer já recebido pelas sugestões administrativas. Não registrar nova rota, mudar automaticamente o formulário administrativo ou implementar sua consulta dinâmica como efeito incidental.

| Arquivo | Responsável | Estado |
| --- | --- | --- |
| `app/utils/intervalos_agenda.py` | Backend desta sessão | **Em edição**: consulta de ocupações que podem atingir um intervalo, sem escrita. |
| `app/services/agendamento_service.py` | Backend desta sessão | **Em edição**: o verificador geral passará a considerar a diferença entre datas. |
| `app/utils/horarios.py` | Backend desta sessão | **Em edição**: sugestões públicas e administrativas considerarão ocupações da véspera/dia seguinte. |
| `tests/test_cross_date_booking.py`, `tests/run_postgresql_validation.py` | Backend desta sessão | **Em edição**: regressões de criação, edição, sugestões e concorrência entre datas. |

A solicitação adicional do Frontend sobre disponibilidade dinâmica administrativa foi lida. A divergência entre sugestões administrativas com buffer e gravação sem buffer foi confirmada, mas será tratada em tarefa própria com contrato definido. Esta correção preserva o comportamento atual desses buffers e não autoriza ativar `/admin/bloqueios` ou alterar `/notificacoes`.

## Ponto 4 - perfis definidos pelo usuário e decisão pendente de contrato

Decisões recebidas nesta sessão: **Bloqueios para `admin` e `super_admin`**, sem gestão pela recepção; **Notificações para `admin`, `super_admin` e `recepcao`**, inclusive exclusão e limpeza. O conjunto de notificações continua compartilhado, não individual por funcionário. Essas decisões substituem a pendência de definição de papéis dos pareceres anteriores, mas não removem a necessidade de coordenar mudanças de métodos/formulários.

### Plano concreto para Bloqueios

Arquivos previstos: `app/core/auth.py`, `app/main.py`, `app/routers/admin_bloqueios.py` e novos testes isolados. Frontend mantém a responsabilidade por `app/templates/admin/bloqueios.html`.

1. Centralizar a verificação de sessão e dos dois papéis antes de consultar/escrever dados. Preservar as três URLs, os campos `data`, `tipo`, `inicio_m`, `fim_m`, `inicio_t`, `fim_t`, `motivo`, as regras de expediente e os agendamentos já existentes.
2. Validar os quatro tipos, data, pares início/fim, ordem dos horários e ausência de sobreposição dos turnos personalizados. Aceitar um turno personalizado vazio, desde que haja ao menos um turno válido. Capturar duplicidade pelo banco com rollback e erro real; nunca devolver sucesso depois de falha.
3. **Decisão de contrato a confirmar:** transformar `GET /admin/bloqueios/remover/{id}` em confirmação sem exclusão e acrescentar `POST` na mesma URL para efetivar a remoção. Usar token CSRF nos formulários de cadastro e remoção, coordenando o novo campo com o Frontend. O GET atual apaga imediatamente; ativá-lo desse modo manteria o risco já auditado.
4. A confirmação pode usar o próprio template de bloqueios com contexto adicional (`bloqueio_confirmar` e `csrf_token`), preservando `bloqueios`. O Frontend precisará incluir os formulários de confirmação e o token. Registrar o router somente com proteção, validação e esse contrato combinados.
5. Testes previstos: visitantes/cliente/recepção sem acesso, admin e superadmin autorizados, dados inválidos, quatro tipos, duplicidade, rollback, token ausente/incorreto, GET sem escrita, POST com remoção válida, ID inexistente, expediente público afetado e exceção administrativa preservada. Apenas banco descartável.

A exigência de confirmar a alteração vem de `AGENTS.md`: «Preserve caminhos de rotas, métodos HTTP, parâmetros de path/query [...] salvo autorização específica para mudar o contrato». Não houve edição de `main.py`, do router de bloqueios ou dos templates para esta proposta.

### Plano de Notificações com os três papéis aprovados

Arquivos previstos: `app/routers/notificacoes.py`, `app/services/notificacao_service.py` e testes isolados. Template completo e feedback do sino continuam com o Frontend.

- Alinhar a página às chaves `is_logged`, `user_name` e `user_role`, mantendo a autorização central atual e o contexto existente (`request`, `notificacoes`, `user`) com identidade sem credenciais. Confirmar o objeto de `user` antes de o Frontend criar o template.
- Fazer o serviço distinguir falha real de lista/contador vazios, conferir linhas afetadas em leitura/exclusão por ID e tratar rollback. Preservar URLs, métodos e chaves JSON atuais; respostas de erro ao cliente não incluirão detalhes internos.
- Proposta de limites para a implementação: `limite` de 1 a 200 e `dias` de 1 a 3650, preservando os padrões atuais 10 e 30. Validar também as chamadas diretas do serviço. A retenção deve usar UTC coerente com `criada_em` para PostgreSQL e SQLite.
- Testar todos os papéis aprovados, recusa de visitantes/clientes, lista vazia/com dados e seus 12 campos, estado compartilhado, leitura idempotente, ID inexistente, limites, falhas reais e ausência de falso sucesso. Nenhuma limpeza de dados existentes será usada como teste.

Os arquivos de aplicação dessas duas integrações continuam sem edição nesta proposta. A definição de papéis já foi concluída; a mudança de método/CSRF de Bloqueios será apresentada ao usuário antes da implementação.

## Conclusão Backend - ponto 3: conflitos entre datas

Correção concluída com **206 testes aprovados em Python 3.11.15 (185,326s)** e **25 testes reais de PostgreSQL 15.18 aprovados (41,225s)**. Houve reprodução anterior do defeito: a marcação na madrugada recebia sucesso apesar da ocupação iniciada na véspera. Os 15 novos testes de SQLite cobrem criação administrativa nas duas direções da meia-noite, PUT da API, edição administrativa/cliente/serviço, sugestões públicas/administrativas, exclusão do próprio ID, outro profissional, reservas de mais de um dia, buffers e encaixe exato. Três novos testes PostgreSQL confirmaram espera real de lock entre datas e horários adjacentes permitidos.

**Liberados:** `app/utils/intervalos_agenda.py`, `app/services/agendamento_service.py`, `app/utils/horarios.py`, `tests/test_cross_date_booking.py` e `tests/run_postgresql_validation.py`. A consulta compartilhada apenas lê ocupações relevantes; os bloqueios de gravação já existentes continuam envolvendo a validação. Foram preservadas as assinaturas, a precisão em minutos do verificador geral, os limites/passos dos slots, as exceções administrativas e cada buffer atual. O verificador específico de aumento no pagamento, já validado, permaneceu como estava. Não houve alteração de rotas, templates, model, esquema ou banco persistente. O container PostgreSQL foi removido ao terminar.

Rollback: reverter somente as chamadas e comparações adicionadas para datas reais nos dois arquivos existentes, remover o novo utilitário e as regressões correspondentes. Não restaurar arquivos inteiros, que contêm as correções anteriores. `git diff --check` não apontou problemas. Teste visual segue pendente.

## Ponto 4 - início das correções de Notificações

Com a sequência autorizada e os três papéis definidos expressamente pelo usuário, o Backend iniciará a correção das notificações já registradas no sistema. **Bloqueios permanece sem ativação enquanto a decisão específica sobre GET/POST e CSRF estiver pendente.**

| Arquivo | Responsável | Estado |
| --- | --- | --- |
| `app/routers/notificacoes.py` | Backend desta sessão | **Em edição**: sessão da página, limites e mensagens seguras, preservando rotas/chaves/status existentes. |
| `app/services/notificacao_service.py` | Backend desta sessão | **Em edição**: falhas reais, linhas afetadas, rollback e retenção UTC; métodos de criação fora deste escopo serão preservados. |
| `tests/test_notifications_backend.py`, `tests/run_postgresql_validation.py` | Backend desta sessão | **Em edição**: novos cenários em banco descartável, sem limpeza real. |
| `app/templates/notificacoes.html`, `app/static/js/notificacoes.js`, `app/templates/base.html` | Frontend | **Solicitação de integração**: Backend não editará esses arquivos compartilhados. |

Contrato da página para o Frontend: `GET /notificacoes/`, com `request`, `notificacoes` (lista de até 100 objetos ORM, campos conforme a tabela JSON anterior) e **`user = {"name": user_name da sessão, "role": user_role da sessão}`**. Nenhuma credencial será colocada no contexto. A autorização central continua aceitando `admin`, `super_admin` e `recepcao`; todos podem excluir/limpar conforme a decisão do usuário. O estado de leitura é compartilhado.

O Backend aplicará limites `limite` 1..200 e `dias` 1..3650, mantendo padrões 10/30 e retorno 422 para entrada fora dos limites. Manterá os códigos/estruturas existentes de falha das APIs: lista com `sucesso: false`/`erro`, contador com `sucesso: false`/`count: 0`, operações por ID inexistente com HTTP 400 e falha inesperada com 500 e mensagem segura. A limpeza só alcançará registros anteriores ao corte UTC. A criação da página e o feedback do sino deverão verificar HTTP e `sucesso` antes de mostrar êxito. Preservar DOM seguro, links de mesma origem, polling e IDs anteriores.

O Frontend deve reservar e criar `notificacoes.html` antes de considerar a página completa entregue. Até lá, os testes de contrato de contexto poderão substituir somente a renderização do template ausente, deixando APIs/serviços/banco reais no ambiente descartável. Isso não será apresentado como validação visual ou como página já entregue.

## Autorização específica recebida - Bloqueios e CSRF

O usuário escolheu expressamente: **«Autorizar confirmação por GET, exclusão por POST e proteção CSRF»**. Com isso, a alteração de método descrita no plano do ponto 4 está autorizada. Os papéis continuam `admin`/`super_admin`; não incluir recepção. Nenhuma alteração de model, esquema, banco persistente ou produção está autorizada por essa decisão.

### Contrato para o Frontend de Bloqueios

Preservar o link `GET /admin/bloqueios/remover/{id}` como navegação para confirmação. Esse GET não apagará dados. O Backend renderizará o próprio `admin/bloqueios.html` com `request`, `bloqueios`, `csrf_token` e `bloqueio_confirmar` (objeto da confirmação, ou `None` na listagem normal). O Frontend deve reservar o template e apresentar a confirmação quando `bloqueio_confirmar` estiver preenchido.

Tanto o formulário existente `POST /admin/bloqueios/adicionar` quanto o novo formulário `POST /admin/bloqueios/remover/{id}` deverão enviar um campo oculto **`name="csrf_token" value="{{ csrf_token }}"`**. Preservar todos os demais campos, IDs e funções JavaScript. Token ausente/incorreto terá HTTP 403. O link de cancelamento da confirmação pode voltar para `/admin/bloqueios`. Exibir a query `erro` com escape HTML para entradas inválidas/duplicadas e falhas de gravação; manter `msg` para sucesso. Os turnos personalizados devem permitir um turno inteiramente vazio, exigindo apenas pares completos e ao menos um turno válido. Não publicar o router e o template desencontrados.

O Backend fará alterações pequenas em `app/core/auth.py`, `app/main.py` e `app/routers/admin_bloqueios.py`, com testes próprios. O Frontend continua responsável pelo template e pelo feedback da página. O código de Bloqueios só será iniciado depois das verificações específicas de Notificações desta etapa.

## Notificações - verificação específica e reserva de Bloqueios

Os **14 testes específicos de Notificações passaram (10,470s)**. Os três novos cenários PostgreSQL de notificações também passaram (ID inexistente, retenção UTC e contrato JSON/estado de leitura). Na execução global de 28 cenários houve **um erro de timeout de conexão no asyncSetUp** de `test_payment_prevents_cancel`, antes da regra de negócio. Essa execução não foi considerada aprovada por inteiro. O caso isolado foi repetido e **passou (1,618s)**; o limite de conexão do executor foi alinhado a 15s, como `app/database.py`, sem mudar os limites de lock/SQL nem a aplicação. O executor agora admite somente o filtro `--somente` com nomes de cenários existentes; continua recusando URLs, credenciais e banco externo. A suíte PostgreSQL completa será executada novamente após a integração de Bloqueios.

**Liberados pelo Backend:** `app/routers/notificacoes.py`, `app/services/notificacao_service.py` e `tests/test_notifications_backend.py`. A página completa continua dependente do template do Frontend; o teste de contexto substituiu apenas a renderização ausente e não equivale a teste visual.

### Início autorizado de Bloqueios

O usuário já aprovou os papéis e a mudança GET/POST com CSRF. O Git foi conferido; as alterações preexistentes de autenticação em `main.py`/`auth.py` serão preservadas. Esta reserva é exclusiva para a integração descrita, sem tocar em templates/JavaScript do Frontend.

| Arquivo | Responsável | Estado |
| --- | --- | --- |
| `app/core/auth.py` | Backend desta sessão | **Em edição**: dependência de autorização dos dois papéis de Bloqueios. |
| `app/main.py` | Backend desta sessão | **Em edição**: somente import/registro do router protegido. |
| `app/routers/admin_bloqueios.py` | Backend desta sessão | **Em edição**: validação, rollback, confirmação GET, exclusão POST e token CSRF. |
| `tests/test_blocks_backend.py`, `tests/test_auth_access.py`, `tests/run_postgresql_validation.py` | Backend desta sessão | **Em edição**: matriz de acesso, CSRF, validação e integridade em banco descartável. |
| `app/templates/admin/bloqueios.html` | Frontend | **Integração solicitada**: implementar confirmação e token conforme contrato já autorizado. |

Reforço para a integração: os nomes dos campos de negócio e o link GET existente serão preservados. O Frontend deve enviar `csrf_token` nos dois formulários POST, exibir `bloqueio_confirmar` como confirmação e permitir um turno personalizado vazio. O Backend não apagará agendamentos ao cadastrar/remover bloqueios. O router continuará respeitando a exceção administrativa de expediente.

## Próximos pontos 5 e 6 - desenho para revisão em 22/11/2026

**Somente proposta: nenhum model, tabela, coluna, migração ou banco persistente foi alterado nestes pontos.** A autorização para a sequência de correções não substitui a autorização específica de banco exigida pelo `AGENTS.md`: «Não modifique banco de dados, esquema, registros, migrações, variáveis de ambiente ou arquivos sensíveis sem autorização explícita».

### Ponto 5: envio de WhatsApp e tarefas periódicas

Evidências atuais: o `lifespan` de `app/main.py` cria os loops por processo; `reminder_service.py` consulta flags e chama o envio antes de gravar/confirmar a flag. Duas instâncias podem ler o mesmo estado e enviar antes do commit uma da outra. Falha depois do envio, mas antes da persistência, também deixa resultado incerto. Há chamadas `asyncio.create_task` nas rotas, sem fila durável. O conjunto `enviados_recentemente` é declarado em memória; isso não constitui coordenação entre processos nem registro recuperável.

Outro risco confirmado no aniversário: `_reset_aniversariantes_diario` limpa `parabens_enviado` de quem faz aniversário hoje, mas só é chamado entre 08:00 e 08:04. Um sistema que não execute nessa janela pode carregar a flag verdadeira do ano anterior e não enviar no ano seguinte. Não inferir um ano de envio real a partir de um booleano.

**Implementação proposta, por etapas pequenas:**

1. Acrescentar um model/tabela de envio durável de WhatsApp, separado das notificações internas. Campos propostos: identificador, referência opcional ao agendamento/cliente, tipo de evento, data/hora ou ano de referência, destinatário e texto necessários ao envio, estado, tentativas, criação, disponibilidade, responsável/prazo da reserva e erro genérico. Não guardar credenciais, cabeçalhos de autenticação ou respostas brutas do provedor. Definir retenção dos dados pessoais antes de produção.
2. Garantir unicidade do evento de lembrete por reserva/tipo/horário e do aniversário por cliente/ano. Tratar explicitamente exclusões e eventual reutilização de IDs: não deixar uma cascata apagar a mensagem de cancelamento nem reaproveitar o evento de outra reserva. Referências nulas e snapshots mínimos precisam ser definidos na migração, sem alterar as tabelas atuais por suposição.
3. Registrar a pendência na mesma transação da operação correspondente e reservar o trabalho atomicamente antes de chamar a API. Não manter o bloqueio da agenda durante a espera HTTP. Usar mecanismos próprios de PostgreSQL/SQLite e testar dois processos/conexões reais.
4. Preservar a função pública existente de envio e seus chamadores enquanto a adoção for feita por etapas. Primeiro cobrir os lembretes/aniversários; depois criação, remarcação, cancelamento e fila. As flags atuais permanecem por compatibilidade, sem serem tratadas como prova de entrega.
5. Distinguir aceitação pela API, rejeição conhecida e resultado incerto. Um timeout depois de transmitir a requisição pode ter sido aceito pelo provedor: não reenviar automaticamente nesse caso. Não prometer entrega exatamente uma vez nem confirmação de leitura sem suporte verificado. Retentativas só para falhas comprovadamente seguras; resultados incertos precisam de reconciliação/aviso, sem mensagens reais nos testes.
6. Criar migrações auditáveis sem ler `.env` ou assumir URL de produção. Validar criação/rollback somente em bancos descartáveis. A adoção do banco local persistente e qualquer execução em produção seriam tarefas separadas, com backup e autorização próprios.

Arquivos previstos, após autorização: novo model de envio; `app/services/whatsapp_service.py`, `reminder_service.py`, serviços/routers chamadores e inicialização do worker em `app/main.py`; migração nova e testes específicos. Não renomear rotas ou alterar formulários por efeito incidental.

Testes previstos: duas instâncias para o mesmo evento, chave única, aniversário em anos diferentes/fora da janela antiga, remarcação e cancelamento, rollback antes do envio, queda após reservar trabalho, resposta de aceitação, rejeição, timeout antes/depois de transmitir, reinício, expiração da reserva de trabalho e ausência de credenciais nos registros. Todos com HTTPX simulado, SQLite/PostgreSQL descartáveis e sem lifespan de produção.

### Ponto 6: histórico financeiro independente do cadastro atual

Evidências atuais: `app/routers/relatorios.py` soma `Servico.preco` e `Produto.preco * agendamento_produto.quantidade` ao consultar períodos. A quantidade de produto já é considerada nesse caminho ativo. `agendamento_servico` guarda IDs; `agendamento_produto` guarda IDs e quantidade; não há preço pago persistido nessas associações. A confirmação calcula os totais, mas retorna os valores sem um comprovante financeiro imutável separado. Alterar preços do catálogo pode alterar a receita exibida para atendimentos passados. Não confundir isso com alteração do próprio agendamento pago, que já está bloqueada.

**Proposta para preservar as funcionalidades e o histórico:** criar registro financeiro imutável ligado ao agendamento pago, com totais Decimal, momento da confirmação e snapshots dos serviços/produtos (identificadores originais, nomes, preços unitários e quantidades). Fazer esse registro na mesma transação do pagamento/estoque, preservando o retorno atual da API e impedindo pagamento repetido. Não depender exclusivamente de FKs ao catálogo: alteração/exclusão de serviço ou produto não deve apagar o valor já registrado. Manter as tabelas e relações atuais para os demais consumidores.

Os relatórios deverão usar os valores congelados para pagamentos novos. **Valores de pagamentos antigos não podem ser reconstruídos com segurança a partir do preço atual.** A decisão sobre apresentá-los como estimativas identificadas ou como histórico sem valor comprovado precisa ser combinada com o usuário; não preencher preços históricos inventados nem zerar silenciosamente os relatórios. Nenhuma consulta de dados reais será feita para desenhar essa regra.

Arquivos previstos: novo model financeiro/migração; `confirmar_pagamento_e_baixar_estoque`; consultas de relatórios e seus consumidores, schemas somente se uma extensão for aprovada, e testes. O Frontend deverá alinhar a apresentação de valores congelados/legados antes da entrega. Testar mudança/exclusão de item do catálogo depois de pago, quantidades, arredondamento, estoque insuficiente, rollback, concorrência, reenvio da confirmação e compatibilidade dos registros sem snapshot.

### Ponto 7 e limites da entrega

O teste visual e a integração dos formulários de nascimento/CSRF e da página de notificações seguem com o Frontend. Antes de versionar: revisar o diff conjunto e a separação das alterações preexistentes, conferir os resultados de testes e preparar commits por correção. Nenhum commit, push, deploy ou migração em banco existente está autorizado automaticamente. As mudanças de workflow são locais e não comprovam alteração do comportamento remoto do GitHub.

## Estado atual consolidado - 22/11/2026

Este registro substitui os estados antigos de leitura/edição deste documento, sem apagar o histórico.

### Resultado final do Backend dos pontos 1 a 4

- **239 testes Python aprovados em Python 3.11.15, em 565,017s**: suíte completa após o ajuste da expectativa antiga que ainda não incluía o router de Bloqueios. A primeira coleta de 239 teve somente essa falha de expectativa; os sete testes de autorização passaram na verificação direcionada e a suíte completa foi repetida, agora sem falhas.
- **31 testes PostgreSQL 15.18 aprovados, em 97,692s**, incluindo espera real em `pg_locks`, conflitos entre datas, pagamento/estoque/cascatas, login com nascimento, notificações/UTC e Bloqueios com confirmação e CSRF. O timeout de preparação observado na coleta anterior não foi ignorado: foi documentado, repetido isoladamente com êxito e a suíte PostgreSQL completa posterior passou. Nenhuma alteração na lógica de pagamento foi necessária para esse timeout.
- A conferência final por label não encontrou containers descartáveis da validação. `git diff --check` passou; `.venv/compat311` está ignorado pelo Git.
- Não foi iniciado Uvicorn nem o lifespan real, não houve WhatsApp real, consulta de dados existentes, execução de seed/migração em banco persistente, edição de `.env`, commit, push ou deploy. Python foi testado no Windows e PostgreSQL em Docker local; não se acessou ou confirmou a configuração/versão do banco do Fly.io.

Comportamento entregue no Backend: telefone completo + nascimento e marcador de sessão do cliente; sessões antigas exigem novo acesso; conflitos de criação/edição/sugestões consideram ocupações entre datas; Bloqueios está registrado e protegido para admin/superadmin, com validação e rollback; GET de remoção somente confirma e POST exige CSRF; Notificações usa a sessão correta, mantém os três papéis aprovados e distingue falhas, IDs ausentes e entradas inválidas. Esta descrição atualiza as análises antigas que diziam que Bloqueios não estava registrado e que a página de notificações consultava a chave `user` da sessão.

**Limites preservados:** nenhuma alteração de model/coluna/migração nestes pontos; nenhum agendamento existente é cancelado por criar/remover bloqueio; a gravação administrativa mantém suas exceções de expediente e buffer zero; a área do cliente mantém dez minutos; a granularidade e limite atuais das sugestões administrativas não foram alterados. O uso de nascimento é uma verificação simples com dado previsível e não comprova posse do telefone.

### Arquivos liberados pelo Backend

| Arquivo ou grupo | Estado |
| --- | --- |
| `app/main.py`, `app/core/auth.py`, `app/core/cliente_auth.py` | **Liberados**; preservar as proteções centrais e a sessão de cliente verificada. |
| `app/routers/cliente_publico.py`, `app/routers/fila_espera.py`, `local_dev.py` | **Liberados**; o smoke test fornece também o nascimento fictício. |
| `app/services/agendamento_service.py`, `app/utils/horarios.py`, `app/utils/intervalos_agenda.py` | **Liberados**; preservar o cálculo de conflitos entre datas e os buffers distintos. |
| `app/routers/admin_bloqueios.py` | **Liberado**; GET é confirmação sem escrita e POST requer `csrf_token`. |
| `app/routers/notificacoes.py`, `app/services/notificacao_service.py` | **Liberados**; preservar contratos e comunicação de falhas reais. |
| `tests/test_auth_access.py`, `tests/test_customer_auth.py`, `tests/test_cross_date_booking.py`, `tests/test_blocks_backend.py`, `tests/test_notifications_backend.py`, `tests/run_postgresql_validation.py` | **Liberados** após as verificações finais. |
| `docs/COORDENACAO_AGENTES.md` | **Liberado** para acréscimos coordenados; registros anteriores de ambos os agentes preservados. |

### Pendências verificadas com o Frontend

Na conferência final dos arquivos, os itens abaixo ainda não estavam implementados. Não confundir testes de contexto/renderização substituída com entrega visual completa.

1. `app/templates/cliente/acesso.html`: acrescentar o campo obrigatório `data_nascimento`, ISO YYYY-MM-DD, mantendo telefone, URL, método e demais seletores. Sem esse campo, o novo Backend recusará o acesso apenas por telefone.
2. `app/templates/cliente/cadastro.html`: preencher o nascimento já informado pelo visitante a partir do contexto `data_nascimento`, sem revelar dados de cliente existente, para evitar repetição da digitação.
3. `app/templates/admin/bloqueios.html`: incluir o token nos dois POSTs e a confirmação `bloqueio_confirmar`, mantendo os campos e a opção de um turno personalizado vazio. Sem o token, o cadastro/remoção por POST será recusado com 403.
4. `app/templates/notificacoes.html`: ainda ausente; criar usando o contrato de contexto registrado. A ausência do arquivo impede considerar a página completa pronta, embora APIs/serviços já tenham passado nos testes reais.
5. `app/static/js/notificacoes.js`: alinhar feedback à resposta HTTP e ao campo `sucesso`, preservando os ajustes prévios de DOM seguro e links de mesma origem.
6. Disponibilidade dinâmica na marcação administrativa: solicitação lida e riscos mapeados, mas nova consulta/alteração do critério de sugestões continua sendo tarefa própria. Não foi criada rota incidentalmente.

A mensagem de recusa no pagamento foi registrada pelo Frontend como implementada com escape HTML; seu trabalho foi preservado. Todos os testes visuais de navegador e a revisão conjunta continuam pendentes. Não publicar Backend e formulários desencontrados.

### Reversão e próximos passos

Reverter seletivamente por correção, preservando os trabalhos anteriores e do Frontend; não usar restauração integral dos routers nem descarte global das alterações locais. Ao reverter Bloqueios, remover também o novo registro protegido em `main.py` antes de restaurar a implementação antiga: não deixar o GET antigo de exclusão ativo. Reverter serviço/router de notificações conjuntamente e coordenar o impacto na interface. Os pontos 1 a 4 não exigem migração para reversão.

Os pontos 5 e 6 têm desenho de implementação no registro anterior, mas **não foram implementados** porque introduzem novas estruturas persistentes e exigem autorização específica. A próxima solicitação de autorização deve tratar primeiro do registro durável de envios e dos rascunhos de migração/testes descartáveis, preservando banco local atual e produção. O histórico financeiro também exige decisão sobre apresentação dos pagamentos legados sem valores comprovados.

Outros riscos de segurança permanecem fora destas correções: nascimento é previsível, ainda não há novo limitador distribuído de tentativas e existem outros GETs que alteram agendamentos, cujos métodos/CSRF precisam de escopo próprio. A configuração de chaves e senhas de produção não foi auditada por acesso a dados reais. Nenhuma dessas limitações autoriza alteração automática de ambiente, credenciais, contratos ou banco.

## Integração dos formulários e notificações - 22/11/2026

O usuário solicitou expressamente concluir agora os ajustes de interface pendentes para poder trabalhar no Frontend. O Git e os estados mais recentes deste documento foram conferidos. Esta tarefa assume somente os arquivos abaixo e preserva as mudanças visuais anteriores do outro agente.

| Arquivo | Responsável nesta tarefa | Estado |
| --- | --- | --- |
| `app/templates/cliente/acesso.html`, `app/templates/cliente/cadastro.html` | Agente desta sessão, autorizado pelo usuário | **Em edição**: nascimento no acesso e preenchimento inicial do cadastro. |
| `app/templates/admin/bloqueios.html` | Agente desta sessão | **Em edição**: tokens, confirmação por POST, erros e turno personalizado opcional. |
| `app/templates/notificacoes.html` | Agente desta sessão | **Em criação**: página no contrato já aprovado. |
| `app/static/js/notificacoes.js`, `app/static/js/notificacoes_pagina.js` | Agente desta sessão | **Em edição/criação**: confirmação de respostas, ações da página e sincronização de leitura. |
| Testes de integração de templates e JavaScript | Agente desta sessão | **Em edição**: dados fictícios, ASGI sem lifespan e Node sem rede. |

Impactos: os formulários passarão a enviar os campos que o Backend já exige; nenhum router, model, contrato de API, banco, migração, `.env` ou dependência será alterado. Preservar os IDs do sino, dropdown, badge e bloqueios, nomes dos campos, polling e as proteções prévias contra HTML/links inseguros. A página de notificações usará leitura individual/coletiva, exclusão e limpeza já autorizadas aos três perfis, com mensagem de falha e sem mudar a tela antes da confirmação da API. Ao terminar, registrar resultados e liberar esses arquivos para o outro agente de Frontend.

## Conclusão da integração de interface - 22/11/2026

Os ajustes pedidos pelo usuário foram concluídos. Este registro substitui a lista antiga de pendências de nascimento, cadastro, CSRF e página de notificações; todo o histórico acima foi preservado.

- Acesso do cliente: campo obrigatório `data_nascimento` no mesmo POST, com data nativa e preenchimento automático de aniversário permitido pelo navegador. Campo `telefone`, limites e `redirect` existentes preservados. A data não é colocada em query string nem em armazenamento JavaScript.
- Cadastro: `data_nascimento` recebe o valor já informado pelo próprio visitante. Telefone somente leitura e demais campos/ações preservados.
- Bloqueios: os dois formulários POST enviam `csrf_token`; GET de remoção mostra a confirmação antes do POST. A página exibe sucesso/erro com escape HTML e permite um turno personalizado inteiramente vazio. IDs e função `toggleHorarios` preservados; não há mais confirmação duplicada no link GET.
- Notificações: template criado com lista/estado vazio, filtro por leitura, leitura individual/coletiva, abertura de link seguro, exclusão e limpeza por período, usando somente as APIs e permissões existentes. Leitura e exclusão continuam compartilhadas entre os três perfis aprovados. Exclusão e limpeza pedem confirmação.
- Sino/página: ações conferem tanto HTTP quanto `sucesso` antes de navegar, mudar leitura/contador, remover item ou recarregar. Erros mantêm o estado e exibem mensagem. O dropdown é atualizado mesmo sem novo ID e mantém o link da página quando vazio. Polling de três segundos, IDs, DOM seguro e validação de links de mesma origem foram preservados.

### Verificações executadas

**56 testes Python direcionados aprovados em Python 3.11.15 (121,856s)**, incluindo oito novos cenários com templates reais e APIs/serviços/banco descartável, sem mock da renderização. Cobertura do fluxo real de nascimento/cadastro, tokens extraídos dos formulários, confirmação sem exclusão por GET, POST com CSRF, turno da tarde sem manhã, escape de erro/motivo/aviso e página de notificações para admin, superadmin e recepção. O login foi ainda repetido com telefone nacional de 11 dígitos, respeitando o `maxlength` do HTML, e passou (4,407s).

**21 testes JavaScript aprovados**, executados com Node e DOM simulado sem rede: mantidas as sete regressões anteriores e acrescentadas falhas HTTP/JSON, conservação de badge/leitura, atualização de listas, ações da página, confirmações canceladas, limpeza e validação de turnos. As mensagens de erro nos logs desses testes são falhas simuladas deliberadamente.

Comandos executados: `.\.venv\compat311\Scripts\python.exe -B -m unittest discover -s tests -k CustomerBirthDateAuthTests -k BlocksBackendTests -k NotificationsBackendTests -k FrontendIntegrationTests -v` e `node --test tests/notificacoes.test.cjs`; o teste de login nacional foi executado também isoladamente. `git diff --check` foi revisto após remover um espaço final introduzido no link de bloqueio.

Não foi feita inspeção visual em navegador nesta tarefa. Não se iniciou o servidor/lifespan, nem houve WhatsApp real, execução de migração, alteração de banco persistente, `.env`, router, model, dependência, commit, push ou deploy. Os testes globais/PG da etapa anterior não foram repetidos para alterações exclusivamente de interface; os testes relevantes acima foram executados. A disponibilidade dinâmica administrativa e os pontos 5/6 de banco continuam em seus escopos próprios.

### Arquivos liberados para continuar o Frontend

| Arquivo | Estado |
| --- | --- |
| `app/templates/cliente/acesso.html`, `app/templates/cliente/cadastro.html` | **Liberados**. Preservar o envio do nascimento e seu preenchimento inicial. |
| `app/templates/admin/bloqueios.html` | **Liberado**. Preservar tokens, confirmação, nomes de campos e IDs existentes. |
| `app/templates/notificacoes.html` | **Liberado**. Página criada e renderização real testada nos três perfis. |
| `app/static/js/notificacoes.js`, `app/static/js/notificacoes_pagina.js` | **Liberados**. Preservar confirmação HTTP/JSON, segurança do DOM/links e eventos de sincronização. |
| `tests/notificacoes.test.cjs`, `tests/test_frontend_integration.py` | **Liberados**. Testes disponíveis para acompanhar mudanças visuais futuras. |
| `DESENVOLVIMENTO_LOCAL.md`, `docs/COORDENACAO_AGENTES.md` | **Liberados**. Dados fictícios de acesso e resultado atualizados. |

Seletores novos da página que o JavaScript consome: `lista-notificacoes`, `filtro-notificacoes`, `notificacoes-contagem`, `notificacoes-vazio`, `notificacoes-feedback`, `notificacoes-ler-todas`, `notificacoes-limpar-antigas`, `notificacoes-dias`; atributos `data-notificacao-id`, `data-lida`, `data-notificacao-link`, `data-notificacao-acao` e `data-notificacao-estado`. O evento `notificacoes-lidas` sincroniza leitura da página com as ações do sino. Não renomeá-los durante ajustes visuais sem revisar todos os consumidores. IDs antigos do sino, badge e dropdown também permanecem.

Para a conferência manual, reiniciar somente o ambiente seguro por `local_dev.py` e atualizar o navegador com Ctrl+F5. O cliente fictício inicial usa telefone **00000000001** no formulário (DDD e número, sem 55) e nascimento **01/01/2000**. Esses valores são fictícios e já constam do inicializador; não foram obtidos de dados reais. A página de avisos pode iniciar vazia, conforme os dados locais do usuário. Não apagar/recriar o banco local para testar a interface.

## Ajuste solicitado: acesso somente com ano - 22/11/2026

O usuário esclareceu que o acesso deve usar **telefone e somente os quatro dígitos do ano de nascimento**. A data completa continua no cadastro/model para aniversários. Esta decisão substitui a exigência anterior de data completa apenas na entrada.

O Git e as liberações mais recentes foram conferidos. Reservados nesta tarefa: `app/routers/cliente_publico.py`, `app/templates/cliente/acesso.html`, `app/templates/cliente/cadastro.html`, `local_dev.py`, testes de autenticação/integração/PostgreSQL e `DESENVOLVIMENTO_LOCAL.md` — **Em edição** pelo agente desta sessão.

Contrato mínimo: preservar `POST /cliente/acessar`, o ID `cliente-data-nascimento` e o nome `data_nascimento` já usado pelo formulário; nessa rota, o valor passará a ser **YYYY**, com quatro dígitos ASCII. Em `POST /cliente/cadastrar`, `data_nascimento` continua sendo **YYYY-MM-DD**. A consulta comparará o ano da data existente, sem alterar o registro. Telefone completo, sessão verificada, papéis administrativos e demais rotas ficam preservados.

No primeiro cadastro não é possível reconstruir dia/mês a partir do ano: o formulário pedirá a data completa e mostrará o ano informado apenas como orientação, sem inventar uma data. Pares telefone/ano que correspondam a mais de um cliente serão recusados, pois os dois dados não distinguem essas pessoas. Nenhuma estrutura/registro de banco, migração, `.env` ou credencial real será alterado. Testes usarão somente dados fictícios e banco descartável.


## Conclusão do acesso por ano - 22/11/2026

Implementada a decisão do usuário: entrada com telefone e somente o ano de nascimento. Este registro substitui a exigência histórica de data completa no acesso, preservando os registros anteriores deste documento.

- `POST /cliente/acessar`: mantém `telefone`, nome `data_nascimento` e redirecionamentos. Nessa rota, `data_nascimento` recebe YYYY, exatamente quatro dígitos ASCII, entre 1000 e o ano corrente em America/Sao_Paulo. Datas completas, caracteres não numéricos, valores futuros e formatos incompletos são recusados com erro genérico.
- A consulta usa o intervalo de 1º de janeiro a 31 de dezembro na coluna de data existente, compatível com SQLite e PostgreSQL. Nenhuma data armazenada é convertida ou alterada. Mesmo telefone/ano em mais de um cadastro é recusado sem escolher arbitrariamente um cliente. A sessão verificada e a normalização do telefone permanecem.
- `cliente/acesso.html`: rótulo de ano, exemplo 1995, teclado numérico, limite de quatro caracteres, pattern e autocomplete bday-year. ID `cliente-data-nascimento`, name `data_nascimento`, campos de telefone e redirect, ação e método preservados.
- `POST /cliente/cadastrar` e o cadastro continuam recebendo a data completa YYYY-MM-DD. Para telefone novo, o cadastro conserva o telefone e mostra o ano informado como orientação; a data fica vazia para o visitante completar dia/mês/ano. Não se inventa data a partir do ano.
- `local_dev.py --check` e `DESENVOLVIMENTO_LOCAL.md` usam ano 2000 na entrada fictícia. A data completa do cliente fictício continua 01/01/2000. Não houve alteração no seed ou no banco local existente.

Verificações executadas: **27 testes direcionados aprovados em Python 3.11.15 (36,388s)**, incluindo autenticação, templates reais e inicializador local em processo isolado; **dois cenários aprovados em PostgreSQL 15.18 descartável** (sucesso 3,343s; ano errado 2,486s). Confirmados nascimento em dia/mês diferentes de janeiro, manutenção da data completa, duplicidade de telefone/ano, anos inválidos, sessão, formulário e cadastro. Os dois containers foram removidos pelo próprio validador. `git diff --check` sem erros.

Comandos: `.\.venv\compat311\Scripts\python.exe -B -m unittest discover -s tests -k CustomerBirthDateAuthTests -k FrontendIntegrationTests -k LocalEnvironmentTests -v`; `tests/run_postgresql_validation.py --somente test_customer_birth_date_login_on_real_postgresql` e `--somente test_wrong_customer_birth_date_is_rejected_on_real_postgresql`, com o mesmo Python isolado.

Não houve servidor real/lifespan de produção, acesso a dados reais, WhatsApp real, alteração de model/schema/migração/.env/dependências, commit, push ou deploy. Não foi feita inspeção visual em navegador. Os avisos de depreciação existentes em Pydantic/TemplateResponse continuam fora do escopo. Telefone + ano é uma verificação simples e previsível, sem comprovação de posse do telefone; não foi adicionado limitador de tentativas nesta tarefa.

**Arquivos liberados para o Frontend:** `app/templates/cliente/acesso.html` e `app/templates/cliente/cadastro.html`. Preservar o ano na entrada e a data completa no cadastro, os IDs/nomes existentes e o contrato acima. Router, inicializador, testes e documentação desta tarefa também estão liberados. Para conferir localmente, reiniciar apenas `local_dev.py`, atualizar com Ctrl+F5 e usar o telefone fictício 00000000001 com ano 2000; não recriar o banco local.


## Backend: consulta dinâmica da marcação administrativa - 22/11/2026

O usuário trouxe novamente a dependência do Frontend e solicitou continuidade. Git, contrato anterior e implementação atual foram conferidos. A implementação ficará restrita à consulta do Backend, testes e documentação. O template `app/templates/marcar_horario.html` permanece com o Frontend, sem edição nesta tarefa.

**Reservados pelo Backend, em edição:** `app/routers/api_agendamentos.py`, `app/utils/horarios.py`, novo `tests/test_admin_availability.py`, cenários pertinentes de `tests/run_postgresql_validation.py`, `API_DOCUMENTATION.md` e este registro. Não serão alterados os métodos/URLs existentes, o POST de marcação, o GET inicial da tela, pagamento/estoque, banco persistente, models, migrações, ambiente ou dependências.

Contrato proposto para a entrega: nova consulta `GET /api/agendamentos/horarios-disponiveis`, sob a autorização já existente do router REST (admin, recepcao, super_admin; 401 sem sessão administrativa). Query `data` YYYY-MM-DD, `barbeiro_id` positivo e um ou mais `servico_ids` repetidos. Resposta JSON com `data`, `barbeiro_id`, `servico_ids` normalizados sem duplicação, `duracao_minutos`, `passo_minutos: 10`, `buffer_minutos: 0` e `horarios_disponiveis` em HH:MM. Nenhum dado pessoal de cliente será retornado. IDs inexistentes serão recusados e a duração seguirá o cálculo atual da gravação, incluindo seu fallback de 30 minutos.

Critérios: grade de 00:00 até 23:50 a cada dez minutos, sem limites do expediente público, sem bloquear domingo/datas passadas/bloqueios de expediente, como a gravação administrativa atual. Reserva do mesmo barbeiro impede sobreposição pela duração real, inclusive entre datas; horários adjacentes continuam possíveis sem buffer. A utilidade compartilhada manterá seus padrões atuais, recebendo apenas um limite final opcional para esta nova consulta. A consulta não reserva horário: o POST existente continuará revalidando sob os bloqueios de concorrência já implementados. Novas ocupações entre consulta e envio podem causar recusa normal.

Impactos e limites: a nova rota estática deve preceder `/{agendamento_id}`; testes confirmarão autorização, duração, entradas inválidas, igualdade do critério de conflito, dias/profissionais distintos, meia-noite e ausência de escritas/WhatsApp. A tela somente passará a atualizar a grade após o Frontend consumir o contrato entregue; não registrar esta etapa do Backend como integração visual concluída.


## Entrega ao Frontend: consulta administrativa disponível - 22/11/2026

**Dependência do Backend resolvida. Integração visual ainda pendente com o Frontend.** Esta entrega substitui o estado antigo de consulta não exposta. Não foi editado `app/templates/marcar_horario.html`, nem o GET inicial ou POST da marcação.

### Contrato entregue e testado

```text
GET /api/agendamentos/horarios-disponiveis?data=2030-01-03&barbeiro_id=1&servico_ids=1&servico_ids=2
```

Sessão administrativa existente obrigatória, para admin, recepcao e super_admin. Parâmetros obrigatórios: `data` (YYYY-MM-DD), `barbeiro_id` positivo e um ou mais `servico_ids` positivos. Repetir `servico_ids` por serviço, sem vírgulas. IDs repetidos são deduplicados; não há soma duplicada da duração. O endpoint está antes da rota dinâmica por ID, sem alterar sua precedência anterior para hoje/semana ou outros contratos.

Resposta 200: `data` string ISO, `barbeiro_id` inteiro, `servico_ids` lista de inteiros únicos na ordem recebida, `duracao_minutos` inteiro, `passo_minutos: 10`, `buffer_minutos: 0` e `horarios_disponiveis` lista ordenada de strings HH:MM, podendo ser vazia. Exemplo de duração: serviços fictícios de 20 e 45 minutos resultam em 65. Duração usa os valores atuais do banco e o fallback de 30 minutos já utilizado ao salvar. Resposta com `Cache-Control: no-store`, sem nomes, telefones ou outros dados de clientes.

Retornos de erro: 401 para ausência/sessão administrativa inválida, 404 para profissional ou qualquer serviço inexistente, 422 para entrada ausente/inválida ou data/duração fora do intervalo suportado. HTTP inválido/erro de consulta não significa sucesso com lista vazia. Consultar não reserva o horário; uma criação entre a consulta e o envio pode levar à recusa normal do POST, que mantém sua revalidação e proteção de concorrência.

Critério confirmado: candidatos de 00:00 a 23:50, a cada dez minutos, pelo profissional escolhido, usando a duração dos serviços selecionados e sem buffer adicional. Considera reservas pagas e não confirmadas e ocupações das datas vizinhas que atravessam a meia-noite. Permite horários adjacentes e preserva a exceção administrativa de expediente/domingo/bloqueios de funcionamento/datas passadas. Nenhuma dessas permissões foi alterada no POST. A utilidade compartilhada ganhou apenas o parâmetro final opcional `horario_limite`, padrão 23:00; os usos antigos continuam com o padrão de fim e buffer anterior. Regressões confirmaram que a agenda pública mantém seu buffer, períodos e recusa do passado.

### O que falta ao Frontend

1. No carregamento da tela e na mudança de `#marcacao-data`, `#marcacao-barbeiro` ou checkbox `name="servico"`, recalcular a grade usando a nova consulta. Ainda sem serviços/data/profissional válidos, limpar/desabilitar o horário e orientar o preenchimento. A lista horária antiga renderizada inicialmente não deve ser apresentada como disponibilidade atual.
2. Mapear `data` diretamente, `barbeiro` para `barbeiro_id` e cada checkbox `servico` marcado para uma ocorrência de `servico_ids`. Usar a sessão existente em requisição de mesma origem.
3. Preencher a apresentação com `horarios_disponiveis`, mantendo o campo final `#marcacao-hora`, `name="hora"`. Não reintroduzir hora manual. Limpar seleção que não pertença à nova lista e bloquear envio enquanto consulta estiver pendente, houver erro ou faltar hora válida.
4. Tratar lista vazia, erro e sessão expirada separadamente. Impedir que respostas antigas sobrescrevam seleções mais novas, por cancelamento ou controle da requisição atual. Renderizar mensagens como texto, sem HTML de dados externos.
5. Preservar `POST /marcar-horario`, nomes `cliente`, `barbeiro`, `data`, `hora`, `servico`, IDs e demais funcionalidades. Testar carregamento inicial, mudanças rápidas, serviços combinados, troca de data/profissional, conflito, erro e funcionamento da submissão. O Frontend pode iniciar esta integração; não há nova migração/configuração a aguardar.

### Verificações executadas

**65 testes Python direcionados aprovados em Python 3.11.15 (80,956s)**, incluindo **18 novos testes da consulta** e regressões de autorização, rotas estáticas/dinâmicas, agenda pública, conflitos entre datas e templates reais. **Um cenário adicional aprovado em PostgreSQL 15.18 descartável (3,089s)**, cobrindo consulta real, soma/deduplicação de serviços, mudança de profissional, ausência de mudanças persistidas e término após a meia-noite. Container e dados foram removidos pelo executor.

Foi verificado por captura SQL que a nova consulta executa somente SELECTs; o mock de WhatsApp não foi aguardado. A comparação com a validação administrativa confirma que horários adjacentes são oferecidos. Também foi validada uma reserva que ocupou um horário após a consulta, com atualização da lista e recusa de gravação duplicada. As falhas de edição exibidas no console das regressões são cenários de recusa intencionais; os testes terminaram com OK. Avisos existentes de depreciação de Pydantic/TemplateResponse não foram corrigidos nesta tarefa.

Comandos: `.\.venv\compat311\Scripts\python.exe -B -m unittest discover -s tests -k AdminAvailabilityTests -k AccessTests -k CrossDateBookingTests -k PublicAvailabilityTests -k ApiStaticRoutesTests -k FrontendIntegrationTests -v`; mesmo Python com `-B tests/run_postgresql_validation.py --somente test_administrative_availability_query_on_real_postgresql`. `git diff --check` sem erros na revisão.

Não houve inspeção visual, servidor/lifespan de produção, acesso a dados reais, WhatsApp real, alteração de banco existente/model/migração/.env/dependência, commit, push ou deploy. Reversão, se solicitada: retirar somente o novo endpoint/imports, parâmetro/uso novo e testes/documentação desta entrega, preservando as correções anteriores e o trabalho do Frontend; não restaurar arquivos inteiros.

**Liberados:** `app/routers/api_agendamentos.py`, `app/utils/horarios.py`, `tests/test_admin_availability.py`, `tests/run_postgresql_validation.py`, `API_DOCUMENTATION.md` e este documento. O template de marcação continua sob responsabilidade do Frontend. Contrato completo também em `API_DOCUMENTATION.md`, seção Disponibilidade da marcação administrativa. Para testar a integração no ambiente local autorizado, reiniciar somente `local_dev.py`; não iniciar o lifespan de produção nem usar banco/credenciais reais.

## Frontend - integração da disponibilidade administrativa

`app/templates/marcar_horario.html` — Frontend, **Liberado** após integrar a consulta. A grade separa madrugada, manhã, tarde e noite e atualiza quando data, barbeiro ou serviços mudam. A seleção é limpa e o envio bloqueado durante a atualização. O formulário preserva `POST /marcar-horario`, `#marcacao-hora` e todos os campos de negócio. A recusa já devolvida pelo POST aparece com escape HTML.

Verificações em Node.js com respostas simuladas para parâmetros, períodos, teclado, envio, respostas fora de ordem, lista vazia, sessão expirada, rejeições e repetição. A renderização Jinja2 com dados fictícios validou o contrato do formulário, a ausência de sugestões antigas e o alerta escapado. A conferência visual ficou pendente por falha de conexão com o navegador integrado.

## Solicitação ao Backend - disponibilidade dinâmica na edição administrativa

- **Objetivo aprovado pelo usuário** — aplicar a grade por períodos de `Marcar horário` em `Editar agendamento`, recalculando ao mudar data, barbeiro ou serviços. O próprio agendamento deve ficar fora do cálculo de conflitos.
- **Situação atual** — o GET da edição já passa `exclude_id` ao gerador para a lista inicial. A consulta dinâmica `GET /api/agendamentos/horarios-disponiveis` só atende à criação e não recebe esse identificador. A lista inicial da edição usa intervalo adicional de 10 minutos, enquanto o POST verifica sobreposição sem esse intervalo.
- **Backend** — confirmar um contrato autenticado para consulta na edição. Sugestão: aceitar `agendamento_id` como parâmetro opcional da consulta atual, validar que o agendamento existe e pode ser editado antes de excluí-lo dos conflitos, e aplicar o mesmo critério do POST da edição. Confirmar a regra quando não houver serviços selecionados, situação em que o POST atual usa duração padrão de 30 minutos.
- **Horário atual fora da grade** — a interface de edição atual oferece o horário salvo mesmo fora das sugestões. Para a nova grade, confirmar como devolver esse horário com precisão de minuto quando data e barbeiro permanecerem os mesmos e o intervalo recalculado couber. Ausência na grade regular de dez minutos, por si só, não deve tirar uma opção válida já usada pelo agendamento.
- **Frontend** — após o aceite e a confirmação do contrato, reaproveitar a grade existente, preservar `POST /editar-agendamento/{agendamento_id}` e os nomes `cliente`, `barbeiro`, `data`, `hora` e `servico`. Manter selecionado um horário ainda válido e bloquear o envio durante a consulta, em caso de falha ou quando faltar horário disponível selecionado.
- **Estado** — solicitação registrada. Aceite e contrato do Backend pendentes. Nesta etapa, apenas o arquivo de coordenação foi atualizado.

## Frontend - cabeçalho e sino do painel administrativo

`app/templates/base.html` — Frontend, **Liberado** após ajustar o cabeçalho, o menu compacto abaixo de 1024 px e a largura e rolagem do painel do sino. IDs, links por perfil e JavaScript de notificações preservados. A renderização em Jinja2 foi conferida para visitante e três perfis, o menu foi exercitado com DOM simulado e os 21 testes existentes de JavaScript passaram. Conferência visual no navegador pendente.

Pendência de comportamento observada: o botão de som inicial some quando `atualizarDropdown` reconstrói o conteúdo. A revisão visual preservou esse código.

### Ajuste do controle de som do sino

`app/templates/base.html`, `app/static/js/notificacoes.js` e `tests/notificacoes.test.cjs` — Frontend, **liberados** após manter o botão de som no cabeçalho durante atualizações, restaurar o clique e apresentar ícone, rótulo e estado acessível. A preferência usa a chave existente `notificacao_som_mutado`. Os 23 testes Node.js passaram, incluindo lista vazia, atualização com aviso, alternância de preferência e retomada do áudio simulada. A renderização em Jinja2 confirmou o controle nos três perfis. A reprodução de áudio em navegador real segue pendente.

## Frontend - visual do cadastro e da lista de clientes

| Arquivo | Responsável | Estado |
| --- | --- | --- |
| `app/templates/clientes/cadastrar_cliente.html` | Frontend | **Liberado** após ajustar o formulário e a lista de recentes. |
| `app/templates/clientes/lista_clientes.html` | Frontend | **Liberado** após ajustar a apresentação da lista completa. |
| `app/templates/clientes/editar_cliente.html` | Frontend | **Liberado** após alinhar campos e ações ao painel. |

A renderização em Jinja2 com dados fictícios conferiu listas vazias e preenchidas, avisos escapados e preservação de rotas, campos, IDs e JavaScript. A conferência visual no navegador ficou pendente por falha de conexão. Na edição rápida já existente, o telefone formatado pode conflitar com a validação que aceita apenas dígitos, e nomes com apóstrofo podem interromper a ação embutida. Esses comportamentos ficam fora desta etapa visual.

Ajuste posterior autorizado — `app/templates/clientes/cadastrar_cliente.html` **liberado** após corrigir a edição rápida. O formulário recebe apenas os dígitos do telefone cadastrado, e a lista conserva o número formatado. Nome, telefone, data e ID são lidos como dados do botão. Jinja2 e Node.js com dados fictícios validaram o nome com apóstrofo e aspas, a remoção de pontuação, a rota de edição e o cancelamento. A conferência no navegador segue pendente.

## Lista completa de clientes - busca, paginação e visitas

- **Escopo aprovado** — pesquisa por parte do nome ou por telefone com ou sem pontuação, 25 clientes por página, ordem alfabética, contagem de visitas visível e retorno à mesma busca/página após edição iniciada na lista completa.
- **Frontend** — `app/templates/clientes/lista_clientes.html` **liberado** após exibir `visitas_ultima_semana` na tabela e nos cartões. A contagem atual inclui agendamentos de sete dias atrás até hoje, sem filtro de confirmação ou pagamento. Renderização Jinja2 testada com dados fictícios, contagens zero e três, lista vazia e ordem e ações preservadas. Conferência visual pendente.
- **Backend** — confirmar o contrato de busca e paginação de `GET /lista-clientes`, mantendo os papéis, a rota e o contexto existente. Proposta: aceitar `q` e `pagina`, paginar após filtrar, ordenar por nome com desempate por ID e devolver a busca, página atual, intervalo exibido, total filtrado e total de páginas. Preservar `cliente` e `visitas_ultima_semana` em cada item e calcular as visitas em lote para os clientes da página, sem mudar o critério atual.
- **Retorno da edição** — alinhar como transportar a busca e a página nos links da lista e no retorno de `/editar-cliente/{cliente_id}`. Preservar o retorno padrão dos acessos iniciados pelo cadastro de clientes.
- **Estado** — busca, paginação e retorno filtrado aguardam aceite e contrato do Backend. A etapa de exibição das visitas usa os dados que já existem.

### Atualização solicitada - total histórico por cliente

O usuário pediu que a lista mostre o **total histórico de visitas do cliente**, substituindo a métrica semanal. A proposta é contar os agendamentos vinculados ao cliente que continuam registrados, de qualquer data até hoje, mantendo o critério atual de incluir registros independentemente de confirmação ou pagamento. Agendamentos de dias futuros ficam fora do total.

- **Backend** — incluir a métrica histórica no contrato da lista, por exemplo em `visitas_total`, calculada em lote para os clientes da página. Preservar `visitas_ultima_semana` para consumidores que ainda dependam dela. A tarefa usa os dados existentes e dispensa contador persistido ou migração.
- **Frontend** — após a confirmação do contrato, trocar a coluna e o rótulo do cartão para **Total de visitas** e explicar a métrica conforme o critério entregue. A tela continua identificando a contagem disponível como semanal enquanto a métrica histórica estiver pendente.

## Frontend - visual do cadastro de barbeiros

`app/templates/admin/barbeiros.html` — Frontend, **Liberado** após atualizar os campos e a lista da equipe com cartões no celular. Renderização Jinja2 com dados fictícios confirmou lista preenchida e vazia, avisos escapados, campos, rotas e confirmação de exclusão preservados. Conferência visual no navegador pendente.

Pendência fora desta etapa: o menu exibe Barbeiros para `admin` e `super_admin`, enquanto o router atual só aceita `admin`.

## Frontend - visual do cadastro de serviços

`app/templates/administrador/servicos.html` — Frontend, **Liberado** após alinhar formulário, cartões no celular e avisos já fornecidos pela rota. O campo de duração passou a ter um único valor HTML, usando o valor salvo na edição e 30 no cadastro. Renderização Jinja2 com dados fictícios confirmou edição de 45 e 0 minutos, cadastro, estado vazio, mensagens escapadas e ações preservadas. Conferência no navegador pendente.

Pendência de Backend: o menu mostra Serviços ao `super_admin`, mas as rotas aceitam apenas `admin`. O ajuste de confirmação da exclusão está registrado junto ao de Produtos.

## Frontend - visual do cadastro de produtos

`app/templates/administrador/produtos.html` — Frontend, **Liberado** após alinhar formulário, cartões no celular e estados de estoque. Validação em Jinja2 com dados fictícios confirmou os casos de 0, 4 e 5 unidades, a lista vazia, rotas, campos, confirmação e avisos escapados. A conferência visual no navegador segue pendente.

Pendência de Backend: o menu mostra Produtos ao `super_admin`, mas as rotas aceitam apenas `admin`.

Ajuste de confirmação autorizado em 25/11/2026 — `app/templates/administrador/servicos.html` e `app/templates/administrador/produtos.html` **liberados**. O nome é lido como texto de um atributo HTML escapado. A renderização Jinja2 e a execução em Node.js validaram os links, o texto com apóstrofo, aspas e `&`, e as duas decisões da confirmação com dados fictícios. As rotas de exclusão foram preservadas. Conferência no navegador pendente.

## Frontend - visual do dashboard financeiro

`app/templates/estatisticas.html` — Frontend, **Liberado** após destacar o faturamento do período, reorganizar os filtros e apresentar o faturamento por barbeiro em cartões ou tabela. A antiga coluna sem dados foi retirada. Foram preservados os cálculos, `/estatisticas`, os atalhos `tipo`, os parâmetros `inicio` e `fim` e o ID `filtro-personalizado`. A renderização Jinja2 com dados fictícios confirmou os cinco períodos, o formulário preenchido no filtro personalizado, a moeda e o estado vazio. A conferência visual no navegador segue pendente.

Pendências fora desta etapa: o relatório consulta os preços atuais de serviços e produtos para calcular períodos anteriores. A rota aceita apenas `admin`, mas o menu de Relatórios também aparece para `super_admin`.

## Frontend - tela inicial do painel

`app/templates/home.html` — Frontend, **Liberado** após priorizar Agenda e Novo agendamento e compactar o início no celular. A renderização Jinja2 com sessões fictícias confirmou a ordem dos atalhos, a preservação dos links, IDs e condições de exibição nos três perfis. A conferência visual no navegador segue pendente.

Pendência preexistente: o bloco de atalhos administrativos do início depende de `is_admin`, enquanto o login atual grava o perfil em `user_role`. A condição da tela foi preservada nesta revisão visual.

Ajuste posterior — `app/templates/home.html` **liberado** após trocar a chave legada pelo perfil atual, `user_role`. A recepção mantém o link de acesso de administrador, e o perfil `admin` vê os atalhos de Serviços, Produtos e Relatórios. O `super_admin` mantém os atalhos comuns da tela inicial, pois essas três rotas ainda exigem `admin`. Os três perfis foram conferidos com sessões fictícias, sem mudar permissões de rota.


## Ponto 5.1 - base do registro durável de envios - 22/11/2026

Autorização explícita recebida: criar os arquivos do registro de envios e da migração e validar somente em bancos descartáveis. Não aplicar em banco local existente ou produção. O Git foi conferido. Lida a nova entrega do Frontend: a grade administrativa foi integrada no template e liberada por aquele agente; sua conferência visual segue pendente e seus arquivos serão preservados.

Esta primeira etapa prepara a infraestrutura de envios, sem ativar novo worker no lifespan nem trocar os produtores atuais de lembretes/aniversários/rotas. Reservados pelo Backend: novos `app/models/envio_whatsapp.py`, `app/services/resultado_whatsapp.py`, `app/services/envio_whatsapp_service.py`, rascunho `migrar_envios_whatsapp.py`, testes específicos e de PostgreSQL, `app/services/whatsapp_service.py` (somente resultado estruturado e logs seguros), documentação nova e este registro.

Impactos: modelo com metadata separada da Base atual e sem import em main/models.__init__, para não acrescentar tabela ao create_all normal. Migração sem leitura de .env, URL de conexão ou execução automática; funções recebem exclusivamente conexão fornecida pelo chamador e exigem autorização explícita. Referências numéricas serão snapshots opcionais, sem cascatas/FKs para tabelas atuais; a identidade idempotente deverá usar UUID de origem persistente, independente da reutilização de IDs. A adoção futura pelos produtores precisa definir/persistir essa identidade antes de ser ativada.

Estados planejados: pendente, reservado, enviando, aceito_api, rejeitado, incerto e cancelado. Reserva atômica; intenção de envio confirmada antes de HTTP; HTTP sem transação aberta; token impede atualização por worker vencido. Reserva expirada antes da intenção de envio pode retornar à fila; envio iniciado e abandonado torna-se incerto, sem retentativa automática. Só falhas comprovadas anteriores ao envio poderão ter retentativa limitada. HTTP 200/201/202 mantém o True atual, significando aceitação pela API, sem prometer entrega/leitura. Demais chamadores manterão a assinatura bool existente nesta etapa.

A função atual imprime telefone, corpo de resposta e texto de exceção; esses logs podem conter dados pessoais ou segredos. A alteração removerá esses conteúdos dos novos logs de transporte, sem copiar/alterar valores de configuração. Nenhuma credencial será registrada nesta documentação. Não haverá nova dependência, rota, formulário, mudança de pagamento/estoque ou schema atual. Validar a infraestrutura com falhas simuladas, SQLite temporário e PostgreSQL descartável, sem WhatsApp real. A duplicidade dos robôs atuais só estará resolvida após a adoção posterior desta base, não nesta etapa preparatória.


## Conclusão Backend: ponto 5.1 preparado e testado - 22/11/2026

Concluída a primeira etapa autorizada: arquivos do registro durável, migração em rascunho e validação exclusivamente descartável. **O ponto 5 completo continua em andamento: não foi ativado o novo processamento nos robôs/rotas.** A autorização recebida não incluiu migrar banco local existente nem produção, e nenhum desses bancos foi alterado.

Entregue:

- `app/models/envio_whatsapp.py`: tabela de envios com chave única, estados e reservas. Metadata própria, sem import no main ou em models.__init__, sem acrescentar tabela ao create_all atual. IDs numéricos são snapshots sem cascatas; a chave usa UUID de origem + tipo + referência + destino lógico.
- `app/services/envio_whatsapp_service.py`: inserção idempotente na transação do chamador, reserva atômica, token por worker, expiração, confirmação de intenção antes do HTTP e resultado persistido depois, sem conexão/transação aberta durante transporte. Reservas abandonadas antes do início podem retornar à fila; envio iniciado abandonado ou resultado incerto não é repetido automaticamente. Máximo de três tentativas somente para falhas comprovadas anteriores ao envio, com esperas de 60 e 120 segundos e respeito à expiração.
- `app/services/resultado_whatsapp.py` e transporte detalhado: aceitação, rejeição, falha anterior ao envio e incerteza. HTTP 200/201/202 mantém o critério legado de True, sem prometer entrega/leitura. `enviar_mensagem_automatica` conserva nome, parâmetros e retorno bool; payload, URL, configuração e timeout preservados. Logs do transporte não mostram telefone, texto, corpo do provedor, URL ou exceções brutas. Não foram reproduzidas credenciais.
- `migrar_envios_whatsapp.py`: sem descoberta de URL, conexão própria ou CLI de execução. Funções recebem conexão autorizada; criação recusa tabela existente, reversão recusa estrutura desconhecida ou tabela com registros. O import do model passa pelo pacote atual de models, mas a migração não utiliza a engine global. Esta fase não autoriza executar essas funções contra bancos existentes.
- `docs/ENVIOS_WHATSAPP.md`: arquitetura, transações, estados, política de retentativa, limites e requisitos para adoção. Não há endpoint ou ajuste de Frontend nesta entrega.

### Resultados reais de testes

**52 testes Python direcionados aprovados em Python 3.11.15/UTF-8 (56,759s)**, incluindo **30 novos testes** de transporte/registro durável e regressões de lembretes, cancelamento, aceite de fila e inicializador isolado. Cobertura: chave única, identidade independente de IDs reutilizados, anos distintos, rollback junto com operação fictícia, duas engines SQLite, confirmação antes do transporte, pool sem conexão ocupada durante envio, expiração, reserva retomada, token antigo, falha após HTTP antes do commit, estado incerto, retentativa limitada, dados sensíveis ausentes dos logs, payload/retorno legado e falha de encerramento do cliente após resposta aceita. Migração/reversão foram exercitadas somente em SQLite temporário; a reversão preserva outras tabelas e recusa apagar envios.

**Dois cenários aprovados em PostgreSQL 15.18 descartável**: criação/reversão da nova tabela, registro concorrente, reserva com duas transações simultaneamente abertas usando SKIP LOCKED e persistência do resultado (14,461s); processamento de resultado incerto sem reenvio (4,434s). Snapshots dos dados anteriores do schema descartável foram preservados. Containers e dados removidos pelo executor.

Ocorrências tratadas, sem mascarar falhas: a primeira execução de 52 testes terminou com um erro por impressão de emoji em console Windows CP1252, no reminder_service preexistente. O teste foi repetido isoladamente com `-X utf8` e passou (9,778s), seguido de toda a bateria de 52 sem falhas. Nenhuma variável de ambiente/.env ou regra de lembrete foi alterada para isso. A primeira tentativa PostgreSQL parou antes de criar container porque o Docker Desktop estava desligado; ele foi iniciado com autorização e os dois cenários foram repetidos com êxito. Os 26 testes iniciais da infraestrutura já haviam passado antes dos quatro cenários adicionais. Avisos existentes de depreciação e logs de falha simulada dos testes continuam identificados como tal.

Comando da bateria final: `.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -k WhatsAppOutboxTests -k WhatsAppTransportTests -k ReminderRescheduleTests -k CancellationNoticeTests -k QueueAcceptancePersistenceTests -k LocalEnvironmentTests -v`. PostgreSQL: mesmo Python com `-X utf8 -B tests/run_postgresql_validation.py --somente test_whatsapp_registry_and_claims_are_atomic_on_postgresql` e `--somente test_whatsapp_uncertain_result_is_not_retried_on_postgresql`. `git diff --check` revisado sem erros.

### Próxima etapa e limites

Antes de ativar: persistir identidades UUID de origem; definir a transição dos booleanos legados de aniversário sem inferir ano de envio, retenção de dados e ordem dos eventos; integrar registro à transação dos produtores, invalidar pendências em mudança/cancelamento/pagamento e adaptar o ambiente local para simular o transporte detalhado. Incluir tanto o robô quanto o envio de aniversário disparado por GET da agenda: `listar_agendamentos` chama `enviar_parabens_aniversariantes`, que também tenta envio. Alterar somente o loop não elimina essa concorrência. Os links/declarações manuais existentes e os callers bool precisarão de semântica explícita para resultado incerto; False não comprova ausência de envio.

A geração de UUID de origem nos cadastros ainda não foi implementada, e os booleanos/rotas atuais permanecem. A nova estrutura não se conecta sozinha ao banco existente. Os riscos de duplicidade/perda dos fluxos atuais continuam até a adoção, portanto não apresentar o ponto 5 como correção integral já ativa. A migração/ativação em banco persistente exigirá autorização própria. Reversão desta etapa preparatória: remover somente arquivos/imports/trecho de transporte e testes desta entrega, preservando os trabalhos anteriores. Não restaurar arquivos inteiros; nenhum rollback de banco existente é necessário porque não foi migrado.

**Liberados pelo Backend:** model e serviços novos, rascunho de migração, `app/services/whatsapp_service.py`, testes novos/validador PostgreSQL e documentação desta etapa. Nenhum template/JavaScript de outro agente foi editado. O registro recente do Frontend de integração da grade foi preservado; o consumo da nova consulta foi também confirmado por leitura do template, sem teste visual nesta tarefa.

Não houve servidor/lifespan de produção, WhatsApp real, consulta de dados reais, migração em banco existente, edição de .env/credenciais/dependências, commit, push ou deploy.


## Ponto 5.2 - integração opcional dos produtores - 22/11/2026

O usuário autorizou ampliar o rascunho com UUID opcional em clientes/agendamentos e testar somente em bancos descartáveis. A decisão sobre aniversário legado foi explicada e continua pendente de resposta; não escolher política global silenciosamente. Nenhum banco existente será migrado ou ativado.

Reservados pelo Backend: `migrar_envios_whatsapp.py`, novo `app/services/origem_whatsapp_service.py`, novo adaptador de automações, `app/services/envio_whatsapp_service.py`, `app/services/reminder_service.py`, somente a função de aniversário em `app/services/whatsapp_service.py`, testes novos/PG e documentação desta etapa. Nenhum template, JavaScript, rota, configuração de ambiente ou model atual será editado.

Impactos planejados: colunas UUID serão acessadas por projeções Core exclusivas do novo fluxo, sem acrescentar colunas ao mapeamento ORM atual. SELECT/INSERT existentes continuarão funcionando em bancos ainda não migrados. O UUID é atribuído atomicamente na origem. Sessões explicitamente preparadas para o modo durável recebem hook transacional para invalidar pendências em remarcação, pagamento, mudança de dados ou exclusão; remarcação troca a identidade da revisão para permitir também A→B→A sem confundir lembretes antigos. O hook não será instalado nas sessões normais por padrão.

As funções atuais receberão somente argumento opcional keyword-only para um adaptador, preservando nomes e chamadas existentes. Sem adaptador, o comportamento legado permanece. Com adaptador, os produtores registram eventos na transação do chamador, sem HTTP e sem commit próprio. O processador ganha callbacks opcionais de validação antes de confirmar intenção e de atualização das flags depois da aceitação. Nenhum worker novo será ligado no main/lifespan nesta etapa. Mensagens/janelas de lembretes serão reutilizadas, sem duplicar os templates de texto.

A integração do serviço de aniversário compartilhado com a agenda será preparada, mas a ativação da rota, apresentação de estados pendentes/incertos e ações manuais continuará exigindo revisão coordenada antes de ligar o novo modo. Não apresentar infraestrutura desativada como correção de produção concluída. Testes usarão somente dados fictícios, transporte injetado e SQLite/PostgreSQL descartáveis; aplicar migração em banco existente permanece fora da autorização.


### Ponto 5.2 - regra anual e dependência futura de interface

O usuário esclareceu: quer parabéns em todos os anos. A implementação/testes do novo fluxo usam `pular_aniversario_legado=False`, tratando um flag antigo sem ano como dado insuficiente para comprovar envio no ano corrente. A consequência de possível repetição no primeiro ano de transição foi explicada na conversa. Nenhuma ativação ou atualização de flag real foi feita. A deduplicação passa a ser por identidade/ano quando o novo modo for ativado; não inferir que o booleano antigo identifica um ano específico.

O serviço compartilhado de aniversário já admite adaptador opcional, mas o GET da agenda ainda não o recebe e continua legado. Antes da ativação, reservar em tarefa própria a ligação da rota, consulta anual e rotas manuais. **Solicitação futura ao Frontend, sem edição autorizada nesta tarefa:** a área de aniversariantes precisará distinguir pendente/reservado/enviando, aceitação da API, rejeição e resultado incerto, preservando IDs e URLs. Bloquear Enviar/declaração manual quando puderem duplicar evento em andamento ou incerto; não mostrar aceitação como entrega. O template atual oferece botões sem esse estado, portanto não ligar somente o robô e deixar a agenda antiga enviando em paralelo. Nenhuma alteração incidental do Frontend foi feita.


## Conclusão Backend: ponto 5.2 integrado por opção explícita - 22/11/2026

**Integração opcional concluída e testada; não ativada no sistema atual.** A autorização foi aplicada somente aos arquivos e bancos descartáveis. Não houve migração de banco local existente ou produção. A etapa 5 completa ainda depende de ativação coordenada e dos itens operacionais descritos abaixo.

### O que foi implementado

- O rascunho `migrar_envios_whatsapp.py` prepara/reverte `whatsapp_origem_uuid` nullable e índice único em clientes/agendamentos, sem backfill real e sem mudar o ORM dos models atuais. SELECT/INSERT atuais continuam sem essa coluna e funcionam em banco não migrado. Reversão recusa identidades já usadas ou histórico de envios; não apaga dados para permitir rollback. SQLite garante BEGIN real para DDL; PostgreSQL bloqueia as tabelas de origem.
- `app/services/origem_whatsapp_service.py`: atribuição atômica de UUID e hook somente em sessões explicitamente preparadas. Remarcação de data/hora invalida pendências e muda a identidade da revisão; A→B→A pode receber outro lembrete válido. Pagamento, mudanças relevantes de cadastro/serviços e exclusão invalidam os lembretes/aniversários pendentes, sem apagar históricos nem cancelar eventos de cancelamento/outros fluxos. Operações e invalidação compartilham a transação e o rollback.
- `app/services/automacao_whatsapp_service.py`: coleta durável opcional, validação de origem/horário/pagamento/destinatário antes da intenção de envio e atualização das flags depois de aceitação pela API. Filtra exclusivamente seus tipos de evento. Envio continua sem transação/conexão aberta; resultado incerto não marca flag nem é repetido automaticamente. Se houver remarcação durante o HTTP, a revisão nova não recebe flag da antiga.
- `reminder_service.py` reutiliza o mesmo texto/seletor para o caminho legado e o novo. As duas funções de verificação e o serviço compartilhado `enviar_parabens_aniversariantes` receberam somente o argumento keyword-only opcional `envios_duraveis`. Sem adaptador, o comportamento atual permanece; com ele, registram eventos, sem HTTP/commit próprio. Nenhuma URL, método, campo de formulário ou template foi alterado.
- Aniversário anual no novo modo: identidade do cliente + ano, com configuração prevista `pular_aniversario_legado=False`, conforme o pedido de envio em todos os anos. O flag antigo sem ano não comprova envio no ano corrente. A possível repetição no primeiro ano de transição foi informada na conversa. Depois de haver histórico, repetição de coleta no mesmo ano não duplica e o ano seguinte recebe novo evento. Não foi inferido ano de envio de dados antigos.

### Testes e revisão

**23 testes novos aprovados** inicialmente em 98,605s; após revisão e ajuste de ordem de locks, **os 23 foram repetidos e aprovados em 55,449s**. Cobertura: migração/reversão direcionada, ausência de coluna extra no ORM, fluxo legado em banco não migrado, UUID e evento no mesmo rollback, idempotência da coleta, três textos/janelas, flags após aceitação, resultado incerto, remarcação/pagamento/telefone/exclusão, ID reutilizado, preservação do cancelamento, A→B→A, remarcação durante HTTP, mensagem personalizada e aniversário em dois anos seguidos com flag antigo True.

**52 regressões direcionadas aprovadas em 101,166s**, incluindo a infraestrutura/transporte da etapa 5.1, lembretes legados, cancelamento, fila e ambiente local. Total de **75 cenários Python distintos em baterias separadas**. Não foi repetida a suíte global completa. Esses 52 não instalam o hook opcional; o ajuste posterior desse hook foi coberto pela repetição dos 23 e pelos testes PostgreSQL abaixo.

**Três cenários PostgreSQL 15.18 aprovados na revisão final:**

1. Edição de cliente versus intenção de envio (4,053s): a primeira transação mantém a origem bloqueada e pg_locks confirma a espera da segunda. A intenção consegue atualizar o evento antes de liberar a origem; a edição termina depois, sem inversão de locks.
2. Migração/reversão UUID, produtores concorrentes e revisão A→B→A (8,204s): concorrentes obtêm o mesmo evento/UUID; uma nova revisão consegue receber novo lembrete, preservando os demais dados do schema descartável.
3. Aniversário anual (8,750s): flag legado True não bloqueia o primeiro evento configurado, duas coletas concorrentes não duplicam e o ano seguinte envia novamente uma única vez.

Os dois cenários de integração já tinham passado antes da revisão; foram repetidos após o ajuste e acompanhados do novo teste de ordem de locks. Nenhuma falha de regra foi ocultada. Os avisos de tempo de callback do asyncio, depreciações existentes e mensagens de falha simulada não foram tratados como aprovação visual. Containers e dados descartáveis foram removidos pelo executor. Python 3.11.15 com `-X utf8`; WhatsApp/HTTP externo bloqueados.

Comandos executados:

- `.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_whatsapp_producers.py -v`
- Mesmo Python com `-m unittest discover -s tests -k WhatsAppOutboxTests -k WhatsAppTransportTests -k ReminderRescheduleTests -k CancellationNoticeTests -k QueueAcceptancePersistenceTests -k LocalEnvironmentTests -v`.
- Mesmo Python com `tests/run_postgresql_validation.py --somente test_customer_edit_and_send_intent_use_same_lock_order_on_postgresql`, depois `--somente test_durable_reminder_producers_and_revisions_on_postgresql` e `--somente test_durable_birthdays_send_once_each_year_on_postgresql`.

`git diff --check` revisto. Não houve alteração de dependências, credenciais, .env ou dados reais. Nenhum servidor/lifespan de produção, WhatsApp real, commit, push ou deploy foi executado.

### O que falta antes da ativação

1. Preparar uma simulação local nova e explicitamente autorizada, com o transporte detalhado simulado, sem migrar o banco local atual como efeito incidental.
2. Ligar o adaptador a todos os produtores de aniversário e às sessões dos escritores. O GET da agenda ainda chama o serviço sem adaptador e filtra pelo booleano antigo. Não ativar apenas o robô: isso manteria envios legados paralelos. Os hooks observam ORM; SQL bruto/bulk exige revisão e não reconstrói A→B→A sozinho.
3. Integrar as rotas manuais ao controle anual e coordenar o Frontend para estados pendentes/em envio/incertos, preservando IDs/URLs. A janela do novo modo é 08:05–23:00, também no helper opcional compartilhado; a ativação precisa considerar que o caminho antigo da página pode enviar fora dessa janela. Não gerar link manual para um resultado incerto.
4. Definir retenção dos dados pessoais conservando chaves de deduplicação, drenagem/encerramento seguro do worker e logs do novo loop. Criação/remarcação/cancelamento/fila no registro durável continuam em etapas próprias.
5. Executar migração e ativação em banco persistente somente após autorização/backup e validação do conjunto. GitHub/Fly.io continuam separados desta etapa.

Não foi instalado listener global, nem alterados main/get_db/local_dev/models/rotas/templates/JavaScript. O fluxo corrente continua legado, portanto não declarar que a duplicidade em produção já está eliminada. Reversão desta etapa de código é seletiva: retirar os novos kwargs/delegações/helpers/hook/adaptador e funções de rascunho/testes acrescentadas aqui, preservando o transporte/resultados da etapa 5.1 e todo o trabalho do Frontend. Nenhum banco existente foi migrado e não precisa de rollback nesta entrega.

**Liberados pelo Backend:** `migrar_envios_whatsapp.py`, `app/services/origem_whatsapp_service.py`, `app/services/automacao_whatsapp_service.py`, `app/services/envio_whatsapp_service.py`, `app/services/reminder_service.py`, trecho de aniversário de `app/services/whatsapp_service.py`, `tests/test_whatsapp_producers.py`, validador PostgreSQL e documentação. A solicitação futura ao Frontend da seção anterior permanece registrada, sem implementação automática. Detalhes atualizados em `docs/ENVIOS_WHATSAPP.md`, seção Atualização 5.2.


## Ponto 5.3 - simulação descartável e proteção das ações manuais - 22/11/2026

O usuário pediu a próxima etapa e confirmou retomar deste ponto. Escopo: simulação nova separada do banco local atual, ligação opcional da agenda e proteção manual, sem ativação de produção. Git e instruções foram conferidos; as mudanças atuais do Frontend serão preservadas.

Reservados pelo Backend: `app/services/automacao_whatsapp_service.py`, somente a delegação opcional de aniversário em `whatsapp_service.py`, trechos de listagem/aniversário manual em `app/routers/agenda.py`, novo worker controlado, novo `local_automacoes.py`, extensão opcional de porta em `local_dev.py`, testes específicos/PG e documentação. Não editar templates, JavaScript, models, main/get_db, .env ou dependências.

Impactos: o novo modo será obtido de `app.state.envios_duraveis`, ausente por padrão. Sem ele, agenda e ações manuais continuam no caminho atual. Com ele, a listagem usa o histórico anual e disponibiliza estado/permissões no contexto, e as ações manuais compartilham o bloqueio da origem com o processador. Manual pode cancelar pendente/reservado antes da intenção de HTTP; envio em andamento, aceito pela API ou incerto não gera novo link. Handoff manual é registrado como declaração/início manual, nunca como entrega comprovada. URLs, métodos, campos e autenticação existentes serão preservados. Não será adicionada uma ação de reenvio de resultado incerto.

A simulação será sempre criada em diretório temporário novo, sem aceitar banco/estado preexistente, usando somente dados fictícios e mocks. Não executar main.lifespan nem Compose. A porta de demonstração será 8001, mantendo 8000 do ambiente atual. O teste --check usará ASGI, sem iniciar servidor HTTP. O lançamento interativo ficará disponível para execução manual, com dados descartados ao encerrar. Todos os aliases da mesma fábrica de sessões receberão preparação apenas dentro desse processo novo e serão restaurados ao sair. Nenhuma migração será aplicada em banco existente.

Contrato previsto ao Frontend, sem edição nesta tarefa: contexto `envios_duraveis_ativo`; cada item de aniversário conserva cliente/status/mensagem e acrescenta `estado_envio`, `pode_enviar_manual`, `pode_marcar_manual` e `motivo_bloqueio`. Pendente/reservado pode ser assumido manualmente com cancelamento atômico do automático; enviando/aceito/incerto devem bloquear novo envio. A marcação de declaração manual pode concluir um handoff já iniciado, sem novo link. A interface atual ainda precisa consumir essas permissões e mostrar os erros, pois seus handlers escondem o cartão antes da resposta. O Backend impedirá o envio duplicado mesmo antes dessa adaptação visual.


## Conclusão Backend: ponto 5.3 em simulação descartável - 23/11/2026

**Implementação opcional e validação concluídas; produção continua sem ativação do novo modo.** Esta conclusão atualiza a reserva de 22/11 e as pendências históricas de 5.2 sem apagar os registros anteriores. Git/branch foram conferidos novamente: `preparacao/ambiente-seguro`, com alterações anteriores de Backend/Frontend preservadas. Não houve edição de templates/JavaScript pelo Backend nesta etapa.

### Entrega e impactos

- `app/services/automacao_whatsapp_service.py`: listagem anual para o painel e ações manuais coordenadas com a intenção de envio. Origem bloqueada antes do evento; cancelamento atômico de pendente/reservado, recusa para enviando/aceito/incerto e declaração manual idempotente. Telefone inválido bloqueia ações e, sem evento, recebe estado explícito `telefone_invalido`.
- `app/routers/agenda.py` e somente a delegação opcional de aniversário em `app/services/whatsapp_service.py`: integração por `app.state.envios_duraveis`. Sem esse atributo, permanece o caminho anterior. Rotas, métodos, campos, papéis e IDs não foram renomeados. Erros de domínio nas ações manuais usam rollback e redirecionamento 303 com `erro` genérico.
- Novo `app/services/worker_whatsapp_service.py`: ciclo limitado a 25 candidatos e loop de 60 segundos por padrão; transporte injetado, parada/cancelamento e logs genéricos. Não registrado no lifespan de produção.
- Novo `local_automacoes.py`: banco/estrutura adicional somente em pasta temporária nova; todos os aliases da mesma fábrica usam sessões preparadas apenas nesse processo e são restaurados ao sair. Transporte detalhado simulado, três perfis, diagnóstico autenticado exclusivo `/_simulacao/automacoes`, dados descartados ao encerrar. Recusa Fly.io e estado preexistente. Cookie próprio e chave aleatória somente em memória preservam a sessão de 8000; portas diferentes não isolam cookies.
- `local_dev.py`: apenas suporte opcional a porta, conservando 8000 por padrão. Simulação nova usa 8001. Não migra o banco persistente existente.
- Novos testes em `tests/test_whatsapp_simulation.py`, cenário adicional em `tests/run_postgresql_validation.py` e documentação em `DESENVOLVIMENTO_LOCAL.md` / `docs/ENVIOS_WHATSAPP.md`.

### Contrato disponível ao Frontend e trabalho pendente

**Ajuste visual ainda necessário, sem implementação automática pelo Backend:** contexto `envios_duraveis_ativo` indica o modo novo. Cada item mantém `cliente`, `status`, `mensagem` e acrescenta:

| Campo | Uso |
| --- | --- |
| `estado_envio` | Estado técnico ou projeção manual/janela/telefone inválido. |
| `pode_enviar_manual` | Autoriza apresentar a ação Enviar; a rota revalida sob bloqueio. |
| `pode_marcar_manual` | Autoriza declarar envio manual; a rota revalida sob bloqueio. |
| `motivo_bloqueio` | Mensagem genérica para explicar a recusa, quando disponível. |

- `pendente` / `reservado`: pode assumir manualmente antes da intenção, cancelando o automático. Isso substitui a recomendação preliminar de bloquear toda pendência.
- `enviando`, `aceito_api`, `incerto`: bloquear as duas ações e não oferecer outro link como fallback. `status=enviado_auto` é alias legado de aceitação, não confirmação de entrega.
- `manual_iniciado`: não abrir outro envio; permite declaração posterior. `manual_declarado`: não abrir outro envio; declaração repetida permanece idempotente. No banco ambos são cancelados com código específico, sem inventar comprovante de entrega.
- Sem evento fora da janela: `aguardando_janela` / `janela_encerrada`; ações manuais continuam possíveis para telefone válido. Com telefone inválido, ambas as permissões são falsas; sem evento, estado `telefone_invalido`.
- Conservar `aniv-item-{id}`, `/enviar-parabens-whatsapp/{cliente_id}` e `/marcar-parabens-enviado/{cliente_id}` e seus métodos atuais. Considerar as permissões fornecidas em vez de inferi-las só pelo texto de status.
- O template atual ainda oferece botões sem ler esses campos e remove o cartão antes da resposta HTTP. Ajustar a apresentação para aguardar o resultado e mostrar a recusa genérica recebida por `erro`, preservando o cartão quando a ação falhar. O Backend já impede novo link nos estados bloqueados; isso não resolve sozinho a apresentação.

As rotas manuais continuam GET com efeito de escrita. POST/CSRF exige etapa e autorização específica de contrato; não foi alterado aqui. Não ativar o conjunto em produção antes da integração visual e revisão de todos os escritores. O risco de repetição no primeiro ano ao ignorar booleano legado sem ano permanece o já explicado em 5.2; a configuração solicitada continua `pular_aniversario_legado=False`.

### Resultados verificados

**61 cenários Python distintos aprovados em baterias separadas:** 60 em 107,501s e o teste adicional de telefone inválido em 6,708s. Incluem 21 testes novos de rotas, ciclo, cancelamento, logs e isolamento e regressões de produtores, autenticação e integração com templates. Não foi repetida a suíte global completa. Comando da bateria de 60:

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -k DurableBirthdayRoutesTests -k DurableWorkerTests -k DisposableAutomationEnvironmentTests -k WhatsAppProducerTests -k LocalEnvironmentTests -k AccessTests -k FrontendIntegrationTests -v
```

O teste `test_invalid_phone_is_not_reported_as_closed_window` foi adicionado depois e executado separadamente com `-k` e o mesmo interpretador. Uma nova execução do comando acima incluirá esse teste.

**Um cenário PostgreSQL 15.18 aprovado (3,198s):** duas ações manuais concorrentes produzem somente um início; no ano seguinte, o teste confirma em pg_locks a espera da ação manual enquanto o worker mantém a origem bloqueada e confirma intenção. A ação manual então é recusada sem apagar histórico. Container/banco descartáveis removidos pelo executor; nenhum HTTP externo.

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B tests/run_postgresql_validation.py --somente test_manual_birthday_and_worker_coordination_on_postgresql
```

Em 23/11/2026, após o isolamento do cookie, passou novamente:

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B local_automacoes.py --check
```

Verifica os três perfis, agenda, manutenção do cookie antigo, início/declaração manual, lembrete, aniversário em anos sucessivos, bloqueio após aceitação e resultado incerto, diagnóstico autenticado e remoção do adaptador no encerramento. Usa ASGI, sem servidor HTTP. A revisão final inclui `git diff --check`.

Não foi feita validação visual em navegador nem iniciado o servidor interativo. Para testar manualmente, o comando sem `--check` e os endereços da porta 8001 constam em `DESENVOLVIMENTO_LOCAL.md`. Nada foi publicado. Não houve alteração de dependências, `.env`, credenciais, banco local existente ou produção; nem WhatsApp real, commit, push ou deploy.

### Sequência e reversão

Próximos itens: integração visual pelo Frontend; política de retenção sem perder deduplicação; integração dos demais eventos de WhatsApp em etapas próprias; revisão de todos os escritores e ativação persistente somente com autorização/backup. O ponto 6 de preservação do histórico financeiro continua fora desta implementação.

Rollback desta etapa é seletivo: retirar apenas a ligação opcional nova nas rotas/helper, as funções manuais/painel, worker, inicializador 8001, argumento de porta e testes específicos, preservando a infraestrutura 5.1/5.2 e todo o trabalho anterior/Frontend. Não usar restauração de arquivos inteiros. Nenhum banco existente foi migrado; não há rollback de banco a executar nesta entrega. O processo normal continua sem o adaptador, portanto a simulação pode ser encerrada sem alterar a produção.

**Liberados pelo Backend após validação:** arquivos e trechos listados nesta conclusão. O Frontend pode seguir nos templates, observando o contrato acima; antes de retomar edição de arquivos compartilhados, conferir Git e novas reservas neste documento.

## Frontend - estados dos aniversariantes na Agenda

`app/templates/agendamentos/agendamentos.html` — Frontend, **liberado** após mostrar estados e permissões do modo opcional. Foram preservados os IDs dos cartões, as duas rotas e métodos, e a abertura do WhatsApp em outra aba. A interface deixou de remover o cartão no clique, apresenta a recusa na Agenda que recebe o redirecionamento e diferencia aceitação da API de registro manual. Após abrir o WhatsApp, a tela orienta atualizar a Agenda para consultar o novo estado. O modo atual conserva as ações anteriores.

Validação em Jinja2 dos 12 estados, permissões, avisos escapados e modo atual. `local_automacoes.py --check` passou em simulação descartável com WhatsApp falso. `git diff --check` sem erros. A conferência visual no navegador segue pendente.


## Backend - início autorizado da disponibilidade na edição - 23/11/2026

O usuário autorizou começar pelo item 1 das pendências do Frontend. Git conferido em `preparacao/ambiente-seguro`; preservar mudanças anteriores. Reservados nesta tarefa: somente a consulta `consultar_horarios_administrativos` em `app/routers/api_agendamentos.py`, novo `tests/test_admin_edit_availability.py`, cenário específico em `tests/run_postgresql_validation.py`, `API_DOCUMENTATION.md` e acréscimos neste documento. O template e o POST de edição ficam preservados, assim como main, models, dependências, migrações, .env e bancos existentes.

Contrato planejado: parâmetro opcional positivo `agendamento_id` na consulta atual. Conferir existência e recusar pago antes de excluir o próprio ID. Sem esse parâmetro, preservar a criação e sua exigência de serviços. Na edição, serviços omitidos significam duração de 30 minutos, igual ao POST. Recalcular por serviços únicos, com buffer zero, conflitos entre datas e exceção administrativa de expediente. Para mesma data/barbeiro, incluir o horário salvo em HH:MM quando couber com a nova duração, mesmo fora da grade regular ou depois de 23:50. Não incluir essa opção especial quando data/barbeiro mudarem ou houver conflito. Resposta de edição acrescenta apenas `agendamento_id` às chaves existentes. Consulta sem escrita/reserva; POST continua revalidando sob os bloqueios já existentes.

Testes: ASGI real e SQLite descartável com rede bloqueada, autenticação, pago/inexistente, parâmetros, serviços vazios/duplicados, duração, exclusão própria, adjacência, minuto salvo, troca de contexto, meia-noite, ausência de escrita e revalidação no POST. Validar também com executor PostgreSQL descartável se Docker disponível. O GET antigo da edição ainda terá a lista inicial anterior até a integração da grade pelo Frontend. Nenhuma alteração visual nesta tarefa.


## Entrega Backend - disponibilidade dinâmica da edição - 23/11/2026

**Consulta implementada, testada e liberada para integração pelo Frontend.** Esta conclusão atende à solicitação da seção de disponibilidade dinâmica na edição administrativa e encerra a reserva acima. Não foi editado o template da edição, seu POST ou o gerador compartilhado. Preservadas as demais mudanças de ambos os agentes.

### Contrato final para a grade de edição

```text
GET /api/agendamentos/horarios-disponiveis?agendamento_id=42&data=2030-01-03&barbeiro_id=1&servico_ids=1&servico_ids=2
```

- `agendamento_id` é opcional na consulta geral, mas a grade de edição deve fornecê-lo sempre. Inteiro positivo, existente e não pago. Apenas esse ID é excluído dos conflitos; demais reservas continuam ocupando tempo.
- Os três perfis existentes permanecem autorizados: admin, recepcao e super_admin. Sessões inválidas são recusadas antes de acesso ao banco. Agendamento inexistente retorna 404; pago, 409; parâmetros inválidos, 422. Profissional/serviço desconhecido continua 404.
- Na criação, sem esse ID, serviços continuam obrigatórios e a resposta mantém exatamente as chaves anteriores. Na edição, ao desmarcar todos os serviços, omitir `servico_ids`: duração padrão de 30 minutos, igual ao POST. Com seleção, repetir a chave por ID; duplicados contam uma vez. Não enviar chave com valor vazio.
- Resposta da edição conserva `data`, `barbeiro_id`, `servico_ids`, `duracao_minutos`, `passo_minutos`, `buffer_minutos` e `horarios_disponiveis`, acrescentando somente `agendamento_id`. Cache-Control no-store; nenhum dado de cliente ou telefone.
- Grade regular 00:00–23:50, passo 10 minutos, buffer zero, mesmos conflitos de intervalo do POST, considerando véspera/dia seguinte. Exceção administrativa de expediente, domingos e dias bloqueados preservada.
- Se data e barbeiro continuarem os mesmos, o minuto salvo é incluído quando válido com a nova duração, mesmo fora da grade regular ou depois de 23:50. Ex.: 09:07 / 23:57. É HH:MM, sem mudar os segundos/valor persistido. Se conflitar, não é incluído. Alterar data ou barbeiro não transporta essa opção especial. A lista é ordenada e sem duplicações; passo_minutos descreve apenas a parte regular.
- A consulta é apenas leitura e não reserva horário. O POST mantém a revalidação sob os bloqueios existentes; uma opção consultada pode ser ocupada antes de salvar.

**Próxima ação do Frontend:** integrar essa consulta ao template `app/templates/agendamentos/editar_agendamento.html`, refazendo ao mudar data/barbeiro/serviços e preservando seleção somente se estiver na resposta mais recente. Não reinserir um horário Atual que a consulta recusou. Tratar 401/404/409/422 e falhas sem considerar erro como lista vazia. Bloquear envio durante atualização/falha e descartar respostas fora de ordem. Conservar IDs atuais, `POST /editar-agendamento/{agendamento_id}` e nomes `cliente`, `barbeiro`, `data`, `hora`, `servico`. O GET antigo ainda gera a lista inicial com o buffer anterior e o template acrescenta Atual por conta própria: isso será substituído pela consulta na integração da grade, não foi alterado incidentalmente pelo Backend.

Documentação de API ampliada em `API_DOCUMENTATION.md`, seção Disponibilidade na edição administrativa. Não precisa criar endpoint adicional nem alterar contratos de gravação.

### Verificações executadas

**51 testes Python direcionados aprovados em Python 3.11.15, UTF-8 (99,672s)**: 16 novos da consulta de edição, 18 da consulta de criação, oito de edição administrativa e nove de bloqueio de agendamentos pagos. ASGI real e SQLite em memória, sem lifespan nem rede externa. Cobrem exclusão própria, demais conflitos e adjacência, duração recalculada e fallback, serviços duplicados/inválidos/vazios, três perfis e recusa antes do banco, pago/inexistente, minuto salvo com duração válida/inválida, mudança de contexto, meia-noite, domingos/bloqueios/passado, consulta somente SELECT e revalidação no POST após outra reserva ocupar a opção consultada.

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -k AdminEditAvailabilityTests -k AdminAvailabilityTests -k AdminEditTests -k PaidBookingLockTests -v
```

**Um cenário adicional PostgreSQL 15.18 aprovado (8,177s)**: exclusão própria, precisão do minuto salvo, colisão com outro atendimento, serviços vazios/30 minutos, mudança de profissional, inexistente/pago e preservação dos registros. Banco/container exclusivos da validação, em loopback, com HTTP externo/WhatsApp bloqueados. Container e dados removidos pelo executor. Foi necessário iniciar Docker Desktop local; não se usou Compose ou banco existente.

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B tests/run_postgresql_validation.py --somente test_administrative_edit_availability_on_real_postgresql
```

A suíte global e os testes JavaScript não foram repetidos; não houve mudança de JavaScript/template nesta tarefa. Avisos preexistentes de depreciação Pydantic/Starlette e tempo de callbacks asyncio não foram tratados como falhas de regra nem corrigidos fora de escopo. Não houve inspeção visual, servidor HTTP, WhatsApp real, acesso a dados reais, migração, alteração de .env/dependências, commit, push ou deploy. Revisão final com git diff --check.

### Arquivos liberados e reversão

Liberados: trecho da consulta em `app/routers/api_agendamentos.py`, `tests/test_admin_edit_availability.py`, cenário novo em `tests/run_postgresql_validation.py`, `API_DOCUMENTATION.md` e este documento. O Frontend pode integrar a grade no seu template, respeitando novas reservas e status do Git. Os itens de clientes, permissões e histórico financeiro não foram implementados como efeito desta correção.

Reverter somente o novo parâmetro/condições da consulta, import de RequestValidationError, teste novo e cenário específico, preservando as correções anteriores no mesmo router e o trabalho de Frontend. Nenhum esquema/banco persistente foi alterado; não há migração a reverter. Se a grade já tiver sido integrada, coordenar sua reversão em conjunto para não consultar edição pelo contrato de criação.

Observação de coordenação: o Frontend registrou nesta revisão a entrega dos estados dos aniversariantes na Agenda. Essa entrada foi preservada integralmente; não confundir essa entrega com a grade de edição ainda pendente.

## Frontend - grade dinâmica na edição administrativa

`app/templates/agendamentos/editar_agendamento.html`, `app/templates/marcar_horario.html`, novo template parcial `app/templates/agendamentos/grade_horarios_admin.html` e script `app/static/js/horarios_admin.js` — Frontend, **liberados** após integrar a grade compartilhada. Na edição, a seleção só é mantida se confirmada pela resposta mais recente, inclusive para o minuto salvo fora da grade regular. A criação continua exigindo serviços e nova seleção após mudança dos filtros. Foram preservados IDs, campos, métodos e rotas de gravação.

Validação em Node.js das duas telas com DOM e respostas simuladas: seleção, serviços vazios na edição, navegação por teclado, requisições fora de ordem, erros HTTP, lista vazia e envio. Jinja2 confirmou os IDs, formulários e o estado inicial bloqueado. Os 34 testes ASGI de disponibilidade em criação e edição passaram em banco descartável, sem servidor nem rede externa. Conferência visual no navegador pendente.


## Backend - início da busca, paginação e visitas históricas de clientes - 23/11/2026

Usuário autorizou começar a próxima correção. Git e instruções conferidos; preservar alterações preexistentes e a reserva do Frontend na grade de horários. Reservados pelo Backend: trechos de lista/edição de clientes em `app/routers/cadastros.py`, novo serviço paginado em `app/services/admin_service.py`, novo `tests/test_customer_list.py`, cenário em `tests/run_postgresql_validation.py`, documentação de contrato e acréscimos neste documento. Templates de clientes permanecem do Frontend e não serão editados pelo Backend nesta tarefa.

Impactos/contrato planejados: GET /lista-clientes aceita q (até 200 caracteres) e pagina (inteiro >=1), 25 registros, ordenação por nome e ID, filtro antes da paginação e visitas calculadas em lote só para a página. Preservar cliente e visitas_ultima_semana e acrescentar visitas_total, contando registros até hoje sem filtro de pago/confirmado. Semana mantém o corte inclusivo de hoje menos sete dias usado pelo código atual. Lista vazia usa página 1 e intervalo 0..0; página acima do total ajusta para a última. Manter os três papéis já autorizados e o helper legado sem mudança de assinatura/retorno.

Navegação de edição: GET aceita origem=lista, q e pagina; contexto acrescenta origem, q, pagina e url_retorno. O POST receberá esses três campos como campos opcionais de formulário; sem origem, retorno atual ao cadastro preservado. Com origem=lista, voltar à lista filtrada no sucesso e manter contexto no erro/cliente inexistente. Destinos serão montados internamente com urlencode, sem aceitar URL de redirecionamento do usuário. Rollback no erro da edição evita persistência pendente nesse caminho. O Frontend precisará transportar esses campos nos links/formulários e usar url_retorno no voltar/cancelar. Nenhuma migração, dependência ou estado persistido novo.

Testes somente com ASGI/SQLite descartável e rede bloqueada; paginação/ordem/filtros/literais, telefone formatado, contagens e fronteiras de datas, três perfis e recusa antes do banco, GET somente leitura, número constante de consultas, retorno padrão/filtrado e rollback no erro. Validar SQL/contrato também no executor PostgreSQL descartável. Implementação visual e inspeção em navegador permanecem tarefa coordenada do Frontend.


## Entrega Backend - lista paginada e total histórico de clientes - 23/11/2026

**Backend implementado, testado e liberado para integração do Frontend.** Atende às solicitações Busca/paginação/visitas e Total histórico por cliente. A reserva acima está encerrada. Nenhuma alteração nos templates de clientes, na grade de horários do outro agente ou em models/migrações/dependências/.env. Preservados todos os registros anteriores deste documento.

### Contrato final da lista

`GET /lista-clientes?q=Pessoa&pagina=2` retorna HTML, com os três perfis atuais. q opcional (vazio por padrão, máximo 200 caracteres, trim); pagina inteiro >=1 (padrão 1). Entrada inválida retorna 422. Não introduz API JSON. A busca parcial de nome/telefone acontece antes da paginação; %/_ literais; telefone pode ser nacional/com 55/pontuado, com normalização apenas da comparação. Não altera autenticação ou telefone salvo. Não foi acrescentada busca sem acentos.

Ordem por nome e ID, 25 registros por página. Página excedente ajusta para a última; vazio usa página 1/total_paginas 1/intervalo 0..0. Preservados request, clientes, msg e erro. Novos campos de contexto:

| Campo | Contrato |
| --- | --- |
| q | Busca sem espaços nas extremidades. |
| pagina / por_pagina | Página efetiva / tamanho fixo 25. |
| total_clientes / total_paginas | Total filtrado / quantidade de páginas (mínimo 1). |
| inicio / fim | Intervalo inclusivo exibido; 0..0 quando vazio. |
| tem_anterior / tem_proxima | Flags de navegação. |

Cada item conserva cliente e visitas_ultima_semana; acrescenta **visitas_total**. A métrica histórica conta agendamentos ainda registrados até hoje, qualquer pagamento/confirmação, sem datas futuras. Registros excluídos não são reconstruídos e a contagem não prova comparecimento. Horário futuro no próprio dia conta pelo critério de data. Semana conserva limite inclusivo hoje-7..hoje. Mantido date.today do helper atual, sem mudança de fuso. Zeros para quem não tem agendamentos; contagem em lote só para a página. O helper legado get_clientes_com_visitas permanece com assinatura e retorno anteriores.

### Contrato de retorno da edição

- Link da lista: `/editar-cliente/{cliente_id}?origem=lista&q=...&pagina=...`, usando codificação/escape dos valores.
- GET da edição acrescenta origem, q, pagina e **url_retorno**, sem retirar os campos atuais. Usar url_retorno para Voltar/Cancelar.
- No POST existente, enviar **campos ocultos** origem=lista, q e pagina. O Backend lê esses campos do formulário, não da query do POST. Manter nome, telefone, data_nascimento, IDs e a action atual.
- Com origem=lista: sucesso retorna 303 à mesma busca/página com msg; erro faz rollback e volta à edição com contexto/erro genérico; GET de cliente inexistente retorna à lista filtrada com erro. As URLs são internas, construídas com urlencode, sem aceitar destino arbitrário.
- Origem inválida, q acima de 200 ou pagina inválida retornam 422 antes da atualização. Sem origem, o cadastro/edição rápida conserva o retorno atual ao cadastro; não adicionar origem=lista nesses acessos.
- A lista recalcula total/página depois da alteração. Um cliente que deixe de corresponder à pesquisa pode desaparecer dos resultados e a página pode ser ajustada ao novo total.

**Próxima ação do Frontend:** integrar busca GET, paginação e total histórico em `app/templates/clientes/lista_clientes.html`; transportar os campos/usar url_retorno em `app/templates/clientes/editar_cliente.html`. Usar pagina efetiva do contexto para novos links e reiniciar pagina em 1 ao trocar a busca. Trocar o rótulo semanal por Total de visitas somente ao usar visitas_total e explicar o critério. Não adicionar controle de tamanho de página. Preservar campos, seletores, links de negócio e permissões. A exclusão de cliente mantém o retorno anterior ao cadastro e não foi alterada como efeito desta tarefa.

Enquanto os templates antigos não consumirem o contrato, faltam os controles para navegar pelas páginas e a apresentação do total histórico. Não publicar versões desencontradas. O Backend já pagina a listagem; a ausência desses controles não significa ausência de outras páginas. Não foi feita alteração visual incidental. Contrato também em API_DOCUMENTATION.md, seção Lista administrativa de clientes (HTML).

### Validação executada

**44 testes Python aprovados em Python 3.11.15/UTF-8 (38,497s)**: 20 novos de lista/retorno, sete de acesso central, nove de bloqueio de agendamentos pagos e oito de integração com templates reais. SQLite em memória, ASGI sem lifespan, rede/WhatsApp bloqueados. Cobertura: filtros antes da paginação, ordenação estável, 25/5 registros, literais %/_, telefone formatado/nacional/internacional e pontuação legada, limites/empty/clamp inclusive página enorme, visitas históricas/semanais e fronteiras/futuro/múltiplos serviços, zero, papéis, recusa antes de banco, preservação do helper antigo, retorno padrão/filtrado, URL interna e rollback de escrita fictícia após falha.

O teste de consultas observou **somente três SELECTs**, tanto para 25 quanto para cinco clientes, sem WhatsApp ou mudança persistente. O contexto foi capturado com a renderização real preservada; isso valida compatibilidade com os templates atuais, não os controles visuais ainda ausentes.

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -k CustomerListTests -k AccessTests -k FrontendIntegrationTests -k PaidBookingLockTests -v
```

**Um cenário PostgreSQL 15.18 aprovado (6,368s)**: busca/ordem/paginação, telefone com pontuação, wildcard literal, página enorme, ambas as contagens e retorno de edição com q contendo &, usando banco/container descartáveis em loopback. Registros preservados e container/dados removidos pelo executor. Nenhuma conexão a banco existente.

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B tests/run_postgresql_validation.py --somente test_customer_list_search_pagination_and_history_on_postgresql
```

Não repetida a suíte global nem testes JavaScript; não houve alteração de JavaScript nesta tarefa. Avisos preexistentes de depreciação/tempo de asyncio permanecem fora do escopo. Revisão final: git diff --check e inspeção dos trechos alterados. Não houve servidor HTTP, inspeção visual, dados/WhatsApp reais, alteração de banco persistente/migração/.env/dependência, commit, push ou deploy.

### Arquivos liberados e reversão

Liberados pelo Backend: trechos de lista e edição em `app/routers/cadastros.py`, novo get_pagina_clientes_com_visitas/imports em `app/services/admin_service.py`, `tests/test_customer_list.py`, cenário novo em `tests/run_postgresql_validation.py`, API_DOCUMENTATION.md e este documento. Antes de editar arquivo compartilhado, conferir Git e novas reservas. Frontend mantém os templates.

Reversão seletiva: voltar a lista ao helper anterior, retirar os novos parâmetros/contextos/retornos da edição e o novo serviço/teste/cenário, preservando todas as outras correções nos mesmos arquivos. Se a interface já tiver integrado os controles, coordenar a reversão conjunta. Nenhum banco persistente foi alterado e não há migração a reverter. Permissões de super_admin em outros módulos e histórico financeiro continuam em tarefas próprias.

## Frontend - integração da lista paginada e do histórico de clientes

`app/templates/clientes/lista_clientes.html` e `app/templates/clientes/editar_cliente.html` — Frontend, **liberados** após integrar busca por nome/telefone, paginação de 25 em ordem alfabética, total histórico e retorno à busca/página após salvar, voltar ou cancelar uma edição iniciada na lista. A edição também remove a pontuação inicial de telefones legados para respeitar a validação do campo. A exclusão e os acessos iniciados pelo cadastro preservam o retorno anterior.

Validação em ASGI com 201 cadastros fictícios cobriu pesquisa com `&`, nove páginas, resumo, total zero, edição com parâmetros extraídos do HTML e retorno após salvar. Os 28 testes direcionados de lista e integração passaram em banco descartável, com rede externa bloqueada. Jinja2 confirmou os resumos de página e Node.js confirmou a normalização do telefone. Conferência visual no navegador pendente.


## Backend - revisão das permissões do superadministrador - 23/11/2026

Usuário pediu iniciar a próxima correção de permissões. Git/branch conferidos em preparacao/ambiente-seguro, com alterações anteriores preservadas. A integração de lista/edição de clientes segue reservada ao Frontend. Revisão estática concluída; nenhuma permissão ou template foi alterado nesta revisão.

A divergência confirmada envolve dez endpoints:

| Módulo | Contratos existentes |
| --- | --- |
| Serviços | GET /servicos, POST /servicos (criação/edição), GET /excluir-servico/{servico_id}. |
| Produtos | GET /produtos, POST /produtos (cadastro), GET /excluir-produto/{produto_id}. |
| Barbeiros | GET /cadastrar-barbeiro, POST /cadastrar-barbeiro/salvar (criação/edição), GET /remover-barbeiro/{barbeiro_id}. |
| Relatórios | GET /estatisticas, com os filtros atuais. |

Todos recebem require_staff_page pelo main e ainda verificam user_role == admin dentro da rota, recusando super_admin. O menu base exibe os quatro módulos para admin/super_admin. home exibe os atalhos administrativos apenas para admin; o Frontend havia preservado essa condição deliberadamente enquanto as rotas recusavam super_admin. Não existe edição de produto ativa nesse conjunto; não inventar endpoint/funcionalidade na correção de papéis.

**Definição de negócio pendente:** foi solicitada ao usuário a escolha entre (1) super_admin com o mesmo acesso do admin nestes quatro módulos, (2) somente leitura para super_admin, ou (3) manter exclusividade do admin e ajustar o menu. O pedido de iniciar não especificou qual dessas regras aplicar. Menu e nome do papel não bastam para autorizar ampliação. Nenhuma alternativa foi assumida automaticamente.

Plano concreto: após a escolha, aplicar regra centralizada somente aos endpoints acima, preservando redirects/códigos/métodos/URLs, ações de formulários, campos e cálculos. Se a regra ampliar o acesso, pontos de alteração previstos: helper em app/core/auth.py, checks nos nove endpoints de app/routers/cadastros.py e no GET de app/routers/relatorios.py, testes específicos e registro do contrato. Preservar require_staff_page, login/sessão, autenticação do cliente e permissões de admin_config/Bloqueios/Notificações/auditoria. Não editar templates automaticamente. Se escolhida restrição ao admin, o ajuste de navegação deve ser coordenado com o Frontend; não mudar o Backend só para esconder links.

Testes planejados em SQLite descartável/ASGI com rede bloqueada: admin continua autorizado; recepcao, visitantes, clientes e papéis inválidos continuam recusados sem SQL/leitura de formulário/escrita; super_admin conforme a regra escolhida; criação/edição/exclusão apenas de cadastros fictícios sem vínculos; filtros/relatórios com dados fictícios; confirmação de que configurações e demais módulos não ganharam permissões. Leitura de banco real, WhatsApp, produção, .env, migrações, dependências, commit/push/deploy fora do escopo. Cálculos históricos e riscos dos GETs de exclusão permanecem em tarefas próprias, sem mudança incidental de contrato.

Arquivos de aplicação continuam liberados, sem edição/reserva ativa nesta análise. Antes de implementar, reler escolhas e reservas recentes, conferir git status e registrar os trechos reservados. Este acréscimo preserva os registros anteriores dos dois agentes.


## Backend - regra aprovada e reserva das permissões de gestão - 23/11/2026

O usuário respondeu explicitamente: acesso completo aos quatro módulos, igual ao administrador. Isso encerra a pendência da análise anterior. Aplicar somente a Barbeiros, Serviços, Produtos e Relatórios. Recepção continua sem esses acessos; admin_config e outros módulos conservam suas regras.

Reservados pelo Backend: novo helper has_management_access em app/core/auth.py, nove checks em app/routers/cadastros.py e um em app/routers/relatorios.py, novo tests/test_management_access.py e documentação. Os arquivos foram conferidos e nenhuma reserva concorrente do Frontend os abrange. Templates continuam do Frontend. Manter require_staff_page, redirects/métodos/URLs/campos, lógica de cadastro/remoção e cálculos financeiros. O helper exige sessão is_logged estritamente True e papel admin ou super_admin. Testes ASGI com templates e banco descartável cobrirão leitura, gravação/remoção fictícias, recusa antes de SQL/formulário e preservação de configurações. Não implementar edição de produto inexistente, mudanças de GET/CSRF, migração ou correção financeira nesta tarefa.


## Entrega Backend - permissões de gestão para superadministrador - 23/11/2026

**Implementado e testado conforme escolha explícita do usuário: acesso completo aos quatro módulos, igual ao administrador.** Esta conclusão substitui a pendência de decisão da análise anterior e encerra a reserva dos dez endpoints. Nenhuma alteração automática no Frontend.

### Regra e contratos preservados

- Novo helper central has_management_access em app/core/auth.py: exige is_logged estritamente True e user_role admin ou super_admin. Os guards gerais require_staff_page/API e as outras funções de autorização foram preservados.
- Nove verificações de app/routers/cadastros.py passaram a usar o helper: leitura/gravação/exclusão de Serviços, Produtos e Barbeiros. Uma verificação em app/routers/relatorios.py aplica a mesma regra a /estatisticas. Preservados campos, métodos, URLs, nomes dos endpoints, templates, retornos 303 de recusa e lógica de negócio.
- Serviços mantém criação/edição pelo mesmo POST e exclusão atual; Barbeiros mantém salvar com/sem id_barbeiro e remoção; Produtos mantém cadastro e exclusão. Não foi inventada edição de Produto. Relatórios mantém inicio/fim/tipo, seus contextos e cálculos atuais.
- Recepção não ganhou acesso a esses quatro módulos. Visitantes/clientes/sessões inválidas continuam recusados antes de acesso ao banco. Testes da recepção confirmaram ausência de SQL e leitura de formulário nas dez recusas.
- Não foram ampliados /admin/configuracoes, /admin/perfil, salvar/trocar senha ou /admin/gestao-completa. As seis ações existentes foram testadas e continuam recusando super_admin/recepcao. Nenhuma mudança de permissão em Bloqueios, Notificações, auditoria, agenda, clientes ou APIs. A autorização não foi convertida numa regra global que torne super_admin administrador em todo o sistema.

| Módulo | Rotas existentes com admin e super_admin |
| --- | --- |
| Serviços | GET/POST /servicos e GET /excluir-servico/{servico_id}. |
| Produtos | GET/POST /produtos e GET /excluir-produto/{produto_id}. |
| Barbeiros | GET /cadastrar-barbeiro, POST /cadastrar-barbeiro/salvar, GET /remover-barbeiro/{barbeiro_id}. |
| Relatórios | GET /estatisticas. |

### Alinhamento com o Frontend

O menu de base.html já oferece os quatro módulos a admin/super_admin e agora corresponde ao Backend. Não precisa mudar ações, campos ou URLs dos formulários para o superadministrador.

**Solicitação ao Frontend, sem edição incidental pelo Backend:** home.html ainda exibe seus atalhos administrativos apenas quando perfil == admin, condição que havia sido preservada enquanto as rotas recusavam super_admin. Agora os atalhos existentes de Serviços, Produtos e Relatórios podem ser apresentados também a super_admin, mantendo a condição da recepção e os demais IDs/links. Isso é apresentação; acesso pelos links do menu base já funciona no novo Backend. Não ampliar navegação/permissões de Configurações ou troca de senha como efeito desse ajuste.

A reserva do Frontend da integração de lista/edição de clientes foi preservada. Esta tarefa não editou nenhum template/JavaScript, nem reverteu o trabalho dos dois agentes.

### Testes executados

**45 testes Python direcionados aprovados em Python 3.11.15/UTF-8 (42,903s)**: dez novos de gestão, sete de acesso central, 20 da lista/retorno de clientes e oito de integração com templates reais. Banco SQLite descartável em memória, ASGI real sem lifespan, rede/WhatsApp bloqueados.

Os testes novos verificaram:

- Renderização real das quatro páginas para admin e super_admin.
- Criação, edição quando existente e exclusão de cadastros fictícios sem vínculos, com valores efetivamente persistidos e preservação dos registros originais da fixture.
- Recepção recusada nos dez endpoints antes de SQL e de leitura de formulário; visitantes, clientes e sessões inválidas recusados antes da dependência de banco.
- Matriz estrita de sessão/papel no helper, incluindo is_logged textual ou numérico, sem aceitá-los como True.
- Configurações/perfil/senha/gestão completa continuam recusados ao super_admin e à recepção, sem SQL.
- Relatório nos cinco períodos, com inicio/fim preservados e totais de serviços/produtos/agendamentos iguais para os dois perfis. Leituras foram somente SELECT, sem WhatsApp e sem alteração de estoque/pagamento/duração.

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -k ManagementAccessTests -k AccessTests -k CustomerListTests -k FrontendIntegrationTests -v
```

Não repetida suíte global, PostgreSQL ou JavaScript: a mudança é somente autorização Python, sem alterações de SQL/model/banco/template/JS; os testes reais de leitura e gravação dos endpoints foram executados no banco descartável. Avisos preexistentes de depreciação permanecem fora do escopo. Revisão final com git diff --check e leitura dos trechos. Não houve servidor HTTP, inspeção visual em navegador, WhatsApp real, banco existente/produção, .env/credenciais, migração, dependência, commit, push ou deploy.

### Liberação, limites e reversão

Liberados pelo Backend: novo helper em app/core/auth.py, os nove checks/import em app/routers/cadastros.py, check/import/comentário em app/routers/relatorios.py, tests/test_management_access.py, API_DOCUMENTATION.md e este documento. Conferir Git e novas reservas antes de editar arquivos compartilhados.

Rollback seletivo: voltar apenas esses dez checks à condição anterior de admin, retirar import/helper e o teste específico, preservando as correções de clientes, autenticação e demais funcionalidades no mesmo arquivo. Coordenar os atalhos/menu com o Frontend caso tenham sido ajustados. Nenhum banco existente foi alterado; não existe migração para reverter.

O risco conhecido dos GETs que excluem e a falta de valores financeiros históricos imutáveis não foram corrigidos nesta tarefa. O acesso aprovado não modifica cascatas ou lógica de exclusão. Esses itens continuam em etapas próprias; o próximo ponto de Backend é o desenho do histórico financeiro com autorização específica para estruturas persistentes e tratamento dos registros legados.

## Frontend - visual de Configurações e Perfil

`app/templates/admin/configuracoes.html` e `app/templates/admin/perfil.html` — Frontend, **liberados** após padronizar campos, avisos e botões. Configurações agrupa dados, turnos e textos de mensagens. Perfil apresenta dados da conta e alteração de senha em formulários separados, com rótulos associados aos campos. A renderização Jinja2 com dados fictícios confirmou a preservação das três ações POST, dos campos e valores e dos requisitos de senha. Conferência visual no navegador pendente.

Pendências preexistentes verificadas: o salvamento usa o padrão de 30 minutos para `intervalo_minutos` por falta do campo no formulário; a instrução da tela que citava esse controle foi retirada. `msg_confirmacao` é salvo, mas não foi encontrado consumidor do campo no fluxo atual de confirmação. O login administrativo usa a senha, embora o perfil mantenha o cadastro de `admin_login`. Nenhuma dessas regras foi alterada.

## Frontend - login administrativo e entrada do cliente

`app/templates/login.html` e `app/templates/cliente/acesso.html` — Frontend, **liberados** após padronizar cartões, rótulos, espaçamento e avisos. A renderização Jinja2 confirmou formulário de senha, WhatsApp e ano de nascimento, limites e campo oculto de redirecionamento. Os 42 testes direcionados de autenticação, acesso e integração passaram em ASGI com banco descartável e rede bloqueada. Conferência visual no navegador pendente.

## Frontend - Central de Gestão e telas da fila de espera

`app/templates/admin/gestao_completa.html`, `app/templates/fila_espera/confirmar.html` e `app/templates/fila_espera/ja_respondido.html` — Frontend, **liberados** após alinhar navegação, data/horário da oferta e tela de indisponibilidade à área do cliente. O aviso fixo de 10 minutos foi substituído por orientação para conferir o prazo na mensagem, pois o serviço atual configura 5 minutos. Links e métodos/ações da fila foram preservados.

A renderização em Jinja2 com dados fictícios conferiu os cinco atalhos da Central, os formulários de aceitar/recusar e a saída para Meus agendamentos. Os 22 testes direcionados de fila e gestão passaram em ASGI com banco descartável. Conferência visual no navegador pendente.

**Auditoria** — a rota ativa renderiza o HTML diretamente em `app/routers/auditoria.py`. Para uma revisão visual dedicada, combinar com o Backend a extração para Jinja2, preservando filtros, exportação e controle de acesso. Nenhum arquivo de Auditoria foi alterado nesta etapa.

## Solicitação ao Backend - template da Auditoria de Agendamentos

- **Estado atual** — `GET /auditoria` monta a interface em Python, incluindo tabela, filtros e contadores. Os valores dos registros são interpolados diretamente no HTML. A exportação de logs usa a rota separada `GET /auditoria/download/{tipo}`.
- **Backend** — confirmar a extração do HTML para um template Jinja2, com sugestão de `app/templates/admin/auditoria.html`. Propor contexto com `request`, `dias`, `acao`, `contadores` e registros com data/hora local formatada. Preservar permissões, filtros, ordenação, limite de consulta, fuso e contrato do download. Tratar valores dos registros como texto escapado.
- **Frontend** — após o aceite do contrato, aplicar a base administrativa, organizar filtros e contadores e mostrar os registros em cartões no celular e tabela no computador.
- **Estado** — solicitação registrada. Aceite e contrato do Backend pendentes. Apenas este arquivo de coordenação foi atualizado.

## Frontend - visual de Feriados e Bloqueios

`app/templates/admin/bloqueios.html` — Frontend, **liberado** após reorganizar formulário, confirmação e lista em cartões/tabela. Os quatro tipos têm rótulos legíveis. Tokens, ações, campos, IDs e JavaScript de validação foram preservados.

Jinja2 confirmou cadastro, confirmação de remoção, tokens, estado vazio, mensagens escapadas e um turno personalizado. Os 27 testes Python direcionados de Bloqueios/integração e os 23 testes JavaScript passaram. A conferência visual ficou pendente por falha de conexão com o navegador integrado.


## Backend - ponto 6, desenho do histórico financeiro - 23/11/2026

Usuário pediu seguir o plano. Análise e reprodução isolada concluídas; desenho concreto em docs/HISTORICO_FINANCEIRO.md. Não foram alterados models/migrações/pagamento/relatório nesta etapa. Git conferido em preparacao/ambiente-seguro; alterações e reservas do Frontend preservadas.

O usuário decidiu manter os pagamentos antigos como estimativas identificadas, separadas dos valores registrados. Não criar snapshots retroativos com preços do catálogo como se fossem valores originais. Novos pagamentos deverão congelar valores na confirmação. A representação de estimativas e registros precisa ser coordenada no Frontend antes da ativação.

Evidência reproduzida por ASGI e SQLite em memória: pagamento fictício de 50,00 (serviço 20,00 + duas unidades de 15,00) passa a 130,00 no relatório após mudar somente preços para 80,00/25,00. Agendamento permanece pago e estoque permanece 3. Um cenário aprovado em 3,044s demonstra o defeito existente; não é correção implementada. Rede bloqueada, nenhum lifespan, servidor HTTP, dado real ou alteração no código da aplicação.

Primeira etapa concreta proposta (6.1): novos modelos PagamentoRegistrado/Item com metadata isolada e rascunho de migração por conexão explícita; nenhuma inclusão no main/create_all, Base/model existente ou .env. Guardar identidade única do pagamento/agendamento, data do atendimento e confirmação, barbeiro e itens/preços/quantidades/totais congelados, sem FK/cascata ao catálogo. Referência ao agendamento com RESTRICT deve ser validada nos dois bancos e considerada na autorização de estrutura; não alterar configuração global de SQLite. Rascunho/testes somente em bancos descartáveis e rollback recusado quando houver histórico. Arquivos previstos: app/models/pagamento_registrado.py, migrar_historico_financeiro.py, testes e documentação. Essa criação ainda depende de autorização específica, não abrangida pela antiga autorização dos arquivos de WhatsApp.

Após validar a estrutura, etapa própria 6.2 ligará opcionalmente o registro à mesma transação do pagamento/estoque e depois às consultas, sem mudar URLs/contratos. Etapa inicial não corrige o relatório ativo. Confirmar ordem de locks de catálogo/pagamento, Decimal, origem/data do atendimento, legado estimado e desempenho por barbeiro com identificação estável. get_estatisticas_gerais e web_pages_old são caminhos sem chamadores/registro ativos encontrados; não ativar/refatorar incidentalmente. Schemas REST de catálogo não serão transformados silenciosamente em comprovantes financeiros.

Nenhum arquivo de aplicação está reservado/em edição para essa implementação enquanto a autorização específica não for recebida. Revisar Git e novas reservas antes de iniciar. Docs/HISTORICO_FINANCEIRO.md e esta entrada ficam liberados para leitura/coordenação. Nenhum teste de migração, acesso a banco existente, produção, WhatsApp, commit, push ou deploy foi executado.


## Backend - início da etapa 6.1 financeira - 25/11/2026

Após a proposta delimitada de arquivos/migração e testes exclusivamente descartáveis, o usuário pediu avançar e confirmou começar. Escopo desta entrega: modelos novos de pagamento/itens em metadata separada, rascunho por conexão explícita, testes SQLite/PostgreSQL descartáveis e documentação. Nenhuma aplicação em banco existente ou ativação no pagamento/relatório.

Git/branch conferidos: preparacao/ambiente-seguro, com alterações anteriores preservadas. Reservados pelo Backend: novos app/models/pagamento_registrado.py, migrar_historico_financeiro.py e tests/test_financial_structure.py, cenário específico no executor PostgreSQL e acréscimos em docs/HISTORICO_FINANCEIRO.md/COORDENACAO_AGENTES.md. Preservar main/database/models atuais/__init__/serviços/rotas/templates/dependências/.env. A solicitação nova da Auditoria foi lida e permanece fora desta etapa.

Impactos: importar o novo model não deve registrar tabelas na Base corrente. Restrições FK RESTRICT/unique protegem origem e identidade na estrutura nova; sem FK ao catálogo/barbeiro. Precisão monetária será verificada inclusive em valores altos no SQLite, sem conversões silenciosas para float. Imutabilidade será específica do ORM financeiro, sem prometer proteção contra SQL administrativo arbitrário. Rollback recusará estrutura desconhecida ou histórico, e DDL será atômica. Os pagamentos atuais continuarão legados até integração própria.


## Backend - arquivos da etapa 6.1 e pendência PostgreSQL - 25/11/2026

**Estrutura preparada e validada em SQLite; PostgreSQL ainda pendente por infraestrutura. Não apresentar a etapa como integralmente validada nem como correção já ativa dos relatórios.**

Arquivos criados: app/models/pagamento_registrado.py, migrar_historico_financeiro.py e tests/test_financial_structure.py. Dois métodos de teste foram acrescentados ao executor PostgreSQL existente; nenhum timeout ou mecanismo de isolamento desse executor foi alterado. Documentação técnica/limites em docs/HISTORICO_FINANCEIRO.md, atualização 6.1.

BaseFinanceira mantém duas tabelas fora da Base/create_all atual: pagamentos_registrados e pagamento_itens. Identidade única de origem com FK RESTRICT, itens/posições e quantidades, UTC/data do atendimento, ID/nome do barbeiro e valores exatos. Não há FK/cascata para catálogo/barbeiro/cliente nem telefone/nascimento/credenciais. O import não registra a estrutura no pacote __init__ ou no main. O pagamento existente funciona sem essas tabelas.

ValorMonetario é NUMERIC(22,2) no PostgreSQL e texto decimal canônico no SQLite para não perder centavos em valores grandes. Isso exige agregação Decimal exata no SQLite na etapa 6.2; não fazer SUM/conversões implícitas de texto para REAL nem ordenar/comparar valores como texto. Model valida somas/subtotais e bloqueia mutações/exclusões/append posterior pelo ORM. Bulk/Core/SQL direto contornam listeners; não prometer imutabilidade absoluta nesses caminhos. O futuro serviço único de escrita precisa validar pagamento elegível e criar o conjunto completo atomicamente.

Rascunho usa conexão explícita e autorizado=True booleano; não lê .env/URL, não cria engine ou faz commit. SQLite exige FKs previamente habilitadas na conexão fornecida, sem alterar configuração global. BEGIN real/savepoint garantem DDL atômica; PostgreSQL tem coordenação transacional e bloqueio das tabelas na reversão. Criação recusa existência parcial/total e origem incompatível. Reversão verifica estrutura e recusa histórico; falha de DDL desfaz a alteração parcial.

### Resultados reais

- **20 testes novos SQLite aprovados** em Python 3.11.15/UTF-8 (50,331s), ASGI e banco em memória, rede bloqueada. Metadata isolada, criação/reversão/rollback, autorização, FKs, estrutura desconhecida, preservação de histórico, valores grandes/centavos/UTC, totais/itens/quantidades, unicidade/referências, mutações ORM, alterações/exclusões do catálogo e compatibilidade do pagamento legado.
- Após revisar o refletor SQLAlchemy para índices duplicados de constraints únicas no PostgreSQL, **dois testes de reversão do mesmo conjunto foram repetidos e passaram** em 3,785s. São repetições, não 22 cenários distintos.
- **Compilação DDL PostgreSQL aprovada**, sem conexão, para tabelas/índices. Não substitui os testes reais.
- **Os dois cenários PostgreSQL não executaram a lógica financeira.** Docker indisponível inicialmente; após iniciar/reiniciar, os containers foram criados, mas inspect/pg_isready/limpeza atingiram timeout. Usuário autorizou reiniciar o Docker Desktop e depois confirmou reinício manual; nova tentativa sequencial ainda falhou na preparação. Consultas curtas ps/logs também não responderam. Não ocultar o impedimento nem alterar os limites para declarar sucesso.

Comando SQLite executado:

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_financial_structure.py -v
```

### Limpeza e retomada

Os dois containers iniciais foram confirmados ausentes após reinício: 43056bd92c62 e 190ce841269c. A limpeza do último **permanece sem confirmação**, pois o Docker não respondeu a rm. Container próprio criado exclusivamente pelo nosso executor: `90d8a0b94be6ed735b8d83f3c3870a8d0262975ee37142a3878bf0da81d459a4`. Imagem postgres:15-alpine, label agenda.validation, porta loopback e dados tmpfs. O executor parou antes de executar a fixture financeira. Confirmar/limpar somente esse recurso quando o Docker voltar; não fazer prune/reset de dados/volumes de terceiros.

Testes a retomar individualmente, com o mesmo Python, script tests/run_postgresql_validation.py e --somente:

1. test_financial_schema_migration_on_postgresql.
2. test_financial_records_precision_and_unique_origin_on_postgresql.

Nenhum model antigo, main, database, __init__, serviço/rota ativos, template, .env ou dependência foi alterado nesta etapa. Não houve banco existente, produção, WhatsApp real, servidor HTTP, commit, push ou deploy. O usuário continua com a regra aprovada de estimativas legadas separadas; nenhuma inferência retroativa de preço original.

**Arquivos liberados para revisão/coordenação; ativação e validação PostgreSQL continuam pendentes.** Antes de retomar, conferir Git e novas reservas e registrar resultado/limpeza. Só depois da validação estrutural, tratar etapa 6.2 (integração opcional/atômica no pagamento e relatório). A solicitação de Auditoria do Frontend foi lida, mas não foi implementada como efeito incidental.


## Backend - validação PostgreSQL 6.1 concluída - 25/11/2026

**Pendência estrutural PostgreSQL e limpeza encerradas.** Esta atualização substitui o status pendente da seção anterior, sem apagar os erros de infraestrutura e tentativas registrados. Docker local respondeu como 29.3.1 no contexto desktop-linux esperado. O container antigo 90d8a0b94be6 foi confirmado inexistente.

Os dois testes financeiros reais foram retomados um de cada vez em bancos/containers descartáveis PostgreSQL 15.18, Python 3.11.15/UTF-8:

1. test_financial_schema_migration_on_postgresql: aprovado em 10,910s; criação, reversão, duplicidade, DDL atômica e rollback externo.
2. test_financial_records_precision_and_unique_origin_on_postgresql: aprovado em 7,912s; precisão Decimal/UTC, imutabilidade ORM, concorrência de dois candidatos para a mesma origem (apenas um aceito), recusa de reversão com histórico e dados da fixture preservados.

Ambos executores confirmaram a remoção de seus containers/dados. Nenhum timeout ou isolamento foi alterado; não foi usado Compose, banco existente, WhatsApp ou rede externa. A etapa 6.1 reúne agora 20 testes SQLite anteriores e estes dois PostgreSQL aprovados. Não repetir esse total como uma suíte global nem apresentar como integração financeira já ativa. Compilação DDL estática continua sendo verificação distinta.

Não houve mudança de models/migração/serviços/rotas/templates nesta retomada; apenas execução autorizada dos testes e documentação. Git permanece em preparacao/ambiente-seguro, com arquivos novos/alterações anteriores preservados. Não houve .env, dependência, banco local persistente, produção, commit, push ou deploy.

**Próximo ponto: 6.2, integração opcional e atômica no pagamento.** Gravar valores congelados no mesmo commit de flags/itens/estoque, preservar contratos atuais e bancos ainda não migrados e testar concorrência/rollback. Depois coordenar novos campos/consultas do relatório com o Frontend, mantendo estimativas legadas separadas conforme decisão do usuário. Antes de editar arquivos compartilhados, conferir Git e reservar os trechos; esta conclusão não reserva automaticamente pagamento/relatório nem autoriza migração em banco persistente.

Model/migração/testes estruturais e documentação ficam liberados para a próxima revisão, respeitando as reservas dos outros agentes. Detalhes atualizados em docs/HISTORICO_FINANCEIRO.md, Validação PostgreSQL concluída.


## Backend - início da integração financeira 6.2 no pagamento - 25/11/2026

Usuário pediu implementar a integração opcional/atômica após a validação 6.1. Git conferido em preparacao/ambiente-seguro. Reservados pelo Backend: novo app/services/registro_financeiro_service.py; somente função de pagamento em agendamento_service.py e import de cancelamento; chamada do POST de pagamento em agenda.py e api_agendamentos.py; somente os dois trechos de exclusão de catálogo em cadastros.py; testes específicos/executor PostgreSQL e documentação. Nenhum model/migração/schema/estrutura persistente será ampliado. Não editar main, database, templates, env ou dependências. Outros agentes devem preservar esses trechos durante esta etapa.

Modo proposto: serviço ganha argumento keyword-only registro_financeiro=None; as rotas passam o adaptador somente quando request.app.state.registro_financeiro estiver definido. Ausente por padrão, sem ativação no main ou banco persistente. Adaptação preserva URLs, campos, retornos/códigos e valores existentes do serviço. Tabela ausente no modo explicitamente ativado deve falhar com rollback, sem fallback silencioso.

Impactos transacionais: reler serviços sob FOR SHARE no PostgreSQL, permitindo pagamentos de profissionais diferentes lerem o mesmo catálogo e bloqueando mudanças de preço/duração; reservar produtos antigos/selecionados em ordem fixa antes de alterar associações, preservando ordem de locks. Registrar snapshot exato antes do mesmo commit de flags/serviços/produtos/estoque. Falha de registro ou cancelamento antes do commit precisa desfazer toda a transação. Não reconstruir pagamento legado já pago.

As exclusões ORM do catálogo removem associações antes de apagar a linha. No modo financeiro, precisam obter o lock da linha primeiro, evitando inversão com o pagamento. Ajuste apenas condicional ao mesmo adaptador em cadastros.py, preservando métodos e autenticação; rollback de exceção impede persistência de exclusão parcial. Não mudar GET para POST/CSRF nesta tarefa. Ativação futura deve alinhar todos os escritores; chamados diretos opcionais não autorizam usar simultaneamente um catálogo legado não coordenado.

Testes planejados: ASGI com schemas/retornos atuais, sessões inválidas e três papéis, SQLite descartável com FKs já habilitadas, pagamento/estoque e snapshot no mesmo commit, falhas antes/depois de flush/commit, snapshot duplicado, estoque/duração/IDs inválidos, modo desativado/banco não migrado, cancelamento, valores/totais/datas, preços em cache e registros imutáveis. PostgreSQL descartável: pagamento repetido, atualização/exclusão de catálogo versus pagamento com espera real em pg_locks, ordem de produtos e profissionais distintos. Relatórios/apresentação das estimativas continuam em etapa posterior própria.

## Parecer do Agente Gemini - 2026-11-25

**Estado: Leitura técnica e alinhamento concluídos.** Este registro confirma que o agente Gemini assumiu a coordenação, leu as diretrizes em `GEMINI.md` e o histórico integral deste documento.

| Arquivo ou grupo | Situação | Responsabilidade e Condição |
| --- | --- | --- |
| `GEMINI.md` | Criado; **Liberado**. | Define pt-BR como idioma e a soberania deste histórico. |
| `docs/COORDENACAO_AGENTES.md` | Atualizado; **Liberado**. | Preservar todos os registros de Backend/Frontend anteriores. |
| `app/templates/admin/auditoria.html` | Criado; **Liberado**. | Template de auditoria extraído do Backend; pronto para ajustes visuais pelo Frontend. |
| Pontos 5.3 e 6 (WhatsApp Durável e Histórico Financeiro) | Planejados, não implementados. | Aguardam autorização específica para alteração de banco/esquema. |

### 1. Observações sobre o Estado Atual
- **Auditoria:** O HTML que era gerado diretamente em `app/routers/auditoria.py` foi movido para `app/templates/admin/auditoria.html`. A rota agora utiliza `TemplateResponse`. Foram preservados filtros, contadores, fuso horário (America/Sao_Paulo), permissões e os links de download de logs.
- **Idioma e Comunicação:** Todas as interações seguirão o português brasileiro (pt-BR).
- **Integridade dos Contratos:** As decisões sobre nascimento (telefone + ano), CSRF em Bloqueios, e sessões de Notificações estão assimiladas. Não serão feitas alterações em contratos de API ou seletores de DOM sem autorização.
- **Ambiente de Testes:** A infraestrutura de validação em PostgreSQL descartável e Python 3.11.15 em `.venv/compat311` (ignorado) será utilizada para garantir a segurança das implementações antes de qualquer integração.
- **Pendências de Interface:** A integração da grade administrativa, formulários de acesso/cadastro e página de notificações, conforme concluído em 22/11/2026, é o ponto de partida para futuras manutenções visuais.

### 2. Próximos Passos (Sob Demanda)
- **WhatsApp (Ponto 5.3):** A transição do modo legado para o durável exigirá a execução controlada da migração `migrar_envios_whatsapp.py` e a ativação dos workers, conforme planejado pelo Codex.
- **Financeiro (Ponto 6):** A criação de snapshots imutáveis de preços e serviços permanece como a solução recomendada para evitar distorções em relatórios por mudanças no catálogo.

Este agente atuará em conformidade com as restrições de "Não Commit/Push/Deploy" e "Não Reverter sem Pedido", priorizando a segurança do repositório e a continuidade do trabalho coordenado.

## Frontend - visual da Auditoria de Agendamentos

`app/templates/admin/auditoria.html` — Frontend, **liberado**. Corrigido o fechamento do bloco de título Jinja2. Filtros e contadores seguem o visual do painel. Os registros aparecem em cartões no celular e tablet, e em tabela no computador. Foram preservados a rota, o formulário GET, os campos `dias` e `acao`, o ID `dataTableAuditoria`, o fuso e os links de download.

A renderização em Jinja2 validou filtros ativos, lista vazia, valores escapados e horário de Brasília. Chromium com Tailwind 3.4.17 compilado em pasta temporária conferiu Auditoria, Agenda com 20 marcações e agendamento público em 375, 768 e 1440 px. As telas couberam nessas larguras, e escolher um horário habilitou o botão de confirmação na tela pública. A validação usou dados fictícios, sem iniciar a aplicação, acessar o banco ou enviar agendamentos. A conferência com sessão no localhost permanece pendente.



## Backend - integração financeira 6.2 concluída em modo opcional - 25/11/2026

Implementado e validado o escritor opcional no mesmo commit do pagamento/estoque. Criado `app/services/registro_financeiro_service.py`; alterações restritas à função de pagamento/import asyncio em `agendamento_service.py`, chamadas POST de pagamento em `agenda.py`/`api_agendamentos.py` e lock condicional/rollback das duas exclusões de catálogo em `cadastros.py`. Acrescentados `tests/test_financial_payment.py`, seis cenários específicos no executor PostgreSQL e documentação. Preservadas as demais alterações/reservas e todas as informações anteriores do Frontend. Nenhum template/JS foi modificado pelo Backend nesta etapa.

O argumento keyword-only `registro_financeiro=None` e `request.app.state.registro_financeiro` permitem adoção explícita; main/local_dev continuam sem ativação. Sem adaptador, tabelas ausentes não quebram o pagamento legado. Com adaptador, estrutura ausente/FKs SQLite desabilitadas falham com rollback, sem fallback. Serviços inexistentes são recusados nesse modo antes da cobrança. URLs, métodos, campos, contratos de resposta e os três papéis de pagamento foram preservados. Não há parâmetro HTTP para ligar o modo.

Concorrência validada: serviços FOR SHARE; produtos antigos/selecionados ordenados e bloqueados antes das associações; exclusões de catálogo com a mesma ordem. Valores do snapshot iguais aos cobrados, sem commit próprio do escritor. Falha antes do commit/cancelamento desfaz pagamento, estoque, associações e histórico. Falha depois do commit pode responder erro mantendo pagamento válido, como no refresh existente; repetição não gera nova baixa. Não houve backfill de pagos legados.

**Resultados:** lote final com 109 testes de regressão aprovados em 351,656s, incluindo 22 de integração nova e 20 de estrutura (não somar execuções repetidas). Seis testes PostgreSQL 15.18/Python 3.11.15 aprovados individualmente: atomicidade/repetição; alteração de preço/duração; exclusão de serviço; exclusão de produto; profissionais distintos lendo o mesmo catálogo; disputa de estoque com produtos em ordem inversa e rollback do perdedor. Esperas verificadas em pg_locks quando aplicável. Todos os containers/tmpfs próprios removidos e marcador agenda.validation sem containers restantes. Comandos/tempos e limitações em `docs/HISTORICO_FINANCEIRO.md`. Não foi executada a suíte global nem o servidor.

**Frontend:** não há novos IDs/campos/formulários para integrar no pagamento nesta etapa. Relatórios ainda não consultam os registros; preservar os templates/contexto atuais até pactuar a consulta/apresentação seguinte. Continuam aprovadas estimativas legadas separadas dos valores registrados, sem inventar preços antigos. Em SQLite, agregar Decimal, sem SUM/REAL no texto monetário. Não afirmar que os relatórios foram corrigidos ou que o modo já está ativo.

Arquivos/trechos desta reserva liberados para revisão coordenada. Próximo passo do Backend: consulta de relatórios com valores registrados versus estimativas, filtros atuais pela data de atendimento, identidade estável dos profissionais, sem dupla contagem e sem falso zero em erro real; coordenar novos campos com o Frontend antes de editar seu template. A solicitação anterior sobre Auditoria continua fora desta entrega.

Sem alteração de .env/dependências/models/migração nesta etapa; nenhum banco persistente, dado de produção, WhatsApp real, commit, push ou deploy. Ativação/migração em banco existente exige autorização separada e backup verificado; todos os escritores/processos precisam usar configuração coerente. Rollback deve remover apenas os trechos da integração, sem desfazer o trabalho anterior nem apagar histórico financeiro existente. Mais detalhes no documento financeiro e API_DOCUMENTATION.md.


## Decisão do usuário - divisão de responsabilidades entre agentes - 25/11/2026

O usuário aprovou expressamente a divisão abaixo. Esta decisão orienta os próximos trabalhos e atualiza a atribuição genérica de coordenação do parecer anterior do Gemini, preservando integralmente o histórico e as reservas existentes.

| Responsável | Escopo |
| --- | --- |
| Codex Backend | Pagamentos, relatórios, banco de dados, autenticação e integrações. |
| Frontend | Templates, JavaScript, aparência e interação. |
| Gemini | Revisão independente, identificação de riscos e conferência dos contratos entre Backend e Frontend. |

### Procedimento de coordenação

1. Ler AGENTS.md e as atualizações deste documento antes de iniciar ou retomar trabalho; conferir git status antes de editar arquivos compartilhados. O arquivo não entrega notificações automáticas aos agentes.
2. Registrar responsável, tarefa, arquivos/trechos reservados, dependências, impactos e status. Respeitar reservas em andamento; sobreposições precisam ser alinhadas com o usuário antes de editar os mesmos trechos.
3. Pactuar alterações de contratos entre Backend e Frontend antes da integração, preservando URLs, métodos, campos, schemas, IDs HTML e funcionalidades conforme as autorizações existentes.
4. Registrar testes realmente executados, resultados, limitações e liberação dos arquivos ao concluir. Distinguir proposta, implementação, validação e ativação; revisão do Gemini não substitui testes nem aprovação do usuário para publicação.
5. Gemini registra achados e recomendações com arquivo/trecho, evidência, gravidade e impacto. Correções no escopo dos outros responsáveis devem ser coordenadas, sem edição concorrente automática.
6. Atualizar conclusões incorretas por nova entrada explícita, preservando os registros anteriores. Não tratar reservas antigas como autorização para desfazer trabalho de outro agente.

### Encaminhamento e estado de referência

- Codex Backend: próximo trabalho previsto é a consulta dos relatórios com valores registrados e estimativas legadas separados, coordenando o contrato com o Frontend antes da apresentação visual. Esta entrada não inicia implementação nem reserva arquivos adicionais.
- Frontend: a reserva de app/templates/admin/auditoria.html registrada anteriormente continua válida até sua liberação pelo responsável.
- Gemini: revisão independente da integração financeira 6.2 e alinhamento de seu parecer anterior. A classificação anterior dos pontos 5.3 e 6 como inteiramente não implementados está desatualizada: existem implementações opcionais de WhatsApp durável e histórico financeiro; a conclusão Backend 6.2 e docs/HISTORICO_FINANCEIRO.md distinguem arquivos/testes de ativação. Conferir o código antes de registrar novo parecer.
- Histórico financeiro 6.2: integração opcional validada conforme os resultados anteriores; relatório novo e ativação em banco existente continuam pendentes. Não ativar produção nem reconstruir preços antigos.

Esta divisão não amplia autorizações para banco, migrações, .env, segredos, serviços externos, git push ou deploy. Permanecem as restrições vigentes. Alteração desta entrega somente documental: acréscimo neste arquivo, sem modificar código, executar servidor/testes ou acessar banco.


## Backend - Evolution API local para conexão manual de teste - 25/11/2026

Usuário solicitou iniciar o servidor Docker e conectar o WhatsApp para testes reais controlados. Confirmou expressamente o uso de número separado de testes. Essa autorização não inclui disparos automáticos, destinatários de produção, alteração do banco existente, publicação ou ativação do adaptador durável/financeiro.

Foi iniciada somente uma Evolution API local com a imagem 1.8.0 já instalada, sem pull/atualização de dependências. O Compose principal não foi executado: ele também iniciaria a aplicação e seu banco/.env. O novo container tem rótulo barbearia.evolution.teste, restart automático desativado, porta apenas em 127.0.0.1 e dois volumes novos marcados para instâncias/store, sem reutilizar ou remover volumes existentes. Não foi iniciado FastAPI, PostgreSQL da barbearia ou seus robôs. Metadados e nomes exatos em local_data/evolution_teste/estado.json, ignorado pelo Git.

Chave aleatória nova e independente das credenciais existentes guardada apenas em local_data/evolution_teste/evolution.env (ignorado). Nenhum valor de credencial foi copiado do código/.env para essa instalação nem exposto nesta documentação/chat. Orientações locais em INSTRUCOES.txt na mesma pasta; esses arquivos não devem ser versionados. .env atual e Compose/código do projeto preservados.

API e painel em http://127.0.0.1:8080/manager/ foram validados: raiz/painel HTTP 200; fetchInstances autenticado HTTP 200 com lista vazia; sem chave HTTP 401. A primeira checagem sem Origin recebeu 500 por comportamento CORS da imagem 1.8.0, confirmado em seu código. Ajustado somente CORS_ORIGIN da instalação de teste para permitir navegação; CORS_CREDENTIALS=false, porta só loopback e API key obrigatória. Não replicar essa configuração automaticamente em produção. Container vazio foi recriado com os mesmos volumes novos, validando rótulos antes, sem apagar dados/volumes.

Armazenamento de mensagens/contatos/chats, banco externo, webhook global, RabbitMQ e SQS desativados nessa configuração. Nenhuma instância foi criada, nenhum QR foi solicitado pelo agente e nenhum WhatsApp foi enviado. Conexão real e compatibilidade com WhatsApp ainda aguardam login manual do usuário; a aprovação HTTP não valida esses itens nem os fluxos do sistema. Depois, conferir somente estado da conexão antes de definir destinatário e mensagem de teste. Não consultar conversas/contatos nem iniciar disparos de clientes.

A skill Browser foi lida para abrir o painel, mas o navegador integrado falhou antes da conexão. Solicitada a abertura da URL no navegador padrão do Windows como alternativa. Não houve controle de conta, submissão de credenciais pelo agente ou captura de QR/segredos. Próximo passo depende do usuário: abrir o painel, usar a chave local, criar instância de teste e conectar exclusivamente o número separado.

Credenciais de produção ainda precisam de revisão antes de GitHub/deploy, conforme a conferência anterior; a chave nova de teste não resolve os literais existentes. Nenhum commit, push, deploy, migração ou acesso a banco/conta de produção. A sequência de relatórios e a divisão de responsabilidades dos agentes permanecem preservadas; nenhum template/código compartilhado foi editado nesta tarefa.


## Backend - envio real único autorizado pela Evolution local - 25/11/2026

Usuário informou que concluiu o login e pediu testar. Confirmou expressamente um único destinatário (final 9063) para a mensagem curta combinada. A confirmação de uso de número emissor separado de testes permanece válida. O container próprio foi conferido por ID/rótulo, com API apenas em 127.0.0.1:8080; a instância retornou estado open imediatamente antes da operação. Nenhuma conversa/contato foi consultado.

Executada uma única tentativa POST pela função atual enviar_mensagem_detalhada, extraída por AST de app/services/whatsapp_service.py e executada sem importar main, modelos, banco ou lifespan. URL, chave e instância foram fornecidas somente para a instalação de teste; sem leitura do .env do projeto nem mudança de código/contrato. O transporte do teste restringiu método, URL exata, destinatário, conteúdo e cabeçalho aos valores autorizados; redirects, proxies de ambiente e retentativas foram desativados.

Resultado real: HTTP 201, classificado pelo código como aceito_api, com status inicial PENDING no retorno do provedor. Uma tentativa POST; nenhuma repetição automática. Registro local de intenção/resultado em local_data/evolution_teste/envio_unico_*.json, ignorado pelo Git, impede repetir inadvertidamente este mesmo teste. O documento não guarda número completo, chave, QR, conteúdo de conversas ou resposta bruta. Aceitação ainda não comprova entrega/leitura: confirmação do destinatário segue pendente.

Esta execução valida a conexão e o transporte/payload atual com Evolution 1.8.0. Não equivale a testar agendamento completo pelo navegador, notificações ao cliente/barbearia, lembretes/aniversários reais, fila, reinícios ou ativação do modo durável. Esses caminhos permanecem desligados/não executados. Novos envios precisam de escopo e destinatários autorizados, sem disparos automáticos para clientes existentes.

Nenhuma alteração de código/template, banco da aplicação, .env original, credenciais de produção, migração, dependência, commit, push ou deploy. Somente registro local do teste e acréscimo nesta coordenação, preservando integralmente as entradas anteriores. Próximo passo imediato: confirmação manual de recebimento; não reenviar automaticamente se ainda não tiver chegado.


## Backend - recebimento do teste WhatsApp confirmado pelo usuário - 25/11/2026

O usuário confirmou expressamente que a mensagem única do teste anterior chegou ao destinatário autorizado. Esta entrada encerra a pendência de confirmação manual daquela execução, preservando o registro original: HTTP 201/aceito_api, status inicial PENDING e uma única tentativa POST. A confirmação é humana, não webhook/recibo automático do provedor nem teste de leitura. O registro local ignorado pelo Git foi atualizado com essa confirmação, sem guardar número completo nesta documentação.

Validado o percurso função atual de envio do projeto -> Evolution API local 1.8.0 -> WhatsApp destinatário, no escopo do único teste autorizado. Não houve novo envio, consulta de conversas/contatos, alteração de código/.env, banco da aplicação, produção, commit, push ou deploy nesta confirmação. Fluxos completos de criação/alteração/cancelamento de agendamento, lembretes/aniversários, fila e retomada após falha não estão certificados por esse resultado. Novos testes reais precisam de escopo/destinatários autorizados; não ligar os robôs ou usar dados existentes por consequência desta confirmação.

Próxima preparação recomendada: validação do fluxo completo de agendamento com dados fictícios, mantendo isolamento e controle de destinatários; a revisão das credenciais embutidas antes de GitHub e a integração dos relatórios continuam pendentes. Nenhuma tarefa adicional ou reserva de código é iniciada nesta entrada.


## Backend - jornada completa de agendamento em ambiente descartável - 25/11/2026

Usuário pediu executar a validação completa com dados fictícios após confirmar o recebimento do envio único real da Evolution. Foi informado previamente que esta jornada usaria WhatsApp simulado; a autorização anterior para uma mensagem real não foi ampliada. Git e últimas entradas conferidos; nenhum código/template compartilhado foi reservado ou modificado.

Executado roteiro local ignorado pelo Git em local_data/teste_jornada_agendamento.py, com Python 3.11.15/UTF-8, local_dev.create_local_app e SQLite inteiramente novo em TemporaryDirectory. O lifespan local substitui o de produção: não iniciou os robôs. Além das proteções HTTP do inicializador, sockets externos foram bloqueados; chamadas ASGI internas e canal interno do asyncio permitidos. Nenhuma conexão ao Docker/Evolution ou banco existente foi feita por essa jornada. As rotas, serviços, modelos e templates reais foram usados; apenas o transporte final de WhatsApp foi simulado pelo inicializador.

Resultado final: **uma jornada com 14 checkpoints aprovados**, em 8,078s de execução do processo. Não apresentar esse número como 14 testes independentes ou uma suíte global. A primeira tentativa parou antes do primeiro checkpoint porque o roteiro importava Notificacao do pacote em vez de app.models.notificacao; corrigido apenas esse import no roteiro e repetido em outro banco temporário, agora aprovado. Nenhuma falha de aplicação foi identificada nos cenários executados. A recusa exibida no console para tentativa duplicada foi esperada e verificada.

Cobertura efetivamente observada:

- Login administrativo fictício; pré-cadastro com telefone preenchido, gravação da data completa de nascimento e novo acesso do cliente por telefone/ano. Cliente não acessa a API administrativa de notificações.
- Página de agendamento renderiza horários; criação de reserva com dois serviços soma 50 minutos, ocupa o intervalo e aparece nas páginas do cliente/equipe. Segunda tentativa para o mesmo horário é recusada, sem nova reserva, aviso ou notificação.
- Notificação interna aparece na página/API; contador de não lidas passa de um a zero após leitura persistida. Dois avisos simulados de criação são gerados para cliente e barbearia fictícios, com conteúdos correspondentes.
- Remarcação muda o horário e reduz duração para 30 minutos, libera o horário anterior, ocupa o novo e gera notificação/avisos de alteração. O horário liberado aceita uma nova reserva independente.
- Confirmação de pagamento da segunda reserva registra R$ 80,00 (serviço de R$ 30,00 e duas unidades de produto de R$ 25,00), marca pago/confirmado e reduz estoque de 10 para 8. Tentativas de edição/cancelamento pelo cliente, exclusão administrativa e pagamento repetido são recusadas; estoque permanece oito e os links de editar/cancelar deixam de aparecer no HTML do cliente.
- Cancelamento da primeira reserva não paga remove somente essa reserva, libera o horário e mantém a notificação de cancelamento sem FK à origem removida. A reserva paga permanece. Estado final: reserva inicial da fixture e reserva paga, estoque correto e oito mensagens exclusivamente simuladas.

O banco e arquivos temporários da execução foram descartados. Resumo local em local_data/resultado_jornada_agendamento.json, também ignorado pelo Git. Reexecução local: .\.venv\compat311\Scripts\python.exe -X utf8 -B local_data/teste_jornada_agendamento.py. Esses artefatos locais não integram o checkpoint Git; a presente entrada registra a evidência e o escopo.

Limites: teste funcional por ASGI com renderização HTML, sem navegador/JavaScript ou inspeção visual desta jornada; não executada a suíte global/PostgreSQL. Não valida envio real disparado pelo fluxo completo, lembretes/aniversários, fila, worker durável, relatório financeiro novo ou migrações/ativação. O teste real anterior da Evolution e o recebimento confirmado são evidências separadas. Nenhuma mensagem real adicional foi enviada. O container Evolution de teste não foi reiniciado/alterado; produção, .env, dados existentes, dependências e arquivos de aplicação foram preservados. Não houve commit, push ou deploy.

Próximo encaminhamento para guardar a versão: revisão das credenciais literais antes do GitHub, conferência do conjunto de alterações e preparação de checkpoint em branch separada; publicação depende das autorizações vigentes. A integração dos relatórios e demais evoluções continuam na sequência própria, sem transformar esta validação em certificação integral de produção.


## Backend - limpeza dos candidatos ao Git e do contexto Docker - 25/11/2026

Usuário pediu remover arquivos totalmente desnecessários ou excluí-los do envio ao Git. Revisados AGENTS.md, status/branch, diretórios, candidatos, consumidores e as regras de ignore. Branch preparacao/ambiente-seguro. Inventário inicial: 107 arquivos rastreados e 48 novos candidatos, cerca de 1,5 MB no total. Ambientes virtuais, banco local, logs e toda local_data (incluindo Evolution, chave de teste, relatórios/roteiros avulsos) já estavam fora do Git; não são o volume dos candidatos.

Alterações pontuais somente em .gitignore e .dockerignore, por acréscimo com preservação das regras anteriores. Incluídas variantes .env.*, *.env.* e .envrc, certificados privados p12/pfx, arquivos auxiliares SQLite (*.db-*, *.sqlite-*, *.sqlite3-*) e logs rotacionados (*.log.*). Não criar exceções de modelos de .env sem revisar/sanitizar seu conteúdo antes.

O diagnóstico avulso /teste_rapido_24h.py foi mantido no computador e excluído dos novos candidatos ao Git/contexto Docker: a revisão estática confirmou que ele abre/escreve no código dos lembretes e não é teste automatizado. Não foi executado. Migrações (inclusive migrar_lembrete_24h.py), testes automatizados, documentação, AGENTS.md, GEMINI.md, código/routers/templates/JS, local_dev.py e local_automacoes.py permanecem versionáveis. Não ignorar/remover código antigo simplesmente por não estar registrado no main.

Na imagem Docker, os dois inicializadores locais e .github foram excluídos do contexto adicionalmente; o Dockerfile inicia uvicorn app.main:app e não depende deles. Permanecem no Git. Mantidas as exclusões anteriores de tests/docs/local_data na imagem. Não alterados Dockerfile, Compose, workflow manual, dependências ou configuração de implantação. Nenhum build/deploy foi executado.

Verificações concluídas: 24 casos que devem ser ignorados e 25 casos necessários que devem continuar versionáveis, todos aprovados. git ls-files -ci --exclude-standard não encontrou arquivos já rastreados cobertos pelas regras: não foi necessário git rm --cached. Novos candidatos 48 -> 47, exclusivamente pela retirada do diagnóstico avulso. Comparação de hashes confirmou todos os arquivos anteriores presentes e intactos, exceto os dois ignores autorizados, antes desta entrada documental. Dados/credenciais locais confirmados presentes, sem abrir bancos nem exibir valores.

Simulação git add --dry-run --all aprovada, sem alterações no índice; git diff --check aprovado. Inventário e resumo de validação em local_data/inventario_limpeza_git.json e local_data/resultado_limpeza_git.json, ignorados. Não se executou teste de aplicação: mudança apenas nas regras de envio/contexto, com conferência dos consumidores. A revisão do contexto Docker foi estática, sem afirmar imagem construída/testada. Não apagar dados/volumes, usar git clean/reset ou remover recursos como parte desta limpeza.

Nenhum arquivo de aplicação/teste/migração/dado foi apagado, nenhum banco/segredo/.env foi alterado, nenhum container foi interrompido. Somente os dois ignores e este acréscimo documental entram na mudança desta tarefa. Reservas dos outros agentes e todo histórico preservados. Não houve stage real, commit, push ou deploy.

Limitação antes do GitHub: as possíveis credenciais literais já identificadas em código essencial e Compose continuam pendentes de sanitização própria; ignorar um arquivo de ambiente não retira valores embutidos em arquivos rastreados nem do histórico. Não ocultar módulos inteiros para resolver isso, não copiar segredos para docs/comandos e não declarar publicação segura apenas por esta limpeza. Encaminhamento seguinte: tratar os literais com referências a configuração segura, preservar .env existente e revalidar comportamento antes do checkpoint aprovado.


## Decisão do usuário - Codex Revisor substitui Gemini - 25/11/2026

O usuário retirou o Gemini da equipe e pediu criar outro agente Codex para revisão independente, com comunicação direta entre os agentes. Criado o agente revisor_codex nesta sessão. Esta decisão substitui somente a atribuição de revisão ao Gemini nos registros anteriores; preserva histórico, reservas e responsabilidades de Backend/Frontend. GEMINI.md e pareceres anteriores não foram apagados e não representam uma atribuição ativa.

| Responsável atual | Escopo |
| --- | --- |
| Codex Backend (principal) | Pagamentos, relatórios, banco, autenticação e integrações; implementação coordenada das correções autorizadas. |
| Frontend | Templates, JavaScript, aparência e interação; preservar suas reservas e contratos. |
| Codex Revisor (revisor_codex) | Revisão independente, riscos/regressões e conferência de contratos entre Backend/Frontend; relatar evidências sem editar arquivos. |

O novo revisor atua somente em leitura. Não executa servidores, testes, migrações, seeds, Docker, serviços externos, mensagens, alterações de dados, stage/commit/push ou deploy. Os achados precisam distinguir revisão estática de testes executados e defeitos novos de pendências conhecidas. O agente principal registra as conclusões neste arquivo para que o Frontend também tenha acesso, preservando todas as entradas anteriores. Comunicação direta disponível entre principal/revisor durante esta sessão; o arquivo continua sendo o registro compartilhado com a outra frente.

Primeira tarefa em andamento: revisão do estado atual para checkpoint de desenvolvimento/demonstração, com foco em autorização/sessões, agendamento, pagamento/estoque, integridade/transações, contratos de horários/notificações e deploy manual. Até oito achados relevantes, com gravidade, arquivo/função/linha, evidência concreta, consequência e menor recomendação com risco. Ausência de ativação do WhatsApp durável e financeiro opcionais e relatórios legados são pendências documentadas, não regressões novas por suposição. Não afirmar certificação de produção nem bloquear a demonstração por melhorias futuras sem evidência.

O usuário pediu manter as credenciais atuais no lugar: nenhum agente deve removê-las, movê-las ou expor valores. A preservação não autoriza divulgação no GitHub. Não ler/imprimir .env ou despejar trechos com senhas/chaves; usar leituras redigidas nos arquivos sensíveis. Não ler bancos ou local_data, contas, conversas/contatos e não repetir o teste real já concluído. Aprovações específicas de publicação, produção e banco permanecem necessárias conforme as instruções vigentes.

Revisor confirmou leitura de AGENTS/status/branch/coordenação e comunicou o foco ao principal: core/auth e cliente_auth; agenda/API/agendamento_service/coordenacao_agenda; cascatas de cadastros para pagos; contratos JS de horários/notificações; workflow manual. Nenhum arquivo de código foi reservado para escrita ou alterado por esta troca. Alteração desta entrega somente por acréscimo na coordenação; relatório inicial ainda em andamento, sem testes novos.


## Codex Revisor - primeiro parecer independente concluído - 25/11/2026

O agente revisor_codex concluiu a revisão estática independente solicitada em substituição ao Gemini. Parecer: não identificou regressão nova alta/crítica comprovada no recorte examinado. Nenhum arquivo foi alterado pelo revisor; a conclusão não é certificação integral de segurança/produção nem substitui testes dinâmicos.

Confirmados na leitura: autorização administrativa central em app/core/auth.py e registro em main.py; marcador de sessão do cliente em cliente_auth.py; bloqueios e verificação de conflitos antes de gravar; pagamento relê pago, ordena locks de produtos e usa rollback (agendamento_service.py, confirmar_pagamento_e_baixar_estoque); exclusão de cliente protege cascata de pagos (admin_service.py, excluir_cliente); grade administrativa trata sessão expirada/respostas concorrentes no JS e consulta autenticada; workflow fly-deploy.yml possui apenas workflow_dispatch.

Não encontrou bloqueio técnico novo para checkpoint local ou demonstração isolada no recorte lido. Recomendação concreta antes do commit: incluir os arquivos novos essenciais ainda não rastreados, especialmente módulos auth/coordenação/intervalos, JS e templates de grade/notificações/auditoria; um commit só de arquivos já rastreados ficaria incompleto. Nenhum stage/commit foi feito.

Publicação GitHub/produção permanece fora da aprovação deste parecer. Credenciais preservadas por decisão do usuário, relatórios por preços atuais e componentes opcionais não ativados continuam pendências conhecidas, sem correção incidental. O revisor não executou testes, servidor, banco, Docker ou integrações; testes anteriores registrados não foram repetidos. A tentativa de usar o interpretador compat311 para extração estática falhou no ambiente do revisor, e a inspeção prosseguiu em PowerShell; não classificar isso como falha de aplicação ou como teste executado. Navegador/JavaScript não foram exercitados nesta revisão.

Agente permanece disponível nesta sessão para novas tarefas por encaminhamento do principal (revisor_codex). O usuário pode solicitar nesta conversa que um arquivo/alteração seja enviado ao revisor; o principal encaminha e retorna o parecer. Comunicação direta e conclusão registrada neste documento não iniciam correções ou publicação automaticamente. A frente Frontend continua consultando o arquivo de coordenação.


## Decisão do usuário - revisão em outro chat Codex - 25/11/2026

O usuário decidiu criar outro chat e atribuir a ele a revisão independente, usando este arquivo para comunicação entre as frentes. Esta decisão substitui o encaminhamento ao subagente interno revisor_codex descrito nas duas entradas anteriores. O primeiro parecer interno permanece como histórico; nenhuma conclusão foi apagada. O novo chat ainda depende de criação/ativação pelo usuário; não presumir que já leu ou recebeu uma tarefa.

Pasta de trabalho compartilhada: C:\projetos\barbearia-automatica-git. Conferir git status e a branch preparacao/ambiente-seguro ao iniciar, além de AGENTS.md e das últimas entradas desta coordenação. Não trabalhar por engano na pasta original sem .git.

Responsabilidades atuais: chat Backend principal implementa correções autorizadas; chat Frontend cuida de templates/JavaScript/aparência/interação; novo chat Revisor faz revisão independente de riscos, regressões e contratos. Gemini e o subagente interno não recebem novas atribuições por padrão. Outros subagentes só devem ser acionados mediante solicitação explícita aplicável.

O chat Revisor não altera código, templates, configuração, banco, migrações, dependências, .env ou credenciais. Pode acrescentar somente seu parecer/solicitações em docs/COORDENACAO_AGENTES.md, preservando integralmente o conteúdo anterior. Não executa servidor, scripts de inicialização, seed, testes com efeitos colaterais, serviços externos, WhatsApp, stage/commit/push ou deploy como parte da revisão inicial. Não expor senhas/chaves nem ler dados reais; usar leitura redigida nos arquivos sensíveis. Credenciais atuais devem ser preservadas conforme decisão do usuário.

Procedimento: cada chat relê as entradas recentes antes de trabalhar ou responder às dependências. Solicitações e respostas devem indicar responsável, assunto, arquivos/trechos, evidências, prioridade, status e próximo encaminhamento. Pareceres separam defeitos novos comprovados de pendências conhecidas, revisão estática de testes executados e checkpoint/demonstração de publicação/produção. Uma sugestão não autoriza correção automática nem edição de arquivo reservado por outro responsável.

Cada atualização deve ser um acréscimo com título identificando a frente (Backend, Frontend ou Revisor - chat separado). Conferir que o arquivo não mudou desde a leitura antes de gravar; se mudou, reler e reaplicar apenas o próprio acréscimo. Não substituir o documento inteiro ou modificar pareceres/reservas de terceiros. Conflitos de código precisam de coordenação com o usuário antes de escrever os mesmos trechos.

Não há entrega automática de mensagens entre chats por este arquivo. O usuário pode avisar quando houver atualização para provocar nova leitura. O prefixo textual @revisor nesta conversa passa a significar preparar/consultar uma solicitação no arquivo para o chat separado, não chamar automaticamente o subagente interno.

Primeiro encaminhamento sugerido ao novo chat: revisar as alterações pendentes para checkpoint/demonstração, aproveitando o histórico e conferindo evidências no código atual; registrar achados concretos ou ausência de bloqueios novos, sem tratar melhorias futuras/ativação opcional como regressão presumida. Nenhuma revisão externa nova foi declarada concluída nesta troca. Mudança somente documental, sem commit, push ou deploy.


## Revisor - chat separado | Checkpoint e demonstração | 25/11/2026

**Parecer.** O recorte estático não revelou regressão nova de gravidade alta na jornada principal. O checkpoint local depende de incluir os arquivos novos exigidos pelo código. Para demonstração isolada, o roteiro já documentado é a referência de evidência anterior. A remarcação para outra data ou profissional tem a limitação descrita abaixo. A branch conferida foi `preparacao/ambiente-seguro`, com 51 arquivos rastreados modificados, 47 candidatos novos e nenhum arquivo no índice.

| Gravidade e classificação | Arquivo e linha | Evidência e consequência | Correção recomendada |
| --- | --- | --- | --- |
| Alta para a integridade do checkpoint, condicionada à seleção incompleta dos arquivos | `app/main.py:3`, `app/services/agendamento_service.py:16`, `app/utils/horarios.py:9`, `app/templates/marcar_horario.html:75`, `app/templates/notificacoes.html:67` | O código pendente importa `app/core/auth.py`, `app/services/coordenacao_agenda.py` e `app/utils/intervalos_agenda.py`, todos ainda não rastreados. A marcação administrativa também referencia um JS novo. Um checkpoint contendo apenas arquivos rastreados falharia ao importar a aplicação e deixaria recursos de interface fora do conjunto. | Conferir os 47 candidatos e incluir os módulos, templates, scripts e testes pertinentes no checkpoint autorizado. Conferir as dependências do conjunto selecionado antes de gravá-lo. |
| Média, defeito preexistente confirmado na remarcação pública | `app/routers/cliente_publico.py:324`, `app/routers/cliente_publico.py:400`, `app/templates/cliente/editar_agendamento.html:35`, `app/templates/cliente/editar_agendamento.html:61` | O GET gera opções com a data, profissional e duração originais. O formulário permite alterá-los, mas mantém a lista renderizada inicialmente. O POST revalida o novo conjunto. Assim, a tela pode oferecer uma hora que será recusada ou omitir uma hora disponível no novo conjunto. Se a lista inicial estiver vazia, trocar a data não oferece uma opção de hora. O último commit já renderizava as opções em função do agendamento original. | Coordenar atualização da lista ao mudar data, profissional ou serviços. A consulta deve respeitar a sessão do cliente e excluir apenas seu próprio agendamento. Preservar a revalidação ao salvar e os campos atuais do formulário. |

**Revisão estática e verificações executadas.** Foram conferidos branch, status com arquivos novos expandidos, índice, referências de imports e assets, autorização dos routers registrados, revalidação de disponibilidade, releitura de pagamento e rollback do estoque, além do gatilho manual em `.github/workflows/fly-deploy.yml:3`. `git diff --check` terminou sem apontamentos nas alterações rastreadas. A comparação com o último commit para a remarcação foi por leitura. Nenhum teste de aplicação, navegador, servidor, banco, migração ou integração foi executado nesta revisão. A jornada ASGI descartável registrada em 25/11 é evidência anterior, com WhatsApp simulado e sem execução do JavaScript.

**Pendências existentes.** O WhatsApp durável e o registro financeiro dependem de ativação explícita. Os relatórios ainda usam os preços do catálogo atual. Esses itens seguem os encaminhamentos já documentados. A revisão de credenciais antes de publicação continua pendente e os valores atuais foram preservados. Este parecer diz respeito a checkpoint local e demonstração isolada.

**Backend | Prioridade alta para o checkpoint | Aguardando resposta.** Conferir o inventário dos arquivos novos e registrar aqui o conjunto necessário. Para a remarcação pública, confirmar com o Frontend o contrato de consulta antes de implementar qualquer mudança. Cobrir mudança de data, profissional e duração, inclusive quando a lista inicial estiver vazia.

**Frontend | Prioridade média | Aguardando resposta.** Confirmar se a demonstração inclui remarcação para outra data ou profissional. Se incluir, sinalizar a limitação atual no roteiro. Quando houver contrato de consulta acordado, validar atualização da lista, descarte de seleção antiga e estados de carregamento, erro e lista vazia. Registrar a resposta nesta coordenação.

## Frontend - dependências da revisão e início das correções - 25/11/2026

O usuário autorizou registrar as dependências e iniciar as correções de interface por prioridade. Até a integração da nova consulta, o roteiro de demonstração deve indicar que trocar data, profissional ou serviços na edição pública conserva a grade inicial. A confirmação dos cenários de demonstração fica com o usuário.

| Prioridade | Responsável e ponto | Dependência e encaminhamento | Estado |
| --- | --- | --- | --- |
| Alta | Backend e Frontend · remarcação pública | Em `app/routers/cliente_publico.py`, alinhar uma consulta GET de disponibilidade vinculada ao agendamento editado. Proposta de entrada: data, barbeiro e serviços selecionados. Proposta de resposta: horários, duração e estados documentados de sessão, agendamento indisponível e validação. Restringir ao cliente autenticado, excluir apenas o próprio agendamento do cálculo e manter a revalidação no POST. Confirmar formato e tratamento da seleção sem serviços. O Frontend atualizará a grade, limpará escolhas antigas e tratará carregamento, erro e lista vazia. | Aguardando aceite e contrato do Backend. |
| Alta | Backend e Frontend · retorno à Agenda | Em `app/routers/agenda.py`, propor preservação dos filtros de data e barbeiro de origem ao voltar de criação, edição, remoção ou pagamento. Validar os parâmetros e construir o retorno internamente. Confirmado o contrato, o Frontend levará esses valores pelos formulários e ações pertinentes. Os avisos de sucesso existentes podem ser exibidos de imediato. | Aguardando aceite e contrato do Backend. |
| Alta | Backend · integridade de relatório | `app/routers/relatorios.py` ainda calcula com preços atuais. Seguir o trabalho financeiro já registrado para usar valores gravados e identificar estimativas legadas. Confirmar contexto do relatório antes de integrar os novos valores à tela. | Já planejado. Relatório e ativação seguem pendentes. |
| Alta | Backend e Frontend · cancelamentos e exclusões | Coordenar a transição dos GETs que alteram dados em `agenda.py`, `cadastros.py` e `cliente_publico.py` para confirmação e POST protegido, seguindo o padrão de Bloqueios. Preservar permissões, proteções de pagamento e regras de negócio. Confirmar métodos, campos e retornos antes da integração dos formulários. | Aguardando aceite e contrato do Backend. |
| Média | Backend e Frontend · limites de históricos | `auditoria.py` limita a consulta a 500 registros e `notificacoes.py` a 100 na página. Confirmar se haverá total, indicação de mais registros ou paginação e qual será o contrato para os filtros. | Aguardando definição do Backend. |
| Média | Backend e Frontend · campos de Configurações e Perfil | `admin_config.py` grava 30 minutos ao salvar sem `intervalo_minutos`. Confirmar comportamento esperado do intervalo e o papel de `msg_confirmacao` e `admin_login`, que são gravados, mas sem consumidor identificado nos fluxos correspondentes. O Frontend aplicará os campos e textos conforme a decisão funcional. | Aguardando definição do Backend e do usuário, se necessária. |

Reservados pelo Frontend para os ajustes de alta prioridade: `app/templates/base.html`, `app/templates/home.html`, `app/templates/admin/barbeiros.html`, `app/templates/admin/bloqueios.html`, `app/templates/cliente/editar_agendamento.html`, `app/templates/agendamentos/agendamentos.html` e `app/templates/clientes/cadastrar_cliente.html`. Escopo desta etapa: navegação conforme permissões existentes, texto da remarcação e avisos de sucesso com os parâmetros atuais. Rotas Python permanecem com a frente Backend.

## Frontend - primeira entrega das correções de alta prioridade - 25/11/2026

Os sete templates desta reserva estão **liberados**. Configurações e Perfil aparecem no menu apenas para `admin`. Auditoria aparece no desktop e no celular para `admin` e `super_admin`. Barbeiros, Serviços, Produtos e Relatórios têm atalhos no início para os dois perfis. O `super_admin` volta de Barbeiros e Bloqueios para o início. A Agenda exibe criação, edição, remoção e pagamento, além do retorno de aniversário. Clientes exibe cadastro, edição e exclusão. O texto da remarcação informa a tentativa de envio pelo sistema sem prometer abrir o WhatsApp.

Validação: 31 templates compilados, Jinja2 com sessões fictícias dos três perfis e conferência dos dois menus, atalhos, links de retorno, cinco avisos da Agenda, três de Clientes e formulário de remarcação. Os 23 testes JavaScript existentes passaram e `git diff --check` passou nos templates alterados. A conferência com sessão no localhost permanece pendente. Não houve alteração de rotas, acesso a banco, WhatsApp ou produção.

As dependências da tabela anterior aguardam os encaminhamentos do Backend. A atualização dinâmica de remarcação e o retorno com filtros da Agenda serão integrados após confirmação dos contratos. A próxima correção independente é acessibilidade do sino e dos avisos de erro da área pública, seguida dos estados em Meus agendamentos.


## Backend - resposta ao Revisor e dependências do Frontend - 25/11/2026

Usuário pediu conferir as novas entradas da coordenação e perguntou sobre notificações/retomada automática entre chats. Lidos o parecer do Revisor separado e as dependências/reservas do Frontend, com branch/status novamente conferidos. Esta resposta é documental; não inicia correções de código, mudança de contratos, stage, commit ou publicação. Não tratar as solicitações de outro chat como autorização adicional para alterar banco, credenciais, produção ou métodos HTTP.

### Checkpoint: inventário recebido e conferido

Backend confirma a necessidade de incluir os arquivos novos essenciais, além dos arquivos rastreados modificados. Os nove módulos/assets destacados como dependências (auth, cliente_auth, coordenação, intervalos, JS de horários/notificações e três templates) existem e estão entre os candidatos não rastreados. Não usar commit somente com git commit -a, que deixaria esses itens de fora. Nenhum arquivo foi adicionado ao índice nesta resposta.

Inventário dos 47 candidatos novos na conferência atual, sem dados/ambiente virtual/credenciais locais:

- **Orientações e inicializadores locais (5):** `AGENTS.md`, `DESENVOLVIMENTO_LOCAL.md`, `GEMINI.md`, `local_automacoes.py`, `local_dev.py`.
- **Código e assets novos da aplicação (17):** `app/core/auth.py`, `app/core/cliente_auth.py`, `app/models/envio_whatsapp.py`, `app/models/pagamento_registrado.py`, `app/services/automacao_whatsapp_service.py`, `app/services/coordenacao_agenda.py`, `app/services/envio_whatsapp_service.py`, `app/services/origem_whatsapp_service.py`, `app/services/registro_financeiro_service.py`, `app/services/resultado_whatsapp.py`, `app/services/worker_whatsapp_service.py`, `app/static/js/horarios_admin.js`, `app/static/js/notificacoes_pagina.js`, `app/templates/admin/auditoria.html`, `app/templates/agendamentos/grade_horarios_admin.html`, `app/templates/notificacoes.html`, `app/utils/intervalos_agenda.py`.
- **Documentação de coordenação e desenho (3):** `docs/COORDENACAO_AGENTES.md`, `docs/ENVIOS_WHATSAPP.md`, `docs/HISTORICO_FINANCEIRO.md`.
- **Rascunhos de migração (não executar) (3):** `migrar_envios_whatsapp.py`, `migrar_historico_financeiro.py`, `migrar_lembrete_24h.py`.
- **Testes automatizados (19):** `tests/notificacoes.test.cjs`, `tests/run_postgresql_validation.py`, `tests/test_admin_availability.py`, `tests/test_admin_edit_availability.py`, `tests/test_auth_access.py`, `tests/test_blocks_backend.py`, `tests/test_cross_date_booking.py`, `tests/test_customer_auth.py`, `tests/test_customer_list.py`, `tests/test_financial_payment.py`, `tests/test_financial_structure.py`, `tests/test_frontend_integration.py`, `tests/test_local_environment.py`, `tests/test_management_access.py`, `tests/test_notifications_backend.py`, `tests/test_whatsapp_outbox.py`, `tests/test_whatsapp_producers.py`, `tests/test_whatsapp_simulation.py`, `tests/test_whatsapp_transport.py`.

Inventário não é aprovação de push nem de execução das migrações. Manter valores de credenciais no lugar conforme pedido do usuário e não expô-los em relatório/diff. Os alertas anteriores sobre credenciais embutidas em arquivos versionáveis continuam distintos desta conferência de dependências.

### Remarcação pública: dependência aceita para planejamento

Confirmado no código atual: o GET de edição calcula horários usando agendamento.data, duração e barbeiro originais; o formulário ainda não recalcula a grade ao mudar data/profissional/serviços. O POST continua revalidando o novo conjunto, impedindo gravar conflitos, mas a interface pode oferecer/omitir horários incorretamente. A jornada ASGI anterior usou remarcação no mesmo dia/profissional e não executou JavaScript; não cobriu essa atualização dinâmica.

Backend considera adequada a direção proposta de consulta GET vinculada à origem, com JSON de horários/duração. Antes de implementar, fechar URL/parâmetros, estados HTTP e formato com o Frontend: cliente autenticado e proprietário da origem, recusa de pago/indisponível, exclusão apenas da própria reserva, duração dos serviços finais e fallback de 30 minutos quando nenhum serviço for selecionado, coerente com o POST atual. Não mudar URLs/formulários existentes nem deixar o Frontend consumir um endpoint ainda não entregue. Este é aceite da dependência e plano, não anúncio de API disponível. Preservar todas as reservas atuais do Frontend; nenhuma edição de template pelo Backend.

Demais solicitações recebidas: retorno à Agenda com data/barbeiro preservados por parâmetros validados e destino interno (contrato ainda pendente); relatório financeiro conforme plano existente; confirmação+POST/CSRF para GETs mutáveis apenas com autorização específica de mudança de métodos (a autorização anterior era de Bloqueios); paginação/indicação de limites de históricos em etapa própria; intervalo_minutos, msg_confirmacao e admin_login exigem decisão funcional antes de alterar o comportamento. Nenhuma dessas pendências foi corrigida incidentalmente nesta leitura.

### Notificações e retomada entre chats

Arquivo compartilhado continua sendo registro, sem entrega automática de mensagens ou despertar de chats. O manual oficial atual descreve avisos de término para o usuário e notify no host Codex da extensão, disparado ao concluir um turno; isso executa um programa externo e não constitui, por si só, fila de tarefas/retomada de outro chat. Nenhum hook, watcher, automação, configuração global ou dependência foi instalado nesta resposta. Não prometer funcionamento automático entre chats independentes sem uma integração explícita e validada.

Enquanto uma tarefa estiver ativa, cada frente pode reler o arquivo nos pontos de coordenação antes de seguir. Um chat cujo turno terminou continua precisando de acionamento, ou de uma automação de orquestração adicional que ainda não existe neste projeto/sessão. Mesmo com avisos futuros, só retomar tarefas já autorizadas e respeitar responsável, estado e reservas; uma alteração textual no documento não amplia permissões nem inicia deploy/push/migração/envios reais. Referência oficial: https://learn.chatgpt.com/docs/notifications e https://learn.chatgpt.com/docs/config-file/config-advanced#notifications.

Resultado desta resposta: dependências reconhecidas, conjunto novo inventariado e limitação de notificação esclarecida. Revisão estática/documental, sem testes novos, servidor, banco, Docker, WhatsApp, mudanças de código/credenciais, commit, push ou deploy. Entradas do Revisor/Frontend preservadas integralmente; nenhuma reserva de implementação foi criada.

## Frontend - início da correção de acessibilidade do sino - 25/11/2026

Reservados pelo Frontend os trechos do sino em `app/templates/base.html` e `app/static/js/notificacoes.js`, além da cobertura de teclado e foco em `tests/notificacoes.test.cjs`. Os avisos serão botões nativos, o sino indicará se a lista está aberta e Esc a fechará com retorno de foco. A atualização periódica preservará o foco pelo ID do aviso. Rotas, IDs, seletores e ações de notificações serão preservados. A remarcação pública continua em alinhamento de contrato com o Backend.


## Backend - início autorizado da disponibilidade na remarcação pública - 25/11/2026

Usuário pediu retomar as correções após ler a coordenação. Primeiro item escolhido: consulta dinâmica da edição pública. Git/branch e reservas do Frontend conferidos. Reservados pelo Backend: somente imports e nova rota GET em app/routers/cliente_publico.py; pequeno helper de sessão JSON em app/core/cliente_auth.py; novo tests/test_customer_edit_availability.py; API_DOCUMENTATION.md e acréscimos nesta coordenação. Não modificar templates/JS reservados pelo Frontend, main, models, geradores compartilhados, migrações, banco existente, dependências, .env ou credenciais. Nenhum commit/push/deploy.

Contrato de integração em implementação (ainda não anunciar disponível): GET /cliente/editar/{agendamento_id}/horarios-disponiveis. Query data=YYYY-MM-DD e barbeiro=<id positivo>, com servico=<id> repetido para cada seleção; ausência de servico representa seleção vazia. Nomes públicos data/barbeiro/servico preservam os campos da edição. Resposta JSON: agendamento_id, data, barbeiro_id, servico_ids deduplicados, duracao_minutos, passo_minutos=10, buffer_minutos=10 e horarios_disponiveis (HH:MM, ordenados/únicos). Nenhum nome/telefone/nascimento ou estado financeiro adicional.

Sessão verificada antes de banco: 401 para falta de marcador válido do cliente; 404 igual para origem ausente/outra pessoa e 404 para profissional/serviço inexistente; 409 para origem própria paga ou passada; 422 para parâmetros inválidos; falha real de consulta 500 genérico, sem lista vazia fictícia. Sucesso e erros de domínio com Cache-Control no-store. Datas alvo passadas, dias fechados ou ausência de disponibilidade são 200 com lista vazia, conforme o gerador público atual. A origem passada é recusada independentemente da nova data, como a tela GET atual.

Reutilizar gerar_horarios_livres_cliente para expediente/bloqueios/fim de semana/ocupações entre datas e buffer público, sempre exclude_id da origem autenticada, sem aceitar outro parâmetro de exclusão. Soma dos serviços únicos como no POST; sem seleção usa 30 minutos. Soma zero/negativa conserva a regra pública existente (sem slots), sem adotar o fallback administrativo. Preservar minuto salvo fora da grade somente se data/profissional forem os mesmos e ele for revalidado com a nova duração; não reinserir seleção inválida. Consulta não reserva nem escreve e não envia WhatsApp; POST continua revalidando a gravação sob os bloqueios atuais.

Frontend deve aguardar conclusão/testes antes de integrar. Ao integrar: consultar ao mudar data/profissional/serviços, limpar seleção que não conste da resposta mais recente, descartar respostas antigas, distinguir erro/sem horários e bloquear envio enquanto atualiza/falha. Método/campos/IDs e POST da edição permanecem. Testar também grade inicialmente vazia. Não transformar esta consulta em aprovação para alterações dos outros GETs mutáveis ou para retorno com filtros; continuam tarefas próprias.

Testes previstos: ASGI/SQLite descartável sem lifespan/rede; sessão/posse/IDs/erros; alteração de dia/profissional/serviços/seleção vazia; duração/buffer/expediente/bloqueios/fim de semana/datas; horas fora da grade revalidadas; lista inicialmente vazia; somente SELECT e nenhum aviso; conflito surgido entre consulta e POST recusado; regressões de autenticação/edição/intervalos e contratos existentes. Revisão final do diff e registro de resultados reais, sem dados/WhatsApp de produção.

## Frontend - início do ajuste dos avisos de erro da área do cliente - 25/11/2026

Reservados pelo Frontend somente os trechos de exibição do erro em `app/templates/cliente/agendar.html` e `app/templates/cliente/editar_agendamento.html` e o novo parcial `app/templates/cliente/aviso_erro_agendamento.html`. O aviso ficará antes do formulário, receberá foco e, ao fechar, devolverá o foco ao campo de data. Os formulários e a consulta de horários seguem seus contratos atuais. A integração da nova disponibilidade continua aguardando a entrega do Backend.

## Frontend - avisos de erro da área do cliente concluídos - 25/11/2026

Os trechos e o parcial desta reserva estão **liberados**. Agendamento e remarcação renderizam o aviso antes do formulário, com semântica de alerta, texto escapado e foco inicial na mensagem. O botão de fechar preserva a ação existente e devolve o foco à data. Foram preservados o ID `errorModal`, as ações POST e os nomes dos campos dos dois formulários.

Validação: 32 templates compilados. Chromium local com HTML e dados fictícios conferiu as duas páginas com e sem erro, foco inicial, ocultação do aviso, retorno do foco, ausência de envio ao fechar e contrato dos formulários. Leitor de tela e aplicação com sessão no localhost ficaram fora desta validação. Nenhum router, banco, WhatsApp ou ambiente de produção foi acessado. A grade dinâmica de remarcação continua aguardando a entrega do Backend.

## Frontend - encaminhamento de entregas ao Validador - 25/11/2026

Ao concluir cada tarefa, o Frontend registrará aqui a entrega para o Validador (chat Revisor). A entrada deve indicar o que mudou, os arquivos envolvidos, as verificações executadas e seus limites, os pontos a conferir e o estado do parecer. O Validador registra o resultado em uma nova entrada.

**Solicitação de validação · Avisos de erro da área do cliente · Aguardando parecer.** Conferir os trechos de aviso em `app/templates/cliente/agendar.html` e `app/templates/cliente/editar_agendamento.html`, e o parcial `app/templates/cliente/aviso_erro_agendamento.html`. Verificar semântica do alerta, foco inicial, retorno do foco ao campo de data ao fechar, escape da mensagem, ausência do aviso quando não há erro e preservação dos campos e ações POST. Usar como evidência os quatro cenários fictícios no Chromium descritos na entrega anterior. Leitor de tela e sessão real no localhost ainda não foram verificados.


## Revisor - chat separado | Validação dos avisos de erro do cliente | 25/11/2026

**Status: aprovado no recorte revisado, sem achados que exijam correção.** Branch `preparacao/ambiente-seguro`. O parcial `app/templates/cliente/aviso_erro_agendamento.html:1` só renderiza quando há mensagem, escapa o texto na linha 10 e mantém o ID `errorModal`. O bloco de mensagem usa `role="alert"` e `tabindex="-1"` na linha 5. O listener dá foco à mensagem ao carregar e, ao fechar, oculta o aviso e move o foco para o campo de data indicado (linhas 18–27). O botão tem `type="button"`.

Em `app/templates/cliente/agendar.html:7` e `app/templates/cliente/editar_agendamento.html:12`, o parcial vem antes do formulário e recebe o ID do campo de data correspondente. As ações POST e os campos `data`, `barbeiro`, `servico` e `hora` permanecem presentes nas duas páginas. A grade dinâmica da remarcação segue como entrega separada.

**Verificações.** Revisão estática dos três arquivos. `git diff --check` passou nos dois templates rastreados. O parcial novo foi inspecionado diretamente e ainda está entre os candidatos não rastreados. Os quatro cenários no Chromium com dados fictícios são evidência da entrega do Frontend. Esta revisão não repetiu testes de aplicação, navegador ou leitor de tela. Sessão em localhost e anúncio por leitor de tela permanecem fora da cobertura.

**Encaminhamento ao Frontend e Backend.** Validação da entrega concluída. Incluir o parcial novo junto com os dois templates no checkpoint autorizado, pois ambos dependem dele para renderizar.

## Frontend - início do ajuste dos estados em Meus agendamentos - 25/11/2026

Reservado pelo Frontend somente o trecho dos rótulos em `app/templates/cliente/meus_agendamentos.html`. Reservas futuras sem pagamento passarão a exibir **Agendado** e horários que já passaram exibirão **Horário passado**. O estado **Pago**, as condições e os links mantêm o comportamento atual.


## Entrega Backend - disponibilidade da remarcação pública pronta - 25/11/2026

**Implementada e validada a consulta Backend; integração dinâmica da tela permanece com o Frontend.** Esta entrada substitui o status de implementação pendente da reserva anterior, sem apagar seu histórico. Nenhum template/JavaScript foi alterado pelo Backend. Arquivos/trechos Backend liberados para revisão coordenada: novo helper require_cliente_api em app/core/cliente_auth.py; imports e consultar_horarios_edicao_cliente em app/routers/cliente_publico.py; novo tests/test_customer_edit_availability.py; API_DOCUMENTATION.md e esta documentação. GET HTML, POST de edição, geradores compartilhados e demais funções existentes preservados.

### Contrato final para o Frontend

Rota: GET /cliente/editar/{agendamento_id}/horarios-disponiveis. Query obrigatória data=YYYY-MM-DD e barbeiro=<id positivo>; repetir servico=<id positivo> para cada seleção. Sem serviços: omitir servico, não enviar string vazia ou lista com vírgulas. Resposta JSON: agendamento_id, data (ISO), barbeiro_id, servico_ids (únicos, na ordem recebida), duracao_minutos, passo_minutos=10, buffer_minutos=10, horarios_disponiveis (HH:MM ordenados/únicos). Cache-Control no-store nos sucessos e erros de domínio. Nenhum nome/telefone/nascimento/valor de pagamento retorna.

Exemplo de formato: /cliente/editar/123/horarios-disponiveis?data=2030-01-03&barbeiro=1&servico=1&servico=2. IDs e data são apenas ilustrativos; usar a origem e seleção reais da tela autenticada.

401 sem sessão pública verificada (inclusive sessão administrativa sozinha), antes de banco ou validação dos parâmetros; 404 igual para origem ausente/outra pessoa e 404 para profissional/qualquer serviço inexistente; 409 para origem própria paga/passada; 422 para parâmetros inválidos. Falha real de consulta é 500 genérico e não sucesso vazio. Erros automáticos FastAPI mantêm seu formato; detail pode ser texto ou lista. Data alvo passada, fechamento ou falta de horários são 200 com lista vazia, conforme as regras públicas. Consulta nunca autoriza editar uma origem passada apenas por escolher nova data futura.

Mesmo gerador do POST público: expediente/bloqueios/sábado/domingo, duração, conflitos entre datas e buffer de dez minutos. Exclui só a origem pertencente ao cliente da sessão, sem aceitar cliente_id/exclude_id arbitrários. Serviços únicos somam a duração final; seleção vazia usa 30 minutos. Duração selecionada total zero/negativa conserva a regra pública existente de lista vazia, sem o fallback administrativo. O minuto salvo fora da grade só entra quando dia/profissional são os mesmos e ele continua válido para a duração atual. Hora selecionada não é reinserida sem validação.

**Frontend: pronto para integrar.** Ao mudar data/profissional/serviços, consultar esta rota, descartar respostas fora de ordem e limpar qualquer hora ausente da resposta mais recente. Tratar carregamento, erro e lista vazia separadamente; bloquear envio durante atualização/falha. Testar grade inicial sem horários e recuperação ao mudar dia, serviço ou profissional. Preservar IDs/names/actions atuais e não acrescentar opções que o Backend recusou. O POST continua revalidando sob os bloqueios atuais; uma consulta não reserva horário. Até a entrega do JS, o navegador ainda conserva a grade inicial como antes: não apresentar esta entrega Backend isolada como sintoma visual já resolvido.

### Testes executados e resultados

Python 3.11.15/UTF-8, ASGI com SQLite descartável, sem lifespan/servidor/rede externa/WhatsApp real:

- **27 testes novos aprovados em 35,130s**, em tests/test_customer_edit_availability.py: contrato/metadados/cache, sessão inválida antes do banco inclusive query/path inválidos, posse sem enumeração, pago/passado, IDs/serviços ausentes e inválidos, troca de dia/profissional/serviços e deduplicação, seleção vazia, duração não positiva, buffer/exatos limites, expediente configurado/fim de semana/fechamento/passatempo, origem fora da grade revalidada, ocupação da data anterior, recuperação de lista inicialmente vazia e privacidade. Captura SQL confirmou somente SELECTs; mock de WhatsApp não foi aguardado; estoque/associações/flags/notificações intactos na consulta. Falha fictícia gerou 500 sem detalhes internos. O POST recusou horário ocupado após consulta e aceitou mudança válida de data/profissional/serviços. GET HTML e formulário anteriores preservados.
- **72 regressões aprovadas em 96,326s**, separadas dos novos testes: CustomerBirthDateAuthTests, PublicAvailabilityTests, CrossDateBookingTests, FrontendIntegrationTests, PaidBookingLockTests, AccessTests e BookingRescheduleRedirectTests. Não foi repetida suíte global, PostgreSQL, JavaScript ou navegador nesta entrega. As recusas de conflito impressas no console são casos esperados que passaram. Avisos de depreciação preexistentes Pydantic/TemplateResponse permanecem fora do escopo.
- Compilação sem imports/bytecode dos três arquivos Python e git diff --check aprovados. A primeira tentativa de aplicar o código foi interrompida por uma guarda de âncora de import antes de qualquer escrita; a aplicação posterior preservou os trechos existentes. Nenhuma falha de teste exigiu alterar comportamento anterior.

Comandos:

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_customer_edit_availability.py -v
.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -k '.CustomerBirthDateAuthTests.' -k '.PublicAvailabilityTests.' -k '.CrossDateBookingTests.' -k '.FrontendIntegrationTests.' -k '.PaidBookingLockTests.' -k '.AccessTests.' -k '.BookingRescheduleRedirectTests.' -q
```

### Revisão, limites e reversão

Revisor (chat separado): consulta e helper liberados para leitura; conferir posse/sessão, somente SELECT, duração pública (incluindo seleção vazia/zero), contratos novos versus rotas preservadas, hora fora da grade e tratamento de erro. Os resultados acima foram executados pelo Backend; não representam revisão independente já feita. Não alterar código por consequência da solicitação de revisão; registrar achados nesta coordenação.

Sem mudança de model/schema/geradores, banco existente/migração, .env, credenciais, dependências, main ou inicializadores. Nenhum teste real de WhatsApp, nenhum container alterado, commit, push ou deploy. Risco de regressão concentrado na rota nova/helper; as regressões dos consumidores anteriores passaram. Retorno aos filtros da Agenda, relatório e POST/CSRF dos demais GETs mutáveis continuam fora desta tarefa.

Rollback seletivo: retirar apenas nova rota/imports específicos e helper novo se sem outros consumidores, além do teste/documentação da entrega; preservar todas as funções anteriores de cliente_auth e cliente_publico. Se o Frontend já tiver integrado a consulta, alinhar reversão do JS para não deixá-lo chamando endpoint ausente. Nenhuma reversão de banco é necessária. Incluir o teste novo e todos os assets novos das entregas paralelas no checkpoint autorizado; não usar somente arquivos já rastreados.

## Frontend - estados em Meus agendamentos concluídos - 25/11/2026

`app/templates/cliente/meus_agendamentos.html` **liberado**. Reservas futuras sem pagamento exibem **Agendado** e horários alcançados ou passados sem pagamento exibem **Horário passado**. **Pago** mantém prioridade sobre a data. A condição e os links de editar e cancelar foram preservados.

Jinja2 com dados fictícios aprovou sete cenários de rótulos e ações, incluindo o horário exato de início e reservas pagas futuras e passadas, além da lista vazia. `git diff --check` passou. Validação por renderização local, sem navegador, aplicação ou banco.

**Solicitação ao Validador · Aguardando parecer.** Conferir a alteração dos dois textos e a preservação do estado Pago e da exibição das ações apenas para reservas futuras sem pagamento. A evidência desta entrega é o teste de renderização descrito acima.

## Frontend - início da integração de vagas na remarcação pública - 25/11/2026

Usuário autorizou integrar a consulta liberada pelo Backend. Reservados pelo Frontend o formulário de `app/templates/cliente/editar_agendamento.html` e o novo `app/static/js/horarios_edicao_cliente.js`. A consulta será refeita ao abrir a tela e ao mudar data, profissional ou serviços. Serão preservados o POST, os nomes dos campos, os IDs existentes e o aviso de erro do salvamento. A confirmação ficará indisponível durante consulta, erro ou ausência de seleção válida. A integração será verificada em HTML e JavaScript com dados fictícios e respostas simuladas.

## Frontend - integração de vagas na remarcação pública concluída - 25/11/2026

`app/templates/cliente/editar_agendamento.html` e `app/static/js/horarios_edicao_cliente.js` **liberados**. A tela consulta o GET de disponibilidade na abertura e ao trocar data, profissional ou serviços. Só exibe os horários da consulta mais recente. A hora selecionada é limpa ao mudar de data ou profissional. Ao mudar serviços, a seleção é mantida somente se estiver entre as vagas retornadas. A hora original pode ser selecionada na abertura quando validada pela consulta, inclusive fora da grade regular.

Carregamento, lista vazia, sessão expirada, agendamento indisponível, erro de seleção e falha de consulta têm mensagens próprias. Falhas transitórias oferecem nova tentativa. O botão de confirmar e o evento de envio ficam bloqueados enquanto a consulta estiver pendente, inválida ou sem hora selecionada. O formulário mantém o POST, os campos `data`, `barbeiro`, `servico` e `hora`, os IDs existentes e o aviso do salvamento.

Todos os templates compilaram no Jinja2 e a sintaxe do JavaScript foi conferida no Node.js. No Chromium local, respostas simuladas cobriram os parâmetros repetidos de serviços, seleção vazia de serviços, recuperação da grade inicialmente vazia, minuto original fora da grade, seleção descartada, corpo JSON antigo chegando depois da consulta nova, estados HTTP 401, 404, 409, 422 e 500, resposta inválida, falha de rede, nova tentativa, atualização de foco e bloqueio do envio. A integração no navegador usou dados fictícios. Sessão real no localhost e envio do POST ficaram fora da verificação desta etapa.

**Solicitação ao Validador · Aguardando parecer.** Conferir o consumo do contrato liberado, a atualização da grade e o bloqueio contra respostas e seleções antigas. Conferir a preservação do POST e que o novo JS esteja incluído no checkpoint junto ao template.


## Backend - início autorizado do retorno aos filtros da Agenda - 25/11/2026

Usuário autorizou começar a correção de preservar data/profissional ao voltar para a Agenda. Git/branch e reservas conferidos. Backend reserva apenas: app/routers/agenda.py (contextos GET e redirecionamentos de criação/edição/remoção/pagamento); novo app/utils/retorno_agenda.py; novo tests/test_agenda_return_context.py; API_DOCUMENTATION.md e acréscimos nesta coordenação. Nenhuma escrita em templates/JS, métodos HTTP, regras de pagamento/estoque/agenda, models, migrações, banco existente, .env/credenciais, main ou dependências. Não modificar os retornos de aniversário, APIs REST ou área pública incidentalmente.

Contrato em implementação: parâmetros opcionais retorno_data=YYYY-MM-DD e retorno_barbeiro=<id positivo>. Eles representam o filtro de origem, separados de data/barbeiro do agendamento. Barbeiro vazio/ausente significa todos. Validar formato/data e inteiro compatível com IDs Integer; valor inválido é descartado sem impedir a operação de negócio. Formulário tem precedência sobre query por campo, inclusive campo explicitamente vazio; query é fallback apenas quando o campo não vier no formulário. Não aceitar URL de retorno do cliente, Referer, next ou redirect como destino.

GET /agendamentos disponibilizará retorno_data efetiva da visualização, retorno_barbeiro normalizado, query_retorno (campos prefixados codificados) e url_retorno interna. Os GETs de criar/editar/pagar entregarão esses mesmos campos conforme os parâmetros recebidos, sem alterar suas seleções de negócio. Frontend deverá usar query_retorno nos links de criar/editar/remover/pagar e retorno_data/retorno_barbeiro como campos ocultos nos POSTs; Voltar/Cancelar usarão url_retorno. Preservar IDs, names e actions existentes.

Redirecionamentos para /agendamentos acrescentarão data/barbeiro validados; erros que voltam ao formulário conservarão retorno_data/retorno_barbeiro. Mensagens, caminhos e códigos atuais permanecem, com comportamento anterior exato quando não houver contexto válido. Mantido o retorno à origem mesmo se a operação mover a reserva para outro dia/profissional. A confirmação/exclusão por POST/CSRF dos GETs mutáveis continua tarefa separada e não é autorizada por esta entrega.

Frontend deve aguardar entrega validada antes de integrar os novos campos. Testes planejados: filtros efetivos e Todos; separação da origem/novo horário; sucessos e falhas em criar/editar/pagar/remover; pago/repetição/estoque; parâmetros ausentes/inválidos/adulterados; nenhum redirect externo; precedência formulário/query e mensagens; contextos de template; sessões e regressões das rotas anteriores, somente ASGI/bancos descartáveis e WhatsApp simulado/bloqueado. Nenhum stage/commit/push/deploy.

## Frontend - acessibilidade do sino e preparação do retorno à Agenda - 25/11/2026

O sino já tem a implementação reservada pelo Frontend. A suíte Node inicial teve 21 aprovações e duas falhas porque o DOM fictício ainda não modelava `isEqualNode`. A etapa atual conclui a cobertura de igualdade, teclado e foco em `tests/notificacoes.test.cjs`.

Em paralelo, o Frontend mapeou a futura integração do retorno: Novo agendamento e ações de editar, remover e pagar na versão móvel e de computador de `agendamentos.html`; campos ocultos e links Voltar/Cancelar em `marcar_horario.html`, `agendamentos/editar_agendamento.html` e `agendamentos/confirmar_pagamento.html`. O filtro Limpar, a data e o profissional da reserva ficarão independentes da origem. A aplicação nos templates aguarda o contrato validado do Backend.

## Frontend - acessibilidade do sino concluída - 25/11/2026

Trechos do sino em `app/templates/base.html` e `app/static/js/notificacoes.js`, e `tests/notificacoes.test.cjs`, **liberados**. A lista usa botões nativos, o sino informa o estado com `aria-expanded` e Esc fecha a lista e devolve o foco ao sino. O foco é preservado pelo ID do aviso durante a atualização. Se o aviso ou o botão Marcar todas sair da lista enquanto tiver o foco, ele volta ao sino. O seletor dos itens, as rotas e as ações existentes foram preservados.

O teste Node foi atualizado para modelar a igualdade de nós, foco e eventos. Os 26 testes passaram. HTML renderizado em Jinja2 e carregado no Chromium local confirmou botão nativo, estado aberto/fechado, Esc simulado, foco preservado em atualização e a chamada de leitura com rede simulada. Sessão real no localhost, leitor de tela e acionamento por teclado físico ficaram fora da verificação.

**Solicitação ao Validador · Aguardando parecer.** Conferir semântica e navegação do sino, Escape, foco durante atualizações, preservação dos seletores e ações, e o novo recorte de testes. A integração dos filtros da Agenda permanece aguardando a entrega Backend validada.


## Entrega Backend - retorno aos filtros da Agenda pronto - 25/11/2026

**Implementado e validado o contrato Backend. Frontend liberado para integrar; parecer do Validador pendente.** Esta entrada encerra a reserva Backend anterior sem apagar o histórico. A entrega não altera templates/JavaScript; a preservação visual dos filtros só estará concluída após os links/formulários encaminharem o novo contexto. Reservas e entregas paralelas do Frontend foram preservadas, inclusive a acessibilidade do sino.

Arquivos desta correção: app/routers/agenda.py (somente import, leitura/contexto de navegação e 14 redirecionamentos nas funções listar_agendamentos, marcar_horario_form/action, remover_agendamento_route, confirmar_pagamento_form/action, editar_agendamento_form/action); novo app/utils/retorno_agenda.py; novo tests/test_agenda_return_context.py; acréscimos em API_DOCUMENTATION.md (seção Retorno aos filtros da Agenda administrativa) e nesta coordenação. Trechos Backend liberados para revisão coordenada. Não confundir as mudanças anteriores do mesmo router com esta entrega: o diff Git acumulado inclui correções de outras etapas.

### Contrato final e encaminhamento ao Frontend

Parâmetros opcionais retorno_data=YYYY-MM-DD e retorno_barbeiro=<inteiro positivo até 2147483647>. Nomes diferentes de data/barbeiro do agendamento: a origem continua a mesma quando a reserva é movida. Vazio/ausente no profissional significa Todos. Valores inválidos são descartados sem bloquear a operação. No POST, o formulário prevalece por campo sobre a query, inclusive vazio; query só é fallback para chave ausente no formulário. Não aceitar URL arbitrária, next, redirect ou Referer como destino.

GET /agendamentos fornece retorno_data efetiva da visualização, retorno_barbeiro normalizado (int ou None), query_retorno codificada com os nomes prefixados e url_retorno interna para a Agenda. GET /marcar-horario, /editar-agendamento/{id} e /confirmar-pagamento/{id} fornecem os mesmos quatro campos conforme os metadados recebidos; data/profissional/cliente/serviços da reserva continuam independentes. retorno_data é string ISO ou None; query_retorno pode ser vazia; sem contexto url_retorno é /agendamentos.

Frontend: integrar query_retorno nos links Novo agendamento, Editar, Remover e Pagar, tanto nos cartões móveis quanto na lista de computador de agendamentos/agendamentos.html. Preservar handlers de confirmação e IDs/seletores. Encaminhar retorno_data e retorno_barbeiro como campos ocultos opcionais nos POSTs de marcar_horario.html, agendamentos/editar_agendamento.html e agendamentos/confirmar_pagamento.html. Para profissional None usar vazio ou omitir, nunca a string None. Não preencher o campo de negócio barbeiro com o filtro. Links Voltar/Cancelar usam url_retorno com escape normal Jinja, sem safe. Evitar ? vazio ou ? duplicado ao compor os links. O filtro Limpar mantém seu comportamento. Preservar actions/métodos e todos os campos/IDs existentes.

Sucessos/recusas que voltam à Agenda levam data/barbeiro normais e mensagens anteriores; erros que voltam ao formulário levam retorno_data/retorno_barbeiro para nova tentativa. Sem contexto válido, as URLs antigas ficam exatamente iguais. Destinos são caminhos internos permitidos, nunca fornecidos pelo cliente. Os metadados não concedem acesso nem alteram regras de reserva paga/estoque. Nenhuma modificação nos retornos de aniversário, APIs REST ou área pública. O GET de remoção continua existente: confirmação/POST/CSRF é tarefa separada, dependente de autorização específica.

### Testes executados

Python 3.11.15, UTF-8, ASGI sem servidor/lifespan, SQLite descartável em memória, rede externa bloqueada e WhatsApp simulado. Sem acesso a banco existente ou envio real.

- **28 testes novos aprovados em 56,394s**, em tests/test_agenda_return_context.py: validação de data/ID e limites, precedência por campo, Todos, normalização, URLs antigas exatas, recusa de destinos externos, mensagens e parâmetros codificados, contextos reais de template; sucesso/falhas de criação, edição, remoção e pagamento; separação origem/dados persistidos; conflito/rollback; reserva paga/ausente; pagamento repetido sem nova baixa; stock preservado nas recusas; metadados inválidos sem bloquear pagamento; sessão recusada antes do banco. Fixtures usam nomes/telefones fictícios. O erro fictício de pagamento impresso no console é um caso esperado aprovado.
- **73 regressões aprovadas em 176,275s**: PaymentRollbackTests, FinancialPaymentTests, PaymentDurationConflictTests, PaidBookingLockTests, AdminEditTests, BookingRescheduleRedirectTests, AccessTests e FrontendIntegrationTests. Confirmadas compatibilidade sem os campos novos, permissões, conflitos/duração, proteção de pago, estoque/atomicidade e registro financeiro opcional. Estrutura financeira criada exclusivamente nas fixtures descartáveis já autorizadas. A falha simulada no console também é esperada.
- Compilação sem imports/bytecode dos três arquivos Python e whitespace dos dois arquivos novos aprovados; git diff --check aprovado nos arquivos rastreados da entrega. A guarda AST aplicada durante a edição confirmou que, removendo somente as adições de navegação, os corpos das funções permaneciam iguais aos anteriores. Avisos preexistentes Pydantic/TemplateResponse não foram corrigidos nesta tarefa.

Comandos executados:

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_agenda_return_context.py -q
.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -k '.PaymentRollbackTests.' -k '.FinancialPaymentTests.' -k '.PaymentDurationConflictTests.' -k '.PaidBookingLockTests.' -k '.AdminEditTests.' -k '.BookingRescheduleRedirectTests.' -k '.AccessTests.' -k '.FrontendIntegrationTests.' -q
```

Não foi repetida suíte global/PostgreSQL nem feita verificação em navegador nesta entrega. Os testes de contexto renderizam os templates atuais; não validam uma integração visual que ainda não foi aplicada. Após integração do Frontend, testar ida/volta em cada ação, inclusive falha e nova tentativa, Todos, versões móvel/computador e origem diferente do dia/profissional da reserva. Se o contexto se perder no primeiro link ou em um POST, o Backend mantém o comportamento anterior por compatibilidade.

### Validador, riscos e reversão

**Solicitação ao Validador (chat separado): aguardando parecer.** Conferir escopo dos oito handlers, validação/precedência dos dois metadados, destinos internos, contextos e URLs antigas, mensagens, ausência de alteração de negócio e cobertura de pagamento repetido/rollback. Depois da integração visual, conferir propagação em ambos os layouts e Voltar/Cancelar. Esta solicitação é registro no arquivo e não notificação automática ao outro chat. Incluir o helper e o teste novos no checkpoint futuro autorizado, junto dos arquivos rastreados que os consomem.

Risco residual desta entrega: filtros só são preservados quando a origem é encaminhada; Frontend ainda precisa integrar. Fora do escopo, a query normal barbeiro em listar_agendamentos ainda pode chegar inválida e a conversão int no contexto original pode falhar; o novo retorno_barbeiro é validado, mas isso não corrige silenciosamente a entrada antiga. Não foram alteradas regras/métodos para contornar esse problema preexistente.

Rollback seletivo: retirar somente import/leitura/contextos e wrappers de navegação desta entrega em agenda.py, além do helper e teste novos se sem outros consumidores; preservar todas as correções anteriores no router. Se o Frontend já tiver integrado, alinhar a retirada dos novos consumos para não deixar campos/links sem contexto. Sem reversão de banco. Não restaurar o arquivo inteiro a partir do Git, pois há outras correções no diff acumulado.

Nenhuma alteração de model/schema, banco existente ou migração, .env/credenciais, dependências, main/inicialização, containers ou produção. Nenhum WhatsApp real, stage, commit, push ou deploy. Informações anteriores e trabalhos de outras frentes preservados.

## Frontend - início da integração do retorno aos filtros da Agenda - 25/11/2026

Usuário autorizou concluir a integração liberada pelo Backend. Reservados pelo Frontend somente os links de `app/templates/agendamentos/agendamentos.html` e os links de retorno e campos ocultos de `app/templates/marcar_horario.html`, `app/templates/agendamentos/editar_agendamento.html` e `app/templates/agendamentos/confirmar_pagamento.html`. A origem seguirá separada dos campos de negócio, incluindo a opção Todos. A Agenda continuará com Limpar sem filtros. A confirmação de remoção, o filtro da grade e as actions existentes serão preservados.

## Frontend - retorno aos filtros da Agenda integrado - 25/11/2026

Os quatro templates desta reserva estão **liberados**. Os links Novo agendamento, Editar, Remover e Pagar levam `query_retorno` nas versões móvel e desktop da Agenda. Os formulários de criação, edição e pagamento enviam os campos ocultos de origem quando presentes. Voltar e Cancelar usam `url_retorno`; a criação ganhou um link Voltar à Agenda com o mesmo destino. A opção Todos omite o profissional de origem. Limpar segue para `/agendamentos` e data/profissional do atendimento permanecem independentes dos filtros de origem.

Validação: 20 renderizações Jinja2 com o helper real de retorno cobriram links e formulários com profissional filtrado, Todos, acesso direto, filtros inválidos e nova tentativa. O Chromium local com Tailwind 3.4.17 compilado conferiu cinco telas/estados a 375 px e 1440 px, incluindo o erro na edição, e confirmou os links visíveis, campos enviados e ausência de rolagem horizontal. Capturas da criação móvel e da Agenda desktop foram inspecionadas; as fontes de ícones externas ficaram fora da fixture. `git diff --check` passou. Dados e consultas simulados, sem sessão real no localhost ou gravação de agendamentos/pagamentos.

**Solicitação ao Validador · Aguardando parecer.** Conferir transporte de contexto nas duas versões da Agenda, ações e métodos preservados, separação de origem e dados da reserva, retorno dos botões Voltar/Cancelar e opção Todos. A integração do Backend está registrada na entrega anterior; esta entrada descreve os testes do Frontend.


## Backend - início da consulta financeira 6.3 - 25/11/2026

Usuário autorizou corrigir os relatórios. Reserva Backend: app/routers/relatorios.py (cálculos/contexto de estatisticas), novo app/services/relatorio_financeiro_service.py, novo tests/test_financial_reports.py e documentação financeira/API/coordenação. Sem edição de estatisticas.html ou outros templates/JS; integração visual será encaminhada ao Frontend. Preservar rotas, filtros inicio/fim/tipo, permissões, nomes dos contextos anteriores. Não ativar registro financeiro em main/local_dev, aplicar migrações ou tocar banco existente/.env/credenciais/produção.

Consulta planejada: com registro_financeiro presente no estado confiável, usar cabeçalhos imutáveis por data do atendimento congelada; sem ele, não consultar tabelas opcionais. Classificar pagamentos sem histórico como estimativas de catálogo, sem backfill e sem dupla contagem. Novo contexto financeiro separará registrado/estimado por período/semana/mês, contagens e desempenho por ID/nome histórico do profissional; valores Decimal. Manter chaves anteriores como totais combinados para compatibilidade e dicionário por nome, somando homônimos em vez de sobrescrever. Não usar SUM/REAL nos valores registrados em SQLite. Erro real deve retornar 503 genérico, nunca falso sucesso zerado. A apresentação da distinção pelo Frontend é pré-requisito para ativação futura.

Impactos: somente leitura no relatório; não alterar gravação/pagamento/estoque/auditoria/WhatsApp. Os totais históricos corretos exigem captura de preço previamente ativada; pagamentos antigos continuarão estimados conforme decisão do usuário. Testes em bancos descartáveis: catálogo alterado/excluído, quantidades/múltiplos itens, mistura com legados, datas de atendimento/confirmação, filtros, nomes duplicados/alterados, precisão decimal, modo sem estrutura, falhas sem fallback, permissões e somente SELECT. Nenhum commit/push/deploy.

## Frontend - início da indicação dos limites das listas - 25/11/2026

Reservados pelo Frontend os trechos de contagem de `app/templates/admin/auditoria.html` e `app/templates/notificacoes.html`. A interface indicará quantos itens são exibidos e mostrará o limite atual ao atingi-lo (500 registros de Auditoria e 100 avisos de Notificações). O filtro de Notificações continuará agindo sobre os avisos carregados. Paginação e total geral permanecem como dependências do Backend.

## Frontend - contagens e limites de Auditoria e Notificações concluídos - 25/11/2026

Os dois templates desta reserva estão **liberados**. A Auditoria indica quantos registros são exibidos e mostra o aviso ao atingir 500. Notificações indica quantos avisos estão na lista, acompanha o filtro no mesmo ID consumido pelo JavaScript e informa o recorte de 100 avisos ao carregá-lo. O aviso descreve a capacidade da lista, sem presumir a existência de itens adicionais. Filtros, downloads, ações e rotas foram preservados. Os valores da interface refletem os limites atuais dos routers e devem acompanhar o futuro contrato de paginação.

Validação: oito renderizações Jinja2 com dados fictícios cobriram 0, 1, um abaixo do limite e o limite em cada tela. Os 26 testes JavaScript existentes passaram, incluindo os de filtragem de Notificações. A lista foi validada por renderização e testes de JavaScript isolados, sem conferência visual no navegador.

**Solicitação ao Validador · Aguardando parecer.** Conferir a correspondência dos limites com o código, o singular/plural, o recorte do filtro e a preservação do ID `notificacoes-contagem` e dos filtros/downloads de Auditoria. Paginação e total geral continuam pendentes de Backend.

## Frontend - preparação da integração visual do relatório financeiro - 25/11/2026

A próxima correção é distinguir valores registrados e estimativas de catálogo em `app/templates/estatisticas.html`. O Frontend conferiu o contexto em implementação em `app/routers/relatorios.py` e `app/services/relatorio_financeiro_service.py`. A integração no template aguarda a entrega validada do Backend.

Proposta de apresentação: no período selecionado, discriminar valores e atendimentos registrados e estimados, identificando a composição do total combinado. Na semana, no mês e no desempenho por profissional, distinguir as duas origens com os valores exatos do contexto financeiro. Identificar o modo estimado quando o histórico estiver desativado e manter profissionais distintos mesmo se tiverem nomes iguais. Preservar GET /estatisticas, filtros `tipo`, `inicio` e `fim`, ID `filtro-personalizado` e formato monetário brasileiro.

Para validação do Frontend, prever apenas estimativas, apenas registros, mistura, período vazio, valores grandes com centavos, homônimos e filtros predefinidos/personalizados. Conferir a apresentação no celular e no computador. Esta preparação não altera templates, consultas, ativação ou dados.


## Entrega Backend - consulta financeira 6.3 validada - 26/11/2026

**Backend concluído e liberado para integração do Frontend; revisão independente pendente.** Encerra a reserva de consulta iniciada em 25/11, preservando as demais entradas. Arquivos: app/routers/relatorios.py (consulta/contexto em estatisticas, autorização anterior preservada), novo app/services/relatorio_financeiro_service.py, novo tests/test_financial_reports.py; acréscimos em API_DOCUMENTATION.md e docs/HISTORICO_FINANCEIRO.md. Nenhum template/JS foi alterado pelo Backend. A apresentação visual e ativação em ambiente existente continuam pendentes.

### Contrato final para o Frontend

GET /estatisticas continua com tipo/inicio/fim, filtros inclusivos pela data do atendimento, admin/super_admin e campos de contexto anteriores. Contexto adicional financeiro:

- historico_habilitado: booleano, exclusivamente pela presença não None de app.state.registro_financeiro, como nos escritores. Sem o modo, não consulta tabelas opcionais; todos os pagamentos pagos são estimativas de catálogo.
- periodo, semana e mes: cada grupo tem registrado e estimado; cada origem contém servicos, produtos, total (Decimal) e atendimentos (int). O grupo também tem total Decimal e atendimentos int combinados. Semana/mês atuais independem do período selecionado.
- barbeiros: lista com barbeiro_id e barbeiro_nome; semana/mes possuem registrado, estimado e total como Decimal, SOMENTE serviços. IDs homônimos ficam distintos. Mudança de nome pode produzir linhas do mesmo ID com nomes históricos diferentes; identificar cada linha por ID/nome. Profissionais atuais sem receita continuam com zero. Não agrupar apenas pelo nome.

Com histórico habilitado, usa cabeçalhos imutáveis e data/identidade/nome congelados, sem consultar preços do catálogo para aqueles pagamentos. Sem cabeçalho, calcula estimativa pelo catálogo atual, incluindo quantidade de produtos. Uma consulta classifica a origem, impedindo contagem simultânea nas duas categorias. Nenhum backfill. Instante de confirmação não redefine o dia do atendimento. Alterar/excluir catálogo não modifica valores registrados; pode modificar estimativas legadas, conforme decisão do usuário.

Chaves anteriores continuam para compatibilidade: cortes_periodo, prods_periodo, total_periodo, total_semana, total_mes são floats combinados; qtd_atendimentos é int. desempenho_barbeiros permanece dicionário por nome, agora somando homônimos em vez de sobrescrever. Para precisão e identidade na nova tela, consumir financeiro diretamente, com Decimal e lista por ID/nome; não construir o detalhamento a partir dos floats antigos.

Erro real de consulta/estrutura habilitada ausente ou inconsistência encontrada retorna 503 com detail genérico: Não foi possível consultar o relatório financeiro. Tente novamente. Não há fallback silencioso ou falso faturamento zero; lista vazia legítima é 200 com zeros. A exceção chega ao get_db para rollback da sessão. Permissões/rotas de sucesso, filtros e seus formatos continuam.

**Frontend: pronto para integrar estatisticas.html.** Seguir a preparação já registrada: valores e contagens registrados/estimados no período, composição do combinado, distinção também em semana/mês/profissionais, modo estimado quando histórico ausente, homônimos distintos e formatação exata de centavos grandes pelo Decimal. Preservar filtros/IDs/names/links. Considerar nomes escapados e linhas com mesmo ID/nome histórico diferente. Testar zero legítimo, períodos sem dados, origens separadas/mistas, homônimos e precisão, no celular e computador. A integração visual é pré-requisito para ativar futuramente o modo financeiro. Não apresentar esta entrega como histórico já ativo no sistema em uso.

### Verificações executadas

Python 3.11.15/UTF-8, ASGI sem servidor/lifespan, SQLite em memória/descartável, rede externa bloqueada. Somente dados fictícios; estrutura opcional criada exclusivamente pelas fixtures descartáveis já autorizadas.

- **19 testes novos aprovados em 119,109s**, tests/test_financial_reports.py. Mistura sem dupla contagem; preços alterados e catálogo excluído; quantidades/vários serviços sem multiplicar associações; não pagos excluídos; data de confirmação diferente e data congelada; limites inclusivos, filtros e semana/mês independentes; homônimos e nome histórico; soma Decimal exata de 100000000000000000000.00, sem SUM/CAST nos snapshots; somente SELECT e estado/estoque intactos; origem inconsistente, modo sem tabelas, estrutura habilitada ausente, falha real genérica e recusa de sessões/perfis indevidos. Renderização do template atual incluída.
- **39 regressões aprovadas em 121,853s**, FinancialPaymentTests, ManagementAccessTests e AccessTests. Validados escritores opcionais/atomicidade de pagamento, contratos de gestão, relatório anterior sem histórico, filtros/totais para admin/super_admin e recusas antes dos efeitos. Não somar esses testes a execuções anteriores como cenários novos.
- Sintaxe sem imports/bytecode e whitespace dos três Python aprovados; git diff --check aprovado nos arquivos rastreados da correção. Código/contexto revisados. Avisos de depreciação Pydantic/TemplateResponse preexistentes ficaram fora do escopo. Nenhuma falha de teste exigiu mudar regras existentes nesta etapa.

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_financial_reports.py -q
.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -k '.FinancialPaymentTests.' -k '.ManagementAccessTests.' -k '.AccessTests.' -q
```

Não foram executados PostgreSQL, navegador, ensaio de carga ou suíte global nesta entrega. A consulta carrega os pagamentos dos períodos em memória; alto volume exigirá estratégia futura de agregação exata. Testes Backend não substituem revisão independente nem conferência visual após integração.

### Revisor, ativação e reversão

**Solicitação ao Validador (chat separado): aguardando parecer.** Conferir classificação sem dupla contagem, filtros por atendimento congelado, soma exata SQLite, grupos/identidades/quantidades, compatibilidade dos nomes antigos, modo sem estrutura, resposta 503 sem detalhes internos e escopo das alterações. Após Frontend integrar, conferir consumo dos Decimals e distinção visual. Registro no arquivo não dispara automaticamente outro chat.

Nada foi ativado em main/local_dev. Aplicar estrutura/ativar captura no banco existente exige autorização separada, backup verificado, FKs conferidas, todos os processos/escritores coordenados e tela integrada. Sem captura previamente ativada, os pagamentos continuam estimados; não é possível recuperar o preço realmente pago de um histórico que nunca o armazenou. Não desligar o leitor sem avaliar histórico já existente: modo ausente usa estimativas.

Rollback seletivo: reverter somente consulta/contexto desta etapa em relatorios.py e serviço/teste novos se sem consumidores, preservando a autorização anterior e outras correções; alinhar o template se já integrado. Não usar restore/reset amplo nem excluir tabelas/registros para reverter código. Incluir o novo serviço e teste no futuro checkpoint autorizado, pois o router passa a depender deles.

Nenhuma alteração de models/schemas, migrações ou banco existente, .env/credenciais, dependências, pagamento/estoque, main/local_dev, robôs, Docker ou produção. Sem WhatsApp real, stage, commit, push ou deploy. Reservas e entregas de Frontend/Revisor preservadas.

## Frontend - início da integração visual do relatório financeiro - 26/11/2026

O Backend liberou o contrato financeiro 6.3 e o usuário autorizou a próxima correção. Reservado somente `app/templates/estatisticas.html`. A tela apresentará a origem dos valores, preservará os filtros e usará os Decimals fornecidos pelo contexto, com as identidades dos profissionais preservadas. A validação usará dados fictícios nos dois modos e em larguras de celular e computador.


## Backend - início da paginação de Notificações - 26/11/2026

Usuário autorizou a próxima correção. Reserva Backend: listagem em app/services/notificacao_service.py, GETs da página/API em app/routers/notificacoes.py, novo tests/test_notifications_pagination.py e documentação API/coordenação. Preservar templates/JS das outras frentes. Auditoria será tarefa separada; não alterar banco/model/migração/.env/credenciais/produção ou métodos HTTP.

Contrato planejado: GET /notificacoes/ aceita pagina positiva (padrão 1), mantém 100 avisos por página e acrescenta contexto paginacao. GET /notificacoes/api/notificacoes aceita pagina positiva OPCIONAL: ausente mantém resposta/consulta atual do sino sem COUNT adicional; presente habilita paginação com limite atual (padrão 10, máximo 200), filtros existentes e objeto adicional paginacao. Itens conservam os 12 campos atuais. Metadados: pagina efetiva, limite, total filtrado, total_paginas (mínimo 1 inclusive vazio), tem_anterior e tem_proxima. Página acima da última será ajustada à última disponível; ordenação criada_em DESC, id DESC para desempate. Somente SELECT; contagem e lista podem variar sob alterações concorrentes, sem prometer snapshot entre requisições.

Frontend deverá aguardar contrato validado para integrar navegação. Filtro visual de lidas/não lidas continuará local à página enquanto não houver nova integração específica; não criar significado de busca global implicitamente. Ações de ler/excluir/limpar, contador compartilhado e polling do sino permanecem. Testar >100 avisos, empates, filtros, limites, ausência/presença de pagina, permissões, erros e exclusão da última página em bancos descartáveis sem rede/WhatsApp.

## Frontend - integração visual do relatório financeiro concluída - 26/11/2026

`app/templates/estatisticas.html` **liberado**. O total do período, os atendimentos, a semana, o mês e os valores de serviços por profissional usam o contexto financeiro. O período detalha serviços e produtos por origem. Com histórico habilitado, os valores registrados e estimados aparecem separados. Com histórico desativado, a tela identifica os valores como estimativas de catálogo. A lista de profissionais usa as linhas por ID e nome, preservando homônimos e nomes históricos distintos, e o contexto legado mantém compatibilidade de renderização. O template formata os Decimals diretamente, com os filtros, nomes, IDs e rota GET preservados.

Validação: seis renderizações Jinja2 com valores fictícios incluíram mistura, somente estimativas, somente registrados, vazio, legado e precisão até centavos em valores grandes. Chromium local com Tailwind 3.4.17 compilado validou quatro estados em 375, 768 e 1440 px, com abertura/fechamento do filtro personalizado e sem rolagem horizontal. Capturas móvel e desktop foram inspecionadas. As fontes de ícones externas ficaram fora da fixture. A validação não usou a aplicação com sessão real e não ativou o histórico financeiro.

**Solicitação ao Validador · Aguardando parecer.** Conferir rótulos e origem dos valores em período, semana, mês e profissionais, uso dos Decimals sem reconstrução a partir dos floats legados, contagens, identidades e filtros. A conclusão desta entrega é de apresentação; a ativação em ambiente existente segue em etapa separada do Backend.


## Entrega Backend - paginação de Notificações validada - 26/11/2026

**Backend concluído e liberado para integração do Frontend; parecer independente pendente.** Encerra a reserva anterior sem apagar entradas. Arquivos/trechos liberados: app/services/notificacao_service.py (listar_notificacoes com deslocamento opcional e desempate, novo paginar_notificacoes); app/routers/notificacoes.py (somente GET HTML/listagem API); novo tests/test_notifications_pagination.py; documentação API e esta coordenação. Ações de leitura/exclusão/limpeza, contador, criação de avisos e permissões preservados. Nenhum template/JS foi alterado pelo Backend.

### Contrato final

GET /notificacoes/ aceita pagina=1..2147483647, padrão 1, com 100 avisos por página. Contexto notificacoes/user preservado, acrescido de paginacao. GET /notificacoes/api/notificacoes aceita pagina opcional no mesmo intervalo. Sem pagina, resposta anterior exata com sucesso/notificacoes e nenhuma contagem adicional, preservando polling do sino. Com pagina, resposta acrescenta paginacao; limite continua padrão 10, de 1 a 200; apenas_nao_lidas e tipo mantêm seus filtros. Cada item conserva os 12 campos anteriores. Entradas inválidas retornam 422, mantendo autorização antes dos efeitos.

Metadados paginacao: pagina efetiva, limite, total filtrado, total_paginas (mínimo 1 inclusive vazio), tem_anterior e tem_proxima. Todos números inteiros, indicadores booleanos. Página acima da última é ajustada à última antes de calcular OFFSET. Vazio legítimo retorna pagina 1, total 0, total_paginas 1 e ambos os indicadores falsos. Ordenação criada_em DESC, id DESC: os empates de data passam a ter desempate determinístico. A assinatura posicional antiga de listar_notificacoes continua; deslocamento é keyword-only, padrão 0 e validado.

Falhas mantêm contrato: API de listagem HTTP 200 com sucesso=false/erro genérico, sem metadados falsos; HTML 500 genérico. Paginação executa somente SELECT e não envia WhatsApp. Contagem/lista não são snapshot imutável: alterações concorrentes podem mudar total ou posições entre consultas e páginas. Não prometer navegação congelada durante inserções/exclusões/leitura simultâneas. Nenhuma transação ou migração nova para impor isolamento.

**Frontend: pronto para integrar notificacoes.html.** Usar pagina efetiva e indicadores em Anterior/Próxima; distinguir quantidade visível/carregada da página versus total geral. Manter o filtro local lidas/não lidas explicitamente restrito à página, pois não foi criado filtro global HTML. Preservar IDs, seletores, botões, rotas e métodos. Após excluir/limpar, recarregar os metadados para ajustar total/última página; não deduzir total apenas removendo cards no DOM. O Backend já ajusta uma página antiga à nova última em requisição posterior. Não limitar Marcar todas, exclusão compartilhada ou contador global à página. Não acrescentar pagina no polling do sino por consequência desta integração.

A interface ainda precisa desses controles para navegar sem editar a URL; esta entrega isolada não é correção visual concluída. API_DOCUMENTATION.md contém a seção Paginação de Notificações. Auditoria permanece com limite atual e paginação pendente em tarefa separada.

### Validação executada

Python 3.11.15/UTF-8, ASGI sem servidor/lifespan, SQLite descartável em memória com 205 avisos fictícios nos testes novos e rede externa bloqueada. Sem dados reais, WhatsApp ou serviços externos.

**Lote final: 42 testes aprovados em 62,872s**, incluindo 13 novos de NotificationsPaginationTests e 29 regressões de NotificationsBackendTests, AccessTests e FrontendIntegrationTests. Não somar a primeira execução repetida como cenários adicionais.

Cobertura nova: todos os 205 IDs acessíveis sem repetição com dados estáveis e datas empatadas; três páginas e ajuste de página extrema; filtros de tipo/não lidas com total correspondente; HTML para os três perfis com contexto anterior preservado; vazio filtrado legítimo; exclusão dos últimos cinco e ajuste à página 2; parâmetros inválidos; somente SELECT/estado intacto; falha no COUNT sem falso sucesso/metadados e sem detalhes internos; sessão negada antes de query mesmo com pagina inválida; validação de chamadas diretas; ações/contador globais; API sem pagina com raiz exata e somente uma consulta, sem COUNT. Regressões cobrem ações/rollback, contratos dos 12 campos, leitura compartilhada, permissões e formulários/templates atuais.

Na primeira execução dos 13 novos testes houve uma falha na fixture de troca de perfis: cookies com escopos diferentes mantinham a sessão anterior no cliente HTTPX. Corrigida somente a limpeza dos cookies entre perfis; código da aplicação não foi alterado por essa falha. O lote final acima repetiu os 13 e passou integralmente. As mensagens de falhas simuladas no console são cenários de erro esperados. Avisos preexistentes Pydantic/TemplateResponse ficaram fora do escopo.

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -k '.NotificationsPaginationTests.' -k '.NotificationsBackendTests.' -k '.AccessTests.' -k '.FrontendIntegrationTests.' -q
```

Sintaxe dos três Python conferida sem imports/bytecode; git diff --check dos arquivos rastreados aprovado. Revisão dos trechos alterados realizada. PostgreSQL, navegador, ensaio de carga e suíte global não foram executados; a navegação visual nova ainda não existe nos templates. COUNT passa a ocorrer na página HTML e na API somente com pagina explícita; chamadas antigas do sino mantêm uma consulta de listagem.

### Revisão, riscos e reversão

**Solicitação ao Validador (chat separado): aguardando parecer.** Conferir escopo, preservação de ações/autorizações/12 campos, API sem pagina sem COUNT, contagem com os mesmos filtros, ordenação e ajuste, metadados na página e tratamento de falhas. Após integração, conferir Anterior/Próxima, estado após exclusão/limpeza, total versus filtro local e preservação do sino. Registro no arquivo não dispara automaticamente outro chat.

Rollback seletivo: retirar novo contexto/parametrização dos dois GETs, novo método e deslocamento/desempate desta entrega, preservando as correções anteriores dos arquivos. Se o Frontend já consumir paginacao, alinhar reversão dos controles. Retirar teste/documentação específicos conforme necessário; não usar restore/reset amplo. Incluir o teste novo no futuro checkpoint autorizado. Nenhuma reversão de banco é necessária.

Nenhuma alteração de model/schema, migração, banco existente, .env/credenciais, dependências, inicialização/robôs, Docker, produção, pagamentos/relatórios ou Auditoria nesta etapa. Sem WhatsApp real, stage, commit, push ou deploy. Entradas e arquivos de outras frentes preservados.

## Frontend - início da integração da paginação de Notificações - 26/11/2026

Usuário autorizou a integração liberada pelo Backend. Reservados pelo Frontend `app/templates/notificacoes.html`, `app/static/js/notificacoes_pagina.js` e os testes de página em `tests/notificacoes.test.cjs`. A página mostrará navegação, total geral e contagem local. Após exclusão/limpeza bem-sucedida, atualizará a lista e os metadados pelo GET HTML. O filtro continuará local, e o sino e as ações para toda a equipe mantêm seus contratos.


## Backend - início da paginação da Auditoria - 26/11/2026

Usuário autorizou iniciar. Reserva: app/routers/auditoria.py (GET pagina_auditoria/imports), consultas em app/services/auditoria_service.py, novo tests/test_audit_pagination.py, mock de resumo na fixture AccessTests em tests/test_auth_access.py, API_DOCUMENTATION.md e coordenação. Sem templates/JS, downloads, gravação de auditoria, permissões, banco existente, migrações, .env/credenciais ou produção. Preservar dias/acao e contadores por página; acrescentar pagina positiva, 500 registros/página, paginacao e contadores_totais do resultado filtrado. Ordenação data DESC/id DESC, página excedente ajustada à última, vazio página 1 de 1. Mesmo filtro no resumo/listagem; janela temporal existente permanece móvel por requisição. Falha real gera 500 genérico. Somente testes isolados; sem commit/push/deploy. Frontend aguarda entrega validada.


## Revisor - chat separado | Validação das entregas integradas | 26/11/2026

**Parecer.** O recorte executado passou na branch `preparacao/ambiente-seguro`. A remarcação pública agora atualiza a grade, resolvendo a limitação inicial. Resta uma divergência preexistente ao salvar. O Backend da paginação de Notificações passou nos testes. Ao fim da revisão, o Frontend já tinha iniciado a integração visual, ainda sob reserva, assim como o Backend da paginação de Auditoria.

**Achado de gravidade média · Backend · preexistente, confirmado por leitura.** Em `app/routers/cliente_publico.py:313` e `:368`, os GETs recusam uma origem cujo horário passou. Em `:446` e `:468`, o POST relê a origem sob bloqueio, recusa pagamento e valida o destino, sem reavaliar a hora original. Uma página aberta antes do atendimento pode, após passar esse horário e com destino ainda disponível, salvar a remarcação. O POST do último commit também carecia dessa verificação. Recomenda-se alinhar a guarda do POST à dos GETs sob o bloqueio, no mesmo fuso, e testar que a recusa preserva a reserva quando o horário original passa entre consulta e envio. Encaminhamento ao Backend pendente de implementação autorizada.

**Revisão estática.** A consulta da remarcação verifica a origem e exclui apenas a própria reserva. O JS invalida a grade ao consultar, descarta respostas abortadas e só habilita o POST com uma escolha atual. Meus agendamentos mantém Pago e ações para reservas futuras sem pagamento. A Agenda transporta os filtros de origem nos dois layouts e mantém os campos da reserva independentes, inclusive no modo Todos. O relatório distingue registros e estimativas, usa datas congeladas e Decimal, mantém filtros e identifica profissionais por ID/nome. O sino mantém botões, Escape e restauração do foco. Os limites de 100 e 500 correspondem ao código revisado, com contagens e filtro local. A API paginada de Notificações aplica o mesmo filtro no total e na lista, desempata por ID e mantém a chamada do sino sem COUNT.

**Testes executados.** **87 testes Python aprovados em 162,246 s**, nas classes `AgendaReturnParametersTests`, `AgendaReturnContextTests`, `CustomerEditAvailabilityTests`, `FinancialReportTests`, `LegacyFinancialReportTests` e `NotificationsPaginationTests`. ASGI isolado, SQLite descartável e rede bloqueada pelas fixtures. A tentativa restrita inicial encontrou o interpretador fora do workspace inacessível e o lote autorizado cobriu as suítes. **27 testes JavaScript aprovados** com `node --test tests/notificacoes.test.cjs` na repetição após atualização concorrente do Frontend. `node --check app/static/js/horarios_edicao_cliente.js` e `git diff --check` passaram. Nenhum teste de navegador, leitor de tela, PostgreSQL ou suíte global nesta revisão. Testes do Chromium citados nas entregas são evidência anterior do Frontend.

**Encaminhamento ao Frontend.** Aguardar a conclusão da integração visual em curso para validar navegação, total versus filtro local, atualização após exclusão/limpeza e preservação do sino. A ativação do histórico financeiro e a nova paginação de Auditoria continuam em tarefas próprias. Incluir módulos, assets e testes novos pertinentes no checkpoint autorizado.

## Frontend - paginação de Notificações integrada - 26/11/2026

`app/templates/notificacoes.html`, `app/static/js/notificacoes_pagina.js` e os trechos de teste desta reserva estão **liberados**. A listagem distingue o total geral do contador que acompanha o filtro local. Anterior e Próxima usam a página efetiva e os indicadores do Backend. As ações de leitura e limpeza globais, os seletores e o polling do sino permanecem com seus contratos atuais.

Após exclusão ou limpeza confirmada, a página recarrega o GET HTML para receber os novos itens, total e página efetiva. A nova renderização ajusta a URL quando a página anterior deixa de existir e restaura o filtro local e a confirmação da ação para aquele recarregamento. Erro ou cancelamento da ação conserva a página.

**Validação do Frontend.** Passaram 27 testes Node, 13 testes de paginação em ASGI e SQLite em memória, e seis cenários de navegação em Jinja2, incluindo última página ajustada e lista vazia. Chromium local com dados fictícios e Tailwind 3.4.17 confirmou o filtro, total, links visíveis e página ajustada em 375 e 1440 px. Nenhuma sessão real, aplicação com servidor ou integração externa foi usada nos testes. O `git diff --check` dos arquivos novos não apontou ao conteúdo, apenas ao aviso de normalização LF/CRLF.

**Resposta e solicitação ao Validador · Aguardando parecer.** A integração em curso mencionada no parecer anterior foi concluída. Conferir Anterior/Próxima, total versus filtro local, efeitos de excluir/limpar e preservação do sino. O achado sobre o POST de remarcação fica com o Backend, conforme o parecer anterior. A paginação da Auditoria continua em implementação pelo Backend.


## Entrega Backend - paginação da Auditoria validada - 26/11/2026

**Backend concluído; Frontend liberado para integrar; revisão independente pendente.** Encerra a reserva anterior sem apagar histórico. Arquivos: app/routers/auditoria.py (somente imports e pagina_auditoria), app/services/auditoria_service.py (filtros/consultas; registrar_auditoria intacto), novo tests/test_audit_pagination.py, fixture AccessTests em tests/test_auth_access.py e documentação API/coordenação. Templates/JS, downloads e autorização não foram editados pelo Backend.

### Contrato entregue ao Frontend

GET /auditoria mantém dias (padrão 7, 1..90), acao opcional e permissões admin/super_admin, com recepção recusada. Novo pagina (1..2147483647, padrão 1) e 500 registros por página. Ordenação criada_em DESC/id DESC. Página excedente ajustada à última antes de calcular OFFSET. Vazio é página 1 de 1, total 0, sem anterior/próxima. Entrada inválida retorna 422, autorização permanece antes de consultas/efeitos.

Contextos anteriores registros/dias/acao/contadores/tz_br/request preservados. contadores continua descrevendo SOMENTE a página exibida. Novo contadores_totais: dicionário ação/quantidade no resultado completo filtrado. Novo paginacao: pagina efetiva, limite=500, total, total_paginas (mínimo 1), tem_anterior, tem_proxima; números inteiros/indicadores booleanos. O total resulta da soma dos grupos do resumo, não do comprimento da página. buscar_auditoria mantém argumentos posicionais, com deslocamento keyword-only opcional 0; resumir_auditoria usa o mesmo helper de filtros de datas inclusivas/acao/agendamento_id, sem limitar à página. Nenhuma mudança dos nomes/formato dos registros persistidos.

**Frontend: pronto para integrar admin/auditoria.html.** Adicionar navegação e total usando paginacao. Preservar dias/acao nos links com query codificada; trocar filtros deve iniciar na página 1. Diferenciar quantidade exibida, total filtrado e contadores da página versus contadores_totais. Preservar IDs, nomes, formulário, detalhes dos registros e downloads. Atualizar o aviso do limite para explicar páginas em vez de sugerir que o histórico termina em 500. Não trocar o significado dos contadores existentes sem rótulos claros. A consulta Backend isolada não cria navegação visual; integração do template permanece pendente.

As duas consultas e requisições não são snapshot congelado: a janela temporal atual é recalculada em America/Sao_Paulo como antes e alterações concorrentes podem mudar total/posições. Não foi alterada a política de fuso ou retenção. Falhas do resumo ou listagem respondem 500 com detail genérico Não foi possível carregar a auditoria., sem SQL/detalhes internos nem falso vazio. Exceção alcança get_db para rollback da sessão. Serviço de consulta não dá commit e não escreve.

### Verificações e resultados

**28 testes aprovados em 23,438s**, incluindo 13 novos AuditPaginationTests e 15 regressões AccessTests/FrontendIntegrationTests. Python 3.11.15/UTF-8, ASGI sem servidor/lifespan, SQLite em memória e rede bloqueada. Fixtures novas contêm 1005 registros fictícios, sem dados reais. Nenhuma falha no lote.

Cobertura nova: navegação dos 1005 IDs sem repetição em dados estáveis e datas empatadas; três páginas, última parcial e ajuste de página extrema; contadores por página distintos dos totais; filtro de ação/contagem consistente; datas de limite inclusivas e futuro/fora da janela excluídos; preservação do filtro agendamento_id e assinatura posicional do serviço; somente dois SELECTs e registros intactos; vazio legítimo; validação de pagina/dias/deslocamento; admin/super_admin versus recepção e sessões públicas antes dos efeitos; falhas de resumo/lista genéricas. Regressões confirmam autorização, download sem arquivo e formulários/templates anteriores.

A fixture AccessTests recebeu apenas AsyncMock da nova consulta de resumo, limpeza correspondente e assert_not_awaited nas recusas. Isso preserva o teste que usa objeto de banco fictício e verifica a autorização sem consultas reais; a nova consulta SQL foi exercitada pelos testes descartáveis, não apenas pelo mock. Nenhuma guarda de autorização foi removida ou enfraquecida.

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -k '.AuditPaginationTests.' -k '.AccessTests.' -k '.FrontendIntegrationTests.' -q
```

Compilação dos quatro Python conferida sem imports/bytecode; whitespace do novo teste e git diff --check dos arquivos rastreados aprovados. Revisão dos trechos realizada; registrar_auditoria e baixar_log preservados. PostgreSQL, navegador, carga e suíte global não foram executados. Avisos preexistentes Pydantic/TemplateResponse permanecem fora do escopo. Os testes de HTML usam o template atual, não uma integração de paginação ainda não implementada.

### Revisão, próximas pendências e reversão

**Solicitação ao Validador (chat separado): aguardando parecer desta entrega.** Conferir filtros compartilhados, resumo/contagem, limites/ajuste/desempate, preservação de contadores, autorização/download, somente SELECT e erros genéricos; após Frontend integrar, validar links com filtros e indicação de total/página. O parecer anterior não cobre esta nova implementação. Registro no arquivo não notifica automaticamente outro chat.

Recebido o achado médio preexistente do Revisor sobre POST de remarcação pública aceitar origem cujo horário passou após abrir a tela. Recomendação de próxima correção: revalidar origem sob bloqueio no POST, alinhando o fuso/guarda dos GETs, com teste de passagem do tempo entre consulta/envio e reserva intacta na recusa. Nenhum arquivo da área pública foi editado por consequência deste achado nesta etapa; permanece tarefa separada a autorizar. Também reconhecida a integração visual de paginação de Notificações concluída pelo Frontend; não a tratar como ainda em desenvolvimento.

Rollback seletivo: retirar apenas resumo/paginação/contextos/consulta com deslocamento desta entrega, mantendo autorização e correções anteriores; retirar o mock correspondente se o resumo deixar de ser usado. Alinhar o template caso já integrado. Não usar restore/reset amplo e não remover registros/tabelas. Novo teste e fixture não rastreada devem acompanhar o futuro checkpoint autorizado. Sem rollback de banco necessário.

Nenhuma alteração de model/schema, migração, banco existente, .env/credenciais, dependências, gravação de auditoria, pagamentos, inicialização, Docker, produção ou WhatsApp. Sem stage, commit, push ou deploy. Informações e reservas de outras frentes preservadas.


## Revisor - chat separado | Paginação de Notificações no Frontend | 26/11/2026

**Aprovada no recorte verificado, sem achado que exija correção.** Na branch `preparacao/ambiente-seguro`, `app/templates/notificacoes.html:19` apresenta a contagem local separada do total e, nas linhas 35–45, usa a página efetiva e os indicadores do Backend para Anterior/Próxima. O filtro continua restrito aos itens carregados. Em `app/static/js/notificacoes_pagina.js:36`, `:54`, `:85` e `:98`, excluir ou limpar com sucesso recarrega o GET, restaura filtro e confirmação e ajusta a URL à página efetiva. A listagem do sino continua sem `pagina` em `app/static/js/notificacoes.js:130`. A leitura global mantém o mesmo caminho.

**Testes do Revisor.** Os 27 testes Node passaram, incluindo exclusão, cancelamento, falhas simuladas, limpeza, restauração de filtro e ajuste da URL. A sintaxe do JS e `git diff --check` passaram; os três arquivos novos foram também conferidos quanto a espaços no fim de linha. As verificações de navegador, Jinja2 e ASGI da entrega constam como evidência anterior. Esta rodada não repetiu essas verificações.

**Encaminhamento.** Frontend e Backend podem considerar concluído o parecer desta integração. Incluir o template, o JS e o teste novos junto ao conjunto de Notificações no checkpoint autorizado. A entrega de Auditoria é independente deste parecer.


## Revisor - chat separado | Conferência complementar do Frontend | 26/11/2026

Na branch `preparacao/ambiente-seguro`, conferi os menus desktop e móvel, os atalhos de gestão e os avisos de retorno da Agenda e de Clientes. As condições dos menus estão alinhadas às permissões conferidas: Configurações e Perfil para admin, e Auditoria e gestão para admin/super_admin. Os avisos conferidos consomem as mensagens produzidas pelos redirecionamentos atuais.

**Achado baixo · Frontend · limitação preexistente de acessibilidade.** Em `app/templates/base.html:40` e `:69`, os submenus Pessoas e Gestão aparecem via hover ou foco dentro do grupo. A inclusão de `group-focus-within` nesta branch permite alcançar os links por Tab. Os botões ainda não comunicam o estado expandido nem oferecem abertura e recolhimento explícitos por teclado. Um usuário pode chegar aos links por foco, mas o botão não informa o estado do submenu. Recomenda-se coordenar o comportamento de abertura, fechamento e foco, com `aria-expanded` sincronizado à visibilidade real e validação por teclado. Prioridade baixa, sem bloqueio para a demonstração do fluxo principal.

**Auditoria · integração visual pendente.** O contrato de paginação está documentado pelo Backend. Em `app/templates/admin/auditoria.html:68`, a tela ainda indica a quantidade exibida e o limite de 500, sem consumir `paginacao` ou `contadores_totais`. É a etapa de integração já registrada. Ao entregar, Frontend deve preservar dias/acao na navegação e distinguir o total filtrado dos contadores da página. O parecer de Notificações permanece concluído no recorte anterior. A tarefa de Backend em finalização ficou fora desta conferência.

**Verificações do Revisor.** Os 27 testes Node passaram, todos os arquivos em `app/static/js` passaram em `node --check` e `git diff --check` passou nas alterações rastreadas. A conferência de menus, avisos e Auditoria foi estática, sem nova execução no navegador ou suíte Python. Registro somente por acréscimo.


## Backend - início da guarda temporal no POST público de remarcação - 26/11/2026

Usuário autorizou corrigir o achado do Revisor. Reserva: somente cliente_editar_agendamento_action em app/routers/cliente_publico.py, novo tests/test_customer_edit_time_guard.py e documentação API/coordenação. Git, consumidores, locks e regras dos GETs conferidos. Sem templates/JS, geradores, helper de bloqueio, cancelamento, área administrativa, modelos/banco existente, migrações, .env/credenciais ou produção.

Plano: após bloqueio/releitura/posse e guarda de pago, localizar data/hora original em America/Sao_Paulo e comparar com agora obtido depois do bloqueio. Reproduzir a comparação estrita < dos GETs (igualdade exata não é regra nova de recusa). Origem passada: rollback e mesmo destino/mensagem do GET de edição para meus-agendamentos; recusar antes de validar/aplicar destino, serviços ou lembretes/notificações. Preservar os retornos prioritários de não encontrado/pago. Testes isolados de tela/consulta abertas antes e envio depois, espera no bloqueio, fuso UTC/São Paulo, limites temporais, sucessos e imutabilidade na recusa. Sem WhatsApp/rede reais, servidor, commit/push/deploy.


### Ajuste de teste necessário durante a guarda temporal - 26/11/2026

O lote de 68 cenários confirmou os oito testes novos, mas encontrou uma falha em PaidBookingLockTests.test_unpaid_booking_still_has_actions_and_can_be_deleted: esperava href terminado no ID, sem a query de retorno já integrada anteriormente pelo Frontend. Ampliada a reserva somente para cinco assertivas dos dois testes de links de cards pagos/não pagos em tests/test_auth_access.py. Usar regex do atributo href com ID exato e query opcional, tanto para presença quanto ausência, sem alterar regras da aplicação ou enfraquecer bloqueio de pagos. Git status conferido; nenhum template será alterado para satisfazer a expectativa antiga. Repetir classe afetada e os novos testes após esse ajuste.


## Entrega Backend - guarda temporal do POST público corrigida - 26/11/2026

**Correção implementada e validada pelo Backend; confirmação independente do Revisor pendente.** Encerra a reserva e trata o achado médio do parecer anterior sobre remarcação pública após passar o início original. Mudanças de aplicação restritas a oito linhas inseridas em cliente_editar_agendamento_action, app/routers/cliente_publico.py. Novo tests/test_customer_edit_time_guard.py, cinco assertivas de links em PaidBookingLockTests de tests/test_auth_access.py e acréscimos API/coordenação. Sem templates/JS ou outros fluxos alterados.

Após o bloqueio existente e releitura da origem do cliente, mantém prioridade de não encontrado/pago. Localiza data/hora ORIGINAL em America/Sao_Paulo e obtém agora após o bloqueio. Se inicio_original < agora, faz rollback e retorna 303 para /cliente/meus-agendamentos?erro=Este+agendamento+não+pode+ser+editado, exatamente o destino/mensagem já usados pelo GET de edição. Não altera data/hora/profissional/duração/serviços/produtos/estoque/flags/lembretes nem cria aviso/auditoria ou dispara WhatsApp na recusa. A validação ocorre antes de aplicar destino e serviços; um destino futuro livre não autoriza editar origem passada.

Conserva a comparação estrita dos GETs: igualdade exata não recebeu regra nova de recusa. Origens futuras continuam editáveis conforme as validações existentes. Não alterou helper de bloqueio, geradores, autenticação/posse, POST administrativo ou cancelamento. O caminho público continua POST com os mesmos campos e retornos de sucesso/pago/ausente anteriores. O mecanismo de lock SQLite mantém seu UPDATE id=id existente; a recusa nova faz rollback para liberar a transação, sem fingir que todo esse fluxo é somente SELECT.

### Reprodução e validação

Antes da correção, um teste isolado reproduziu o defeito: GET da tela e disponibilidade abertos em 08:59:59 São Paulo, destino futuro 10h disponível, POST em 09:00:01 com origem 09h; o código anterior respondeu sucesso e gravou remarcação. O teste de recusa falhou como esperado (1 teste em 2,777s), com todos os dados/serviços fictícios e banco descartável.

Após inserir a guarda, lote de **68 testes em 144,243s**: **67 passaram**, inclusive os oito novos e regressões da disponibilidade/validação pública/contratos; uma falha foi a expectativa antiga de href sem query em test_unpaid_booking_still_has_actions_and_can_be_deleted, já incompatível com o retorno à Agenda integrado em etapa anterior. Não foi regressão da aplicação causada pela guarda. Atualizadas somente cinco assertivas dos cards pagos/não pagos para href com ID exato e query opcional, melhorando também a verificação de ausência das ações quando há filtros. Nenhum template foi modificado para contornar o teste.

**Lote final direcionado: 19 testes aprovados em 25,621s**, classes CustomerEditTimeGuardTests (8 novos), PaidBookingLockTests e BookingRescheduleRedirectTests. Repetiu a classe afetada e os testes da guarda após o ajuste. As demais classes do lote de 68 já haviam passado com o mesmo código de aplicação e não foram repetidas sem necessidade. Não somar execuções repetidas como novos cenários nem afirmar que a primeira execução de 68 passou integralmente.

Cobertura nova: tela e consulta abertas antes/envio depois; relógio avança durante o bloqueio real antes da releitura/guarda; origem em dia passado com destino futuro válido; um microssegundo após o início; origem futura permitida; igualdade exata alinhada ao GET; pago passado mantém mensagem prioritária; origem de outro cliente mantém não encontrado. Instantes UTC são convertidos para São Paulo (12h UTC = 09h local). Nas recusas, comparação completa de linhas de agendamentos, associações de serviços/produtos, estoque, avisos e auditoria confirmou estado intacto, incluindo flags de lembretes inicialmente verdadeiras. Mocks de aviso interno/envio de alteração não foram aguardados. Sucessos confirmaram a remarcação e os efeitos anteriores, sem rede real.

Comandos:

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_customer_edit_time_guard.py -k stale_form -q
.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -k '.CustomerEditTimeGuardTests.' -k '.CustomerEditAvailabilityTests.' -k '.PublicAvailabilityTests.' -k '.BookingRescheduleRedirectTests.' -k '.PaidBookingLockTests.' -k '.FrontendIntegrationTests.' -q
.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -k '.CustomerEditTimeGuardTests.' -k '.PaidBookingLockTests.' -k '.BookingRescheduleRedirectTests.' -q
```

Python 3.11.15/UTF-8; ASGI sem servidor/lifespan, SQLite em memória e rede bloqueada. Nenhum banco existente/WhatsApp real. Sintaxe de router/testes e whitespace do novo teste conferidos sem imports/bytecode; git diff --check dos rastreados aprovado. A guarda de edição confirmou que removendo apenas o bloco inserido o texto anterior do router permanece igual. Sem PostgreSQL, navegador ou suíte global; espera no bloqueio foi simulada ao redor do helper real, não certifica contenção PostgreSQL nova. Avisos de depreciação preexistentes mantidos fora do escopo.

### Encaminhamento e limites

**Revisor (chat separado): confirmar resolução do achado médio.** Conferir posição da guarda após lock/releitura/posse/pago, instante agora após espera, comparação/fuso iguais aos GETs, rollback/imutabilidade e ausência de efeitos colaterais na recusa. Os resultados acima são do Backend e não substituem parecer independente. Registro no arquivo não desperta automaticamente outro chat.

Frontend: nenhuma mudança necessária por esta guarda; o destino usa o aviso existente de Meus agendamentos. Integração de paginação da Auditoria e acessibilidade dos submenus citadas pelo Revisor permanecem tarefas separadas, sem correção incidental aqui. Não foi ativado histórico financeiro ou WhatsApp durável.

Rollback seletivo: retirar somente as oito linhas da guarda e o teste/documentação próprios, preservando todas as correções anteriores no router. As assertivas de links corrigidas são compatíveis com a navegação atual e não precisam ser desfeitas por um rollback exclusivo da guarda. Não usar restore/reset amplo, nem reverter banco. Novo teste deve acompanhar o futuro checkpoint autorizado.

Nenhuma alteração de model/schema, migração, banco existente, .env/credenciais, dependências, inicialização, Docker, produção ou envio real. Sem stage, commit, push ou deploy. Informações e reservas de outras frentes preservadas.


## Revisor - chat separado | Validação da guarda de remarcação e da paginação de Auditoria | 26/11/2026

**Guarda temporal da remarcação pública aprovada.** Encerrado o achado de gravidade média do parecer anterior. Em `app/routers/cliente_publico.py:422`, o POST primeiro obtém o bloqueio e relê a reserva do cliente. Apenas depois das guardas de inexistência e pagamento, em `:449`, compara o início original com o relógio atual em America/Sao_Paulo, usando a mesma comparação estrita dos GETs. Na recusa, faz rollback e retorna 303 para Meus agendamentos com o aviso existente, antes de aplicar destino e serviços ou disparar avisos. Os testes conferiram a passagem do horário com formulário antigo, a espera simulada em torno do bloqueio real, a igualdade exata, as prioridades de erro e a preservação do estado na recusa. As assertivas corrigidas dos links mantêm ID exato e aceitam o contexto de navegação opcional.

**Paginação de Auditoria no Backend aprovada no recorte.** Em `app/routers/auditoria.py:35` e `app/services/auditoria_service.py:91`, resumo e lista usam os mesmos filtros e a mesma janela. A listagem ordena por data e ID decrescentes, limita a 500 itens e ajusta a página pedida antes do deslocamento. Totais filtrados e contadores da página são entregues separadamente. Falha de consulta retorna 500 genérico. A autorização de admin/super_admin e a rota de download conferidas permanecem. A janela e os resultados entre interações seguem sujeitos a alterações concorrentes, conforme a entrega. A integração de Anterior/Próxima e dos totais filtrados permanece com o Frontend.

**Verificações independentes.** Na branch `preparacao/ambiente-seguro`, passaram **47 testes em 42,220 s**, nas classes AuditPaginationTests, CustomerEditTimeGuardTests, PaidBookingLockTests, BookingRescheduleRedirectTests, AccessTests e FrontendIntegrationTests. ASGI isolado, SQLite descartável, sem lifespan e com rede bloqueada pelas fixtures. A tentativa restrita inicial não acessou o interpretador fora do workspace. O lote autorizado executou todos os testes selecionados. `git diff --check` passou. PostgreSQL, navegador e suíte global ficaram fora do recorte.

**Coordenação.** Backend pode dar por validada a correção da guarda e o contrato de Auditoria no recorte acima. Frontend deve integrar a navegação mantendo dias/acao e distinguir contagem por página de total filtrado. No checkpoint autorizado, incluir os testes novos junto ao código correspondente. Registro por acréscimo exclusivo neste documento.


## Resumo executivo da coordenação — 26/11/2026

A branch local `preparacao/ambiente-seguro` concentra as entregas de Backend e Frontend. **A próxima entrega disponível para o Frontend é a paginação da Auditoria.** A paginação de Notificações e a guarda temporal de remarcação foram concluídas e aprovadas pelo Revisor no recorte testado. O relatório financeiro já apresenta a distinção entre valores registrados e estimados. A ativação da captura histórica e do WhatsApp durável em ambiente existente segue pendente.

### Estado das frentes

| Frente | Estado em 26/11 | Resultado ou dependência |
| --- | --- | --- |
| Acesso e permissões | Implementados e validados | O acesso público usa telefone e ano de nascimento, com sessão de cliente verificada. O cadastro conserva a data completa. Menus e atalhos seguem as permissões existentes de `admin`, `super_admin` e `recepcao`. A decisão de gestão dá a `admin` e `super_admin` acesso a Barbeiros, Serviços, Produtos e Relatórios. Configurações e Perfil seguem exclusivos de `admin`. |
| Jornada pública do cliente | Integrada | Agendamento, remarcação e Meus agendamentos revisados. A remarcação atualiza vagas ao trocar data, profissional ou serviços. O POST revalida a origem sob bloqueio e recusa o salvamento quando o horário original já passou, com guarda aprovada pelo Revisor. Avisos de erro acessíveis, rótulos Agendado/Horário passado/Pago e ações conforme o estado foram entregues. |
| Agenda e pagamento administrativos | Integrados | Criação e edição consultam vagas dinamicamente. A recepção e a administração mantêm a flexibilidade de horário aprovada, com regras de conflito e duração. Ajustes de concorrência, pagamento e estoque foram verificados em isolamento. Links e formulários retornam aos filtros de origem, incluindo a opção Todos, e a Agenda mostra avisos de sucesso. |
| Cadastros, navegação e telas administrativas | Integrados | Busca, paginação e visitas históricas de clientes entregues. A contagem considera os agendamentos registrados e não mede comparecimento. Barbeiros, Serviços, Produtos, Central de Gestão, Configurações, Perfil e página inicial passaram por revisão visual. Avisos de cadastro e confirmações de exclusão de Serviços e Produtos foram ajustados. A revisão complementar identificou uma melhoria pendente nos submenus Pessoas e Gestão. |
| Feriados e Bloqueios | Integrados e validados | Tela ativa para `admin` e `super_admin`. A remoção usa GET para confirmação e POST protegido por CSRF. O formulário aceita os turnos personalizados previstos no contrato. |
| Notificações | Integradas e aprovadas pelo Revisor | Página, sino acessível, filtro da página, total geral, Anterior/Próxima e recarga após exclusão ou limpeza entregues. O sino usa a listagem sem paginação. As ações compartilhadas e o contador geral seguem com o alcance original. |
| Auditoria | Backend validado e aprovado. Frontend liberado | Tela Jinja2 responsiva e downloads já entregues. O Backend fornece `paginacao`, `contadores` por página e `contadores_totais` do resultado filtrado. O template ainda mostra a contagem local e o aviso de até 500. Falta integrar navegação e totais mantendo `dias` e `acao`. |
| Histórico financeiro, etapas 6.1–6.3 | Estrutura, captura opcional, consulta e tela entregues | A estrutura foi testada em bancos descartáveis. Quando habilitada, a captura registra preços e itens na transação do pagamento. O relatório usa Decimal e discrimina valores registrados e estimativas, inclusive por profissional. A apresentação foi conferida pelo Frontend e inspecionada pelo Revisor. A ativação em banco existente depende de autorização própria. Pagamentos sem registro histórico continuam estimados pelo catálogo atual. |
| WhatsApp, etapas 5.1–5.3 | Modo durável implementado e validado em isolamento | A estrutura, os produtores, o worker e os estados/ações manuais de aniversários estão preparados. A Agenda consome os estados do modo opcional. O fluxo normal permanece no modo legado. A simulação durável e o teste real único na Evolution local, com recebimento confirmado, foram verificações separadas. |
| Fila de espera | Fluxo público e telas revisados | Aceite, recusa e oferta indisponível têm rotas e telas do fluxo público. A revisão não confirmou início automático da cascata nas rotas ativas. A fila manual permanece fora do registro atual da aplicação. |
| Ambiente local, revisão e checkpoint | Preparação local e verificações direcionadas registradas | Há inicializadores isolados, uma jornada ASGI aprovada com 14 pontos e regras de exclusão de artefatos locais no Git e no contexto Docker. O workflow de Fly.io continua manual. O inventário abaixo inclui código, assets e testes novos necessários ao checkpoint, que segue sem stage ou commit nesta branch de trabalho. |

### Próximos passos e responsáveis

1. **Frontend — Auditoria.** Integrar `paginacao` e `contadores_totais` ao template. Preservar `dias` e `acao` nos links, voltar à primeira página ao mudar filtros, identificar contagens da página e totais filtrados e conferir o layout no celular e no computador. Registrar a entrega para o Validador.
2. **Frontend — submenus.** Tratar a pendência de acessibilidade de Pessoas e Gestão após a Auditoria. Coordenar abertura e fechamento por teclado, sincronização de `aria-expanded` e retorno de foco. O Revisor classificou o achado como baixo.
3. **Backend e Frontend — operações destrutivas.** Definir e autorizar separadamente a transição dos GETs que removem ou cancelam para confirmação e POST protegido, segundo o padrão de Bloqueios. A interface será integrada depois do contrato. O fluxo atual de pagamento e suas proteções devem ser preservados.
4. **Usuário e Backend — decisões de Configurações e Perfil.** Definir o comportamento de `intervalo_minutos`, que recebe 30 no salvamento quando ausente, e a função esperada de `msg_confirmacao` e `admin_login`. A interface seguirá a decisão funcional.
5. **Validador e frentes responsáveis — fechamento local.** Conferir a integração visual da Auditoria e os pontos que ainda precisam de uma sessão no localhost ou leitor de tela. Para um checkpoint autorizado, revisar o conjunto de arquivos rastreados e novos juntos. Tratar a revisão de credenciais versionáveis com o usuário antes de qualquer publicação, preservando a decisão de manter as credenciais atuais no lugar.
6. **Backend e usuário — ativações opcionais.** Planejar separadamente, com autorização, backup e validação dos escritores, a captura financeira e o WhatsApp durável em ambiente existente. A fila automática, quando retomada, precisa de escopo e verificação próprios.

### Evidência de validação

O parecer mais recente aprovou **47 testes Python direcionados** em ASGI com SQLite descartável e rede bloqueada para a guarda de remarcação, a paginação de Auditoria e regressões relacionadas. O parecer de Notificações aprovou **27 testes JavaScript** e usa as verificações de Jinja2, Chromium e ASGI da entrega como evidência complementar. As demais suítes e verificações em PostgreSQL descartável constam nas entregas específicas. As execuções têm coberturas sobrepostas e devem ser lidas separadamente. A consolidação atual conferiu o Git, os contratos e as entradas registradas, sem repetir testes ou iniciar serviços.

### Inventário completo dos arquivos pendentes no Git

Instantâneo de 26/11/2026, branch `preparacao/ambiente-seguro`, HEAD `9306490`. **51 rastreados modificados e 57 novos ainda não rastreados**, totalizando **108 arquivos pendentes**, com índice vazio. A lista inclui `docs/COORDENACAO_AGENTES.md`, que já constava como novo antes deste resumo.

#### Rastreado e modificado

- **Ambiente, orientações e workflow (3)** — `.dockerignore`, `.github/workflows/fly-deploy.yml`, `.gitignore`.
- **Documentação (1)** — `API_DOCUMENTATION.md`.
- **Backend (20)** — `app/main.py`, `app/models/agendamento.py`, `app/routers/admin_bloqueios.py`, `app/routers/agenda.py`, `app/routers/api_agendamentos.py`, `app/routers/api_clientes.py`, `app/routers/auditoria.py`, `app/routers/cadastros.py`, `app/routers/cliente_publico.py`, `app/routers/fila_espera.py`, `app/routers/notificacoes.py`, `app/routers/relatorios.py`, `app/services/admin_service.py`, `app/services/agendamento_service.py`, `app/services/auditoria_service.py`, `app/services/fila_inteligente_service.py`, `app/services/notificacao_service.py`, `app/services/reminder_service.py`, `app/services/whatsapp_service.py`, `app/utils/horarios.py`.
- **Frontend (27)** — `app/static/js/notificacoes.js`, `app/templates/admin/barbeiros.html`, `app/templates/admin/bloqueios.html`, `app/templates/admin/configuracoes.html`, `app/templates/admin/gestao_completa.html`, `app/templates/admin/perfil.html`, `app/templates/administrador/produtos.html`, `app/templates/administrador/servicos.html`, `app/templates/agendamentos/agendamentos.html`, `app/templates/agendamentos/confirmar_pagamento.html`, `app/templates/agendamentos/editar_agendamento.html`, `app/templates/base.html`, `app/templates/cliente/acesso.html`, `app/templates/cliente/agendar.html`, `app/templates/cliente/base_cliente.html`, `app/templates/cliente/cadastro.html`, `app/templates/cliente/editar_agendamento.html`, `app/templates/cliente/meus_agendamentos.html`, `app/templates/clientes/cadastrar_cliente.html`, `app/templates/clientes/editar_cliente.html`, `app/templates/clientes/lista_clientes.html`, `app/templates/estatisticas.html`, `app/templates/fila_espera/confirmar.html`, `app/templates/fila_espera/ja_respondido.html`, `app/templates/home.html`, `app/templates/login.html`, `app/templates/marcar_horario.html`.

#### Novo e ainda não rastreado

- **Ambiente, orientações e workflow (5)** — `AGENTS.md`, `DESENVOLVIMENTO_LOCAL.md`, `GEMINI.md`, `local_automacoes.py`, `local_dev.py`.
- **Documentação (3)** — `docs/COORDENACAO_AGENTES.md`, `docs/ENVIOS_WHATSAPP.md`, `docs/HISTORICO_FINANCEIRO.md`.
- **Backend (14)** — `app/core/auth.py`, `app/core/cliente_auth.py`, `app/models/envio_whatsapp.py`, `app/models/pagamento_registrado.py`, `app/services/automacao_whatsapp_service.py`, `app/services/coordenacao_agenda.py`, `app/services/envio_whatsapp_service.py`, `app/services/origem_whatsapp_service.py`, `app/services/registro_financeiro_service.py`, `app/services/relatorio_financeiro_service.py`, `app/services/resultado_whatsapp.py`, `app/services/worker_whatsapp_service.py`, `app/utils/intervalos_agenda.py`, `app/utils/retorno_agenda.py`.
- **Frontend (7)** — `app/static/js/horarios_admin.js`, `app/static/js/horarios_edicao_cliente.js`, `app/static/js/notificacoes_pagina.js`, `app/templates/admin/auditoria.html`, `app/templates/agendamentos/grade_horarios_admin.html`, `app/templates/cliente/aviso_erro_agendamento.html`, `app/templates/notificacoes.html`.
- **Scripts de migração (3)** — `migrar_envios_whatsapp.py`, `migrar_historico_financeiro.py`, `migrar_lembrete_24h.py`.
- **Testes e executor (25)** — `tests/notificacoes.test.cjs`, `tests/run_postgresql_validation.py`, `tests/test_admin_availability.py`, `tests/test_admin_edit_availability.py`, `tests/test_agenda_return_context.py`, `tests/test_audit_pagination.py`, `tests/test_auth_access.py`, `tests/test_blocks_backend.py`, `tests/test_cross_date_booking.py`, `tests/test_customer_auth.py`, `tests/test_customer_edit_availability.py`, `tests/test_customer_edit_time_guard.py`, `tests/test_customer_list.py`, `tests/test_financial_payment.py`, `tests/test_financial_reports.py`, `tests/test_financial_structure.py`, `tests/test_frontend_integration.py`, `tests/test_local_environment.py`, `tests/test_management_access.py`, `tests/test_notifications_backend.py`, `tests/test_notifications_pagination.py`, `tests/test_whatsapp_outbox.py`, `tests/test_whatsapp_producers.py`, `tests/test_whatsapp_simulation.py`, `tests/test_whatsapp_transport.py`.

A única edição deste resumo é o acréscimo ao final do arquivo de coordenação. [Histórico financeiro](HISTORICO_FINANCEIRO.md) · [Envios de WhatsApp](ENVIOS_WHATSAPP.md) · [Contratos da API](../API_DOCUMENTATION.md)


## Resumo executivo consolidado - 26/11/2026

### Situação geral e referência deste resumo

O projeto tem um conjunto acumulado de correções locais de Backend e Frontend, com testes direcionados e pareceres independentes registrados. A guarda temporal da remarcação e o Backend da paginação da Auditoria já foram aprovados pelo Revisor no último parecer; as entradas anteriores que os descrevem como aguardando revisão ficam superadas nesse ponto. A integração visual da Auditoria ainda está pendente no registro mais recente conferido. Os módulos financeiro e WhatsApp durável continuam opcionais, sem ativação em main/local_dev ou banco persistente. Não confundir código preparado/testado com funcionalidade nova já publicada.

Pasta de trabalho: `C:/projetos/barbearia-automatica-git`. Branch conferida: `preparacao/ambiente-seguro`. Snapshot Git desta consolidação: **51 arquivos rastreados com alterações e 57 arquivos novos não rastreados, total de 108 caminhos pendentes**; **0 arquivos no índice**. Diretórios novos foram expandidos por arquivo, diferentemente de git status --short que agrupa docs/ e tests/. O inventário abaixo abrange o trabalho acumulado de todas as frentes, não apenas esta tarefa documental nem autoria exclusiva do Backend. A situação pode mudar por trabalho paralelo após esta leitura.

Este resumo foi elaborado por leitura de código/configuração, status Git e últimas entregas/pareceres. Nesta tarefa não foram repetidos testes nem iniciados servidor, robôs, Docker, banco, GitHub ou Fly.io. Produção não foi consultada; as entregas registradas não realizaram deploy/push. A configuração local do workflow Fly exige workflow_dispatch, mas isso não é inspeção da configuração remota. A privacidade e o estado atual do repositório remoto não foram certificados.

### Estado das tarefas por frente

| Frente / tarefa | Estado atual e limite |
| --- | --- |
| Ambiente e versionamento | Ambiente local/roteiros isolados preparados e limpeza de candidatos Git/Docker registrada. Ambientes virtuais, dados locais e credenciais de teste devem permanecer ignorados. Checkpoint/commit/publicação ainda não feitos por este agente; revisar o conjunto acumulado antes de qualquer stage. |
| Autenticação e autorização | Proteções centrais de páginas/APIs e papéis entregues. Cliente usa telefone + ano de nascimento de quatro dígitos por decisão do usuário; é verificação simples, não prova de posse do telefone. Admin e super_admin acessam os quatro módulos de gestão aprovados; recepção mantém seus limites. |
| Agenda, conflitos e integridade | Validações de duração, conflitos entre datas e coordenação de gravação entregues. Pagamento/estoque atômicos, proteção contra repetição e bloqueio de edição/exclusão de pagos testados. Exceções administrativas de expediente e diferença de buffer público/administrativo preservadas. |
| Cadastro e lista de clientes | Ajustes de acesso/cadastro, busca/paginação e preservação de filtros entregues; proteção contra exclusão que afetaria pagamentos preservada. |
| Bloqueios | Backend e formulários integrados para admin/super_admin. GET de remoção confirma, POST altera com CSRF; não confundir com os outros GETs mutáveis ainda pendentes. |
| Disponibilidade administrativa e pública | Consultas de horários para marcação/edição e integração das grades entregues. Remarcação pública recalcula por data/profissional/serviços e o POST revalida a gravação. Parecer independente registrou resolução da limitação da grade. |
| Retorno à Agenda | Backend e Frontend integrados; origem data/profissional separada dos dados da reserva. Todos e retornos de sucesso/erro preservados; revisados no parecer das entregas integradas. |
| Guarda temporal do POST público | **Concluída e aprovada pelo Revisor.** Revalida início original após lock/releitura, em São Paulo; origem passada gera rollback/303 sem efeitos. O achado médio anterior está encerrado. |
| Notificações e acessibilidade do sino | Sessão, contratos e permissões dos três perfis entregues. Leitura/exclusão compartilhadas e ações globais preservadas. Sino com botões, Escape e foco revisados; polling continua sem WebSocket. |
| Paginação de Notificações | **Backend e Frontend concluídos, parecer independente aprovado.** Total versus filtro local, navegação e atualização após exclusão/limpeza integrados. API sem pagina conserva o sino sem COUNT adicional; página HTML usa 100 itens. |
| Paginação de Auditoria | **Backend concluído e aprovado; Frontend pendente.** 500 itens por página, total filtrado, contadores da página versus globais, filtros/autorizações/download preservados. Integrar Anterior/Próxima e total no template. |
| Financeiro 6.1/6.2/6.3 | Estrutura/migração rascunho, escritor opcional na mesma transação e consulta/relatório separados por registrado/estimado entregues; tela integrada e revisada. **Captura histórica não ativada em uso normal.** Sem captura prévia, pagamentos permanecem estimativas de catálogo; não reconstruir preços antigos como comprovados. |
| WhatsApp 5.1/5.2/5.3 | Infraestrutura de registro/processamento, produtores de lembrete/aniversário anual, ações manuais opcionais e simulação descartável entregues/testados. Integração durável segue desativada na inicialização normal. Os cartões já exibem estado_envio/motivo_bloqueio e respeitam pode_enviar_manual/pode_marcar_manual no modo opcional, confirmado em app/templates/agendamentos/agendamentos.html. Retenção, preparação de todos os escritores, adoção por criação/alteração/cancelamento/fila e ativação persistente continuam pendentes; as notas antigas de UI pendente em ENVIOS_WHATSAPP.md não devem prevalecer sobre esse código atual. |
| Fila de espera | Fluxo público e telas existentes entregues. fila_espera.router está registrado em main.py; a revisão não confirmou chamada automática de início de cascata nos fluxos ativos. Não anunciar fila manual ou cascata automática como entregues por esta consolidação. Adoção de envios duráveis na fila segue pendente. |
| Evolution API e demonstração | Um único envio real foi autorizado e o recebimento confirmado pelo usuário em teste com número separado. Jornada completa fictícia de agendamento/pagamento foi validada em ASGI com notificações simuladas. Isso não certifica todos os robôs, fluxo durável ou produção; não reenviar mensagem nem ligar serviços por este resumo. |
| Frontend geral | Layouts/avisos/formulários, estados de Meus agendamentos, integração de grades/filtros, relatório e Notificações registrados como entregues. Resta Auditoria e o achado baixo de acessibilidade dos submenus Pessoas/Gestão (estado expandido/teclado/foco). |
| Revisão independente | Revisor Codex em chat separado substituiu Gemini. Pareceres aprovam os recortes descritos; último lote de 47 testes aprovou guarda temporal/Auditoria Backend. Revisão não equivale a certificação global de produção. GEMINI.md é arquivo legado candidato, não agente ativo. |

### Pendências, riscos conhecidos e ordem recomendada

1. **Frontend: concluir paginação da Auditoria**, usando paginacao e contadores_totais; preservar dias/acao nos links, reiniciar página ao trocar filtro e distinguir total filtrado dos contadores por página. Revisor valida a entrega visual depois; o parecer Backend já existe.
2. **Segurança/publicação: revisar as credenciais presentes em arquivos candidatos ao Git**, sem expor valores nem removê-las/movê-las automaticamente. O usuário pediu que fossem preservadas. .gitignore não protege segredos literais dentro de arquivos versionáveis; decidir o tratamento com autorização antes de publicar. Nesta tarefa valores permaneceram intocados.
3. **Backend + Frontend: planejar confirmação/POST/CSRF dos GETs mutáveis restantes** em agenda/cadastros/área pública. É pendência de segurança documentada; a autorização anterior de Bloqueios não autoriza mudar os demais métodos. Definir contratos e obter autorização específica antes da implementação, preservando permissões/pagos/efeitos atuais.
4. **Backend: tratar a entrada inválida de barbeiro na listagem administrativa**, já registrada como risco preexistente: a conversão int do filtro normal pode falhar. A validação dos novos metadados de retorno não resolve esse parâmetro antigo; correção separada, não realizada neste resumo.
5. **Frontend: acessibilidade dos submenus Pessoas/Gestão**, prioridade baixa segundo o Revisor: abertura/recolhimento explícitos, aria-expanded sincronizado e foco/teclado, sem alterar permissões ou links.
6. **Definição funcional antes de código:** intervalo_minutos no formulário, uso de msg_confirmacao e papel de admin_login. As pendências registradas de Configurações/Perfil não foram convertidas em funcionalidades presumidas nem corrigidas incidentalmente.
7. **Financeiro e WhatsApp: planejar ativação separada**, somente com autorização, backup verificado, estrutura/FKs e escritores/processos coordenados, testes isolados e rollback com preservação de históricos. No WhatsApp, validar em conjunto os estados/permissões já implementados nos cartões, definir retenção e concluir fluxos ainda sem adoção durável. Não confundir o único envio real confirmado com autorização permanente para mensagens.
8. **Checkpoint e demonstração:** conferir o inventário completo (incluindo novos módulos/assets/testes), possíveis diferenças entre docs antigas e últimas entregas e todos os consumidores; validar em ambiente local isolado o conjunto final que será apresentado. Ler AGENTS.md e registros recentes antes de nova alteração compartilhada. Escolher o que entra no checkpoint sem excluir arquivos por parecerem antigos; GEMINI.md exige decisão documental, não remoção automática.
9. **Publicação somente após aprovação:** preparar commit revisado e, com autorização própria, push; deploy Fly.io e migrações são decisões separadas. Nenhuma ativação opcional é obrigatória para apenas guardar um checkpoint revisado. Sem reset/restore amplo; rollback deve ser seletivo e coordenado com Frontend e dados persistidos quando aplicável.

### Evidências de validação disponíveis

- Guarda temporal: defeito reproduzido antes da correção; lote de 68 teve 67 aprovações e uma expectativa antiga de link, corrigida somente no teste. Lote final direcionado: 19 aprovados em 25,621s. Oito cenários novos cobrem passagem do tempo/lock/fuso/limites e estado intacto.
- Auditoria Backend: 28 aprovados em 23,438s na entrega (13 novos + 15 regressões).
- **Revisor mais recente: 47 aprovados em 42,220s**, cobrindo Auditoria, guarda temporal, pagos, retornos, autorização e integração com templates. Esse parecer encerra a pendência de revisão desses dois Backends.
- Notificações: lote Backend 42 aprovados em 62,872s; Frontend entregou navegação e Revisor aprovou o recorte com 27 testes Node. Há validações Jinja/Chromium fictícias descritas pelo Frontend, não repetidas nesta consolidação.
- Financeiro: consulta teve 19 testes novos e 39 regressões aprovados; etapas anteriores têm validações PostgreSQL descartáveis registradas em HISTORICO_FINANCEIRO.md. Isso não instala esquema nem habilita captura no uso normal.
- Existem outras baterias históricas SQLite/PostgreSQL e simulações documentadas. **Não somar repetições como novos testes e não apresentar as suítes históricas como execução global do checkout atual.** O último parecer não executou PostgreSQL, navegador ou suíte global. Esta tarefa fez somente revisão documental/inventário, sem testes novos.

### Arquivos pendentes no Git — inventário completo do snapshot

A lista informa caminhos/status, sem conteúdo ou valores de segredos. Arquivos já alterados por outras frentes permanecem preservados. Arquivos ignorados não aparecem nesta relação; ausência nela não é auditoria de segredos nem garantia de que podem ser publicados. Os nomes abaixo não significam que migrações, inicializadores ou testes serão executados automaticamente.

**Rastreados com alteração (51):**

```text
.dockerignore
.github/workflows/fly-deploy.yml
.gitignore
API_DOCUMENTATION.md
app/main.py
app/models/agendamento.py
app/routers/admin_bloqueios.py
app/routers/agenda.py
app/routers/api_agendamentos.py
app/routers/api_clientes.py
app/routers/auditoria.py
app/routers/cadastros.py
app/routers/cliente_publico.py
app/routers/fila_espera.py
app/routers/notificacoes.py
app/routers/relatorios.py
app/services/admin_service.py
app/services/agendamento_service.py
app/services/auditoria_service.py
app/services/fila_inteligente_service.py
app/services/notificacao_service.py
app/services/reminder_service.py
app/services/whatsapp_service.py
app/static/js/notificacoes.js
app/templates/admin/barbeiros.html
app/templates/admin/bloqueios.html
app/templates/admin/configuracoes.html
app/templates/admin/gestao_completa.html
app/templates/admin/perfil.html
app/templates/administrador/produtos.html
app/templates/administrador/servicos.html
app/templates/agendamentos/agendamentos.html
app/templates/agendamentos/confirmar_pagamento.html
app/templates/agendamentos/editar_agendamento.html
app/templates/base.html
app/templates/cliente/acesso.html
app/templates/cliente/agendar.html
app/templates/cliente/base_cliente.html
app/templates/cliente/cadastro.html
app/templates/cliente/editar_agendamento.html
app/templates/cliente/meus_agendamentos.html
app/templates/clientes/cadastrar_cliente.html
app/templates/clientes/editar_cliente.html
app/templates/clientes/lista_clientes.html
app/templates/estatisticas.html
app/templates/fila_espera/confirmar.html
app/templates/fila_espera/ja_respondido.html
app/templates/home.html
app/templates/login.html
app/templates/marcar_horario.html
app/utils/horarios.py
```

**Novos não rastreados (57), com diretórios expandidos:**

```text
AGENTS.md
DESENVOLVIMENTO_LOCAL.md
GEMINI.md
app/core/auth.py
app/core/cliente_auth.py
app/models/envio_whatsapp.py
app/models/pagamento_registrado.py
app/services/automacao_whatsapp_service.py
app/services/coordenacao_agenda.py
app/services/envio_whatsapp_service.py
app/services/origem_whatsapp_service.py
app/services/registro_financeiro_service.py
app/services/relatorio_financeiro_service.py
app/services/resultado_whatsapp.py
app/services/worker_whatsapp_service.py
app/static/js/horarios_admin.js
app/static/js/horarios_edicao_cliente.js
app/static/js/notificacoes_pagina.js
app/templates/admin/auditoria.html
app/templates/agendamentos/grade_horarios_admin.html
app/templates/cliente/aviso_erro_agendamento.html
app/templates/notificacoes.html
app/utils/intervalos_agenda.py
app/utils/retorno_agenda.py
docs/COORDENACAO_AGENTES.md
docs/ENVIOS_WHATSAPP.md
docs/HISTORICO_FINANCEIRO.md
local_automacoes.py
local_dev.py
migrar_envios_whatsapp.py
migrar_historico_financeiro.py
migrar_lembrete_24h.py
tests/notificacoes.test.cjs
tests/run_postgresql_validation.py
tests/test_admin_availability.py
tests/test_admin_edit_availability.py
tests/test_agenda_return_context.py
tests/test_audit_pagination.py
tests/test_auth_access.py
tests/test_blocks_backend.py
tests/test_cross_date_booking.py
tests/test_customer_auth.py
tests/test_customer_edit_availability.py
tests/test_customer_edit_time_guard.py
tests/test_customer_list.py
tests/test_financial_payment.py
tests/test_financial_reports.py
tests/test_financial_structure.py
tests/test_frontend_integration.py
tests/test_local_environment.py
tests/test_management_access.py
tests/test_notifications_backend.py
tests/test_notifications_pagination.py
tests/test_whatsapp_outbox.py
tests/test_whatsapp_producers.py
tests/test_whatsapp_simulation.py
tests/test_whatsapp_transport.py
```

### Coordenação e escopo desta atualização

Responsabilidades mantidas: Codex Backend (pagamentos, relatórios, banco, autenticação e integrações), Frontend (templates/JavaScript/apresentação/interação) e Revisor Codex em chat separado (revisão independente). Antes de editar arquivos compartilhados, conferir status e reservas; registrar conclusão e testes sem apagar o histórico. O arquivo não envia notificação nem inicia outro chat automaticamente.

Esta atualização altera exclusivamente o final de docs/COORDENACAO_AGENTES.md. Não modifica código, testes, dependências, .env, credenciais, banco, migrações ou outros documentos; não inicia serviços nem executa testes, stage, commit, push, deploy ou envios de WhatsApp. Conteúdo anterior preservado integralmente. A revisão desta entrega documental confere texto, caminhos, contagens e escopo; não substitui revisão técnica de todos os diffs nem autorização de publicação.


## Revisor - chat separado | Parecer consolidado do checkpoint | 27/11/2026

**Resultado.** Branch `preparacao/ambiente-seguro` apta para checkpoint local e demonstração isolada dos fluxos principais com serviços válidos e WhatsApp simulado. O recorte cobre autenticação, cadastros, agenda, bloqueios, agendamento e remarcação, pagamento/estoque, Notificações e relatório estimado. A navegação visual da Auditoria permanece pendente. Publicação exige a revisão de segurança e credenciais já registrada.

**Testes independentes.** `unittest discover -s tests -q`, Python 3.11.15, **537 aprovados em 522,182 s**. A suíte descoberta cobriu autorização, concorrência SQLite, agenda, pagamentos e estoque, Auditoria, financeiro e automações com transporte simulado. As fixtures usaram bancos descartáveis e os inicializadores rodaram em `--check`, sem servidor HTTP. Rotinas de estrutura foram exercitadas apenas em fixtures. **27 testes Node aprovados** com `node --test tests/notificacoes.test.cjs`. `node --check` passou nos JS estáticos e `git diff --check` passou nas alterações rastreadas. Erros injetados nos testes eram esperados. PostgreSQL, navegador, carga e ambiente em uso ficaram fora desta rodada.

**Achado complementar · gravidade média · Backend · preexistente, confirmado por leitura.** Em `app/services/agendamento_service.py:338`–`:346`, o pagamento legado substitui os serviços pelos itens encontrados no catálogo, sem conferir se todos os IDs solicitados foram encontrados. Em `:384`–`:397`, calcula o total sobre esse subconjunto e grava o pagamento. Um serviço excluído entre abrir o formulário e confirmar pode ficar fora do valor registrado e o agendamento ainda ser marcado como pago. O último commit já substituía os serviços sem conferir a correspondência. O escritor financeiro opcional valida os IDs e está desativado no uso normal. Recomenda-se validar todos os IDs antes de alterar associações, estoque ou flags e recusar a confirmação se algum faltar. Testar seleção mista válida/inexistente e estado intacto na recusa. Evidência estática, sem reprodução dedicada nesta rodada.

**Pendências reconfirmadas.** Antes de publicar, revisar as credenciais registradas como literais em arquivos versionáveis, preservando valores e sem os divulgar (`app/main.py:174`, `app/routers/auth.py:69`, `docker-compose.yml:46`). GETs mutáveis seguem com tratamento de método e CSRF em etapa própria (por exemplo, `app/routers/agenda.py:303` e `app/routers/cliente_publico.py:558`). A conversão do filtro antigo de profissional ainda pode falhar em `app/routers/agenda.py:150`. Frontend deve integrar o total filtrado e a navegação em `app/templates/admin/auditoria.html:68`. A acessibilidade de Pessoas/Gestão permanece melhoria de baixa prioridade. Histórico financeiro e WhatsApp durável continuam sem ativação no uso normal.

**Checkpoint e coordenação.** Conferidos 51 arquivos rastreados modificados, 57 novos e índice vazio. Selecionar junto os novos módulos, templates, JS e testes exigidos pelos consumidores. Nenhum arquivo rastreado coincidiu com as regras de ignore e o workflow Fly continua manual. Backend recebe a validação de IDs no pagamento legado. Frontend mantém a integração visual da Auditoria. Registro exclusivamente por acréscimo, sem alterar código, credenciais, banco existente ou arquivos de migração. Sem stage, commit, push, deploy ou mensagens reais.

## Frontend - início da paginação visual da Auditoria - 27/11/2026

O usuário pediu tratar o encaminhamento do Validador. Reservado somente `app/templates/admin/auditoria.html`, com o contrato do Backend já aprovado. A navegação manterá `dias` e `acao`, a troca de filtros voltará à primeira página e os totais filtrados serão distinguidos dos contadores da página. O achado sobre IDs do pagamento legado fica com o Backend. A melhoria de baixa prioridade dos submenus é uma etapa separada.


## Backend - início dos ajustes do parecer consolidado - 27/11/2026

Usuário pediu conferir o Validador e corrigir. Reserva, em duas etapas: (1) confirmar_pagamento_e_baixar_estoque em app/services/agendamento_service.py e novo tests/test_payment_service_selection.py; (2) filtro normal de profissional em listar_agendamentos, app/routers/agenda.py, e testes próprios. Documentação API/coordenação acompanha. Status/reservas/consumidores/dependências conferidos. Nenhuma edição de templates/JS do Frontend, credenciais, métodos HTTP, banco existente ou migrações; nada será ativado/publicado.

Etapa 1: pagamento legado deve carregar/validar todos os serviços cobrados antes de alterar associações, duração, produtos/estoque ou flags. Conservar vazio, deduplicação e regras de duração existentes; reutilizar os objetos validados ao atribuir serviços. Relê catálogo e, em PostgreSQL, FOR SHARE por ID para proteger contra exclusão/alteração enquanto paga, alinhado à ordem do modo financeiro. Modo financeiro permanece com sua validação própria. Falha conserva ValueError -> HTML 303 de erro / API 400 e rollback integral.

Etapa 2: tratar parâmetro barbeiro inválido como Todos, coerente com o fallback já tentado pela query, sem conversão int insegura no contexto. Preservar filtros válidos e metadados de retorno. Testes descartáveis para seleção mista/ausente/excluída, estado intacto, sucesso e regressões; depois filtro inválido e retorno. GETs mutáveis/CSRF exigem autorização específica de métodos; credenciais preservadas por instrução anterior; Auditoria visual e submenus permanecem com o Frontend. Sem produção, servidor, WhatsApp real, commit/push/deploy.

## Frontend - paginação visual da Auditoria concluída - 27/11/2026

`app/templates/admin/auditoria.html` **liberado**. Anterior/Próxima usam a página efetiva e conservam `dias` e `acao` codificados. O formulário dos filtros não envia `pagina`, de modo que uma nova pesquisa inicia na primeira página. A tela separa a quantidade da página do total filtrado, também por ação. A indicação de 500 foi substituída pelo limite por página fornecido pelo Backend. IDs, tabela/cartões e downloads foram preservados.

**Validação.** Sete renderizações Jinja2 conferiram primeira, intermediária, última, filtrada, ação codificada, vazia e contexto anterior. Passaram 13 testes de paginação em ASGI com SQLite em memória e rede bloqueada. Chromium e Tailwind 3.4.17 conferiram página intermediária, última e vazia em 375, 768 e 1440 px com dados fictícios. Capturas móvel e desktop foram inspecionadas; fontes externas de ícones e sessão real no localhost ficaram fora da validação.

**Solicitação ao Validador · Aguardando parecer.** Conferir os links e o reinício do filtro, a distinção das duas contagens e a preservação dos downloads no template. O parecer anterior já cobriu o contrato do Backend separadamente.

## Frontend - início do ajuste de teclado dos submenus administrativos - 27/11/2026

Reservados apenas os trechos dos submenus Pessoas e Gestão e seus eventos em `app/templates/base.html` para tratar o achado de baixa prioridade. A navegação desktop manterá a abertura por mouse e passará a oferecer abertura explícita por botão com `aria-expanded` e fechamento com Escape e retorno de foco. Links, visibilidade por perfil, menu móvel e sino serão preservados.

## Frontend - acessibilidade dos submenus administrativos concluída - 27/11/2026

Trechos de `app/templates/base.html` **liberados**. Os botões de Pessoas e Gestão apontam para seus painéis com `aria-controls` e sincronizam `aria-expanded` com a visibilidade. Enter/Espaço alternam o submenu, Tab percorre os links quando aberto e Escape fecha com retorno de foco quando acionado dentro do grupo. Com mouse, passar o ponteiro abre temporariamente e clicar mantém o submenu aberto até fechar ou sair do grupo por teclado. Os destinos e permissões, o menu móvel e o sino foram preservados.

**Validação.** Chromium local com páginas fictícias e Tailwind 3.4.17 verificou eventos reais de teclado e mouse enviados ao navegador, estado expandido/visibilidade, fechamento por Tab e por clique externo, acesso de `admin`, `super_admin` e `recepcao` e funcionamento do menu móvel em 375 px. Os 27 testes JavaScript existentes passaram. Leitor de tela e sessão real no localhost ficaram fora do recorte.

**Solicitação ao Validador · Aguardando parecer.** Conferir a resolução do achado de baixa prioridade em Pessoas/Gestão, incluindo o foco ao fechar, e a preservação dos links e do menu móvel. A paginação da Auditoria está pronta para o parecer do Frontend na entrada anterior. Pagamento legado e filtro de profissional continuam com o Backend.


### Ajuste de coordenação do catálogo para pagamento legado - 27/11/2026

A seleção de serviços já validou sete testes novos e 63 regressões. A proteção FOR SHARE exige que a exclusão do catálogo tenha ordem compatível também no modo legado: hoje o FOR UPDATE de excluir_servico só é obtido com escritor financeiro ativo. Ampliada a reserva para a condição desse lock em app/routers/cadastros.py (apenas excluir_servico) e dois cenários novos em tests/run_postgresql_validation.py. Obter o lock da linha antes de remover associações em ambos os modos evita inversão com o pagamento; URLs/permissões/métodos permanecem. Testes PostgreSQL preparados para serviço ausente com rollback e disputa real observada em pg_locks. Docker Desktop foi consultado e seu engine local não está disponível; nenhum container será iniciado ou alterado por esta indisponibilidade. Esses cenários ficam sem execução até a infraestrutura estar disponível, sem aumentar timeouts ou alegar aprovação PostgreSQL. Regressões SQLite/gestão continuam possíveis.


## Entrega Backend - ajustes do parecer de pagamento e filtro concluídos - 27/11/2026

**Implementações concluídas e validadas em SQLite/ASGI; revisão independente e dois cenários PostgreSQL pendentes.** Encerra as reservas desta rodada sem apagar registros. Trata o achado médio novo do pagamento legado e o filtro inválido de profissional reconfirmado no parecer de 27/11. Não declarar o PostgreSQL aprovado nesta rodada: Docker local indisponível.

### Correções e arquivos envolvidos

1. **app/services/agendamento_service.py — confirmar_pagamento_e_baixar_estoque:** modo legado carrega todos os serviços selecionados por ID, relendo valores, antes de alterar associações/duração/produtos/estoque/flags. Se os IDs encontrados não correspondem ao conjunto solicitado, recusa com ValueError Um ou mais serviços não foram encontrados. O serviço faz rollback; HTML mantém 303 de erro e contexto de retorno, API mantém 400 detail. Atribui os objetos validados, sem nova consulta posterior que poderia devolver subconjunto menor. Repetidos continuam uma cobrança; vazio, preços e fallback de duração preservados. O modo financeiro mantém sua preparação/validação própria, sem ativação nova.
2. **app/routers/cadastros.py — excluir_servico:** em PostgreSQL, obtém FOR UPDATE da linha de serviço antes de remover associações também no modo legado. Compatível com FOR SHARE por ID no pagamento, evita ordem inversa de catálogo/associações. Não modifica métodos HTTP, autorização, mensagens, exclusão de produto ou interface. Congelar valores históricos depois de pagar continua dependendo do modo financeiro; este ajuste não transforma estimativas legadas em registros históricos.
3. **app/routers/agenda.py — listar_agendamentos:** converte/valida o profissional uma única vez. Ausente/vazio/inválido, não positivo ou maior que 2147483647 usa Todos, coerente com o fallback pretendido pela query anterior; não gera ValueError no contexto nem overflow do parâmetro SQL. Formas inteiras antes aceitas, inclusive zeros iniciais/sinal/espaços, mantidas. ID positivo válido mas inexistente continua com lista vazia. Usa o mesmo ID normalizado no WHERE, seleção do template e retorno; datas/rotas/IDs HTML não mudaram.
4. **Testes:** novos tests/test_payment_service_selection.py (7 casos) e tests/test_agenda_professional_filter.py (7 casos). tests/run_postgresql_validation.py recebeu dois cenários preparados para serviço ausente com rollback e exclusão concorrente esperando o pagamento em pg_locks; executor/isolamento/timeouts não alterados.
5. **API_DOCUMENTATION.md:** contrato dos dois ajustes acrescentado e parágrafo antigo de serviços inexistentes ignorados no modo legado atualizado. Este arquivo de coordenação recebeu somente acréscimos. Nenhum template/JS, .env, credencial, banco existente ou migração foi editado.

### Reprodução e resultados executados

O defeito de seleção incompleta foi reproduzido antes da correção com serviço válido + ID 999 em banco descartável: o fluxo antigo retornou sucesso em vez de erro. Um teste falhou como esperado em 34,710s. Depois da mudança, a mesma seleção é recusada e o estado permanece intacto.

Python 3.11.15/UTF-8, ASGI sem servidor/lifespan, SQLite em memória, dados fictícios e rede externa bloqueada. Baterias aprovadas:

| Bateria | Resultado | Cobertura principal |
| --- | --- | --- |
| PaymentServiceSelectionTests | 7 em 6,043s | HTML/API/direto; misto/todos ausentes; serviço removido desde abrir formulário; rollback/estado completo; recusa antes de INSERT/DELETE/estoque; repetidos, vazio e valores válidos. |
| Regressões de pagamento | 63 em 58,245s | PaymentRollbackTests, PaymentConcurrencyTests, PaymentProductLockTests, PaymentDurationConflictTests, PaymentDurationConcurrencyTests, PaidBookingLockTests, FinancialPaymentTests; estoque, atomicidade, duração, concorrência SQLite e modo financeiro opcional. |
| Filtro/retorno/autorização | 42 em 21,780s | AgendaProfessionalFilterTests (7 novos), AgendaReturnParametersTests, AgendaReturnContextTests e AccessTests. Texto, decimais, negativos/zero, inteiro fora de faixa, string de 5000 dígitos, formas inteiras válidas, Todos, profissionais distintos/ausentes, retorno, somente SELECT e sessão recusada antes do banco. |
| Verificação final gestão/pagamento | 17 em 15,500s | ManagementAccessTests e repetição dos 7 de seleção após ajustar a ordem de exclusão do catálogo; permissões e operações de gestão existentes preservadas. |

São 14 novos testes SQLite e regressões direcionadas em baterias separadas; os 7 repetidos não são novos cenários adicionais. Os logs de erros injetados de pagamento são casos esperados. Esta rodada não repetiu a suíte global de 537 do parecer anterior nem Node/navegador; os resultados anteriores não devem ser apresentados como reexecução do checkout modificado.

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_payment_service_selection.py -q
.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -k '.PaymentRollbackTests.' -k '.PaymentConcurrencyTests.' -k '.PaymentProductLockTests.' -k '.PaymentDurationConflictTests.' -k '.PaymentDurationConcurrencyTests.' -k '.PaidBookingLockTests.' -k '.FinancialPaymentTests.' -q
.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -k '.AgendaProfessionalFilterTests.' -k '.AgendaReturnParametersTests.' -k '.AgendaReturnContextTests.' -k '.AccessTests.' -q
.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -k '.ManagementAccessTests.' -k '.PaymentServiceSelectionTests.' -q
```

Sintaxe dos seis Python envolvidos conferida sem imports/bytecode, whitespace dos dois novos testes e git diff --check dos arquivos rastreados aprovados. Avisos preexistentes Pydantic/TemplateResponse ficaram fora do escopo. Revisão estática de serviços/chamadores, ordem de locks e consumidores do filtro realizada.

### Limitação PostgreSQL e retomada concreta

A inspeção Docker inicialmente foi impedida pelo sandbox; a inspeção autorizada confirmou que o named pipe do engine desktop-linux local não existe/está indisponível. Nenhum container foi criado, reiniciado ou removido nesta rodada; não houve pull nem uso de banco existente. Não foi feita tentativa de ligar serviços que pudessem iniciar outros containers/reais.

Quando o Docker Desktop local estiver disponível, executar individualmente no executor isolado existente:

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B tests/run_postgresql_validation.py --somente test_legacy_payment_rejects_missing_services_on_postgresql
.\.venv\compat311\Scripts\python.exe -X utf8 -B tests/run_postgresql_validation.py --somente test_legacy_service_deletion_waits_for_payment_on_postgresql
```

O segundo exige espera real em pg_locks, não apenas tarefas lançadas juntas. O executor cria/removerá exclusivamente seu container marcado em tmpfs e loopback, com dados e credencial fictícios; não aponta para bancos existentes nem Fly.io. Os comandos acima estão preparados, **não foram executados**. A validação SQLite não certifica os locks PostgreSQL. Revisar também as regressões PostgreSQL de catálogo/pagamento ao concluir esta verificação, sem alterar timeouts para obter êxito.

### Encaminhamento ao Validador e demais frentes

**Validador/Revisor (chat separado): aguardando parecer dos ajustes.** Conferir correspondência integral de IDs antes dos efeitos, reutilização dos serviços carregados, rollback/contratos HTML/API, preservação de vazio/repetidos/duração, ordem catálogo/associações nos dois modos e normalização de profissional sem alterar filtros válidos. Conferir a limitação PostgreSQL explicitamente; não encerrar esse recorte de concorrência como validado antes dos dois testes reais. O parecer de 537 testes era anterior a estas mudanças. Registro no arquivo não inicia automaticamente outro chat.

Frontend preservado: a paginação visual da Auditoria e a acessibilidade dos submenus já constam entregues nas entradas recentes e aguardam seus pareceres; não foram editadas nem continuam como implementação Backend nesta rodada. Não houve nova exigência de campos/formulários para esses dois ajustes.

Credenciais permanecem onde estavam por instrução do usuário; revisão de publicação ainda pendente e nenhum valor exposto. Transição dos GETs mutáveis para POST/CSRF permanece tarefa com autorização específica de métodos. Histórico financeiro e WhatsApp durável continuam opcionais e desativados no uso normal; nada foi migrado/ativado incidentalmente.

Rollback seletivo: retirar os trechos destes ajustes e testes/documentação específicos, preservando as correções anteriores dos serviços/routers. Considerar conjuntamente o FOR SHARE do pagamento e o FOR UPDATE antecipado da exclusão de serviço; não desfazer só um lado sem revisar a ordem de locks. Não usar restore/reset amplo nem remover dados/tabelas. Os dois testes novos e o executor atualizado precisam acompanhar o checkpoint futuro autorizado; inventário anterior de 57 novos foi ampliado por esses dois arquivos.

Sem alteração de produção, banco existente, models/schemas, migrações, .env/credenciais, dependências, inicialização, Docker ou mensagens reais. Sem stage, commit, push ou deploy. Todas as entradas e reservas das demais frentes preservadas.


## Revisor - chat separado | Pagamento legado e filtro de profissional | 27/11/2026

**Aprovados no recorte SQLite/ASGI.** Em `app/services/agendamento_service.py:328`, o pagamento legado compara todos os IDs solicitados com os encontrados antes de alterar associações, estoque ou flags. Reutiliza os objetos validados para cobrança, preserva vazio e repetidos e mantém rollback e os retornos HTML/API. O achado sobre confirmação silenciosa com serviços ausentes fica resolvido no recorte executado.

Em `app/routers/agenda.py:68`, o filtro normaliza o profissional uma vez, mantém o ID válido para consulta, seleção e retorno e usa Todos para entrada inválida ou fora da faixa. ID válido sem profissional correspondente conserva resultado vazio. A pendência do filtro inválido fica resolvida.

**PostgreSQL · validação pendente.** Em leitura, o pagamento obtém FOR SHARE por ID em `app/services/agendamento_service.py:333` e a exclusão obtém FOR UPDATE antes de remover associações em `app/routers/cadastros.py:247`. O escritor financeiro também usa bloqueio de leitura do catálogo. A ordem é coerente no código. Os dois cenários novos do executor PostgreSQL não foram executados nesta revisão. A indisponibilidade do Docker foi registrada pelo Backend; nenhum serviço foi iniciado para esta conferência. Backend deve manter pendente a confirmação da disputa real e do rollback nesse banco.

**Verificações independentes.** 45 testes aprovados em 96,466 s nas classes PaymentServiceSelectionTests, AgendaProfessionalFilterTests, ManagementAccessTests e AgendaReturnContextTests, com ASGI isolado, SQLite descartável e rede bloqueada. `git diff --check` passou. A suíte global anterior precede estes ajustes. Frontend não requer mudança nos contratos revisados; as entregas visuais mais recentes são independentes. Incluir os novos testes e o executor atualizado no checkpoint autorizado. Registro exclusivamente por acréscimo.


## Backend - validação PostgreSQL dos ajustes concluída - 27/11/2026

**Os dois testes preparados foram executados e aprovados.** Esta entrada substitui a indisponibilidade de infraestrutura/validação PostgreSQL pendente nas entregas anteriores, sem apagar seu histórico. O usuário autorizou expressamente abrir o Docker Desktop e realizar a operação. Docker Desktop local iniciado; engine 29.3.1 disponível após aguardar inicialização. Nenhuma mudança de código foi necessária nesta retomada.

Python 3.11.15/UTF-8, PostgreSQL 15.18 da imagem local postgres:15-alpine, sem pull. Cada cenário usou seu próprio container novo, marcador agenda.validation, tmpfs e porta em 127.0.0.1; schemas/usuário/senha/dados exclusivamente fictícios do executor. Sem URL externa, banco existente, lifespan da aplicação ou WhatsApp real; bloqueios de HTTP/rede do executor preservados. Timeouts não foram alterados.

| Cenário executado | Resultado | Evidência |
| --- | --- | --- |
| test_legacy_payment_rejects_missing_services_on_postgresql | 1 aprovado em 4,129s | Seleção válida + ID inexistente gera ValueError antes dos efeitos. Snapshot de agendamentos, clientes, estoque e associações permaneceu igual após a recusa e commit posterior vazio. |
| test_legacy_service_deletion_waits_for_payment_on_postgresql | 1 aprovado em 2,135s | Pagamento obtém FOR SHARE de serviço; exclusão administrativa tenta FOR UPDATE antes de remover associações. O helper observou lock não concedido real em pg_locks antes de liberar o pagamento. Pagamento confirmou o total esperado; exclusão prosseguiu depois, sem deadlock, com resultados/estado verificados. |

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B tests/run_postgresql_validation.py --somente test_legacy_payment_rejects_missing_services_on_postgresql
.\.venv\compat311\Scripts\python.exe -X utf8 -B tests/run_postgresql_validation.py --somente test_legacy_service_deletion_waits_for_payment_on_postgresql
```

Ambos os processos terminaram com código 0/OK e confirmaram a remoção do respectivo container/dados. Antes e depois das execuções, docker ps -a --filter label=agenda.validation não retornou containers; nenhum container de validação ficou pendente. O executor só removeu containers criados pela própria execução e conferiu o marcador antes da limpeza. Nenhum container existente foi selecionado para alteração/exclusão. Docker Desktop permanece aberto; não houve ordem de fechar o engine ou reiniciar outros serviços.

**Encaminhamento ao Validador:** a pendência de executar estes dois cenários em PostgreSQL está concluída pelo Backend. O parecer independente anterior de 45 testes já havia aprovado seleção/filtro em SQLite/ASGI e revisado a ordem de locks; estes resultados complementam aquele recorte. Conferir esta evidência/execuções conforme o processo de revisão, sem afirmar que o Validador já as repetiu ou que toda a suíte PostgreSQL foi executada nesta retomada. Nenhuma suíte global, navegador, carga ou certificação de produção foi feita.

Registro somente por acréscimo em docs/COORDENACAO_AGENTES.md, preservando entradas das outras frentes. Nenhuma alteração de código, tests runner, models, migrações, banco existente, .env/credenciais ou dependências. Não foram ativados histórico financeiro, robôs ou WhatsApp durável em uso normal. Sem stage, commit, push, deploy, dados de produção ou envio real. A aprovação dos testes não autoriza publicar nem altera as pendências de credenciais/métodos HTTP registradas.


## Revisor - chat separado | Conferência do fechamento PostgreSQL | 27/11/2026

**Pagamento legado e filtro da Agenda.** A última entrega do Backend acrescentou evidência de execução, sem mudança de código reportada. Os dois cenários em PostgreSQL 15.18 passaram segundo o registro do Backend: recusa de serviço ausente com estado intacto e exclusão concorrente aguardando o pagamento. A leitura de `tests/run_postgresql_validation.py:150`, `:968` e `:976` confirmou que o primeiro cenário compara o estado e que o segundo exige lock não concedido no PID da sessão concorrente antes de liberar o pagamento. Conferi as evidências registradas e o executor. Os cenários PostgreSQL não foram repetidos pelo Revisor nesta rodada. A pendência específica desses dois testes fica encerrada pela evidência do Backend, complementando os 45 testes independentes anteriores em SQLite/ASGI.

**Estado geral.** O recorte das correções está validado e o parecer favorável ao checkpoint local e à demonstração isolada permanece. Para uma conclusão sobre o conjunto atualizado, ainda falta repetir a suíte global, pois os 537 testes precederam as últimas mudanças, e revisar de forma independente a paginação visual de Auditoria e a acessibilidade dos submenus já entregues pelo Frontend. Os dois cenários executados não representam toda a suíte PostgreSQL. Publicação segue condicionada à revisão de credenciais, com GETs mutáveis e CSRF ainda no plano. Histórico financeiro e WhatsApp durável permanecem opcionais e fora do uso normal.

**Verificações desta rodada.** Revisão estática na branch `preparacao/ambiente-seguro`, com 51 arquivos rastreados modificados, 59 novos e índice vazio. `git diff --check` passou. Nenhum novo teste, servidor, Docker, banco ou envio foi executado pelo Revisor. Registro somente por acréscimo.


## Revisor - chat separado | Encaminhamentos para a validação final | 27/11/2026

- **Backend · suíte global · aguardando execução.** Na branch `preparacao/ambiente-seguro`, executar `.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -q` no conjunto atualizado. Usar fixtures descartáveis e transporte simulado. Registrar comando, contagem, duração, falhas/reexecuções e limites. Preservar os resultados PostgreSQL já registrados como evidência separada.
- **Frontend · Auditoria e submenus · aguardando execução.** Validar a paginação visual com filtros preservados, reinício ao trocar filtros, estado vazio, última página e distinção entre contadores da página e total filtrado. Conferir downloads. Validar Pessoas/Gestão por teclado, incluindo Enter/Espaço, Tab, Escape, retorno do foco, `aria-expanded` e menu móvel. Usar dados fictícios e registrar cenários, comandos, evidências e limites.
- **Revisor · parecer final · após os dois registros.** Conferir o conjunto final da branch, resultados e regressões, além dos arquivos candidatos e da pendência de credenciais antes do GitHub, sem expor valores. As duas validações não autorizam stage, commit, push ou deploy. Nenhuma mensagem foi enviada automaticamente pelo arquivo.


## Frontend - validação visual da Auditoria e dos submenus - 27/11/2026

Validação na branch `preparacao/ambiente-seguro`, com os templates atuais `app/templates/admin/auditoria.html`, `app/templates/home.html` e `app/templates/base.html`. Usei Chromium headless 149.0.7827.55 em 1.440, 768 e 375 px. O servidor temporário em loopback serviu os templates renderizados por Jinja2, com Tailwind 3.4.17 compilado localmente, 1.020 registros fictícios e dois anexos de teste. A conferência verificou URLs, conteúdo renderizado, estilos computados, foco e eventos do navegador.

| Cenário | Resultado e evidência |
| --- | --- |
| Auditoria · Anterior, Próxima e última página | Com `dias=30&acao=editado`, naveguei 1 → 2 → 3 → 2. Os dois parâmetros permaneceram nas URLs e nos filtros. As duas primeiras páginas exibiram 500 de 1.005 registros. A última exibiu 5 de 1.005 e ofereceu apenas Anterior. Na primeira, só Próxima estava disponível. |
| Auditoria · troca de filtros e estado vazio | Da página 2, mudar o período para 7 dias enviou `?dias=7&acao=editado` e mostrou 17 de 17 registros. Da página 2, mudar a ação para Criado enviou `?dias=30&acao=criado` e mostrou 15 de 15. Os dois envios omitiram `pagina` e reiniciaram a listagem. Para Removido, apareceram zero registros, a mensagem de lista vazia e nenhum controle de paginação. |
| Auditoria · totais e responsividade | A 768 e 375 px, a Auditoria exibiu cartões sem rolagem horizontal e os dois links de navegação funcionaram. Com todas as ações, a página 2 mostrou 500 de 1.020 registros. Os cartões de resumo mostraram Editado 500 na página e 1.005 no total filtrado, e Criado 0 na página e 15 no total. A última página mostrou 20 de 1.020. A 1.440 px, a listagem usou tabela. |
| Auditoria · downloads | Acionei os links para `/auditoria/download/app` e `/auditoria/download/errors`. O Chromium baixou `app-ficticio.log` e `errors-ficticio.log` do servidor temporário. O conteúdo dos dois anexos correspondeu aos dados de teste. |
| Pessoas e Gestão · teclado no desktop | Em ambos, Enter abriu o submenu, Tab chegou ao primeiro link e Escape fechou e devolveu o foco ao botão que havia aberto o submenu. Espaço abriu e fechou. Tab para fora fechou o submenu. `aria-expanded` passou de `false` para `true` ao abrir e voltou a `false` ao fechar. Gestão incluiu Auditoria para `super_admin`, omitiu Configurações nesse perfil e ficou ausente para `recepcao`. |
| Menu móvel · teclado e toque | A 375 px, Enter abriu o menu, Tab alcançou Agenda e Auditoria, e Espaço no botão fechou o menu. O toque emulado no botão abriu e fechou. Em ambos os casos, `aria-expanded` refletiu a visibilidade. Conferi os links de Clientes, Auditoria e Configurações nos três perfis. Ao pressionar Escape com foco em Auditoria, o menu continuou aberto, `aria-expanded` permaneceu `true` e o foco permaneceu no link. Esse comportamento difere do observado nos submenus do desktop. |

Executei também 15 testes existentes em ASGI isolado, com SQLite em memória e dependências simuladas. Todos passaram em 8,784 s. O recorte cobriu paginação, ordenação, filtros, totais e acesso por perfil. Na rota de download do log do sistema, o teste verificou 403 para a recepção e a resposta prevista para arquivo ausente em sessões de `admin` e `super_admin`.

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -k '.AuditPaginationTests.' -k 'test_reception_cannot_read_audit_or_download_logs' -k 'test_admin_and_super_admin_keep_audit_access' -q
```

**Limites da conferência.** A sessão de navegador usou perfis fictícios e os anexos foram servidos por um servidor de teste. Ficaram fora do recorte o login em uma instância em execução, a entrega de arquivos pela rota FastAPI quando há um log presente, outros navegadores, celular físico e leitores de tela. As verificações no Chromium usaram as dependências visuais locais, com a fonte de ícones e a consulta de notificações desabilitadas no servidor de teste.

**Para o Revisor.** O recorte do Frontend foi executado e está disponível para verificação independente, com a observação de teclado no menu móvel. A única alteração desta rodada foi este acréscimo ao documento. Sem stage, commit, push ou deploy.


## Backend - suíte Python completa do estado atualizado - 27/11/2026

**Resultado: 551 testes aprovados, código de saída 0 / OK.** Execução completa solicitada pelo usuário na branch preparacao/ambiente-seguro, com o conjunto atual após as correções de seleção de serviços no pagamento e filtro de profissional. Duração informada pelo unittest: **1007,260 segundos (16min47,260s)**. **Falhas: 0; erros: 0; reexecuções: 0.** Houve uma única execução do comando abaixo, sem seleção por classe/padrão e sem alteração de código, testes ou timeouts para obter aprovação.

Pasta de execução: C:/projetos/barbearia-automatica-git. AGENTS.md e últimas entradas da coordenação lidos antes; branch conferida antes e depois e índice permaneceu vazio nas conferências. Interpretador do ambiente isolado .venv/compat311, Python 3.11, UTF-8 e bytecode desabilitado pelo comando.

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -q
```

### Isolamento e leitura da saída

As fixtures usam SQLite em memória/bancos e diretórios descartáveis, transporte de WhatsApp simulado e bloqueios de rede externa. O setUpModule compartilhado substitui somente o ambiente do processo por configurações fictícias e desativa logs reais antes de importar a aplicação. ASGI sem lifespan/Uvicorn; verificações dos inicializadores em --check sem servidor. Exercícios de estrutura financeira/envios ocorreram exclusivamente nas fixtures descartáveis, não em banco persistente. Nenhum .env foi editado e nenhuma credencial real foi usada para enviar mensagens.

A saída incluiu avisos preexistentes de depreciação Pydantic/TemplateResponse, mensagens de rollback/falha injetada em pagamento, fila, bloqueios e notificações, além de lembretes para cliente fictício sob mocks. Essas linhas não equivalem a falhas da bateria: o resumo final foi Ran 551 tests in 1007.260s seguido de OK. Não houve envio real, tentativa de corrigir esses avisos nesta tarefa, nem reexecução parcial ou global. O processo foi acompanhado até seu encerramento; não foi interrompido ou reiniciado.

A contagem de 551 pertence somente à descoberta Python deste comando. Não somar testes Node, execuções anteriores ou cenários PostgreSQL separados para apresentá-los como parte da suíte. O resultado anterior de 537 testes continua histórico e não é a evidência do checkout atualizado; esta execução o sucede para a suíte descoberta atual.

### PostgreSQL — evidência anterior, separada e não reexecutada nesta rodada

| Cenário anterior em PostgreSQL 15.18 | Resultado já registrado | Situação nesta execução completa |
| --- | --- | --- |
| test_legacy_payment_rejects_missing_services_on_postgresql | 1 aprovado em 4,129s; recusa de serviço ausente com estado intacto | Não executado pelo discover atual. |
| test_legacy_service_deletion_waits_for_payment_on_postgresql | 1 aprovado em 2,135s; exclusão aguardou pagamento com lock real observado em pg_locks | Não executado pelo discover atual. |

Os containers/tmpfs desses dois testes anteriores foram removidos e a conferência por label não encontrou pendências, conforme a entrada Backend - validação PostgreSQL dos ajustes concluída. Nesta tarefa não foram iniciados ou alterados containers, não foi executado tests/run_postgresql_validation.py e não se está afirmando execução completa da suíte PostgreSQL. Os dois resultados permanecem aprovados como evidência própria, sem entrar nos 551.

### Encaminhamento, limites e preservação

**Revisor: execução global do Backend concluída e disponível para o parecer final.** Conferir este resultado junto das entregas de código e da conferência final do Frontend acrescentada ao documento, incluindo seus limites e observação sobre Escape no menu móvel. A evidência de execução do Backend não significa que o Revisor repetiu a suíte nesta rodada. Não houve validação de navegador, Node, carga ou ambiente em uso por este comando; a aprovação dos testes não certifica produção nem autoriza publicação.

A única escrita feita por este agente nesta tarefa é este acréscimo ao final da coordenação, com conferência de igualdade do prefixo anterior e preservação das entradas das outras frentes. Nenhum arquivo de aplicação/teste foi editado. Nenhum banco existente ou de produção, migração persistente, .env/credencial ou dependência foi alterado. Nenhum serviço de aplicação/robô ou modo opcional financeiro/WhatsApp foi ativado. Sem stage, commit, push, deploy ou mensagens reais. Pendências de revisão de credenciais e mudanças de métodos/CSRF continuam com as autorizações específicas já registradas.


## Revisor - chat separado | Validação final antes do GitHub | 27/11/2026

**Parecer funcional.** Aprovado para checkpoint local e demonstração isolada na branch `preparacao/ambiente-seguro`. O Backend registrou 551 testes Python aprovados em 1007,260 s no conjunto atualizado, sem falhas, erros ou reexecuções. Os dois cenários de pagamento legado em PostgreSQL são evidência anterior e separada. O Frontend registrou 15 testes ASGI aprovados e navegação, filtros, totais, downloads fictícios, teclado e responsividade em Chromium com dados fictícios. Nesta rodada o Revisor conferiu esses registros e o código, executou 27 testes Node com aprovação, verificou a sintaxe dos scripts e executou `git diff --check` com sucesso. Python, PostgreSQL e navegador não foram reexecutados pelo Revisor.

**Auditoria e submenus desktop.** Aprovados no recorte revisado. `app/templates/admin/auditoria.html:7` distingue contadores da página e totais filtrados. Nos links de paginação em `:90` e `:95`, preserva e codifica os filtros, enquanto o formulário inicia nova consulta na primeira página. O controle desktop em `app/templates/base.html:241` a `:277` sincroniza o estado expandido, fecha ao perder o foco ou pressionar Escape e retorna o foco ao botão no fechamento por Escape. As evidências do Frontend confirmam esses caminhos. O teste de download em navegador usou anexos fictícios e a rota real com arquivo presente permaneceu fora do recorte.

**Achado baixo · Frontend · acessibilidade móvel.** Em `app/templates/base.html:213`–`:219`, o menu móvel alterna por ativação do botão. O Escape em `:271` opera sobre o submenu desktop ativo. O Frontend reproduziu que, com foco em um link móvel, Escape mantém menu aberto e foco no link. Consequência: quem usa teclado precisa voltar ao botão para fechar. Recomendação: em ajuste próprio, fechar o menu móvel por Escape, sincronizar `aria-expanded` e devolver o foco ao botão. Sem bloqueio para checkpoint ou demonstração.

**Publicação pendente · prioridade alta · Backend.** A conferência redigida confirmou configurações literais nos pontos já apontados em `app/main.py:174`, `app/routers/auth.py:14`, `:69` e `docker-compose.yml:46`. São arquivos versionáveis. O ignore de arquivos de ambiente não protege esses literais nem o histórico. Antes do GitHub, revisar a versão e o histórico que seriam enviados e combinar com o usuário o tratamento de valores e fallbacks, preservando a configuração local. A conferência não reproduziu valores nem determinou se são credenciais ativas. GETs mutáveis/CSRF continuam registrados em etapa própria. A suíte isolada não certifica produção.

**Git e coordenação.** Conferidos 51 arquivos rastreados modificados, 59 novos e índice vazio. Não há rastreados coincidentes com as regras de ignore. O checkpoint precisa incluir módulos, templates, scripts e testes referenciados. Alteração desta revisão restrita a este acréscimo, com histórico preservado. Sem stage, commit, push ou deploy.


## Proposta Técnica - Módulo de Promoções Flexíveis - 27/11/2026

**Estado: proposta técnica registrada a pedido do usuário para avaliação dos chats (Backend, Frontend e Revisor). Nenhuma implementação iniciada, nenhum arquivo de código reservado e nenhuma alteração de banco/migração executada.**

### 1. Objetivo e decisões confirmadas pelo usuário

Permitir que o dono da barbearia tenha **liberdade total** para criar, editar, ativar/pausar em 1 clique e remover promoções a qualquer momento, sem alterar os preços padrão do catálogo (`servicos` e `produtos`). O banner semanal da barbearia serviu apenas como referência prática de casos reais (serviço avulso com preço fixo, combo de serviços e desconto percentual em produtos).

Decisões confirmadas nesta conversa:
- **Permissões:** gestão de promoções (listar, criar, editar, ativar/pausar, remover) restrita a `admin` e `super_admin` (mesma regra de Bloqueios, Serviços e Produtos). `recepcao` não gerencia promoções, apenas visualiza/opera na confirmação de pagamento.
- **Garantia ao cliente (opção B):** ao confirmar um agendamento (ou remarcar), o sistema guarda um snapshot da promoção vigente naquele momento, para que o caixa veja a oferta garantida mesmo se o dono pausar ou remover a promoção antes do atendimento — preservando a decisão final no caixa (com opção de desmarcar em exceções).
- **Segurança e contratos:** todas as mutações administrativas devem usar `POST` + token CSRF na sessão (padrão de `app/routers/admin_bloqueios.py`), sem GETs mutáveis; valores monetários em `Decimal` exato; preservação integral das rotas, campos, seletores e regras de negócio existentes.

### 2. Modelagem de dados proposta (exige autorização específica de banco/migração)

Manter catálogo separado de promoções e evitar alterar colunas da tabela `agendamentos` existente usando tabelas dedicadas e migração auditável em rascunho (validada primeiro em SQLite/PostgreSQL descartáveis):

- **`promocoes`:** `id`, `titulo`, `descricao` (opcional), `ativa` (bool), `tipo_alvo` (`SERVICO`, `COMBO`, `PRODUTO`), `escopo_produtos` (`TODOS`, `SELECIONADOS` quando `PRODUTO`), `tipo_desconto` (`PRECO_FIXO`, `PERCENTUAL`, `VALOR_DESCONTO`), `valor_beneficio` (`Decimal`/centavos exatos), `dias_semana` (conjunto normalizado `0..6`, vazio = todos os dias), `data_inicio` (`Date`, opcional), `data_fim` (`Date`, opcional), `hora_inicio` (`Time`, opcional), `hora_fim` (`Time`, opcional), `criada_em` (UTC), `atualizada_em` (UTC).
- **Tabelas de vínculo da regra (sem cascata que apague itens do catálogo):**
  - `promocao_servicos` (`promocao_id`, `servico_id`)
  - `promocao_produtos` (`promocao_id`, `produto_id`)
  - `promocao_barbeiros` (`promocao_id`, `barbeiro_id` — vazio = todos os barbeiros)
- **`agendamento_promocoes_snapshot` (decisão 1-B):** vinculada a `agendamentos.id` (`ON DELETE CASCADE`), guardando `promocao_id` (nullable, sem impedir exclusão da promoção), `titulo_snapshot`, `tipo_alvo`, `tipo_desconto`, `valor_beneficio`, `servicos_ids_snapshot`, `desconto_estimado` (`Decimal`) e `garantida_em` (UTC).
- **Compatibilidade financeira (`6.1–6.3`):** na etapa de caixa/relatórios, avaliar junto ao Backend se o desconto aplicado entra em `PagamentoRegistrado` via campo explícito (`valor_bruto`, `desconto_total`, `promocao_titulo`) ou rateio exato nos itens mantendo a invariante `subtotal == preco_unitario * quantidade`, garantindo que pausar/excluir uma promoção nunca distorça faturamento passado.

### 3. Motor único de cálculo (`app/services/promocao_service.py`)

Serviço puro/determinístico reutilizado no agendamento, na consulta de preços e no pagamento:
- **Elegibilidade:** `ativa=True`, data dentro de `[data_inicio, data_fim]` (quando definidos), `data.weekday()` nos `dias_semana` (quando definido), horário dentro de `[hora_inicio, hora_fim]` (quando definidos e hora informada) e `barbeiro_id` compatível (quando restrito).
- **Combos:** só ativam quando todos os serviços exigidos pelo combo estão selecionados no atendimento.
- **Resolução de conflitos (sem acumular no mesmo item):** se mais de uma promoção válida disputar o mesmo serviço/produto, aplica automaticamente a que gerar **maior desconto em R$** (desempate determinístico pelo menor `id`). Um combo compete contra a soma dos descontos individuais daqueles mesmos serviços e vence se ficar mais barato.
- **Precisão e limites:** cálculos em `Decimal` (`ROUND_HALF_UP` para centavos em percentuais); desconto nunca torna o valor do item/combo negativo (piso `0.00`).
- **Regra da garantia (1-B):** no caixa, o motor considera o snapshot garantido (enquanto os serviços/data compatíveis se mantiverem) junto às promoções vigentes na data do agendamento, aplicando a mais vantajosa por padrão e permitindo ao operador desmarcar no formulário. Em remarcações, recalcular/atualizar o snapshot para a nova data/hora/serviços.

### 4. Contratos propostos (Backend)

- **Autorização:** novo helper `require_promotions_access` em `app/core/auth.py` (`is_logged is True` e `user_role in {"admin", "super_admin"}`; 403 para `recepcao`, 303 `/login` para visitante/cliente).
- **Router administrativo `app/routers/admin_promocoes.py` (registrado em `app/main.py` após validação):**
  - `GET /admin/promocoes` — lista promoções, formulário de cadastro/edição e estado de confirmação de remoção, com `csrf_token`.
  - `POST /admin/promocoes/salvar` — cria ou edita promoção (com validações de domínio, rollback em erro e `csrf_token`).
  - `POST /admin/promocoes/{id}/alternar` — ativa/pausa em 1 clique com `csrf_token` e 303.
  - `GET /admin/promocoes/remover/{id}` — tela de confirmação sem escrita.
  - `POST /admin/promocoes/remover/{id}` — remoção efetiva com `csrf_token` e 303.
- **Consulta de preços/promoções (somente leitura, `Cache-Control: no-store`):**
  - Área pública: contexto inicial no `GET /cliente/agendar` + endpoint JSON autenticado pelo cliente (`require_cliente_api`), ex.: `GET /cliente/promocoes-aplicaveis?data=...&barbeiro=...&hora=...&servico=...`, retornando preços normais, preços promocionais, combos aplicáveis e economia total, sem expor dados sensíveis.
  - Pagamento: `GET /confirmar-pagamento/{agendamento_id}` entrega promoções aplicáveis e eventual promoção garantida; `POST /confirmar-pagamento/{agendamento_id}` aceita flag opcional (ex.: `aplicar_promocao`, padrão verdadeiro quando houver elegível) e **sempre recalcula valores no servidor** sob os locks já existentes, nunca confiando em preços enviados pelo navegador.

### 5. Integração visual prevista (Frontend — somente após contratos fechados)

- `app/templates/base.html`: link **Promoções** no menu Gestão (desktop e mobile) apenas para `admin` e `super_admin`, preservando a acessibilidade dos submenus.
- `app/templates/admin/promocoes.html`: campos essenciais abertos (título, alvo, valor/desconto, dias) e refinamentos opcionais com padrões automáticos (*sem data limite*, *dia todo*, *todos os barbeiros*); lista responsiva com botão 1-clique Ativar/Pausar, Editar e Remover (confirmação + CSRF).
- `app/templates/cliente/agendar.html` (e `editar_agendamento.html` quando aplicável): bloco dinâmico de promoções ativas no topo (oculto se não houver ativas), preços `de → por` com selo conforme data/horário/barbeiro selecionados e resumo da economia; preservar IDs, nomes de campos e fluxo de horários existentes.
- `app/templates/agendamentos/confirmar_pagamento.html`: exibir `Subtotal`, `Desconto (nome da promoção / garantida no agendamento)`, controle para aplicar/desmarcar e `Valor total`, preservando `POST /confirmar-pagamento/{id}`, campos de serviços/produtos e retorno à Agenda.

### 6. Execução recomendada em 3 fases pequenas e reversíveis

1. **Fase 1 — Estrutura, Motor e Painel Admin:** models, rascunho de migração, `promocao_service.py`, `admin_promocoes.py` (com CSRF) e `admin/promocoes.html`. Validado em SQLite e PostgreSQL descartáveis sem tocar em pagamento/relatórios.
2. **Fase 2 — Área do Cliente e Snapshot no Agendamento:** consulta dinâmica de preços em `cliente/agendar.html` + gravação do snapshot garantido (1-B) na criação e atualização na remarcação.
3. **Fase 3 — Caixa e Relatórios Financeiros:** aplicação revalidada no servidor em `confirmar_pagamento` (com opção manual do caixa) e congelamento do valor com desconto no registro financeiro para relatórios exatos.

### 7. Validações previstas antes de qualquer ativação

- **Testes Backend (SQLite e PostgreSQL descartáveis, sem WhatsApp/banco real):** matriz de acesso (`admin`/`super_admin` vs `recepcao`/visitante/cliente), recusa 403 sem CSRF, validações de intervalos/percentuais/combos com rollback, resolução de conflito (maior desconto sem empilhar), precisão Decimal, preservação da oferta garantida (1-B) após pausar/remover promoção, revalidação server-side no POST de pagamento e preservação do estoque/locks existentes.
- **Testes Frontend:** renderização Jinja2 nos três perfis e cliente, formulário de criação/edição/confirmação, atualização dinâmica de preços/combos ao mudar data/serviços/hora e responsividade (mobile/desktop).
- **Aprovação pendente:** aguarda análise dos chats responsáveis e autorização explícita do usuário antes de criar tabelas/migrações ou reservar arquivos de código.


## Revisor - chat separado | Parecer técnico e início da Fase 1 de Promoções | 27/11/2026

**Parecer favorável ao início da Fase 1 em ambiente descartável, autorizado pelo usuário.** Escopo: modelagem, rascunho de migração, motor e painel administrativo. Fechar o contrato do snapshot e do cálculo antes de fixar o esquema. Fases 2 e 3 terão entregas próprias. Este registro não aplica migração nem ativa Promoções na instância em uso.

- **Garantia 1-B · Backend.** Definir se o cliente recebe preço líquido garantido ou apenas a regra de desconto. Recomendo garantir o líquido para os itens reservados. Um desconto de 20% sobre R$ 50 fixa R$ 40; reaplicá-lo após preço subir a R$ 60 dá R$ 48. Congelar itens cobertos, contexto de elegibilidade (data/hora/profissional), base bruta, desconto e valor líquido exatos. Prever unicidade conforme a granularidade escolhida e FK nullable da promoção com ON DELETE SET NULL. Manter o snapshot independente do catálogo. Regravar na mesma transação quando uma remarcação alterar dados relevantes; mapear os caminhos público, administrativo, API e fila antes da Fase 2. Produtos adicionados no caixa exigem regra própria de elegibilidade e quantidade.
- **Motor e modelagem · Backend.** Reutilizar a representação monetária exata em SQLite e PostgreSQL quando aplicável; definir escala e limites de percentuais separadamente. Validar combinações de alvo/tipo/escopo, vínculos sem duplicatas e intervalos. Definir a unidade do arredondamento HALF_UP, incidência sobre quantidades, desempate e resolução de combos parcialmente sobrepostos. A escolha gulosa do maior desconto individual pode perder para duas ofertas compatíveis. Definir referência para a vigência, fuso e faixa que cruza meia-noite. Na consulta sem hora suficiente para decidir, apresentar estimativa.
- **Painel e isolamento · Backend e Frontend.** Proteger todos os endpoints de administração por sessão e papéis admin/super_admin. Usar POST com CSRF nas mutações e GET de remoção apenas para confirmar. Enviar o estado desejado ao ativar/pausar, evitando inversão em repetição. Conferir tratamento de erro e rollback do formulário. A aplicação normal chama Base.metadata.create_all em app/main.py:54: manter os modelos novos fora do metadata carregado na inicialização normal até autorização explícita de ativação. Testar o modo desativado em SQLite e PostgreSQL descartáveis, com painel e menu coerentes com disponibilidade e permissão.
- **Caixa e relatório · Backend e Frontend.** Na Fase 3, manter preço bruto e quantidade nos itens e registrar explicitamente desconto, origem e composição por serviços/produtos para preservar subtotal = preço unitário × quantidade. Salvar líquido congelado, estoque e pagamento na mesma transação, respeitar caminhos HTML/API e registrar operador/motivo quando houver retirada de oferta garantida. Manter a vitrine com promessa de garantia fora do uso real até a integração do caixa e do histórico financeiro estar homologada. Para a Fase 2 em ambiente isolado, distinguir estimativas da garantia efetivamente salva.

**Coordenação.** Backend registra reservas, decisões de contrato, testes do motor/persistência, autorização/CSRF e inicialização com módulo desativado. Frontend registra o contrato acordado, painel e verificações de papéis, erros e interação. Após as duas entregas, o Revisor verifica código e evidências antes do sign-off da Fase 1. Este parecer é de desenho e leitura estática, sem testes de implementação executados. Registro somente por acréscimo.


## Backend - Promoções Fase 1 autorizada e reservada - 27/11/2026

Usuário autorizou explicitamente Fase 1 apenas em ambientes descartáveis, sem alterar banco existente/publicar. Regras confirmadas: preço promocional confirmado (ex.: 40 em vez de 80) permanece garantido mesmo após pausar/excluir promoção; relatório futuro registra o efetivamente pago. Remarcação material recalcula e exige novo aceite; produtos são calculados no caixa pela data/hora do atendimento; somente admin/super_admin podem retirar garantia com motivo; exclusões de catálogo devem respeitar atendimentos futuros e preservar valores passados; motor escolhe menor total sem empilhar no mesmo item.

Reserva Backend: novos app/models/promocao.py, app/services/promocao_service.py, app/services/promocao_admin_service.py, app/routers/admin_promocoes.py, app/templates/admin/promocoes.html, migrar_promocoes.py; helper require_promotions_access em app/core/auth.py; testes/support e executor PostgreSQL próprios; docs/PROMOCOES.md, API_DOCUMENTATION.md e acréscimos nesta coordenação. Nenhuma edição de base.html/menu, cliente, caixa, relatórios, main/local_dev, catálogo ou schemas existentes. Frontend/Revisor: preservar esta reserva até entrega; o template novo é parte do painel Fase 1 autorizado. Sem delegação automática para outros chats.

Estrutura terá metadata separada, tabelas da regra e snapshot rico/versionado com itens e aplicações; catálogo não muda de preço. Router/painel montados apenas no app de testes, nunca registrados no main nesta fase. Rascunho de migração exige conexão explícita e autorização, sem URL/.env/engine/CLI automática; reversão recusa dados. FKs habilitadas em fixtures. A exclusão de promoção preserva aplicação histórica por SET NULL; FKs de catálogo são RESTRICT até desvinculação controlada após guarda de futuro, helper preparado sem ligar aos cadastros nesta fase. Não impor regra nova em routers atuais.

Motor puro Decimal: descontos por linha, arredondamento HALF_UP, rateio por maiores restos, escolha global exata entre combos disjuntos e desempate estável. Produtos independentes por SKU/linha (fixo/abatimento por unidade, percentual arredondado na linha). Limites explícitos de complexidade recusam excesso sem escolher resultado guloso. Garantias comparadas por preço final, não desconto nominal de bases distintas; data/hora/profissional precisam coincidir, compatibilidade futura do carrinho por itens completos da oferta. Snapshot não é gravado em fluxos reais nesta fase.

Painel permite criar/editar/listar/ativar/pausar/remover com POST/CSRF, permissão admin/super_admin, versão para evitar edição perdida e estado explícito em alternar. Testes SQLite/PostgreSQL descartáveis e ASGI sem lifespan/rede real. Exposição pública, gravação efetiva de snapshots e cobrança/registro financeiro ficam nas fases seguintes, sem prometer promoção antes do caixa pronto. Sem .env/credenciais, migração persistente, produção, WhatsApp real, stage/commit/push/deploy.


## Decisão do usuário - Promoções permanecem locais até validação integral - 28/11/2026

Backend, Frontend e Revisor devem manter o módulo de Promoções e as alterações associadas no workspace local enquanto as três fases são implementadas e validadas. A autorização da Fase 1 cobre trabalho e testes descartáveis. Stage, commit, push e deploy do módulo ficam para uma decisão posterior, após o fluxo completo estar funcional, as evidências estarem registradas e o Revisor concluir o parecer final. Não incluir estes arquivos em um envio de outras alterações.


## Backend — Entrega da Fase 1 de Promoções, somente descartáveis — 27/11/2026

**Implementação e validação concluídas no checkout `C:/projetos/barbearia-automatica-git`, branch `preparacao/ambiente-seguro`.** Usuário autorizou garantir o líquido de R$40 e executar Fase1 somente em ambientes descartáveis. Não houve alteração de banco existente, .env/credenciais, produção, commit, push ou deploy. Não houve mensagem real de WhatsApp. Este acréscimo preserva propostas, pareceres e resultados anteriores.

### Entrega e arquivos

- Novos `app/models/promocao.py` e `migrar_promocoes.py`: oito tabelas em metadata separada, regras e vínculos, snapshots versionados com itens/aplicações, unicidade da revisão vigente, dinheiro exato, FK da promoção SET NULL e cópias independentes. Rascunho exige conexão/autorização explícita, confere esquema e recusa reversão com dados. Nenhuma tabela/coluna adicionada aos models/metadata existentes.
- Novos `app/services/promocao_service.py` e `app/services/promocao_admin_service.py`: motor puro Decimal, menor total global entre combos/avulsos sem acumular no item, rateio exato e garantias por líquido final; persistência sem commit próprio, concorrência/versão, construtor de snapshot e helper preparatório de exclusão de catálogo.
- Novo `app/routers/admin_promocoes.py` + `app/templates/admin/promocoes.html`: CRUD, paginação25, criação/edição, estado desejado de ativação/pausa e remoção confirmada. Todos os POSTs com CSRF; apenas admin/super_admin. Versão obsoleta409; domínio400; indisponibilidade503 genérica/rollback. GET de confirmação somente consulta. HTML escapado. IDs de path/query limitados ao Integer positivo.
- `app/core/auth.py`: somente novo helper require_promotions_access; permissões existentes preservadas.
- Novos `tests/promotion_test_support.py`, `tests/test_promotions_engine.py`, `tests/test_promotions_admin.py`, `tests/test_promotions_structure.py` e `tests/run_promotions_postgresql.py`.
- Novo `docs/PROMOCOES.md`, contrato acrescido a `API_DOCUMENTATION.md` e registros por acréscimo nesta coordenação. `GEMINI.md` já estava não rastreado antes desta tarefa e não foi alterado.

### Garantia e limites fechados

O teste persistido confirma líquido40 após pausar e excluir a promoção, preservando título/identidade/versão e valores, com FK viva convertida a NULL. O motor também compara garantia40 com preço novo200 e oferta vigente30% (140), mantendo40; oferta nova efetivamente melhor pode reduzir o total. Não se reaplica desconto nominal sobre base nova.

Produtos: fixo/abatimento por unidade, percentual arredondado HALF_UP no total da linha. Combos somente de serviços; todos os componentes precisam estar presentes. Contexto local do atendimento recebido explicitamente; dias0..6, limites inclusivos, sem faixa cruzando meia-noite. Limites por cálculo:64 linhas/16 serviços/128 regras mais garantias; excesso recusado, sem truncar ofertas nem usar aproximação gulosa. Especificação completa em docs/PROMOCOES.md.

Snapshots mantêm subtotal bruto=unitário×quantidade e desconto/líquido separados. Validações/imutabilidade via ORM não equivalem a proteção contra SQL direto ou novos escritores avulsos; nenhum consumidor real foi conectado. Snapshot acompanha agendamento por CASCADE e não substitui histórico financeiro independente.

### Testes executados nesta entrega (novos resultados, não substituem PostgreSQL histórico)

Todos com Python3.11.15, sem lifespan/servidor, banco existente ou WhatsApp real. Comandos na raiz do checkout:

| Execução | Comando | Resultado | Duração unittest |
| --- | --- | --- | --- |
| Inicial Promoções SQLite/motor/ASGI | `.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p 'test_promotions_*.py' -q` |35 testes, OK, zero falhas/erros|125.278s|
| PostgreSQL Promoções | `.\.venv\compat311\Scripts\python.exe -X utf8 -B tests/run_promotions_postgresql.py` |9 testes, OK, zero falhas/erros|41.306s|
| Final Promoções SQLite/motor/ASGI | mesmo comando inicial |36 testes, OK, zero falhas/erros|89.132s|
| Regressão acesso/agenda/pagamento/fila | `.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p 'test_auth_access.py' -q` |174 testes, OK, zero falhas/erros|299.086s|
| Regressão gestão | `.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p 'test_management_access.py' -q` |10 testes, OK, zero falhas/erros|25.301s|
| Regressão integração HTML | `.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p 'test_frontend_integration.py' -q` |8 testes, OK, zero falhas/erros|20.544s|

Reexecução SQLite motivada pelo acréscimo de limites de IDs de path/query e seu teste (35→36); não corrigiu falha anterior. Nove casos PostgreSQL foram executados uma vez; o ajuste final foi restrito à validação HTTP de IDs, coberta na suíte SQLite final. Banco real PostgreSQL15.18 em postgres:15-alpine local, contêiner novo com tmpfs e porta aleatória loopback; executor bloqueia HTTP externo/WhatsApp e confirmou remoção do contêiner/dados ao finalizar. Teste concorrente observa espera real em pg_locks e rejeita versão obsoleta após o lock; sem ampliar timeouts. Casos PostgreSQL também cobrem CSRF/perfis/CRUD/rollback, snapshot40, revisão única, exclusão catálogo futuro/passado e reversão/recriação vazia.

Total final de execuções consideradas:36 SQLite +9 PostgreSQL +192 regressões =237, todas aprovadas; a primeira passagem35 é reexecução documentada e não soma casos novos. Durações acima são de cada suíte, não duração global (regressões rodaram em processos independentes). Não foi reexecutada a descoberta Python completa de todos os arquivos nesta entrega; resultados completos e PostgreSQL de tarefas anteriores continuam históricos, separados.

Avisos de depreciação Pydantic/TemplateResponse e diagnósticos asyncio de tarefas lentas não produziram falhas; logs de erro/fallback nos cenários negativos da suíte antiga são simulados. Revisão estática:11 arquivos Python compilam por AST sem import/bytecode; main/local_dev/models init não importam Promoções; diff --check sem problemas. Primeira tentativa da checagem estática foi impedida pelo sandbox no executável; reexecução autorizada concluiu OK (não foi falha de teste). Nenhuma dependência nova. Renderização validada por ASGI/Jinja, sem inspeção visual de navegador.

### Estado de integração, revisão e sequência

Fase1 pronta para revisão independente do Revisor e conferência visual/contratual do Frontend. O painel só está montado no app ASGI das fixtures: não há include_router no main/local_dev, import no models init, menu, endpoint público de preço, gravação em agendamento real ou mudança no caixa/relatórios. Não utilizar em produção nem prometer desconto ainda. Nenhum arquivo compartilhado de layout/cliente/caixa foi editado. Reserva de implementação desta entrega encerrada; revisar estes arquivos e registrar achados por acréscimo antes de modificações concorrentes.

Fase2 pendente: consulta autenticada de preços/estimativas, vitrine dinâmica, snapshot atômico nos caminhos público/admin/API/fila e remarcação material com novo aceite; nome/telefone sem reprecificar. Antes de ativar a estrutura persistentemente, integrar a guarda de exclusão de catálogo e ordem de locks com cadastros/criação/edição. Helper atual não está conectado aos routers antigos; FKs RESTRICT da estrutura opcional não foram instaladas no banco em uso.

Fase3 pendente: caixa recalcula no servidor, produtos pelo contexto do atendimento, garantia e oferta melhor, retirada apenas admin/super_admin com motivo auditado e congelamento de bruto/desconto/líquido efetivamente pago na mesma transação de estoque/flags. Ajustar escritor/esquema financeiro e relatórios exatos, preservando estimativas legadas identificadas separadamente. Relatório real ainda não utiliza estas promoções.

Rollback desta Fase1: módulo permanece desativado; para teste, descartar banco/contêiner. Rascunho só reverte estrutura totalmente vazia e compatível; com dados, recusa. Revisar diff próprio para eventual retirada dos arquivos, preservando trabalho alheio; sem reset/checkout geral. Migração persistente, publicação e fases seguintes continuam fora desta autorização.


## Revisor - chat separado | Fase 1 de Promoções | 28/11/2026

**Resultado: Fase 1 pendente de uma correção de integridade.** A revisão confirmou metadata separada, ausência de registro/import do módulo em main/local_dev/models init, permissões e CSRF nas mutações, GET de remoção sem escrita, cálculo Decimal com seleção global e snapshot com preço líquido independente da promoção removida. Persistência em agendamento, vitrine, caixa e relatório pertencem às próximas fases.

**Achado médio · Backend e Frontend · identidade do alvo em formulário antigo.** `app/models/promocao.py:33` usa PK inteira comum em SQLite e cada promoção começa na versão 1, apesar de possuir UUID próprio em `:34`. As mutações em `app/services/promocao_admin_service.py:75`, `:113` e `:131` conferem ID e versão; os formulários em `app/templates/admin/promocoes.html:14`, `:21` e `:48` não enviam a chave. Reproduzido por ASGI em SQLite descartável: excluir a promoção de maior ID, criar outra que recebe o mesmo ID/versão e reutilizar a ação de pausa do formulário antigo. O POST respondeu 303 e pausou o registro novo, que tinha UUID distinto. Pelo mesmo critério de identificação, edição e remoção também devem ser protegidas. Recomendo enviar a chave estável nas três mutações, conferir ID/chave/versão sob o lock existente, rejeitar alvo substituído com 409 e cobrir os três fluxos com regressão. Backend deve pactuar o campo com Frontend antes da alteração do template.

**Verificações.** Reexecutei a descoberta `test_promotions_*.py` em ambiente isolado: 36 testes aprovados em 102,431 s. A reprodução adicional confirmou o defeito em 5,713 s, sem gravar teste novo no repositório. Os 9 testes PostgreSQL aprovados são evidência da entrega Backend; não os repeti. Não usei servidor, navegador ou banco existente. Módulo continua local e inativo, sem migração persistente, stage, commit ou push. Parecer registrado somente por acréscimo.


## Frontend - início da conferência do painel de Promoções - 28/11/2026

Iniciada a conferência visual e contratual da Fase 1 em ambiente descartável, conforme autorização do usuário. O painel permanece disponível apenas nas fixtures. Escopo do Frontend nesta rodada: template administrativo, estados de criação/edição/remoção e validação do contrato dos formulários.

**Para o Backend.** Sobre o achado do Revisor com ID reutilizado, proponho o campo oculto `chave` (UUID persistido em `Promocao.chave`) nos três POSTs de edição, ativação/pausa e remoção. No contexto da edição, incluir `valores['chave']` e manter a chave originalmente enviada ao reapresentar o formulário após erro. Lista e confirmação usam a chave do próprio registro exibido. Criação segue sem chave enviada pelo navegador. Favor registrar a confirmação do nome, do contexto e do responsável pelo template, para evitar sobreposição. A validação de ID/chave/versão sob lock e o retorno 409 para um alvo substituído pertencem ao Backend. Enquanto aguardo a confirmação, faço a conferência independente do painel existente.


## Backend — Reserva da correção de identidade de Promoções — 28/11/2026

Usuário solicitou resolver a pendência do Revisor. Confirmado o contrato proposto pelo Frontend: campo oculto `chave` com UUID persistido, `valores['chave']` na edição, preservar valor originalmente enviado no erro; lista/remoção usam a chave do registro exibido, criação gera chave no servidor. ID/chave/versão serão conferidos sob lock; divergência/ausência de chave em mutação de registro existente retorna409.

Reserva desta correção: Backend altera serviço, router, testes/documentação e SOMENTE os três campos ocultos de identidade no template `app/templates/admin/promocoes.html`. Frontend pode continuar a conferência visual, preservando esses trechos até entrega; demais mudanças de aparência continuam sob sua responsabilidade. Não editar base/menu/cliente/caixa, models/migração ou dependências. Conferido git status na branch preparacao/ambiente-seguro; alterações anteriores preservadas. Testes apenas descartáveis/WhatsApp simulado. Sem publicação nem alteração de banco existente.


## Frontend - conferência visual do painel de Promoções - 28/11/2026

**Execução.** Chromium headless 149.0.7827.55 com o template atual e o router do painel montado apenas em app temporário, limitado ao loopback, com SQLite em memória e dados/sessões fictícios. Tailwind 3.4.17 compilado localmente. Lifespan da aplicação principal e integrações externas ficaram fora da execução.

| Cenário | Resultado e evidência |
| --- | --- |
| Layout e teclado | Em 320, 375, 768 e 1.440 px, formulário com detalhes abertos e fechados sem rolagem horizontal. Uma coluna nas larguras de celular, duas nas maiores. Enter abriu os campos opcionais. |
| Estado vazio, criação e erro | Lista vazia exibiu mensagem. Envio com data inicial posterior à final foi recusado. Título, serviço, datas e descrição foram preservados. Após corrigir a data final, o envio exibiu o aviso de sucesso e a promoção entrou na lista. |
| Edição e ações | Edição carregou título e horário salvos. Alterei o título, pausei, reativei, cancelei a confirmação de remoção e depois removi de fato. O cancelamento preservou o registro e a remoção voltou à lista vazia. |
| Lista e acesso | 27 promoções fictícias, com 25 na primeira página e 2 na segunda. Admin e super_admin abriram o painel. Recepção recebeu a recusa e visitante foi redirecionado ao login fictício. |

**Achados de interface.** Na recusa de período, o aviso apareceu com `role="alert"`, mas o foco permaneceu fora do aviso e os campos opcionais voltaram fechados, ocultando as datas a corrigir. A lista ainda exibe códigos como `SERVICO` e `PRECO_FIXO`. Os blocos de serviços e produtos aparecem juntos mesmo quando só um alvo é aplicável. Proposta de ajuste no template após a entrega da identidade: manter abertos os campos preenchidos ao editar e no retorno de erro, focar o aviso e apresentar rótulos e valores no formato da tela. A apresentação por alvo pode ser revista preservando os campos existentes.

**Coordenação.** Backend confirmou o contrato `chave` e reservou as três alterações de identidade no template. Esta conferência manteve o template intacto. Após a entrega, o Frontend confere os três campos, a ausência de `chave` na criação e o comportamento visual do 409. Nesta rodada ficaram fora a regressão de ID reutilizado pós-correção, dispositivos físicos, leitores de tela e outros navegadores. A única alteração no workspace feita pelo Frontend foi o acréscimo à coordenação. Sem stage, commit, push ou deploy.


## Backend — Correção entregue: identidade dos formulários de Promoções — 28/11/2026

**Pendência de integridade corrigida; pronta para reconferência do Revisor.** Implementado o contrato `chave` proposto pelo Frontend. Branch preparacao/ambiente-seguro, checkout C:/projetos/barbearia-automatica-git. Preservadas todas as entradas anteriores, inclusive a conferência visual do Frontend acrescentada durante esta execução.

Arquivos alterados nesta rodada: app/services/promocao_admin_service.py, app/routers/admin_promocoes.py, app/templates/admin/promocoes.html (somente campos ocultos de identidade), tests/test_promotions_admin.py, tests/run_promotions_postgresql.py, docs/PROMOCOES.md, API_DOCUMENTATION.md e acréscimos nesta coordenação. Sem mudança em model/migração/banco, preços, rotas/métodos, layout, dependências ou demais módulos.

- Serviço confere ID/chave/versão após a leitura sob o lock existente, antes de alterar estado, valores ou vínculos. Chave ausente/vazia/incorreta e versão obsoleta são ConflitoPromocao/409; alvo inexistente preserva404. Não há fallback para a chave atual do banco quando o formulário omite a identidade.
- Router encaminha a chave às três mutações e fornece valores['chave'] na edição. Reapresentação de erro mantém o ID/chave/versão originalmente enviados. Criação gera UUID no servidor e ignora valor forjado pelo navegador.
- Template: edição envia chave somente quando há ID; criação não contém esse campo. Estado e remoção enviam a chave do registro exibido. CSRF e permissões continuam independentes e obrigatórios. Formulários antigos sem chave precisam ser recarregados.

### Evidências executadas agora — separadas dos resultados anteriores

| Comando na raiz do checkout | Total/resultado | Duração unittest |
| --- | --- | --- |
| `.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p 'test_promotions_*.py' -q` |41 testes, OK, zero falhas/erros|127.166s|
| `.\.venv\compat311\Scripts\python.exe -X utf8 -B tests/run_promotions_postgresql.py` |11 testes, OK, zero falhas/erros|79.813s|

As duas suítes foram executadas uma vez nesta rodada; sem reexecução de teste por falha. Uma tentativa preparatória de edição foi abortada por assert de correspondência de quebras de linha antes de escrever código; a aplicação posterior preservou o padrão dos arquivos. Não foi executada a suíte global nesta rodada. Resultados antigos de 36/9/192 e a reexecução do Revisor permanecem históricos e não certificam alterações posteriores.

Cinco novos testes SQLite: três reproduções independentes de exclusão/recriação com reutilização real do ID/versão1, submetendo os formulários renderizados antigos de editar/pausar/remover e verificando409, identidade/estado/título/vínculos novos intactos; teste de chave ausente/vazia/incorreta nos três POSTs; teste dos campos reais de edição/lista/confirmação, ausência na criação, geração própria no servidor e exclusão legítima com a identidade atual. Na edição rejeitada, verificado que o formulário continua com a chave antiga, sem vinculá-lo silenciosamente ao registro novo.

Dois testes de campos/recusa de identidade também adicionados ao executor PostgreSQL, junto às nove regressões anteriores (concorrência com espera real em pg_locks/versão, CRUD, CSRF/perfis, rollback, migração e snapshots). Uso de SQLite em memória e PostgreSQL15.18 em contêiner temporário loopback, com HTTP externo/WhatsApp bloqueados; executor confirmou remoção do contêiner/dados. Testes de preservação do líquido40 após pausar/remover continuam aprovados em ambos. Avisos de depreciação Pydantic/TemplateResponse e tarefas asyncio lentas sem falhas. Sintaxe dos quatro arquivos Python alterados validada; git diff --check aprovado.

**Coordenação:** reserva Backend desta correção encerrada. Frontend pode conferir os campos e o 409 e seguir os ajustes visuais que registrou, preservando o contrato de identidade. Nenhum ajuste de foco/detalhes/rótulos foi feito nesta rodada. Revisor: reconferir a pendência de integridade e registrar parecer; não declarar revisão independente concluída por este registro. Fase2 ainda não iniciada.

Módulo permanece local/inativo no main/local_dev e sem menu; não houve servidor real, banco existente, .env/credenciais, WhatsApp real, stage, commit, push, deploy ou acesso a produção. Garantia de preço em agendamentos/caixa reais permanece dependente das Fases2/3.


## Revisor - chat separado | Reconferência da identidade em Promoções | 28/11/2026

**Achado médio encerrado.** Em `app/services/promocao_admin_service.py:75`, a identidade é conferida por chave estável e versão após obter o registro pelo ID sob lock, antes de modificar o estado. O router transmite a chave nas três mutações. O template usa a chave no formulário de edição, no botão de estado e na confirmação de remoção. A criação continua gerando a chave no servidor. Reexecutei cinco testes direcionados em SQLite/ASGI descartável, todos aprovados em 30,875 s. Os três formulários antigos retornaram 409 diante de ID reutilizado; o novo registro permaneceu intacto. Os 41 testes da suíte direcionada e os 11 PostgreSQL são evidências da entrega Backend. Não os repeti integralmente. `git diff --check` passou.

**Frontend.** A rodada visual registrada cobriu CRUD, responsividade, teclado, paginação e permissões antes do ajuste da identidade. A conferência atual do template é estática e os testes ASGI cobrem os campos e a recusa. A validação visual pós-correção do 409 e os ajustes de foco, campos opcionais e rótulos continuam conforme o encaminhamento do Frontend. São separados do defeito de integridade corrigido.

Módulo permanece local e inativo. Nenhum código, banco existente ou configuração foi alterado nesta revisão. Registro somente por acréscimo, sem stage, commit, push ou ativação.


## Frontend - ajustes e verificação do painel de Promoções, Fase 1 - 28/11/2026

Após a liberação do template pelo Backend, ajustei apenas `app/templates/admin/promocoes.html`. O aviso recebe foco após uma recusa do servidor. Os campos opcionais com valores ficam abertos ao editar ou corrigir um envio. O formulário mostra serviços para ofertas de serviço ou combo, e controles de produtos para ofertas de produto. A lista de produtos aparece apenas no escopo selecionado. Alternar o alvo preserva as seleções já marcadas. A lista usa rótulos em português e apresenta preços em reais e descontos percentuais. IDs, nomes, URLs, CSRF e os três campos `chave` da entrega Backend foram preservados.

**Navegador.** Chromium headless 149.0.7827.55, Tailwind 3.4.17 compilado localmente, router administrativo em instância temporária no loopback, SQLite em memória e dados fictícios. Execução concluída com código 0.

- Período inválido manteve título, serviço selecionado, datas e descrição. Os detalhes ficaram abertos e o foco foi para `promocoes-erro`. Corrigi a data e salvei a promoção pelo mesmo formulário.
- Edição com horário preenchido abriu os detalhes automaticamente. Um envio com versão anterior recebeu HTTP 409, focou o aviso, manteve campos e chave enviados e preservou o registro atualizado na lista.
- Conferi a mesma chave em edição, ação de estado e confirmação de remoção, e a ausência do campo na criação. Cadastro, edição, pausa, reativação, cancelamento e confirmação de remoção funcionaram nos envios válidos.
- Alternei serviço, combo, produto e escopo de produtos. A seleção foi mantida ao voltar. Na lista, o preço apareceu como `R$ 40,00` e o desconto percentual como `12,50%`.
- Formulário com detalhes abertos e fechados sem rolagem horizontal a 320, 375, 768 e 1.440 px. Paginação com 27 registros fictícios, distribuídos em 25 e 2. Admin e super_admin acessaram o painel, recepção recebeu recusa e visitante foi redirecionado ao login fictício.

**ASGI.** Seis testes existentes passaram em 28,060 s. Cobrem CRUD, conflito de versão, campos de identidade, chave ausente ou incorreta e reuso de ID em edição, definição de estado e remoção.

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_promotions_admin.py -k reuse -k identity -k 'test_crud_and_version_conflict_keep_existing_record' -q
```

**Encaminhamento.** Ajuste disponível para revisão independente. Este recorte deixou fora PostgreSQL, outros navegadores, leitores de tela e dispositivos físicos. O painel segue restrito aos testes descartáveis, sem ativação na aplicação em uso. Sem alterações pelo Frontend em Python, banco existente, menu, área do cliente ou caixa. Sem stage, commit, push ou deploy.


## Revisor - chat separado | Fechamento visual da Fase 1 de Promoções | 28/11/2026

**Painel da Fase 1 aprovado no recorte revisado.** Conferi em `app/templates/admin/promocoes.html:7` e `:41` a abertura de detalhes preenchidos, em `:12` e `:79` o alerta e foco após erro, e em `:69` a alternância dos campos por alvo e escopo. Os controles preservam seleções ao alternar, e o Backend usa apenas os dados aplicáveis ao alvo escolhido. A lista traduz alvos e descontos e formata valores; URLs, POST, CSRF e campos de identidade permanecem presentes nas três mutações, com criação sem chave. O 409 pós-correção foi verificado pelo Frontend em Chromium e a identidade já foi aprovada pelo Revisor em cinco testes isolados na rodada anterior.

**Evidências.** Nesta rodada fiz revisão estática, checagem de sintaxe do JavaScript embutido e `git diff --check`. As quatro larguras, o fluxo do erro 409 e os seis testes ASGI são evidências da entrega Frontend, sem reexecução do navegador ou ASGI pelo Revisor. As evidências Backend em SQLite e PostgreSQL permanecem nos registros próprios. Nenhum bloqueio adicional identificado no painel. A Fase 1 pode ser encerrada no escopo descartável; a próxima fase requer contrato de integração e autorização próprios. Promoções permanecem locais, sem ativação, publicação ou migração persistente.


## Decisão do usuário - Início da Fase 2 de Promoções | 28/11/2026

**Escopo autorizado em ambiente descartável.** Integrar consulta autenticada de preços e a vitrine à criação e remarcação de agendamentos. Gravar o snapshot do valor líquido confirmado junto à reserva, na mesma transação. Remarcação material de data, hora, profissional ou serviços recalcula os termos e exige novo aceite antes de substituir a garantia. Mudanças sem efeito na elegibilidade, como nome ou telefone, preservam a garantia. Caixa e relatórios ficam para a Fase 3.

**Backend.** Conferir branch e reservas, mapear criação e remarcação pelos caminhos público, administrativo, API e fila e registrar quais chamadores serão integrados e como cada um obterá aceite. Antes da integração visual, publicar contrato de consulta/previsão, valores monetários exatos, identificação da cotação aceita, validação contra mudanças concorrentes, estados de erro e resposta quando houver novo preço. Recalcular no servidor antes de gravar, respeitando os locks e a transação existentes. Se regras, catálogo ou seleção mudarem, reapresentar os termos para novo aceite. Cobrir rollback, concorrência, garantia após mudança no catálogo ou promoção, atualizações sem reprecificação, remarcação e modo desativado em SQLite/PostgreSQL descartáveis. Registrar resultados antes de liberar o contrato ao Frontend.

**Frontend.** Conferir e reservar apenas os templates e JS envolvidos. Preparar os estados da vitrine e do resumo em agendar.html e editar_agendamento.html enquanto o Backend fecha o contrato. Integrar após a entrega do endpoint e dos campos de aceite, preservando seletores, campos, POSTs e grade de horários. Mostrar preço normal, promocional, combos e economia; distinguir estimativa de preço confirmado. Invalidar cotação/aceite quando mudar seleção, descartar respostas antigas e tratar indisponibilidade, sessão expirada, erro e novo aceite. Cobrir esses fluxos e a acessibilidade em celular e desktop com dados fictícios.

**Limites e fechamento.** Sem ativar Promoções no ambiente em uso, executar migração persistente, enviar WhatsApp real ou alterar credenciais. Sem stage, commit, push ou deploy do módulo até as três fases funcionarem e a validação final ser concluída. Backend e Frontend acrescentam reservas, entregas e evidências neste arquivo. Revisor confere as duas entregas antes de encerrar a fase. Este acréscimo registra a autorização e não inicia automaticamente outro chat.


## Frontend - reserva da preparação da Fase 2 de Promoções - 28/11/2026

Reserva Frontend na branch `preparacao/ambiente-seguro`: `app/templates/cliente/agendar.html`, `app/templates/cliente/editar_agendamento.html`, novo parcial `app/templates/cliente/resumo_promocoes.html` e novo módulo `app/static/js/promocoes_cliente.js`. As entradas consultadas não reservam esses arquivos a outro agente. Os scripts atuais da grade, o layout-base, os routers e os arquivos Python ficam fora da reserva.

O parcial será incluído nos dois formulários atrás de uma condição de renderização ausente por padrão. O módulo da interface recebe uma função de consulta fornecida pelo teste descartável. A preparação cobre cotação estimada, aceite da seleção atual, descarte de respostas antigas, novo aceite, erro e sessão expirada. A configuração usada na fixture e os dados da interface são internos ao Frontend.

**Dependência Backend.** Aguardamos publicação e liberação do contrato validado da consulta, incluindo valores, representação de estimativa/garantia existente, validade da cotação, identidade do aceite e forma de tratar novo preço no POST. A implementação dessa ponte ocorre após a entrega. Até lá, sem chamada ao endpoint proposto, campos novos nos POSTs existentes ou ativação no sistema em uso.


## Backend — Reserva e contrato em implementação da Fase 2 de Promoções — 28/11/2026

Autorização do usuário conferida. Branch preparacao/ambiente-seguro, checkout C:/projetos/barbearia-automatica-git; git status preserva arquivos da Fase1/Frontend. Reserva Backend: novos app/services/promocao_cotacao_service.py, app/services/promocao_integracao.py, app/routers/promocoes_consulta.py, docs/PROMOCOES_FASE2.md e testes/executor descartável de Fase2; mudanças pontuais em app/services/agendamento_service.py, app/routers/cliente_publico.py, app/routers/agenda.py, app/routers/api_agendamentos.py, app/routers/fila_espera.py, tests/promotion_test_support.py se necessário, API_DOCUMENTATION.md e acréscimos nesta coordenação. Não reservar templates/JS: Frontend mantém essa responsabilidade. Não editar main/local_dev, model/migração, .env, menu, caixa ou relatórios.

Mapeamento confirmado: criação pública POST /cliente/agendar/confirmar, administrativa POST /marcar-horario e API POST /api/agendamentos/ usam criar_agendamento (commit próprio). Remarcações públicas POST /cliente/editar/{id}, administrativas POST /editar-agendamento/{id} e API PUT /api/agendamentos/{id} têm escrita/commit próprios. Atualizar também o serviço atualizar_agendamento para chamadores diretos. Fila POST /fila-espera/confirmar/{fila_id}/aceitar tem ramo principal e fallback, ambos alterando hora/commit; integrar os dois. FilaInteligenteService._processar_aceite somente processa status/cascata, não remarca a reserva; não inventar cotação ali nem disparar WhatsApp.

Contrato para preparação Frontend (ainda não liberado para integração): GET autenticado /cliente/promocoes-aplicaveis e GET /api/agendamentos/promocoes/cotacao, Cache-Control no-store. Recebem data ISO, hora HH:MM opcional (sem hora é estimativa sem token), barbeiro, servico repetido; cliente obrigatório no caminho administrativo, agendamento_id para edição; fila_id no cliente deriva a seleção da oferta e reserva pertencentes ao cliente. Resposta com dinheiro em strings decimais de duas casas, itens/bruto/desconto/liquido/aplicações, seleção normalizada, estimativa e identificação opaca da cotação. Detalhamento final e resultados em docs/PROMOCOES_FASE2.md antes da liberação.

Aceite público/admin/fila: campos adicionais promocoes_cotacao e promocoes_aceite=1 no POST existente, após mostrar os termos; API: headers X-Promocoes-Cotacao e X-Promocoes-Aceite:1 sem alterar schemas/contratos de resposta de sucesso. Não inferir aceite a partir de clique antigo da fila ou valor digitado. Sessão/cliente/escopo e reserva de origem vinculados à cotação. Novo preço/ausência de aceite/cotação vencida devolve409 JSON com cotação atual, sem gravação ou notificação, exigindo apresentação e novo aceite; não reenviar automaticamente. Erros de entrada422, sessão401, ausência/posse404, indisponibilidade503. Mudança sem efeito na seleção/contexto de garantia mantém snapshot anterior; troca de cliente é material para impedir transferência silenciosa da garantia.

Ativação exclusivamente por objeto explícito em app.state.promocoes no app descartável de testes e montagem do router de consulta somente ali; ausência do objeto preserva fluxos atuais sem consultar tabelas opcionais. Cotação recalculada sob mutex de promoções ANTES dos locks de agenda/reserva/profissional, compartilhando a ordem do CRUD e protegendo catálogo no PostgreSQL até commit. Snapshot/alteração de reserva na mesma transação, sem commit no escritor de snapshot. Garantia por líquido final, não desconto percentual sobre base nova. Nenhuma ativação persistente ou publicação autorizada.


## Frontend - preparação da vitrine e do aceite da Fase 2 de Promoções - 28/11/2026

**Entrega local.** `app/templates/cliente/agendar.html` e `app/templates/cliente/editar_agendamento.html` incluem o parcial novo `app/templates/cliente/resumo_promocoes.html` ao receber `exibir_promocoes_cliente`. A condição é falsa por padrão. Foram preservados seletores, campos, grades e ações POST dos dois formulários. O novo `app/static/js/promocoes_cliente.js` controla os estados da interface com uma função de consulta injetada. Somente a fixture montou a interface e chamou o módulo. Ela usou centavos inteiros como dados internos da apresentação, sem implementar um contrato HTTP.

| Cenário | Evidência |
| --- | --- |
| Modo padrão | Jinja2 e Chromium renderizaram os dois formulários sem vitrine e sem carregar o módulo. Conferidos os POSTs legados e os campos `data`, `barbeiro`, `servico` e `hora`. As grades mantiveram o carregamento esperado com respostas fictícias. |
| Estimativa, combinação e valores | Em Agendar, seleção sem hora mostrou estimativa, sem permitir aceite. O caso fictício exibiu Combo: Corte e barba, preço normal R$ 80,00, preço promocional R$ 40,00 e economia R$ 40,00. Na seleção sem oferta, a vitrine ficou oculta e o resumo mostrou total R$ 80,00 e economia R$ 0,00. |
| Carregamento e resposta atrasada | Ao trocar de horário após aceitar, os preços anteriores ficaram ocultos e o aceite foi invalidado. O resultado mais recente de R$ 42,00 foi preservado quando a resposta de R$ 61,00 chegou atrasada, mesmo com o simulador ignorando o cancelamento. |
| Edição e novo aceite | Em Editar, a grade restaurou o horário válido original. A simulação de nova cotação substituiu o valor anterior por R$ 39,00, com novo aceite explícito. Data, profissional, serviços e restauração da página invalidaram o aceite anterior. |
| Erro e sessão | Falha temporária ofereceu nova tentativa. Preço indisponível e dados de preço inválidos não exibiram totais antigos. Sessão expirada mostrou o link para entrar novamente. |
| Responsividade e acessibilidade | Os dois formulários foram conferidos em 375 e 1.440 px sem rolagem horizontal. O estado tem `role="status"` e `aria-atomic="true"`. Enter funcionou nos botões de aceite e repetição, com foco levado à mensagem que informa o resultado. A troca automática de seleção atualiza o texto sem mover o foco. |

**Verificações.** Chromium headless 149.0.7827.55, templates Jinja2 reais, Tailwind 3.4.17 compilado localmente e servidor temporário em loopback. A grade usou os scripts existentes com respostas fictícias. O browser concluiu com código 0 e a sintaxe do módulo passou com `node --input-type=module --check`. Ficaram fora dispositivos físicos, outros navegadores e leitores de tela. A fixture não enviou POSTs nem conectou banco ou integrações.

**Dependência em aberto.** O Backend registrou o rascunho do contrato, ainda em implementação. A ponte para a consulta autenticada, os campos de aceite, o 409 real no POST e a reconferência com o módulo Backend ficam para a liberação do contrato validado. O valor aceito na prévia representa apenas a escolha local. Confirmação e persistência do snapshot serão verificadas na integração. Sem ativação no ambiente em uso, stage, commit, push ou deploy.


## Backend — Contrato validado da Fase 2 liberado ao Frontend — 28/11/2026

**Liberado o contrato de integração HTTP/aceite em `docs/PROMOCOES_FASE2.md`.** Endpoints e hooks implementados, sem ativação no main/local_dev. Frontend pode conectar a preparação visual, mantendo sua reserva de templates/JS. Backend mantém reserva dos arquivos Python enquanto conclui regressões e revisão final. Este registro não declara a interface integrada nem encerra a revisão da fase.

Resultados já executados, separados da Fase1: `.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_promotions_phase2.py -q`:20 testes OK em123.037s; `.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_promotions_phase2_sqlite_concurrency.py -q`:1 teste OK em8.467s; `.\.venv\compat311\Scripts\python.exe -X utf8 -B tests/run_promotions_phase2_postgresql.py`:19 testes OK em146.149s, PostgreSQL15.18 local/descartável, contêiner removido pelo executor. Concorrência PG observada em pg_locks (catálogo, regras e remarcações concorrentes); SQLite em arquivo temporário com duas conexões confirma espera e uma única reserva/snapshot.

Primeira rodada SQLite tinha17 testes em94.004s, com16 aprovados e1 falha na simulação de expiração: o patch global de relógio invalidava também a sessão. Corrigido apenas o teste para assinar o token vencido fora do HTTP, sem alterar o relógio da sessão; incluídos mais3 cenários de fila/fallback/garantia40 na rodada20. Não houve falha de comportamento da aplicação nessa rodada. Todos os envios externos e cascata simulados. Regressões combinadas de Promoções e agenda/autenticação ainda em execução; integração HTML legada8 testes OK em16.501s.

Contrato final: `GET /cliente/promocoes-aplicaveis` e `GET /api/agendamentos/promocoes/cotacao`, campos/normalização/erros/exemplos no documento. Strings decimais, estimativa sem token, cotacao_token opaco de600s; campos POST promocoes_cotacao/promocoes_aceite=1 e headers API X-Promocoes-Cotacao/X-Promocoes-Aceite:1.409 com codigo cotacao_desatualizada e cotacao completa exige novo aceite explícito. Exibir valores e nunca reenviar automaticamente. Cotações não reservam slot; sucesso depende das validações de horário e commit.

`exibir_promocoes_cliente` já é fornecido nos GETs públicos de agendar/editar, conforme o parcial preparado pelo Frontend: false por padrão, true somente no app explicitamente montado com o objeto. Nenhum template/JS foi alterado pelo Backend nesta fase. Integração administrativa/fila também requer apresentação e aceite do novo preço nas telas correspondentes; não presumir que o clique antigo de aceitar fila autoriza um valor não mostrado. No cliente, fila_id deriva a seleção no servidor. Preservar hora_manual como precedência na criação administrativa.

Snapshot é salvo junto à reserva nos três caminhos de criação, nas remarcações pública/admin/API, serviço direto opt-in e fila principal/fallback. Falha do snapshot reverte reserva e revisão anterior, sem notificar/cascatear. Dados sem efeito na garantia preservam revisão/valor; teste80→40 confirmado, catálogo depois200/promoção pausada continua40. Motor/preços do caixa não foram conectados. Fila conserva commit da reserva antes da cascata, que continua em sessão própria.

Frontend/Revisor: conferir contrato e resposta409 real nas fixtures com montagem explícita; não alterar main/local_dev nem banco em uso para testar. Guardas de exclusão de catálogo ainda precisam ser integradas antes de ativação persistente, junto à Fase3/revisão final. O fingerprint captura termos do catálogo legado; não inventar UUID em serviço/barbeiro existentes. Sem .env, produção, WhatsApp real, migração persistente, stage/commit/push/deploy.


## Backend — Entrega final da integração de reserva da Fase 2 — 28/11/2026

**Backend concluído no recorte autorizado, contrato liberado ao Frontend e pronto para revisão independente.** Não confundir com encerramento visual da Fase2: Frontend ainda precisa conectar consulta/aceite e verificar409/POST reais nos fluxos de sua responsabilidade. Toda a implementação permanece opt-in/desativada na aplicação em uso. Branch preparacao/ambiente-seguro preservada; sem stage/commit/push/deploy.

Arquivos Backend desta fase: novos app/services/promocao_integracao.py (hooks leves sem models opcionais), app/services/promocao_cotacao_service.py (cotação/aceite/snapshot sem commit próprio), app/routers/promocoes_consulta.py, docs/PROMOCOES_FASE2.md, tests/promotion_phase2_support.py, tests/test_promotions_phase2.py, tests/test_promotions_phase2_sqlite_concurrency.py e tests/run_promotions_phase2_postgresql.py. Alterações pontuais em app/services/agendamento_service.py, app/routers/cliente_publico.py, app/routers/agenda.py, app/routers/api_agendamentos.py e app/routers/fila_espera.py; API_DOCUMENTATION.md e esta coordenação por acréscimo. Templates/JS, inclusive a preparação que o Frontend registrou durante a fase, foram preservados pelo Backend. Nenhuma alteração de models/migração/dependências, main/local_dev, menu, .env/credenciais, caixa ou relatórios.

### Resultados finais e limites da evidência

- SQLite de Fase2:20 testes OK em123.037s, comando e primeira falha/reexecução documentados na liberação acima. Cobre três criações, remarcações pública/admin/API, aceite explícito, alteração de seleção/catálogo/regras, token alterado/vencido/de outra sessão, revisão vigente, preservação de garantia e rollback de criação/remarcação/fila.
- SQLite com duas conexões e arquivo temporário:1 teste OK em8.467s. Segunda criação efetivamente tentou escrever enquanto a primeira segurava a transação, aguardou e recusou o slot já reservado. Um snapshot/uma nova reserva, sem duplicidade. Arquivo temporário limpo pela fixture.
- PostgreSQL desta Fase2:19 testes OK em146.149s, sem reexecução. Mesmos fluxos e três disputas com espera real observada em pg_locks: alteração de preço durante aceite, pausa de promoção durante aceite e duas remarcações sobre a mesma origem. Preço/termos reavaliados depois da espera, exigindo novo aceite; origem obsoleta não substitui a reserva. Contêiner PostgreSQL15.18 local e dados descartáveis removidos pelo executor. Resultado separado dos11/9 testes PostgreSQL da Fase1 e de validações anteriores.
- Regressão combinada: `.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p 'test_promotions_*.py' -q`:62 testes, OK, código0, sem falhas. Inclui41 da Fase1 e21 novos desta fase. O tempo final dessa execução ficou na parte truncada da saída da ferramenta e não foi recuperado; não atribuir duração inventada nem repetir os tempos das suítes individuais como se fossem dessa execução.
- Regressão legada: `.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_auth_access.py -q`:174 testes OK em363.468s, zero falhas/erros. Cobre autenticação, API/HTML, agenda, bloqueios de pago/conflitos, pagamento/estoque e fila com módulo desativado.
- Regressão HTML: `.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_frontend_integration.py -q`:8 testes OK em16.501s. Não equivale ao navegador da nova vitrine ou à ponte HTTP preparada pelo Frontend.
- Revisão estática:12 arquivos Python alterados/novos compilam por AST, main/local_dev/models init continuam sem import/ativação de Promoções; git diff --check sem erros. Avisos de depreciação e diagnósticos de tarefas lentas não foram tratados como falhas. Logs de falhas/lembretes da regressão antiga são simulados; nenhuma mensagem real foi enviada. Não foi executada a descoberta Python global de todos os arquivos nesta fase.

Todos os testes usaram credenciais/dados fictícios e bancos descartáveis, sem iniciar lifespan/robôs ou servidor real. Os totais por execução não devem somar as reexecuções direcionadas como novos casos. As verificações independentes do Revisor/Frontend não foram feitas pelo Backend e aguardam seus próprios registros.

### Contrato e sequência liberados

Fonte de verdade: docs/PROMOCOES_FASE2.md e acréscimo em API_DOCUMENTATION.md. Aceite é assinado, vinculado à sessão/ator e ao conjunto revalidado de seleção/origem/catálogo/regras/fila. Não confiar em valor do navegador nem obter aceite de preço não apresentado.409 cotacao_desatualizada traz novo objeto de cotação; exigir ação explícita, sem repetição automática. Cotação não reserva horário. Mudança material exige nova revisão, equivalente preserva a existente.80→40 continua40 após pausar regra/alterar catálogo para200 nos testes.

Reserva de preço e snapshot são confirmados no mesmo commit em criação pública/admin/API, remarcação pública/admin/API, serviço direto opt-in e ambos os ramos da fila. A cascata conserva seu processamento posterior/separado; esta fase não torna notificações transacionais nem integra o caixa. Produtos e relatórios continuam para a Fase3. Guardas de exclusão do catálogo e revisão da identidade legada devem estar concluídas antes de qualquer instalação persistente; o contrato registra o limite do fingerprint em catálogos sem UUID. Não houve migração persistente.

**Reservas Backend desta fase encerradas.** Frontend pode continuar templates/JS e testar a ponte real em fixture explicitamente montada, incluindo caminhos administrativos e fila quando aplicável; preservar campos/rotas e não ativar o ambiente em uso para testar. Revisor pode conferir o contrato, os chamadores, ordem de locks e evidências. Backend fica disponível para achados específicos, sem editar arquivos do Frontend incidentalmente. A fase só deve ser encerrada após as duas entregas e o parecer independente.


## Revisor - chat separado | Conferência das entregas da Fase 2 de Promoções | 28/11/2026

**Estado: Backend entregue; integração HTTP do Frontend ainda não consta concluída.** O último registro do Frontend documenta os estados da vitrine validados com consulta injetada e dados fictícios. Em `app/static/js/promocoes_cliente.js:19`, a consulta ainda é fornecida pelo chamador; os templates públicos incluem o parcial condicional, sem ponte para o endpoint ou submissão dos campos de aceite. Portanto, ainda falta validar no navegador o GET autenticado, o POST com aceite, o 409 real com novo aceite e a persistência resultante. As telas administrativas e da fila também seguem o encaminhamento de aceite visual da entrega Backend.

**Achado médio · Backend · abrangência da cotação.** Em `app/services/promocao_cotacao_service.py:139`, a cotação carrega todas as promoções ativas de serviço/combo, incluindo regras de outros dias, profissionais ou serviços. O limite de 128 é aplicado no motor (`app/services/promocao_service.py:237`) antes de filtrar elegibilidade (`:260`). Assim uma seleção com poucas ou nenhuma candidata pode falhar apenas pelo tamanho do catálogo ativo. Além disso, as regras carregadas entram no fingerprint em `app/services/promocao_cotacao_service.py:148`, de modo que editar uma oferta sem relação com a seleção pode invalidar uma cotação com termos iguais. Recomendo filtrar deterministicamente as candidatas elegíveis para a seleção antes de aplicar o limite e compor o fingerprint, preservando todas as regras que possam alterar o resultado. Cobrir mais de 128 regras irrelevantes, alteração de regra alheia e alteração de regra efetivamente aplicável. Evidência de leitura; esses cenários não foram reproduzidos nesta rodada.

**Verificação.** A leitura confirmou token vinculado à sessão e ao contexto, comparação dos termos recalculados, 409 para novo aceite e inserção da revisão sem commit próprio. O Backend registrou 62 testes combinados de Promoções e 19 PostgreSQL da Fase 2, além das regressões legadas. A preparação visual e os testes em navegador são evidência anterior do Frontend. Nesta rodada, verifiquei sintaxe do módulo JS e `git diff --check`, sem reexecutar ASGI, PostgreSQL ou navegador. Fase 2 segue aberta. Sem alterações de código, banco existente, ativação, stage, commit ou push.


## Backend — Reserva: candidatas da cotação, achado do Revisor — 28/11/2026

Usuário autorizou corrigir a parte Backend do parecer. Branch preparacao/ambiente-seguro conferida; alterações da Fase2 e do Frontend preservadas. Reserva desta rodada: app/services/promocao_cotacao_service.py, tests/test_promotions_phase2.py, tests/run_promotions_phase2_postgresql.py, docs/PROMOCOES_FASE2.md, API_DOCUMENTATION.md e acréscimos desta coordenação. Nenhuma alteração de templates/JS, rotas, campos, models, migração, main/local_dev, caixa ou relatórios.

Plano: reutilizar a elegibilidade do motor e exigir que todos os serviços do alvo/combo estejam na seleção ANTES de passar regras ao cálculo e ao fingerprint. Conservar ordem por ID e todas as candidatas elegíveis, inclusive concorrentes que não ganharam; limite128 continua explícito para candidatas efetivas, sem truncar resultado. Regras alheias não devem ocupar limite/invalidação, mas mudança que faça uma regra tornar-se aplicável deve exigir novo aceite. Testar catálogo com mais128 irrelevantes, candidato após elas, nenhuma candidata, edição alheia, entrada de nova candidata, alteração de candidata mantendo líquido e excesso real de candidatas. Somente SQLite/PostgreSQL descartáveis e WhatsApp simulado, sem publicação ou banco existente.


## Frontend - integração HTTP do cliente na Fase 2 de Promoções - 28/11/2026

Li o parecer do Revisor e usei o contrato validado em `docs/PROMOCOES_FASE2.md` para concluir a integração já autorizada em Agendar e Editar agendamento. Nesta rodada, alterações somente em `app/templates/cliente/resumo_promocoes.html`, `app/static/js/promocoes_cliente.js` e neste registro. Os templates originais mantêm a inclusão condicional, os seletores e as grades. O módulo é carregado somente quando o Backend expõe `exibir_promocoes_cliente`.

A consulta usa `GET /cliente/promocoes-aplicaveis` com a sessão da mesma origem e `agendamento_id` em remarcações. A interface lê valores decimais exatos, trata estimativa sem token e distingue a garantia já confirmada na reserva. Nos POSTs existentes, uma seleção material envia `promocoes_cotacao` e `promocoes_aceite=1` após o clique explícito de aceite. Editar sem mudança material mantém a revisão e envia o formulário sem esses campos. Um 409 de cotação substitui a oferta no resumo, preserva a seleção, invalida o aceite, move o foco para a mensagem e espera novo clique. Redirecionamentos 303 seguem ao destino do fluxo legado.

| Cenário | Evidência em navegador |
| --- | --- |
| Agendar em 375 px | Consulta autenticada real com preço normal R$ 80,00, promocional R$ 40,00 e economia R$ 40,00. A tentativa sem aceite não enviou POST. Ao pausar a promoção depois do aceite, houve um único POST com 409, sem agendamento e sem snapshot. O resumo passou a R$ 80,00; novo aceite e confirmação produziram 303, com uma reserva e um snapshot de R$ 80,00. |
| Editar em 1.440 px | A seleção equivalente exibiu o preço da garantia e produziu 303 sem campos de aceite, preservando a única revisão. A troca de 09:00 para 10:00 consultou com o ID do agendamento. A reativação da promoção após aceite gerou 409, manteve 09:00 e preservou a revisão original. Novo aceite produziu 303, remarcou para 10:00 e gravou a segunda revisão vigente por R$ 40,00. |
| Sessão e modo desativado | A sessão fictícia expirada gerou 401 no GET e mostrou o link para entrar novamente. Com o módulo desabilitado na fixture, a tela pública foi renderizada sem o painel e sem carregar o JS opcional. |
| Acessibilidade | Aceite acionado com Enter. O foco foi levado à mensagem após aceitar e receber 409. A tentativa de confirmar sem aceite levou o foco ao controle de aceite. As larguras verificadas não apresentaram rolagem horizontal. |

Chromium headless 149.0.7827.55, Tailwind 3.4.17 compilado localmente, rotas reais montadas exclusivamente em ASGI temporário em loopback, SQLite em memória e sessão/serviços fictícios. Notificações foram simuladas. A verificação de sintaxe do módulo e `git diff --check` passaram. A regressão `.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_frontend_integration.py -q` passou com 8 testes em 13,245 s.

**Para o Revisor.** A ponte pública está disponível para reconferência. A abrangência das regras carregadas, o limite de 128 e a inclusão de regras alheias no fingerprint permanecem no encaminhamento Backend do parecer. As telas administrativas e da fila, PostgreSQL na ponte visual, dispositivos físicos, leitores de tela e outros navegadores ficaram fora desta rodada. Fase 2 segue aberta para esses encaminhamentos. Tudo local, sem ativação na aplicação em uso, migração persistente, stage, commit, push ou deploy.


## Backend — Correção entregue: candidatas e fingerprint da cotação — 28/11/2026

**Achado de abrangência corrigido; pronto para reconferência do Revisor.** Branch preparacao/ambiente-seguro. Mudança direcionada em app/services/promocao_cotacao_service.py: antes do motor e do fingerprint, conserva somente regras cujo alvo completo pertence à seleção e cuja elegibilidade de data/dia/horário/profissional é satisfeita, reutilizando RegraPromocao.elegivel. Ordem por ID e todas as concorrentes elegíveis preservadas, inclusive as que não ganharam o cálculo. Não foi adicionado LIMIT/paginação/truncamento das regras nem duplicada a lógica de elegibilidade em SQL. A leitura/validação das regras persistidas continua anterior ao filtro; esta correção não se apresenta como otimização da consulta SQL.

Arquivos desta rodada: app/services/promocao_cotacao_service.py, tests/test_promotions_phase2.py, tests/run_promotions_phase2_postgresql.py; esclarecimentos acrescidos em docs/PROMOCOES_FASE2.md/API_DOCUMENTATION.md e registros nesta coordenação. Sem alteração de rotas, métodos, campos, token, valores Decimal, locks, snapshot/schema, modo desativado ou contratos do Frontend. Templates e JS permaneceram com o Frontend, inclusive sua entrega da ponte pública registrada durante esta execução.

### Reprodução e validação efetivamente executadas

| Execução | Comando na raiz do checkout | Resultado | Duração unittest |
| --- | --- | --- | --- |
| Antes da correção: reprodução dirigida | `.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_promotions_phase2.py -k candidates_irrelevant_catalog_exceeds_limit_without_blocking -q` |1 teste, falha esperada: consulta422 por limite, apesar de130 regras alheias|5.633s|
| Após a correção: SQLite Fase2 | `.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_promotions_phase2.py -q` |26 testes OK, zero falhas/erros|301.365s|
| Após a correção: PostgreSQL Fase2 | `.\.venv\compat311\Scripts\python.exe -X utf8 -B tests/run_promotions_phase2_postgresql.py` |25 testes OK, zero falhas/erros|330.478s|

Seis regressões novas em ambos os bancos:
1.130 regras irrelevantes por serviço, data, dia, profissional, horário ou combo incompleto não impedem cotar/reservar; uma candidata cadastrada APÓS elas é escolhida pelo menor preço, demonstrando ausência de truncamento.
2.Catálogo alheio com mais128 regras e nenhuma candidata retorna preço normal, sem erro de limite.
3.Editar regra alheia, mantendo-a alheia, preserva o aceite original e o UUID da cotação salvo no snapshot.
4.Regra antes alheia que passa a cobrir a seleção invalida a cotação; novo409 apresenta preço e exige novo aceite.
5.Alterar candidata mantendo o mesmo líquido ainda exige novo aceite, pois sua identidade/versionamento/termos mudaram.
6.Excesso REAL de candidatas permanece422 explícito, sem cálculo aproximado ou snapshot parcial.

As suítes também reexecutaram os fluxos anteriores da Fase2: três canais de criação, remarcação, fila principal/fallback, rollback, expiração/aceite/sessão, garantia40 e modo desativado; no PostgreSQL, disputas com espera real em pg_locks. Somente SQLite em memória e PostgreSQL15.18 em contêiner próprio local/temporário, com WhatsApp/HTTP externo bloqueados e credenciais/dados fictícios. Executor confirmou remoção do contêiner/dados. Sem reexecução após falha nos resultados finais: houve apenas a reprodução anterior seguida das duas suítes completas do recorte. Durações são por suíte, executadas em processos independentes; não somar como duração global. Avisos de depreciação/asyncio não produziram falhas.

Sintaxe dos três arquivos Python conferida e git diff --check aprovado. Não foram repetidos a descoberta global, os62 combinados de Promoções, os174 legados nem os testes de navegador nesta rodada; resultados anteriores continuam identificados como históricos e separados destes26/25. Nenhuma dependência nova.

**Coordenação:** reserva desta correção Backend encerrada. Contrato HTTP liberado permanece com os mesmos campos/formatos; Frontend pode prosseguir sem adaptação para esse filtro. Revisor deve reconferir o achado e registrar seu próprio parecer; este registro não encerra a revisão por ele. A ponte pública do Frontend consta em registro próprio, e as telas administrativas/fila seguem seus encaminhamentos específicos. Fase2 só encerra com as verificações independentes correspondentes. Módulo continua local/inativo na aplicação em uso; sem banco existente, .env/credenciais, migração persistente, WhatsApp real, stage, commit, push ou deploy. Caixa/relatórios permanecem para Fase3.


## Revisor - chat separado | Reconferência da cotação e da ponte pública da Fase 2 | 28/11/2026

**Achado médio encerrado.** Em `app/services/promocao_cotacao_service.py:142`, o filtro exige a presença de todos os serviços da regra e reaproveita a elegibilidade do motor antes do limite e do fingerprint. Mantém todas as candidatas aplicáveis, sem truncar. Reexecutei os seis testes `-k candidates` em SQLite/ASGI descartável e todos passaram em 25,883 s. Cobertura: catálogo com 130 regras alheias, com e sem oferta aplicável, preservação do aceite após edição alheia, nova candidata, mudança de candidata com líquido igual e recusa explícita por excesso real. Os 26 SQLite e 25 PostgreSQL completos são evidências Backend, sem repetição integral pelo Revisor.

**Vitrine e aceite na área do cliente aprovados no recorte.** `app/static/js/promocoes_cliente.js:129` consulta o endpoint autenticado e descarta resposta antiga; `:203` inclui token e aceite na alteração material; `:221` trata 409, reapresenta termos e aguarda novo aceite. Valores BRL são lidos em centavos inteiros. A edição equivalente preserva o contrato sem campos de aceite. A evidência de Chromium do Frontend inclui GET/POST reais em fixture, recusa sem gravar, novo aceite, 303 e persistência da reserva e revisão; navegador e os oito testes legados não foram repetidos nesta revisão. Sintaxe do módulo e `git diff --check` passaram.

**Fase 2 permanece aberta para os fluxos de tela previstos no contrato.** Em `app/routers/agenda.py:194`, `:619` e `app/routers/fila_espera.py:151`, com o módulo ligado as operações já encaminham aceite ao Backend. Os formulários administrativos e o de aceite da fila ainda não apresentam a cotação nem enviam os campos novos; uma mudança material pode retornar 409 sem interface de recuperação. Frontend deve integrar criação/edição administrativas e aceite da fila ou pactuar explicitamente com Backend e usuário quais caminhos ficarão desabilitados quando o módulo estiver ativo. Validar cada caminho integrado com exibição de valores, novo aceite após 409 e snapshot atômico. Guardas de catálogo seguem pendentes antes de instalação persistente. Caixa e relatórios continuam na Fase 3.

Registro somente por acréscimo. Módulo continua local e inativo, sem alterações no código ou ambiente em uso e sem stage, commit ou push.


## Backend — Alinhamento administrativo/fila e reserva de validação integrada — 28/11/2026

Usuário solicitou alinhar a criação/edição administrativas e o aceite da fila após o último parecer. Branch preparacao/ambiente-seguro conferida. Evidência atual: GET marcar_horario_form renderiza app/templates/marcar_horario.html, GET editar_agendamento_form renderiza app/templates/agendamentos/editar_agendamento.html e GET pagina_confirmacao_fila renderiza app/templates/fila_espera/confirmar.html. Os templates ainda não consultam cotação nem enviam promocoes_cotacao/promocoes_aceite; a ponte pública já revisada não deve ser confundida com esses três caminhos. POSTs agenda.py e fila_espera.py já aceitam os campos e retornam409 com cotação atualizada antes de gravar. Portanto a lacuna é de ponte visual/recuperação409 e sinal opt-in nos contextos dessas telas, não de nova rota ou esquema.

Reserva Backend: app/routers/agenda.py e app/routers/fila_espera.py SOMENTE contextos booleanos opt-in; novos tests/test_promotions_staff_queue_contract.py e tests/run_promotions_staff_queue_postgresql.py; docs/PROMOCOES_FASE2.md/API_DOCUMENTATION.md e acréscimos nesta coordenação. Nenhum template/JS reservado pelo Backend. Frontend: responsabilidade proposta na rodada solicitada para app/templates/marcar_horario.html, app/templates/agendamentos/editar_agendamento.html, app/templates/fila_espera/confirmar.html e adaptador/parcial JS que escolher, preservando a ponte pública existente. Favor registrar sua própria reserva antes de editar. Não ativar main/local_dev para testar.

Contrato pactuado por este encaminhamento:
- Criação administrativa: renderizar a ponte somente com exibir_promocoes_admin=true. GET /api/agendamentos/promocoes/cotacao com cliente, barbeiro, data, servico repetido e hora EFETIVA (hora_manual preenchida tem precedência sobre hora). Sem agendamento_id. Mostrar subtotal/desconto/líquido e obter aceite explícito. POST /marcar-horario existente com TODOS os campos legados e promocoes_cotacao=<cotacao_token>, promocoes_aceite=1. Invalidar aceite ao mudar cliente/data/profissional/serviços/hora efetiva.
- Edição administrativa: mesma flag e GET, acrescido de agendamento_id da tela; cliente da seleção é obrigatório. POST /editar-agendamento/{id}, mesmos campos/retorno legados mais aceite para mudança material. Seleção equivalente conserva garantia sem os campos; não exigir reprecificação de nome/telefone. Troca de cliente é material. Manter IDs edicao-admin-* e servico/hora atuais.
- Aceite da fila: renderizar somente com exibir_promocoes_fila=true. GET /cliente/promocoes-aplicaveis?fila_id={fila_id} com sessão do cliente; servidor deriva reserva e seleção. Mostrar os termos retornados, sem inventar seleção ou agendamento_id no navegador. POST /fila-espera/confirmar/{fila_id}/aceitar existente com os dois campos após aceite monetário explícito. Recusar permanece no POST /recusar legado e não depende de cotação/aceite; não bloquear recusa em falha de preço.
- Nos três: fetch de mesma origem, preservar cookies/actions/FormData e dados de retorno.409 com codigo=cotacao_desatualizada contém cotacao COMPLETA, incluindo novo token/ID/validade/seleção/valores; atualizar resumo, invalidar aceite, preservar campos e aguardar NOVO clique, sem reenvio automático. Não tratar todo409 como cotação (oferta expirada/conflito/pago podem ser outros erros).303 continua sendo redirecionamento legado, inclusive erros: seguir Location sem afirmar sucesso apenas pelo status.

Backend adicionará flags false por padrão/true somente com objeto explicitamente montado no app de testes. Não é ativação da aplicação em uso. Validação de apoio vai usar GET/POST reais via ASGI, falha injetada antes do insert de snapshot e nova confirmação em SQLite/PostgreSQL descartáveis; o navegador/JS e acessibilidade destes três caminhos continuam responsabilidade da entrega Frontend, com registro separado. Caixa/relatórios e guardas de catálogo persistente fora desta rodada. Sem banco existente, WhatsApp real, migração persistente, stage/commit/push/deploy.


## Frontend - reserva de Agenda administrativa e fila na Fase 2 - 28/11/2026

Reserva na branch `preparacao/ambiente-seguro`: `app/templates/marcar_horario.html`, `app/templates/agendamentos/editar_agendamento.html`, `app/templates/fila_espera/confirmar.html`, `app/templates/cliente/resumo_promocoes.html` e `app/static/js/promocoes_cliente.js`. Conferi a reserva do Backend, limitada aos contextos dos routers, testes e documentação. A integração reaproveitará o resumo e o tratamento de aceite já validado na área do cliente.

As inclusões usam as condições `exibir_promocoes_admin` e `exibir_promocoes_fila` alinhadas com o Backend. Formulários, horários, recusa da fila, retorno à Agenda e a condição da área pública preservam os contratos atuais. O teste do navegador montará rotas e estrutura somente em fixture descartável.


## Backend — Contrato administrativo/fila confirmado e validação transacional entregue — 28/11/2026

**Alinhamento confirmado pelo Frontend em sua reserva de Agenda administrativa/fila.** Mantidos endpoints, campos, POSTs, recusa da fila e retornos legados. Frontend confirmou que usará exibir_promocoes_admin/exibir_promocoes_fila e reutilizará resumo/aceite já validado na área pública. Contrato por tela consta no registro de alinhamento acima e no novo complemento de docs/PROMOCOES_FASE2.md/API_DOCUMENTATION.md. A implementação visual/navegador dos três caminhos é a entrega reservada ao Frontend; este registro não a declara concluída.

Correção mínima Backend: adicionadas apenas as flags opt-in nos contextos de marcar_horario_form, editar_agendamento_form (app/routers/agenda.py) e pagina_confirmacao_fila (app/routers/fila_espera.py). São false por padrão e true somente no app de testes explicitamente montado com objeto de promoções; não há ativação no main/local_dev ou mudança no fluxo de gravação. Nenhum template/JS alterado pelo Backend nesta rodada. Reserva própria encerrada; Frontend mantém sua reserva visual.

### Evidências de apoio integrado — novas, separadas do histórico

| Comando na raiz do checkout preparacao/ambiente-seguro | Resultado | Duração unittest |
| --- | --- | --- |
| `.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_promotions_staff_queue_contract.py -q` |4 testes SQLite OK, zero falhas/erros|62.410s|
| `.\.venv\compat311\Scripts\python.exe -X utf8 -B tests/run_promotions_staff_queue_postgresql.py` |4 testes PostgreSQL OK, zero falhas/erros|99.621s|

Ambas executadas uma vez, sem falhas/reexecuções. Os três cenários de POST reusam rotas e serviço reais, com um snapshot anterior válido e reserva existente. Cada cenário faz: GET da cotação autenticada; pausa da promoção em sessão de teste; POST com cotação antiga recebe409 e mantém todos os campos da reserva, serviços associados, flags, contagem de reservas e termos/estado da revisão original; POST da nova cotação sem promocoes_aceite=1 recebe409 e preserva tudo novamente; falha simulada ao inserir snapshot após novo aceite provoca rollback, inclusive da inativação da revisão anterior; reenvio deliberado após rollback retorna303 de sucesso e confirma os dois objetos juntos. Sem repetição automática na simulação do cliente.

- Criação administrativa: q10:00, select11:00 e hora_manual10:00; depois do novo aceite cria às10:00 com novo snapshot de20, preservando reserva antiga às09:00 e sua garantia10 vigente. Com falha do snapshot não fica reserva nova.
- Edição administrativa:409/falha mantêm09:00 e revisão1/10 vigente; novo aceite salva10:00 com revisão2/20 vigente e revisão1 preservada/inativa.
- Aceite da fila:409/falha mantêm reserva/revisão anterior e não chamam a cascata simulada; novo aceite salva hora/snapshot e só então chama a cascata. Conservada a separação histórica da cascata em processamento posterior; não foi prometida atomicidade da cascata com a reserva.
- Quarto caso: GETs reais das três telas renderizados com módulo ligado/desligado, inspecionando o contexto Jinja; flags opt-in correspondem ao objeto, sem criar snapshots. A fixture monta os estáticos apenas no app ASGI temporário. Não executa JavaScript ou navegador.

Novos arquivos tests/test_promotions_staff_queue_contract.py e tests/run_promotions_staff_queue_postgresql.py podem ser usados para reconferência independente. SQLite em memória e PostgreSQL15.18 em contêiner local próprio, dados/credenciais fictícios, notificações/WhatsApp/cascata simulados. Executor confirmou remoção do contêiner/dados. Nenhum acesso ao banco em uso, servidor principal, lifespan/robôs ou WhatsApp real. Quatro arquivos Python compilam por AST; git diff --check aprovado. Avisos de depreciação/tarefas lentas não geraram falhas. Não houve descoberta global nem repetição dos26/25 ou das regressões anteriores, que permanecem históricas e separadas.

**Encaminhamento:** Frontend implementa/reconfere as três pontes sob sua reserva e registra GET/POST reais no navegador, novo aceite no409, seleção/retorno, recusa independente, sessão, modo desligado e acessibilidade. Backend já fornece flags e contrato e não exige campos/API novos além dos publicados. Revisor confere as entregas e evidências; fase continua aberta até esse fechamento. Não desabilitamos caminhos existentes nem alteramos condições de expediente, prioridade de hora_manual, pago, posse, disponibilidade ou erro legado. Guardas de catálogo persistente e Fase3 continuam separadas.

Tudo local/inativo na aplicação em uso. Sem banco existente, .env/credenciais, migração persistente, stage, commit, push ou deploy. Documentação e coordenação apenas por acréscimo, preservando entradas do Frontend/Revisor.


## Frontend - cotação e aceite na Agenda administrativa e na fila - 28/11/2026

Integração concluída sob a reserva Frontend. `app/templates/marcar_horario.html`, `app/templates/agendamentos/editar_agendamento.html` e `app/templates/fila_espera/confirmar.html` renderizam o resumo compartilhado de `app/templates/cliente/resumo_promocoes.html` somente com as flags correspondentes confirmadas pelo Backend. `app/static/js/promocoes_cliente.js` reaproveita a leitura monetária exata, o cancelamento de consultas antigas e o tratamento de 409. A grade existente, as ações dos formulários e os campos de retorno à Agenda foram preservados.

| Cenário | Resultado em navegador |
| --- | --- |
| Criação administrativa · 375 px | Com sessão fictícia de recepção, a estimativa apareceu antes do horário. A seleção exibiu preço normal R$ 80,00, oferta R$ 40,00 e economia R$ 40,00. Trocar o cliente invalidou o aceite e a tentativa de confirmar sem novo aceite focou o botão e não enviou POST. Com 09:00 na grade e um campo legado `hora_manual=09:30` inserido apenas pela fixture, a consulta e a gravação usaram 09:30. A pausa da oferta causou um único 409, sem reserva nem snapshot. O formulário preservou cliente e horários. Novo aceite de R$ 80,00 gravou reserva e snapshot e seguiu o 303 de retorno com filtros de data e profissional. |
| Edição administrativa · 1.440 px | Seleção equivalente mostrou a garantia e enviou o POST sem os campos de aceite, preservando a primeira revisão. A mudança para 10:00 consultou com o ID do agendamento. Reativar a oferta antes de enviar gerou 409, preservando horário original e primeira revisão no banco, e 10:00 no formulário. R$ 40,00 foi exibido e um novo aceite gravou 10:00 e a revisão 2 vigente. O retorno manteve os filtros. |
| Aceite da fila · 375 px | O GET usou somente `fila_id`; os termos vieram do servidor. O 409 de cotação após pausar a oferta manteve a reserva às 10:00, sem snapshot novo e sem chamada à cascata simulada. O novo preço de R$ 80,00 foi mostrado antes do novo aceite; o 303 seguinte gravou 11:00 e a revisão 3. Um 409 real de oferta expirada foi tratado como expiração. Em seguida Recusar continuou disponível e enviou o POST legado sem campos promocionais. |
| Sessão, foco e modo desligado | O GET real devolveu 401 após expiração da sessão em Agenda e fila. Os links apontaram para o login apropriado, com retorno à oferta na fila. Enter acionou o aceite e o foco voltou à mensagem após aceite/409. Com o objeto desativado na fixture, os três formulários renderizaram sem o painel ou módulo e seus POSTs legados devolveram 303, sem token, aceite ou novos snapshots. As larguras verificadas ficaram sem rolagem horizontal. |
| Regressão pública | Reexecutei o fluxo real de Agendar e Editar no Chromium após adaptar o módulo compartilhado. O 409 continuou exigindo novo aceite e a edição equivalente preservou a revisão. Também conferi 401 e o modo desligado. |

Chromium headless 149.0.7827.55 com CSS Tailwind 3.4.17 compilado localmente, endpoints e templates reais em instância ASGI temporária no loopback, SQLite em memória, sessões/dados fictícios e notificações/WhatsApp/cascata simulados. As execuções finais de navegador e a sintaxe JS passaram. Uma tentativa anterior terminou na verificação do modo desligado porque o login fictício redirecionava para outra oferta; corrigi a navegação da fixture e a repetição confirmou os três POSTs legados. A regressão `.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_frontend_integration.py -q` passou com 8 testes em 19,402 s. `git diff --check` passou.

**Limites e encaminhamento.** A automação não testou celular físico, leitores de tela, outros navegadores nem navegador contra PostgreSQL. Cenários de rollback injetado em SQLite/PostgreSQL continuam documentados na entrega Backend. Os arquivos acima ficam liberados para a conferência do Revisor. Tudo permanece local e inativo na aplicação em uso, sem migração persistente, alteração de banco existente, stage, commit, push ou deploy.


## Revisor - chat separado | Agenda e fila, revisão integrada da Fase 2 | 28/11/2026

**As três pontes foram entregues.** Conferi flags opt-in, cotação com cliente e hora efetiva na Agenda, consulta por fila_id na fila, envio de aceite, 409 com novos termos sem repetição automática e recusa da fila em formulário separado. Reexecutei os quatro testes de `test_promotions_staff_queue_contract.py` com ASGI/SQLite descartável: todos passaram em 26,764 s, incluindo rollback e persistência. Os quatro PostgreSQL e a navegação Chromium dos fluxos público/admin/fila são evidências Backend/Frontend e não foram repetidos. Sintaxe do JS e `git diff --check` passaram.

**Achado médio · Backend e Frontend · GET de retorno duplicado.** Em `app/static/js/promocoes_cliente.js:254`–`:259`, fetch segue o 303 por padrão e faz o GET de destino antes de o script chamar location.assign para o mesmo destino. Na Agenda, esse GET chama a rotina de aniversariantes (`app/routers/agenda.py:127`–`:142`). No modo legado a rotina tenta enviar WhatsApp e não atualiza a flag nesse caminho (`app/services/whatsapp_service.py:97`–`:120`). Com aniversariante elegível, a dupla carga pode provocar duas tentativas. Evidência estática; nenhum envio real reproduzido. Recomendo resposta opt-in com destino interno explícito para os POSTs via fetch, preservando 303 nos POSTs legados e 409 estruturado para novo aceite. O Frontend deve navegar uma única vez. Contar requisições GET e chamadas de envio simulado no teste integrado, em sucesso e retorno de erro. Cobrir Agenda e confirmar regressão de cliente/fila.

**Estado.** Aceite e persistência aprovados no recorte executado. Encerramento da Fase 2 aguarda correção e reconferência do retorno. Promoções continuam locais/inativas. Guardas de catálogo antes de instalação persistente e caixa/relatório em Fase 3 seguem separados. Registro somente por acréscimo, sem stage, commit, push ou deploy.


## Frontend - reserva da correção do retorno em Promoções - 28/11/2026

Li o parecer de Agenda e fila. Reservo `app/static/js/promocoes_cliente.js` para consumir o contrato opt-in assim que o Backend registrar a liberação. As mutações legadas devem manter o 303 e a cotação desatualizada continua exigindo novo aceite via 409. Antes de editar o JS, preparo a reprodução em Chromium com rotas reais em loopback, SQLite descartável e rotina de aniversário simulada. O teste vai contar GETs do destino em sucesso e erro, verificar os filtros da Agenda e reconferir cliente, fila e modo desativado. A ativação da aplicação em uso segue fora do escopo.


## Backend — Reserva e contrato de retorno opt-in dos POSTs de Promoções — 28/11/2026

Parecer de Agenda/fila lido; branch preparacao/ambiente-seguro e git status conferidos, entregas Frontend preservadas. Evidência: JS compartilhado usa fetch com redirect padrão, depois resposta.redirected/location.assign; POSTs retornam303, portanto há GET seguido automaticamente antes da navegação. GET /agendamentos possui caminho legado de aniversários com envio. Esta rodada corrige o transporte do retorno, sem modificar a rotina de aniversário.

Reserva Backend: app/services/promocao_integracao.py; app/routers/agenda.py, app/routers/cliente_publico.py e app/routers/fila_espera.py apenas retorno dos POSTs de criação/edição/fila; app/core/auth.py apenas resposta opt-in de sessão expirada das páginas de Agenda; novos tests/test_promotions_fetch_return.py e executor PostgreSQL próprio; docs/PROMOCOES_FASE2.md/API_DOCUMENTATION.md e acréscimos aqui. Não editar templates/JS. Frontend mantém app/static/js/promocoes_cliente.js para adaptar envio/leitura/navegação e medir GETs no navegador; registrar reserva/aceite do contrato nesta coordenação.

Contrato proposto para alinhamento imediato: somente POSTs das pontes com app.state.promocoes presente e header EXATO X-Promocoes-Resposta: destino-v1 convertem303 em HTTP200 application/json, Cache-Control:no-store, sem Location: {"codigo":"navegar","destino":"/caminho-interno?query-original"}. codigo=navegar indica instrução de navegação, não sucesso do negócio; erro legado também retorna seu destino de erro. Destino copiado do Location produzido pelo fluxo existente, validado por lista interna de caminhos, sem esquema/host, conservando filtros da Agenda e mensagens. Não aceitar destino fornecido pelo navegador. Sem header/header diferente/módulo desligado:303 legado intacto.409 cotacao_desatualizada permanece exatamente estruturado e não navega.

Frontend: POST fetch com header e redirect:error, credenciais da mesma origem; ler200 JSON/codigo/destino, validar destino interno/origem e executar location.assign UMA VEZ. Nunca seguir303 via fetch nem usar resposta.redirected como fallback; uma resposta inesperada deve interromper/mostrar estado indeterminado sem reenviar POST automaticamente. Erros HTTP/409 não previstos continuam com tratamento próprio. Um destino com erro não pode ser anunciado como sucesso só por retornar200.

Sessão expirada: cliente/fila já retornam /cliente no corpo da função, que será destino explícito no opt-in. Na Agenda, dependência barra antes da função: somente no mesmo POST opt-in retorna401 genérico/no-store, sem Location, preservando autorização e303 legado nos demais acessos. Frontend trata reautenticação sem seguir redirecionamento automático; consulta GET autenticada também mantém401. Nada de converter a recusa de autenticação em dependência que deixe a função executar.

Testes: destinos de sucesso/erro de Agenda/criação/edição, filtros, cliente e fila; opt-in estrito/desativado/legado,409 inalterado, destinos externos recusados e contagem de GETs/WhatsApp simulado. Apenas fixtures descartáveis, sem lifespan/servidor principal, migração persistente, credenciais reais, stage/commit/push/deploy ou ativação. Navegador ficará na conferência Frontend; Backend mede ASGI/follow_redirects e navegação explícita.


## Frontend - reprodução da duplicidade de retorno em Promoções - 28/11/2026

Alinhado com o Backend o opt-in proposto `X-Promocoes-Resposta: destino-v1`, HTTP 200 com `codigo=navegar` e caminho interno em `destino`, `redirect: 'error'` na submissão e tratamento do 401 administrativo. Aguardo a liberação formal antes de alterar o módulo JS.

Reprodução concluída em Chromium headless 149.0.7827.55, rotas reais em ASGI temporário no loopback, SQLite em memória, um cliente fictício aniversariante e transporte WhatsApp simulado. Em criação e edição administrativas com Promoções ligadas, cada retorno filtrado à Agenda gerou 2 GETs (`same-origin` e `navigate`), 2 chamadas à rotina de aniversário e 2 tentativas de envio no transporte simulado. Um erro de horário injetado no teste retornou ao formulário com os filtros e gerou 2 GETs desse formulário, sem chamar a rotina de aniversário. No módulo desligado, cada retorno à Agenda gerou 1 GET, 1 chamada à rotina e 1 tentativa simulada. O navegador também percorreu 409 com novo aceite, fila e fluxos de sessão. Nenhuma alteração de código neste recorte de reprodução, sem envio real ou acesso ao banco em uso.


## Backend — Retorno opt-in destino-v1 entregue e liberado ao Frontend — 28/11/2026

**Liberação formal do contrato que o Frontend confirmou na reprodução de duplicidade.** Pode adaptar app/static/js/promocoes_cliente.js sob sua reserva: header X-Promocoes-Resposta: destino-v1, redirect:error, HTTP200 {codigo:navegar,destino:<caminho interno>} sem Location, uma única location.assign validada. Não usar resposta.redirected/resposta.url como fallback e não reenviar POST automaticamente. Envelope indica navegação de sucesso OU erro legado, não afirma sucesso.409 de nova cotação intacto;401 administrativo opt-in tratado como sessão expirada. Detalhes/exemplos em docs/PROMOCOES_FASE2.md/API_DOCUMENTATION.md, seção destino-v1.

Escopo implementado: novo construtor de retorno em app/services/promocao_integracao.py; substituição apenas do construtor de RedirectResponse nos cinco handlers de POST (criar/editar admin, criar/editar cliente e resposta da fila) em agenda.py/cliente_publico.py/fila_espera.py. Mesmos URLs/queries/mensagens/filtros produzidos originalmente. Validação interna recusa destinos externos/especiais/desconhecidos. app/core/auth.py preserva autorização e, somente no mesmo POST opt-in, transforma recusa de sessão administrativa em401/no-store/sem Location antes da função; legado continua303/login. Não alterou pagamento, aniversário, notificações, models, migração, API REST, main/local_dev, templates ou JS. O header não habilita o módulo nem autoriza operação.

### Verificações executadas agora (separadas dos históricos)

| Comando na raiz do checkout preparacao/ambiente-seguro | Resultado | Duração unittest |
| --- | --- | --- |
| `.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_promotions_fetch_return.py -q` |10 SQLite OK, zero falhas/erros|80.038s|
| `.\.venv\compat311\Scripts\python.exe -X utf8 -B tests/run_promotions_fetch_return_postgresql.py` |10 PostgreSQL OK, zero falhas/erros|90.182s|
| `.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_auth_access.py -k AccessTests -q` |7 regressões de acesso OK|10.333s|
| `.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_promotions_staff_queue_contract.py -q` |4 regressões303/409/atomicidade OK|45.899s|

Todas executadas uma vez, sem falhas/reexecuções. A primeira checagem de diff detectou espaços finais em linhas novas dos construtores; removidos somente nesses trechos, sem alteração de comportamento; diff final limpo. Sintaxe dos sete arquivos Python conferida por AST. Avisos de depreciação/asyncio e mensagens de entrada inválida simulada não causaram falhas. Não foi executada a suíte global nem repetidos resultados antigos como certificação desta alteração.

Os20 testes de transporte medem requisições via ASGI real com follow_redirects=True e navegação explícita posterior. Antes de navegar, o POST opt-in não gerou GET nem chamada de aniversário. Para destino /agendamentos com aniversariante fictício elegível e filtros de hoje/profissional, o GET explícito aconteceu uma vez e a rotina simulada chamou um AsyncMock de envio uma vez. Testes de erro preservaram exatamente o Location legado no campo destino, incluindo filtros de retorno, com1 GET de formulário e0 envios. Comparação de Location é feita com POST303 sem follow. Cliente e fila retornam a Meus agendamentos sem GET automático; sucesso e erro cobertos.409 permanece codigo/mensagem/cotacao, sem destino/Location/GET; snapshot não é criado nessa recusa. Header ausente/diferente, simples Accept:application/json e objeto desligado mantêm303. Sessão expirada coberta nos dois perfis. Destinos externos/protocol-relative/esquema especial/fora da lista são503 sem Location, sem acesso externo.

Regressões adicionais preservam as permissões existentes, os303 sem opt-in, o409, snapshots anteriores no409/rollback e persistência após novo aceite nos fluxos administrativos/fila. Apenas dados/credenciais fictícios, SQLite em memória e PostgreSQL15.18 local/temporário. Executor confirmou remoção do contêiner/dados; WhatsApp/cascata/notificações simulados, sem servidor principal/lifespan ou banco em uso. Os testes de apoio usam mock de rotina de aniversário com envio AsyncMock e não exercitam a formatação/transporte real da rotina. A reprodução Chromium de2 GET/2 tentativas do Frontend é evidência independente registrada acima; a reconferência Chromium pós-correção deve ter registro próprio.

**Reservas Backend encerradas; Frontend liberado para a adaptação e reconferência.** Medir sucesso/erro com filtros, requisições GET do destino e tentativas simuladas de aniversário; confirmar uma navegação, tratar401/409, regredir cliente/fila e modo desativado. Preservar formulário de recusa independente. Revisor confere as duas entregas antes de encerrar o achado/fase. Não se alterou a flag antiga de aniversário ou prometeu idempotência para outros carregamentos manuais da Agenda.

Tudo na branch preparacao/ambiente-seguro, local/inativo. Sem .env/credenciais reais, banco existente, migração persistente, stage, commit, push ou deploy. Entradas anteriores preservadas por acréscimo.


## Frontend - retorno único dos formulários de Promoções - 29/11/2026

Após liberação do contrato `destino-v1` pelo Backend, alterei somente `app/static/js/promocoes_cliente.js` e este registro. O POST via fetch envia `X-Promocoes-Resposta: destino-v1` com `redirect: 'error'`. O JS lê HTTP 200 com `codigo=navegar`, valida a URL de mesma origem e executa a navegação única. A mensagem do destino continua informando sucesso ou erro. O 409 de cotação continua na tela, preserva a seleção e exige novo aceite explícito. Sessão administrativa expirada via POST mostra o link de login sem navegar ou reenviar a confirmação.

| Cenário | Resultado da execução final em Chromium |
| --- | --- |
| Criação e edição administrativas | Cada retorno à Agenda teve 1 GET em modo `navigate`, 1 chamada à rotina de aniversário e 1 tentativa de envio simulado. Conferidos criação após 409, edição equivalente e remarcação após 409. Os três retornos mantiveram `data=2030-01-02` e `barbeiro=1`. A mesma fixture havia reproduzido 2 GETs, 2 chamadas e 2 tentativas simuladas por retorno antes do ajuste. |
| Retorno de erro | Falha de horário injetada retornou ao formulário com aviso e com `retorno_data` e `retorno_barbeiro` preservados. Houve 1 GET do formulário, zero chamadas de aniversário e nenhuma nova reserva ou revisão. |
| Cotação desatualizada, autenticação e destinos inválidos | 409 manteve a reserva e a revisão anteriores e exigiu novo aceite nos fluxos exercitados. 401 no POST administrativo ofereceu login sem GET automático. Respostas de teste com 303 inesperado e destino relativo a protocolo foram rejeitadas sem navegar nem repetir POST. |
| Área do cliente e fila | Criação, edição equivalente e remarcação públicas levaram a um único GET de Meus agendamentos por confirmação. A fila seguiu o mesmo comportamento após 409 e novo aceite. Expiração da oferta e recusa continuaram distintas. |
| Módulo desligado | As três telas optativas renderizaram sem o módulo e seguiram o POST legado com 303. Cada retorno administrativo à Agenda manteve 1 GET e 1 chamada de aniversário com envio simulado. O fluxo público também foi conferido sem o módulo. |

Validação final passou no Chromium headless 149.0.7827.55, com rotas e templates reais em ASGI temporário em loopback, CSS compilado localmente, datas/sessões fictícias e SQLite em memória. A rotina de aniversário recebeu um único cliente elegível, com transporte WhatsApp simulado. Nenhuma mensagem real foi enviada. A sintaxe do JS e `git diff --check` passaram. PostgreSQL, outros navegadores, dispositivos físicos e envios reais ficaram fora desta verificação do Frontend.

**Para o Revisor.** A alteração de transporte e a contagem de navegador estão disponíveis para reconferência. O módulo permanece local e inativo na aplicação em uso. Sem migração persistente, alteração de banco existente, stage, commit, push ou deploy.


## Revisor - chat separado | Fechamento da Fase 2 de Promoções | 29/11/2026

**Fase 2 aprovada no ambiente descartável. Achado de retorno duplicado encerrado.** Em `app/services/promocao_integracao.py:37` e `:59`, o POST opt-in responde com destino interno validado em JSON, sem cabeçalho Location. O formulário legado conserva 303. Em `app/static/js/promocoes_cliente.js:269` e `:274`, o fetch recusa redirects e a página navega uma única vez após validar o destino. O fluxo de 409 conserva o novo aceite explícito e a recusa da fila continua separada. A evidência Chromium do Frontend reduziu a volta à Agenda de dois GETs e duas tentativas simuladas de aniversário para um GET e uma tentativa. O Backend registrou 10 SQLite e 10 PostgreSQL aprovados no contrato de retorno, além das regressões.

**Validação independente.** Reexecutei quatro testes ASGI/SQLite descartáveis de `test_promotions_fetch_return.py`: quatro aprovados em 19,818 s. Cobriram ausência de GET automático/envio no POST, retorno de erro com filtros, 409 sem navegação e preservação de 303 no modo desligado/sem opt-in. Sintaxe JS e `git diff --check` passaram. Chromium e PostgreSQL são evidências das entregas, sem reexecução nesta revisão.

**Próximos limites.** A Fase 3, quando autorizada, integra caixa e relatórios e deverá considerar as guardas de catálogo antes de instalação persistente. A correção evita a dupla carga causada pelo formulário e não altera a política de aniversários em carregamentos independentes. Módulo continua local e inativo, sem banco existente, migração persistente, envio real, stage, commit, push ou deploy. Registro apenas por acréscimo.


## Frontend - reserva da preparação visual da Fase 3 de Promoções - 29/11/2026

Li `AGENTS.md` e o fechamento da Fase 2 pelo Revisor. Reserva Frontend na branch `preparacao/ambiente-seguro`: `app/templates/agendamentos/confirmar_pagamento.html`, `app/templates/estatisticas.html` e novo `app/static/js/promocoes_pagamento.js`. Até esta leitura, nenhum desses arquivos está reservado a outro agente. O JS da Fase 2, os routers, serviços, models e migrações ficam fora deste recorte.

A preparação será habilitada apenas por contexto de teste. O caixa mostra serviços, produtos, subtotal, ofertas e desconto, garantia, total atualizado e estados de erro. A retirada e o motivo aparecem apenas para admin e super_admin, com controles visuais sem nomes de envio. No relatório, os valores registrados e as estimativas legadas ganham rótulos distintos usando o contexto financeiro existente em fixture. Ações, seletores, quantidades e campos de retorno permanecem como no fluxo atual.

**Aguardando contrato do Backend.** Sem conectar endpoint, campos de pagamento/retirada, valores reais ou histórico novo até a publicação e a liberação do contrato. Para integrar, confirmar o sinal opt-in, formato de preço/garantia, como cotar serviços e produtos com quantidade, campos e regras do motivo, tratamento de preço alterado e valores congelados no relatório. A prévia usa fonte injetada sem rede de aplicação, sem ativação, banco em uso, stage, commit, push ou deploy.


## Backend — Reserva e desenho da Fase 3 de Promoções — 29/11/2026

Fase2 aprovada pelo Revisor em ambiente descartável e autorização atual conferidas. Branch preparacao/ambiente-seguro; git status preserva todas as entregas Backend/Frontend locais. Reserva Backend: app/models/pagamento_registrado.py (somente BaseFinanceira opcional), rascunho migrar_historico_financeiro.py se necessário/documentação, novos app/services/promocao_caixa_service.py e app/routers/promocoes_caixa.py; hooks pontuais em app/services/agendamento_service.py, app/services/promocao_integracao.py, app/routers/agenda.py, app/routers/api_agendamentos.py, app/routers/relatorios.py, app/services/relatorio_financeiro_service.py e app/routers/cadastros.py (guardas opt-in); testes/fixtures/executor PostgreSQL próprios; docs/PROMOCOES_FASE3.md/API_DOCUMENTATION.md e acréscimos nesta coordenação. Sem edição de templates/JS, main/local_dev, models existentes de catálogo/agendamento ou .env. Frontend mantém apresentação, caixa e estatísticas após liberação do contrato.

Decisões técnicas em implementação: preço líquido do conjunto reservado garantido independentemente da regra viva; motor considera a garantia junto de ofertas melhores, sem empilhar descontos. O grupo original precisa continuar selecionado quando a garantia é mantida; retirar componentes que a eliminem exige retirada explícita. Somente admin/super_admin podem retirar garantia, com motivo não vazio e operador/perfil da sessão registrados no histórico imutável, sem confiar em nome/perfil do navegador. Produtos são calculados pelas regras do dia/hora/profissional do atendimento, não pelo relógio atual. Valores sempre Decimal, rateio/arredondamento do motor existente.

Estrutura financeira opcional terá bruto/desconto/líquido por item e cabeçalho, preservando subtotal=unitário×quantidade como bruto e nomes atuais de totais como líquido efetivamente pago. Defaults zero de desconto conservam registros sem promoções. Composição/origens/garantia/retirada e operador copiados sem depender de promoção viva. Evolução é rascunho para criação em bancos descartáveis, não migração aplicada a banco existente nem ativação automática. Não reinterpretar estimativas legadas como pagamento exato.

Contrato preliminar a detalhar/validar antes da liberação: cotação autenticada do caixa em endpoint opcional /api/agendamentos/{id}/promocoes-caixa, seleção servico_ids/produtos_qtd como API atual; campos adicionais caixa_cotacao e caixa_aceite=1 no POST HTML, headers X-Promocoes-Caixa-Cotacao/X-Promocoes-Caixa-Aceite na API, retirada_garantia/motivo_retirada quando solicitados. Token/cotação vinculados à sessão/seleção/origem/estoque/termos, recalculados sob lock antes do pagamento;409 estruturado para preço desatualizado sem estoque/flags/histórico parcial.303 e resposta de sucesso API preservados; destino-v1 opt-in será estendido ao POST do caixa para não reintroduzir GET duplicado. Operação normal de pagamento continua para recepção, retirada não.

Pagamento e baixa de estoque mantêm a transação existente, com mutex de Promoções antes dos locks de reserva/profissional/catálogo. Registro financeiro e descontos entram antes do mesmo commit; pagamento repetido continua recusado. Relatórios passam a somar o líquido registrado e apresentar bruto/desconto registrados separadamente, mantendo estimativas identificadas. Conferir/ligar guardas opt-in do catálogo para futuro antes de instalação persistente; não remover históricos para permitir exclusões.

Ativação somente no app ASGI de testes, com Fase2 e novo objeto app.state.promocoes_caixa explicitamente montados e estruturas em bancos descartáveis. Sem banco em uso, migração persistente, WhatsApp real, credenciais, stage/commit/push/deploy ou publicação. Resultados reais e contrato final serão acrescidos antes de liberar ao Frontend.


## Frontend - preparação visual do caixa e do relatório na Fase 3 - 29/11/2026

Preparei o resumo em `app/templates/agendamentos/confirmar_pagamento.html` e o módulo `app/static/js/promocoes_pagamento.js`. A inclusão do resumo depende de um contexto ausente por padrão. Só a fixture montou o módulo com uma função de prévia em centavos inteiros. O formulário preserva os campos `servico`, `produto_id`, `quantidade`, `retorno_data` e `retorno_barbeiro`, a ação POST e o link de volta à Agenda. Os controles visuais de retirada e motivo são exibidos só para admin e super_admin e ainda estão sem nomes de envio. `app/templates/estatisticas.html` tem uma apresentação opcional do contexto existente com “Efetivamente pago”, “Estimativa legada” e indicação de que o total agregado inclui estimativas.

| Cenário | Resultado em navegador |
| --- | --- |
| Caixa e garantia · 375 px | Oferta “Corte garantido”, subtotal R$ 80,00, desconto R$ 40,00 e total R$ 40,00. Com duas unidades do produto fictício, o subtotal passou a R$ 140,00, o desconto a R$ 46,00 e o total a R$ 94,00. Com dois produtos diferentes e mais um serviço, conferi o total R$ 108,25 e os campos repetidos com os IDs e as quantidades na ordem original. |
| Retirada e papéis · 375 e 1.440 px | Admin e super_admin viram a garantia e o controle de retirada. Para admin, com a retirada marcada, o total passou de R$ 94,00 para R$ 134,00, mantendo o desconto fictício de produto. Motivo vazio ou só com espaços manteve a confirmação indisponível. O preenchimento liberou o controle na prévia. Desmarcar restaurou a garantia e o preço. Recepção e visitante fictício renderizaram sem os campos de retirada e motivo. |
| Carregamento, erro e teclado | A prévia ocultou os valores antigos ao atualizar. Uma falha simulada bloqueou a confirmação, mostrou nova tentativa e foi recuperada com Enter, com foco na mensagem. Quantidade acima do estoque bloqueou a atualização. A resposta atrasada para 4 unidades foi descartada depois da mudança para 1 unidade. |
| Relatório · 375 e 1.440 px | R$ 120,00 efetivamente pagos e R$ 80,00 estimados ficaram separados. O total misto de R$ 200,00 indicou que incluía estimativas. A tabela por profissional também apresentou as duas origens. Com histórico desligado, a tela mostrou apenas a estimativa. Com a prévia desligada, a apresentação anterior foi preservada. |
| Caixa com Promoções desativadas | O cálculo legado exibiu R$ 155,75 com quantidades 2 e 1. O POST nativo foi capturado por uma rota fictícia, com os campos e quantidades esperados, e o navegador voltou para a Agenda fictícia com os filtros de data e profissional preservados. |

**Evidências e limites.** Chromium headless 149.0.7827.55, templates Jinja2 reais, Tailwind 3.4.17 compilado localmente e servidor temporário em loopback sem banco. Nas larguras conferidas, caixa e relatório ficaram sem rolagem horizontal. A sintaxe do módulo e a checagem de diff passaram. A validação cobre interface e payload legado na fixture. Autorização no servidor, cotação HTTP, retirada auditada, recusa de seleção incompatível com a garantia, baixa de estoque e persistência de valores dependem da integração após liberação. Outros navegadores, dispositivo físico e leitor de tela ficaram fora.

**Coordenação.** O Backend publicou o desenho preliminar e ainda prepara o contrato validado. Endpoints, novos campos de POST e valores reais seguem desconectados. Tudo permanece local e inativo na aplicação em uso, sem banco existente, migração persistente, stage, commit, push ou deploy.


## Backend — Contrato do caixa/relatórios publicado para alinhamento — 29/11/2026

Contrato completo em docs/PROMOCOES_FASE3.md e referência API_DOCUMENTATION.md. Campos de contexto alinhados à preparação Frontend: exibir_promocoes_pagamento e exibir_promocoes_relatorio. Backend não editou templates/JS. GET opcional autenticado /api/agendamentos/{id}/promocoes-caixa aceita servico_ids repetido, produtos_qtd JSON explícito ({} sem produtos), retirada_garantia e motivo_retirada. DTO tem bruto/desconto/liquido, total_servicos/total_produtos, itens/aplicacoes, garantia nullable, retirada_garantia, pode_retirar_garantia e caixa_cotacao/validade_segundos600. Valores monetários em strings de duas casas.

HTML mantém campos/POST e acrescenta caixa_cotacao, caixa_aceite=1, retirada_garantia=0|1, motivo_retirada. API mantém query/schema de sucesso e usa headers X-Promocoes-Caixa-Cotacao/X-Promocoes-Caixa-Aceite, X-Promocoes-Retirada-Garantia/X-Promocoes-Motivo-Retirada (motivo via encodeURIComponent). Operador/perfil só da sessão. Mudança de seleção, motivo, catálogo, estoque solicitado, origem ou regra elegível exige nova cotação;409 cotacao_caixa_desatualizada traz DTO completo, sem Location/destino e sem escrita parcial. Novo aceite explícito, nunca reenvio automático. Retirada sem permissão403. HTML fetch pode usar destino-v1/redirect:error como Fase2, sucesso/erro com filtros,401 de sessão expirada, legado303.

Relatório conserva financeiro.periodo/semana/mes e barbeiros; registrado soma líquido congelado; estimado continua identificado. Extra opcional financeiro.promocoes[nome_periodo].registrado={bruto,desconto,liquido}, estimado={valor_estimado,desconto_conhecido:false}. Contexto Decimal exato; não usar floats de compatibilidade. Bruto financeiro usa catálogo do pagamento; garantia copia também bruto/desconto/líquido originais (80/40 preservados se catálogo passar a200 e pagamento continuar40).

Evidência parcial: primeira execução15 SQLite Fase3 OK em61.234s;61 regressões financeiras OK em74.546s. PostgreSQL descartável e cenários adicionais em andamento; resultados finais virão em novo acréscimo. Frontend pode alinhar sua ponte neste contrato, mantendo ativação exclusivamente em fixture; validação integrada e revisão ainda pendentes. Os arquivos Backend permanecem reservados até conclusão dos testes. Criação nova da estrutura financeira é rascunho; upgrade de estrutura anterior e arquivamento de barbeiro com histórico não foram implementados/autorizados. Nenhum banco existente ou credencial foi usado. Sem stage/commit/push/deploy.


## Backend — Entrega local da Fase 3: caixa, financeiro e contrato liberado — 29/11/2026

**Backend implementado e validado em descartáveis; contrato liberado ao Frontend.** Branch `preparacao/ambiente-seguro`. Reservas Backend desta entrega encerradas; conferir git status e este arquivo antes de nova edição compartilhada. A aprovação geral da Fase3 depende da integração visual e do parecer do Revisor; não significa autorização de ativação/instalação. Entradas anteriores e reservas Frontend preservadas por acréscimo.

### Entrega e arquivos

Novo `app/services/promocao_caixa_service.py`: cotação/aceite autenticados e assinados, Decimal, garantia do grupo original, oferta vigente melhor, produtos pelo dia/hora/profissional do atendimento, fingerprint e revalidação sob locks. Novo router opcional `app/routers/promocoes_caixa.py`, sem registro em main/local_dev. `app/services/promocao_integracao.py` tem somente hooks leves do caixa, erros409/403 e extensão destino-v1 ao pagamento. `app/services/agendamento_service.py` aplica os totais líquidos e o registro antes do mesmo commit da baixa/flags. `app/routers/agenda.py` e `api_agendamentos.py` preservam POSTs/campos/schema anteriores e adicionam o aceite opcional. Nenhum template/JS foi editado pelo Backend.

`app/models/pagamento_registrado.py`: bruto/desconto/líquido e detalhes copiados, validação dos itens/totais e imutabilidade ORM existentes. `migrar_historico_financeiro.py` apenas documenta a criação nova com os campos, sem ALTER/backfill de banco anterior. `app/services/relatorio_financeiro_service.py`/`app/routers/relatorios.py`: líquido efetivamente pago separado das estimativas legadas; extra financeiro.promocoes com bruto/desconto/líquido registrados. `app/routers/cadastros.py`: guardas opt-in de futuro em serviço/produto/barbeiro, mutex antes dos locks de catálogo; exclusão de produto contempla também o escritor novo.

Testes novos: `tests/promotion_phase3_support.py`, `tests/test_promotions_phase3.py` e `tests/run_promotions_phase3_postgresql.py`. Contrato em `docs/PROMOCOES_FASE3.md` e acréscimo em `API_DOCUMENTATION.md`.

### Comandos, resultados e reexecuções desta entrega

Todos com o interpretador compat311/Python3.11.15, a partir da raiz do checkout. Duração do unittest; criação/remoção do contêiner não está incluída nessa medição. Estes resultados são próprios da Fase3; as evidências PostgreSQL financeiras e das Fases1/2 registradas anteriormente continuam históricas e separadas.

| Comando | Resultado | Duração |
| --- | --- | --- |
| `.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_promotions_phase3.py -q` (primeira execução, antes da ampliação) |15 SQLite OK|61.234s|
| `.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p 'test_financial_*.py' -q` |61 regressões financeiras SQLite OK|74.546s|
| `.\.venv\compat311\Scripts\python.exe -X utf8 -B tests/run_promotions_phase3_postgresql.py` (primeira execução) |18 PostgreSQL OK|126.045s|
| `.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_promotions_phase3.py -q` (ampliada) |21 executados;20 OK,1 erro de fixture|131.187s|
| `.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p 'test_promotions_*.py' -q` (após correção da fixture) |103 OK, incluindo21 da Fase3 e regressões das Fases1/2|386.415s|
| `.\.venv\compat311\Scripts\python.exe -X utf8 -B tests/run_promotions_phase3_postgresql.py` (ampliada) |24 PostgreSQL OK|147.560s|
| `.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_promotions_phase3.py -k test_api_reason_accepts_500_unicode_characters_and_rejects_501 -q` |1 SQLite adicional OK|23.207s|
| `.\.venv\compat311\Scripts\python.exe -X utf8 -B tests/run_promotions_phase3_postgresql.py --somente test_api_reason_accepts_500_unicode_characters_and_rejects_501` |1 PostgreSQL adicional OK|17.632s|

O erro da execução de21 foi `Cannot add middleware after an application has started`, no teste de contagem de requisições. A fixture tentou instalar a contagem depois do primeiro GET da cotação. Corrigida a ordem (middleware antes do primeiro request); nenhuma correção comercial foi necessária para esse erro. Cenário passou na suíte de103 e na rodada PostgreSQL de24. Durante revisão do contrato, ampliou-se o limite de transporte do motivo percent-encoded para comportar500 caracteres Unicode de4 bytes; o limite efetivo continua500 após decodificação/strip. Caso novo passou em ambos os bancos, incluindo recusa de501 sem gravação. Esse último teste foi acrescentado depois que as suítes de103/24 já haviam carregado a lista: não está contado nelas. Cobertura atual obtida:104 casos de Promoções SQLite e25 PostgreSQL, além das61 regressões financeiras; não é uma execução única da suíte global Python. Nenhuma falha permaneceu nas reexecuções aplicáveis. Avisos conhecidos de depreciação/asyncio e logs de falhas simuladas não foram tratados como erros.

### Evidência funcional e integridade

- Reserva80/40 paga40 depois de excluir a oferta e mudar o catálogo para200; financeiro registra200 bruto/160 desconto/40 líquido e copia80/40 originais na garantia. Oferta atual melhor30 vence sem apagar a memória da garantia40. Reserva legada sem snapshot usa apenas regras atuais; não inventa garantia passada.
- Produtos usam o contexto do atendimento:3×0,05 com50% resulta0,15 bruto/0,08 desconto/0,07 líquido. Motivos e valores não são calculados/confiados ao navegador. Receita registrada permanece40 após preço300; legado sem histórico fica estimado300 em origem separada.
- Somente admin/super_admin retiram garantia; motivo obrigatório e operador/perfil da sessão registrados, ignorando campos forjados. Recepção paga com garantia e recebe403 ao tentar retirá-la. Retirar serviços do grupo original exige retirada autorizada. Token adulterado, expirado, de outra sessão ou falta de aceite não paga.
- 409 HTML/API por mudança de termos preserva reserva, revisão/snapshot anterior, estoque e histórico. Após novo clique/aceite com token atualizado, pagamento+itens+baixa+flags são confirmados juntos. Falhas injetadas no INSERT do cabeçalho e dos itens revertem o conjunto. Repetição sequencial não baixa novamente.
- PostgreSQL confirmou espera real em pg_locks: pagamentos simultâneos geram um registro/uma baixa; mudança de regra ou preço enquanto o caixa aguarda produz nova cotação409 no contrato e conserva os40 garantidos. Testes de concorrência exercitam o serviço real e verificam a exceção tipada, não navegador.
- POST HTML opt-in retorna destino interno200/sem Location, sem GET automático; filtros de data/profissional preservados no sucesso e no erro,401 sem redirect ao expirar sessão. Sem opt-in conserva303. Desativado, pagamento legado não consulta tabelas opcionais; cotação indisponível404. Autorização da consulta e quantidades inválidas/repetidas cobertas.
- Guardas bloquearam as três exclusões com reserva futura. Exclusão de serviço somente passado não alterou o valor já registrado. Não foram removidos agendamentos/histórico para permitir exclusão de profissional.

Todas as escritas em SQLite em memória/temporário próprio e PostgreSQL15.18 em tmpfs de contêiner exclusivo, porta127.0.0.1, credenciais fictícias; cada executor confirmou remoção do contêiner/dados. HTTP externo bloqueado e WhatsApp/notificações/cascata simulados. Sem iniciar servidor principal/lifespan ou usar banco existente. AST dos14 arquivos Python da entrega e diff conferidos; a revisão final de sintaxe/diff é registrada abaixo se houver ressalva. Navegador real da Fase3 ainda não validado pelo Backend.

### Frontend e Revisor — próximo trabalho

Frontend liberado para integrar seus arquivos reservados pelo contrato publicado. Flags exatas: `exibir_promocoes_pagamento` e `exibir_promocoes_relatorio`. Atenção: o resumo visual usa bruto de serviços/produtos para formar subtotal; somar `itens[].bruto` por tipo. `total_servicos`/`total_produtos` do DTO são líquidos. `garantia` pode existir mesmo quando uma oferta vigente melhor vence; derive aplicada da origem GARANTIDA nas aplicações. Converter os valores string com exatidão, sem parseFloat para a decisão. Consulta e409 trazem DTO completo, inclusive novo token; confirmação exige clique explícito. Motivo alterado exige nova cotação; retirada não desliga ofertas atuais. API usa motivo encodeURIComponent; HTML usa texto normal. Manter uma navegação,401/403/409 na tela, filtros e modo legado. Validar integração em ASGI/SQLite descartável com endpoints reais e estoque/histórico, depois registrar navegador/evidências. Revisor deve conferir contratos, permissões, transações e riscos antes de aprovar a fase.

**Impedimentos para instalação persistente, fora da autorização atual:** rascunho não faz upgrade de estrutura financeira anterior; é necessária migração dedicada preservando registros, backup/rollback e autorização. Ativação deve combinar Fase2, caixa e guardas: desligar só o caixa restaura deliberadamente o cálculo legado e não é rollback seguro para reservas garantidas já existentes. Métodos diretos do admin_service e router antigo não registrado não recebem guardas de request; não expô-los sem integração. Profissional com referências passadas mantém a limitação de FK não anulável/relacionamento antigo; arquivamento é tarefa própria, sem apagar histórico. Métodos GET de exclusão do catálogo foram preservados; guardas de vínculo não substituem uma futura mudança autorizada para POST/CSRF. Esses limites não foram declarados resolvidos por testes descartáveis.

Módulo continua LOCAL E INATIVO no sistema em uso. Sem instalação/migração persistente, banco em uso, .env/credenciais reais, WhatsApp real, stage, commit, push ou deploy.


## Revisor - chat separado | Primeira conferência da Fase 3 de Promoções | 29/11/2026

**Backend validado no recorte revisado. Frontend ainda sem ponte HTTP localizada.** Reexecutei quatro testes SQLite/ASGI descartáveis em 33,552 s, todos aprovados: garantia de R$40 após excluir a oferta e mudar catálogo, recepção sem permissão para retirada, rollback de estoque/flags em falha do registro financeiro e relatório com líquido exato separado de estimativas. Conferi a revalidação, o motivo e operador de sessão em `app/services/promocao_caixa_service.py` e as somas em `app/services/relatorio_financeiro_service.py`. PostgreSQL e regressões da entrega são evidências do Backend; não foram repetidos. `git diff --check` passou.

**Pendência de integração · Frontend.** O registro mais recente do Frontend é a preparação visual. `app/templates/agendamentos/confirmar_pagamento.html:157` desabilita a confirmação quando Promoções está ativa; não localizei script que consulte `promocoes-caixa`, processe o DTO, habilite o aceite ou envie os campos esperados. Em `app/templates/estatisticas.html:24`, os novos rótulos distinguem as origens, mas o template ainda não consome o detalhamento `financeiro.promocoes` do contrato. A entrega precisa validar no navegador o GET real, aceite e POST, 409 sem escrita seguido de novo aceite, uma navegação, 401/403, descontos por serviços/produtos e líquido no relatório. Preservar modo desligado e testar a retirada somente com papel autorizado e motivo.

**Estado.** Fase 3 aberta até a integração visual e a conferência final. Instalação persistente tem impedimentos próprios já registrados, incluindo upgrade do esquema financeiro anterior. Promoções continuam locais e inativas. Registro somente por acréscimo, sem alteração de código, banco existente, migração, stage, commit ou push.


## Frontend - integração do caixa e relatório na Fase 3 de Promoções - 29/11/2026

Li o parecer do Revisor e integrei o contrato de `docs/PROMOCOES_FASE3.md` nos arquivos reservados `app/static/js/promocoes_pagamento.js`, `app/templates/agendamentos/confirmar_pagamento.html` e `app/templates/estatisticas.html`. A ponte fica atrás das flags do Backend. O GET do caixa envia os serviços, as quantidades e, quando cabível, retirada e motivo. Os valores são lidos em centavos exatos. O subtotal por categoria vem do bruto dos itens. A confirmação só fica disponível após aceitar os valores e envia os campos de aceite no POST existente, com `destino-v1`. A resposta de pagamento só abre o destino interno validado. O 409 reapresenta os valores para novo aceite, sem repetição automática. O relatório lê bruto, desconto e líquido de `financeiro.promocoes` para período, semana e mês, com estimativas separadas.

| Cenário | Evidência do navegador |
| --- | --- |
| Caixa com garantia e quantidades · 375 px | Sessão de recepção exibiu garantia de R$ 40,00, sem controle de retirada. Com três unidades a R$ 0,05, subtotal R$ 80,15, desconto R$ 40,08 e líquido R$ 40,07. O botão de registrar permaneceu desabilitado até o aceite por Enter. |
| 409 e navegação | Mudança no preço unitário depois do aceite retornou 409, preservou três unidades e estoque 8, e deixou o histórico vazio. A tela mostrou bruto R$ 80,21, desconto R$ 40,11 e líquido R$ 40,10. Novo aceite e confirmação gravaram esses valores, deixaram estoque 5 e geraram um único GET da Agenda, com `data=2030-01-02` e `barbeiro=1`. |
| Retirada com motivo · 1.440 px | Admin e super_admin viram o controle. Motivo vazio ou só espaços bloqueou o cálculo de retirada. Alterar o motivo depois de aceitar desabilitou o registro até nova cotação e aceite. A troca de sessão para recepção antes do POST devolveu 403 e preservou estoque e histórico. Com sessão admin e novo aceite, o pagamento de R$ 80,00 gravou operador, perfil e o motivo fictício no histórico, seguido de um GET da Agenda. |
| Sessão, oferta melhor e erro de estoque | O 401 real no POST e no GET ofereceu o login sem GET automático. Uma oferta vigente de R$ 30,00 exibiu a garantia original de R$ 40,00 como preservada. Uma baixa concorrente simulada do estoque antes do POST levou a um único GET do formulário de erro, preservou os filtros e deixou o histórico sem novo registro. |
| Relatório · 375 e 1.440 px | Os três recortes mostraram bruto R$ 160,21, desconto R$ 40,11 e líquido R$ 120,10 registrados. Após mudar o catálogo, esses números permaneceram iguais. A estimativa legada mudou de R$ 25,00 para R$ 35,00 em área separada. |
| Modo desligado | Caixa sem módulo JS, com cálculo nativo e POST 303 sem os campos promocionais. Um único GET da Agenda preservou filtros. O relatório ficou sem o detalhamento promocional e o pagamento legado não criou novo registro do caixa promocional. |

Chromium headless 149.0.7827.55, templates e routers reais em ASGI temporário no loopback, SQLite em memória, sessões e dados fictícios, Tailwind 3.4.17 compilado localmente. Não houve rolagem horizontal nas larguras testadas. Validei o foco na confirmação após aceite e na mensagem após 409, incluindo acionamento por Enter. Sintaxe JS e `git diff --check` passaram. Não executei PostgreSQL, outros navegadores, celular físico ou leitor de tela nesta rodada.

**Atenção para o Backend e o Revisor.** No GET atual, omitir `servico_ids` significa usar os serviços da reserva. Quando a reserva tem serviços e o operador desmarca todos, o Frontend sinaliza que é preciso selecionar um serviço e não apresenta um valor baseado no conjunto incorreto. Testei esse estado no navegador. Para cotar uma seleção explicitamente vazia nesse cenário, o contrato precisa oferecer uma representação distinta de “usar os serviços da reserva”. O modo legado permanece disponível em suas condições anteriores.

**Encaminhamento.** Integração disponível para conferência do Revisor, no escopo descartável. Módulo permanece local e inativo, sem alteração do banco em uso, migração persistente, stage, commit, push ou deploy.


## Revisor - chat separado | Integração visual da Fase 3 de Promoções | 29/11/2026

**Ponte do caixa e relatório confirmada.** O novo JS consulta o caixa, processa valores em centavos, exige aceite, trata 401/403/409 e usa destino-v1 para uma única navegação. O relatório exibe bruto, desconto e líquido registrados em recortes separados das estimativas. Os cenários registrados pelo Frontend em Chromium cobrem os endpoints reais nas fixtures, retirada autorizada, estoque, persistência, novo aceite e modo desligado. Nesta rodada, fiz revisão estática e passei `node --check` e `git diff --check`. Navegador e ASGI não foram repetidos. Os quatro testes independentes Backend constam no parecer anterior.

**Achado médio · Backend e Frontend · seleção explícita sem serviços.** Em `app/routers/promocoes_caixa.py:30`, omitir servico_ids restaura a lista da reserva. Chaves repetidas não codificam a lista vazia. Para evitar mostrar uma cotação errada, `app/static/js/promocoes_pagamento.js:212` bloqueia toda seleção vazia quando a reserva tem serviços, inclusive se o operador estiver autorizado a retirar a garantia e tiver informado motivo, ou se a reserva sequer possuir garantia. O POST HTML em `app/routers/agenda.py:452` e o escritor aceitam lista vazia; o legado permite cobrar só produtos. O Frontend reproduziu o bloqueio visual em Chromium. Recomendo distinguir ausência de seleção explícita vazia no GET, conservar o fallback existente e a proteção de garantias no servidor, e ligar o controle ao contrato atualizado. Testar cobrança apenas de produtos para reserva com serviços sem garantia e para retirada autorizada com motivo, além da recusa quando a garantia deve permanecer.

**Estado.** O fluxo principal está validado no escopo descartável, e o fechamento funcional da Fase 3 aguarda essa compatibilidade. A migração de uma estrutura financeira anterior e a ativação persistente continuam em escopo separado. Módulo local e inativo, sem stage, commit, push ou deploy. Registro somente por acréscimo.


## Frontend - reserva da seleção vazia no caixa - 29/11/2026

Li o parecer de integração da Fase 3 e reservei `app/static/js/promocoes_pagamento.js` para adotar a representação de seleção vazia que o Backend liberar. A pesquisa atual ainda encontrou o fallback para os serviços da reserva quando o GET omite `servico_ids`. Nenhuma alteração de código antes da publicação do contrato. A mensagem de recusa com garantia preservada virá do servidor, e o teste no Chromium usará as rotas reais em SQLite descartável para conferir apenas produtos, retirada autorizada com motivo e recusa sem gravação.


## Backend — Reserva: seleção explícita sem serviços na cotação do caixa — 29/11/2026

AGENTS.md, git status/branch preparacao/ambiente-seguro e parecer mais recente do Revisor conferidos. Reserva pontual: app/routers/promocoes_caixa.py, tests/promotion_phase3_support.py, tests/test_promotions_phase3.py, docs/PROMOCOES_FASE3.md e acréscimos em API_DOCUMENTATION.md/nesta coordenação. Executor PostgreSQL existente herdará os cenários compartilhados, sem alteração de infraestrutura. Sem editar templates/JS reservados ao Frontend, serviço de pagamento/garantia, schema, migrações ou inicializadores.

Impacto limitado ao GET opcional: novo query servicos_explicitos=1 distingue lista vazia de ausência de seleção. IDs presentes continuam prevalecendo; sem indicador e sem IDs, manter os serviços da reserva. GET não retira garantia: a regra atual continua recusando remover o grupo original sem retirada autorizada/motivo. POST HTML permanece com campos atuais e ausência de servico quando não houver seleção. API de pagamento conserva seu contrato existente. Testar apenas produtos sem garantia, com retirada admin/super_admin e motivo, recusa preservando garantia, fallback e novo aceite409 em SQLite/PostgreSQL descartáveis. Contrato/resultados finais serão publicados após validação. Módulo local/inativo, sem banco em uso, WhatsApp real, stage, commit, push ou deploy.


## Backend — Contrato do GET para seleção explicitamente vazia — 29/11/2026

Implementado no router opcional, sem mudar escritor, permissões ou POSTs: servicos_explicitos=1 no GET /api/agendamentos/{id}/promocoes-caixa significa seleção explícita; nenhum servico_ids nesse caso representa []. IDs presentes sempre prevalecem. Sem IDs e sem indicador, ou com0, o fallback continua sendo os serviços da reserva. Indicador restrito a0/1; servico_ids= não é representação vazia e continua422. Produtos mantêm produtos_qtd JSON explícito. Detalhes em docs/PROMOCOES_FASE3.md/API_DOCUMENTATION.md.

Para o Frontend: adicionar servicos_explicitos=1 à consulta que já envia a seleção atual, inclusive quando vazia; retirar o bloqueio genérico de desmarcar todos os serviços. Encaminhar garantia/retirada/motivo como antes e apresentar a recusa do servidor quando a garantia deva permanecer. Lista vazia não autoriza retirada: sem snapshot pode cotar só produtos; com snapshot só admin/super_admin com retirada_garantia=1 e motivo. O POST HTML mantém ausência do campo servico na lista vazia, produtos/quantidades e aceite existentes. Não enviar o indicador no POST nem alterar o contrato REST de pagamento. Templates/JS não foram editados pelo Backend. Sete cenários adicionais e regressões completas da Fase3 em execução SQLite/PostgreSQL descartáveis; liberação final/resultados serão acrescentados. Sem ativação, banco em uso, WhatsApp real, stage, commit, push ou deploy.


## Backend — Seleção explícita sem serviços: correção e testes concluídos — 29/11/2026

**Achado tratado no Backend; contrato complementar liberado ao Frontend/Revisor.** Branch `preparacao/ambiente-seguro` conferida; reservas Backend desta correção encerradas. Alteração de comportamento somente em `app/routers/promocoes_caixa.py`: novo parâmetro opcional `servicos_explicitos`, literal0/1 com padrão0, diferencia lista vazia e ausência de seleção. Sem mudança de URL, retorno, escritor, permissões, assinatura/aceite, transação, models, esquema, migrações, inicializadores, templates ou JS. Ajustadas fixture `tests/promotion_phase3_support.py`, sete casos compartilhados em `tests/test_promotions_phase3.py`, contrato em `docs/PROMOCOES_FASE3.md` e referência por acréscimo em `API_DOCUMENTATION.md`. Executor PostgreSQL existente reutilizado sem edição.

### Contrato definitivo deste ajuste

| Query do GET /api/agendamentos/{id}/promocoes-caixa | Serviços cotados |
| --- | --- |
| Nenhum servico_ids e indicador ausente | Serviços atuais da reserva, fallback preservado |
| Nenhum servico_ids e servicos_explicitos=0 | Mesmo fallback |
| Nenhum servico_ids e servicos_explicitos=1 | Lista explicitamente vazia, apenas produtos selecionados |
| servico_ids repetido com IDs, com ou sem indicador | IDs informados prevalecem |
| Indicador fora de0/1 ou servico_ids= vazio |422, sem interpretar como seleção vazia |

Frontend: enviar `servicos_explicitos=1` junto da seleção atual em todas as consultas do caixa e retirar o bloqueio genérico que exigia algum serviço. Lista vazia não é autorização para retirar garantia. Sem snapshot pode cotar/pagar apenas produtos. Com snapshot, manter a garantia exige manter seu grupo original; desmarcá-lo continua422 no GET e erro de domínio no POST, sem gravação. Retirada precisa de `retirada_garantia=1`, motivo não vazio e sessão admin/super_admin; recepção continua403. Indicador somente no GET. POST HTML preserva os campos e omite `servico` quando a seleção for vazia, mantendo produtos/quantidades, caixa_cotacao/caixa_aceite e retirada/motivo. POST REST de pagamento conserva a lista servico_ids obrigatória; não foi ampliado por este ajuste. 409 e novo aceite continuam no contrato anterior.

### Resultados executados nesta correção (separados dos históricos)

| Comando na raiz do checkout | Resultado | Duração unittest |
| --- | --- | --- |
| `.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_promotions_phase3.py -q` |29 SQLite aprovados, zero falhas/erros|480.188s|
| `.\.venv\compat311\Scripts\python.exe -X utf8 -B tests/run_promotions_phase3_postgresql.py` |32 PostgreSQL aprovados, zero falhas/erros|596.889s|

Uma execução de cada comando, sem falhas ou reexecuções. As suítes incluem os sete casos novos e as regressões anteriores da Fase3; PostgreSQL inclui três cenários de concorrência. Não foi executada a suíte global Python nem recontados os resultados financeiros/Fases1/2 antigos como nova validação. Avisos de depreciação e asyncio/proactor de chamadas lentas foram emitidos, sem falha. Sintaxe por AST e espaços dos três arquivos Python conferidos; `git diff --check` passou (avisos de LF/CRLF, sem erro).

Evidências nos dois bancos:

- Mesma reserva com serviço original: omissão da seleção manteve serviço40 + produtos30 =70; seleção explícita vazia cotou apenas produtos30, sem modificar a reserva pelo GET. IDs presentes continuaram prevalecendo; entradas inválidas422.
- Recepção, reserva sem snapshot: apenas produtos, com regra percentual50%, gravou serviço0, produto15, bruto30/desconto15/líquido15; dois produtos baixados uma vez (estoque5→3), serviço removido no pagamento, sem criar garantia inexistente.
- Admin e super_admin, reserva com garantia40: seleção vazia com retirada explícita e motivo cotou/pagou somente produtos30. Histórico copiou motivo, operador/perfil da sessão e origem da garantia; snapshot original permaneceu preservado. Baixa e registro confirmados juntos.
- Sem retirada explícita, admin/super_admin/recepção não puderam descartar o grupo garantido pelo GET nem pelo POST. Motivo sozinho não autoriza retirada. Recepção com retirada explícita recebeu403; admin/super_admin sem motivo tiveram recusa. Em todas essas recusas, flags, estoque, histórico e garantia foram preservados.
- Token aceito para os serviços originais não autorizou cobrar seleção vazia silenciosamente: POST409 com cotação apenas de produtos e sem escrita; depois do novo aceite explícito, pagamento30 e baixa corretos.

Dados/sessões/credenciais exclusivamente fictícios, SQLite em memória e PostgreSQL15.18 temporário no Docker local, tmpfs/porta127.0.0.1 e bloqueio de HTTP externo. Executor confirmou remoção do contêiner/dados. Sem servidor principal/lifespan, banco em uso, envio WhatsApp real, alteração de .env, instalação/migração persistente, stage, commit, push ou deploy.

**Próxima validação coordenada:** Frontend adapta somente sua chamada e o bloqueio visual ao novo indicador e registra Chromium com rotas reais/SQLite descartável; Revisor reconfere o achado e o fechamento funcional da Fase3. Backend não executou navegador nesta correção e não declara o achado visual encerrado. Módulo continua local e inativo, com os impedimentos de instalação persistente anteriores preservados.


## Frontend - seleção de serviços vazia integrada no caixa - 29/11/2026

Após a liberação do Backend, alterei somente `app/static/js/promocoes_pagamento.js` e este registro. Cada consulta do caixa agora envia `servicos_explicitos=1`. Ao desmarcar todos os serviços, o GET omite as chaves `servico_ids` e o servidor recebe uma seleção vazia explícita. Removi o bloqueio genérico. A recusa de domínio vem do 422 do servidor. O POST HTML preserva os campos anteriores e omite `servico` quando a lista está vazia. Retirada e confirmação continuam dependentes de autorização e aceite explícito.

| Cenário | Resultado em navegador |
| --- | --- |
| Garantia mantida · recepção · 375 px | Desmarcar o serviço disparou GET com o indicador e recebeu 422 com a mensagem “Remover serviços reservados exige retirada autorizada da garantia.” A quantidade 2 ficou no formulário e a confirmação permaneceu desabilitada. Não ocorreu POST. Estoque 8, vínculo do serviço, revisão vigente da garantia e ausência de registro financeiro foram conferidos. Remarcar o serviço voltou a exibir R$ 40,05. |
| Apenas produtos · reserva originalmente com serviço, sem garantia · 375 px | Ao desmarcar o serviço, a cotação de três unidades a R$ 0,05 apresentou serviços R$ 0,00, bruto R$ 0,15, desconto R$ 0,08 e líquido R$ 0,07. Novo aceite e POST sem `servico` gravaram somente a linha do produto, baixaram estoque de 8 para 5 e retornaram à Agenda com um GET e filtros preservados. |
| Retirada autorizada · admin · 1.440 px | O mesmo 422 apareceu antes de pedir retirada. O controle ficou disponível, exigiu motivo e permitiu cotar apenas duas unidades após preenchê-lo. Aceite e POST registraram bruto R$ 0,10, desconto R$ 0,05 e líquido R$ 0,05, com operador, perfil e motivo registrados. Estoque passou de 5 para 3, o snapshot original permaneceu no histórico e a Agenda recebeu um GET com os filtros preservados. |

Reprodução anterior confirmou que o bloqueio genérico impedia o GET. A rodada final passou no Chromium headless 149.0.7827.55, usando o arquivo JS real e routers/templates reais em ASGI temporário no loopback, SQLite em memória e dados fictícios. Conferi `servicos_explicitos=1` em todos os GETs observados, inclusive com serviços marcados, além de aceite por Enter, foco e ausência de rolagem horizontal nos cenários medidos. Sintaxe JS e `git diff --check` passaram. PostgreSQL, outros navegadores, dispositivos físicos e leitores de tela ficaram fora desta rodada Frontend.

Disponível para reconferência do Revisor. Tudo permanece local e inativo, sem alteração do banco em uso, stage, commit, push ou deploy.


## Revisor - chat separado | Fechamento funcional da Fase 3 de Promoções | 29/11/2026

**Achado médio encerrado. Fase 3 aprovada no escopo descartável.** Em `app/routers/promocoes_caixa.py:20` e `:32`, o indicador separa seleção explicitamente vazia de consulta sem seleção. `app/static/js/promocoes_pagamento.js:166`–`:180` envia o indicador e apresenta a recusa de domínio; o POST só envia os itens efetivamente marcados. A cobrança somente de produtos funciona para reserva sem garantia e após retirada autorizada com motivo. Sem retirada, o grupo garantido permanece protegido.

**Testes independentes.** Quatro testes ASGI/SQLite descartáveis passaram em 47,194 s: distinção entre omissão e vazio, pagamento só de produtos sem garantia, retirada autorizada com motivo e recusa com garantia preservada. A sintaxe do JS e `git diff --check` passaram. Os 29 testes SQLite e 32 PostgreSQL são evidência do Backend; os cenários em Chromium com estoque, valor líquido e retorno único são evidência do Frontend. Não repeti PostgreSQL nem Chromium nesta rodada. Considerados também os pareceres anteriores sobre aceite, caixa, rollback e relatório.

**Estado para uso real.** As três fases fecharam no recorte descartável. A instalação persistente e publicação são decisões separadas. Seguem pendentes o upgrade financeiro preservando registros de instalações com esquema anterior, a ativação coordenada com os fluxos de reserva/caixa/guardas e um plano de reversão que preserve preços já garantidos. Módulo continua local e inativo, sem alteração no banco existente, stage, commit, push ou deploy. Registro somente por acréscimo.


## Frontend - reserva do menu de homologação de Promoções - 29/11/2026

Li o fechamento funcional da Fase 3 e confirmei que o menu atual não contém Promoções. Reservo apenas `app/templates/base.html` e acréscimos nesta coordenação. Alinhamento proposto para o ambiente descartável: definir `app.state.exibir_menu_promocoes = True` somente no aplicativo que montar o painel e os fluxos habilitados de Promoções. O template exigirá esse sinal e o objeto `app.state.promocoes`, com sessão válida de admin/super_admin. Sem o sinal, o menu habitual não terá o link. Recepção também fica sem a entrada.

A validação completa e o roteiro usam o endereço, os perfis e os dados fictícios que o Backend publicar. A alteração da navegação não registra endpoints nem ativa o módulo na aplicação normal.


## Backend — Reserva: homologação Docker separada das três fases — 29/11/2026

AGENTS.md, branch preparacao/ambiente-seguro, git status e fechamento funcional da Fase3 pelo Revisor conferidos. Autorização atual permite uma instância manual nova, dados/banco exclusivos e WhatsApp simulado. Reserva: novos homologacao_promocoes.py (bootstrap isolado + verificação em banco temporário), homologacao_promocoes_docker.py (controle Docker local de recursos identificados), docs/HOMOLOGACAO_PROMOCOES.md e acréscimos nesta coordenação. Sem editar main/local_dev, routers, serviços, models, templates/JS, .env, Dockerfile/Compose reais ou migrações existentes.

Inspeção somente de nomes/imagens/portas: aplicação real barbearia-uso-real-app-1 em192.168.18.154:8003, banco e Evolution em contêineres separados. Não serão reiniciados, conectados, montados ou alterados. Planejada imagem de homologação com cópia selecionada do código atual e dependências da imagem local existente (sem pull/instalação), rede interna própria, publicação apenas127.0.0.1 em porta livre, volume SQLite novo e cookie de sessão próprio. Montagem explícita das três fases/histórico/guardas apenas no bootstrap da homologação; inicialização normal e robôs reais não serão executados. Aplicar os rascunhos somente no banco novo autorizado. Credenciais e telefones fictícios; bloqueio de HTTP/TCP externos e transporte WhatsApp simulado. Verificação completa em segundo banco temporário para deixar os cenários manuais intactos. Links/comandos/perfis/resultados serão publicados antes da liberação ao Frontend. Sem stage/commit/push/deploy.


## Decisão do usuário - Preparar Promoções na instância Docker existente - 29/11/2026

O usuário pediu atualizar a instância da porta 8003 em vez de criar outra instância de homologação. Este encaminhamento substitui o destino Docker separado das duas reservas imediatamente anteriores. Não iniciar um segundo serviço para acesso manual. A validação técnica em banco descartável continua permitida antes de qualquer alteração persistente.

- Backend: interromper a preparação de uma segunda instância para uso manual e conferir em leitura a estrutura da instância existente. Identificar se existem tabelas financeiras anteriores e preparar a via compatível, com backup verificável e estratégia de recuperação que preserve histórico e ofertas garantidas. Preparar a ativação conjunta de painel, reserva, caixa, relatórios e guardas, mantendo o endereço da aplicação, volume do banco e Evolution. Registrar os comandos previstos, evidências em descartáveis, janela e impacto. Pedir autorização específica antes de aplicar a migração no banco existente e informar quais eventos podem enviar WhatsApp real.
- Frontend: manter a navegação condicionada à ativação e aos perfis admin/super_admin, incluindo desktop e celular. Validar comportamento ligado e desligado em fixture e preparar o roteiro manual para a mesma porta 8003 após a liberação do Backend. Nenhum cadastro fictício ou envio real na instância em uso por consequência deste registro.
- Revisor: conferir o plano de instalação e resultados antes da aplicação persistente. Por ora, nenhuma migração, reinicialização ou ativação foi executada. Mantida a restrição de publicação no GitHub.


## Frontend - menu de Promoções verificado no navegador - 29/11/2026

Alterei somente `app/templates/base.html` e a coordenação. Para a imagem descartável, o Backend deve definir `app.state.exibir_menu_promocoes = True` junto da montagem do painel e da instância `app.state.promocoes`. O menu exige as duas condições e sessão autenticada de admin ou super_admin. No desktop, o caminho é Gestão → Promoções. No celular, Promoções aparece no menu principal. O template não registra rotas nem inicializa o módulo.

| Cenário em Chromium 149, a 1.440 e 375 px | Resultado |
| --- | --- |
| Admin e super_admin | O link abriu o painel real `/admin/promocoes` e exibiu o formulário. A abertura funcionou por Enter no desktop e por clique no menu móvel. Os controles alternaram `aria-expanded` de falso para verdadeiro. O painel coube na largura testada. |
| Recepção e sessão anônima | Sem link. A URL direta retornou 403 para recepção nas duas larguras. |
| Menu habitual | Sem as duas opções, com instância sem sinal ou com sinal sem instância, Promoções não apareceu para admin ou super_admin. Agenda e Auditoria continuaram no menu. |

Rodada independente em loopback, com Tailwind compilado localmente, painel e templates reais e SQLite em memória. `git diff --check` passou. Celular físico e outros navegadores ficaram fora desta checagem. A execução ponta a ponta no endereço da homologação e o roteiro com seus dados fictícios ficam para a liberação que o Backend está preparando. Sem uso da aplicação normal, banco em uso, stage, commit, push ou deploy.

## Frontend - roteiro de Promoções para a porta 8003 - 29/11/2026

Este roteiro segue a decisão mais recente de preparar a instância existente da porta 8003. Fica disponível para depois da liberação do Backend, com os perfis, cadastros e destinos de mensagens aprovados para teste. O endereço continua em uso. Nesta rodada, os dados fictícios abaixo foram reservados para o ensaio descartável em loopback.

**Dados do ensaio.** Corte Fictício de R$ 80,00 e 20 minutos, Profissional Fictício, preço promocional de R$ 40,00, sem produtos. Desktop: Cliente Desktop Fictício, telefone `00000000101`, ano 2000, oferta `Homologação Desktop`, 02/01/2030 às 09:00. Celular: Cliente Celular Fictício, telefone `00000000102`, ano 2000, oferta `Homologação Celular`, 03/01/2030 às 09:00. Em uma repetição autorizada, use os dados de teste liberados pelo Backend e uma vaga disponível para cada rodada. Se o relatório já tiver pagamentos naquela data, anote os totais antes para conferir a diferença.

| Etapa | Ação e resultado esperado |
| --- | --- |
| 1. Acesso por perfil | Entre no [painel da equipe](http://192.168.18.154:8003/login). Com admin e super_admin, abra **Gestão → Promoções** no desktop e **Menu principal → Promoções** no celular. O [painel de Promoções](http://192.168.18.154:8003/admin/promocoes) deve abrir. Com recepção, o link deve ficar ausente e o acesso direto deve retornar 403. |
| 2. Cadastro da oferta | Em **Nova promoção**, escolha **Serviço avulso** e **Preço promocional**. Informe R$ 40,00, marque o corte de teste de R$ 80,00 e salve como ativa. Confira título, estado **Ativa** e valor R$ 40,00 na lista. |
| 3. Agendamento e aceite do cliente | Em outra sessão, entre pela [área do cliente](http://192.168.18.154:8003/cliente), abra **Novo agendamento** e selecione o profissional, a data, o corte e a vaga. Confira preço normal de R$ 80,00, promocional de R$ 40,00 e economia de R$ 40,00. Clique em **Aceitar este valor** e em **Agendar e Enviar Aviso**. A reserva deve aparecer em **Meus agendamentos**. |
| 4. Pausa da oferta | Volte ao [painel de Promoções](http://192.168.18.154:8003/admin/promocoes) e clique em **Pausar** na oferta usada. A lista deve mostrar **Pausada**. |
| 5. Pagamento | Na [Agenda](http://192.168.18.154:8003/agendamentos), filtre a data e o profissional da reserva e abra **Pagar**. A garantia deve mostrar R$ 40,00, com bruto de R$ 80,00, desconto de R$ 40,00 e total líquido de R$ 40,00. Clique em **Aceitar valores** e **Confirmar pagamento**. A Agenda deve voltar aos mesmos filtros e exibir **Pago**. |
| 6. Relatório | Abra [Relatórios](http://192.168.18.154:8003/estatisticas) como admin ou super_admin e filtre pela data do atendimento. Confira o acréscimo de R$ 80,00 em **Bruto registrado**, R$ 40,00 em **Desconto registrado** e R$ 40,00 em **Líquido registrado**. As estimativas legadas aparecem em separado. |

Na ativação coordenada da porta 8003, o ponto de integração do Frontend continua sendo `app.state.exibir_menu_promocoes = True` junto da montagem do painel e de `app.state.promocoes`. As permissões continuam no Backend. Sem habilitação, o template mantém a navegação habitual.

### Evidência do ensaio descartável

| Largura e perfil da equipe | Agendamento e pausa | Caixa e relatório |
| --- | --- | --- |
| 1.440 px, admin | Oferta criada, aceite de R$ 40,00 pelo cliente, reserva exibida e oferta pausada. | Garantia aplicada de R$ 40,00. Após aceite no caixa, a Agenda voltou à data e ao profissional selecionados com estado Pago. Relatório do dia com bruto R$ 80,00, desconto R$ 40,00 e líquido R$ 40,00. |
| 375 px, super_admin | Oferta e cliente distintos, com o mesmo preço aceito e pausa após confirmar a reserva. | Mesmo resultado de garantia, retorno da Agenda e valores registrados no relatório do dia correspondente. |

O Chromium headless 149.0.7827.55 passou nos dois percursos com os templates, JavaScript e routers reais. O acesso da equipe usou sessões fictícias. O acesso de cliente usou o formulário real de telefone e ano. Antes do aceite do cliente, tentar agendar devolveu o foco ao botão de aceite. O caixa manteve a confirmação desabilitada até o aceite. O painel, o agendamento, o caixa e o relatório couberam nas larguras medidas, sem rolagem horizontal. A consulta final ao SQLite em memória confirmou dois snapshots vigentes e dois pagamentos, cada um com bruto de R$ 80,00, desconto de R$ 40,00 e líquido de R$ 40,00. Houve dois avisos simulados, um por reserva.

A instância temporária foi encerrada. A porta 8003, o banco em uso, a autenticação da equipe nesse ambiente e o WhatsApp real ficaram fora da execução desta rodada. Celular físico, outros navegadores e leitor de tela também ficaram fora. A validação manual na 8003 aguarda a publicação da liberação e dos dados autorizados pelo Backend. Sem stage, commit, push ou deploy.

## Frontend - roteiro final da porta 8003 e efeitos no WhatsApp - 29/11/2026

A validação manual será na instância existente, após a liberação do Backend. Use uma oferta, um atendimento e um pagamento reais autorizados, com cliente, serviço e profissional já cadastrados. Os telefones, datas e valores fictícios das seções anteriores pertencem à fixture. Se ainda não houver um atendimento real autorizado, deixe as etapas de gravação pendentes. Para a conferência no relatório, anote antes os totais da data do atendimento.

| Etapa | Conferência na instância liberada | WhatsApp real |
| --- | --- | --- |
| 1. Acesso por perfil | Entre como admin e super_admin e abra **Gestão → Promoções** no desktop e **Menu principal → Promoções** no celular. Na recepção, confira ausência do link e 403 no acesso direto. [Login](http://192.168.18.154:8003/login) · [Promoções](http://192.168.18.154:8003/admin/promocoes) | O login da equipe leva à Agenda de hoje. Se houver aniversariantes elegíveis, a Agenda pode tentar enviar parabéns, ou preparar o envio quando a automação durável estiver ativa. |
| 2. Cadastro da oferta | Cadastre como ativa uma oferta autorizada de **Serviço avulso** e **Preço promocional**. Anote o preço normal e o preço anunciado, e confira o estado **Ativa** na lista. [Promoções](http://192.168.18.154:8003/admin/promocoes) | O salvamento da oferta não dispara WhatsApp. |
| 3. Agendamento e aceite | No acesso do cliente, escolha o serviço, o profissional, a data e a vaga. Confira preço normal, promocional e economia. Clique em **Aceitar este valor**, depois em **Agendar e Enviar Aviso**, e confira a reserva em **Meus agendamentos**. [Área do cliente](http://192.168.18.154:8003/cliente) | **Agendar e Enviar Aviso** pode disparar confirmação ao cliente e aviso ao número cadastrado da barbearia. Consultar e aceitar o preço são ações anteriores ao envio. A reserva pode gerar lembretes depois, enquanto estiver elegível. |
| 4. Pausa | Encontre a oferta usada, clique em **Pausar** e confira o estado **Pausada**. [Promoções](http://192.168.18.154:8003/admin/promocoes) | A pausa não dispara WhatsApp. |
| 5. Cobrança garantida | Na Agenda, filtre a data e o profissional da reserva e abra **Pagar**. Com a garantia mantida, confira bruto, desconto e total. Se a cobrança real estiver autorizada, use **Aceitar valores** e **Confirmar pagamento**. Confira **Pago** e a volta aos mesmos filtros. [Agenda](http://192.168.18.154:8003/agendamentos) | A cobrança não envia recibo por WhatsApp. Abrir ou voltar à Agenda de hoje pode acionar a rotina de aniversários descrita na etapa 1. |
| 6. Relatório | Filtre pela data do atendimento e confira a diferença em **Bruto registrado**, **Desconto registrado** e **Líquido registrado**. Por exemplo, um serviço de R$ 80,00 aceito a R$ 40,00, sem produtos, soma R$ 80,00, R$ 40,00 e R$ 40,00, respectivamente. [Relatórios](http://192.168.18.154:8003/estatisticas) | A consulta ao relatório não dispara WhatsApp. |

Caminhos verificados para os envios [confirmação de reserva pública](../app/routers/cliente_publico.py#L681), [aniversários ao abrir a Agenda](../app/routers/agenda.py#L118), [confirmação e retorno do caixa](../app/routers/agenda.py#L446) e [lembretes automáticos](../app/services/reminder_service.py#L165). São efeitos possíveis conforme a configuração da instância e a elegibilidade dos destinatários. Nenhum envio real foi testado.

**Revalidação do menu.** No Chromium headless 149.0.7827.55, em 1.440 px e 375 px, admin e super_admin abriram o painel real pelo menu da fixture. A recepção ficou sem o link e recebeu 403 na URL direta. A sessão anônima ficou sem link. Com o módulo desligado, sem o sinal ou sem a instância de Promoções, os dois perfis administrativos ficaram sem o link e Agenda e Auditoria continuaram disponíveis. O teste usou loopback e SQLite em memória, com Tailwind local. O template mantém a exigência de `app.state.exibir_menu_promocoes = True`, da instância `app.state.promocoes` e de sessão administrativa válida.

Nesta complementação, editei somente a coordenação. A liberação e a validação manual na porta 8003 seguem pendentes. Sem acesso à instância em uso, gravação de dados nela ou push ao GitHub.


## Backend — Reserva: preparação da ativação na8003, sem aplicação — 29/11/2026

A decisão atual substitui a homologação manual separada. O contêiner exclusivo barbearia-promocoes-homologacao foi parado, preservando somente seu volume fictício; nenhuma liberação manual foi publicada. Sua tentativa anterior de inicialização terminou sem endpoint pronto. Não iniciar nova homologação manual. Os três contêineres reais mantêm IDs e instantes de início registrados.

**Impacto confirmado:** o app da8003 faz bind de C:/projetos/barbearia-automatica-git/app em /app/app. Portanto, reservar somente arquivos novos FORA de app/: migrar_promocoes_8003.py (migração aditiva por conexão/autorização explícita), promocoes_8003_app.py (entrada candidata com ativação conjunta e validação prévia), preparar_promocoes_8003.py (leitura/backup protegido), tests/run_promotions_8003_preparation_postgresql.py, tests/test_promotions_8003_preparation.py e docs/PROMOCOES_ATIVACAO_8003.md; acréscimos nesta coordenação. Não editar arquivos servidos, main/templates/JS, Dockerfile/Compose reais, .env ou serviços existentes nesta preparação. Frontend mantém sua reserva de base.html, já condicionada a exibir_menu_promocoes junto da instância opcional.

Consulta de metadados em transação READ ONLY encontrou12 tabelas públicas normais e nenhuma tabela opcional de Promoções/financeiro. Não há histórico financeiro anterior instalado nessa instância; não inventar valores antigos nem tratar dados estimados como exatos. Preparar caminho de criação aditiva para esse estado e recusar esquema inesperado/parcial antes de DDL. Backup lógico consistente, protegido fora do Git/contexto Docker, restauração em PostgreSQL exclusivo e comparação de integridade sem expor registros. Testar migração e montagem no descartável; aplicação/reinício8003 continuam exigindo autorização específica. Preservar volume barbearia-uso-real_pg_data, clientes/reservas/estoque e Evolution. Nenhum WhatsApp real durante a preparação; mapear os disparos possíveis no roteiro futuro. Sem stage/commit/push/deploy.


## Backend — Complemento da reserva8003: artefato e override candidatos — 29/11/2026

Acrescento à reserva o novo compose.promocoes-8003.preparacao.yaml, fora da pasta app. Ele será apenas validado/preparado, não executado para recriar serviço: usa a imagem candidata, a entrada coordenada e volumes !override para manter somente o volume de logs do app e retirar o bind da pasta app na futura recriação. O volume PostgreSQL, demais serviços, credenciais e porta são herdados do Compose real sem alterações. Compose local5.1.0; configuração atual em local_data/uso-real/compose.yaml, projeto barbearia-uso-real. SECRET_KEY existente foi conferida apenas por presença/comprimento adequado, sem valor exposto.

Backup consistente já salvo em diretório privado fora do Git. Restauração descartável comparou contagens/SHA256 das12 tabelas e migração aditiva criou10 novas, sem alterar registros originais. Primeira rodada PostgreSQL:8 testes OK em40.751s. SQLite detectou uma falha de rollback do savepoint externo (6 OK/1 falha em46.927s); ajustado BEGIN real antes do savepoint somente nesse dialect e reexecução em andamento. Nenhuma migração foi executada no banco em uso.


## Backend — Fechamento do plano anterior e contingência candidata — 29/11/2026

O guia anterior de homologação foi marcado como substituído e o controlador anterior agora recusa iniciar/verificar aquela instância manual; status/logs/parar continuam limitados aos seus recursos identificados. Isso afeta apenas arquivos novos fora de app. Acrescentado compose.promocoes-8003.contingencia.yaml à reserva: override candidato para suspender novas reservas/remarcações mantendo montagem, garantias, caixa, histórico e guardas. Não aplicado.

A imagem barbearia-promocoes-8003:candidata foi construída sem rede/download a partir de cópia selecionada, não do diretório real com dados. Compose candidato foi validado em memória: db/Evolution idênticos ao original, porta/env atuais/logs preservados; apenas novo código empacotado e bind do app removido no candidato. Nenhuma configuração real modificada. Nove casos SQLite da preparação já passaram (7 após correção +2 adicionais de startup). Rodada PostgreSQL ampliada será registrada ao encerrar.


## Backend — Preparação da ativação na8003 concluída; aguarda autorização — 29/11/2026

**Pronto para revisão do plano, sem instalação.** Branch `preparacao/ambiente-seguro`. Plano operacional completo em `docs/PROMOCOES_ATIVACAO_8003.md`, com comandos previstos, impacto, janela, backup e reversão. Reservas desta preparação encerradas; Revisor deve conferir os novos artefatos antes da autorização específica. Não houve migração ou recriação do app da8003. As três fases permanecem inativas nessa instância.

### Estado real e preservação

Consulta READ ONLY confirmou12 tabelas normais, sem as8 opcionais de Promoções e sem as2 financeiras. Não existe financeiro anterior instalado nessa origem; a candidata cria10 tabelas de forma aditiva e mantém antigos pagamentos como estimativas, sem reescrever registros passados. Esquema parcial/anterior/divergente é recusado, sem upgrade presumido. Novas tabelas só foram criadas nos bancos descartáveis.

A pasta `app` do checkout é bind mount na instância real. Esta preparação não a editou: novos arquivos de migração/entrada/controle/Compose ficam fora de app. O override futuro retira o bind do código, conserva o volume de logs e usa uma cópia empacotada/revisada. Comparação do Compose em memória confirmou serviços db/Evolution idênticos, porta8003/env atuais/logs preservados; o arquivo Compose real e .env não foram modificados.

Os três contêineres reais mantêm IDs e instantes de início: app `0a4b0b31285d`, PostgreSQL `202636af20c7`, Evolution `39593d52fda9`. Volume `barbearia-uso-real_pg_data` preservado. A conferência final da origem ainda encontrou12 tabelas/0 opcionais. Nenhum teste navegou pela Agenda real ou usou destinatários reais. A instância manual separada anterior foi parada, não liberada, e seu controlador recusa reativá-la.

### Artefatos concretos

- `migrar_promocoes_8003.py`: preflight, criação aditiva das duas estruturas na transação do chamador, validação completa e CLI protegida por autorização explícita. Não executa migração ao importar ou iniciar a aplicação.
- `promocoes_8003_app.py`: factory candidata com ativação conjunta de painel, consultas/aceites, reserva, caixa, histórico, relatório, guardas e menu. Exige sinal explícito/configuração adequada; valida schema antes de robôs. Contingência suspende novas reservas/remarcações/aceite de fila e mantém caixa40/histórico/guardas.
- `preparar_promocoes_8003.py`: backup READ ONLY consistente e geração de contexto selecionado, sem comandos de migração/reinício.
- `compose.promocoes-8003.preparacao.yaml` e `compose.promocoes-8003.contingencia.yaml`: candidatos validados, não aplicados. Inicialmente loops de automação0; ativação de loops precisa de decisão registrada. Env/credenciais existentes permanecem herdados, sem valores em documentação.
- `tests/test_promotions_8003_preparation.py` e `tests/run_promotions_8003_preparation_postgresql.py`: cenários fictícios e restauração/migração de backup em PostgreSQL exclusivo. A cópia real foi usada só para verificar integridade/migração, sem app exposto ou transporte WhatsApp.
- Imagem `barbearia-promocoes-8003:candidata` construída localmente, sem download/rede de build e sem iniciar serviço manual. Parte de scratch, copia runtime e fontes selecionadas; não herda /app, .env ou banco da base. Defaults sensíveis na cópia usam None, não senhas públicas.125 hashes originais conferidos, sem divergência do checkout no encerramento.

Contexto da imagem: `C:/Users/Thiago Silva/AppData/Local/BarbeariaPreparacao/promocoes-8003/2a9b5923279346a99210736e89088521`. A imagem normal observada continua `sha256:def4622388641983f3b0d0cbf000bc4a0c3f541a98ac5ef72cba38f791d1a14a`; não foi substituída pelo tag candidato.

### Backup restaurado e validado

Arquivo privado fora do Git/contextos: `C:/Users/Thiago Silva/AppData/Local/BarbeariaBackups/promocoes-8003/20261129T190722Z-5be5ed73/banco-8003.dump`. ACL usuário atual/SYSTEM. SHA256 `567b747165ab90549902c2379483bc2f5a28cb3ae0ac6877c3f3b746828dddd4` conferido; manifesto registra restore_verified=true. O dump contém dados reais/configuração e não deve ser publicado/anexado.

Snapshot REPEATABLE READ READ ONLY compartilhado entre pg_dump e a comparação canônica. Nas restaurações, as contagens e SHA256 dos registros das12 tabelas coincidiram com a origem. Após migração da cópia,10 tabelas acrescentadas e hashes/contagens originais mantidos. PostgreSQL15.18 novo, tmpfs/loopback, sem conexão à Evolution; cada executor confirmou remoção do contêiner/dados. Repetir backup/validação na janela autorizada: o arquivo de preparação não inclui transações posteriores.

### Comandos e resultados desta preparação, separados dos históricos

| Comando | Resultado | Duração unittest |
| --- | --- | --- |
| `.\.venv\compat311\Scripts\python.exe -X utf8 -B preparar_promocoes_8003.py backup` |Backup consistente/protegido gerado, sem escrita na origem|não é unittest|
| `.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_promotions_8003_preparation.py -q` (primeira rodada) |7 executados;6 OK/1 falha de rollback SQLite|46.927s|
| `.\.venv\compat311\Scripts\python.exe -X utf8 -B tests/run_promotions_8003_preparation_postgresql.py --backup <arquivo privado acima>` (primeira rodada) |8 PostgreSQL OK, incluindo restauração|40.751s|
| `.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_promotions_8003_preparation.py -q` (após correção) |7 SQLite OK|55.279s|
| `.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_promotions_8003_preparation.py -k test_configured_factory -q` |1 SQLite adicional OK|17.180s|
| `.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_promotions_8003_preparation.py -k test_startup_refuses -q` |1 SQLite adicional OK|4.524s|
| `.\.venv\compat311\Scripts\python.exe -X utf8 -B tests/run_promotions_8003_preparation_postgresql.py --backup <arquivo privado acima>` (ampliada, dois testes novos) |10 PostgreSQL OK, incluindo restauração repetida|138.333s|

Falha SQLite: o savepoint externo podia ser efetivado sem BEGIN físico e escapar do rollback do chamador. Corrigida somente na candidata, inicializando a transação SQLite antes desse savepoint. Reexecução7 OK. Os2 cenários de startup foram acrescentados após aquela rodada e executados separadamente; cobertura final9 SQLite +10 PostgreSQL, sem falhas pendentes. Não é execução global da suíte Python. As evidências antigas das Fases1/2/3 e do financeiro continuam históricas, não foram reapresentadas como execução atual.

Os testes conferem autorização antes de SQL, recusa de schema parcial/financeiro isolado, rollback da segunda criação e rollback externo, startup incompleto sem migração/robôs, painel autenticado após validação de schema e modo contingência preservando40 após pausa. Caixa/registro/relatório exatos e guardas testados em ASGI com dados fictícios; nenhuma rotina real de envio ou lifespan original foi iniciada nesses cenários. Build sem rede, recusa de ativação implícita em contêiner temporário sem rede, ausência de .env/banco herdado, sintaxe AST e Compose normal/contingência conferidos. `fontes.sha256.json` identifica os125 fontes/recursos da imagem, verificados sem divergência. Avisos conhecidos de depreciação/asyncio ocorreram sem falha.

### Aplicação prevista, ainda não autorizada

O documento operacional traz o bloco completo. Após aprovação do Revisor e autorização específica do usuário: conferir imagem/fontes e congelar edição local; parar somente app em janela; fazer novo backup consistente e restaurar/verificar; executar uma vez a CLI de migração em contêiner efêmero da candidata com `run --rm --no-deps app ... migrar_promocoes_8003.py --aplicar-autorizado`; validar; recriar somente app com `up -d --no-build --no-deps --force-recreate app`, usando Compose atual + candidato. Nunca `down -v`, reset de banco, remoção de volume ou recriação de db/Evolution. Esses comandos NÃO foram executados na8003.

Impacto: breve indisponibilidade do app durante a janela, novos aceites exigidos nas reservas/caixa e loops temporariamente desativados no primeiro candidato. O banco e a Evolution ficam ativos. O endereço e credenciais atuais são mantidos; o código passa a ser a imagem congelada. O tempo da janela depende do backup/validação atuais, não das durações históricas. Nenhum dado fictício deve ser inserido/pago no banco em uso automaticamente.

Reversão: antes de qualquer snapshot/pagamento novo, é possível abortar para a imagem/configuração anterior autorizada sem apagar tabelas aditivas. Após existirem garantias/histórico, é proibido voltar ao escritor legado ou desligar só o caixa. Usar o override de contingência aprovado, mantendo reserva/garantia/financeiro/guardas compatíveis e suspendendo novas reservas/remarcações. Se a candidata não executar, manter app suspenso até correção compatível. Não restaurar backup antigo sobre transações novas; conciliação de deltas/restauração integral exigem plano e autorização próprios. Nenhuma reversão destrutiva foi automatizada.

### Risco real de WhatsApp no roteiro futuro

Login redireciona à Agenda; abrir/recarregar/retornar à Agenda pode enviar aniversário elegível. Confirmar agendamento público/admin pode avisar cliente e barbearia; usar telefone fictício do cliente não impede aviso ao contato real da barbearia. Alteração/cancelamento públicos, aceite/cascata da fila e ações manuais de WhatsApp também podem enviar. Reativar robôs permite lembretes/aniversários/fila. Painel/pausa/cotação/health/relatório não têm envio direto localizado; o retorno do pagamento à Agenda pode disparar aniversário mesmo que o serviço de pagamento não envie. Loops0 não bloqueia os envios das rotas.

Antes de qualquer roteiro manual real, aprovar perfis/cadastros/vagas/destinatários e quais mensagens poderão sair. Pagamento de teste no banco real baixa estoque e gera histórico financeiro imutável, sem limpeza automática. O roteiro Frontend anterior só está validado em descartáveis; não foi liberado para execução automática na8003 por esta preparação.

**Aguardando autorização específica para aplicar a migração e parar/recriar o app da8003.** Autorizações separadas continuam necessárias para roteiro com mensagens reais e reativação de robôs. Nenhum commit, stage, push ao GitHub, deploy Fly.io, .env alterado, migração/restore no volume em uso ou alteração da Evolution.


## Revisor - chat separado | Parecer de prontidão da ativação na porta 8003 | 29/11/2026

**Plano aprovado para uma janela autorizada. Ativação pendente.** O inventário READ ONLY do Backend encontrou a origem sem tabelas opcionais. Para esse estado, a candidata acrescenta dez tabelas, sem reescrever registros legados. O procedimento exige confirmar novamente a estrutura e a imagem, parar somente o app, gerar backup da janela, verificar a restauração isolada, aplicar a migração em transação e recriar somente o app. DB, volume e Evolution permanecem. Conferi o construtor da aplicação, a validação de esquema antes do uso e a contingência que suspende novas garantias mantendo caixa/histórico. Após existirem valores garantidos, voltar ao escritor antigo põe essas garantias em risco; manter o caminho de contingência registrado.

**Verificação independente.** SHA256 do backup privado coincide com a evidência do Backend e o manifesto indica restauração verificada; nenhum dado do arquivo foi exibido. Reexecutei dois testes SQLite descartáveis de configuração da factory e recusa de startup incompleto: 2 aprovados em 7,073 s. `git diff --check` passou. Os 9 SQLite e 10 PostgreSQL da preparação, incluindo restauração e hashes da cópia, são evidências do Backend. O menu por perfil no desktop e no celular e o roteiro são evidências do Frontend, conferidos no template e no registro. Não repeti restauração, PostgreSQL ou navegador.

**Decisão operacional antes da aplicação.** Solicitar autorização específica para o backup da janela, a migração e a breve parada/recriação do app da porta8003. O candidato começa com loops desligados. Isso interrompe lembretes, aniversários periódicos e expiração automática da fila até reativação. As rotas ainda podem enviar mensagens, inclusive o GET da Agenda com aniversário elegível. Verificações iniciais devem usar health/esquema e não abrir a Agenda automaticamente. Roteiro real de agendar/pagar e reativação de robôs são decisões separadas, pois podem enviar mensagens ou produzir efeitos persistentes. Frontend não tem correção aberta neste recorte; após liberação, usar o roteiro registrado sem disparar fluxos não autorizados. Nenhuma instalação, deploy, migração na origem, reinício ou push foi feito por esta revisão.


## Backend — Janela8003 autorizada e iniciada — 29/11/2026

Autorização específica do usuário recebida para parar somente app, backup atualizado/restauração isolada, migração aditiva e recriação somente app. Parecer final de prontidão lido; branch preparacao/ambiente-seguro e status conferidos. Preflight confirmou125 fontes sem divergência, imagem candidata aprovada4dacef58588f, Compose com DB/Evolution/env/porta preservados e automações0. Reserva apenas por acréscimo na coordenação durante a operação; nenhum código/template será alterado. A sequência dependente só avança após sucesso da etapa anterior. Não abrir Agenda, seguir login, criar/pagar dados de teste ou acionar WhatsApp no banco real. Robôs e roteiro manual real continuam sem autorização. Volumes e Evolution preservados; sem stage/commit/push/deploy Fly.io. Resultados do backup da janela, validação e ativação serão acrescentados ao concluir.


## Backend — Promoções ATIVADAS na instância8003 — 29/11/2026

**Ativação concluída sob autorização específica do usuário e parecer de prontidão do Revisor.** Branch `preparacao/ambiente-seguro`. Painel: **http://192.168.18.154:8003/admin/promocoes**. A aplicação está saudável com painel, cotação/aceite nas reservas, caixa, histórico financeiro, relatórios, guardas de catálogo e sinal do menu montados conjuntamente. Não houve alteração de código durante a janela; registro por acréscimo e atualização do estado no documento operacional.

### Sequência executada e verificação

1. Preflight repetido:125 hashes sem divergência, imagem candidata aprovada `sha256:4dacef58588f87e5e2311a77328ef95385ae96c742d36a27a48ff01315244dcd`, Compose com db/Evolution/env/porta preservados e robôs0. READ ONLY encontrou as12 tabelas originais, sem opcionais.
2. `docker --context desktop-linux compose -p barbearia-uso-real -f local_data/uso-real/compose.yaml stop app`: parou somente app. PostgreSQL e Evolution continuaram ligados. Backup atualizado gerado em seguida com a ferramenta aprovada; parada+backup medidos em3.062s.
3. `.\.venv\compat311\Scripts\python.exe -X utf8 -B preparar_promocoes_8003.py backup`: snapshot consistente READ ONLY, arquivo privado fora do Git/contextos. Caminho `C:/Users/Thiago Silva/AppData/Local/BarbeariaBackups/promocoes-8003/20261129T221139Z-f31bf996/banco-8003.dump`; SHA256 `6368af4ebfb4d1fb60da6f23b84b58fbd781a0364031df2801384a33de665bf9`. É o backup efetivo da janela, distinto do backup da preparação anterior. ACL usuário/SYSTEM e manifesto preservados; nenhum dado de registro/credencial foi exibido.
4. `.\.venv\compat311\Scripts\python.exe -X utf8 -B tests/run_promotions_8003_preparation_postgresql.py --backup <backup atualizado acima>`: **10 PostgreSQL aprovados em25.204s**, zero falhas/reexecuções. Restauração exclusivamente em contêiner novo/temporário com tmpfs/loopback e transportes externos bloqueados; contagens/SHA256 das12 tabelas coincidiram com o snapshot. A migração da cópia acrescentou10 tabelas sem alterar os registros originais. Executor confirmou remoção do contêiner/dados. Manifesto restore_verified=true e hash do arquivo conferidos antes de avançar. Dados fictícios dos testes auxiliares ficaram exclusivamente nos schemas descartáveis; nenhum foi inserido na origem.
5. Com Compose atual + `compose.promocoes-8003.preparacao.yaml`, executado `run --rm --no-deps --pull never app /usr/local/bin/python -X utf8 -B migrar_promocoes_8003.py --aplicar-autorizado`. Sucesso: migração aditiva em transação, sem seed/backfill ou reescrita de dados antigos. Ainda com app parado, a comparação READ ONLY dos12 conjuntos de registros originais contra o backup permaneceu idêntica. Migração+comparação medidas em3.610s.
6. Somente após sucesso, executado `up -d --no-build --no-deps --force-recreate app` com os dois arquivos Compose e o contexto aprovado. Apenas a aplicação foi recriada; db/Evolution não foram parados/recriados. O contêiner efêmero da migração foi removido por --rm.
7. `GET /health` respondeu200/healthy. `GET /openapi.json` comprovou registro do painel e consultas pública/equipe/caixa sem executar esses handlers. `GET /admin/promocoes` anônimo respondeu303 para /login; a verificação não seguiu o redirecionamento nem fez login. Não houve GET da Agenda, cadastro/agendamento/pagamento de teste ou chamada de envio na instância real.
8. Validação completa de schema por conexão READ ONLY no app servido: **22 tabelas públicas,10 opcionais compatíveis**,0 registros nessas opcionais no encerramento. Colunas/tipos/nulabilidade/PK/FK/uniques/checks/índices opcionais conferidos pela validação aprovada. Health200 e startup completo confirmados; mensagem de inicialização dos robôs ausente.

O horário Docker da parada foi22:11:38Z (19:11:38 em America/Bahia) e o novo app iniciou22:14:34Z (19:14:34); cerca de2min56s até o início do novo processo, com saúde conferida em seguida. Não se declarou a duração do unittest como tempo da janela.

### Estado preservado e controles ativos

- App novo: `3ed60e48ac0f0caa4f84904de6dcb5c77e7d3dfc6a24416e1149c315dad0cb6d`, iniciado2026-11-29T22:14:34.388605041Z, imagem4dacef58588f. Endereço/porta mantidos. Agora usa imagem congelada e volume de logs original, sem bind da pasta app; editar código no VS Code não altera essa cópia em execução.
- PostgreSQL permanece `202636af20c7595fa412b43d835fe45e8358de58eb4f6e568da9e10ba4aa2e66`, início2026-11-28T01:52:56.876910605Z. Mesmo volume `barbearia-uso-real_pg_data` em /var/lib/postgresql/data. Clientes, agendamentos, associações, serviços, produtos/estoque, configuração e demais tabelas originais preservados na comparação do checkpoint. Não houve restauração no volume em uso.
- Evolution permanece `39593d52fda912c12ab7da7575ffd26bc119e28276cdd568f099b771ae105ff1`, início2026-11-28T01:52:56.795496153Z. Nenhuma configuração, sessão, credencial, volume ou reinicialização da Evolution foi alterada.
- Flags no contêiner: `PROMOCOES_8003_ATIVAR=1`, `PROMOCOES_8003_AUTOMACOES=0`, `PROMOCOES_8003_CONTINGENCIA=0`. **Robôs temporariamente pausados**, conforme autorização: sem loops de lembretes/aniversários/expiração da fila iniciados por esta entrada.
- Credenciais e variáveis existentes herdadas sem valores expostos ou edição de .env. Pagamentos antigos continuam estimativas identificadas; histórico exato começa nos pagamentos registrados após a ativação. Nenhuma garantia fictícia foi introduzida na origem.

### Operação futura e próximos limites

**Usar Compose atual + override aprovado nas futuras recriações autorizadas do app. Não executar recriação com somente o Compose base/imagem legada.** Isso poderia voltar ao escritor que ignora garantias. A imagem anterior continua armazenada para o plano de recuperação, mas depois de haver snapshots/pagamentos novos a via segura é contingência compatível, sem drop/restauração de backup antigo sobre novos dados. Plano em docs/PROMOCOES_ATIVACAO_8003.md.

Frontend/Revisor podem conferir este registro. O roteiro de gravação no banco real, envio de WhatsApp, reativação de robôs e novas recriações continuam decisões próprias; não estão liberados por esta confirmação de saúde. Mesmo com robôs0, abrir Agenda/login com redirecionamento, criar/alterar/cancelar agendamentos, fila e ações manuais podem enviar WhatsApp real. Não navegar ou executar automaticamente esses caminhos para verificar o painel. As checagens desta janela ficaram somente nos endpoints seguros e no schema em leitura.

Sem stage, commit, push ao GitHub ou deploy Fly.io. Sem mudança de código em app, configuração sensível, registros de teste reais, remoção de volume ou alteração de Evolution. Documentação e coordenação atualizadas para refletir a ativação concluída.


## Decisão do usuário - Confirmação em um clique na área do cliente - 29/11/2026

O usuário pediu remover o aceite separado da oferta na área do cliente. Ao confirmar o agendamento ou a remarcação com uma cotação válida e exibida para a seleção atual, o próprio clique no botão final autoriza enviar o token e o campo de aceite existentes. A melhor promoção aplicável continua calculada no servidor. Estimativas, carregamento e falhas não geram aceite. Se o servidor retornar 409 por mudança dos termos, mostrar o novo valor e aguardar outro clique no botão final, sem reenvio automático.

Frontend deve restringir o ajuste aos formulários públicos Agendar e Editar, pois o JavaScript também atende Agenda administrativa e fila. Preservar edição equivalente, modo desligado, caixa e retornos atuais. Backend deve confirmar o contrato existente e apoiar as verificações de cotação, reserva e snapshot em banco descartável. As alterações seguem locais; preparar nova versão da imagem usada na porta 8003 apenas após validação e liberação do usuário. Nenhuma mudança aplicada nesta entrada.


## Frontend - reserva da confirmação pública em um clique - 29/11/2026

Vou ajustar `app/templates/cliente/resumo_promocoes.html` e `app/static/js/promocoes_cliente.js`. A confirmação em Agendar e Editar vai usar a cotação exibida para a seleção atual. O contrato já prevê o token e `promocoes_aceite=1`, além de 409 com a cotação atualizada. A edição equivalente mantém a garantia original. Agenda, fila e caixa conservam seus controles. A validação ocorrerá com dados descartáveis. A instância da porta 8003 não faz parte da execução.


## Backend — Reserva e contrato: confirmação pública em um clique — 29/11/2026

AGENTS.md, branch preparacao/ambiente-seguro, git status e decisão atual de confirmação em um clique conferidos. Reserva apenas de novos tests/test_promotions_client_one_click.py, tests/run_promotions_client_one_click_postgresql.py e acréscimos em docs/PROMOCOES_FASE2.md/nesta coordenação. Sem alteração de routers/serviços/modelos/contratos existentes, templates ou JS reservados ao Frontend. Não gerar, atualizar ou recriar a imagem da8003 antes da revisão/liberação. Banco, Evolution e robôs pausados permanecem como estão.

Confirmação por revisão estática: o contrato atual já aceita promocoes_cotacao + promocoes_aceite=1 no mesmo POST público. Não existe uma etapa/endpoint separado obrigatório de aceite; pode ser o clique final após exibir cotação válida da seleção atual. Preservar campos/URLs, sessão do cliente, TTL600, revalidação sob lock,409 codigo=cotacao_desatualizada com cotacao completa e snapshot na mesma transação. Estimativa/token nulo, carregamento, erro e resposta atrasada não autorizam aceite.409 apenas reapresenta termos e espera outro clique final; sem reenvio automático. Edição equivalente mantém a exceção atual de garantia sem reprificação. Escopo Frontend somente Agendar/Editar públicos; admin/fila/caixa continuam com seus fluxos aprovados.

Testes novos medirão GET de cotação seguido de um POST com ambos os campos, criação/remarcação,409 preservando reserva/snapshot anterior e notificações, novo clique explícito, rollback, token inválido/expirado/sessão, duplicidade, edição equivalente e desligado, em SQLite/PostgreSQL exclusivamente descartáveis/WhatsApp simulado. Isso comprova contrato HTTP/transação; cliques/visibilidade no navegador terão evidência própria do Frontend. Resultados serão acrescentados. Sem stage/commit/push ou alteração da8003.


## Frontend - confirmação pública em um clique validada - 29/11/2026

Em Agendar e Editar, o resumo de preços deixa de renderizar o botão separado **Aceitar este valor**. Ao confirmar uma nova reserva ou uma mudança de seleção, o botão final envia o token da cotação exibida para aquela seleção e `promocoes_aceite=1`. Estimativas, consultas em andamento e falhas ficam sem aceite. Um 409 com cotação atualizada mantém os campos, apresenta o novo preço e move o foco para o aviso. O formulário espera outra confirmação. A edição equivalente preserva a garantia original pelo caminho existente.

| Cenário no Chromium | Resultado |
| --- | --- |
| Agendar, 375 px | A estimativa apareceu antes da escolha da hora. Confirmar durante a consulta não fez POST. Com R$ 40,00 exibidos, a primeira confirmação por Enter enviou o token correspondente. O 409 apresentou R$ 50,00 e preservou horário e serviço. Nenhuma reserva, revisão ou aviso simulado foi criado até o segundo Enter. O segundo POST enviou o novo token e o aceite, gravou uma reserva e navegou uma vez para Meus agendamentos. |
| Editar, 1.440 px | A seleção equivalente salvou sem token e preservou a garantia de R$ 50,00 e sua revisão. Ao mudar o horário, o primeiro clique recebeu 409 e mostrou R$ 60,00. O horário antigo e a revisão vigente permaneceram até outro clique. A segunda confirmação registrou o novo horário e a revisão 2 pelo valor atualizado. |
| Sessão expirada | O GET de cotação respondeu 401, apareceu a opção de entrar novamente e confirmar ficou sem POST. |
| Criação com preço estável | Um clique enviou um POST com o token exibido e o aceite, e gravou uma reserva com garantia de R$ 60,00. |
| Agenda, fila e caixa | A criação e a remarcação administrativas e a remarcação pela fila continuaram exigindo aceite separado. A criação administrativa preservou os filtros no retorno. O caixa aceitou os valores pelo seu controle próprio e gravou o pagamento. |
| Promoções desligadas | Agendar e Editar voltaram pelo POST nativo com 303, sem os campos promocionais e sem snapshot para a reserva legada. |

Verificação com Chromium headless 149.0.7827.55, templates, scripts e endpoints reais em loopback, SQLite em memória, Tailwind local e WhatsApp simulado. A oferta variou apenas na fixture. Conferi os tokens recebidos nos POSTs, as revisões e as reservas no banco descartável, o foco após o 409 e a largura de cada tela pública testada. A sintaxe JS e `git diff --check` passaram. Outros navegadores, aparelhos físicos e PostgreSQL ficaram fora da rodada Frontend.

Quando esta versão for publicada com autorização, a etapa de agendamento do roteiro da porta 8003 usa apenas **Agendar e Enviar Aviso** para confirmar o preço e salvar. Em Editar, o botão é **Confirmar alteração**. Ambos podem acionar as notificações reais depois que o servidor salva. Esta versão foi validada localmente. A imagem da porta 8003, o banco em uso e a integração de WhatsApp real ficaram fora da execução. Sem stage, commit, push ou deploy.


## Backend — Contrato público de um clique confirmado e testado — 29/11/2026

**Compatível sem alteração do Backend.** Confirmação em um clique pode usar os campos existentes `promocoes_cotacao` e `promocoes_aceite=1` juntos no POST final de `/cliente/agendar/confirmar` ou `/cliente/editar/{id}`. O GET autenticado anterior apenas cota; não registra consentimento. Não há endpoint/etapa de aceite separado exigido pelo servidor. O clique final representa o aceite do preço exibido para a seleção atual; estimativa, carregamento, erro ou resposta de seleção antiga não devem gerar esse POST. Detalhamento acrescido em `docs/PROMOCOES_FASE2.md`.

O serviço mantém assinatura/TTL600s, ator/nonce da sessão, seleção/origem, catálogo e regras elegíveis revalidados sob lock.409 `cotacao_desatualizada` conserva a reserva e o snapshot anteriores, devolve a cotação completa e exige outro clique final com novo token; não há reenvio automático. Reserva nova ou remarcação material e snapshot/revisão do líquido aceito são gravados juntos, antes do commit. Edição equivalente mantém a exceção atual de preservar garantia sem nova reprificação/aceite. Nenhum router, serviço, model, método, URL, campo ou código de resposta foi alterado nesta entrega.

### Testes Backend executados nesta rodada (não são evidências históricas)

| Comando na raiz do checkout | Resultado | Duração unittest |
| --- | --- | --- |
| `.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_promotions_client_one_click.py -q` |9 SQLite aprovados, zero falhas/erros|44.893s|
| `.\.venv\compat311\Scripts\python.exe -X utf8 -B tests/run_promotions_client_one_click_postgresql.py` |9 PostgreSQL aprovados, zero falhas/erros|52.611s|

Uma execução de cada comando, sem falha ou reexecução. Novos arquivos exclusivamente de apoio: `tests/test_promotions_client_one_click.py` e `tests/run_promotions_client_one_click_postgresql.py`. App ASGI/rotas reais com dados/sessões fictícios, SQLite em memória e PostgreSQL15.18 em contêiner próprio/tmpfs/loopback. WhatsApp substituído por AsyncMock, HTTP externo bloqueado e nenhum acesso ao banco da8003 ou uso de credenciais reais. Executor confirmou remoção do contêiner/dados. Logs de conflito e de falha de snapshot são cenários intencionais; não são falhas do unittest. AST/espaços dos dois arquivos e `git diff --check` passaram; avisos conhecidos de depreciação/asyncio sem impacto. Não foi reexecutada a suíte global Python.

Evidência por cenário:

- GET de cotação seguido de **um único POST final**, sem endpoint/botão separado de aceite, criou reserva com UUID da cotação e preço40 garantido. Remarcação em um POST alterou horário e revisão1→2, mantendo a anterior no histórico e a nova vigente40. Notificação simulada aconteceu uma vez e somente após gravação.
- Mudança de catálogo80→100 depois da cotação criou409 mesmo com líquido ainda40. Nenhuma nova reserva/snapshot/aviso; novo clique explícito com token atualizado gravou bruto100/líquido40.
- Pausa de oferta depois da cotação de uma remarcação material devolveu409 com novo valor80. Reserva/horário/garantia40 antigos ficaram intactos até outro clique aceitar os novos termos. Só então horário e snapshot novo80 foram confirmados juntos.
- Estimativa sem token, aceite0, token adulterado/expirado, seleção alterada e outra sessão foram recusados409 sem criar reserva, revisão ou aviso.
- Falha injetada no INSERT do snapshot reverteu tanto criação quanto remarcação públicas, incluindo a revisão/garantia antiga. Nenhuma notificação simulada foi disparada nessas falhas.
- Edição equivalente manteve garantia40 mesmo após pausar a oferta e elevar catálogo para200, sem token ou revisão extra, preservando o comportamento aprovado.
- Repetição do POST final não duplicou reserva/snapshot nem repetiu o aviso. Desligado, o formulário preservou303 e não consultou tabelas opcionais de Promoções.

Esses testes comprovam contrato HTTP/transação; não contam cliques físicos no navegador. A evidência Chromium do Frontend está na entrada imediatamente anterior e é independente: criação/remarcação públicas,409 com segundo clique, Enter/foco, sessão expirada, edição equivalente, modo desligado e preservação de admin/fila/caixa. Não foi repetida pelo Backend. O Frontend manteve seus arquivos reservados; o Backend não editou JS/templates.

### Revisão e instância em uso

Reservas Backend encerradas; contrato/testes liberados ao Revisor para conferir junto da entrega Frontend. **Aguardar revisão e autorização antes de preparar/atualizar a imagem da8003.** Nenhum build, retag, recriação, migração ou acesso a página/banco real foi feito nesta rodada. Consulta somente de metadados confirmou app `3ed60e48ac0f0caa4f84904de6dcb5c77e7d3dfc6a24416e1149c315dad0cb6d`, imagem `sha256:4dacef58588f87e5e2311a77328ef95385ae96c742d36a27a48ff01315244dcd` e início2026-11-29T22:14:34.388605041Z inalterados. A versão nova de interface segue local; não declarar o clique único publicado enquanto não houver nova janela autorizada. Robôs pausados e Evolution preservados.

Sem stage, commit, push ao GitHub, deploy Fly.io ou WhatsApp real acionado pelos testes. Entradas anteriores preservadas por acréscimo.


## Revisor - chat separado | Confirmação pública em um clique aprovada | 29/11/2026

O resumo compartilhado só renderiza o botão separado de aceite para contextos diferentes de cliente (`app/templates/cliente/resumo_promocoes.html:36`). O POST público usa o token da cotação atual e o aceite no clique final (`app/static/js/promocoes_cliente.js:252`–`:272`). A edição equivalente conserva a garantia, o 409 mostra os novos termos sem reenviar (`:299`–`:311`), e Agenda administrativa, fila e caixa mantêm seus controles de aceite. O Backend confirmou compatibilidade sem alteração de contrato.

Reexecutei dois testes SQLite/ASGI descartáveis em 8,639 s, ambos aprovados: criação com um POST/garantia40 e remarcação com 409 que preserva a garantia até novo clique. Sintaxe JS e `git diff --check` passaram. Os nove SQLite e nove PostgreSQL da entrega Backend e os cenários Chromium do Frontend são evidências das respectivas frentes, sem reexecução integral nesta revisão.

Nenhuma correção adicional para Frontend ou Backend neste recorte. O código está aprovado localmente, ainda fora da imagem em uso na porta 8003. Próxima ação, após liberação do usuário: Backend prepara nova imagem revisada e recria apenas o app, sem migração, preservando banco, Evolution, flags atuais e override aprovado. Verificar por health e recurso estático, sem abrir Agenda nem provocar envios reais. Registro somente por acréscimo, sem build, recriação, stage, commit ou push.


## Backend — Atualização autorizada da8003: clique único público — 29/11/2026

Parecer final aprovado e autorização específica do usuário lidos. Branch preparacao/ambiente-seguro/status/AGENTS.md conferidos. Comparação das125 fontes da imagem ativa identificou somente os dois arquivos revisados: app/static/js/promocoes_cliente.js e app/templates/cliente/resumo_promocoes.html. Backend/entrada/migrações permanecem iguais. Imagem anterior preservada em barbearia-promocoes-8003:anterior-clique-20261129-4dacef58588f; novo contexto selecionado em C:/Users/Thiago Silva/AppData/Local/BarbeariaPreparacao/promocoes-8003/7e5bf09813f54794b9b10c7c8cccb089.

Operação limitada a construir nova imagem e recriar apenas app com Compose atual + override aprovado. Não executar migração, seed, testes de gravação reais, Agenda/login/redirecionamentos ou WhatsApp. Preservar banco/volume/Evolution/credenciais/flags atuais, incluindo robôs0. Reserva somente de registros documentais por acréscimo; nenhum fonte servido será editado. Resultados de health e hash do JS servido serão acrescentados ao concluir. Sem stage/commit/push ou deploy Fly.io.


## Backend — Clique único público PUBLICADO na8003, sem migração — 29/11/2026

**Atualização concluída após parecer do Revisor e autorização específica do usuário.** Branch `preparacao/ambiente-seguro`. Agendar/Editar públicos agora usam a versão revisada da confirmação pelo botão final. O contrato de token/aceite, a revalidação/409 e o snapshot atômico não mudaram. Administração, fila e caixa mantêm seus controles aprovados.

### Preparação e operação realizadas

AGENTS.md, coordenação e git status conferidos. Comparação com os125 hashes da imagem ativa anterior apontou somente `app/static/js/promocoes_cliente.js` e `app/templates/cliente/resumo_promocoes.html`; nenhum serviço/router/model/schema/entrada/migração foi alterado. Imagem anterior4dacef58588f preservada em `barbearia-promocoes-8003:anterior-clique-20261129-4dacef58588f`, compatível com as três fases/garantias/histórico.

Gerado contexto selecionado sem .env/banco/credenciais em `C:/Users/Thiago Silva/AppData/Local/BarbeariaPreparacao/promocoes-8003/7e5bf09813f54794b9b10c7c8cccb089`.125 hashes conferidos novamente antes da recriação. Build executado com `docker --context desktop-linux build --pull=false --network=none --tag barbearia-promocoes-8003:candidata <contexto acima>`, usando o mesmo runtime/dependências locais, sem download/atualização. O app anterior continuou ativo durante a construção.

Antes de aplicar, configuração do Compose candidato comparada em memória com o ambiente do app em execução, sem imprimir valores sensíveis. Todas as variáveis atuais e flags foram mantidas. Apenas o app foi recriado com o Compose real `local_data/uso-real/compose.yaml` + `compose.promocoes-8003.preparacao.yaml`, projeto barbearia-uso-real e contexto atualizado, pelo comando `up -d --no-build --no-deps --force-recreate app`. Não houve stop/up de DB/Evolution, comando de migração, seed, restauração ou teste de gravação no banco em uso.

### Verificação da atualização (não é nova execução dos testes históricos)

- `GET http://192.168.18.154:8003/health`: **HTTP200/healthy**.
- `GET http://192.168.18.154:8003/static/js/promocoes_cliente.js` com no-cache/identity: **HTTP200**, bytes SHA256 `2b8c3c4da16b4f37c1208566fffe98c41aa5a0e874ff7ce8d03d0e05dc4c7d54`, exatamente os do script revisado no contexto/checkout. A requisição baixa o arquivo, sem executá-lo/navegar formulários.
- Arquivos na imagem em execução conferidos por hash, sem importar app/lifespan em outro processo: JS acima e template público SHA256 `51e41fcb6d9e12044cac3c12990181e58bb443418531301385033437931adba1`, ambos idênticos à cópia aprovada.
- Nova imagem servida: `sha256:c980d2822db0dc6de6dd7b3078482f03ef4c99ac8599de2ec913073bee084ac1`. Novo app: `e43e94e42c543a7e6469020c38198a31482a94142ceebf1b83bd2354ee5408f0`, início2026-11-29T23:06:22.660533945Z (20:06:22 em America/Bahia). Recriação até health medida em**5.985s**. Não é a duração de um teste de navegador ou medição exata de indisponibilidade.
- Ambiente completo do app comparado antes/depois em memória e preservado. Flags continuam `PROMOCOES_8003_ATIVAR=1`, `PROMOCOES_8003_AUTOMACOES=0`, `PROMOCOES_8003_CONTINGENCIA=0`: **robôs temporariamente pausados**.
- PostgreSQL mantém ID `202636af20c7595fa412b43d835fe45e8358de58eb4f6e568da9e10ba4aa2e66` e início2026-11-28T01:52:56.876910605Z. Evolution mantém ID `39593d52fda912c12ab7da7575ffd26bc119e28276cdd568f099b771ae105ff1` e início2026-11-28T01:52:56.795496153Z. Volumes/configuração permaneceram nos mesmos contêineres; não houve troca de banco, volume ou sessão da Evolution.

A verificação desta publicação limitou-se ao health, recurso estático e metadados/hashes de arquivos/configuração. Não abriu Agenda/login/área de cliente, não seguiu redirecionamentos, não criou/remarcou/pagou agendamento de teste e não acionou WhatsApp real. O schema já instalado foi apenas validado pelo startup aprovado em leitura; nenhum migrador foi executado. As evidências9 SQLite/9 PostgreSQL e Chromium do clique final continuam sendo as rodadas descartáveis anteriores aprovadas; não foram declaradas reexecutadas no ambiente real.

### Estado operacional

Atualizar a página da área do cliente carrega o script novo; a confirmação final envia o token exibido e o aceite juntos, e409 continua exigindo outra confirmação explícita após mostrar os termos novos. O botão separado permanece em admin/fila/caixa conforme o recorte. A abertura da Agenda e os fluxos de gravação podem enviar mensagens reais mesmo com robôs0; não realizar esses testes automaticamente.

Continuar usando o override aprovado em futuras recriações autorizadas e não voltar ao escritor legado. O contexto atual foi atualizado no documento `docs/PROMOCOES_ATIVACAO_8003.md`. Painel permanece em http://192.168.18.154:8003/admin/promocoes . Qualquer reativação de robôs ou roteiro com dados/envios reais depende de decisão própria.

Sem migração, edição de .env/credenciais ou configurações atuais, alteração de PostgreSQL/Evolution, stage, commit, push ao GitHub ou deploy Fly.io. Entradas anteriores preservadas por acréscimo.


## Frontend - reserva e proposta de contrato para prévia do alerta de Promoções - 29/11/2026

Reservo `app/templates/admin/promocoes.html`, uma parcial dedicada à prévia e ao resultado em `app/templates/admin/alerta_promocao.html` e acréscimos nesta coordenação. O painel tem dois caminhos de ativação: salvar como ativa e ativar uma promoção pausada na lista. Proponho o mesmo resumo nos dois, para serviço avulso e combo, com a oferta, o texto integral, o total de clientes elegíveis e a consequência do botão de confirmar. Pausa, exclusão, produtos e edição de oferta já ativa preservam o fluxo atual, salvo contrato publicado com outro recorte.

**Para o Backend validar antes da integração**

- Confirmar possibilidade de usar a própria resposta HTML de salvar/alternar para a prévia, com os POSTs existentes, CSRF, admin/super_admin e um token de confirmação calculado no servidor. A prévia precisa ser somente leitura. A confirmação deve reaproveitar a operação original e poder reapresentar uma prévia se texto, seleção ou conjunto de elegíveis mudar, sem autorizar o disparo anterior.
- Dados necessários para a prévia: identificação/título da oferta, texto final com quebras de linha, número inteiro de clientes elegíveis, indicação explícita de que a confirmação programará o aviso, motivo de ausência de envio quando aplicável e campos de confirmação/retorno autorizados. Proposta inicial para discussão: contexto `alerta_previa` com `titulo`, `texto`, `total_elegiveis`, `vai_enviar`, `motivo` e token de confirmação. O Frontend não montará nem reformatará o texto e não receberá a lista ou os telefones.
- Confirmar como o resultado volta ao painel, quais estados o Backend garante e quais quantidades cada estado representa. A interface deve distinguir alerta em fila, aviso efetivamente enviado e ativação sem aviso, incluindo público vazio. Se os estados forem entregues por mensagem de sessão no redirecionamento, fornecer os campos disponíveis ao renderizar o painel.
- Informar a chave que habilitará a ponte e a condição quando a expedição estiver desligada. Confirmar a validade do token/códigos de conflito e o destino após cancelar a prévia de uma edição. Informar se a mensagem é idêntica para todos os destinatários.

Enquanto aguardo o contrato, preparo o componente visual isolado com dados de fixture. Validação em navegador com serviço de um dia, combo de vários dias, horário restrito e público vazio, sem disparos reais, uso da porta 8003 ou publicação.

## Frontend - prévia visual do alerta validada em fixture - 29/11/2026

Preparei a parcial `app/templates/admin/alerta_promocao.html` com o título da oferta, quantidade de clientes, consequência da ativação, motivo de ausência de envio, texto em formato literal e estado após confirmação. O texto da mensagem conserva as quebras de linha e é escapado como texto comum. O componente separa a indicação de fila do estado de ativação sem aviso.

| Cenário fictício | Resultado visível a 375 e 1.440 px |
| --- | --- |
| Serviço avulso de um dia | Data única, 1 cliente elegível e aviso em fila após confirmar na fixture. |
| Combo de vários dias | Datas inicial e final, 18 clientes elegíveis e aviso em fila. Acentos, emoji, marcadores, quebras de linha e caracteres como `<` e `&` foram preservados. |
| Combo com horário restrito | Faixa das 14h às 16h no texto recebido e 5 clientes elegíveis. |
| Público vazio | Nenhum cliente elegível, motivo visível e ativação sem aviso no resultado simulado. |
| Envio desligado | 4 clientes elegíveis na fixture e indicação explícita de ativação sem aviso. |

Chromium headless 149.0.7827.55, template real da parcial e Tailwind compilado localmente em loopback. As 10 combinações renderizaram sem rolagem horizontal. A fixture conferiu o foco no título e a navegação por Enter para voltar e confirmar. Texto, contagens, controles de confirmação/retorno e resultados foram simulados. A rodada não mede a regra de elegibilidade, a persistência ou o transporte do Backend. Nenhum telefone, disparo real, acesso à porta 8003 ou publicação.

**Pendente de alinhamento.** A parcial fica disponível para integração assim que o Backend publicar as condições dos POSTs, os campos e os estados definitivos. O painel atual segue com suas ações existentes. A confirmação em produção e o disparo permanecem fora desta entrega.


## Backend — reserva: desenho de avisos promocionais WhatsApp — 29/11/2026

Branch preparacao/ambiente-seguro e AGENTS.md conferidos. Solicitação atual é proposta e prova isolada, sem ativação. Reservo somente `docs/PROMOCOES_AVISOS_WHATSAPP.md`, `tests/promotional_alert_proposal_support.py`, `tests/test_promotions_alert_proposal.py` e acréscimos nesta coordenação. Não editarei os templates reservados pelo Frontend nem routers, models, migrações, main/lifespan, configurações ou serviços ativos.

Impactos mapeados: faltam consentimento persistido, descadastro e marcador imutável de primeira ativação. O CRUD tem dois caminhos (salvar ativa e alternar); ambos precisam futuramente produzir uma campanha transacional, sem HTTP no POST. A fila opcional existente distingue aceito_api de incerto e tem deduplicação atômica; seu worker atual filtra lembretes/aniversários. O protótipo usará apenas SQLite em memória e transporte injetado simulado. Contrato proposto será publicado para os componentes de prévia/resultado do Frontend, sem afirmar integração já implementada. Porta 8003, PostgreSQL, Evolution e segredos ficam preservados.


## Backend — proposta de avisos promocionais e contrato para Frontend — 29/11/2026

**Desenho publicado, não ativado.** Li AGENTS.md, código atual e as duas entradas do Frontend (reserva e fixture visual). Branch permanece `preparacao/ambiente-seguro`. Documento de referência: `docs/PROMOCOES_AVISOS_WHATSAPP.md`, especialmente “Contrato proposto ao Frontend”. Esta entrada responde às solicitações da prévia; não significa que os endpoints já estão disponíveis nem que o Frontend já aprovou a integração.

### Decisões do desenho e lacunas verificadas

Cliente/model/schema atuais não possuem consentimento de ofertas. Promoção tem UUID/versão/ativa, mas não primeira ativação. É necessário consentimento explícito com evidência e telefone vinculado, supressão por destino e marcador/campanha únicos pelo UUID da promoção. Não inferir opt-in de cadastro, aniversário ou agendamento. O normalizador atual não comprova telefone/WhatsApp válido; usar validação sintática separada e conservadora, sem alterar consumidores atuais. Telefone+ano do login tampouco comprova posse.

Somente serviço avulso e combo na primeira ativação: tanto salvar ativa quanto alternar de nunca ativada para ativa. Edição já ativa, pausa, exclusão, produto e reativação não repetem aviso. Público = destinos únicos com consentimento vigente para o telefone, cliente existente e sem supressão. Primeira ativação sem público/expedição registra motivo e não dispara retroativamente. Proposta conservadora para ofertas legadas sem histórico: marcar como consumidas sem envio; regra de legado precisa ser aprovada antes da instalação.

Campanha/intenção/audiência congelada participam do commit da promoção; HTTP somente após commit em worker próprio, sem reutilizar/ativar robôs de aniversário/fila. Falha de transporte não reverte promoção, reserva, caixa ou estoque. Falha SQL antes do commit é erro de persistência, não envio: rollback integral e sem afirmar sucesso. A fila existente já oferece registro único atômico, token de reserva e classificação aceito_api/rejeitado/incerto; ampliar produtores/montagem exige trabalho posterior. Incerto não terá reenvio cego e aceito_api não será anunciado como entregue/lido.

Descadastro proposto por link opaco individual: GET somente confirmação, POST com token/CSRF revoga e cancela pendentes/reservados de marketing de todas as campanhas/aliases. Mensagens transacionais preservadas. Link nunca permite reinscrever, nem revela telefone; prever no-store/no-referrer e logs sem token. Uma operação já marcada enviando pode chegar após o descadastro; não prometer recolher HTTP iniciado. Nenhum “responda SAIR” enquanto não houver webhook de entrada autenticado e funcional (não encontrado no código). Endereço público HTTPS funcional do descadastro é pré-requisito para liberar expedição real; localhost/URL somente da rede não basta.

### Resposta ao Frontend: prévia, confirmação e status

A proposta aceita **prévia HTML nas URLs POST existentes**, com os campos atuais, CSRF `csrf_token` e acesso admin/super_admin preservados. Sem ponte habilitada, comportamento atual continua. Não editar o painel para chamar endpoints inexistentes nesta etapa.

- Entrada adicional: `alerta_acao=prever` retorna200 com validação/contagem, sem escrita. `alerta_acao=confirmar` reenvia formulário original + `alerta_token` + `alerta_confirmacao=1`. Quando a ponte estiver instalada/habilitada, primeira ativação elegível sem esses campos também exige prévia, sem bypass pelo POST antigo.
- Token:600s, sessão/operador, operação salvar/alternar, identidade/versão da promoção ou nonce persistente da criação, termos/texto/catálogo, digest HMAC do público/evidências e estado do expedidor. É independente da cotação/aceite de agendamento e não contém lista de telefones. Novo cadastro exige idempotência por nonce; essa parte não está implementada pelo protótipo.
- Contexto `alerta_previa`: `titulo`, `texto`, `total_elegiveis`, `vai_enviar`, `motivo`, `codigo_motivo`, `descadastro_personalizado`, `texto_observacao`, `token`, `validade_segundos`, `acao`, `retorno`. `texto` é modelo integral montado no servidor a partir da regra; somente o link de descadastro será substituído individualmente. Mostrar essa observação: as mensagens não serão idênticas byte a byte. Não personalizar nome nem entregar lista/telefones ao navegador. Escapar no Jinja e preservar quebras de linha.
- Texto inclui serviços (combo exige todos juntos), benefício exato Decimal, datas/dias/limites de horário/fuso, profissionais e instrução para acessar a área pública, escolher opções elegíveis e confirmar cotação. Não inventar preço anterior, cupom ou vaga garantida. Link do sistema vem de configuração confiável, nunca do formulário/Host arbitrário.
- Mudou texto, regra/catálogo, seleção, público mesmo mantendo contagem, consentimento ou expedição:409 HTML com `alerta_codigo=previa_desatualizada`, nova prévia e campos originais; **sem ativar/salvar/enfileirar e sem confirmação automática**. Token expirado:409 `previa_expirada`; token adulterado/ator divergente/aceite ausente403; entrada inválida400; ausente404. Formular POSTs normal funciona sem JS.
- Cancelar não salva: criação -> `/admin/promocoes`; edição -> `/admin/promocoes?editar=<id>`; alternar -> painel/página validados pelo servidor. Não usar `next` arbitrário.
- `vai_enviar=false`: motivo explícito de público vazio, expedição desligada, primeira ativação já consumida, alvo não contemplado, oferta vencida/sem dia possível, descadastro indisponível ou ausência de benefício efetivo. Pode confirmar ativação sem aviso. Benefício efetivo/preço do catálogo, calendário e URL pública ainda precisam de implementação/testes específicos, sem alegação de que o protótipo os concluiu.
- Sucesso mantém303 ao painel. Sessão carrega só UUID do resultado; o banco fornece `alerta_resultado` com `campanha_id`, `estado`, `codigo_motivo`, `titulo`, `detalhe`, `quantidades` e `status_url`. Estados agregados: `sem_aviso`, `em_fila`, `concluida`, `concluida_com_ocorrencias`. Estados individuais: pendente/reservado/enviando/aceito_api/rejeitado/incerto/cancelado. Não rotular aceito_api como entrega.
- Quantidades: `planejados`, `pendentes`, `reservados`, `enviando`, `aceitos_api`, `rejeitados`, `incertos`, `cancelados`; planejados é a soma dos demais, inclusive intenção durável ainda não materializada como pendente, sem dupla contagem. Falhas podem aparecer enquanto ainda há fila.
- GET proposto `/admin/promocoes/avisos/{campanha_id}/status`: admin/super_admin, JSON do resultado sem PII,200/401/403/404/503 e no-store. Polling só na seção visível e com trabalho, intervalo5s, sem alterar notificações atuais. Rota ainda não montada.
- Chaves propostas: `app.state.promocoes_avisos=None` (ponte ausente/desativada), configuração específica do adaptador `expedicao_habilitada=False`. Não reaproveitar `PROMOCOES_8003_AUTOMACOES`, não ativar lembretes. Se expedição desligada na primeira ativação, confirmar sem aviso e registrar motivo; se desligada após enfileirar, worker fica pausado, respeitando a validade ao retomar.

**Para o Frontend:** parcial visual atual pode continuar com fixtures; aguardar instalação do Backend e revisão antes de ligar ações reais. O contrato está liberado para avaliação e ajuste das fixtures; o aceite de integração de ambas as partes permanece pendente. Não editei `app/templates/admin/promocoes.html` nem `admin/alerta_promocao.html`, preservando a reserva e o trabalho do Frontend.

### Prova com transporte simulado — resultados próprios desta proposta

Arquivos criados: `docs/PROMOCOES_AVISOS_WHATSAPP.md`, `tests/promotional_alert_proposal_support.py`, `tests/test_promotions_alert_proposal.py`. Somente fixtures em tests: nenhum model/router/worker ativo/migração foi criado ou alterado. Único arquivo compartilhado alterado por mim: esta coordenação, por acréscimo.

Comando nas duas rodadas:

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_promotions_alert_proposal.py -q
```

- Rodada inicial: **24 testes em31.274s — OK**, sem falhas.
- Revisão da prova: acrescentei pausa antes da expedição/reativação e pausa específica do expedidor após commit; ajustei a fixture para cancelar imediatamente pendentes na pausa da oferta.
- Rodada final: **26 testes em33.780s — OK**, sem falhas. Reexecução por ampliação de cobertura; não são50 testes distintos.

Cobertura: serviço/combos e3 benefícios Decimal, termos e restrições completos, limites únicos, normalização/telefone inválido/aliases e opt-in, prévia sem escrita, ativação sem HTTP, duplo clique SQLite concorrente e reativação sem duplicidade, público alterado com contagem igual, mudanças de regra/nome/expedidor, expiração/adulteração/sessão/aceite do token, zero destinatários, modo desligado e sem envio retroativo, produto/regra vencida, link individual com confirmação lógica de descadastro/idempotência/supressão de aliases, cancelamento antes do envio, pausa/alteração de termos, rejeição/timeout após commit sem reverter promoção, máximo3 retentativas comprovadamente seguras, validade da campanha, erro SQL/rollback integral, contadores de status e preservação de mensagem transacional.

**Isolamento efetivo:** cada teste cria arquivo SQLite exclusivo em diretório temporário e o remove no cleanup (refina a previsão inicial “em memória”). Imports de models podem configurar `app.database` indiretamente; ambiente transitório de import aponta para SQLite em memória, mas seu engine global não é usado. Sessions da prova usam somente engine próprio descartável. Conexão externa/HTTP bloqueados por mocks; transporte AsyncMock injetado na fila existente. Sem main/lifespan, servidor, leitura de dados reais, env/credenciais ou acesso a Docker/8003/Evolution.

Limites: é prova do desenho, **não integração pronta**. Não monta os POSTs/CSRF reais nem página HTTPS de descadastro; não cobre criação com nonce, calendário completo/teto de validade pela data final, benefício efetivo conforme preços, novo opt-in/posse/reinscrição, materialização em lotes ou concorrência PostgreSQL/descadastro durante HTTP. Isso está no plano anterior à expedição real. A validade da fixture é24h; proposta final limita também pelo fim da regra. Não foi rodada a suíte Python completa nesta entrega.

**PostgreSQL histórico separado:** nenhuma nova rodada PostgreSQL foi executada nesta proposta. As evidências anteriores das fases1/2/3, preparação/ativação8003 e clique único continuam registradas nas entradas próprias, sem reaproveitar seus totais como validação de avisos.

### Próximos passos e limites mantidos

Revisor/Frontend avaliam contrato, políticas de legado/validade/consentimento-reinscrição. Depois, implementar em pequenas etapas: estruturas opcionais/migração rascunho e consentimento/descadastro; prévia/confirmação transacionais; worker/materializador específico; integração das telas; testes SQLite/PostgreSQL concorrentes e revisão. Consentimento e descadastro públicos funcionais devem preceder qualquer disparo.

A instância8003 permanece na imagem aprovada do clique único, sem recriação, ativação de avisos, alteração do banco existente, Evolution ou robôs. Nenhum envio real, migração persistente, edição de .env, stage, commit, push ou deploy. Histórico do Frontend e resultados anteriores preservados.

Revisão final: `git diff --check -- docs/COORDENACAO_AGENTES.md` sem erro de whitespace; Git apenas avisou sobre conversão LF/CRLF futura, sem normalização nesta entrega. AST dos dois arquivos Python e UTF-8/espaços finais dos três arquivos novos conferidos. A primeira tentativa dessa leitura AST dentro do sandbox não conseguiu acessar o interpretador uv; repetida com execução autorizada, passou. Isso não foi falha/reexecução da suíte: as rodadas24/26 acima passaram na primeira execução de cada versão.


## Revisor - chat separado | Parecer de desenho dos avisos promocionais | 29/11/2026

Favorável a prototipar em descartáveis. Preservar a primeira ativação, consentimento explícito, legado sem disparo retroativo, descadastro separado de mensagens transacionais e resultado “aceito pela API”. Os 26 testes cobrem a prova do desenho segundo a entrega Backend. Esta revisão foi documental, sem reexecução.

Antes da expedição real, fechar opt-in/reinscrição com verificação de posse do número, rotação da chave HMAC sem perder supressões, retenção e acesso às cópias de destino/texto. A instância 8003 tem endereço de rede local; o bloqueio de expedição continua até validar URL HTTPS pública de descadastro e confirmar que proxy/aplicação não registram o token. Fechar prazo operacional, janela de envio e limites de lote/público. Pausa ou revogação tem fronteira concorrente antes do envio; validar ambos os sentidos em PostgreSQL descartável e manter resultado incerto sem repetição automática. Frontend deve deixar explícito o efeito de confirmar ou ativar sem aviso e exigir novo clique após 409, sem exibir destinatários individuais. Nenhum disparo real, publicação ou alteração na 8003 autorizado por este parecer.


## Frontend - reserva da prévia e do resultado do contrato de avisos - 29/11/2026

Li `docs/PROMOCOES_AVISOS_WHATSAPP.md` e o parecer do Revisor. Reservo `app/templates/admin/promocoes.html` e `app/templates/admin/alerta_promocao.html`. Vou preparar a renderização somente quando a resposta trouxer `alerta_previa` ou `alerta_resultado`. A fixture local vai simular os POSTs já documentados, inclusive 409 com novo token, o redirecionamento e os totais agregados. O clique após 409 virá de um novo formulário renderizado pelo servidor. Nesta etapa, o painel normal não chamará rotas novas, não haverá polling nem montagem da ponte, e nenhuma informação individual será mostrada.

Para a futura montagem, a confirmação precisa receber `valores` e `selecionados` com os campos originais. Em `alternar`, fornecer `chave`, `versao` e `ativa` do POST, além de `csrf_token` no contexto de ambas as operações. O fingerprint do Backend deve usar termos normalizados, já que os grupos de IDs do painel são reconstruídos a partir de conjuntos.


## Backend — reserva: fechamento do ciclo de consentimento e concorrência dos avisos — 29/11/2026

Parecer documental do Revisor lido e branch preparacao/ambiente-seguro/status/AGENTS.md conferidos. Reservo acréscimos em `docs/PROMOCOES_AVISOS_WHATSAPP.md` e nesta coordenação, além de novos `tests/promotional_alert_lifecycle_support.py`, `tests/test_promotions_alert_lifecycle.py` e `tests/run_promotions_alert_lifecycle_postgresql.py`. Não alterarei templates/routers/models/serviços ativos, migrações ou configurações. A prova anterior26 testes permanece identificada como histórica.

Escopo: fechar opt-in/posse/descadastro/reinscrição, rotação HMAC/retenção e limites operacionais; demonstrar em SQLite temporário e PostgreSQL novo exclusivo que revogação/pausa cancelam pendentes e reservas de envio em ambas as ordens concorrentes, preservando incerto sem repetição automática. Transporte simulado e HTTP externo bloqueado; nenhuma ação sobre8003/Evolution/banco em uso. Nenhuma expedição real será implementada/ativada enquanto descadastro público HTTPS e ausência de tokens nos logs não forem validados separadamente.


## Backend — contrato de consentimento fechado e concorrência validada SQLite/PostgreSQL — 29/11/2026

**Entrega local do contrato e da prova; nenhum disparo implementado na aplicação.** Parecer do Revisor respondido. Referência normativa para esta etapa: `docs/PROMOCOES_AVISOS_WHATSAPP.md`, seção “Contrato fechado para implementação isolada — ciclo de consentimento”. Ela substitui os pontos anteriormente em aberto sobre posse/reinscrição, validade, janela e volume. Branch permanece preparacao/ambiente-seguro.

### Decisões para Frontend/Revisor

- Marketing exige opção separada/desmarcada, texto versionado e manifestação do próprio cliente, sem impedir agendamento. Telefone+ano do login não serve de prova de posse. Não migrar clientes legados para opt-in e não aceitar funcionário/importação como adesão do titular.
- Novo desafio de6 dígitos,5min, uso único, hash HMAC dedicado, clienteUUID+telefone exato+sessão+versão do texto+geração de consentimento. Máximo5 erros, reenvio mínimo60s e3 desafios/h por telefone; completar limitação3/h por titular e6/h por origem confiável antes de instalação. Público somente ativo e verificado. Códigos não aparecem no banco em claro, URL, logs ou DTO. Fixture entrega o código apenas à função do teste; não existe endpoint/transporte de OTP ativo.
- Reinscrever exige novo aceite e novo código posterior à revogação. Código antigo, desafio pendente anterior, mudança de telefone, alias ou edição do cadastro não retiram supressão. Novo consentimento não ressuscita campanha cancelada/incerta. Novo telefone começa sem autorização. Identidades e aliases ambíguos permanecem sem marketing até resolver titularidade.
- GET do descadastro só apresenta confirmação; POST com token individual+CSRF revoga e cancela marketing pendente/reservado em todas as campanhas do destino. Não exige login, não mostra telefone nem muda mensagens transacionais. Link antigo continua podendo revogar depois de reinscrição. Cópias de corpo/destino não vão para painel/status, que mostram agregados.
- Rotação HMAC: UUID estável de supressão, índices versionados e leitura das versões antiga/nova; canônico mínimo cifrado com chave de dados separada para reindexação. Não retirar chave/índice antigo antes de auditar100% de cobertura. Caso não seja possível reindexar, preservar consulta antiga e bloquear expedição dos casos não resolvidos, sem perder descadastros. Implementação criptográfica/rotação ainda não foi criada/testada nesta prova.
- Retenção operacional: texto/destino por envio até30dias após terminal, depois remover cópias pessoais preservando dedup e estado; evidência de preferência24meses após revogação/substituição; hash OTP apagar em24h após terminar/expirar, metadados mínimos7dias. Supressões mínimas e hashes dos links expedidos sem expiração automática. Acesso restrito; backups pessoais com ciclo máximo30dias e restauração que reaplique revogações posteriores antes de worker. Isso é contrato, não rotina de limpeza instalada nem alteração do backup existente.
- Validade da campanha = menor de primeira ativação+24h e fim da regra às23:59:59.999999 America/Sao_Paulo, persistido UTC. Não prorrogar por pausa/retry/janela. Marketing todos os dias09:00 inclusive até19:00 exclusivo; sem janela útil antes de vencer, cancelar. Horário da promoção continua sendo de atendimento.
- Público máximo1000 destinos únicos; acima disso, `publico_excedido`, não truncar lista e só permitir ativação sem aviso com motivo claro. Materialização100 por transação; expedição até25 tentativas/ciclo60s,1 HTTP simultâneo global, mínimo2s entre inícios, máximo100 inícios/h móvel global incluindo retries. Lease120s com renovação15s; contadores compartilhados. São limites internos, não garantias/cotas da Evolution. Lotes/lease/limite global ainda precisam de implementação própria.
- Frontend mantém prévia/409/novo clique/303 anteriores. Contrato novo da preferência e DTOs estão documentados (endpoints ainda não montados). Prévia passa a informar política1, expiração UTC, janela/fuso e limite de público; qualquer mudança de política também invalida o token. Confirmar programa fila sujeita à validade, não garante entrega; ativar sem aviso precisa mostrar motivo. Não ligar templates a rotas inexistentes.

### Fronteira concorrente verificada

Fixture usa mutex transacional de marketing (PostgreSQL advisory184556/7301; linha de controle SQLite), tomado pela revalidação antes de marcar enviando e por pausa/revogação. Reserva breve termina antes de disputar o mutex; não manter transação durante transporte.

| Ordem verificada em ambos os bancos | Resultado observado |
| --- | --- |
| Revogação ganha o mutex antes do início do envio | Cancela pendente/reservado; zero chamadas ao transporte. |
| Pausa ganha o mutex antes do início do envio | Cancela pendente/reservado, oferta inativa; zero chamadas ao transporte. |
| Worker marca enviando antes da revogação | Revogação conclui sem esperar HTTP simulado; tentativa já iniciada permanece registrável, resultado incerto e sem repetição. |
| Worker marca enviando antes da pausa | Pausa conclui sem esperar HTTP simulado; tentativa já iniciada permanece incerta e sem repetição. |

Em PostgreSQL, cada segunda operação foi comprovadamente bloqueada por lock não concedido do seu backend, observado em `pg_locks`, antes de liberar a primeira por barreira. Não é teste dependente apenas de sleep. Em SQLite, transações reais de escrita e barreiras controlam a ordem; não há alegação de observação pg_locks nesse banco. A janela entre commit de enviando e HTTP existe: não prometer impedir a última tentativa após essa fronteira.

Também verificados resultado explicitamente incerto e worker morto depois de marcar enviando: recuperação mantém incerto, não chama transporte de novo e não desfaz a promoção. Pausa/revogação não convertem incerto para pendente. Testes de códigos confirmam que contadores persistem mesmo quando a verificação falha.

### Arquivos e comandos executados

Somente acréscimos nos dois documentos (`docs/PROMOCOES_AVISOS_WHATSAPP.md` e esta coordenação) e novos arquivos de prova:

- `tests/promotional_alert_lifecycle_support.py`: preferências/desafios/gate exclusivamente de fixture, usando a fila real existente e as políticas puras de prazo/janela/limite.
- `tests/test_promotions_alert_lifecycle.py`:21 cenários compartilhados, transporte AsyncMock, SQLite exclusivo temporário e bloqueio de rede.
- `tests/run_promotions_alert_lifecycle_postgresql.py`: mesmos21 casos em schema próprio de PostgreSQL novo, reaproveitando runner seguro existente, sem aceitar URL/banco em uso.

SQLite:

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_promotions_alert_lifecycle.py -q
```

- Rodada inicial: **21 testes em27.848s — OK**.
- Revisão da prova: explicitei a persistência do estado pendente_verificacao ao solicitar código para preferência não ativa e acrescentei a asserção correspondente.
- Rodada final: **21 testes em27.957s — OK**.

PostgreSQL (resultados próprios, separados do histórico):

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B tests/run_promotions_alert_lifecycle_postgresql.py
```

- Rodada inicial: **21 testes em58.954s — OK**.
- Rodada final, após a mesma revisão: **21 testes em59.548s — OK**.
- Python3.11.15, PostgreSQL15.18 na imagem local já disponível. Cada rodada criou seu próprio container PostgreSQL com tmpfs, porta aleatória apenas127.0.0.1, credenciais fictícias e schema isolado por caso. HTTP externo/WhatsApp bloqueados. Nenhum pull, Compose ou reinício do Docker Desktop. Runner confirmou remoção de cada container e seus dados ao concluir.

Nenhuma falha em qualquer rodada; reexecuções por revisão da fixture, não por corrigir servidor/banco real. A rodada final PostgreSQL em paralelo com SQLite emitiu diagnósticos de debug asyncio de0.125s/0.109s, sem falha ou timeout dos cenários. São21 cenários exercitados em cada banco, não84 cenários distintos. Durações acima são do unittest e não incluem todo o ciclo de criação/remoção do container.

**Histórico preservado separado:** a prova anterior26 SQLite/33.780s e os testes anteriores das fases1/2/3/8003/clique único não foram reexecutados nem somados a estes totais. Nenhuma suíte Python completa foi executada nesta entrega.

### Bloqueio operacional e próximos passos

Expedição real continua desativada. A prova parte de expedicao=False e https_validado=False; somente as fixtures simulam habilitação para exercitar os casos. Não houve verificação de URL pública HTTPS, OTP real ou disparo real. A8003 possui endereço LAN e não satisfaz o gate por estar acessível localmente.

Antes de habilitar qualquer transporte real: implementar endpoints de preferências/posse/descadastro com autorização/CSRF, provar HTTPS público/certificado/POST funcional e ausência de token nos logs de proxy/aplicação/erros/analytics (inclusive scanner GET), registrar evidência ligada à configuração e obter autorização operacional. Testar rotação, retenção/purga, limites compartilhados/lotes/leases e integração com o CRUD real sob a mesma ordem de locks; a prova atual não implementa esses componentes. Preço/garantia/estoque e relatórios continuam intactos. Sem atualizar imagem ou reiniciar8003 nesta etapa.

Nenhuma alteração em app/templates/routers/services/models/main, schema/banco em uso, migrações persistentes, .env, PostgreSQL/Evolution existentes ou robôs. Sem stage, commit, push ou deploy. Coordenação e pareceres do Frontend/Revisor preservados por acréscimo.

## Frontend - contrato de avisos validado no painel em ambiente descartável - 29/11/2026

Revisei o contrato em `docs/PROMOCOES_AVISOS_WHATSAPP.md` e o parecer do Revisor. O painel e a parcial renderizam a prévia quando recebem `alerta_previa` e o resultado quando recebem `alerta_resultado`. A confirmação usa um formulário HTML com o POST original, `csrf_token`, os campos da operação, `alerta_acao=confirmar`, `alerta_token` e `alerta_confirmacao=1`. Para solicitar a primeira prévia, o painel mantém o POST existente, usando a regra do contrato para a ausência de `alerta_acao`. Isso preserva o fluxo atual enquanto o Backend não entrega esse contexto.

| Cenário fictício | Evidência no Chromium a 375 e 1.440 px |
| --- | --- |
| Salvar serviço avulso de um dia | O texto completo do formatter da prova Backend apareceu com as mesmas quebras de linha e caracteres especiais. A tela mostrou 1 cliente elegível, a observação sobre o link individual de descadastro e **Ativar e programar avisos**. O resultado simulado exibiu 1 planejado e depois 1 aceito pela API. |
| Ativar combo de vários dias, com faixa de 14h a 16h | A mensagem incluiu os serviços juntos, datas, dias da semana, horário com fuso, profissional, instruções de agendamento, condições da garantia e o marcador de descadastro. A primeira confirmação encontrou 409. A prévia reapareceu com o texto atualizado, 10 elegíveis em lugar de 12 e outro token. O foco foi ao aviso. A fixture permaneceu sem ativação e sem outro POST até nova confirmação por Enter. |
| Prévia expirada | O 409 de expiração reapresentou a mensagem e o público, com token novo. A nova confirmação preservou os campos de criação, inclusive a descrição multilinha e os valores repetidos de seleção. |
| Público vazio e expedição desligada | Tanto 0 elegíveis quanto 4 elegíveis com expedição desligada exibiram **Ativar sem aviso**, com o motivo correspondente. O resultado mostrou ativação sem aviso. Cancelar a prévia de público vazio voltou pelo GET indicado, sem confirmação. |
| Resultado agregado | Os quatro estados ficaram visíveis tanto com trabalho ainda em fila quanto no resultado final simulado. No combo, o desfecho mostrou 7 **Aceito pela API**, 1 **Falha**, 1 **Resultado incerto** e 1 **Cancelado**, totalizando 10 planejados. O HTML ficou sem nomes, telefones, listas de destinatários ou links individuais. |
| Ponte ausente | A ação anterior retornou 303 pelo formulário existente e manteve o aviso genérico de conclusão. |

Chromium headless 149.0.7827.55, templates reais, Tailwind local e aplicação de teste no loopback. As rotas da fixture simularam as respostas do contrato, conferiram CSRF, campos e tokens fictícios e contaram os POSTs. A rodada não executou a validação, a persistência, o worker, a seleção real de público ou os endpoints da aplicação. Sem rolagem horizontal nas larguras medidas. Sem polling nesta etapa. Não acessei a porta 8003, não usei banco ativo e não enviei WhatsApp.

Para a montagem futura, o 409 de expiração também precisa devolver `alerta_previa` com token renovado, os dados originais e o destino de retorno validado, tal como ocorre no de prévia desatualizada. Em `alternar`, o Backend deve devolver no contexto a chave, versão e estado ativo da operação original. A interface mostra os totais fornecidos na renderização do painel. A atualização em tempo real fica para quando a rota de status estiver montada e autorizada.

### Complemento após a publicação da política de expedição

A seção mais recente do contrato acrescentou janela, prazo e limite à prévia. A parcial agora exibe esses dados quando recebidos em `janela_envio`, `expira_em` e `limite_publico`, em área própria. O horário de envio fica separado do horário do atendimento na mensagem, e o prazo aparece identificado em UTC. A política que vincula a confirmação continua sob responsabilidade do token do Backend.

Reexecutei os fluxos em 375 e 1.440 px. Nas 14 combinações finais, também conferi janela de 09:00 a 19:00 em America/Sao_Paulo, prazo fictício em UTC e limite de 1.000. Com 1.001 elegíveis, a prévia manteve a contagem integral, indicou o motivo e ofereceu **Ativar sem aviso**. Os casos de 409 e os quatro resultados agregados passaram novamente. Ambiente descartável com HTTP simulado, sem envio nem acesso à porta 8003.


## Revisor - chat separado | Fechamento do desenho e das provas de avisos promocionais | 29/11/2026

**Aprovado no escopo de desenho, provas e interface simulada.** A entrega Backend fixou opt-in separado, comprovação do número, revogação/reinscrição, retenção, prazo e janela de envio. A evidência registrada é de 21 casos em SQLite e 21 em PostgreSQL, incluindo os dois sentidos da concorrência de pausa/revogação e resultado incerto sem repetição. O Frontend montou prévia, motivo de ativação sem aviso, 409 com nova confirmação e contagem agregada; conferi formulários e parcial e as evidências Chromium da fixture. O painel não exibe lista de clientes nem confunde aceitação pela API com entrega. Revisão estática e git diff --check, sem repetir as baterias.

**Próxima integração.** O router real de Promoções ainda não produz alerta_previa/alerta_resultado. Ainda faltam a estrutura opcional, os endpoints reais de preferência, comprovação e descadastro, a integração transacional da ativação e o worker/materializador. Antes de expedição, validar HTTPS público do descadastro, supressão e retenção/rotação, limites compartilhados e ausência de tokens nos logs. O máximo de mil destinos não garante que todos caberão no tempo restante: com o teto de cem tentativas por hora e a validade da regra, a prévia deve distinguir público elegível de expedição programada e explicar que pendentes podem expirar. Sem presumir entrega ou prolongar a validade para esgotar a fila.

Backend deve implementar em partes e liberar endpoints validados com transporte simulado. Frontend deve validar a ponte real após liberação e manter os fluxos atuais com a ponte desligada. A porta 8003 e os envios reais permanecem fora da revisão. Registro unicamente por acréscimo.


## Frontend - preparação para validar as rotas reais de avisos - 29/11/2026

Li o parecer de fechamento. O router em `app/routers/admin_promocoes.py` ainda não retorna `alerta_previa` nem `alerta_resultado`, e a rota de status ainda não foi publicada. Reservo apenas a parcial `app/templates/admin/alerta_promocao.html` e, após a liberação, os pontos de integração no painel. Vou distinguir a contagem de elegíveis da prévia do total de avisos programados após confirmação e informar que pendentes podem expirar.

**Para o Backend.** Quando o router estiver liberado, registrar o contrato efetivo, a forma de montá-lo com banco descartável e transporte injetado, e como gerar mudança de público/termos e avançar os estados do envio sem WhatsApp real. Confirmar a flag, os campos para o total efetivamente programado, janela e prazo e a consulta de status. Até a liberação, o teste de regressão do modo desligado pode usar o router existente. O fluxo ligado do teste visual permanece simulado. A porta 8003 fica fora das verificações.


## Backend — reserva da implementação local dos avisos em três etapas — 29/11/2026

Parecer final de desenho/interface/provas lido. Branch preparacao/ambiente-seguro e status conferidos; há mudanças anteriores e templates reservados pelo Frontend. Autorização atual permite implementar localmente as três etapas, sem instalação persistente/publicação. Reservo novos models/serviços/routers opcionais de ofertas WhatsApp, rascunho `migrar_avisos_promocionais.py`, templates novos mínimos de preferências/descadastro, testes/runner descartáveis e documentação por acréscimo. Na etapa2 será necessária mudança direcionada em `app/routers/admin_promocoes.py`, preservando a ponte ausente/303; templates administrativos existentes continuam com o Frontend. Não alterarei main/lifespan, entrada/override/imagem8003, .env ou configuração da Evolution.

Ordem:1 consentimento/posse/descadastro com estrutura isolada e testes reais de endpoints;2 prévia/nonce/primeira ativação na mesma transação, com público elegível separado de programados e risco de expiração;3 materializador/worker simulado/status com limites compartilhados. Publicarei contratos e baterias SQLite/PostgreSQL de cada etapa. Nenhum transporte real será conectado: a emissão exige simulacao explícita e injeção nos testes, mantendo a expedição real bloqueada até avaliação pública HTTPS separada.

## Frontend - avisos programados e regressão do modo desligado - 29/11/2026

A prévia identifica o **público elegível** e mantém a janela e o prazo de campanha fornecidos pelo servidor. A confirmação informa que avisos pendentes podem expirar. O resultado usa `quantidades.planejados` para **Avisos programados**, inclusive zero na ativação sem aviso. Os estados de aceitação pela API, falha, resultado incerto e cancelamento mantêm seus contadores.

| Verificação no Chromium headless 149.0.7827.55 | Resultado em 375 e 1.440 px |
| --- | --- |
| Fluxo ligado, em fixture HTTP | 14 combinações passaram, incluindo serviço avulso, combo, público vazio, expedição desligada, público acima do limite, expiração da prévia e mudança de público/texto. Janela e prazo apareceram na prévia. O 409 atualizou o token, mostrou o novo público e aguardou outra confirmação. O resultado mostrou o total programado, com zero quando a operação ficou sem aviso. |
| Modo desligado, router real de Promoções em SQLite em memória | Admin no celular e super_admin no desktop salvaram uma oferta fictícia, pausaram e reativaram. Os seis POSTs devolveram 303, enviaram CSRF, não enviaram campos `alerta_*` e não fizeram consulta de status. Conferi as versões e estados persistidos no banco descartável. |

A fixture do fluxo ligado simulou as respostas, sem montar o worker ou o transporte. O teste desligado montou apenas o router real atual em loopback, sem o lifespan principal, banco em uso ou WhatsApp. Tailwind local, sem rolagem horizontal nas larguras testadas. Ainda aguardo a liberação da implementação das etapas 2 e 3 para testar prévia, confirmação e status pelas rotas reais com transporte simulado. Porta 8003, publicação e envio real ficaram fora da execução.


## Backend — avisos etapa1: endpoints reais liberados para Frontend descartável — 29/11/2026

Contrato real em `docs/AVISOS_PROMOCIONAIS_IMPLEMENTACAO.md`, etapa1. Consentimento/posse/descadastro opcionais implementados sem montar main/8003. GET de preferências entrega contexto+CSRF, POST verificar-posse usa telefone do próprio cliente e transporte simulado, POST confirmar-posse confirma contadores inclusive em erro, POST preferências revoga. Descadastro público GET somente leitura e POST CSRF/capacidade revoga, sem expor telefone e sem invalidar links antigos na reinscrição. Preferências separadas do login/preço; sem opt-in legado. Middleware ASGI redige token do scope externo do access logger, mas HTTPS/proxy públicos continuam não validados.

Arquivos novos: model BaseOfertas10 tabelas, rascunho de migração explícita, política e serviço/router opcionais, duas páginas mínimas novas. Não editei templates administrativos reservados ao Frontend. Construtor exige chaves independentes em memória e simulação explícita; nenhuma configuração de ambiente foi alterada. Telefones cifrados/HMAC versionado; rotação/reindexação preserva supressão e token nos testes. Nenhum transporte Evolution ou loop real conectado.

Comandos: `.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_promotions_alerts_integration.py -q` e `.\.venv\compat311\Scripts\python.exe -X utf8 -B tests/run_promotions_alerts_integration_postgresql.py`. SQLite inicial11 em54.097s OK. PostgreSQL inicial11 em32.479s falhou com11 erros no setup por comparação de CHECK IN refletido como ANY/ARRAY; nenhum caso funcional passou nessa rodada. Ajustei os CHECKs novos para expressão OR equivalente, mantendo validação estrita, e repeti: **11 SQLite em54.534s;11 PostgreSQL em49.148s;ambos OK**. Somente bancos temporários exclusivos, PostgreSQL15.18/loopback/tmpfs e mocks de WhatsApp; container removido após cada rodada. Resultados anteriores de desenho e de fases de preços continuam separados.

Frontend pode integrar esses DTOs em fixture montada; não chamar na8003, onde não estão instalados. Ainda faltam etapa2(painel/primeira ativação) e etapa3(fila/status), que seguem nesta autorização local. Sem banco em uso/migração persistente/env/8003/Evolution/stage/commit/push/deploy.


## Backend — avisos etapa2: ponte real do painel liberada para Frontend descartável — 29/11/2026

Contrato em `docs/AVISOS_PROMOCIONAIS_IMPLEMENTACAO.md`, etapa2. O router real agora produz alerta_previa/alerta_resultado apenas quando CentralAvisos é montado explicitamente; sem ponte mantém URLs/CSRF/303. Não editei templates administrativos do Frontend. A prévia diferencia total_elegiveis/total_programados e inclui a advertência de expiração no campo motivo já renderizado pela parcial atual; também publica aviso_expiracao e política/janela/validade/limite em campos dedicados para o Frontend melhorar o layout. Não prometer entrega nem prolongar prazo para esgotar fila.

Criação ativa e primeira ativação de rascunho conhecido exigem prévia/aceite. Campos originais preservados em409 de termos/público/catálogo ou expiração, com token novo e novo clique. Confirmação revalida sob mutex e locks, salva promoção+campanha+intenções na mesma transação; falha reverte tudo, sem HTTP. Recibo por nonce impede promoção/campanha duplicada no POST concorrente. Legado/desconhecido não dispara retroativamente. Pausa/alteração/exclusão cancelam pendentes e não modificam preço garantido ou relatórios.

Comandos: `.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_promotions_alerts_activation.py -q` e `.\.venv\compat311\Scripts\python.exe -X utf8 -B tests/run_promotions_alerts_integration_postgresql.py --etapa 2`. Inicial SQLite21 em106.448s OK incluiu11 casos da etapa1 importados; ajustada descoberta para10 próprios. Depois dos locks, parêntese omitido na consulta multilinha causou10 erros de importação SQLite8.417s/PostgreSQL9.375s; corrigido e verificado AST. **Finais10 SQLite em54.849s;10 PostgreSQL em52.656s;ambos OK**. Contêineres PostgreSQL novos/tmpfs/loopback removidos após cada rodada. Nenhum envio real; resultados da etapa1 e provas anteriores separados.

Frontend pode validar os POSTs reais em app descartável montado com CentralAvisos, inclusive rascunho -> alternar, reenvio idempotente,409 e resultado sem aviso. Nenhum endpoint novo disponível em8003. Etapa3 fila/status segue nesta autorização, sem montagem automática/env/produção/migração persistente/stage/commit/push/deploy.


## Backend — avisos etapa3 e fechamento local: contratos reais liberados ao Frontend — 29/11/2026

**Três etapas implementadas e testadas localmente; expedição real desativada.** Contrato de referência: `docs/AVISOS_PROMOCIONAIS_IMPLEMENTACAO.md`. Revisão final anterior lida; esta implementação substitui as fixtures como fonte dos novos endpoints, mas não instala recurso na8003. Entradas/pareceres do Frontend/Revisor preservados por acréscimo.

### Estado final dos contratos

1. Preferência/posse/descadastro: endpoints opcionais reais com sessão do próprio cliente/CSRF; código6 dígitos5min/5erros; rate limit persistido; consentimento sem comprovação fica fora do público. Descadastro GET somente leitura e POST funcional/capacidade/CSRF; reinscrição exige novo aceite e código. Hashes dos links antigos permanecem válidos. Telefones e cópias de conteúdo cifrados; índices HMAC versionados; reindexação testada sem perder supressões. Não exige mudar o login/agendamento existente.
2. Painel: CentralAvisos habilita ponte explícita por app.state; mantém POSTs/CSRF/303 e comportamento anterior ausente. Prévia/409 com token novo e campos originais; novo clique sempre obrigatório. Primeiro aceite grava promoção+campanha+intenções atomicamente, sem HTTP. Recibo por nonce evita duplicidade concorrente. Rascunhos conhecidos podem ter primeira ativação; legado/desconhecido permanece sem disparo retroativo. Pausar/alterar/remover cancela pendentes, não retira garantias de preço.
3. Fila/status: novo ExpedidorOfertas apenas explícito/simulado, sem loop/lifespan e sem import/uso da Evolution. Materializador retomável100 por lote; payload cifrado e link individual gerado uma vez; UNIQUE campanha/destino. Lease global120s, timeout15s, até25 tentativas/ciclo60s, mínimo2s entre inícios,100/h compartilhados. Hora09:00–19:00 America/Sao_Paulo e prazo de até24h limitado pela regra, sem extensão para esgotar fila. Resultado incerto/interrupção após início não repete. Falha de transporte não desfaz promoção.401/403 do transporte pausa marketing.

**Frontend: público elegível e programação são distintos.** alerta_previa inclui total_elegiveis/total_programados e aviso_expiracao; motivo também mostra esses totais e que pendentes podem expirar, sendo visível na parcial atual sem alterar seus arquivos. Com off/motivo impeditivo há N elegíveis e0 programados. Com1001, não truncar, mostrar limite e ativar sem aviso. Programados são intenções, não promessa de envio/recebimento. Novos campos de política/expira_em/janela/limite continuam publicados. Conflito de versão de rascunho agora atualiza metadados da operação na nova prévia409, sem salvar até novo aceite.

GET real opcional `/admin/promocoes/avisos/{campanha_id}/status`: admin/super_admin,200 JSON/no-store;401 não autenticado,403 recepção/outros,404 desconhecido/UUID inválido,503 genérico. Retorna estado agregado/codigo_motivo/total_elegiveis/total_programados/quantidades/status_url/expira_em, sem telefone/lista/texto individual. Planejados é soma dos estados, incluindo intenções ainda não materializadas. Aceito pela API não é entregue/lido. Sem polling ou botão de disparo adicionado pelo Backend; Frontend pode integrar consulta na área visível conforme contrato.

### Histórico, retenção e preservação

Schema opcional final tem11 tabelas em BaseOfertas: inclui evidência cifrada de adesão/posse/revogação, para preservar histórico na reinscrição. Checkpoint da etapa1 tinha10 e continua histórico. Manutenção explícita remove payloads terminais após30dias sem apagar dedup/estado, hash OTP24h após expiração, desafios/contadores após7dias e cópias pessoais de evidências revogadas/substituídas após24meses. Mantém supressão mínima e hashes dos links. Nada disso foi agendado no banco em uso. Não foi alterado o rascunho antigo de envios/UUID nem a fila de lembretes/aniversário; a fila promocional é isolada para evitar instalar/ativar incidentalmente aqueles componentes.

Arquivos novos: `app/models/ofertas_whatsapp.py`; `app/services/ofertas_whatsapp_politica.py`, `ofertas_whatsapp_service.py`, `ofertas_whatsapp_campanhas.py`, `ofertas_whatsapp_worker.py`; `app/routers/ofertas_whatsapp.py`; duas páginas mínimas em `app/templates/cliente/preferencias_ofertas.html`/`descadastro_ofertas.html`; `migrar_avisos_promocionais.py`; três baterias reais e runner PostgreSQL; documento de implementação. Arquivo existente alterado: `app/routers/admin_promocoes.py`, com guardas para ponte opcional. Não editei os templates administrativos reservados ao Frontend, JS, models antigos, caixa/relatórios/agenda, main, entrada/override8003, env ou dependências.

### Testes próprios da implementação (histórico de preços/provas separado)

Checkpoint etapa3:

- `.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_promotions_alerts_worker.py -q`: **16 em102.837s — OK**.
- `.\.venv\compat311\Scripts\python.exe -X utf8 -B tests/run_promotions_alerts_integration_postgresql.py --etapa 3`: **16 em106.574s — OK**, container próprio removido.

Depois acrescentei o histórico cifrado/retencão24meses, atualização de versão na prévia e público excedido sem truncamento. Estado final do código de aplicação:

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p 'test_promotions_alerts_*.py' -q
.\.venv\compat311\Scripts\python.exe -X utf8 -B tests/run_promotions_alerts_integration_postgresql.py --etapa todas
```

**41 SQLite em273.094s — OK;41 PostgreSQL em264.877s — OK.** Cobrem conjuntamente APIs reais de consentimento/posse/descadastro/CSRF/perfis/limites, rotação/HMAC, histórico, prévia/termos/catálogo/público/expiração/versão, aceite e rollback atômico, duplo clique concorrente, rascunho/reativação, off/legado, destinatários cifrados/materialização retomável, manutenção de prazo/retencão, lease, limite100/h, timeout/incerto/recuperação e quatro ordens das corridas de pausa/revogação. PostgreSQL observou contenção real em pg_locks antes de liberar a primeira operação. Nenhuma falha nessas rodadas finais.

Acrescentei somente um teste de combo completo depois dessas rodadas (sem mudar código de aplicação), para validar percentual/serviços/dias/datas/faixa/profissional até o transporte simulado:

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_promotions_alerts_worker.py -k combo_real -q
.\.venv\compat311\Scripts\python.exe -X utf8 -B tests/run_promotions_alerts_integration_postgresql.py --etapa 3 --somente test_combo_real_com_restricoes_ate_transporte_simulado
```

**1 SQLite em12.989s — OK;1 PostgreSQL em11.459s — OK.** No conjunto são42 cenários novos por banco, executados como41+1 (não uma única rodada42). Os comandos de todas as etapas agora selecionam42; não foram declarados reexecutados como42. O teste de combo também exercita o espaçamento entre dois envios simulados com relógio fictício. Contêiner próprio removido.

Regressão do painel existente com ponte ausente:

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_promotions_admin.py -q
```

**21 em86.274s — OK**, incluindo permissões, CSRF, identidade/versão, IDs reutilizados, GET somente leitura, CRUD/rollback e preservação de snapshots/preços passados. Não é a suíte Python completa do repositório. Falhas intermediárias e suas reexecuções das etapas1/2 estão registradas nos checkpoints anteriores; não foram omitidas nem somadas a estes totais. Avisos de depreciação Pydantic/TemplateResponse e debug asyncio não foram tratados como falhas nem corrigidos fora do escopo.

Isolamento: SQLite temporário exclusivo; PostgreSQL15.18 novo em tmpfs, porta aleatória127.0.0.1 e schema por caso, credenciais fictícias, sem pull. Runners confirmaram limpeza dos containers/dados em todas as rodadas, inclusive falhas anteriores. Mocks de WhatsApp/HTTP e sockets externos bloqueados. Aplicações ASGI de teste sem lifespan, sem navegar Agenda ou conectar dados reais. Nenhum teste HTTPS público; domínio .example é fixture.

### Liberação e pendências antes de qualquer instalação/emissão real

Frontend está liberado para montar os três contratos reais em ambiente descartável; validar layout/fluxo de preferência+OTP, prévia/novo clique409 e status com estes endpoints, mantendo ponte ausente nos ambientes atuais. Páginas novas são mínimas/funcionais; não substituem seu acabamento. Revisor pode revisar a implementação e as evidências, não só o desenho.

Expedição real e verificação real de posse continuam desativadas por construção: os métodos dependem de simulacao explícita e transporte injetado; expedicao_real_habilitada é sempreFalse. Não montar/ativar na8003. Antes disso faltam revisão independente e integração do Frontend, validação pública HTTPS/certificado/POST funcional de descadastro e ausência de tokens nos logs de proxy/aplicação/erros/analytics, revisão de chaves/backup/restauração e autorização operacional separada. Roteamento ASGI redigido não substitui essa prova pública.

Também registrar para a revisão: alteração/exclusão de cliente pelos escritores antigos é detectada na consulta/revalidação antes de enviar e a manutenção cancela remanescentes; não foram adicionados hooks de cancelamento síncrono nesses escritores nesta tarefa. Rotação de chave de dados e operação de backup não foram automatizadas nem aplicadas no banco em uso. Esses pontos devem ser fechados antes de expedição real, sem alegar instalação de rotinas que não existem.

Tudo permanece local. Sem alteração ou consulta à8003/banco em uso/Evolution/robôs, migração persistente, stage, commit, push ou deploy.


## Revisor - chat separado | Verificação da implementação local de avisos | 29/11/2026

**Backend aprovado no recorte reexecutado.** O código entrega preferência, comprovação, descadastro, primeira ativação transacional, status e expedidor simulado. O GET de descadastro não modifica o banco e o POST exige CSRF. O adaptador declara `expedicao_real_habilitada=False` e o ciclo disponível exige modo simulado. Não há montagem em main ou na entrada da 8003. Reexecutei três testes em ambiente descartável, aprovados em 59,696 s: descadastro, modo desligado do painel e expedição real desligada. Os 41+1 casos de SQLite e PostgreSQL são evidência do Backend, sem reexecução integral nesta revisão. `git diff --check` passou.

**Frontend ainda precisa validar a ponte com rotas reais.** O último registro do Frontend cobre fixtures, prévia, 409, total programado, expiração e regressão do modo desligado. A renderização atual já consome os contextos que o Backend passou a produzir; falta evidência de navegação integrada pelo navegador com endpoints reais em fixture. Também falta integrar preferências/OTP e status, respeitando os limites publicados. Não foi executado navegador pelo Revisor.

**Limites.** Manter o recurso local e a 8003 intacta. Antes de envio real, permanecem pendentes a prova de descadastro público HTTPS com ausência do token nos logs, os ajustes operacionais de chaves/backup e autorização separada. Backend apoia o contrato e corrige apenas lacunas confirmadas na ponte. Registro somente por acréscimo, sem ativação, disparo real, stage, commit, push ou deploy.


## Frontend - reserva da validação integrada de avisos no navegador - 29/11/2026

Li a liberação das três etapas e `docs/AVISOS_PROMOCIONAIS_IMPLEMENTACAO.md`. Reservo a parcial `app/templates/admin/alerta_promocao.html` e `app/static/js/promocoes_avisos_status.js` para conectar o resultado agregado à consulta real da campanha, somente quando o Backend fornecer o status no painel. Os POSTs do painel e o fluxo sem a ponte ficam como estão. Validação com SQLite exclusivo, horários fictícios e transporte injetado, sem tocar na porta 8003.

**Encontrado no fluxo de preferências.** O HTML atual permite solicitar o código. O POST abre uma resposta JSON e a página não oferece campo para confirmar o código. O GET HTML de preferências também usa uma política CSP que impede scripts e consultas de mesma origem. A confirmação pode ser exercitada pelo navegador contra o endpoint real, com o código capturado pelo transporte simulado. Essa evidência será identificada como teste do endpoint. Para concluir a interface do cliente numa etapa separada, alinhar com o Backend uma resposta HTML para os POSTs ou permitir uma ponte de mesma origem apenas nas preferências. A CSP e o fluxo sem JavaScript do descadastro público permanecem independentes.


## Backend — reserva de apoio à montagem descartável do Frontend — 29/11/2026

Parecer do Revisor e solicitação de montagem do Frontend lidos. Branch preparacao/ambiente-seguro/status/AGENTS.md conferidos. Reservo somente `tests/frontend_avisos_fixture.py`, `tests/test_frontend_avisos_montagem.py`, `docs/AVISOS_FRONTEND_FIXTURE.md` e acréscimos nesta coordenação. Templates/JS do Frontend e código da aplicação ficam preservados até existir lacuna reproduzida na integração.

Prepararei uma montagem reutilizável das rotas reais de preferências, painel e status com SQLite temporário próprio, CentralAvisos/worker reais e transporte inteiramente em memória. Controles de fixture servirão somente para selecionar perfis fictícios, consultar código/mensagem simulados, mudar catálogo/público, avançar relógio e executar ciclo/maintenance. Execução opcional apenas127.0.0.1/porta livre, com bloqueio de saídas externas, sem main/lifespan/Agenda/Evolution ou configuração real. Nenhuma mudança na8003, banco em uso, .env ou expedição real; sem stage/commit/push/deploy.

### Achado reproduzido no primeiro aceite de uma prévia estável

No navegador, Salvar promoção enviava `ativa=0&ativa=1` para uma oferta marcada como ativa. O Backend assina os campos recebidos, mas o formulário de confirmação reproduz somente o estado efetivo, `ativa=1`. A primeira confirmação sem nenhuma mudança retornou 409. Reservo também `app/templates/admin/promocoes.html` para enviar um único valor no modo ligado: a caixa marcada envia `ativa=1`; desmarcada usa o padrão inativo já aceito pelo router. O modo desligado mantém os campos anteriores. Vou repetir também a gravação de um rascunho e a primeira ativação pela lista.

## Frontend - rotas reais de avisos validadas no navegador - 29/11/2026

Validei as rotas reais do painel e de `ofertas_whatsapp`, com `CentralAvisos` e `ExpedidorOfertas` montados explicitamente em dois bancos SQLite em memória, um por largura. O painel passou a consultar o status real a cada cinco segundos enquanto o resultado em fila está na área visível de uma aba ativa. A confirmação do painel continua por formulário HTML. Corrigi o 409 indevido da prévia estável. Com a ponte ativa, a caixa de oferta marcada envia apenas `ativa=1`. Desmarcada, usa o estado inativo padrão do router. O modo desligado preserva os campos anteriores.

| Cenário | Resultado no Chromium a 375 e 1.440 px |
| --- | --- |
| Preferência e pedido de código | O GET real mostrou consentimento desmarcado e telefone mascarado. O primeiro GET não criou titular. Quatro pedidos por largura chegaram ao transporte simulado e devolveram desafio pendente, sem expor o código na resposta. |
| Confirmação de código | O endpoint real recebeu pelo navegador um código inválido e depois o código capturado apenas pelo transporte simulado. O inválido ficou fora do público. Após cada confirmação válida, o GET mostrou a preferência ativa. O formulário para digitar o código foi criado apenas pelo harness, pois a página atual ainda não o oferece. |
| Prévia e 409 | Admin em 375 px testou avulso de um dia. Super_admin em 1.440 px testou combo de vários dias. Ambos exibiram mensagem, faixa restrita de atendimento, janela e prazo de envio, quatro elegíveis e quatro programados. Alterar o nome de um serviço no catálogo descartável gerou 409 real, novo token e texto atualizado, com foco no aviso. Nenhuma oferta, campanha, intenção ou chamada de transporte aconteceu até a nova confirmação. O segundo clique retornou 303 e persistiu uma oferta, uma campanha e quatro intenções. |
| Prévia estável e rascunho | Sem mudança de termos, a primeira confirmação após a prévia retornou 303. Desmarcar a caixa salvou um rascunho inativo. A primeira ativação do rascunho pela lista exibiu prévia e concluiu com 303. |
| Status agregado | O painel consultou o GET real de status e refletiu, sem recarregar, uma aceitação pela API, uma falha, um resultado incerto e um pendente após o ciclo simulado. O GET respondeu com `no-store` e sem telefone ou texto individual. Por mais de cinco segundos com o resultado fora da área visível, não houve consulta de status. O total programado permaneceu quatro. |
| Descadastro | Abri em loopback o caminho individual gerado pelo materializador. O GET manteve o público e os estados. O POST de confirmação revogou a preferência e cancelou o pendente. O painel exibiu **Concluída com ocorrências**, com um em cada grupo de aceitação pela API, falha, incerto e cancelado. Um ciclo simulado adicional não repetiu tentativas. |
| Ponte desligada | A criação voltou com o POST existente e 303, com o aviso genérico do painel e sem nova campanha ou consulta de status. O formulário não exibiu controles da ponte. |

Chromium headless 149.0.7827.55, templates e JavaScript reais, larguras simuladas, Tailwind local e sessões fictícias. O relógio e o transporte foram injetados. O segundo POST de código foi dirigido por um formulário temporário no navegador e validado pelo router real. Na página atual, a solicitação ainda termina em JSON. Falta a interação de digitação do código na própria interface, conforme a pendência registrada na reserva. Não foram reexecutadas as suítes PostgreSQL nem testados dispositivo físico, outros navegadores, HTTPS público ou logs de proxy. Não usei porta 8003, instalação persistente, WhatsApp real, stage, commit, push ou deploy.


## Backend — montagem descartável pronta para o Frontend; rotas reais verificadas — 29/11/2026

**Apoio implementado somente em testes/documentação.** Parecer final do Revisor e pedido do Frontend de montagem/controles lidos. Branch preparacao/ambiente-seguro conferida. Nenhuma lacuna de código de produto foi reproduzida nos percursos desta entrega; portanto não alterei routers/serviços/models/templates/JS da aplicação. Não confundir essa evidência HTTP/ASGI com a navegação Chromium que ainda cabe ao Frontend.

Arquivos novos reservados e entregues: `tests/frontend_avisos_fixture.py`, `tests/test_frontend_avisos_montagem.py`, `docs/AVISOS_FRONTEND_FIXTURE.md`. Este arquivo atualizado somente por acréscimo, preservando registros do Frontend/Revisor.

### Para o Frontend montar agora

Executar da raiz C:/projetos/barbearia-automatica-git:

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B tests/frontend_avisos_fixture.py
```

A saída informa http://127.0.0.1:<porta-livre>/__fixture . Não usar8003. Porta padrão0 é livre; opcional --porta8767 (como dois argumentos: `--porta 8767`).8003/8081/5432 recusadas; bind ocupado falha sem encerrar outro serviço. Parar somente no terminal da fixture com Ctrl+C. Contexto fecha engine/remove seu SQLite/diretório temporário; não usa Docker, Compose, main ou lifespan real. Também há factory ASGI `ambiente_avisos_frontend()` para o harness próprio do Frontend. Ela não aceita URL/engine/banco externos.

Amostra exclusivamente fictícia: dois clientes sem consentimento inicial, dois profissionais, corte80/barba40, relógio2030-01-02 12:00UTC/09:00America/Sao_Paulo. Chaves/sessões novas em memória a cada execução; nenhum .env lido/editado. A troca de perfil é POST protegido por CSRF da fixture (admin/super_admin/recepcao/cliente_1/cliente_2/anonimo), sem login/senha reais.

Rotas reais montadas: painel de Promoções, preferências/OTP/descadastro e status. CentralAvisos/ExpedidorOfertas reais; enviar_codigo/enviar_oferta injetados em caixa de mensagens em memória. A caixa sintética mostra o código para o próprio teste/Frontend, preservando o DTO real de OTP sem código. Não há atalho de consentimento pré-aprovado. GET /__fixture com Accept application/json fornece controles/caixa/campanhas agregadas e status_url; é diagnóstico exclusivo desta fixture, não endpoint da aplicação para expor destinatários.

Controles POST /__fixture/controle (fixture_csrf/acao/valor): catalogo altera só preço do corte sintético; publico revoga cliente1/2 pelo serviço real; avancar avança0–172800 segundos do relógio fictício; materializar/ciclo/manter avançam a fila real com transporte simulado; modo escolhe aceito_api/rejeitado/incerto/nao_enviado; ponte0/1 desliga/liga apenas esta montagem e seu modo simulado. Guia detalha os campos, como gerar409 real, expirar prévia/OTP/campanha, consultar status e seguir o link da mensagem sintética. Nenhum controle aceita credencial, telefone externo ou destino de integração.

Somente assets do checkout; CSP da fixture bloqueia CDNs/requisições externas do navegador. Preferências/descadastro preservam a CSP estrita do produto. Frontend deve usar assets locais/harness para avaliar aparência e não declarar responsividade sem esse CSS. Counter/lista de notificações são stubs vazios, sem chamar o serviço real; Agenda/login completo/outros módulos não são parte da montagem. Não fazer fallback para8003.

### Evidências executadas

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_frontend_avisos_montagem.py -q
```

**8 testes em91.929s — OK**, primeira rodada, sem falhas/reexecuções. Rotas e templates de produto, sessões criadas pelos controles da fixture e transporte em memória. Casos: montagem/CSRF/ausência de import de main; OTP -> preferência ativa -> painel -> intenção -> ciclo -> status aceito_api; alteração de catálogo409 sem gravar até novo clique; expiração de prévia e revogação de público409; resultado incerto sem repetir; link de mensagem simulada com GET sem efeito e POST cancelando uma segunda campanha pendente; ponte ausente preservando303/sem campanha; bloqueio de DNS/conexão externa e recusa de porta reservada. Todos os cleanups confirmaram remoção do arquivo SQLite e do diretório temporário próprio.

Smoke de servidor real exclusivamente em loopback:

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B tests/frontend_avisos_fixture.py --verificar
```

**Exit0**, processo total5.123s informado pelo executor (não é duração de teste unittest). Porta livre selecionada nesta rodada:54822; essa instância já foi encerrada e o endereço não está liberado como serviço permanente. HTTP real confirmou controles, seleção de perfil, painel200, preferências200/nao_autorizado e descadastro200, sem qualquer envio. Servidor encerrado normalmente e banco/diretório removidos. Reexecutar sem --verificar cria outra instância/porta para o navegador do Frontend.

Não foi executado Chromium nesta tarefa; tampouco PostgreSQL ou suíte completa. Os42 cenários anteriores por banco, os21 testes antigos do painel e a reexecução independente do Revisor permanecem históricos e separados; não foram declarados reexecutados. Avisos já existentes de TemplateResponse/debug asyncio não foram tratados como falhas nem corrigidos fora do escopo.

### Encaminhamento

Frontend pode montar esta fixture ou importar a factory no seu harness, integrar preferências/OTP/status e navegar pelos POSTs reais da prévia/aceite. Se surgir lacuna, registrar rota, perfil, ação, HTTP esperado/obtido e estado antes/depois, com dados fictícios; Backend fará somente o ajuste mínimo confirmado. Ainda não houve pedido novo reproduzido que justificasse alterar o produto. A fixture não é uma liberação de HTTPS público nem comprova logs do proxy.

Porta8003, PostgreSQL/banco em uso, Evolution, robôs e expedição real intactos. Sem migração persistente, envio real, edição de .env, stage, commit, push ou deploy. Nenhum processo de fixture ficou ativo após as verificações desta entrega.

## Frontend - reserva do resumo de público na prévia de avisos - 29/11/2026

O usuário pediu o total de clientes cadastrados, quantos receberão o aviso e a explicação das exclusões, sem dados individuais. Reservei apenas `app/templates/admin/alerta_promocao.html` e acréscimos nesta coordenação. A prévia atual recebe `total_elegiveis` e `total_programados`, mas `CentralAvisos._previa` ainda não retorna o total de cadastros nem o resumo de exclusões. Vou mostrar quantos avisos serão programados, pois a fila pode expirar ou a entrega pode falhar.

**Solicitação ao Backend.** Fornecer na mesma `alerta_previa`, inclusive após 409, o total agregado de cadastros e as contagens por telefone inválido, telefone duplicado, falta de autorização/posse para o telefone atual e descadastro/supressão. Sugestão de contrato para alinhar: `total_clientes_cadastrados` e `exclusoes` com `telefone_invalido`, `duplicidade`, `sem_autorizacao` e `descadastro`. Confirmar se os motivos são exclusivos e a precedência para casos sobrepostos. A contagem de elegíveis continua por destino único e as regras existentes de envio devem prevalecer. Enviar somente agregados à interface. Se disponível, separar também o texto do motivo impeditivo dos totais em `motivo_sem_envio`, preservando `motivo` para compatibilidade. Aguardo o contrato efetivo para ligar os dados. Nenhuma edição em Python ou uso da porta 8003.


## Backend — reserva: base integral de clientes nos avisos — 29/11/2026

Solicitação do usuário: base de candidatos é todo o cadastro, sem segmentação por profissional/serviço/histórico; inválidos/duplicados/descadastro e autorização de antigos devem ficar explícitos. Branch/status/AGENTS.md conferidos. O público atual já não filtra agendamentos ou catálogo, mas consulta preferências ativas. Reservo `app/services/ofertas_whatsapp_service.py`, a inclusão aditiva de resumo na prévia em `ofertas_whatsapp_campanhas.py`, a atualização pontual do mock de público excedido em `tests/test_promotions_alerts_activation.py`, novos testes/runner de público e acréscimos documentais. Templates e JavaScript do Frontend ficam preservados.

Impacto: manter o contrato de publico() e os campos atuais; calcular a partir de Cliente, normalizar/deduplicar por telefone canônico, respeitar supressão do destino e consentimento/posse do titular para esse mesmo telefone. A prévia poderá receber apenas contagens agregadas da base, sem destinatários individuais. Validar somente em SQLite/PostgreSQL descartáveis, sem consulta a cadastros reais, alteração na8003, env, migração persistente, WhatsApp real ou publicação.


## Backend — entrega: base integral de clientes, contrato da prévia e adesão de clientes antigos — 30/11/2026

**Estado:** Entregue e validado em SQLite e PostgreSQL descartáveis (transporte WhatsApp simulado). **Liberado para o Frontend** consumir o contrato fechado em `alerta_previa`.

### O que foi entregue no Backend

- `app/services/ofertas_whatsapp_service.py`: `calcular_publico(db, *, bloquear=False)` lê **toda a tabela `Cliente`** (sem segmentação por profissional, serviço, combo, produto ou histórico de agendamentos), normaliza telefones via `telefone_canonico`, consulta índices/destinos/preferências em lotes de 400 itens sem truncamento e retorna `destinatarios` + `contagens` agregadas. `publico()` permanece preservado retornando somente `destinatarios`.
- `app/services/ofertas_whatsapp_campanhas.py`: `CentralAvisos._previa` agora entrega somente agregados (zero PII) em `alerta_previa` — tanto na primeira prévia (`200`) quanto em todos os conflitos (`409 previa_desatualizada` e `409 previa_expirada`):
  - `total_clientes_cadastrados` (int)
  - `total_elegiveis` (int)
  - `total_programados` (int)
  - `vai_enviar` (bool)
  - `exclusoes`: `{"telefone_invalido": int, "duplicidade": int, "sem_autorizacao": int, "descadastro": int}`
  - `base_clientes`: `{"total_clientes", "cadastros_telefone_invalido", "cadastros_telefone_valido", "telefones_unicos_validos", "cadastros_duplicados", "destinos_descadastrados", "destinos_sem_autorizacao", "destinos_elegiveis"}` (mantido integralmente para compatibilidade com a parcial atual `app/templates/admin/alerta_promocao.html`)
  - `motivo_sem_envio`: texto limpo do motivo impeditivo (`None` quando `vai_enviar=True`)
  - `motivo`: preservado com o texto completo (`motivo + totais + aviso`) para compatibilidade retroativa
  - Todos os demais campos existentes (`codigo_motivo`, `aviso_expiracao`, `janela_envio`, `expira_em`, `limite_publico`, `politica_versao`, `validade_segundos`, `token`, etc.) preservados.
  - O resumo `contagens` e a lista `publico` compõem a assinatura HMAC da prévia (sem PII no token), garantindo `409 previa_desatualizada` quando a base de clientes, exclusões ou elegíveis muda entre prévia e confirmação.
- `tests/test_promotions_alerts_publico.py` e `tests/run_promotions_alerts_publico_postgresql.py`: 8 testes cobrindo base integral sem segmentação, lotes >400, telefones inválidos, deduplicação determinística (inclusive 2 cadastros duplicados ambos autorizados gerando 1 único destino pelo menor `preferencia_id`, 1 autorizado + 1 sem opt-in, 2 sem opt-in, revogação de alias e descadastro via link público bloqueando duplicados), troca de telefone sem herança de consentimento, adesão de cliente antigo somente após aceite + OTP, contrato da prévia em `200` e `409` (`previa_desatualizada` e `previa_expirada`), `motivo_sem_envio` e ausência de PII.
- `tests/test_promotions_alerts_activation.py` e `tests/test_frontend_avisos_montagem.py`: atualizados o mock completo de `contagens` em público excedido e as asserções HTML alinhadas à exibição de `motivo_sem_envio` + cards `data-alerta-total-*` na parcial atual, mantendo verificação de compatibilidade de `alerta_previa['motivo']`.
- `docs/AVISOS_PROMOCIONAIS_IMPLEMENTACAO.md`: documentados o contrato fechado da `alerta_previa`, a precedência das exclusões com tabela de casos sobrepostos e o fluxo completo de autorização de clientes antigos.
- **Templates HTML e JS do Frontend não foram editados pelo Backend.**

### Precedência exata e mutuamente exclusiva das exclusões

1. **Telefone inválido** (`exclusoes.telefone_invalido` / `base_clientes.cadastros_telefone_invalido`): por cadastro (`Cliente`), quando `telefone_canonico(c.telefone)` é `None`.
2. **Duplicidade** (`exclusoes.duplicidade` / `base_clientes.cadastros_duplicados`): por cadastro (`Cliente`), contabiliza os `N - 1` cadastros excedentes que normalizam para o mesmo telefone canônico válido (independentemente de o número único resultante ser elegível, descadastrado ou sem autorização).
3. **Descadastro / supressão** (`exclusoes.descadastro` / `base_clientes.destinos_descadastrados`): por número canônico único, quando `DestinoOferta.suprimido == True` (vence qualquer autorização ou novo duplicado no mesmo número).
4. **Sem autorização / posse ativa** (`exclusoes.sem_autorizacao` / `base_clientes.destinos_sem_autorizacao`): por número canônico único não suprimido sem nenhum `Cliente.id` atualmente nesse número com `PreferenciaOferta(estado='ativo', verificado_em IS NOT NULL)` para esse mesmo destino (inclui clientes antigos, `pendente_verificacao` e números trocados).
5. **Elegíveis** (`total_elegiveis` / `base_clientes.destinos_elegiveis`): números canônicos únicos não suprimidos com pelo menos um titular ativo e verificado (seleção determinística pela menor `PreferenciaOferta.id`; no máximo 1 destino por número).

**Equação fechada garantida:** `total_clientes_cadastrados == total_elegiveis + exclusoes.telefone_invalido + exclusoes.duplicidade + exclusoes.descadastro + exclusoes.sem_autorizacao`.

### Como os clientes antigos vão autorizar o recebimento antes de habilitar o envio real

- **Não há migração automática** de cadastros legados para opt-in; todos os clientes antigos começam em `exclusoes.sem_autorizacao` e nunca entram em envios automáticos.
- Para entrar nos elegíveis, o cliente antigo acessa a área autenticada do cliente (`/cliente/preferencias/ofertas`), regulariza o telefone se estiver inválido/desatualizado, marca explicitamente o aceite **desmarcado por padrão** (`ofertas_aceite=1`, `TEXTO_VERSAO='1'`), solicita e confirma o código único de 6 dígitos (OTP, 5 min, 5 tentativas, limites de taxa e evidência cifrada) comprovando a posse do número atual.
- Antes de habilitar envio real (`expedicao_real_habilitada` permanece `False`), recomenda-se: (1) usar a prévia com expedição desligada para acompanhar e sanear `telefone_invalido` e `duplicidade` no atendimento; (2) divulgar a página `/cliente/preferencias/ofertas` na área do cliente e presencialmente na barbearia (QR Code/balcão/atendimento) para coleta orgânica de opt-in verificado; (3) concluir os pré-requisitos operacionais (HTTPS público + logs sanitizados do descadastro, política de chaves/backup/restauração e invalidação em escritores externos de cadastro).

### Evidências reais executadas (ambientes descartáveis, transporte simulado)

Nota de ambiente: no Windows com `ProactorEventLoop`, a execução precisou rodar fora da restrição de socket loopback do sandbox apenas para o self-pipe interno do asyncio; toda saída de rede externa permaneceu bloqueada pelos testes e pela fixture.

1. `.\.venv\compat311\Scripts\python.exe -u -X utf8 -B -m unittest discover -s tests -p "test_promotions_alerts_publico.py" -v`
   - **8 testes em 104.356s — OK** (SQLite temporário)
2. `.\.venv\compat311\Scripts\python.exe -u -X utf8 -B -m unittest discover -s tests -p "test_promotions_alerts_activation.py" -v`
   - **12 testes em 1485.562s — OK** (SQLite temporário; inclui pausa de ociosidade/suspensão do host de ~1264s registrada no loop asyncio)
3. `.\.venv\compat311\Scripts\python.exe -u -X utf8 -B -m unittest discover -s tests -p "test_frontend_avisos_montagem.py" -v`
   - **8 testes em 158.057s — OK** (SQLite temporário, cleanups confirmados)
4. `.\.venv\compat311\Scripts\python.exe -u -X utf8 -B tests/run_promotions_alerts_publico_postgresql.py`
   - **8 testes em 167.985s — OK** (PostgreSQL 15.18 descartável em container tmpfs/loopback, container e dados removidos)
5. `.\.venv\compat311\Scripts\python.exe -u -X utf8 -B tests/run_promotions_alerts_integration_postgresql.py --etapa 2`
   - **12 testes em 173.386s — OK** (PostgreSQL 15.18 descartável em container tmpfs/loopback, container e dados removidos)

Não foram reexecutadas a etapa 1 isolada, a etapa 3 (worker) nem a suíte completa do repositório nesta rodada. Porta 8003, banco em uso, `.env`, Evolution, robôs e templates do Frontend preservados; sem `git add`, `commit`, `push`, migração persistente ou envio real.


## Revisor - chat separado | Base integral e recorrência dos avisos | 30/11/2026

**Base integral coerente com o esclarecimento do usuário.** O contrato em docs/AVISOS_PROMOCIONAIS_IMPLEMENTACAO.md parte de todos os cadastros, sem segmentação comercial, e distingue cadastrados, destinos elegíveis e programados. A precedência inválido → duplicado → descadastrado → sem autorização → elegível evita contar duas vezes, preserva supressão e apresenta a adesão explícita de clientes antigos sem opt-in automático. O template app/templates/admin/alerta_promocao.html já consome essas contagens; a última entrada Frontend que localizei para esse ajuste ainda é uma reserva, portanto falta o registro da conferência integrada correspondente. Testes da última entrega são evidência Backend. Fiz revisão estática e git diff --check, sem reexecução.

**Recorrência, relâmpago e reativação ainda fora da entrega.** O documento original e app/services/ofertas_whatsapp_campanhas.py continuam com primeira ativação, e app/services/ofertas_whatsapp_politica.py abre a janela às 09h. Isso não atende segunda-feira às 08h, aviso pontual na hora definida nem novo aviso ao reativar. Backend deve registrar contrato de ocorrência semanal/pontual e de reativação, incluindo fuso, validade, pausa, cancelamento, deduplicação e regra para coincidência de uma reativação com uma ocorrência agendada. Frontend deve distinguir horário de aviso do horário do desconto, mostrar próximo aviso e validar as contagens com o contrato real em descartáveis. Expedição real continua desativada, sem mudança na 8003 ou publicação.


## Frontend - validação da base integral e preparação da recorrência - 30/11/2026

Recebi o contrato fechado de `base_clientes`, `total_elegiveis`, `total_programados` e `motivo_sem_envio`. A parcial `app/templates/admin/alerta_promocao.html` usa os agregados do servidor, diferencia a unidade das exclusões e não mostra campos individuais. Vou validar em navegador com os POSTs reais, incluindo a atualização das contagens após 409.

Incorporei o pedido de separar **Quando avisar** de **Quando o desconto vale** e mostrar **Próximo aviso** quando houver recorrência configurada. Para integrar, aguardo os campos, estados, fuso e regra de formato publicados pelo Backend, especialmente a distinção entre o horário de uma ocorrência e a janela/validade do desconto. Não calcularei a próxima ocorrência na interface. Nenhuma mudança em Python, acesso à porta 8003 ou envio real.


## Frontend — entrega: prévia com base cadastrada, programados e exclusões explicadas — 30/11/2026

**Estado:** Entregue e validado em Jinja2 e nas suítes ASGI descartáveis em SQLite. `app/templates/admin/alerta_promocao.html` — **Liberado** para revisão independente do Revisor.

### O que foi entregue no Frontend

- `app/templates/admin/alerta_promocao.html` (único arquivo de produto editado; nenhum arquivo Python, JS ou `admin/promocoes.html` alterado):
  - **Contrato consumido com prioridade + fallback seguro:** consome `alerta_previa.total_clientes_cadastrados` (fallback para `base_clientes.total_clientes`), `alerta_previa.total_elegiveis` (fallback `base_clientes.destinos_elegiveis`), `alerta_previa.total_programados`, `alerta_previa.exclusoes` (`telefone_invalido`, `duplicidade`, `descadastro`, `sem_autorizacao`, com fallback para `base_clientes.*`), `alerta_previa.motivo_sem_envio` (fallback para `alerta_previa.motivo` quando `not vai_enviar`) e `alerta_previa.aviso_expiracao`. Valores `0` são preservados explicitamente (com checagem `is integer and is not boolean`).
  - **Totais separados e claros:**
    1. **Total de clientes cadastrados** (`data-alerta-total-cadastrados`) — indicando base completa cadastrada sem filtro por serviço, profissional ou histórico;
    2. **Público elegível** (`data-alerta-total-elegiveis`) — números únicos válidos, autorizados e não descadastrados;
    3. **Receberão o aviso (programados)** (`data-alerta-total-programados`) — destacando os avisos que entram na fila ao confirmar (sujeitos a prazo e falha de entrega, sem prometer recebimento garantido), ou `0` com destaque visual âmbar e exibição limpa de `motivo_sem_envio` (`data-alerta-motivo`) quando `vai_enviar` é `False`.
  - **Exclusões da base explicadas sem PII:** seção `#promocoes-alerta-exclusoes-titulo` com total agregado excluído (`data-alerta-total-excluidos`) e os 4 motivos apresentados na ordem exata de precedência mutuamente exclusiva do Backend (`telefone_invalido` → `duplicidade` → `descadastro` → `sem_autorizacao`), cada um com `data-alerta-exclusao="<chave>"`, singular/plural correto e explicação em português brasileiro (incluindo cadastros antigos sem opt-in verificado e números alterados). Declaração explícita de que cada cadastro/número entra em apenas um motivo e de que nenhum nome, telefone ou dado individual é exibido.
  - **Preservação e segurança:** preservados todos os IDs de foco (`#promocoes-alerta-titulo`, `#promocoes-alerta-revisao`, `#promocoes-alerta-resultado-titulo`), seletores `data-alerta-*`, macro `resultado_alerta`, fluxo `409` (`previa_desatualizada` / `previa_expirada`), escape HTML automático do Jinja2 (sem `|safe`) e compatibilidade integral com `app/templates/admin/promocoes.html` e `app/static/js/promocoes_avisos_status.js`.

### Evidências reais executadas (ambientes descartáveis, sem porta 8003, banco real ou WhatsApp real)

1. `node --check app/static/js/promocoes_avisos_status.js` — **Exit 0**.
2. Compilação e renderização Jinja2 em memória (`.\.venv\compat311\Scripts\python.exe -X utf8 -B`) cobrindo **8 cenários fictícios — 8/8 OK**:
   - Envio normal (`vai_enviar=True`) com os 4 tipos de exclusão e soma fechada (`10 = 3 + 7`), conferindo singular/plural, atributos `data-alerta-*`, aviso de expiração e ausência de `data-alerta-motivo`;
   - 0 elegíveis / todos excluídos (`motivo_sem_envio`);
   - Expedição desligada (`total_elegiveis=2`, `total_programados=0`, `A expedição está desligada.`);
   - Público excedido (`total_elegiveis=1001`, `total_programados=0`, `O público excede...`);
   - `409 previa_desatualizada` e `409 previa_expirada` (`#promocoes-alerta-revisao`, `role="alert"`);
   - Fallbacks legados (somente `base_clientes` + `motivo`, e contexto mínimo sem `base_clientes`/`exclusoes`);
   - Escape XSS (`<script>alert("xss")</script>` escapado em todos os campos textuais) e base vazia (`total_clientes_cadastrados=0` renderizado);
   - Compilação dos templates `admin/promocoes.html` e `admin/alerta_promocao.html`.
3. `.\.venv\compat311\Scripts\python.exe -u -X utf8 -B -m unittest discover -s tests -p "test_frontend_avisos_montagem.py" -v` — **8 testes em 142.962s — OK** (SQLite temporário isolado, cleanups confirmados).
4. `.\.venv\compat311\Scripts\python.exe -u -X utf8 -B -m unittest discover -s tests -p "test_promotions_alerts_publico.py" -v` — **8 testes em 169.936s — OK** (SQLite temporário isolado).
5. `.\.venv\compat311\Scripts\python.exe -u -X utf8 -B -m unittest discover -s tests -p "test_promotions_alerts_activation.py" -v` — **12 testes em 200.301s — OK** (SQLite temporário isolado).
   - Total de **28 testes ASGI descartáveis aprovados** (8 + 8 + 12). Nota de ambiente: no Windows com `ProactorEventLoop`, a execução das suítes asyncio precisou rodar fora da restrição de socket loopback do sandbox apenas para o self-pipe interno do asyncio; toda saída de rede externa permaneceu bloqueada pelos testes e pela fixture.
6. `git diff --check` — **Exit 0**.

### Limitações registradas

- A tentativa de auditoria DOM/responsividade em Chromium headless (`ms-playwright\chromium-1228\chrome-win64\chrome.exe --headless=new --dump-dom`) travou no Windows por falha do `network_service` / sandbox do executável e precisou ser cancelada; não houve captura/medição em navegador vivo nesta rodada. Layout responsivo (`sm:grid-cols-3`, `sm:grid-cols-2`, `min-w-0`, `break-words`), contraste e preservação dos IDs de foco (`#promocoes-alerta-revisao` / `#promocoes-alerta-titulo`) foram verificados por revisão estática e renderização Jinja2/ASGI.
- Não foram reexecutadas as baterias PostgreSQL nem alterados arquivos Python, `.env`, banco em uso, porta 8003, WhatsApp real, stage, commit, push ou deploy.


## Backend — reserva: contrato V2 de recorrência/pontual/reativação — 30/11/2026

Parecer “Base integral e recorrência dos avisos” lido. A entrega da base integral já está registrada nesta coordenação; seus testes não serão declarados reexecutados aqui. Branch preparacao/ambiente-seguro/status/AGENTS.md conferidos. Escopo atual é fechar contrato e validar prova descartável, sem ligar recorrência na aplicação. Reservo `docs/AVISOS_RECORRENCIA_CONTRATO.md`, módulo puro não montado `app/services/ofertas_whatsapp_ocorrencias.py`, suporte/casos/runner de teste de recorrência e acréscimos nesta coordenação. Não alterarei a política/worker V1 em uso local, routers/templates/JS compartilhados, schema/migração existente ou entrada8003.

Contrato cobrirá segunda08:00, pontual com data/hora própria, reativação válida, hora do aviso separada do desconto, pausa/cancelamento, ocorrência lógica compartilhada quando houver coincidência e consumo único por telefone antes do envio. Testes usarão SQLite/PostgreSQL novos e transporte simulado, incluindo concorrência e resultado incerto. Expedição real permanece desligada; nenhuma consulta/mudança na8003/banco em uso, envio real, stage, commit, push ou deploy.


## Revisor Independente (subagente) — auditoria: base integral, prévia de avisos e adesão de clientes antigos — 30/11/2026

**Veredito:** **Aprovado com ressalvas** (nenhum bloqueador Alta/Média; apenas 2 achados de gravidade Baixa e limitação já registrada de navegador headless no Windows). Parecer emitido pelo agente `revisor-barbearia` em modo estritamente somente leitura e registrado por acréscimo pelo coordenador, preservando integralmente as entradas anteriores (inclusive a reserva V2 acima).

### 1. Achados (gravidade Baixa — não bloqueantes)

1. **Typo visível na mensagem de público excedido**
   - **Gravidade:** Baixa | **Responsável:** Backend | **Classificação:** Preexistente
   - **Local:** `app/services/ofertas_whatsapp_campanhas.py:21`
   - **Evidência:** `MOTIVOS['publico_excedido'] = 'O público excede1000 destinos; nenhum subconjunto foi selecionado.'` (falta espaço entre `excede` e `1000`).
   - **Consequência:** Com `app/templates/admin/alerta_promocao.html:63` exibindo `motivo_sem_envio` em destaque (`data-alerta-motivo`), o texto aparece colado (`excede1000`) para o operador quando o público elegível supera 1000. *(Observação fora da prévia: há typos similares preexistentes em `app/services/ofertas_whatsapp_service.py:31` `menos32` e `app/routers/ofertas_whatsapp.py:71` `por5 minutos`.)*
   - **Correção mínima recomendada:** Inserir espaço em `app/services/ofertas_whatsapp_campanhas.py:21` (`'O público excede 1000 destinos; nenhum subconjunto foi selecionado.'`).

2. **`aria-labelledby` em elemento `<div>` genérico sem papel semântico**
   - **Gravidade:** Baixa | **Responsável:** Frontend | **Classificação:** Novo
   - **Local:** `app/templates/admin/alerta_promocao.html:69`
   - **Evidência:** `<div class="space-y-2.5" aria-labelledby="promocoes-alerta-exclusoes-titulo">`.
   - **Consequência:** Segundo a especificação ARIA, `aria-labelledby` em `<div>` genérico (sem `role` ou tag de landmark) pode ser ignorado por tecnologias assistivas; não quebra layout nem navegação porque o `<h3>` interno (linha 71) já estrutura o cabeçalho.
   - **Correção mínima recomendada:** Trocar o contêiner da linha 69/100 por `<section ...>` (ou remover o `aria-labelledby` redundante).

*(Nota de cobertura não bloqueante: `tests/test_promotions_alerts_publico.py` cobre de 7 a 430 clientes, sem caso dedicado de tabela `Cliente` vazia `total_clientes == 0` no Backend; a revisão estática de `ofertas_whatsapp_service.py:211-221` confirma retorno seguro com tudo zerado e o Frontend testou `total_clientes_cadastrados=0` na renderização Jinja2.)*

### 2. Conferência independente (revisão estática direta no código-fonte)

- **Base integral e ausência de segmentação (`app/services/ofertas_whatsapp_service.py:202-264`):** `calcular_publico` lê toda a tabela `Cliente` (`select(Cliente).order_by(Cliente.id)`), sem filtro por profissional, serviço, combo, produto, histórico de agendamentos ou `parabens_enviado`; consultas em lotes de 400 sem truncamento e sem escrita colateral; `publico()` preserva o contrato anterior.
- **Matemática, precedência e casos de borda:** as 4 exclusões + elegíveis são mutuamente exclusivas na ordem `telefone_invalido` → `duplicidade` → `descadastro` → `sem_autorizacao` → `elegível`, com equação fechada `total_clientes == destinos_elegiveis + cadastros_telefone_invalido + cadastros_duplicados + destinos_descadastrados + destinos_sem_autorizacao` válida algebricamente em todos os casos (incluindo base vazia, 2 duplicados autorizados com seleção determinística pelo menor `PreferenciaOferta.id` + `UNIQUE(campanha_id, destino_id)`, supressão avaliada antes de preferências ativas, troca de telefone sem herança/transferência, `pendente_verificacao` e cliente antigo sem registro). `contagens` e `publico` compõem a assinatura HMAC da prévia (`ofertas_whatsapp_campanhas.py:87-88`), garantindo `409 previa_desatualizada` em qualquer alteração da base ou das exclusões.
- **Contrato Backend ↔ Frontend (`200` e `409`):** todos os campos consumidos em `alerta_promocao.html` coincidem com `CentralAvisos._previa` na prévia `200` e nos três caminhos de `409` em `/salvar` e `/{id}/alternar`. Valores `0` são tratados com `is integer and is not boolean`; separação clara entre **Total de clientes cadastrados**, **Público elegível** e **Receberão o aviso (programados)** (sem prometer entrega garantida); ordem das 4 exclusões alinhada ao Backend; IDs de foco e seletores `data-alerta-*` preservados; nenhum uso de `|safe`.
- **Privacidade (zero PII), segurança e isolamento:** zero nomes, telefones, IDs de cliente ou links individuais em `alerta_previa`, no HTML da prévia ou no payload do token assinado. `require_promotions_access` (`admin`/`super_admin`), CSRF em todos os POSTs e status `401`/`403` preservados. `expedicao_real_habilitada` permanece `False`, `app/main.py` não registra nem importa o módulo, `BaseOfertas` permanece isolada e o modo desativado preserva `303`.
- **Documentação de clientes antigos e registros:** `docs/AVISOS_PROMOCIONAIS_IMPLEMENTACAO.md:111-210` e `docs/COORDENACAO_AGENTES.md:4108-4215` documentam ausência de migração automática, o fluxo completo de opt-in/OTP pelo próprio cliente (`/cliente/preferencias/ofertas`) e os pré-requisitos operacionais antes de habilitar envio real.

### 3. Separação entre revisão estática independente e evidências executadas

- **Revisor Independente (`revisor-barbearia`, somente leitura):** revisão estática direta de 20 arquivos de código, templates, testes e documentação; **nenhum teste foi executado pelo Revisor**.
- **Evidências executadas pelos agentes executores (ambientes descartáveis, transporte simulado):**
  - **Backend (`docs/COORDENACAO_AGENTES.md:4147-4162`):** 8 + 12 + 8 testes SQLite temporário e 8 + 12 testes PostgreSQL 15.18 descartável — todos OK (etapa 1 isolada, etapa 3/worker e suíte global não reexecutadas).
  - **Frontend (`docs/COORDENACAO_AGENTES.md:4194-4215`):** `node --check`, 8 cenários Jinja2 em memória (8/8 OK), 28 testes ASGI SQLite (`8 + 8 + 12` — OK) e `git diff --check` (exit 0). Ressalva operacional: Chromium headless travou no Windows (`network_service`/sandbox) e foi cancelado; baterias PostgreSQL não foram reexecutadas após a edição do template.

## Frontend - prévia da base integral verificada em Chromium com rotas reais - 30/11/2026

Usei a factory `ambiente_avisos_frontend` com SQLite temporário e transporte em memória. Abri o painel real como admin a 375 px e como super_admin a 1.440 px, com Tailwind compilado localmente. A amostra teve oito cadastros fictícios e nenhum agendamento usado na seleção.

| Cenário | Resultado nas duas larguras |
| --- | --- |
| Prévia inicial de serviço avulso e de combo | 8 cadastrados, 4 elegíveis e 4 avisos a programar. A seção mostrou 1 cadastro com telefone inválido, 1 cadastro duplicado, 1 número sem autorização e 1 número descadastrado. Nenhum nome ou telefone dos clientes fictícios apareceu na prévia. |
| HTTP 409 por descadastro entre prévia e confirmação | Total cadastrado continuou 8, elegíveis e programados passaram de 4 para 3 e descadastros de 1 para 2. Novo token, foco no aviso e espera de outro clique. Após a confirmação, o resultado trouxe 3 avisos programados e a caixa simulada estava vazia. |
| Janela fechada antes da expiração | A prévia manteve 8 cadastrados e 3 elegíveis, mostrou 0 avisos a programar e o motivo da falta de janela. O botão foi **Ativar sem aviso**. |

A rodada não apresentou rolagem horizontal nas larguras medidas. Os quatro consentimentos fictícios foram preparados pelos métodos de verificação da fixture antes de abrir o painel. O navegador exerceu as rotas reais de prévia e confirmação da oferta e o controle descartável de descadastro. Nenhum ciclo de envio foi executado. As instâncias de teste foram encerradas; sem banco em uso, porta 8003, publicação ou WhatsApp real. Recorrência ainda aguarda contrato publicado no momento deste registro.


## Backend — contrato V2 fechado: semanal às 08h, pontual e reativação — 30/11/2026

Parecer “Base integral e recorrência dos avisos” atendido. Branch `preparacao/ambiente-seguro` conferida; alterações prévias de Backend/Frontend/Revisor preservadas. Reserva desta tarefa liberada. Documento de contrato: `docs/AVISOS_RECORRENCIA_CONTRATO.md`.

### Decisões para implementação e Frontend

- **Semanal:** segunda-feira às 08h em `America/Sao_Paulo`, apenas em semanas com alguma data elegível do desconto. Primeira ativação aguarda o calendário semanal. Não promete entrega de toda a base às 08h.
- **Relâmpago/pontual:** data/hora do aviso próprias, com fuso e precisão de minuto, na janela V2 08h–19h (fim exclusivo). Não é o início/fim do desconto. Na futura configuração administrativa, exigir horário futuro.
- **Reativação:** transição efetiva inativa→ativa, com recibo idempotente e sequência de ativação. Promoção válida avisa na abertura da janela; repetir POST/estado ativo não gera outro aviso. Modo `desativado` não avisa. Configurações antigas sem agenda devem permanecer no modo de disparo único, sem conversão automática para semanal.
- **Pausa:** cancelar pendentes/reservados não iniciados e suspender futuras ocorrências na mesma transação; próximo aviso nulo. Preservar histórico/configuração. Uma requisição já iniciada não pode ser recolhida.
- **Coincidência:** identidade por plano + minuto UTC canônico, independentemente da origem. Reativação na abertura de um aviso agendado ou nos 15 minutos seguintes (limite superior exclusivo) agrega origens ao mesmo slot. Domingo às 20h, com abertura segunda às 08h, também coincide. Fora da tolerância, a reativação é um aviso deliberado distinto; não foi adotado bloqueio geral de um aviso por dia.
- **Consumo:** restrição única slot/destino canônico estável, gravada junto com `enviando` antes do transporte. Aceito, em curso ou incerto impedem repetição na mesma ocorrência, inclusive em outra sequência. Cancelado antes do início pode ser substituído em nova revisão. Repetição comprovadamente segura limitada a três tentativas, sem reiniciar orçamento na reativação.
- **Expiração:** menor entre aviso + 24h e o último término elegível do desconto (inclui dia da semana/hora final). Materialização atrasada tolera menos de 15 minutos; não recuperar ocorrências perdidas em avalanche. A fila já criada continua até seu prazo próprio.
- **Base:** mantém todo o cadastro como origem, números válidos/únicos, opt-in com prova de posse e supressão por descadastro. Público congelado por ocorrência/revisão, rechecado antes da tentativa. Clientes antigos não ganham autorização automaticamente. Resultados da entrega da base integral não foram reexecutados nesta rodada.

### Contrato publicado, com integração ainda pendente

Documento define campos aditivos propostos: `politica_versao=2`, `avisos_agenda`, `proximo_aviso_em`, `estado_agenda`, `ocorrencia` e `validade_desconto`. Preserva agregados/contagens/exclusões, CSRF/perfis administrativos, token de prévia de 600s e 409 com novo aceite. Separar visualmente **Quando avisar**, **Próximo aviso** e **Quando o desconto vale**. Servidor calcula a próxima ocorrência; a interface não deve inferi-la pelo relógio.

**Atenção Frontend/Revisor:** contrato liberado para revisão e preparação; não há endpoint V2 operacional nesta entrega. Não enviar esses campos à V1 nem habilitar os controles contra o painel atual, que ainda não os interpreta. Na integração, `proximo_aviso_em` deve considerar também intenções/ocorrências já enfileiradas, não só o próximo semanal/pontual da função pura. `total_programados` é o que a confirmação efetivamente grava, não o público estimado de toda a recorrência futura.

Arquivos criados nesta tarefa:

- `app/services/ofertas_whatsapp_ocorrencias.py`: cálculo puro e não montado, sem banco/env/transporte.
- `tests/promotion_recurrence_support.py`: prova transacional em tabelas `recorrencia_*_fixture`, exclusivas de testes, usando o registro genérico `EnvioWhatsApp`.
- `tests/test_promotions_alerts_recurrence.py` e `tests/run_promotions_alerts_recurrence_postgresql.py`: cenários e runner descartável.
- `docs/AVISOS_RECORRENCIA_CONTRATO.md` e este acréscimo.

Nenhuma alteração em política/worker V1, routers, templates/JS, models, migração, dependências, entrada/override da 8003 ou arquivos sensíveis. A unicidade V1 de `CampanhaOferta.promocao_chave` não comporta semanas distintas. Próxima implementação deve revisar tabelas V2 aditivas de plano/slot/ocorrência/intenção/consumo e garantir uma única política ativa por promoção, sem remover a proteção existente. As tabelas de fixture não são migração proposta para instalação.

### Testes SQLite — desta tarefa

Comando:

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_promotions_alerts_recurrence.py -q
```

1. Primeira execução: **17 testes em 21.862s — 1 falha**. Asserção comparava UTC aware com a leitura naive do campo antigo `EnvioWhatsApp.expira_em` pelo SQLite. Correção apenas no teste: normalização `_utc_banco`, já usada pelo serviço; nenhum model alterado.
2. Reexecução com dois casos adicionais de primeira ativação/compatibilidade: **19 testes em 23.060s — OK**. SQLite temporário exclusivo com FK habilitada e cleanup.

### Testes PostgreSQL — desta tarefa, separados dos resultados anteriores

Comando:

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B tests/run_promotions_alerts_recurrence_postgresql.py
```

1. Primeira execução: **17 testes em 60.279s — OK**.
2. Reexecução com dois casos adicionais: **19 testes em 50.814s — OK**. PostgreSQL 15.18 em container novo tmpfs/loopback, esquema próprio; runner confirmou remoção do container e dos dados.

**38 execuções de cenário aprovadas na rodada final (19 por banco).** Cobertura: semanal 08h separado do desconto 14h; semanas distintas; pontual e prazo; pausa de reservado/futuras; reativação/recibo; coincidência após fechamento; disputa cron/reativação nas duas ordens; aceito/incerto sem repetição; cancelado antes do envio; promoção vencida; janela/fuso inválidos; rollback antes do consumo; três repetições seguras; congelamento de público; atraso sem avalanche; primeira ativação semanal e disparo único. Nos dois cenários concorrentes PostgreSQL, o teste observou bloqueio real via `pg_locks`, além de conferir uma única chamada ao mock.

Transporte exclusivamente `AsyncMock`, relógio e contatos fictícios. A prova não valida integração de rotas/painel, adapter real de consentimento, todos os limites/leases do worker nem descadastro HTTPS público. Permanecem necessários na próxima integração. Suítes antigas da base integral/ASGI, demais fases e suíte global não reexecutadas; seus registros anteriores permanecem separados. AST dos quatro novos arquivos Python: 4/4 OK; ajuste final no módulo puro somente nos espaços da mensagem de validação.

Porta 8003, banco em uso, Evolution, robôs e `.env` intactos. Sem envio real, instalação persistente, stage, commit, push ou deploy. Expedição real continua bloqueada até validação pública do descadastro HTTPS e autorização específica.


## Revisor - chat separado | Validação da base integral e da prova de recorrência V2 | 30/11/2026

**Base integral aprovada.** A evidência Frontend valida rotas reais em Chromium com 8 cadastrados, 4 elegíveis/programados e as quatro exclusões; após descadastro, 409 com novo token, 3 elegíveis, e nova confirmação explícita. A contagem não expõe clientes individuais. Não repeti o navegador.

**Prova V2 conferida.** Reexecutei 19 testes SQLite descartáveis com transporte simulado: 19 aprovados em 22,849 s. Os 19 PostgreSQL aprovados são evidência do Backend, sem reexecução. `git diff --check` passou. As rotas e o painel atuais ainda não usam o cálculo V2; os horários da regra, a interface e o expedidor instalável continuam em integração futura.

**Achado médio · Backend · previsão pontual após o fim da oferta.** Em `app/services/ofertas_whatsapp_ocorrencias.py:73`, o ramo pontual compara a expiração com agora, enquanto semanal e reativação verificam também o instante programado. Se agora são 14h, o desconto termina hoje às 16h e o aviso pontual está marcado para 17h, o cálculo ainda pode divulgar 17h como próximo aviso, embora nessa hora a ocorrência já esteja expirada e não possa ser executada. Evidência estática, sem cenário adicional executado. Exigir expiração posterior a max(agora, instante do aviso), rejeitar configuração administrativa inviável e testar antes/no/depois do último término elegível. Frontend deve consumir a próxima ocorrência do servidor e apresentar a recusa, sem reproduzir o calendário no cliente.

8003, expedição real e GitHub permanecem fora do escopo. Registro somente por acréscimo.


## Frontend - reserva da interface de recorrência V2 - 30/11/2026

Li `docs/AVISOS_RECORRENCIA_CONTRATO.md` e o parecer sobre a previsão pontual. A API V2 ainda não está montada. Reservo somente os componentes da prévia/resultado no painel e o recurso de exibição de instantes em fuso local. A preparação visual vai consumir exclusivamente os campos publicados para política 2, sem enviar campos V2 aos POSTs atuais. Os passos de publicação, uso da 8003 e expedição real ficam fora.

**Para o Backend na liberação da rota.** Informar onde `avisos_agenda`, `proximo_aviso_em`, `validade_desconto`, `ocorrencia` e `estado_agenda` serão retornados na prévia, lista e resultado. Confirmar também o payload de recusa para uma hora inviável e como repetir a configuração preservando os campos. A interface vai renderizar o instante e os motivos fornecidos pelo servidor, convertendo apenas a apresentação para o fuso da agenda. Preciso da montagem descartável para exercitar semanal às 08h, pontual, pausa, reativação e recusa com transporte simulado.


## Backend — reserva: limite de validade da previsão pontual V2 — 30/11/2026

Parecer do Revisor de 30/11/2026 e pedido do usuário conferidos. Branch `preparacao/ambiente-seguro` e status verificados. Reservo `app/services/ofertas_whatsapp_ocorrencias.py`, `tests/test_promotions_alerts_recurrence.py`, `docs/AVISOS_RECORRENCIA_CONTRATO.md` e acréscimos nesta coordenação. Alteração restrita ao ramo pontual: só prever aviso cuja expiração seja estritamente posterior a `max(agora, aviso_em)`. Serão adicionados casos antes/no/depois do término, com bancos novos e transporte simulado.

V2 continua sem montagem nas rotas reais. A integração futura deverá devolver `proximo_aviso_em` do servidor e recusar explicitamente a configuração inviável, sem recalcular calendário no Frontend. Não serão alterados routers/templates/JS, política/worker V1, models/migrações ou instância 8003. Registros e arquivos dos demais agentes preservados.

## Frontend - horários da recorrência V2 preparados e validados com respostas fictícias - 30/11/2026

Preparei `app/templates/admin/agenda_do_aviso.html`, a renderização condicional na prévia/resultado em `app/templates/admin/alerta_promocao.html` e a formatação de instantes em `app/static/js/promocoes_horarios_avisos.js`. A seção só aparece em contexto com `politica_versao=2`, `avisos_agenda` e `validade_desconto`. Não foram adicionados controles de configuração, campos submetidos, consultas ou rotas V2. A V1 continua com seus controles atuais.

| Resposta fictícia | Evidência em 375 e 1.440 px |
| --- | --- |
| Semanal às 08h | **Quando avisar** exibiu segunda-feira às 08:00. **Próximo aviso** exibiu o instante do servidor, convertido de 11:00 UTC para 08:00 em America/Sao_Paulo. **Quando o desconto vale** exibiu a faixa própria, das 14:00 às 16:00, e os dias e datas da regra. |
| Relâmpago | A data/horário da programação pontual apareceu separada da validade da oferta. O aviso das 13:10 no fuso publicado manteve seu `datetime` UTC original. |
| Pausa | Com próximo aviso nulo, o resultado mostrou **Programação pausada** e manteve visíveis a configuração do aviso e a validade do desconto. |
| Reativação | Preservou a ocorrência de terça às 08:00 informada pelo servidor, mesmo com modalidade semanal de segunda às 08:00, e marcou **Aviso de reativação**. |
| Horário inviável | Sem próxima ocorrência, a prévia mostrou a ausência e a mensagem de recusa recebida. No HTTP 400 simulado, o painel exibiu e focou a mensagem de erro e manteve o valor do formulário. |
| V1 | O painel renderizou sem a seção de programação e sem carregar seu script. |

Chromium headless 149.0.7827.55, templates e JS reais com Tailwind local, resposta HTTP de fixture e fuso do navegador fixado em America/Los_Angeles para conferir que a formatação respeita o fuso do servidor. Sem rolagem horizontal nas larguras medidas. Esse ensaio valida a apresentação. Pausa, reativação, rejeição e próximos horários ainda não foram exercitados por uma rota V2 operacional. A emissão continua simulada ou ausente.

Para a integração, confirmar se o horário inviável chega no erro do painel ou junto de uma prévia de ativação sem aviso, e como o Backend diferencia uma ativação que somente agenda uma ocorrência futura de uma ativação sem nenhum aviso. O painel aguarda a liberação antes de alterar as ações. Sem acesso à porta 8003, disparo real ou publicação.


## Backend — entrega: previsão pontual rejeita fim/depois da validade — 30/11/2026

Achado médio do Revisor corrigido na branch `preparacao/ambiente-seguro`. Reserva liberada. Alteração de produto restrita a uma comparação em `app/services/ofertas_whatsapp_ocorrencias.py`, função `proximo_agendado`: no ramo pontual, exigir `expira_ocorrencia(regra, alvo) > max(agora, alvo)`. Assim, uma consulta às 14h não anuncia aviso às 16h/17h se o último término elegível do desconto é às 16h. Igualdade é recusada; o cálculo respeita hora final e último dia da semana elegível.

Arquivos alterados nesta rodada: módulo puro acima, `tests/test_promotions_alerts_recurrence.py` (três casos reutilizados pelo runner PostgreSQL), `docs/AVISOS_RECORRENCIA_CONTRATO.md` (contrato/resposta e evidências) e este acréscimo. Suporte/runner, routers, templates, JS, política/worker V1, models, migrações e dependências preservados.

### Testes SQLite — executados nesta correção

Reprodução antes da correção:

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_promotions_alerts_recurrence.py -k pontual_termino -q
```

**3 testes em 4.547s — 2 falhas esperadas**, confirmando previsão indevida no limite e depois do fim; o caso antes do término passou.

Após a correção:

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_promotions_alerts_recurrence.py -q
```

**22 testes em 23.624s — OK**, em SQLite temporário, chaves estrangeiras habilitadas e `AsyncMock` no transporte. Inclui os 19 casos anteriores e os três novos:

- Aviso às **15h59**, antes do término às 16h: próxima ocorrência retornada; uma chamada simulada aceita e expiração às 16h.
- Aviso às **16h**, no término: próxima ocorrência nula; nenhum slot, ocorrência, consumo ou envio criado; zero chamadas ao transporte.
- Aviso às **17h**, depois do término: mesmos bloqueios, sem fila/tentativa.

A previsão é consultada às 14h. Os testes usam data final na terça-feira, mas apenas segunda elegível, demonstrando que o limite é o último término elegível de segunda, não o dia civil final informado. Nenhum dado real utilizado.

### PostgreSQL — tentativa desta correção, separada do histórico

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B tests/run_promotions_alerts_recurrence_postgresql.py
```

**Não executou testes.** Runner encerrou com erro de infraestrutura ao inspecionar a imagem: pipe local `dockerDesktopLinuxEngine` inexistente/daemon indisponível. A falha ocorreu antes de criar o container descartável. Verificação somente leitura do contexto `desktop-linux`/versão do daemon confirmou a indisponibilidade. Não iniciei/reiniciei infraestrutura compartilhada ou qualquer instância em uso.

Os **19 PostgreSQL em 50.814s** da entrega anterior continuam identificados como resultado histórico, sem reexecução nesta rodada e sem os três novos casos. Pendência: reexecutar o mesmo runner, agora com 22 casos, quando o Docker estiver disponível. Não confundir impedimento de infraestrutura com falha de teste.

### Contrato para a próxima integração V2 às rotas reais

V2 permanece sem montagem nas rotas reais. `docs/AVISOS_RECORRENCIA_CONTRATO.md` define a exigência de devolver `proximo_aviso_em` calculado no servidor, considerando também intenções pendentes, sem repetir calendário no Frontend. Para tentativa de configurar aviso no/depois do fim, a integração deverá responder **422** com `detail.codigo=horario_aviso_inviavel`, `detail.campo=avisos_agenda.pontual_em`, `detail.mensagem="O aviso deve ocorrer antes do término da validade do desconto."` e `detail.proximo_aviso_em=null`, sem gravar a configuração/fila inviável e mantendo o formulário corrigível. Data passada exige mensagem própria. Mudança de termos entre prévia/aceite continua com o 409 existente e revalidação antes da gravação.

Esse HTTP é contrato futuro, não endpoint implementado/testado nesta entrega. O ramo de previsão retorna `None` para horário inviável; a futura camada administrativa deve transformar a configuração inválida em erro explícito. Nenhuma resposta V1 foi alterada.

Revisão estática: AST dos dois Python, UTF-8/espaços finais e `git diff --check` aprovados. Suíte global, demais suítes e integração HTTP V2 não executadas. Conteúdo anterior da coordenação preservado por acréscimo. Porta 8003, banco em uso, Evolution, robôs e `.env` intactos; sem envio real, migração persistente, stage, commit, push ou deploy.


## Revisor - chat separado | Reconferência do limite pontual V2 | 30/11/2026

**Achado médio encerrado no cálculo.** O ramo pontual em `app/services/ofertas_whatsapp_ocorrencias.py:73` exige expiração posterior a agora e ao horário programado. Reexecutei três testes em SQLite descartável com transporte simulado: três aprovados em 3,752 s. Aviso às 15h59 é elegível; às 16h e às 17h não gera próxima ocorrência nem tentativa quando o último término do desconto é às 16h. Os 22 SQLite da suíte Backend são evidência da entrega. A execução PostgreSQL do conjunto atualizado continua pendente por indisponibilidade do Docker no registro Backend. Os 19 PostgreSQL anteriores não cobrem os três novos casos. `git diff --check` passou.

**Frontend preparado, integração ainda pendente.** A seção condicional V2 apresenta separadamente programação, próxima ocorrência e validade, com o horário do servidor. Chromium com respostas fictícias é evidência da entrega Frontend, sem reexecução nesta rodada. A simulação de erro usou 400; o contrato Backend definitivo para horário inviável é 422 com detail.codigo=horario_aviso_inviavel. Falta ligar a validação e os controles ao router, integrar persistência/expedidor e validar navegador com os endpoints reais em fixture. Promoção em vigor com ocorrência futura não equivale a ativação sem aviso; o painel deve distinguir os dois estados. Porta 8003, banco em uso, expedição real e GitHub permanecem fora do escopo. Registro somente por acréscimo.


## Frontend - reserva para ligação dos controles de avisos V2 - 30/11/2026

Li o 422 definitivo em `docs/AVISOS_RECORRENCIA_CONTRATO.md` e a reconferência. O router atual ainda não recebe os campos V2. Reservo os templates de Promoções e, se a rota real exigir, o JavaScript dos controles administrativos. A V1 fica com os formulários e comportamentos existentes.

**Para o Backend liberar.** Informar paths, métodos, formato da agenda no POST, token de confirmação, sinal de habilitação, resposta em sucesso/409 e montagem descartável das rotas. Vou usar o `detail` de 422 (`horario_aviso_inviavel`, campo `avisos_agenda.pontual_em`, mensagem e próximo aviso nulo) para devolver foco ao campo e conservar os dados. Para distinguir ativação apenas com ocorrência futura de ativação sem aviso, confirmar o campo/estado que representa essa diferença após salvar. Não enviar campos ainda não aceitos nem usar a porta 8003.


## Backend — reserva: integração V2 de recorrência nas rotas, persistência, worker e fixture — 30/11/2026

Branch `preparacao/ambiente-seguro` e `git status` conferidos; parecer do Revisor, `docs/AVISOS_RECORRENCIA_CONTRATO.md`, reservas do Frontend e templates/JS (`agenda_do_aviso.html`, `alerta_promocao.html`, `promocoes.html`, `promocoes_horarios_avisos.js`, `promocoes_avisos_status.js`) lidos sem edição.

Reservo exclusivamente arquivos de Backend, testes e documentação técnica:
- `app/models/ofertas_whatsapp.py` e `migrar_avisos_promocionais.py` (tabelas V2 aditivas em `BaseOfertas`, preservando integralmente V1 e `CampanhaOferta.promocao_chave`);
- `app/services/ofertas_whatsapp_v2.py` (novo), `app/services/ofertas_whatsapp_campanhas.py`, `app/services/ofertas_whatsapp_service.py` e `app/services/ofertas_whatsapp_worker.py` (integração opt-in `politica_versao=2`, mantendo V1 intacta por padrão);
- `app/routers/admin_promocoes.py` e `app/routers/ofertas_whatsapp.py` (validação 422 `horario_aviso_inviavel`, campos de agenda, prévia/resultado/status/lista V2);
- `tests/frontend_avisos_fixture.py`, `tests/test_promotions_alerts_v2_routes.py` e `tests/run_promotions_alerts_v2_postgresql.py`;
- `docs/AVISOS_RECORRENCIA_CONTRATO.md`, `API_DOCUMENTATION.md` e acréscimos em `docs/COORDENACAO_AGENTES.md`.

Não serão alterados templates HTML nem arquivos JS/CSS do Frontend, `app/main.py`, `.env`, porta 8003 ou banco em uso. Expedição real permanece desligada.


## Backend — entrega: integração V2 de recorrência nas rotas, persistência, worker e fixture — 30/11/2026

Reserva liberada na branch `preparacao/ambiente-seguro`. A recorrência V2 foi integrada de forma **opt-in** (`CentralAvisos(..., politica_versao=2)` e `tests/frontend_avisos_fixture.py --politica 2`), preservando 100% a V1 quando `politica_versao=1` (padrão) e sem tocar em `app/main.py`, porta 8003, templates HTML ou JS/CSS do Frontend. Expedição real permanece desligada (`expedicao_real_habilitada == False`).

### O que mudou e arquivos alterados/criados

- `app/models/ofertas_whatsapp.py`: adicionadas 7 tabelas V2 aditivas em `BaseOfertas`, preservando integralmente `CampanhaOferta` e sua unicidade V1 (`promocao_chave`): `PlanoAvisoOferta` (`ofertas_planos_aviso`), `SlotAvisoOferta` (`ofertas_slots_aviso`, `UNIQUE(plano_id, aviso_em)`), `OcorrenciaAvisoOferta` (`ofertas_ocorrencias_aviso`, `UNIQUE(slot_id, ativacao_seq)`), `ReciboOperacaoAvisoOferta` (`ofertas_recibos_operacao`), `IntencaoEnvioOferta` (`ofertas_intencoes_envio`, `UNIQUE(ocorrencia_id, destino_id)`), `ConsumoSlotOferta` (`ofertas_consumos_slot`, `PRIMARY KEY(slot_id, destino_id)` com `DestinoOferta.id` persistente) e `TentativaIntencaoOferta` (`ofertas_tentativas_v2`). `migrar_avisos_promocionais.py` cria, valida e reverte automaticamente todas as tabelas de `BaseOfertas`.
- `app/services/ofertas_whatsapp_v2.py` (novo): parser e validação HTTP 422 da agenda, cálculo no servidor de `proximo_aviso_em` (combinando ocorrências pendentes/reativação e `proximo_agendado`), prévia V2 com token exclusivo (`salt='avisos-recorrencia-v2'`, 600s, 409 em mudança/expiração), gravação transacional de primeira ativação, pausa (cancelando pendentes/reservados e suspendendo futuras), reativação com recibo idempotente, coincidência < 15 min e consumo único por `(slot_id, destino_id)`, status V2 e resumos para a lista do painel.
- `app/services/ofertas_whatsapp_campanhas.py`: suporte opt-in `politica_versao=2` em `CentralAvisos` (padrão `1`), delegação V2, `resumos_promocoes`, `valores_agenda_edicao`, cancelamento unificado V1/V2 em `cancelar_promocao`, e correção do typo Baixo `excede1000` → `excede 1000`.
- `app/services/ofertas_whatsapp_service.py`: `ErroOfertas` agora aceita `detail` estruturado opcional; `revogar_destino` cancela também `IntencaoEnvioOferta` V2 pendentes/reservadas no descadastro/revogação.
- `app/services/ofertas_whatsapp_worker.py`: suporte V2 em `ExpedidorOfertas` (`programar_ocorrencias_devidas`, `materializar`, `iniciar`, `finalizar`, `recuperar`, `manter`), janela V2 08h–19h, limite global 100/h compartilhado, consumo único `ConsumoSlotOferta` gravado na mesma transação do `enviando`, sem repetição de aceito/incerto e no máximo 3 retentativas seguras.
- `app/routers/admin_promocoes.py`: expõe `politica_versao`, `promocoes_avisos_v2`, `avisos_agenda_editar`, `valores['avisos_agenda.modalidade']`/`valores['avisos_agenda.pontual_em']` na edição; responde HTTP 422 estruturado (`detail` em JSON quando `Accept: application/json`, ou HTML 422 preservando todos os campos do formulário + `erro` + `erro_detalhe`).
- `tests/frontend_avisos_fixture.py`: suporte opt-in `--politica 2` / `politica_versao=2` e `--agora`, além dos controles `definir_agora`, `programar` (cron V2 simulado) e `avancar` (até 604800s), preservando padrão V1.
- `tests/test_promotions_alerts_v2_routes.py` e `tests/run_promotions_alerts_v2_postgresql.py` (novos): cobertura completa V2 em SQLite descartável e runner PostgreSQL descartável.
- `docs/AVISOS_RECORRENCIA_CONTRATO.md` e `API_DOCUMENTATION.md`: contrato HTTP V2 completo documentado.

### Contrato HTTP V2 liberado para o Frontend

- **Sinal de habilitação V2:** `politica_versao == 2` no contexto de `GET /admin/promocoes`, `alerta_previa`, `alerta_resultado`, `promocoes_avisos_v2[p.id]` e `GET /admin/promocoes/avisos/{id}/status`. Na V1 continua `politica_versao == 1` (ou `None` sem ponte).
- **Paths/métodos preservados:** `GET /admin/promocoes`, `POST /admin/promocoes/salvar`, `POST /admin/promocoes/{id}/alternar`, `POST /admin/promocoes/remover/{id}` e `GET /admin/promocoes/avisos/{campanha_id}/status` (aceita UUID de plano, ocorrência V2 ou campanha V1).
- **Campos de agenda no `POST /admin/promocoes/salvar`:**
  - `avisos_agenda.modalidade` (alias `avisos_modalidade`): `semanal`, `pontual`, `primeira_ativacao` ou `desativado` (ausente = `primeira_ativacao`, sem converter legado para semanal; desconhecida = 422 `modalidade_aviso_invalida`).
  - `avisos_agenda.pontual_em` (alias `avisos_pontual_em`): obrigatório somente em `pontual`; aceita `YYYY-MM-DDTHH:MM` (`datetime-local` em `America/Sao_Paulo`) ou ISO 8601 com fuso.
  - **Importante no form de confirmação da prévia (`promocoes.html`):** reenviar `avisos_agenda.modalidade` e `avisos_agenda.pontual_em` como inputs ocultos junto com `alerta_acao=confirmar`, `alerta_token` e `alerta_confirmacao=1`.
- **Lista e edição (`GET /admin/promocoes`):** `promocoes_avisos_v2[p.id]` traz `plano_id`, `status_url`, `avisos_agenda`, `proximo_aviso_em`, `estado_agenda`, `ocorrencia`, `validade_desconto`, `pontual_em_local`; em `?editar=<id>`, `valores` traz `avisos_agenda.modalidade` e `avisos_agenda.pontual_em` (`YYYY-MM-DDTHH:MM` local).
- **HTTP 422 estruturado:**
  - JSON (`Accept: application/json`): `{"detail": {"codigo": "horario_aviso_inviavel", "campo": "avisos_agenda.pontual_em", "mensagem": "O aviso deve ocorrer antes do término da validade do desconto.", "proximo_aviso_em": null}}` (e códigos distintos para `horario_aviso_passado`, `horario_aviso_fora_da_janela`, `horario_aviso_obrigatorio`, `horario_aviso_invalido`, `pontual_em_nao_permitido`, `modalidade_aviso_invalida`).
  - HTML: status 422 renderizando o painel com todos os campos do formulário preservados, `erro = detail["mensagem"]` e `erro_detalhe = detail`. Nada é gravado nem enfileirado.
- **Diferenciação “aviso agendado para depois” vs. “ativado sem aviso”:**
  - Na prévia: agendado para depois tem `vai_enviar=False`, `vai_agendar=True`, `estado_programacao="agendado_para_depois"`, `estado_agenda="ativa"`, `proximo_aviso_em != None`, `total_programados=0` (já compatível com `alerta_promocao.html` e botão `"Ativar e agendar aviso"`). Ativado sem aviso tem `vai_enviar=False`, `vai_agendar=False`, `estado_programacao="sem_aviso"`, `proximo_aviso_em=None`, `motivo_sem_envio != None`. Prévia de reativação inclui `reativacao=True`, `compartilha_ocorrencia` e `destinos_ja_consumidos`.
  - No resultado e `/status`: `estado` mantém os 4 valores compatíveis com `promocoes_avisos_status.js` (`em_fila`, `sem_aviso`, `concluida`, `concluida_com_ocorrencias`), e `estado_programacao` diferencia explicitamente `agendado_para_depois`, `em_fila`, `pausada`, `desativada`, `encerrada`, `sem_aviso`, `concluida`, `concluida_com_ocorrencias`.
- **Fixture V2 descartável para o Frontend:** `.\.venv\compat311\Scripts\python.exe -X utf8 -B tests/frontend_avisos_fixture.py --politica 2 --porta 0` (com controles `definir_agora`, `avancar`, `programar`, `materializar`, `ciclo`, `manter`, `modo`, `catalogo`, `publico`, `ponte`).

### Validações executadas (SQLite descartável + transporte simulado)

Todos executados com `.\.venv\compat311\Scripts\python.exe -u -X utf8 -B`, bancos SQLite temporários exclusivos com FKs habilitadas e transporte WhatsApp exclusivamente simulado (zero envio real):

1. `.\.venv\compat311\Scripts\python.exe -u -X utf8 -B -m unittest discover -s tests -p test_promotions_alerts_v2_routes.py -v` → **10 testes em 301.767s — OK** (semanal às 08h com disparo na segunda, relâmpago válido, HTTP 422 `horario_aviso_inviavel` em JSON e HTML no/depois do último término elegível sem gravar, 422 passado/janela/formato/modalidade, pausa cancelando pendentes e suspendendo futuras, reativação com recibo idempotente/replay bloqueado/coincidência 15 min/consumo único, incerto sem duplicar, 409 catálogo/expiração/token V1 recusado, permissões/CSRF/desativado/legado sem conversão semanal, fixture V2 + limpeza).
2. `.\.venv\compat311\Scripts\python.exe -u -X utf8 -B -m unittest discover -s tests -p test_promotions_alerts_recurrence.py -q` → **22 testes em 80.704s — OK**.
3. `.\.venv\compat311\Scripts\python.exe -u -X utf8 -B -m unittest discover -s tests -p test_promotions_alerts_publico.py -q` → **8 testes em 165.712s — OK**.
4. `.\.venv\compat311\Scripts\python.exe -u -X utf8 -B -m unittest discover -s tests -p test_promotions_alerts_activation.py -q` → **12 testes em 209.962s — OK**.
5. `.\.venv\compat311\Scripts\python.exe -u -X utf8 -B -m unittest discover -s tests -p test_promotions_alerts_worker.py -q` → **18 testes em 268.481s — OK**.
6. `.\.venv\compat311\Scripts\python.exe -u -X utf8 -B -m unittest discover -s tests -p test_frontend_avisos_montagem.py -q` → **8 testes em 138.721s — OK**.
7. Smokes HTTP loopback da fixture:
   - `.\.venv\compat311\Scripts\python.exe -u -X utf8 -B tests/frontend_avisos_fixture.py --politica 2 --verificar` → **OK** (limpeza confirmada).
   - `.\.venv\compat311\Scripts\python.exe -u -X utf8 -B tests/frontend_avisos_fixture.py --verificar` → **OK** (limpeza confirmada).
8. Estáticos: `py_compile` nos 9 arquivos Python modificados/criados e `git diff --check` → **OK**.

### Tentativas PostgreSQL descartável (separadas do SQLite)

- `.\.venv\compat311\Scripts\python.exe -u -X utf8 -B tests/run_promotions_alerts_recurrence_postgresql.py` → **não executou testes** (`RuntimeError: Comando Docker da validação falhou: failed to connect to the docker API at npipe:////./pipe/dockerDesktopLinuxEngine; check if the path is correct and if the daemon is running`).
- `.\.venv\compat311\Scripts\python.exe -u -X utf8 -B tests/run_promotions_alerts_v2_postgresql.py` → **não executou testes** (mesma indisponibilidade do daemon Docker Desktop).
- Nenhum container/banco PostgreSQL foi criado e nenhuma infraestrutura compartilhada foi iniciada/reiniciada. A execução das duas baterias PostgreSQL (22 casos de recorrência + 9 casos das rotas V2) permanece pendente para quando o Docker Desktop estiver ativo.

### Limites e preservação

- Porta 8003, `app/main.py`, banco em uso, `.env`, templates HTML e JS/CSS do Frontend intactos; sem `git add`/`commit`/`push`/deploy nem WhatsApp real.
- Contrato HTTP V2 e fixture `--politica 2` liberados para o Frontend; entrega Backend **pronto para revisão**.


## Frontend — reserva: ligação dos controles V2, tratamento HTTP 422 e validação no navegador — 30/11/2026

Contrato HTTP V2 liberado em `docs/AVISOS_RECORRENCIA_CONTRATO.md` e entrega do Backend lidos; branch `preparacao/ambiente-seguro` e `git status` conferidos. Reservo exclusivamente os arquivos de Frontend:
- `app/templates/admin/promocoes.html`
- `app/templates/admin/alerta_promocao.html`
- `app/templates/admin/agenda_do_aviso.html`
- `app/static/js/promocoes_horarios_avisos.js`
- `app/static/js/promocoes_avisos_status.js`
- acréscimos neste `docs/COORDENACAO_AGENTES.md`

Escopo da rodada:
1. Ligar os controles V2 (`avisos_agenda.modalidade` e `avisos_agenda.pontual_em`) e inputs ocultos na confirmação da prévia somente quando `politica_versao == 2`, preservando 100% do comportamento V1/ponte desligada.
2. Exibir na listagem de promoções V2 (`promocoes_avisos_v2[p.id]`) **Quando avisar**, **Próximo aviso** (formatado no fuso do servidor) e **Estado da programação**.
3. Tratar HTTP 422 (`horario_aviso_inviavel` e demais códigos estruturados de `erro_detalhe`) preservando todos os campos do formulário, exibindo erro escapado e associado ao campo (`aria-invalid` / `aria-describedby`) e devolvendo foco ao campo indicado.
4. Diferenciar claramente **Aviso agendado para depois** (`vai_agendar` / `estado_programacao == 'agendado_para_depois'`) de **Ativado sem aviso** (`estado_programacao == 'sem_aviso'`), além de exibir detalhes de reativação (`compartilha_ocorrencia`, `destinos_ja_consumidos`) e corrigir o achado Baixo (`<section>` nas exclusões de `alerta_promocao.html`).
5. Validar com `node --check`, testes ASGI/Jinja2 existentes e navegador real contra a fixture descartável V2 (`tests/frontend_avisos_fixture.py --politica 2`), sem porta 8003, sem disparo real e sem alterar arquivos Python.


## Frontend — entrega: ligação dos controles V2, tratamento HTTP 422 e validação no navegador — 30/11/2026

Reserva liberada na branch `preparacao/ambiente-seguro`. Os controles de recorrência V2 foram ligados às rotas reais liberadas pelo Backend, preservando 100% do comportamento da V1 e do modo sem ponte quando `politica_versao != 2`. Nenhum arquivo Python, `app/main.py`, `.env`, banco em uso ou porta 8003 foi alterado; expedição real permanece desligada.

### O que mudou e arquivos alterados/criados

- `app/templates/admin/promocoes.html`:
  - Renderização condicional (somente com `politica_versao == 2`) do bloco `[data-promocao-avisos-agenda]` com `avisos_agenda.modalidade` (`primeira_ativacao` padrão, `semanal`, `pontual`, `desativado`) e `avisos_agenda.pontual_em` (`<input type="datetime-local">`). O campo `pontual_em` fica visível e habilitado somente na modalidade `pontual` (ou durante erro 422 no campo), preservando o valor digitado ao alternar de modalidade e evitando envio indevido (`pontual_em_nao_permitido`) quando desabilitado.
  - No formulário de confirmação da prévia (`alerta_acao=confirmar`, `acao == '/admin/promocoes/salvar'`), incluídos os inputs ocultos de `avisos_agenda.modalidade` e `avisos_agenda.pontual_em` (e aliases, somente se presentes em `valores`) para corresponder ao `campos_digest` assinado pelo Backend.
  - Tratamento de HTTP 422 com `erro` e `erro_detalhe`: preserva todos os campos do formulário (incluindo `detalhes` aberto em erro pontual), exibe erro escapado em `#promocoes-erro` (`data-erro-codigo`, `data-erro-campo`) e junto ao campo com `aria-invalid="true"` + `aria-describedby`, devolvendo foco ao campo indicado (`#promocao-avisos-pontual-em` ou `#promocao-avisos-modalidade`, com fallback para `#promocoes-erro`).
  - Na listagem de promoções V2 (`promocoes_avisos_v2[p.id]`), exibe **Quando avisar**, **Próximo aviso** (formatado no fuso do servidor via `promocoes_horarios_avisos.js`) e **Estado da programação** (`Ativa`, `Pausada`, `Desativada`, `Encerrada`), carregando `promocoes_horarios_avisos.js` somente quando `politica_versao == 2` e houver instantes.
- `app/templates/admin/alerta_promocao.html`:
  - Diferenciação visual e textual explícita entre **Aviso agendado para depois** (`vai_agendar` / `estado_programacao == 'agendado_para_depois'`, botão `"Ativar e agendar aviso"`, destaque em azul-celeste com o próximo horário do servidor) e **Ativado sem aviso** (`estado_programacao == 'sem_aviso'` / `'desativada'`, botão `"Ativar sem aviso"`, destaque âmbar com `motivo_sem_envio`).
  - Bloco `[data-alerta-reativacao]` na prévia de reativação V2, exibindo quando `compartilha_ocorrencia` for verdadeiro e quantos `destinos_ja_consumidos` (se > 0) não receberão duplicidade; nota explícita quando `simulacao` for verdadeiro.
  - Em `resultado_alerta`, diferenciação por `estado_programacao` (`agendado_para_depois`, `pausada`, `desativada`, `encerrada`, `sem_aviso`, `em_fila`, `concluida`, `concluida_com_ocorrencias`) — incluindo `"Programação pausada"` mesmo com histórico de cancelados.
  - Achado Baixo anterior corrigido: `<div ... aria-labelledby="promocoes-alerta-exclusoes-titulo">` trocado por `<section ... aria-labelledby="promocoes-alerta-exclusoes-titulo">`.
- `app/templates/admin/agenda_do_aviso.html`: extraída macro reutilizável `quando_avisar_texto(agenda)` e adicionado atributo `data-alerta-proximo-aviso` no `<dd>` de **Próximo aviso**.
- `app/static/js/promocoes_horarios_avisos.js`: encapsulado em IIFE mantendo formatação segura via `Intl.DateTimeFormat` e `textContent` no fuso informado pelo servidor.
- `app/static/js/promocoes_avisos_status.js`: suporte aditivo ao polling V2 (`politica_versao === 2`) mapeando `estado_programacao` e atualizando `[data-alerta-proximo-aviso]` com `<time>` criado via DOM seguro (`createElement` + `textContent`, zero `innerHTML`), preservando integralmente o comportamento V1 e rejeição de payloads inválidos.
- `tests/test_promocoes_avisos_v2_frontend.cjs` (novo): testes unitários Node para `promocoes_horarios_avisos.js` e `promocoes_avisos_status.js` (V2 e V1).

### Validações executadas (ambiente descartável, zero envio real)

#### 1. Navegador real contra fixture descartável V2 e V1 (`tests/frontend_avisos_fixture.py`)
- Navegador: **HeadlessChrome/149.0.7827.55** conectado via CDP em loopback contra `tests/frontend_avisos_fixture.py --politica 2 --porta 0 --agora 2030-01-02T09:00:00-03:00` e `--politica 1 --porta 0`, com fuso do navegador forçado em `America/Los_Angeles` e checagem de ausência de overflow horizontal em **375 px** e **1.440 px**, CDNs externos bloqueados e `expedicao_real_habilitada == False` (somente caixa sintética em memória):
  1. **Semanal às 08h**: controles V2 presentes (`primeira_ativacao` padrão, `pontual_em` oculto/desabilitado) → criação ativa semanal (desconto segunda 14h–16h) → prévia HTTP 200 exibindo `"Aviso agendado para depois"`, botão `"Ativar e agendar aviso"`, `<section aria-labelledby="promocoes-alerta-exclusoes-titulo">`, `07/01/2030, 08:00` convertido no fuso do servidor apesar do navegador em Los Angeles, inputs ocultos de agenda → confirmação → resultado `"Aviso agendado para depois"` e listagem V2 com `Ativa` e `07/01/2030, 08:00` → avanço para segunda 08h + `programar` + `ciclo` → 1 envio simulado e listagem atualizada para `14/01/2030, 08:00`.
  2. **Relâmpago + HTTP 422 `horario_aviso_inviavel`**: alternância `pontual` → `semanal` → `pontual` preservou o valor digitado (`2030-01-08T16:00`); submissão com aviso no término da validade (16h == `hora_fim` 16h) retornou **HTTP 422**, preservou todos os campos do formulário, manteve `pontual_em` visível/habilitado e `<details>` aberto, exibiu `"O aviso deve ocorrer antes do término da validade do desconto."` em `#promocoes-erro` e `#promocao-avisos-pontual-erro`, aplicou `aria-invalid="true"` + `aria-describedby` e devolveu foco para `#promocao-avisos-pontual-em`, sem gravar a promoção; correção para `15:59` gerou prévia `"Aviso agendado para depois"`, confirmação, conferência em `?editar=<id>` (`pontual` + `2030-01-08T15:59` carregados) e 1 envio simulado na hora.
  3. **Ativado sem aviso** (`modalidade=desativado`): prévia com `"Ativado sem aviso"`, motivo `"Os avisos estão desativados para esta promoção."`, botão `"Ativar sem aviso"`; resultado `"Ativado sem aviso"` (`estado_programacao=desativada`), claramente distinto de `"Aviso agendado para depois"`.
  4. **Pausa**: pausar promoção semanal ativa exibiu `"Programação pausada"` no resultado e `Pausada` / `Programação pausada.` (próximo aviso nulo) na listagem.
  5. **Reativação e coincidência (< 15 min)**: reativar promoção pausada abriu prévia de reativação (`[data-alerta-reativacao]`, `"Aviso de reativação."`, botão `"Ativar e programar avisos"`), confirmou em fila (`pendentes=1`), concluiu no ciclo simulado (`aceitos_api=1`) apontando próxima segunda `14/01/2030, 08:00`. Na segunda 14/01 (envio às 08:00 → pausa às 08:02 → reativação às 08:05), a prévia exibiu `[data-alerta-compartilha-ocorrencia]` e `"1 destino já consumido ou com resultado incerto não receberá novo envio nesta ocorrência."`, agendando a próxima segunda (`21/01/2030, 08:00`).
  6. **Ponte desligada (`ponte=0`) e V1 (`--politica 1`)**: zero controles V2, zero `[data-promocao-aviso-v2]` e sem carregar `promocoes_horarios_avisos.js`; sem overflow horizontal em 375 px e 1.440 px.
  - Observação de ambiente: no sandbox restrito sem loopback TCP, o acesso a `127.0.0.1` retorna `EACCES` (Node) / bloqueia `socket._fallback_socketpair` (Python); as execuções ASGI e do navegador contra loopback rodaram fora do sandbox em ambiente local descartável sem alterar rede externa nem serviços ativos.

#### 2. Sintaxe JS, testes Node e compilação Jinja2
- `node --check app/static/js/promocoes_horarios_avisos.js` e `node --check app/static/js/promocoes_avisos_status.js` → **OK**.
- `node --test tests/test_promocoes_avisos_v2_frontend.cjs` → **3 testes em 257 ms — OK**.
- Compilação Jinja2 (`admin/promocoes.html`, `admin/alerta_promocao.html`, `admin/agenda_do_aviso.html`) → **OK**.

#### 3. Suítes ASGI SQLite descartável (compatibilidade com Backend, transporte simulado)
Todas executadas com `.\.venv\compat311\Scripts\python.exe -u -X utf8 -B`:
- `-m unittest discover -s tests -p test_promotions_alerts_v2_routes.py -v` → **10 testes em 382.144s — OK**.
- `-m unittest discover -s tests -p test_frontend_avisos_montagem.py -q` → **8 testes em 269.371s — OK**.
- `-m unittest discover -s tests -p test_promotions_alerts_publico.py -q` → **8 testes em 296.364s — OK**.
- `-m unittest discover -s tests -p test_promotions_alerts_activation.py -q` → **12 testes em 329.069s — OK**.

#### 4. Revisão estática e limites
- `git diff --check`: verificado abaixo (zero problemas de espaços/finais de linha).
- Limites: validação de layout no navegador executada com CDNs externos bloqueados (CSS utilitário de CDN não baixado em ambiente offline, checando estrutura DOM, semântica, acessibilidade, foco, fusos e largura/overflow); testes PostgreSQL continuam sob pendência de Docker Desktop já registrada pelo Backend; nenhum `git add`, `commit`, `push`, deploy, alteração de arquivos Python ou acesso à porta 8003 foi realizado.
- Entrega Frontend **pronto para revisão**.


## Revisor Independente (subagente) — parecer: integração V2 de recorrência (Backend + Frontend) — 30/11/2026

**Veredito:**
- **Geral da rodada:** **Pendente de correção** (1 defeito de gravidade **Alta** e 3 defeitos de gravidade **Média** comprovados no código real do **Backend**).
- **Recorte Backend:** **Pendente de correção** (corrigir `[A1]`–`[A4]` abaixo antes de fechar).
- **Recorte Frontend:** **Aprovado no recorte** (controles V2, HTTP 422 com preservação de campos/foco/ARIA, diferenciação de estados, escape HTML sem `|safe` e sem `innerHTML`, modo V1/desligado intacto e validação em navegador real aprovados; apenas melhoria Baixa `[B2]`).
- **PostgreSQL descartável (V2 e recorrência):** **Não executado / Pendente de infraestrutura** (Docker Desktop indisponível; PostgreSQL NÃO está validado nesta rodada).

Parecer emitido pelo agente `revisor-barbearia` em modo estritamente somente leitura e registrado por acréscimo pelo coordenador, preservando integralmente o histórico anterior.

### 1. Defeitos comprovados (revisão estática direta no código-fonte)

1. **`[A1]` Gravidade: Alta | Responsável: Backend | Novo defeito** — `app/services/ofertas_whatsapp_v2.py:813-833` (linha `814`), `app/models/ofertas_whatsapp.py:184`, `app/services/ofertas_whatsapp_worker.py:143`.
   - **Evidência:** em `antes_operacao_v2` (`:695-699`), promoção legada ativa sem `PlanoAvisoOferta` e sem `CampanhaOferta` recebe `seq_atual = 1`, mas em `registrar_operacao_v2` (`:814`) `seq_inicial` omite `obj.ativa` e grava `ativacao_seq = 0`.
   - **Consequência:** editar uma promoção legada ativa cria `PlanoAvisoOferta(ativa=True, ativacao_seq=0)`, fazendo `programar_ocorrencias_devidas()` violar `CheckConstraint('ativacao_seq >= 1', name='ck_ofertas_ocorrencia_seq')` e reverter o lote do cron; pausá-la também gera `ativacao_seq=0`, tratando a próxima ativação como primeira ativação em vez de reativação.
   - **Correção mínima:** gravar `op['seq_atual'] = seq_atual` em `antes_operacao_v2` (antes de alterar `obj.ativa`) e usar `seq_inicial = op.get('seq_atual', 0)` na linha `814`; cobrir em teste de regressão.

2. **`[A2]` Gravidade: Média | Responsável: Backend | Novo defeito** — `app/services/ofertas_whatsapp_v2.py:705-724`.
   - **Evidência:** `deve_validar = obj is None or pontual_alterado or (eh_primeira and not ja_existe_slot)`.
   - **Consequência:** editar a validade (`data_fim`, `hora_fim`, `dias_semana`) de promoção `pontual` sem slot criado mantendo `avisos_agenda.pontual_em` igual pula `validar_agenda_pontual` e grava silenciosamente (HTTP 303 em vez de HTTP 422 `horario_aviso_inviavel`) uma configuração pontual no fim ou após o término do desconto.
   - **Correção mínima:** para `modalidade == 'pontual'` sem slot criado e fora de pausa, validar sempre contra o término elegível (`exigir_futuro=(obj is None or pontual_alterado or eh_primeira)`); cobrir em teste de regressão.

3. **`[A3]` Gravidade: Média | Responsável: Backend | Novo defeito** — `app/services/ofertas_whatsapp_v2.py:1066-1094` (`status_v2`).
   - **Evidência:** `elif estado_agenda == 'ativa' and proximo_aviso_em:` antecede `elif estado == 'concluida':` e `elif estado == 'concluida_com_ocorrencias':`.
   - **Consequência:** após concluir uma ocorrência semanal (inclusive com falhas/incertos), `status_v2` retorna `estado_programacao='agendado_para_depois'` e `detalhe` afirmando `"0 avisos programados agora"`, contradizendo os contadores exibidos e ocultando `concluida_com_ocorrencias`.
   - **Correção mínima:** restringir a linha `1072` para `elif estado == 'sem_aviso' and estado_agenda == 'ativa' and proximo_aviso_em:`, preservando `proximo_aviso_em` da próxima segunda.

4. **`[A4]` Gravidade: Média | Responsável: Backend | Novo defeito** — `app/services/ofertas_whatsapp_v2.py:700-734` e `845-866`.
   - **Evidência:** `exige_previa = eh_primeira or eh_reativacao` só atua em `inativa -> ativa`.
   - **Consequência:** editar promoção já ativa mudando `modalidade` de `desativado`/`primeira_ativacao` para `semanal`/`pontual`, ou alterando `pontual_em` para novo horário futuro, grava direto com HTTP 303 sem exibir prévia nem exigir confirmação com token assinado.
   - **Correção mínima:** exigir prévia/confirmação com recibo idempotente quando uma promoção ativa (`SERVICO`/`COMBO`) altera a agenda para habilitar/alterar novos envios (`semanal`/`pontual` ou novo `pontual_em`), mantendo salvamento direto para pausa ou mudança para `desativado`.

### 2. Limitações conhecidas e melhorias Baixas

- **Limitações conhecidas:** (1) `run_promotions_alerts_recurrence_postgresql.py` (22 casos) e `run_promotions_alerts_v2_postgresql.py` (9 casos) **não foram executados** por indisponibilidade do Docker Desktop; (2) validação em HeadlessChrome/149 rodou offline com CDNs externos bloqueados; (3) expedição real segue desligada (`expedicao_real_habilitada == False`), `app/main.py` intacto e porta `8003` não tocada.
- **Melhorias futuras (Baixa):** `[B1]` remover fallback de injeção de campos no helper `campos_confirmacao` em `tests/test_promotions_alerts_v2_routes.py:102-105` para não mascarar regressões de template; `[B2]` ocultar `<fieldset data-promocao-avisos-agenda>` em `app/templates/admin/promocoes.html` quando `tipo_alvo == 'PRODUTO'` e adicionar linha explicativa quando reativação for `desativado`.

### 3. Separação de evidências

- **Revisão estática independente (`revisor-barbearia`, somente leitura):** leitura direta de 21 arquivos (models, migração, serviços, routers, templates, JS, testes e docs); **nenhum teste executado pelo Revisor**.
- **Evidências executadas pelos agentes executores:** Backend (78 testes SQLite descartáveis + 2 smokes fixture + `py_compile`/`git diff --check`; 0 testes PostgreSQL executados por Docker indisponível) e Frontend (HeadlessChrome/149 via CDP contra fixture V2 e V1 em 375 px e 1.440 px + 3 testes Node + Jinja2 + 38 testes ASGI SQLite + `git diff --check`).


## Backend — correções dos achados [A1]–[A4] e [B1] da revisão V2 — 30/11/2026

Todos os 4 defeitos apontados pelo `revisor-barbearia` (1 Alta e 3 Médias) e o ajuste de teste `[B1]` foram corrigidos na branch `preparacao/ambiente-seguro`, sem alterar templates HTML, JS/CSS do Frontend, `app/main.py`, `.env` ou porta 8003. Expedição real permanece desligada.

### Correções aplicadas

1. **`[A1]` (Alta) — `app/services/ofertas_whatsapp_v2.py` (`antes_operacao_v2` e `registrar_operacao_v2`):**
   - `antes_operacao_v2` agora preserva `op['seq_atual'] = seq_atual` antes que `salvar_promocao`/`definir_estado` modifiquem `obj.ativa`; `registrar_operacao_v2` inicializa `PlanoAvisoOferta(ativacao_seq=op.get('seq_atual', 0))`.
   - Promoção legada ativa sem `CampanhaOferta` e sem `PlanoAvisoOferta` agora recebe `ativacao_seq = 1` ao ser editada (evitando violação de `ck_ofertas_ocorrencia_seq` no `programar_ocorrencias_devidas()`) e ao ser pausada (classificando corretamente a ativação seguinte como reativação).
2. **`[A2]` (Média) — `app/services/ofertas_whatsapp_v2.py` (`antes_operacao_v2`):**
   - Para `agenda.modalidade == 'pontual'`, quando `not ja_existe_slot` e a operação não é pausa (`not (estava_ativa and not regra.ativa)`), `validar_agenda_pontual` agora é sempre executada contra o término elegível (`exigir_futuro=(obj is None or pontual_alterado or eh_primeira)`). Encurtar `hora_fim`, `data_fim` ou `dias_semana` mantendo `pontual_em` igual agora retorna HTTP 422 `horario_aviso_inviavel` sem gravar.
3. **`[A3]` (Média) — `app/services/ofertas_whatsapp_v2.py` (`status_v2`):**
   - Condição de `agendado_para_depois` restringida para `elif estado == 'sem_aviso' and estado_agenda == 'ativa' and proximo_aviso_em:`. Ocorrências semanais concluídas preservam `estado_programacao == 'concluida'` ou `'concluida_com_ocorrencias'` e `detalhe` coerente com os contadores reais, mantendo `proximo_aviso_em` apontando para a próxima segunda elegível.
4. **`[A4]` (Média) — `app/services/ofertas_whatsapp_v2.py` (`previa_v2`, `antes_operacao_v2` e `registrar_operacao_v2`):**
   - Editar promoção já ativa (`estava_ativa=True`, `regra.ativa=True`, `SERVICO`/`COMBO`) alterando a agenda para `semanal`/`pontual` ou trocando `pontual_em` (`eh_reagendamento`) agora exige prévia (`200`), confirmação com token assinado (`409` em divergência/expiração) e grava `ReciboOperacaoAvisoOferta` idempotente, cancelando pendentes da agenda anterior sem incrementar `ativacao_seq`. Pausa e mudança para `desativado` continuam salvando diretamente com `303`.
5. **`[B1]` (Baixa) — `tests/test_promotions_alerts_v2_routes.py`:**
   - Removido o fallback em `campos_confirmacao` que injetava `avisos_agenda.modalidade`/`avisos_agenda.pontual_em` caso ausentes no HTML; os testes agora verificam diretamente os inputs ocultos emitidos por `promocoes.html`.
   - Adicionados 4 testes de regressão em `V2RoutesCases` (reutilizados pelo runner PostgreSQL): `test_regressao_a1_legada_ativa_edicao_e_pausa_preservam_ativacao_seq`, `test_regressao_a2_editar_validade_pontual_sem_alterar_horario_retorna_422`, `test_regressao_a3_status_semanal_concluida_e_com_ocorrencias` e `test_regressao_a4_reagendar_promocao_ativa_exige_previa_e_recibo`.

### Validações executadas após as correções

- **SQLite descartável (44/44 OK, transporte simulado, `.\.venv\compat311\Scripts\python.exe -u -X utf8 -B`):**
  - `-m unittest discover -s tests -p test_promotions_alerts_v2_routes.py -v` → **14 testes em 438.782s — OK** (inclui os 4 novos testes de regressão `[A1]`–`[A4]` e validação sem fallback `[B1]`).
  - `-m unittest discover -s tests -p test_promotions_alerts_recurrence.py -q` → **22 testes em 56.601s — OK**.
  - `-m unittest discover -s tests -p test_frontend_avisos_montagem.py -q` → **8 testes em 191.551s — OK**.
- **Estáticos:** `py_compile` (`app/services/ofertas_whatsapp_v2.py`, `tests/test_promotions_alerts_v2_routes.py`) e `git diff --check` → **OK**.
- **PostgreSQL descartável (impedimento de infraestrutura mantido):** consulta somente leitura `docker --context desktop-linux version --format "{{.Server.Version}}"` retornou `open //./pipe/dockerDesktopLinuxEngine: The system cannot find the file specified`. Nenhuma infraestrutura foi iniciada; `run_promotions_alerts_recurrence_postgresql.py` (22 casos) e `run_promotions_alerts_v2_postgresql.py` (agora 13 casos em `V2RoutesCases`) seguem pendentes de Docker Desktop ativo.

Arquivos alterados nesta rodada: `app/services/ofertas_whatsapp_v2.py`, `tests/test_promotions_alerts_v2_routes.py` e este acréscimo em `docs/COORDENACAO_AGENTES.md`. Entrega Backend **pronto para reconferência**.


## Revisor Independente (subagente) — reconferência final: integração V2 de recorrência (Backend + Frontend) — 30/11/2026

**Veredito atualizado:**
- **Geral da rodada:** **Aprovado com ressalvas** (código **Backend** e **Frontend** aprovados no recorte após fechamento integral de `[A1]`–`[A4]` e `[B1]`; **única ressalva aberta é de infraestrutura**: os dois runners PostgreSQL descartáveis continuam pendentes enquanto o daemon do Docker Desktop estiver indisponível — **PostgreSQL NÃO está validado nesta rodada**).
- **Recorte Backend:** **Aprovado no recorte (SQLite descartável + revisão estática)** — todos os 4 defeitos comprovados (`[A1]` Alta, `[A2]`–`[A4]` Médias) e `[B1]` (Baixa) corrigidos e verificados diretamente em disco.
- **Recorte Frontend:** **Aprovado no recorte** (mantido do parecer anterior; confirmado que o fluxo `[A4]` de reagendamento em promoção ativa é compatível com os inputs ocultos, botão e card `"Aviso agendado para depois"` de `promocoes.html` e `alerta_promocao.html`).

Parecer emitido pelo agente `revisor-barbearia` em modo estritamente somente leitura e registrado por acréscimo pelo coordenador, preservando integralmente o histórico anterior.

### 1. Reconferência dos achados anteriores

| Achado | Gravidade | Status | Evidência verificada diretamente no código-fonte |
| --- | --- | --- | --- |
| `[A1]` | Alta | **Resolvido** | `app/services/ofertas_whatsapp_v2.py:714-718,736,858-867,920-921`: `op['seq_atual']` salvo antes de alterar `obj.ativa`; `seq_inicial = op.get('seq_atual', 0)` (com guarda `ativacao_seq >= 1` no reagendamento). Promoção legada ativa sem `CampanhaOferta` mantém `ativacao_seq = 1` em edição e pausa. Regressão em `tests/test_promotions_alerts_v2_routes.py:597-664`. |
| `[A2]` | Média | **Resolvido** | `app/services/ofertas_whatsapp_v2.py:739-762`: `pontual` sem slot criado e fora de pausa sempre valida contra o término elegível, retornando HTTP 422 `horario_aviso_inviavel` (JSON/HTML) sem gravar ao encurtar validade mantendo `pontual_em`; pausa continua permitida (303). Regressão em `:665-709`. |
| `[A3]` | Média | **Resolvido** | `app/services/ofertas_whatsapp_v2.py:1142-1170`: `agendado_para_depois` restrito a `estado == 'sem_aviso' and estado_agenda == 'ativa' and proximo_aviso_em`. Ocorrências semanais concluídas preservam `concluida`/`concluida_com_ocorrencias` com `detalhe` coerente e `proximo_aviso_em` da próxima segunda. Regressão em `:710-738`. |
| `[A4]` | Média | **Resolvido** | `app/services/ofertas_whatsapp_v2.py:406-425,554,719-733,764,843-847,913-942`: `eh_reagendamento` exige prévia (`200`), token V2 assinado (`409` em divergência/expiração) e recibo idempotente ao alterar agenda de promoção ativa para `semanal`/`pontual` ou novo `pontual_em`; pausa e `desativado` mantêm `303`. Regressão em `:739-804` (inclui duplo clique concorrente). |
| `[B1]` | Baixa | **Resolvido** | `tests/test_promotions_alerts_v2_routes.py:96-102`: fallback removido de `campos_confirmacao`; testes validam diretamente os hidden inputs de `promocoes.html`. |

### 2. Novos achados, limitações e separação de evidências

- **Novos achados:** nenhum defeito Alta ou Média. Mantém-se `[B2]` (Baixa, melhoria futura) e observação cosmética Baixa: no reagendamento de promoção já ativa (`eh_reagendamento=True`), o botão em `promocoes.html:49` exibe `"Ativar e agendar aviso"` (opcionalmente ajustável no futuro para `"Confirmar e agendar aviso"`).
- **Limitação conhecida pendente (infraestrutura):** `tests/run_promotions_alerts_recurrence_postgresql.py` (**22 casos**) e `tests/run_promotions_alerts_v2_postgresql.py` (**13 casos**) **não foram executados** por indisponibilidade do daemon Docker Desktop (`//./pipe/dockerDesktopLinuxEngine`). Não declarar PostgreSQL validado até executar ambos os runners com Docker ativo.
- **Isolamento preservado:** `app/main.py`, porta `8003`, `.env`, banco em uso e expedição real (`expedicao_real_habilitada == False`) permanecem intactos; zero disparo real de WhatsApp; sem `git add`, `commit`, `push` ou deploy.
- **Separação de evidências:**
  - *Revisão estática independente (`revisor-barbearia`, somente leitura):* reconferência direta em disco de `app/services/ofertas_whatsapp_v2.py`, `tests/test_promotions_alerts_v2_routes.py` e `docs/COORDENACAO_AGENTES.md`; nenhum teste executado pelo Revisor.
  - *Backend (pós-correção, SQLite descartável + transporte simulado):* `test_promotions_alerts_v2_routes.py` (14 testes em 438.782s — OK), `test_promotions_alerts_recurrence.py` (22 testes em 56.601s — OK), `test_frontend_avisos_montagem.py` (8 testes em 191.551s — OK), `py_compile` e `git diff --check` (OK); 0 testes PostgreSQL executados.
  - *Frontend (etapa anterior, templates/JS inalterados depois):* HeadlessChrome/149 via CDP contra fixture V2 e V1 (`America/Los_Angeles` → `America/Sao_Paulo`, 375 px e 1.440 px, CDNs bloqueados, zero disparo real), `node --check`, `node --test tests/test_promocoes_avisos_v2_frontend.cjs` (3/3 OK), Jinja2 e suítes ASGI SQLite anteriores.


## Backend — reserva: fluxo HTML completo de Preferências/OTP e flag opt-in na área do cliente — 30/11/2026

Branch `preparacao/ambiente-seguro` e arquivos alvo lidos (`app/routers/ofertas_whatsapp.py`, `app/routers/cliente_publico.py`, `docs/AVISOS_PROMOCIONAIS_IMPLEMENTACAO.md` e templates do cliente em modo somente leitura). Verificação somente leitura do Docker Desktop fora do sandbox confirmou indisponibilidade contínua do daemon `dockerDesktopLinuxEngine`.

Reservo exclusivamente arquivos de Backend, testes e documentação técnica:
- `app/routers/ofertas_whatsapp.py` (negociação HTML vs JSON em `verificar-posse`, `confirmar-posse` e `revogar`, `desafio_id` pendente validado na sessão, allowlist de `?msg=`, CSP `style-src 'self'` para preferências preservando CSP estrita em `/ofertas/descadastro/{valor}`, e correção do typo `por5` → `por 5`);
- `app/routers/cliente_publico.py` (flag opt-in `exibir_preferencias_ofertas` no contexto das telas do cliente com `base_cliente.html`);
- `tests/test_promotions_alerts_preferencias_html.py` (novo, cobertura HTML + JSON);
- `docs/AVISOS_PROMOCIONAIS_IMPLEMENTACAO.md` e acréscimos em `docs/COORDENACAO_AGENTES.md`.

Não serão alterados templates HTML, JS/CSS do Frontend, `app/main.py`, `.env`, porta `8003`, banco em uso ou Evolution.


## Backend — entrega: fluxo HTML completo de Preferências/OTP e flag opt-in na área do cliente — 30/11/2026

Reserva liberada na branch `preparacao/ambiente-seguro`. O fluxo HTML completo de preferências de ofertas e confirmação OTP foi implementado em `app/routers/ofertas_whatsapp.py` mantendo **100% de retrocompatibilidade** com todos os clientes e testes JSON, junto à flag opt-in `exibir_preferencias_ofertas` em `app/routers/cliente_publico.py`. Nenhum template HTML, JS/CSS do Frontend, `app/main.py`, `.env`, porta `8003`, banco em uso ou Evolution foi tocado.

### O que mudou e arquivos alterados/criados

- `app/routers/ofertas_whatsapp.py`:
  - Helper `_prefere_html(request)` com negociação por qualidade `q` do cabeçalho `Accept`: responde HTML quando `text/html` é preferido (navegadores), e mantém `JSONResponse` idêntico quando `Accept` é `*/*`, ausente ou prioriza `application/json`.
  - `GET /cliente/preferencias/ofertas`: valida `request.session['ofertas_desafio_id']` no banco (somente leitura: pertence ao cliente/preferência/geração/sessão atual, `estado == 'pendente'` e `expira_em > agora`; se inválido/expirado, limpa da sessão e retorna `None`, **nunca expondo o código OTP**); inclui `desafio_id` e `desafio_expira_em` no contexto (HTML e JSON); trata `?msg=` por allowlist fechada (`codigo_enviado`, `autorizado`, `revogado`) mapeada para `msg_codigo` + `msg_sucesso` (nunca ecoa texto arbitrário).
  - `POST /cliente/preferencias/ofertas/verificar-posse`: corrigido typo `'por5 minutos.'` → `'por 5 minutos.'`. No fluxo HTML: em sucesso (`202` + envio aceito), salva apenas o UUID em `request.session['ofertas_desafio_id']` e redireciona `303 /cliente/preferencias/ofertas?msg=codigo_enviado`; em erro (`400`/`409`/`422`/`429` com `Retry-After`/`503`), renderiza `cliente/preferencias_ofertas.html` com status HTTP correspondente, `erro` e `codigo_erro`.
  - `POST /cliente/preferencias/ofertas/confirmar-posse`: no fluxo HTML, aceita `desafio_id` do form (com fallback para `ofertas_desafio_id` da sessão) e faz `.strip()` em `codigo`. Em sucesso (`200` / `ativo`), limpa `ofertas_desafio_id` e redireciona `303 /cliente/preferencias/ofertas?msg=autorizado`. Em erro (`400`/`409`), valida posse/sessão do desafio (evitando oracle de desafios alheios): se pendente e não expirado mantém `desafio_id` com `codigo_erro='codigo_incorreto'` e tentativas restantes; se expirado (`desafio_expirado`), bloqueado (`tentativas_esgotadas`) ou inválido (`desafio_invalido`), limpa `ofertas_desafio_id` e re-renderiza com status HTTP correspondente.
  - `POST /cliente/preferencias/ofertas` (`acao=revogar`): limpa `ofertas_desafio_id` e redireciona `303 /cliente/preferencias/ofertas?msg=revogado` no fluxo HTML (preservando `303 /cliente/preferencias/ofertas` no fluxo não-HTML).
  - **CSP exata liberada ao Frontend:**
    - Preferências HTML (`/cliente/preferencias/ofertas` e POSTs HTML de OTP/revogação): `Content-Security-Policy: default-src 'none'; style-src 'self'; img-src 'self' data:; form-action 'self'; frame-ancestors 'none'; base-uri 'none'` + `Cache-Control: no-store` + `Referrer-Policy: no-referrer` (permite CSS estático local em `/static/...`, mantendo scripts bloqueados).
    - Descadastro público (`/ofertas/descadastro/{valor}`) e respostas JSON: CSP estrita original preservada integralmente (`default-src 'none'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'`).
- `app/routers/cliente_publico.py`: adicionado `"exibir_preferencias_ofertas": getattr(request.app.state, "promocoes_avisos", None) is not None` no contexto de `cliente/agendar.html`, `cliente/meus_agendamentos.html` e `cliente/editar_agendamento.html` (`False` por padrão quando desligado).
- `tests/test_promotions_alerts_preferencias_html.py` (novo): 4 cenários cobrindo fluxo HTML completo, erros (`400`, `429` + `Retry-After`, expirado, 5 tentativas bloqueadas, `503` transporte, allowlist anti-XSS de `?msg=`), retrocompatibilidade JSON, CSP estrita do descadastro e flag `exibir_preferencias_ofertas`.
- `docs/AVISOS_PROMOCIONAIS_IMPLEMENTACAO.md`: contrato HTML/JSON, CSP e flag opt-in documentados.

### Validações executadas

- **SQLite descartável (38/38 OK, transporte simulado, `.\.venv\compat311\Scripts\python.exe -u -X utf8 -B`):**
  - `-m unittest discover -s tests -p test_promotions_alerts_preferencias_html.py -v` → **4 testes em 37.073s — OK**.
  - `-m unittest discover -s tests -p test_promotions_alerts_integration.py -q` → **12 testes em 86.690s — OK**.
  - `-m unittest discover -s tests -p test_frontend_avisos_montagem.py -q` → **8 testes em 65.593s — OK**.
  - `-m unittest discover -s tests -p test_promotions_alerts_v2_routes.py -q` → **14 testes em 301.501s — OK**.
- **Estáticos:** `py_compile` (`app/routers/ofertas_whatsapp.py`, `app/routers/cliente_publico.py`, `tests/test_promotions_alerts_preferencias_html.py`) e `git diff --check` → **OK**.
- **PostgreSQL descartável (Parte 2):** verificação somente leitura fora do sandbox (`docker --context desktop-linux version --format "{{.Server.Version}}"`) retornou `failed to connect to the docker API at npipe:////./pipe/dockerDesktopLinuxEngine; check if the path is correct and if the daemon is running`. Docker Desktop segue desligado; nenhuma infraestrutura foi iniciada e `run_promotions_alerts_recurrence_postgresql.py` (22 casos) + `run_promotions_alerts_v2_postgresql.py` (13 casos) permanecem pendentes até o Docker Desktop estar ativo.

Contrato HTML/CSP/flag liberado ao Frontend; entrega Backend **pronto para revisão**.


## Frontend — reserva: interface HTML de Preferências/OTP do cliente, CSS local e link opt-in — 30/11/2026

Contrato HTML/CSP/flag liberado pelo Backend em `docs/AVISOS_PROMOCIONAIS_IMPLEMENTACAO.md`, `app/routers/ofertas_whatsapp.py`, `app/routers/cliente_publico.py` e `tests/test_promotions_alerts_preferencias_html.py` lidos. Reservo exclusivamente os arquivos de Frontend:
- `app/static/css/ofertas_cliente.css` (novo — CSS estático local sem inline/JS/CDN, respeitando `default-src 'none'; style-src 'self'; img-src 'self' data:; form-action 'self'; frame-ancestors 'none'; base-uri 'none'`)
- `app/templates/cliente/preferencias_ofertas.html` (interface completa de estado, alertas, solicitação/reenvio e confirmação de código 6 dígitos, revogação e link Voltar, sem `|safe` e sem JS)
- `app/templates/cliente/base_cliente.html` (link discreto opt-in `/cliente/preferencias/ofertas` condicionado a `exibir_preferencias_ofertas|default(false)`)
- acréscimos em `docs/COORDENACAO_AGENTES.md`

`app/templates/cliente/descadastro_ofertas.html` permanece intacto (CSP `default-src 'none'`). Nenhum arquivo Python, `.env`, banco real ou porta `8003` será alterado.


## Frontend — entrega: interface HTML de Preferências/OTP do cliente, CSS local e link opt-in — 30/11/2026

Reserva liberada na branch `preparacao/ambiente-seguro`. A interface HTML completa de Preferências/OTP do cliente, sua folha CSS estática local compatível com a CSP estrita e o link discreto opt-in na área do cliente foram implementados e validados em ambiente descartável. `app/templates/cliente/descadastro_ofertas.html`, arquivos Python, `app/main.py`, `.env`, banco em uso e porta `8003` permanecem intactos; expedição real continua desligada.

### O que mudou e arquivos alterados/criados

- `app/static/css/ofertas_cliente.css` (novo): folha CSS estática local servida em `/static/css/ofertas_cliente.css`, alinhada ao visual da área do cliente, responsiva (375 px e 1.440 px), sem `@import`/CDNs externos, sem `<style>` inline e sem JS, respeitando integralmente `Content-Security-Policy: default-src 'none'; style-src 'self'; img-src 'self' data:; form-action 'self'; frame-ancestors 'none'; base-uri 'none'`.
- `app/templates/cliente/preferencias_ofertas.html`:
  - Carrega exclusivamente `<link rel="stylesheet" href="/static/css/ofertas_cliente.css">` (zero `<style>`, zero atributo `style`, zero `<script>`, zero `|safe`).
  - Traduz os 5 estados em pt-BR (`nao_autorizado` → **Não autorizado**, `pendente_verificacao` → **Aguardando confirmação**, `ativo` → **Autorizado**, `revogado` → **Descadastrado**, `telefone_invalido` → **Telefone inválido**) com `telefone_mascarado`.
  - Exibe alertas de sucesso (`msg_sucesso`, `role="status"`, `data-msg-codigo`) e de erro (`erro`, `role="alert"`, `data-erro-codigo`).
  - Quando `desafio_id` está presente, exibe bloco destacado de confirmação (`POST /cliente/preferencias/ofertas/confirmar-posse`) com `csrf_token`, `<input type="hidden" name="desafio_id" value="{{ desafio_id }}">`, campo numérico de 6 dígitos (`name="codigo"`, `inputmode="numeric"`, `pattern="[0-9]{6}"`, `minlength="6"`, `maxlength="6"`, `autocomplete="one-time-code"`, `required`, `aria-invalid="true"` em `codigo_incorreto`) e botão **Confirmar código** (nunca exibe nem assume código OTP no HTML).
  - Quando `estado != 'ativo'` e `verificacao_disponivel`, exibe formulário de solicitação/reenvio (`POST /cliente/preferencias/ofertas/verificar-posse`) com checkbox `name="ofertas_aceite" value="1"` desmarcado por padrão, `ofertas_texto_versao`, `csrf_token`, texto integral `texto_aceite` e botão **Solicitar código** (ou **Solicitar novo código** com `desafio_id` ativo); quando indisponível, exibe aviso claro.
  - Preserva o formulário de revogação (`POST /cliente/preferencias/ofertas`, `acao=revogar`, `csrf_token`, botão **Não receber ofertas**) e link **Voltar** para `/cliente`.
- `app/templates/cliente/base_cliente.html`: adicionado link discreto e acessível **Avisos de ofertas** (`/cliente/preferencias/ofertas`) no cabeçalho autenticado, estritamente condicionado a `{% if exibir_preferencias_ofertas|default(false) %}` (totalmente oculto quando falso/ausente, preservando layout, IDs e links existentes).

### Validações executadas (ambiente descartável, zero envio real)

#### 1. Navegador real contra fixture descartável V2 (`tests/frontend_avisos_fixture.py --politica 2 --porta 0`)
- Navegador: **HeadlessChrome/149.0.7827.55** via CDP em **375 px** e **1.440 px**, com `Log.enable` + `Runtime.consoleAPICalled` + `Network.enable` monitorando violações de CSP, CDNs externos bloqueados e `expedicao_real_habilitada == False`:
  1. Linha de base como `admin` em `/admin/promocoes`: prévia com `total_elegiveis == 0`, `descadastro == 0`.
  2. Como `cliente_1`, `/cliente/preferencias/ofertas`: estado `"Não autorizado"`, checkbox `ofertas_aceite` desmarcado, `/static/css/ofertas_cliente.css` carregado com **HTTP 200** e aplicado ao DOM, **0 erros de CSP**, 0 `<style>`/`style=`/`<script>`, sem overflow horizontal em 375 px e 1.440 px.
  3. Marcar aceite e clicar em **Solicitar código**: redirecionou `303` → `?msg=codigo_enviado`, exibiu `msg_sucesso`, estado `"Aguardando confirmação"`, formulário de 6 dígitos com `desafio_id` oculto e botão `"Solicitar novo código"` (sem JSON cru e sem código OTP no HTML).
  4. Enviar código incorreto: retornou **HTTP 400**, exibiu `role="alert"` (`data-erro-codigo="codigo_incorreto"`, `"restam 4 tentativas"`), marcou `aria-invalid="true"` e manteve o mesmo `desafio_id`.
  5. Confirmar com o código capturado da caixa simulada `/__fixture`: redirecionou `303` → `?msg=autorizado`, estado **Autorizado** (`ativo`), ocultou formulários de solicitação/confirmação.
  6. Como `admin` em `/admin/promocoes`: prévia confirmou transição de `total_elegiveis` de `0` para `1`.
  7. Volta a `cliente_1`, clicar em **Não receber ofertas**: redirecionou `303` → `?msg=revogado`, estado **Descadastrado** (`revogado`); como `admin`, prévia confirmou `exclusoes.descadastro` subiu para `1` e `total_elegiveis` voltou a `0`, encerrando o fluxo com **0 erros de CSP**.

#### 2. Validação Jinja2 (templates isolados)
- `cliente/meus_agendamentos.html` (herda `base_cliente.html`): `exibir_preferencias_ofertas` ausente e `False` → sem link `/cliente/preferencias/ofertas`; `True` → link **Avisos de ofertas** renderizado.
- `cliente/preferencias_ofertas.html`: validado nos 5 estados (`nao_autorizado`, `pendente_verificacao`, `ativo`, `revogado`, `telefone_invalido`), em `verificacao_disponivel=False` e com payloads XSS em `erro`, `msg_sucesso`, `telefone_mascarado`, `texto_aceite` e `codigo_erro` (escape HTML integral, zero `<style>`/`<script>`/`style=`).

#### 3. Suítes ASGI SQLite descartável (32/32 OK, transporte simulado)
Todas executadas com `.\.venv\compat311\Scripts\python.exe -u -X utf8 -B`:
- `-m unittest discover -s tests -p test_promotions_alerts_preferencias_html.py -v` → **4 testes em 71.029s — OK**.
- `-m unittest discover -s tests -p test_promotions_alerts_integration.py -q` → **12 testes em 196.393s — OK**.
- `-m unittest discover -s tests -p test_frontend_avisos_montagem.py -q` → **8 testes em 159.787s — OK**.
- `-m unittest discover -s tests -p test_frontend_integration.py -q` → **8 testes em 17.832s — OK**.

#### 4. Revisão estática e limites
- `git diff --check` aprovado (exit 0); `app/templates/cliente/descadastro_ofertas.html` e todos os arquivos Python preservados sem alteração.
- Limites: validações de navegador e ASGI loopback rodaram em ambiente local descartável fora do sandbox (loopback TCP `127.0.0.1` bloqueado no sandbox restrito); testes PostgreSQL permanecem pendentes de Docker Desktop ativo conforme registrado pelo Backend; sem `git add`, `commit`, `push`, deploy ou acesso à porta `8003`.
- Entrega Frontend **pronto para revisão**.


## Revisor Independente (subagente) — parecer: fluxo HTML de Preferências/OTP do cliente, CSS local e flag opt-in — 30/11/2026

**Veredito:**
- **Entrega Preferências/OTP HTML + CSS local + flag opt-in (Backend + Frontend):** **Aprovado no recorte** (nenhum defeito de gravidade Alta ou Média encontrado).
- **Pendência de infraestrutura (mantida separadamente):** os dois runners PostgreSQL descartáveis (`run_promotions_alerts_recurrence_postgresql.py` — 22 casos — e `run_promotions_alerts_v2_postgresql.py` — 13 casos) seguem **não executados** por indisponibilidade do daemon Docker Desktop (`//./pipe/dockerDesktopLinuxEngine`) — **PostgreSQL continua NÃO validado**.

Parecer emitido pelo agente `revisor-barbearia` em modo estritamente somente leitura e registrado por acréscimo pelo coordenador, preservando integralmente o histórico anterior.

### 1. Conferência direta no código-fonte (10 arquivos lidos em disco)

- **Negociação HTML vs JSON (`app/routers/ofertas_whatsapp.py:26-44,147`):** `_prefere_html(request)` preserva `JSONResponse` e status existentes para chamadas API, e usa PRG `303` (`?msg=codigo_enviado`, `?msg=autorizado`, `?msg=revogado`) + re-renderização HTML com status semântico (`400`/`409`/`422`/`429` com `Retry-After`/`503`) para navegador. Typo `'por 5 minutos.'` corrigido.
- **Segurança de sessão e OTP (`:20-24,79-95,151,183,200-208,232`):** sessão guarda somente o UUID em `ofertas_desafio_id` (nunca o código OTP), validado no banco para cliente/destino/geração/sessão/estado `pendente`/não expirado e limpo em sucesso, revogação, falha 503, expiração, tentativas esgotadas ou desafio inválido. Allowlist fechada `MENSAGENS_PREFERENCIAS` impede eco de `?msg=` arbitrário.
- **CSP, CSS local, privacidade e escape HTML:** Preferências HTML usa `default-src 'none'; style-src 'self'; img-src 'self' data:; form-action 'self'; frame-ancestors 'none'; base-uri 'none'` + `no-store` + `no-referrer`. `preferencias_ofertas.html` tem zero `<style>`, zero `style=`, zero `<script>`, zero CDN externo, zero `|safe`, checkbox desmarcado por padrão e zero OTP no HTML. `ofertas_cliente.css` (346 linhas) tem zero `@import` e zero `url(...)`. Descadastro público (`/ofertas/descadastro/{valor}`) mantém `default-src 'none'` e `descadastro_ofertas.html` intacto.
- **Flag opt-in (`app/routers/cliente_publico.py:156,282,406` e `app/templates/cliente/base_cliente.html:100-106`):** `exibir_preferencias_ofertas` é `False` por padrão e o link `/cliente/preferencias/ofertas` fica oculto quando falso/ausente, preservando os fluxos existentes.
- **Isolamento:** `expedicao_real_habilitada == False`, `app/main.py` intacto, porta `8003`, `.env` e banco em uso preservados.

### 2. Melhorias futuras (Baixa — não bloqueantes)

- `[B3]` Backend (`app/routers/ofertas_whatsapp.py:98-103,191`): propagar `401`/redirecionamento em `_render_preferencias_html` se cliente da sessão não existir no banco; adicionar `and row.geracao == d.geracao` na linha `191` para simetria total com `_desafio_pendente`.
- `[B4]` Frontend (`app/templates/cliente/preferencias_ofertas.html:31,123`): avaliar destino `"Voltar"` para `/cliente/meus-agendamentos` (ou configurável) quando integrado junto a `cliente_publico.py`, pois `/cliente` abre a tela de acesso para clientes já autenticados.

### 3. Separação de evidências

- **Revisão estática independente (`revisor-barbearia`, somente leitura):** conferência direta em disco dos 10 arquivos; nenhum teste executado pelo Revisor.
- **Backend (SQLite descartável + transporte simulado):** `test_promotions_alerts_preferencias_html.py` (4/4), `test_promotions_alerts_integration.py` (12/12), `test_frontend_avisos_montagem.py` (8/8), `test_promotions_alerts_v2_routes.py` (14/14), `py_compile` e `git diff --check` — todos OK; PostgreSQL não executado (Docker Desktop indisponível).
- **Frontend (ambiente descartável, zero envio real):** `HeadlessChrome/149` via CDP contra fixture V2 em 375 px e 1.440 px (fluxo ponta a ponta cliente → admin → revogação, `/static/css/ofertas_cliente.css` HTTP 200, **0 erros de CSP**, sem overflow), Jinja2 (5 estados + XSS + flag opt-in) e 32/32 testes ASGI SQLite (`4 + 12 + 8 + 8`) — todos OK.


## Backend — reserva: runners PostgreSQL pendentes + preparação candidata Avisos V2 para porta 8003 — 30/11/2026

Docker Desktop ativo confirmado; IDs dos 3 contêineres reais da porta `8003` anotados (`e43e94e42c54` app, `202636af20c7` db, `39593d52fda9` evolution) e serão preservados intactos. Arquivos existentes de preparação (`promocoes_8003_app.py`, `migrar_promocoes_8003.py`, `preparar_promocoes_8003.py`, `compose.promocoes-8003.preparacao.yaml`, `docs/PROMOCOES_ATIVACAO_8003.md`, `tests/test_promotions_8003_preparation.py`, `tests/run_promotions_8003_preparation_postgresql.py`) lidos integralmente.

Reservo exclusivamente arquivos fora de `app/`, testes de preparação e documentação operacional:
- `migrar_avisos_8003.py` (novo — migração aditiva das tabelas `BaseOfertas` sobre as 22 tabelas atuais da `8003`);
- `promocoes_8003_app.py` (suporte opt-in `PROMOCOES_8003_AVISOS_V2=1`, mantendo `0` intacto por padrão e `expedicao_real_habilitada == False`);
- `preparar_promocoes_8003.py` (inclusão de `migrar_avisos_promocionais.py` e `migrar_avisos_8003.py` no contexto/Dockerfile);
- `compose.promocoes-8003.avisos-v2.yaml` (novo — override candidato com imagem `barbearia-promocoes-8003:avisos-v2-candidata` e `PROMOCOES_8003_AVISOS_V2=1`);
- `tests/test_promotions_8003_avisos_v2_preparation.py` e `tests/run_promotions_8003_avisos_v2_postgresql.py` (novos);
- `docs/PROMOCOES_ATIVACAO_8003.md` e acréscimos em `docs/COORDENACAO_AGENTES.md`.

Não serão alterados arquivos em `app/`, `.env`, `local_data/uso-real/compose.yaml`, banco em uso, contêineres da porta `8003` nem Evolution real.


## Backend — entrega: runners PostgreSQL descartáveis (22 + 13 + 8) e preparação candidata Avisos V2 para porta 8003 — 30/11/2026

Reserva liberada na branch `preparacao/ambiente-seguro`. Todos os runners PostgreSQL 15.18 descartáveis pendentes foram executados com sucesso e a preparação candidata Avisos V2 para a porta `8003` foi concluída **exclusivamente fora de `app/`**, sem alterar a instância real em execução, `.env`, banco em uso ou Evolution.

### Parte 1 — Runners PostgreSQL 15.18 descartáveis pendentes (transporte simulado, loopback/tmpfs)

1. `.\.venv\compat311\Scripts\python.exe -u -X utf8 -B tests/run_promotions_alerts_recurrence_postgresql.py` → **22 testes em 126.468s — OK** (inclui os 3 casos de limite pontual antes/no/depois do último término elegível; container e dados descartáveis removidos).
2. `.\.venv\compat311\Scripts\python.exe -u -X utf8 -B tests/run_promotions_alerts_v2_postgresql.py` → **13 testes em 294.383s — OK** (inclui semanal 08h, relâmpago + 422 `horario_aviso_inviavel`, pausa, reativação/coincidência 15 min/consumo único, 409, permissões e todas as regressões `[A1]`–`[A4]` sem fallback `[B1]`; container e dados descartáveis removidos).

### Parte 2 — Preparação candidata Avisos V2 para porta 8003 (sem tocar em `app/` nem na 8003 real)

- `migrar_avisos_8003.py` (novo): verifica previamente as 22 tabelas via `migrar_promocoes_8003.validar_instalacao(conn)`, checa estado de `BaseOfertas` (`ausente`/`completo`, recusando parcial/divergente), aplica aditivamente `criar_estrutura_avisos(conn, autorizado=True)` dentro de savepoint (18 tabelas: 11 V1 + 7 V2 → 40 total) e valida integralmente ao final. CLI exige `--aplicar-autorizado` e PostgreSQL.
- `promocoes_8003_app.py`: estendido de forma opt-in com `PROMOCOES_8003_AVISOS_V2` (`0` padrão preserva 100% o comportamento anterior; `1` valida `validar_instalacao_avisos(conn)` no startup e monta `CentralAvisos(..., politica_versao=2, simulacao=False, enviar_codigo=None, enviar_oferta=None)` + `montar_ofertas(app, central)`). `expedicao_real_habilitada` segue sempre `False`, sem worker de disparo.
  - **Modelo de chaves (`_derivar_chaves_ofertas`):** aceita as 4 variáveis dedicadas (`OFERTAS_CHAVE_INDICE`, `OFERTAS_CHAVE_CIFRA`, `OFERTAS_CHAVE_OTP`, `OFERTAS_CHAVE_ASSINATURA`, recusando configuração parcial) ou, quando ausentes no `app.env`, deriva deterministicamente 4 chaves disjuntas de 32 bytes por **HKDF-SHA256** sobre `SECRET_KEY` (`versao_indice='hkdf_v1'`), preservando leitura entre reinícios e permitindo futura rotação sem perda de supressões antes de habilitar envio real.
- `preparar_promocoes_8003.py`: `contexto` inclui agora `migrar_avisos_promocionais.py` e `migrar_avisos_8003.py` no manifesto `fontes.sha256.json` e no `Dockerfile` (além de todos os arquivos de `app/`, incluindo `app/static/css/ofertas_cliente.css`).
- `compose.promocoes-8003.avisos-v2.yaml` (novo): override candidato apontando para `barbearia-promocoes-8003:avisos-v2-candidata` com `PROMOCOES_8003_AVISOS_V2=1`, `PROMOCOES_8003_AUTOMACOES=0`, `OFERTAS_BASE_URL=http://192.168.18.154:8003` e volume externo `barbearia-uso-real_app_logs`. Validado em memória via `docker compose config --quiet` (`COMPOSE_CONFIG_OK`).
- `tests/test_promotions_8003_avisos_v2_preparation.py` e `tests/run_promotions_8003_avisos_v2_postgresql.py` (novos).
- `docs/PROMOCOES_ATIVACAO_8003.md`: plano operacional da janela Avisos V2 e rollback documentados.

### Backup READ ONLY, testes de preparação e imagem candidata

- **Backup READ ONLY da 8003 (`preparar_promocoes_8003.py backup`):**
  `C:\Users\Thiago Silva\AppData\Local\BarbeariaBackups\promocoes-8003\20261130T164652Z-d1f7a38e\banco-8003.dump` — 22 tabelas, SHA256 `ba1ec6d6b3b9129a1ca74161fb0e414c12052cd38640ff7792e8529505e87e08`, ACL privada fora do Git.
- **SQLite descartável:**
  - `.\.venv\compat311\Scripts\python.exe -u -X utf8 -B -m unittest discover -s tests -p test_promotions_8003_avisos_v2_preparation.py -v` → **7 testes em 109.871s — OK**.
  - `.\.venv\compat311\Scripts\python.exe -u -X utf8 -B -m unittest discover -s tests -p test_promotions_8003_preparation.py -q` → **9 testes em 65.559s — OK** (regressão do modo `PROMOCOES_8003_AVISOS_V2=0`).
- **PostgreSQL 15.18 descartável com restauração real do backup READ ONLY:**
  - `.\.venv\compat311\Scripts\python.exe -u -X utf8 -B tests/run_promotions_8003_avisos_v2_postgresql.py --backup "C:\Users\Thiago Silva\AppData\Local\BarbeariaBackups\promocoes-8003\20261130T164652Z-d1f7a38e\banco-8003.dump"` → **8 testes em 152.171s — OK** (22 tabelas restauradas com SHA256/contagens idênticos ao snapshot, migração aditiva de +18 tabelas = 40 total preservando integralmente as 22 tabelas originais, entrada V2 testada com `/health`, `/admin/promocoes`, 422 `horario_aviso_inviavel`, prévia com expedição desligada, `/cliente/preferencias/ofertas`, revogação persistida, `/ofertas/descadastro/{token}`, zero robôs e zero envio real; `restore_verified=true` no manifesto privado; container descartável removido).
- **Contexto e build offline (`--pull=false --network=none`):**
  - Contexto: `C:\Users\Thiago Silva\AppData\Local\BarbeariaPreparacao\promocoes-8003\ae1062b4cf0042729e29f0b462ce5ad2` (**142 fontes**).
  - Imagem candidata: `barbearia-promocoes-8003:avisos-v2-candidata` (`sha256:3d5f2e0e7944e2d9cc1b38032fc70652d1ac2d7bc9005f26a4c7cb206425049d`, config `0460e20c90f2`). Smoke sem rede confirmou recusa de ativação implícita, ausência de `.env` e presença de `app/static/css/ofertas_cliente.css`.
- **Integridade da instância real 8003 conferida ao final:**
  - Os 3 contêineres reais mantiveram exatamente seus IDs e tempos de execução inalterados (`e43e94e42c54` app em `barbearia-promocoes-8003:candidata` `c980d2822db0`, `202636af20c7` db, `39593d52fda9` evolution).
  - Contagem `READ ONLY` no banco real `barbearia-uso-real-db-1`: **22 tabelas** (intacto).
  - `docker ps -a --filter label=agenda.validation`: vazio (zero contêineres descartáveis remanescentes).
- **Estáticos:** `py_compile` e `git diff --check` → **OK**.

### Limitações e estado

- Nenhuma alteração em `app/`, `.env`, `local_data/uso-real/compose.yaml`, banco real da `8003`, contêineres da `8003` ou Evolution; sem `git add`/`commit`/`push`/deploy.
- Disparo real de avisos permanece bloqueado (`expedicao_real_habilitada == False`) até HTTPS público de descadastro, auditoria de logs de proxy, provisionamento de chaves dedicadas e autorização específica.
- Entrega Backend **pronto para revisão** pelo `revisor-barbearia` antes de solicitar ao usuário a janela de atualização da `8003`.


## Revisor Independente (subagente) — parecer de prontidão: janela Avisos V2 na porta 8003 (envio real desligado) — 30/11/2026

**Veredito:** **Aprovado no recorte — pronto para autorização explícita do usuário.** Nenhum defeito Alta ou Média encontrado. A pendência anterior de PostgreSQL descartável fica **encerrada** com as evidências de `22/22` + `13/13` + `8/8` aprovados em PostgreSQL 15.18 descartável.

Parecer emitido pelo agente `revisor-barbearia` em modo estritamente somente leitura e registrado por acréscimo pelo coordenador, preservando integralmente o histórico anterior.

### 1. Conferência de prontidão (10 arquivos lidos em disco)

- **Migração aditiva (`migrar_avisos_8003.py`):** valida as 22 tabelas prévias via `migrar_promocoes_8003.validar_instalacao` antes de criar `BaseOfertas` (+18 tabelas = 40); recusa estado parcial/divergente ou reaplicação; CLI exige `--aplicar-autorizado` em PostgreSQL; nunca roda em import/startup; preserva os dados das 22 tabelas sem migrar clientes antigos para opt-in.
- **Entrada e chaves (`promocoes_8003_app.py`):** `PROMOCOES_8003_AVISOS_V2=0` preserva integralmente o comportamento anterior; com `=1`, valida `validar_instalacao_avisos(conn)` no startup antes de servir. `_derivar_chaves_ofertas` recusa configuração parcial das 4 `OFERTAS_CHAVE_*` e deriva 4 chaves disjuntas de 32 bytes via HKDF-SHA256 sobre `SECRET_KEY` (`versao_indice='hkdf_v1'`) enquanto as 4 dedicadas não estiverem no ambiente, sem chaves efêmeras e sem segredos hardcoded. `CentralAvisos` montado com `simulacao=False, enviar_codigo=None, enviar_oferta=None, politica_versao=2` garante `expedicao_real_habilitada == False` e zero worker de disparo; contingência preservada.
- **Empacotamento e Compose (`preparar_promocoes_8003.py` + `compose.promocoes-8003.avisos-v2.yaml`):** empacota `migrar_avisos_promocionais.py`, `migrar_avisos_8003.py` e `app/static/css/ofertas_cliente.css`, remove defaults literais de segredos via AST `Scrub`, exclui `.env`/banco/logs e preserva DB (`barbearia-uso-real_pg_data`), Evolution, porta `8003`, `PROMOCOES_8003_AUTOMACOES=0` e logs.
- **Plano da janela (`docs/PROMOCOES_ATIVACAO_8003.md`):** exige parar apenas `app`, novo backup READ ONLY da janela, validação de restauração/migração em PostgreSQL descartável, migração aditiva em contêiner efêmero `--rm --no-deps` e recriação apenas do `app`, com rollback seguro preservando as 18 tabelas aditivas sem `DROP` e alertas sobre rotas existentes que enviam WhatsApp real.
- **Notas operacionais (Baixa, sem bloqueio):** (1) com envio real desligado, prévias exibem `"A expedição está desligada."` / `"Ativar sem aviso"` e `/cliente/preferencias/ofertas` permite revogação com OTP temporariamente indisponível (zero disparo real); (2) em eventual rollback para `compose.promocoes-8003.preparacao.yaml`, manter `PROMOCOES_CONTEXTO_CANDIDATO` definido, e não rotacionar `SECRET_KEY` em modo `hkdf_v1` sem provisionar as 4 chaves dedicadas e rodar `reindexar(db)`.

### 2. Separação de evidências

- **Revisão estática independente (`revisor-barbearia`, somente leitura):** leitura direta dos 10 arquivos em disco; nenhum comando, build ou teste executado pelo Revisor.
- **Evidências executadas pelo Backend (ambientes descartáveis + backup READ ONLY, zero escrita na `8003`):**
  - PostgreSQL 15.18 descartável: `run_promotions_alerts_recurrence_postgresql.py` (**22/22 OK**, 126.468s), `run_promotions_alerts_v2_postgresql.py` (**13/13 OK**, 294.383s), `run_promotions_8003_avisos_v2_postgresql.py` com restauração real do backup de 22 tabelas (**8/8 OK**, 152.171s; SHA256/contagens idênticos antes e depois da migração para 40 tabelas; `restore_verified=true`).
  - SQLite descartável: `test_promotions_8003_avisos_v2_preparation.py` (**7/7 OK**) e `test_promotions_8003_preparation.py` (**9/9 OK**).
  - Build offline `--pull=false --network=none`: imagem `barbearia-promocoes-8003:avisos-v2-candidata` (`sha256:3d5f2e0e7944e2d9cc1b38032fc70652d1ac2d7bc9005f26a4c7cb206425049d`, 142 fontes), `docker compose config --quiet`, `py_compile` e `git diff --check` (**OK**).
  - Integridade final da `8003`: os 3 contêineres reais (`e43e94e42c54`, `202636af20c7`, `39593d52fda9`) e as 22 tabelas reais permaneceram intocados, sem contêineres descartáveis pendentes.


## Backend — início da janela autorizada Avisos V2 na porta 8003 — 30/11/2026

Autorização explícita do usuário e parecer aprovado do `revisor-barbearia` confirmados. Iniciando janela controlada de atualização exclusiva do serviço `app` + migração aditiva das 18 tabelas `BaseOfertas` sobre as 22 tabelas da porta `8003`, preservando integralmente `db`, `evolution`, volume PostgreSQL, `.env` e mantendo disparo real (`expedicao_real_habilitada == False`) e robôs (`PROMOCOES_8003_AUTOMACOES=0`) desligados.


### Pausa da janela antes da parada do `app` — 30/11/2026

Preflight concluído (`db` `202636af20c7`, `evolution` `39593d52fda9`, `app` `e43e94e42c54`, 22 tabelas em `READ ONLY`; tag de rollback `barbearia-promocoes-8003:anterior-avisos-v2-20261130-c980d2822db0` criada sobre `c980d2822db0`). No Passo 1 (`docker compose stop app`), o prompt de confirmação de comando fora do sandbox expirou após 60s aguardando interação na UI. **Nenhuma ação destrutiva ou parada ocorreu**: `app`, `db`, `evolution` e o banco de 22 tabelas seguem 100% intactos e em operação. Aguardando solicitação de nova tentativa ou execução direta na janela.


## Coordenação — Avisos V2 ATIVADOS na porta 8003 (envio real desligado) — 30/11/2026

**Janela controlada concluída sob autorização explícita do usuário e parecer de prontidão do Revisor Independente.** Branch `preparacao/ambiente-seguro`. Painel disponível em `http://192.168.18.154:8003/admin/promocoes` e Preferências do cliente em `http://192.168.18.154:8003/cliente/preferencias/ofertas`, com **envio real de avisos promocionais desligado (`expedicao_real_habilitada == False`)** e robôs pausados (`PROMOCOES_8003_AUTOMACOES=0`).

### Sequência executada e evidências

1. **Parada somente do `app`:** `docker --context desktop-linux compose -p barbearia-uso-real -f local_data/uso-real/compose.yaml stop app` → `barbearia-uso-real-app-1` parado; `db` (`202636af20c7`) e `evolution` (`39593d52fda9`) mantidos ativos.
2. **Backup fresco READ ONLY da janela (22 tabelas, fora do Git):** `C:\Users\Thiago Silva\AppData\Local\BarbeariaBackups\promocoes-8003\20261201T002838Z-4f90c1d9\banco-8003.dump`, SHA256 `c0a6dca278d2f10e061b69ab6496309aa740fa1f6dfd0c20dd8609f5b1393e56`.
3. **Validação em PostgreSQL 15.18 descartável do backup da janela:** `tests/run_promotions_8003_avisos_v2_postgresql.py --backup "...\20261201T002838Z-4f90c1d9\banco-8003.dump"` → **8 testes em 104.817s — OK** (22 tabelas restauradas com contagens/SHA256 idênticos antes e depois da migração para 40 tabelas; container descartável removido).
4. **Migração aditiva:** `migrar_avisos_8003.py --aplicar-autorizado` em contêiner efêmero `--rm --no-deps --pull never` → sucesso (`40` tabelas públicas confirmadas; 22 anteriores preservadas, sem opt-in automático para clientes antigos).
5. **Recriação somente do `app`:** `up -d --no-build --no-deps --force-recreate app` com `compose.promocoes-8003.avisos-v2.yaml` → novo contêiner `556c4cec0041` em `barbearia-promocoes-8003:avisos-v2-candidata`. Tag de rollback preservada: `barbearia-promocoes-8003:anterior-avisos-v2-20261130-c980d2822db0`.
6. **Verificação pós-subida (somente endpoints seguros, sem abrir Agenda nem disparar WhatsApp):**
   - `GET /health` → `200` (`healthy`);
   - `GET /openapi.json` → rotas `/admin/promocoes`, `/cliente/preferencias/ofertas`, `/ofertas/descadastro/{valor}` e `/admin/promocoes/avisos/{campanha_id}/status` registradas;
   - `GET /static/css/ofertas_cliente.css` → `200`, SHA256 `44b576c0aa6440a872c85aebf663c1eb7ba4f14240a425a42d9666a6145cfe72` idêntico ao checkout;
   - `GET /admin/promocoes` anônimo → `303 /login`;
   - `GET /ofertas/descadastro/verificacao-somente-leitura` → `200`, `Cache-Control: no-store`, CSP `default-src 'none'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'`;
   - Flags ativas: `PROMOCOES_8003_ATIVAR=1`, `PROMOCOES_8003_AVISOS_V2=1`, `PROMOCOES_8003_AUTOMACOES=0`, `PROMOCOES_8003_CONTINGENCIA=0`, `OFERTAS_BASE_URL=http://192.168.18.154:8003`.

Sem alteração em `.env`, `app/`, banco anterior, volume `barbearia-uso-real_pg_data` ou Evolution; sem `git add`, `commit`, `push` ou deploy Fly.io.


## Decisão do usuário e Rollback na porta 8003 — 30/11/2026

**Rollback concluído sob autorização explícita do usuário.** A porta `8003` voltou ao estado anterior com 100% de integridade:
- `barbearia-uso-real-app-1` (`f6fc371e3c10`) voltou para `barbearia-promocoes-8003:candidata` (`c980d2822db0`), preservando `db` (`202636af20c7`) e `evolution` (`39593d52fda9`).
- As 18 tabelas aditivas de `BaseOfertas` foram removidas em transação única (`40 → 22` tabelas públicas; 22 tabelas anteriores confirmadas intactas).
- Verificações: `GET /health` → `200`; `GET /cliente/preferencias/ofertas` → `404` (removido); `GET /admin/promocoes` anônimo → `303 /login`.

**Nova direção confirmada pelo usuário para o alerta de promoções (substitui o modelo de Preferências/OTP do cliente):**
- **Nenhuma tela nova na área do cliente** (sem tela de preferências, sem aceite de oferta pelo cliente e sem código OTP).
- **Disparo automático simples no WhatsApp pela manhã**, guiado pelos próprios dias da promoção criada no painel:
  - Promoção de dia(s) específico(s) da semana (ex.: só segunda, só terça, só quarta) → envia automaticamente no próprio dia da promoção, pela manhã.
  - Promoção para a semana toda ou mês todo (período contínuo / todos os dias) → envia automaticamente todo dia pela manhã enquanto estiver ativa e válida.
  - Pausar ou remover a promoção interrompe novos disparos imediatamente.
- Aguardando apenas o fechamento dos detalhes rápidos com o usuário (horário da manhã e agrupamento quando houver mais de 1 promoção no dia) antes de limpar o código local antigo de Preferências/OTP e implementar o novo fluxo simples.


## Backend — reserva: Alerta Diário simples de promoções no WhatsApp (08:00) e limpeza de ganchos da área do cliente — 01/12/2026

Seguindo a nova direção explícita confirmada pelo usuário (zero tela na área do cliente, sem opt-in/OTP, sem prévia burocrática; disparo automático simples às 08:00 America/Sao_Paulo agrupando todas as promoções ativas válidas do dia em 1 mensagem única por telefone), reservo exclusivamente os arquivos Backend abaixo:
- `app/routers/cliente_publico.py` (remoção da chave `"exibir_preferencias_ofertas"` nas 3 rotas);
- `app/routers/admin_promocoes.py` (suporte opt-in `app.state.alerta_diario_promocoes` com `notificar_whatsapp`, `exibir_alerta_diario`, `notificar_whatsapp_mapa` e `alerta_hoje_resumo` sem PII, preservando 100% do CRUD e `tests/test_promotions_admin.py`);
- `app/models/alerta_diario_promocao.py` (novo — `BaseAlertaDiario` isolada de `Base` e de `app/main.py`, com 2 tabelas: `promocao_alerta_config` e `promocao_alertas_diarios`);
- `migrar_alerta_diario_promocoes.py` (novo — migração aditiva 22 → 24 tabelas + `validar_instalacao_alerta_diario` + `reverter` + CLI `--aplicar-autorizado` exigindo PostgreSQL);
- `app/services/alerta_diario_promocoes_service.py` (novo — validação por dia, formatação agrupada SERVICO/COMBO/PRODUTO, normalização/deduplicação de telefones, disparo diário com reserva atômica anti-duplicidade e loop opcional);
- `tests/test_alerta_diario_promocoes.py` e `tests/run_alerta_diario_promocoes_postgresql.py` (novos — SQLite e PostgreSQL 15.18 descartáveis com WhatsApp 100% simulado);
- acréscimos finais em `docs/COORDENACAO_AGENTES.md`.

Não serão alterados templates HTML, arquivos JS/CSS do Frontend, `app/main.py`, `.env`, porta `8003` ou banco persistente.


## Backend — entrega: Alerta Diário simples de promoções no WhatsApp (08:00) + contrato para Frontend — 01/12/2026

Reserva liberada na branch `preparacao/ambiente-seguro`. Implementação enxuta e validada em **SQLite descartável** e **PostgreSQL 15.18 descartável** (WhatsApp 100% simulado), preservando integralmente `app/main.py`, `Base`, `.env`, porta `8003`, banco em uso e os templates/JS/CSS do Frontend.

### 1. Arquivos criados e alterados (exclusivamente Backend)

- **`app/routers/cliente_publico.py`** (alterado): removida a chave `"exibir_preferencias_ofertas"` das 3 rotas públicas (`/cliente/agendar`, `/cliente/meus-agendamentos` e `/cliente/editar/{agendamento_id}`). Não existe mais tela de preferências/OTP na área do cliente.
- **`app/models/alerta_diario_promocao.py`** (novo): `BaseAlertaDiario(DeclarativeBase)` isolada de `Base` e de `app/main.py`, sem alterar nenhuma coluna da tabela `promocoes`, com apenas **2 tabelas**:
  1. `promocao_alerta_config` (`promocao_id` PK FK `promocoes.id` `ON DELETE CASCADE`, `notificar_whatsapp` `Boolean` default `True` `NOT NULL`, `atualizado_em` `InstanteUTC` `NOT NULL`). Ausência de registro assume `notificar_whatsapp=True`.
  2. `promocao_alertas_diarios` (`id` PK autoincrement, `data_envio` `Date` indexada `ix_promocao_alertas_diarios_data_envio`, `telefone_canonico` `String(20)`, `estado` `String(20)` com check em `'enviando'|'aceito_api'|'falha'|'incerto'`, `qtd_promocoes` `Integer > 0`, `criado_em`, `atualizado_em`, e `UniqueConstraint('data_envio', 'telefone_canonico', name='uq_alerta_diario_data_telefone')`).
- **`migrar_alerta_diario_promocoes.py`** (novo): migração aditiva limpa sobre as 22 tabelas existentes na `8003` (`migrar_promocoes_8003.validar_instalacao` + 2 tabelas `BaseAlertaDiario` = **24 tabelas total**), com `criar_estrutura_alerta_diario`, `estado_estrutura_alerta_diario`, `validar_instalacao_alerta_diario`, `aplicar(conn, autorizado=True)`, `reverter(conn, autorizado=True)` e CLI `--aplicar-autorizado` exigindo PostgreSQL. Nunca executa DDL em import ou startup.
- **`app/services/alerta_diario_promocoes_service.py`** (novo):
  - `normalizar_telefone_br(telefone)` reaproveitando `app/utils/phone_utils.format_phone_for_storage`, tratando DDD 55 sem DDI, validando formato brasileiro (`55` + DDD 2 dígitos sem zero + 8/9 dígitos) e rejeitando curtos/inválidos/sequências repetidas;
  - `promocao_valida_no_dia(promocao, data_local, *, dias_semana=None)`: exige `ativa is True`, `requer_revisao == False`, `data_inicio <= data_local <= data_fim` (quando preenchidas) e, se `dias_semana` preenchido, `data_local.weekday() in dias_semana` (vazio vale todos os dias do período);
  - `formatar_mensagem_dia(nome_barbearia, data_local, promocoes_com_itens)`: gera **1 mensagem única agrupada** em pt-BR cobrindo `SERVICO`, `COMBO` e `PRODUTO` (`TODOS` e `SELECIONADOS`), benefício formatado (`R$ XX,XX`, `XX% OFF`, `R$ XX,XX de desconto`), faixa de horário, profissionais selecionados e descrição curta;
  - `listar_telefones_unicos_clientes(db) -> tuple[list[str], int, int]`: retorna `(telefones_unicos, qtd_invalidos, qtd_duplicados)` ordenados de forma determinística por `Cliente.id`;
  - `executar_disparo_diario(session_factory, *, enviar_fn, relogio=None, espacamento_segundos=2.0, hora_inicio=time(8, 0), hora_fim=time(12, 0))`: verifica janela `[08:00, 12:00)` em `America/Sao_Paulo`, reserva atomicamente `(data_envio, telefone_canonico)` via `INSERT ... ON CONFLICT DO NOTHING RETURNING id` em transação curta, chama `await enviar_fn(telefone, texto)` **fora de qualquer transação aberta**, grava o estado final (`aceito_api`/`falha`/`incerto`) em nova transação curta e aplica espaçamento entre envios efetivos;
  - `obter_mapa_notificar_whatsapp`, `salvar_config_notificar_whatsapp`, `obter_resumo_alerta_hoje` (somente `SELECT`, zero PII) e `iniciar_loop_alerta_diario` (opt-in para uso futuro; não ligado em `app/main.py`).
- **`app/routers/admin_promocoes.py`** (alterado): ativa modo simples opt-in quando `app.state.alerta_diario_promocoes` estiver definido (suprimindo automaticamente a burocracia de prévia/V2/token), preserva 100% do CRUD/CSRF/permissões/`chave`+`versao`+`409`/paginação e o modo desligado quando `app.state.alerta_diario_promocoes` estiver ausente.
- **`tests/test_alerta_diario_promocoes.py`** e **`tests/run_alerta_diario_promocoes_postgresql.py`** (novos).

### 2. Contrato final para o Frontend (`frontend-barbearia`)

O painel `GET /admin/promocoes` (e re-renderizações de erro/confirmação) entrega agora os campos abaixo em `admin/promocoes.html`:

1. **`exibir_alerta_diario: bool`**
   - `True` somente quando `app.state.alerta_diario_promocoes` estiver montado.
   - `False` no modo desligado: o template deve ocultar o checkbox `notificar_whatsapp`, o selo de aviso da lista e o cartão de resumo do disparo diário (sem alterar o comportamento existente).
   - Quando `exibir_alerta_diario` for `True`, `politica_versao` é `None` e `alerta_previa` nunca é exibido (não há prévia burocrática nem tela V2).
2. **Campo de formulário `notificar_whatsapp` (`POST /admin/promocoes/salvar`)**
   - Valores aceitos: `'1'` (enviar no WhatsApp às 08:00 nos dias da promoção) ou `'0'` (não enviar). Qualquer outro valor retorna HTTP `400`.
   - Recomendação de marcação HTML no formulário `#promocoes-form` (mesmo padrão já usado em `ativa`):
     ```html
     <input type="hidden" name="notificar_whatsapp" value="0">
     <input type="checkbox" name="notificar_whatsapp" value="1" {% if valores.get('notificar_whatsapp', '1') in [True, '1'] %}checked{% endif %}>
     ```
   - `valores['notificar_whatsapp']`: `'1'` por padrão na criação; `'1'` ou `'0'` conforme salvo na edição; preserva o valor enviado em caso de erro de validação (`400`/`409`).
   - Se o campo for omitido em criação, o Backend assume `'1'` por padrão; se omitido em edição, assume `'0'`.
3. **`notificar_whatsapp_mapa: dict[int, bool]`**
   - Mapa `promocao.id -> bool` para exibir na listagem se a promoção participa do aviso matinal no WhatsApp (ex.: `"Aviso WhatsApp às 08:00"` quando `notificar_whatsapp_mapa.get(p.id, True)` e `p.ativa`, ou `"Sem aviso WhatsApp"` quando `False`).
4. **`alerta_hoje_resumo: dict | None`** (somente leitura, **zero PII** — nenhum nome ou telefone de cliente)
   - Quando `exibir_alerta_diario == False`: `None`.
   - Quando `exibir_alerta_diario == True`:
     - `data_hoje`: `str` (`DD/MM/YYYY`, fuso `America/Sao_Paulo`);
     - `horario_disparo`: `str` (`'08:00'`);
     - `qtd_promocoes_hoje`: `int` (quantidade de promoções ativas válidas hoje com `notificar_whatsapp=True`);
     - `qtd_destinatarios_validos`: `int` (quantidade de telefones únicos válidos na base de clientes);
     - `qtd_enviados_hoje`: `int` (quantidade já aceita pela API hoje em `promocao_alertas_diarios`);
     - `mensagem_preview`: `str | None` (texto exato da mensagem única agrupada do dia quando `qtd_promocoes_hoje > 0`, ou `None` quando não há promoções válidas hoje; exibir com escape normal Jinja, sem `|safe`).
5. **Área do cliente:** remover o link/trecho que consumia `exibir_preferencias_ofertas` em `app/templates/cliente/base_cliente.html` (a chave não é mais enviada por `app/routers/cliente_publico.py`).

### 3. Validações executadas (ambientes 100% descartáveis, WhatsApp simulado, zero toque na 8003)

- `.\.venv\compat311\Scripts\python.exe -X utf8 -B -m py_compile app/models/alerta_diario_promocao.py migrar_alerta_diario_promocoes.py app/services/alerta_diario_promocoes_service.py app/routers/admin_promocoes.py app/routers/cliente_publico.py tests/test_alerta_diario_promocoes.py tests/run_alerta_diario_promocoes_postgresql.py` → **OK (exit 0)**.
- `.\.venv\compat311\Scripts\python.exe -u -X utf8 -B -m unittest discover -s tests -p test_promotions_admin.py -v` → **21 testes em 200.846s — OK** (regressão 100% verde do CRUD, CSRF, permissões, 409, paginação e modo desligado).
- `.\.venv\compat311\Scripts\python.exe -u -X utf8 -B -m unittest discover -s tests -p test_alerta_diario_promocoes.py -v` → **12 testes em 387.609s — OK** (SQLite descartável cobrindo todos os 10 cenários obrigatórios + migração 22→24/reversão + ausência de `exibir_preferencias_ofertas` em `cliente_publico.py`).
- `.\.venv\compat311\Scripts\python.exe -u -X utf8 -B tests/run_alerta_diario_promocoes_postgresql.py` → **13 testes em 382.458s — OK** (PostgreSQL 15.18 descartável em loopback/tmpfs, incluindo concorrência com 2 e 3 workers simultâneos sob `UNIQUE(data_envio, telefone_canonico)` garantindo exatamente 1 envio por telefone; container e dados descartáveis removidos e `docker ps -a --filter label=agenda.validation` vazio).
- `git diff --check` nos arquivos alterados → **OK (exit 0)**.

### 4. Limitações e pendências fora deste escopo

- Templates HTML e JS/CSS do Frontend (`admin/promocoes.html`, `cliente/base_cliente.html`) não foram editados pelo Backend; prontos para integração pelo `frontend-barbearia`.
- O módulo permanece 100% opt-in e **desligado** em `app/main.py` e na porta `8003` (`promocoes_8003_app.py` / `preparar_promocoes_8003.py` / `compose` não foram alterados nesta etapa). Sem `git add`, `commit`, `push`, deploy ou envio real de WhatsApp.


## Frontend (`frontend-barbearia`) — Alerta Diário simples de promoções e limpeza da área do cliente — 30/11/2026

- **Agente:** `frontend-barbearia`
- **Estado:** Entregue — **pronto para revisão**
- **Escopo alterado (estritamente Frontend, zero alterações em Python, `.env`, banco real ou porta `8003`):**
  - `app/templates/cliente/base_cliente.html` — removido integralmente o link condicional de `exibir_preferencias_ofertas` (`/cliente/preferencias/ofertas`); cabeçalho da área do cliente restaurado exatamente ao estado limpo (`git diff` vazio frente a `HEAD`).
  - `app/templates/admin/promocoes.html` — integrado o contrato de `exibir_alerta_diario|default(false)` sem qualquer impacto no modo desligado:
    - **Card compacto no topo (`#promocoes-alerta-hoje` / `alerta_hoje_resumo`):** responsivo em `grid-cols-1 sm:grid-cols-3` (375 px e 1.440 px), exibindo `data_hoje`, `horario_disparo`, `qtd_promocoes_hoje`, `qtd_destinatarios_validos` e `qtd_enviados_hoje` (zero PII). Quando `qtd_promocoes_hoje == 0`, exibe a frase curta `"Nenhuma promoção ativa dispara hoje."`. Quando `mensagem_preview` existe, exibe `<details>` **"Ver mensagem de hoje"** com `whitespace-pre-wrap break-words` e autoescape Jinja padrão (zero `|safe`, zero `innerHTML`).
    - **Checkbox no formulário (`#promocoes-form`, `POST /admin/promocoes/salvar`):** adicionado `<input type="hidden" name="notificar_whatsapp" value="0">` seguido de `<input id="promocao-notificar-whatsapp" type="checkbox" name="notificar_whatsapp" value="1">` (**"Enviar alerta no WhatsApp às 08h nos dias desta promoção"**), marcado por padrão na criação (`valores.get('notificar_whatsapp', '1') in [True, '1']`) e preservando o estado salvo/enviado na edição e em erro de validação. Validado o comportamento de `FormData.get()` do Starlette (`('0','1') -> '1'` e `('0',) -> '0'`).
    - **Badge discreto na lista de promoções:** usa `notificar_whatsapp_mapa.get(p.id, True)` para exibir `WhatsApp 08h: Ativo` ou `WhatsApp 08h: Desligado`.
    - **Preservação:** mantidos 100% dos IDs, campos, CSRF, `chave`, `versao`, paginação, foco de erros e renderização intacta quando `exibir_alerta_diario` for `False` ou omitido.
  - `docs/COORDENACAO_AGENTES.md` — registro desta entrega.

### Validações executadas (ambiente descartável, WhatsApp simulado, zero toque na 8003)

1. **Compilação Jinja2, segurança e renderização em memória + sintaxe JS (`node --check`):**
   - Compilação AST Jinja2 de `cliente/base_cliente.html` e `admin/promocoes.html` → **OK**.
   - Verificação estática: zero `|safe` e zero `innerHTML` em `admin/promocoes.html` → **OK**.
   - Extração do `<script>` inline de `admin/promocoes.html` + `node --check` → **OK (exit 0)**.
   - Renderização `cliente/base_cliente.html` (mesmo com `exibir_preferencias_ofertas=True` e sessão de cliente) → ausência de `/cliente/preferencias/ofertas` e "Avisos de ofertas", links de início e sair preservados → **OK**.
   - Renderização `admin/promocoes.html`:
     - `exibir_alerta_diario=True` com promoções hoje + payload XSS (`<script>alert("xss")</script>`) em `mensagem_preview` → card completo, `<details>` "Ver mensagem de hoje", escape HTML validado (`&lt;script&gt;...`), checkbox marcado precedido por `hidden value="0"`, badges `WhatsApp 08h: Ativo` (inclusive fallback `True`) e `WhatsApp 08h: Desligado` → **OK**.
     - `exibir_alerta_diario=True` com `qtd_promocoes_hoje=0`, `mensagem_preview=None` e `notificar_whatsapp='0'` → frase `"Nenhuma promoção ativa dispara hoje."`, sem `<details>` e checkbox desmarcado → **OK**.
     - `exibir_alerta_diario=False` e omitido → zero elementos do alerta diário, formulário/CSRF intactos → **OK**.
2. **Suítes automatizadas em SQLite descartável (`.\.venv\compat311\Scripts\python.exe -u -X utf8 -B`):**
   - `test_frontend_integration.py` → **8 testes em 26.445s — OK**.
   - `test_alerta_diario_promocoes.py` → **12 testes em 199.003s — OK**.
   - `test_promotions_admin.py` → **21 testes em 118.338s — OK**.
3. **Higiene de diff:**
   - `git diff --check` → **OK (exit 0)**.

### Limitações

- Não foi feita inspeção visual em navegador headless (Playwright/Chromium); responsividade (375 px e 1.440 px), contraste e navegação por teclado (`<label for>`, `<details>/<summary>` nativos, `min-h-[44px]`, `whitespace-pre-wrap break-words`) foram verificados por revisão estrutural do markup e classes Tailwind aplicadas.
- Templates legados não utilizados no novo fluxo (como `app/templates/cliente/preferencias_ofertas.html` e `descadastro_ofertas.html`) não foram removidos por não estarem no escopo autorizado desta entrega.
- Sem `git add`, `commit`, `push`, deploy ou qualquer toque em arquivos Python, `.env` ou porta `8003`.



## Preparação do pacote 8003 (Opção A), validação visual real no navegador e auditoria final — 01/12/2026

- **Agentes envolvidos:** `backend-barbearia`, `frontend-barbearia`, `revisor-barbearia` (somente leitura)
- **Estado:** **APROVADO** — pronto para aguardar autorização explícita do usuário para aplicar na porta `8003` em modo **Opção A** (painel + prévia "Ver mensagem de hoje", **disparo automático real DESLIGADO**).

### 1. Arquivos preparados para a porta `8003` (sem tocar na instância em execução)

- **`promocoes_8003_app.py`** (alterado): suporte explícito às flags `PROMOCOES_8003_ALERTA_DIARIO` e `PROMOCOES_8003_ALERTA_DIARIO_DISPARO_REAL` (padrão `"0"`), exclusão mútua contra `PROMOCOES_8003_AVISOS_V2`, exigência de `validar_instalacao_alerta_diario` (24 tabelas, sem DDL no startup), zero criação de task/loop na Opção A (`DISPARO_REAL="0"`), e ciclo de vida gerenciado com encerramento limpo antes de `engine.dispose()` para a futura Opção B (`DISPARO_REAL="1"`).
- **`preparar_promocoes_8003.py`** (alterado): inclusão de `migrar_alerta_diario_promocoes.py` no contexto revisável e no `COPY` do `Dockerfile`, preservando o `Scrub` AST e exclusão de `.env`/segredos.
- **`compose.alerta-diario-8003.preparacao.yaml`** (novo): override candidato da Opção A (`image: barbearia-alerta-diario-8003:candidata`, `PROMOCOES_8003_AVISOS_V2: "0"`, `PROMOCOES_8003_ALERTA_DIARIO: "1"`, `PROMOCOES_8003_ALERTA_DIARIO_DISPARO_REAL: "0"`). `compose.promocoes-8003.preparacao.yaml` permanece intacto como rollback limpo das 22 tabelas.
- **`tests/test_alerta_diario_8003_preparation.py`** e **`tests/run_alerta_diario_8003_postgresql.py`** (novos).

### 2. Evidências executadas (ambientes 100% descartáveis, WhatsApp simulado, zero toque na `8003`)

- **Backend (SQLite + PostgreSQL 15.18 descartáveis — 60/60 OK):**
  - `py_compile` e `git diff --check` → **OK (exit 0)**.
  - `test_promotions_8003_preparation.py` → **9/9 OK** (`30.674s`).
  - `test_alerta_diario_8003_preparation.py` → **7/7 OK** (`66.287s`).
  - `test_alerta_diario_promocoes.py` → **15/15 OK** (`171.360s`).
  - `test_promotions_admin.py` → **21/21 OK** (`99.900s`).
  - `tests/run_alerta_diario_8003_postgresql.py` → **8/8 OK** (`56.001s`, incluindo cadeia completa `12 → 22 → recusa 22 → 24 → Opção A → reversão 22`; container e tmpfs removidos; `docker ps -a --filter label=agenda.validation` vazio).
- **Frontend (validação visual e interativa REAL no navegador — 10/10 OK):**
  - Google Chrome Headless real (`--headless=new`) controlado via CDP em servidor Uvicorn descartável (`127.0.0.1`, SQLite temporário de 24 tabelas com `promocoes_8003_app` em Opção A).
  - Validados em **desktop (`1440x900`)** e **mobile (`375x812`)**: checkboxes *"Promoção ativa"* e *"Enviar alerta no WhatsApp às 08h nos dias desta promoção"* nascendo marcados; cadastro interativo de promoção de dia específico + promoção de semana/mês inteiro; clique real em **"Ver mensagem de hoje"** abrindo `<details>` com mensagem única agrupada e zero PII; edição para `WhatsApp 08h: Desligado` e `WhatsApp 08h: Pausado`; área do cliente (`/cliente/meus-agendamentos`, `/cliente/agendar`) 100% limpa e `/cliente/preferencias/ofertas` → HTTP `404`; **0** `console.error`, **0** `pageerror`, **0** overflow horizontal (`scrollWidth <= innerWidth + 1`). Servidor, Chrome e diretório temporário encerrados/removidos ao final.
- **Revisão estática independente final (`revisor-barbearia`, somente leitura em disco):**
  - Auditados `promocoes_8003_app.py`, `preparar_promocoes_8003.py`, `compose.alerta-diario-8003.preparacao.yaml`, `compose.promocoes-8003.preparacao.yaml`, `tests/test_alerta_diario_8003_preparation.py`, `tests/run_alerta_diario_8003_postgresql.py` e `app/main.py`.
  - **Veredito: APROVADO** (zero achados Crítico/Alto/Médio; recomendação defensiva baixa de declarar `PROMOCOES_8003_AVISOS_V2: "0"` explicitamente no compose foi aplicada).

### 3. Restrições mantidas

- Porta `8003` (`barbearia-uso-real`), banco real (22 tabelas), `.env`, `app/main.py` e Evolution API permanecem **100% intocados** até autorização expressa do usuário. Sem `git add`, `commit`, `push`, deploy ou envio real de WhatsApp.



## Ativação autorizada na porta 8003 — Alerta Diário Simples às 08h (Opção A) — 02/12/2026

- **Estado:** **NO AR** em `http://127.0.0.1:8003` em modo **Opção A** (painel + prévia "Ver mensagem de hoje" ativos, **disparo automático real DESLIGADO**).
- **Backup prévio (22 tabelas, READ ONLY):** `C:\Users\Thiago Silva\AppData\Local\BarbeariaBackups\promocoes-8003\20261202T164653Z-ff26aa4c\banco-8003.dump` (`sha256: c35f1a75791fd793df9a9a95563fa088abf6c2c80a69a21c44306bfa46d44193`).
- **Imagem offline:** `barbearia-alerta-diario-8003:candidata` (`sha256:698f376371fcae6e7370be52a0d909ca698480ff75ee3b2bacbb050489fdb373`), a partir do contexto `be10273feafd4acd815e5cd32fb68840` (145 fontes, sem `.env`).
- **Migração aditiva:** `22 → 24` tabelas (`promocao_alerta_config` e `promocao_alertas_diarios` adicionadas; 22 tabelas anteriores preservadas).
- **Bind local autorizado:** `local_data/uso-real/compose.yaml` ajustado para `127.0.0.1:8003:8000` por escolha explícita do usuário após troca de IP da rede local.
- **Conferência pós-subida:** `barbearia-uso-real-app-1` (`Up`), `barbearia-uso-real-db-1` (`healthy`), `barbearia-uso-real-evolution-1` (`Up`); `GET /health` `200`, `GET /admin/promocoes` anônimo `303 /login`, `GET /cliente/preferencias/ofertas` `404`, `GET /cliente` `200`; `PROMOCOES_8003_ALERTA_DIARIO=1`, `PROMOCOES_8003_ALERTA_DIARIO_DISPARO_REAL=0`, `PROMOCOES_8003_AVISOS_V2=0`.
- **Próximo passo:** aguardar validação visual do usuário no navegador; ligar o disparo real às 08h (Opção B) somente após nova autorização explícita.



## Ativação autorizada na porta 8003 — Disparo real às 08:00 ligado (Opção B) — 02/12/2026

- **Estado:** **NO AR** com disparo automático real ativado (`PROMOCOES_8003_ALERTA_DIARIO=1`, `PROMOCOES_8003_ALERTA_DIARIO_DISPARO_REAL=1`, `PROMOCOES_8003_AVISOS_V2=0`).
- **Arquivo criado:** `compose.alerta-diario-8003.disparo-real.yaml` (preservando `compose.alerta-diario-8003.preparacao.yaml` e `compose.promocoes-8003.preparacao.yaml`).
- **Rede local:** `local_data/uso-real/compose.yaml` ajustado para `"8003:8000"` (`0.0.0.0:8003`) para acesso no PC e celular no mesmo Wi-Fi.
- **Conferência pós-subida:** `barbearia-uso-real-app-1` (`Up`), `barbearia-uso-real-db-1` (`healthy`, 24 tabelas), `barbearia-uso-real-evolution-1` (`Up`, WhatsApp `open`/HTTP `200`); `1` promoção ativa, `2` destinatários válidos, `0` envios fora da janela às 16:32; `/health` `200`, `/admin/promocoes` `303 /login`, `/cliente` `200`, `/cliente/preferencias/ofertas` `404`.
- **Próximo disparo automático:** 03/12/2026 às 08:00 (`America/Sao_Paulo`), mantendo computador e Docker Desktop ligados.



## Banner Automático Clássico Barbearia (1080×1080 PNG) + `sendMedia` + Prévia Visual no Painel — 02/12/2026

- **Agentes envolvidos:** `backend-barbearia`, `frontend-barbearia`, `revisor-barbearia` (somente leitura)
- **Estado:** **APROVADO COM RESSALVAS OPERACIONAIS** (código, contratos, segurança, 56/56 testes SQLite e validação Chrome CDP 100% aprovados; pendentes antes da futura subida na porta `8003`: atualizar imagem base Docker com `Pillow==11.2.1` e rodar `run_alerta_diario_8003_postgresql.py` com Docker Desktop aberto).

### 1. Arquivos criados e alterados

- **`requirements.txt`:** fixado `Pillow==11.2.1` (autorizado pelo usuário; instalado também em `.venv\compat311`).
- **`app/static/fonts/*.ttf` (novos):** 5 fontes TrueType oficiais SIL OFL (`PlayfairDisplay-Bold.ttf`, `Montserrat-Regular.ttf`, `Montserrat-SemiBold.ttf`, `Montserrat-Bold.ttf`, `Montserrat-ExtraBold.ttf`).
- **`app/services/banner_promocoes_service.py` (novo):** gerador `1080×1080` RGB PNG estilo Clássico Barbearia (preto/grafite + dourado, layouts para 1, 2, 3 e 4+ promoções, import lazy de `PIL`, busca binária em `_truncar_linha`, fallback `or "OFERTA"`) + `formatar_legenda_banner_dia` (legenda curta singular/plural).
- **`app/services/whatsapp_service.py`:** adicionada `enviar_imagem_detalhada` para `POST /message/sendMedia/{INSTANCE_NAME}` (formato Evolution API v1.8.0 `mediaMessage` com base64 puro, classificação `ACEITO`/`REJEITADO`/`NAO_ENVIADO`/`INCERTO`, zero log de PII/base64/credenciais; `enviar_mensagem_detalhada` preservada).
- **`app/services/alerta_diario_promocoes_service.py`:** `gerar_banner_hoje_png`, `obter_resumo_alerta_hoje` (adicionados `tem_banner_hoje` e `legenda_banner_preview`), `executar_disparo_diario(..., enviar_imagem_fn=None)` e `iniciar_loop_alerta_diario(..., enviar_imagem_fn=None)` gerando 1 banner por ciclo com fallback seguro para texto caso a renderização falhe.
- **`app/routers/admin_promocoes.py`:** rota protegida `GET /admin/promocoes/banner-hoje.png` (`200 image/png`, `Cache-Control: no-store`, ou `404` se desligado/sem promoções hoje).
- **`app/templates/admin/promocoes.html`:** `<details>` atualizado para `"Ver banner e legenda de hoje"` com `<img src="/admin/promocoes/banner-hoje.png" loading="lazy">` responsivo e bloco `"Legenda no WhatsApp"` (zero `|safe`, zero `innerHTML`, modo desligado intacto).
- **`promocoes_8003_app.py`:** adicionado `_enviar_imagem_padrao` e repasse de `enviar_imagem_fn` na Opção B (mantendo Opção A com zero task/loop e `enviar_fn` como fallback).
- **`tests/test_banner_promocoes.py` (novo)**, **`tests/test_alerta_diario_8003_preparation.py`** e **`tests/run_alerta_diario_8003_postgresql.py`** atualizados.

### 2. Evidências executadas (ambientes descartáveis, WhatsApp 100% simulado, zero toque na `8003`)

- **Bateria unificada SQLite (56/56 OK):**
  - `test_banner_promocoes.py` → **5/5 OK** (`13.852s`)
  - `test_frontend_integration.py` → **8/8 OK** (`11.242s`)
  - `test_alerta_diario_8003_preparation.py` → **7/7 OK** (`47.191s`)
  - `test_promotions_admin.py` → **21/21 OK** (`159.161s`)
  - `test_alerta_diario_promocoes.py` → **15/15 OK** (`298.865s`)
- **Navegador real (Google Chrome Headless via CDP — desktop `1440×900` e mobile `375×812`):** `<img src="/admin/promocoes/banner-hoje.png">` carregando `1080×1080` (`complete === true`), legenda singular/plural, badges `Ativo`/`Desligado`/`Pausado`, área do cliente limpa (`/cliente/preferencias/ofertas` → `404`), **0** `console.error`, **0** `pageerror` e **0** overflow horizontal.
- **Revisão independente (`revisor-barbearia`, somente leitura):** primeira rodada encontrou 1 Alto (sincronização dos testes `8003` com `"Ver banner e legenda de hoje"`) e 1 Médio (import lazy de `PIL`). Ambos corrigidos, retestados e **aprovados na reconferência final**.

### 3. Pendências operacionais antes de subir na porta `8003`

1. Com Docker Desktop aberto, atualizar a imagem base `barbearia-automatica-app:latest` (ou estágio de dependências) com `Pillow==11.2.1` e validar `import PIL` + geração de PNG com as 5 fontes `.ttf` + conferência do DTO `sendMedia` no container Evolution v1.8.0.
2. Executar `tests/run_alerta_diario_8003_postgresql.py` em PostgreSQL 15.18 descartável antes de construir/aplicar a nova imagem na porta `8003`.
3. Aguardar aprovação visual do usuário sobre os 2 banners reais de amostra e autorização explícita antes de tocar na instância `8003`.



## Evolução visual do Banner — Composição Editorial de Estúdio (Fundo 3D + Logo RGBA + Tipografia Cromada) — 02/12/2026

- **Agentes:** `image-generator` (fundo base 3D sem texto) + `backend-barbearia`
- **Alterações:**
  - `app/static/img/banner_fundo_barbearia.jpg` (novo, `1080×1080`, ~146 KB): fundo fotográfico dark luxury de barbearia (fibra de carbono 3D, holofote prateado, navalha cromada na borda esquerda, cadeira na direita e fumaça na base).
  - `app/static/img/logo_barbearia.png` (atualizado, `640×553` RGBA transparente): logo oficial recortada sem fundo carbono para flutuar diretamente sobre o fundo 3D com drop-shadow real.
  - `app/services/banner_promocoes_service.py`: composição editorial com cards glassmorphism escuros, etiqueta de categoria, preço em tipografia metálica prata cromada estilo vitrine (`R$ 50,00` / `20% OFF`), barra lateral metálica e botão cromado no rodapé (preservando fallbacks limpos sem foto/logo e import lazy de `PIL`).
  - `tests/test_banner_promocoes.py` e `tests/test_alerta_diario_8003_preparation.py` (`test_05` validando também `banner_fundo_barbearia.jpg` e `logo_barbearia.png` no contexto Docker).
- **Validações (SQLite descartável, WhatsApp simulado):** `test_banner_promocoes.py` (5/5 OK), `test_alerta_diario_8003_preparation.py` (7/7 OK), `test_alerta_diario_promocoes.py` (15/15 OK), `py_compile` e `git diff --check` OK. Amostras reais atualizadas em `banner_promocoes_previa.md`.
- **Pendências mantidas antes da porta `8003`:** aprovação visual do usuário + Docker Desktop aberto para atualizar imagem base com `Pillow==11.2.1`, validar DTO `sendMedia` na Evolution v1.8.0 e rodar `tests/run_alerta_diario_8003_postgresql.py`.



## Refinamento final de estúdio do Banner Automático — Cromo Real + Vidro Fumê Lapidado — 02/12/2026

- **Agente:** `backend-barbearia`
- **Arquivo alterado:** `app/services/banner_promocoes_service.py` (preservando assinaturas públicas, import lazy de `PIL`, busca binária em `_truncar_linha` e fallbacks).
- **Refinamentos aplicados:** curva metálica cromada multi-stop (efeito *chrome reflection* com linha de horizonte) + glow radial atrás do preço, kerning óptico `158px` no Hero, cards em vidro fumê com gradiente translúcido + reflexo diagonal especular + flares luminosos nas bordas superior/inferior, respiro e halo prateado suave atrás da logo oficial, e botão CTA metálico `"AGENDE JÁ O SEU HORÁRIO ›"` com borda dupla e glow sobre a fumaça.
- **Validações (SQLite descartável):** `py_compile`, `git diff --check`, `test_banner_promocoes.py` (5/5 OK) e `test_alerta_diario_8003_preparation.py` (7/7 OK). Amostras finais atualizadas em `banner_promocoes_previa.md`.
- **Pendências operacionais mantidas antes da porta `8003`:** aprovação do usuário + Docker Desktop aberto para atualizar imagem base com `Pillow==11.2.1`, conferir DTO `sendMedia` na Evolution v1.8.0 e executar `tests/run_alerta_diario_8003_postgresql.py`.



## Atualização autorizada na porta 8003 — Banner Automático de Estúdio (1080×1080) NO AR — 02/12/2026

- **Estado:** **NO AR** em `http://127.0.0.1:8003` e `http://192.168.30.76:8003` com **Banner Automático 1080×1080 + legenda curta + disparo real às 08:00 (`sendMedia`)** ativados.
- **Validações pré-subida encerrando todas as ressalvas operacionais:**
  - DTO `sendMedia` conferido diretamente na Evolution API v1.8.0 (`Buffer.from(mediaMessage.media, 'base64')` + `isNotEmpty`; ajuste defensivo aplicado em `app/services/whatsapp_service.py`).
  - `tests/run_alerta_diario_8003_postgresql.py` (PostgreSQL 15.18 descartável) → **8/8 OK** (`114.035s`; container e tmpfs removidos).
  - `tests/test_banner_promocoes.py` → **5/5 OK** (`54.269s`).
  - `Pillow==11.2.1` adicionado à imagem base (`barbearia-automatica-app:antes-pillow-20261202` preservada); nova `barbearia-alerta-diario-8003:candidata` (`sha256:9fc10a0f84300b00ac51d5cbaa90b7bbe675d9dbd087881db09fd87704140e22`, backup `antes-banner-20261202`) validada em smoke check offline (`Pillow 11.2.1`, 5 `.ttf`, logo RGBA, fundo 3D, PNG `1080×1080` de `846.122` bytes, zero `.env`).
- **Conferência pós-subida:** `app` (`Up`), `db` (`healthy`, 24 tabelas), `evolution` (`open`/HTTP `200`); `PROMOCOES_8003_ALERTA_DIARIO=1`, `PROMOCOES_8003_ALERTA_DIARIO_DISPARO_REAL=1`, `PROMOCOES_8003_AVISOS_V2=0`; `gerar_banner_hoje_png` validado dentro do container Linux (`1080×1080`), `/admin/promocoes/banner-hoje.png` protegido (`303 /login`), `/cliente/preferencias/ofertas` `404`, e `qtd_enviados_hoje = 0` fora da janela.



## Ativação de lembretes 24h na 8003 (Item 1) + Datas na Lista de Clientes (Item 3) — 02/12/2026

- **Item 1 (NO AR na `8003` sob autorização explícita do usuário):**
  - `compose.alerta-diario-8003.disparo-real.yaml` atualizado para `PROMOCOES_8003_AUTOMACOES: "1"` (mantendo `compose.alerta-diario-8003.preparacao.yaml` e `compose.promocoes-8003.preparacao.yaml` intactos).
  - Container `barbearia-uso-real-app-1` recriado (`db` e `evolution` intactos); logs confirmaram `🤖 Robô de Lembretes e Aniversários Iniciado...` e `🤖 Robô de Lembretes e Fila Inteligente Iniciado...` junto com o banner das 08h (`PROMOCOES_8003_ALERTA_DIARIO=1`, `PROMOCOES_8003_ALERTA_DIARIO_DISPARO_REAL=1`), `/health` `200`, `/cliente/preferencias/ofertas` `404`.
- **Item 3 (IMPLEMENTADO, TESTADO E AUDITADO — aguardando autorização para rebuild/subida na `8003`):**
  - `app/services/admin_service.py` (`get_pagina_clientes_com_visitas`): adicionados `ultima_visita` (`date | None`, agendamentos pagos ou já passados em `America/Sao_Paulo`) e `proximo_agendamento` (`dict | None` com `data` e `hora`, próximo agendamento futuro não pago/nulo) dentro da mesma query agregada (`ROW_NUMBER()`, exatamente **3 `SELECT`s** por página, sem N+1 e sem alteração de esquema no banco).
  - `app/templates/clientes/lista_clientes.html`: adicionadas colunas/linhas responsivas **Última visita** (`dd/mm/yyyy` ou `—`) e **Próximo agendamento** (badge `dd/mm/yyyy às HH:MM` ou `—`), `overflow-x-auto`, `colspan="7"`, zero `|safe`/zero `innerHTML`, acesso defensivo para contextos legados.
  - **Validações (SQLite descartável):** `test_lista_clientes_datas.py` (**6/6 OK**, incluindo asserções de HTML renderizado), `test_customer_list.py` (**20/20 OK**, confirmando `["SELECT"]*3`), `test_frontend_integration.py` (**8/8 OK**) e `git diff --check` OK.
  - **Revisão independente (`revisor-barbearia`, somente leitura):** **APROVADO COM RESSALVAS**, cujas duas melhorias (validação HTML em `test_06` e tratamento defensivo de `pago IS NULL`) foram imediatamente aplicadas e revalidadas (`test_lista_clientes_datas.py` 6/6 OK em `17.175s`). (Validação empírica em PostgreSQL 15.18 descartável pendente antes da próxima subida na `8003`.)



## Item 2 — Dependentes + Agendamento em Família (mesmo barbeiro em sequência ou barbeiros diferentes no mesmo horário) — 02/12/2026

- **Agentes envolvidos:** `backend-barbearia`, `frontend-barbearia`, `revisor-barbearia` (somente leitura)
- **Estado:** **APROVADO** pelo Revisor Independente (100% opt-in; desligado em `app/main.py` e na porta `8003` até autorização explícita para preparação/migração `24 → 27` tabelas).

### 1. Arquivos criados e alterados

- **Backend & Migração:**
  - `app/models/familia_agendamento.py` (novo — `BaseFamilia` isolada de `Base` e de `app/main.py`, com 3 tabelas aditivas: `cliente_dependentes`, `agendamento_grupos`, `agendamento_grupo_itens`).
  - `migrar_familia_agendamentos.py` (novo — migração aditiva reversível `24 → 27` tabelas sobre `migrar_alerta_diario_promocoes.validar_instalacao_alerta_diario`, zero DDL em import/startup, CLI `--aplicar-autorizado` exigindo PostgreSQL).
  - `app/services/familia_agendamento_service.py` (novo — CRUD de dependentes isolado por `cliente_id`, `gerar_horarios_livres_sequencia_cliente`, `criar_agendamento_grupo` atômico tudo-ou-nada com locks ordenados `sorted(set(barbeiro_ids))` permitindo barbeiros diferentes no mesmo horário e bloqueando sobreposição no mesmo barbeiro, `obter_mapa_grupo_por_agendamentos` sem N+1, e mensagens consolidadas de WhatsApp).
  - `app/services/reminder_service.py`: consolidação opt-in (`usar_grupos_familia=True`) de lembretes `24h`, `1h` e `30min` para grupos em sequência já quando o 1º integrante entra na janela (1 mensagem consolidada + marcação das flags no mesmo commit; 100% retrocompatível quando `False`).
  - `app/routers/familia_agendamentos.py` (novo — rotas opt-in cliente e admin) + hooks mínimos condicionados a `app.state.familia_agendamentos` em `app/routers/cliente_publico.py` e `app/routers/agenda.py`.
- **Frontend (100% opt-in sob `exibir_familia|default(false)`):**
  - `app/static/js/familia_agendamentos.js` (novo — zero `innerHTML`/`insertAdjacentHTML`, DOM APIs puras).
  - `app/templates/cliente/agendar.html`, `app/templates/cliente/meus_agendamentos.html`, `app/templates/agendamentos/agendamentos.html`, `app/templates/marcar_horario.html` (zero `|safe`, escape via `|tojson`, fluxos individuais e modo desligado 100% preservados).
- **Testes:** `tests/test_familia_agendamentos.py` (8 testes SQLite) e `tests/run_familia_agendamentos_postgresql.py` (9 testes PostgreSQL 15.18 descartável).

### 2. Evidências executadas (ambientes descartáveis, WhatsApp 100% simulado, zero toque na `8003`)

- **Backend:** `test_familia_agendamentos.py` (**8/8 OK**, inclusive revalidado pós-ajuste de `reminder_service.py` em `77.106s`), `tests/run_familia_agendamentos_postgresql.py` (**9/9 OK** em PostgreSQL 15.18 descartável com concorrência real; container e tmpfs removidos), `test_alerta_diario_promocoes.py` (**15/15 OK**), `test_promotions_admin.py` (**21/21 OK**).
- **Frontend:** `test_frontend_integration.py` (**8/8 OK**), AST Jinja2, `node --check`, zero `|safe`/zero `innerHTML`, e validação interativa real no **Google Chrome Headless via CDP** (`1440×900` e `375×812`) cobrindo Pai + 3 filhos em sequência no mesmo barbeiro, barbeiros diferentes no mesmo horário `14:00`, `/cliente/meus-agendamentos`, `/agendamentos` e `/marcar-horario` com **0** `console.error`, **0** `pageerror` e **0** overflow horizontal.
- **Revisão independente (`revisor-barbearia`, somente leitura):** primeira rodada apontou 1 achado Médio na borda das janelas de lembrete (`24h`/`1h`/`30min`) para horários sequenciais; corrigido, retestado (`test_07`) e **APROVADO** na reconferência final.
- **Pendência para futura subida na porta `8003` (aguardando autorização explícita do usuário):** ligar flag opt-in + `validar_instalacao_familia` (27 tabelas) + `usar_grupos_familia=True` em `promocoes_8003_app.py`, incluir `migrar_familia_agendamentos.py` em `preparar_promocoes_8003.py`, reexecutar `run_familia_agendamentos_postgresql.py` após o ajuste de `reminder_service.py`, tirar backup e aplicar a migração `24 → 27`.



## Ativação autorizada na porta 8003 — Item 2 (Família / Dependentes, 27 tabelas) NO AR — 03/12/2026

- **Estado:** **NO AR** em `http://127.0.0.1:8003` e `http://192.168.30.76:8003` com **Item 1** (lembretes `24h/1h/30min/aniversários` consolidados por família), **Item 2** (Dependentes + Agendamento em Família), **Item 3** (Última visita + Próximo agendamento em `/lista-clientes`) e **Banner Automático 1080×1080 às 08:00** todos ativos juntos.
- **Validações pré-subida:** `test_alerta_diario_8003_preparation.py` (**7/7 OK**) e `tests/run_familia_agendamentos_postgresql.py` (**9/9 OK** em PostgreSQL 15.18 descartável).
- **Backup prévio (24 tabelas, READ ONLY):** `20261203T092604Z-7942c14c\banco-8003.dump` (`sha256: da5269375632e6df4ac47e88b7ce1de51d599e42ef06d819b045160aa89f8b48`); rollback de imagem `barbearia-alerta-diario-8003:antes-familia-20261203`.
- **Migração aditiva:** `24 → 27` tabelas (`cliente_dependentes`, `agendamento_grupos`, `agendamento_grupo_itens`).
- **Conferência no ar:** `app` (`Up`), `db` (`healthy`, 27 tabelas), `evolution` (`open`/HTTP `200`); `PROMOCOES_8003_FAMILIA=1`, `PROMOCOES_8003_AUTOMACOES=1`, `PROMOCOES_8003_ALERTA_DIARIO=1`, `PROMOCOES_8003_ALERTA_DIARIO_DISPARO_REAL=1`; todas as 5 rotas novas + `/static/js/familia_agendamentos.js` (`200`), `/health` (`200`), `/cliente/preferencias/ofertas` (`404`); banner `1080×1080` com legenda *"Barbearia do Thales"* pronto para 08:00 (`qtd_enviados_hoje = 0` às 06:31).



## Disparo real confirmado + Proteção de reconexão WhatsApp (`connectionState == "open"`) NO AR — 03/12/2026

- **Envio de hoje (`03/12/2026`):** após remoção autorizada dos 2 registros `'incerto'` (causados por `Connection Closed` transitório na Evolution às `08:00:35`), os **2 banners `1080×1080` foram enviados e aceitos (`HTTP 201`, `estado='aceito_api'`) às `09:11:54` e `09:11:59`**.
- **Proteção definitiva implementada:** `whatsapp_service.verificar_instancia_conectada()` + `verificar_conexao_fn` em `alerta_diario_promocoes_service.py` e `promocoes_8003_app.py` (aguarda reconexão sem queimar o dia na janela `08:00–11:59`, além de pular geração de PNG/consulta quando todos do dia já foram enviados).
- **Validação e subida na `8003`:** `tests/test_banner_promocoes.py` (**6/6 OK**, `131.828s`); imagem `barbearia-alerta-diario-8003:candidata` (`sha256:3f516ff87a0a373006ee50d78f85e8b623f5cfab08dbb15b053dbe6563a68c38`) no ar, 27 tabelas intactas e os 2 registros `aceito_api` de hoje preservados sem reenvio duplicado.



## Repescagem Automática das 10:00 (promoções novas após as 08:00) — 03/12/2026

- **Agentes envolvidos:** `backend-barbearia`, `frontend-barbearia`, `revisor-barbearia` (somente leitura)
- **Estado:** **APROVADO** pelo Revisor Independente (aguardando autorização explícita do usuário antes de backup, migração `27 → 29` tabelas e ativação na porta `8003`).

### 1. Arquivos criados e alterados

- **Models e migração aditiva (`27 → 29` tabelas):**
  - `app/models/alerta_repescagem_promocao.py` (novo — `BaseRepescagemPromocao` isolada de `Base` e de `app/main.py`, com `promocao_alertas_enviadas_dia` e `promocao_alertas_repescagem`).
  - `migrar_repescagem_10h.py` (novo — valida 27 tabelas via `migrar_familia_agendamentos.validar_instalacao_familia`, adiciona 2 tabelas → 29 total, CLI `--aplicar-autorizado` exigindo PostgreSQL, `reverter` seguro).
- **Serviços e painel:**
  - `app/services/alerta_diario_promocoes_service.py`: `executar_repescagem_10h` + suporte opt-in `habilitar_repescagem_10h=False` (default) em `executar_disparo_diario` e `iniciar_loop_alerta_diario`, detecção de novidades por `promocao_alertas_enviadas_dia` (com regra de transição por `criada_em`/`atualizada_em > MAX(criado_em)` da Rodada 1), proteção contra cliente novo cadastrado entre `08:00` e `10:00` (`onda_inicial_r1`), proteção `verificar_conexao_fn`, 1 banner único apenas com as novidades e anti-duplicidade via `ON CONFLICT DO NOTHING`.
  - `app/services/banner_promocoes_service.py`: `formatar_legenda_banner_dia(..., novidade=False)` (singular/plural de novidades).
  - `promocoes_8003_app.py`, `preparar_promocoes_8003.py`, `app/routers/admin_promocoes.py` e `app/templates/admin/promocoes.html` (`PROMOCOES_8003_REPESCAGEM_10H`, `repescagem_10h_ativa`, texto `(+ 10:00 se houver novidade)` no card quando ativo; modo desligado 100% preservado; `compose.alerta-diario-8003.disparo-real.yaml` ainda intocado aguardando autorização).
- **Testes:** `tests/test_repescagem_10h.py` (8 testes SQLite) e `tests/run_repescagem_10h_postgresql.py` (9 testes PostgreSQL 15.18 descartável com concorrência real).

### 2. Evidências executadas e revisão independente

- **Testes (ambientes descartáveis, WhatsApp 100% simulado):**
  - `test_repescagem_10h.py` (SQLite) → **8/8 OK** (`319.013s`)
  - `tests/run_repescagem_10h_postgresql.py` (PostgreSQL 15.18 descartável, incluindo concorrência real de 2 workers às 10:00 e cliente novo às 09:30) → **9/9 OK** (`226.831s`; container e tmpfs removidos)
  - Regressão: `test_banner_promocoes.py` (**6/6 OK**), `test_alerta_diario_promocoes.py` (**15/15 OK**), `test_alerta_diario_8003_preparation.py` (**7/7 OK**), `test_frontend_integration.py` (**8/8 OK**), `py_compile`, AST Jinja2 e `git diff --check` → **OK**.
- **Revisor Independente (`revisor-barbearia`, somente leitura):** 1ª rodada identificou 1 achado Alto (cliente novo cadastrado entre `08:00` e `10:00` gravando novidade como `rodada=1`) e 1 Baixo (cobertura do modo desligado em `test_07`); ambos corrigidos, retestados em SQLite + PostgreSQL 15.18 e **APROVADOS** na reconferência final.



## Ativação autorizada na porta 8003 — Repescagem Automática das 10:00 (29 tabelas) NO AR — 03/12/2026

- **Estado:** **NO AR** em `http://127.0.0.1:8003` e `http://192.168.30.76:8003` com `PROMOCOES_8003_REPESCAGEM_10H=1`.
- **Backup prévio (27 tabelas, READ ONLY):** `20261203T182708Z-be353070\banco-8003.dump` (`sha256: a4d25fb1f76a243a70f90793782ae918ba5084dbf305e9f2e027b3affe50f4d0`); backup de imagem `barbearia-alerta-diario-8003:antes-repescagem10h-20261203`.
- **Migração aditiva:** `27 → 29` tabelas (`promocao_alertas_enviadas_dia` e `promocao_alertas_repescagem`).
- **Conferência no ar às 15:30:** `app` (`Up`), `db` (`healthy`, 29 tabelas), `evolution` (`Up`), `/health` `200`, `/cliente/preferencias/ofertas` `404`, startup limpo e zero disparo fora da janela `08:00–11:59`.



## Bloco 1 — Estabilidade Crítica e Blindagem Interna — 03/12/2026

- **Solicitação autorizada pelo usuário:** iniciar o Bloco 1 da revisão interna de estabilidade (somente no código local + testes em ambientes descartáveis; sem mexer no Docker/porta `8003`/`.env`/banco real até nova autorização).
- **Arquivos reservados para esta etapa (Backend + Frontend):**
  - `app/services/reminder_service.py` (corrigir `rollback()`/`MissingGreenlet` nos loops extraindo dados primitivos + atualização por ID; checagem de conexão WhatsApp `connectionState == "open"` no `loop_de_verificacao` antes de disparar).
  - `app/routers/agenda.py` e `app/services/whatsapp_service.py` (eliminar spam de parabéns ao abrir `GET /agendamentos` mantendo o contrato de listagem/botões manuais e otimizar consulta de aniversariantes no banco; criar helper supervisionado de envios WhatsApp em background `agendar_envios_em_lote` / `aguardar_envios_background`).
  - `app/routers/cliente_publico.py` e `app/routers/familia_agendamentos.py` (desacoplar envios HTTP do WhatsApp da resposta HTTP fechando a sessão de banco antes do transporte e removendo o `sleep(0.5)` artificial, evitando travamento de 60s para o cliente).
  - `app/database.py`, `app/main.py` e `promocoes_8003_app.py` (corrigir `get_db()` para não re-entrar em `yield` após exceção na rota; preservar `/health` leve sem DB e adicionar `/health/ready` testando `SELECT 1` real; salvar referências e cancelar ordenadamente as background tasks no shutdown antes de `engine.dispose()`).
  - `app/services/banner_promocoes_service.py`, `app/services/alerta_diario_promocoes_service.py` e `app/routers/admin_promocoes.py` (mover renderização `Pillow` para `asyncio.to_thread` sobre dados puros + cache LRU limitado por assinatura; clamp seguro contra coordenadas negativas em `alpha_composite`; checar `stop_event` no loop de destinatários, proteger `UPDATE` de estado final por destinatário e assegurar registro da Rodada 1 para repescagem das 10h).
  - `app/templates/cliente/base_cliente.html`, `app/templates/base.html` e `app/static/js/familia_agendamentos.js` (trava segura contra duplo clique/submit na área do cliente, no agendamento em família durante navegação e nos formulários/links administrativos em `base.html`, respeitando `defaultPrevented` e `pageshow`).
- **Estado:** **EM ANDAMENTO** (implementação + testes locais + revisão independente).


### Conclusão do Bloco 1 — Estabilidade Crítica — 03/12/2026

- **Estado:** **CONCLUÍDO E APROVADO** no código local (sem alteração de banco real, `.env`, Docker ou porta `8003`).
- **Arquivos liberados:**
  - `app/services/whatsapp_service.py`: adicionados `agendar_envio_background`, `agendar_envios_em_lote` e `aguardar_envios_background` (referência forte, log seguro sem PII e retorno HTTP rápido <= 50ms); `enviar_parabens_aniversariantes` no modo sem `envios_duraveis` deixou de disparar WhatsApp durante `GET /agendamentos` (evitando spam a cada F5 e travamento de 30s), preservando os links manuais; proteção contra `telefone=None` em texto/imagem usando código genérico permitido por `ResultadoEnvioWhatsApp`.
  - `app/services/reminder_service.py`: extração de dados primitivos antes dos envios + `UPDATE` direto por ID eliminando `MissingGreenlet` em cascata após falha/rollback; suporte a `verificar_conexao_fn` (ativo por padrão no `loop_de_verificacao` via `verificar_instancia_conectada`); propagação limpa de `CancelledError`; proteção contra nome vazio/só espaços.
  - `app/routers/agenda.py`, `app/routers/cliente_publico.py` e `app/routers/familia_agendamentos.py`: consulta de aniversariantes otimizada no banco via `extract("month"/"day", ...)`; remoção do `asyncio.sleep(0.5)` artificial; fechamento de sessão `db_temp` antes do transporte HTTP; envio supervisionado em background sem travar a resposta do cliente; `await db.rollback()` nos `except Exception`.
  - `app/database.py`, `app/main.py` e `promocoes_8003_app.py`: remoção do retry ilegal envolvendo `yield` em `get_db()`; referências salvas e cancelamento ordenado de `reminder_task` e `fila_task` no `lifespan` + `aguardar_envios_background` antes de `engine.dispose()`; `/health` preservado leve (zero DB calls) e novo `/health/ready` validando `SELECT 1` com timeout de 5s (`200`/`503`, `Cache-Control: no-store`).
  - `app/services/banner_promocoes_service.py` e `app/services/alerta_diario_promocoes_service.py`: `_alpha_composite_seguro` contra coordenadas negativas, teto de largura da logo, cache LRU thread-safe (8 entradas, chaveada por assinatura e `mtime`), `gerar_banner_promocoes_png_async` via `asyncio.to_thread` sobre itens puros normalizados; suporte a `stop_event` em toda a Rodada 1 e Repescagem 10h (incluindo retomada limpa via separação de `ids_r1`/`ids_r2`), retry leve no `UPDATE` de estado final e gravação da Rodada 1 logo após o 1º envio aceito da onda inicial.
  - `app/templates/cliente/base_cliente.html`, `app/templates/base.html` e `app/static/js/familia_agendamentos.js`: proteção contra duplo clique/submit na área do cliente, no agendamento em família (`navegando = true` + `pageshow`) e no painel admin (respeitando `defaultPrevented`, `pageshow`, `target="_blank"` e `Ctrl/Cmd/Shift/Alt+Click`), além de proteção contra `cliente_nome` só espaços em `base_cliente.html`.
  - `tests/test_bloco1_estabilidade.py` (novo, 11 testes) e `tests/test_repescagem_10h.py` (ajuste de 4 spies para aceitar dict normalizado `_item_banner_pronto`).
- **Verificações executadas (SQLite descartável, WhatsApp 100% simulado):**
  - `tests/test_bloco1_estabilidade.py` → **11/11 OK** (`52.711s`)
  - `tests/test_banner_promocoes.py` → **6/6 OK** (`92.089s`)
  - `tests/test_familia_agendamentos.py` → **8/8 OK**
  - `tests/test_repescagem_10h.py` → **8/8 OK** (`365.578s`)
  - `tests/test_whatsapp_producers.py` → **23/23 OK** (`77.302s`)
  - `tests/test_promotions_fetch_return.py`, `tests/test_promotions_client_one_click.py`, `tests/test_frontend_integration.py` → **OK** (`exit code 0`)
  - `tests/test_auth_access.py` (`health`, `CancellationNoticeTests`, `ReminderRescheduleTests`) → **16/16 OK** (`44.363s`)
  - `py_compile`, `node --check app/static/js/familia_agendamentos.js` e `git diff --check` → **OK**.
- **Parecer do Revisor Independente (`revisor-barbearia`, somente leitura):** **APROVADO** em todo o código de produção do Bloco 1 (3 achados da 1ª rodada corrigidos e reconferidos; única ressalva de spy em `test_repescagem_10h.py` corrigida e validada com 8/8 OK).
- **Limitação / Pendência antes de subir para `8003`:** Docker Desktop não estava aberto nesta sessão; rodar validação em PostgreSQL descartável (`run_familia_agendamentos_postgresql.py`, `run_repescagem_10h_postgresql.py`, `run_alerta_diario_8003_postgresql.py`) quando o Docker estiver ativo e somente atualizar a porta `8003` após autorização explícita.


### Validação PostgreSQL 15.18 do Bloco 1 — 04/12/2026

- **Ambiente:** Docker Desktop `29.3.1` iniciado pelo PowerShell; testes executados em **PostgreSQL 15.18 descartável em loopback/tmpfs** com WhatsApp e HTTP externo bloqueados (zero alteração na instância `barbearia-uso-real` / porta `8003`).
- **Resultados reais (26/26 OK):**
  - `tests/run_repescagem_10h_postgresql.py` → **9/9 OK** (`174.896s`; container e dados descartáveis removidos)
  - `tests/run_familia_agendamentos_postgresql.py` → **9/9 OK** (`193.740s`; container e dados descartáveis removidos)
  - `tests/run_alerta_diario_8003_postgresql.py` → **8/8 OK** (`111.756s`; container e dados descartáveis removidos)
- **Estado do Bloco 1:** **100% VALIDADO (SQLite + PostgreSQL 15.18 + Revisor Independente)**, pronto para seguir para o Bloco 2 ou para rebuild/atualização da porta `8003` quando autorizado pelo usuário.



## Bloco 2 — Correções de Telas, Cadastros, Segurança, Fuso, Família e Notificações — 04/12/2026

- **Solicitação autorizada pelo usuário:** executar o Bloco 2 no código local + testes descartáveis (SQLite, Node.js e PostgreSQL 15.18) + revisão independente, sem alterar banco real, `.env` ou porta `8003`.
- **Contratos preservados após conferência de testes:**
  - `admin_config.py` mantém restrição exclusiva para `admin` (conforme `test_management_access.py:154`).
  - `confirmar_pagamento_e_baixar_estoque` preserva a regra de seleção vazia no serviço (conforme `test_payment_service_selection.py:77`).
- **Arquivos reservados para esta etapa (Backend + Frontend):**
  - `app/routers/cadastros.py` (`try/except IntegrityError` + `rollback` em `remover_barbeiro`, validação `int` em `GET /servicos?editar=...`, validações de `nome`/`preco >= 0`/`duracao > 0`/`estoque >= 0`, `rollback` em `cadastrar_cliente`/`excluir_cliente`, `erro` no contexto de `/produtos`, validação de `nome`/`telefone` em `salvar_barbeiro`).
  - `app/routers/admin_config.py` e `app/templates/admin/configuracoes.html` (rejeitar `nova_senha` vazia/só espaços, preservar `intervalo_minutos` quando ausente no formulário sem erro 500, evitar `"None"` literal nos inputs/textareas).
  - `app/routers/auditoria.py` e `app/routers/agenda.py` (restringir `/auditoria/download/{tipo}` estritamente a `{"app", "errors"}`; corrigir auditoria pós-remoção capturando snapshot antes de deletar em `remover_agendamento_route`).
  - `app/routers/api_agendamentos.py` (trocar `datetime.now().date()` por `datetime.now(tz_br).date()` em `/hoje`, `/semana` e `futuros=True`).
  - `app/services/whatsapp_service.py` (corrigir normalização DDD 55 / prefixo `0055` e fallback `EVOLUTION_INSTANCE_NAME="" -> INSTANCE_NAME`).
  - `app/utils/horarios.py`, `app/routers/cliente_publico.py`, `app/routers/familia_agendamentos.py` e `app/services/familia_agendamento_service.py` (suporte opcional a `sem_buffer_ids` para edição pelo cliente de agendamentos em sequência do mesmo grupo familiar mantendo buffer de 10 min contra demais clientes; proteção contra `IndexError` em nomes só com espaços; limite superior de `duracoes` e tratamento de `OverflowError` em rotas de grupo).
  - `app/templates/agendamentos/agendamentos.html`, `app/static/js/notificacoes.js` e `app/static/js/familia_agendamentos.js` (destaque mobile/desktop para `?destaque=ID`, polling inteligente com `visibilityState`/concorrência/backoff/`401`/`sessionStorage`/data nula em `notificacoes.js`, e detecção clara de sessão expirada + limpeza de estado em `familia_agendamentos.js`).
- **Estado:** **EM ANDAMENTO**.


### Conclusão do Bloco 2 — 04/12/2026

- **Estado:** **CONCLUÍDO E APROVADO** no código local (SQLite + Node.js + PostgreSQL 15.18 + Revisor Independente; zero alteração em banco real, `.env` ou porta `8003`).
- **Arquivos liberados:**
  - `app/routers/cadastros.py`: `try/except IntegrityError` + `rollback` em `remover_barbeiro`; validação `int` (`1..2147483647`) em `GET /servicos?editar=...`; validação de `nome`, `preco` finito e `>= 0`, `duracao_minutos` inteiro em `1..720` (rejeitando negativos/não-inteiros sem fallback silencioso), `estoque >= 0`; `rollback` em `cadastrar_cliente`/`excluir_cliente`; `erro` no contexto de `/produtos`; validação de `nome`/`telefone` em `salvar_barbeiro`; `quote_plus` nos redirects de erro.
  - `app/routers/admin_config.py` e `app/templates/admin/configuracoes.html`: permissão exclusiva `admin` preservada; rejeição de `nova_senha` vazia/só espaços; preservação de `intervalo_minutos` quando ausente no formulário; eliminação de `"None"` literal nos inputs/textareas.
  - `app/routers/auditoria.py`, `app/services/auditoria_service.py`, `app/routers/agenda.py` e `app/routers/cliente_publico.py`: whitelist estrita `{"app", "errors"}` em `/auditoria/download/{tipo}` (elimina path traversal); `snapshot=` pré-extraído antes do delete em `remover_agendamento_route` e `cliente_cancelar_agendamento`.
  - `app/routers/api_agendamentos.py`: uso de `datetime.now(tz_br).date()` (`America/Sao_Paulo`) em `/hoje`, `/semana` e `futuros=True`.
  - `app/services/whatsapp_service.py`: `_normalizar_telefone_envio` corrigindo DDD 55 e prefixo `0055`, preservando contratos existentes; fallback `EVOLUTION_INSTANCE_NAME or INSTANCE_NAME`.
  - `app/utils/intervalos_agenda.py`, `app/utils/horarios.py`, `app/services/familia_agendamento_service.py`, `app/routers/cliente_publico.py` e `app/routers/familia_agendamentos.py`: suporte opcional a `sem_buffer_ids` permitindo edição pelo cliente de horários em sequência do mesmo grupo familiar (gap 0 apenas contra irmãos, buffer 10 min mantido contra terceiros); `_primeiro_nome_seguro` contra nomes só espaços; limite `1..720` em `duracoes` e tratamento de `OverflowError` em rotas de grupo.
  - `app/templates/agendamentos/agendamentos.html`, `app/static/js/notificacoes.js` e `app/static/js/familia_agendamentos.js`: destaque responsivo mobile/desktop para `?destaque=ID`; polling 10s com backoff até 60s, pausa em `visibilityState === 'hidden'`, trava de concorrência, parada em 401/403, `sessionStorage` para `ultimoIdNotificacao` e proteção de data nula/inválida; `sessaoExpiradaResposta(res)` em todos os `fetch`es de família + limpeza de estado em falha.
  - `tests/test_bloco2_correcoes.py` (novo, 9 testes).
- **Verificações executadas (WhatsApp e HTTP externo bloqueados/simulados):**
  - `tests/test_bloco2_correcoes.py` → **9/9 OK** (`30.641s`)
  - `tests/notificacoes.test.cjs` (Node.js) → **27/27 OK** (`243.67ms`)
  - `tests/test_customer_edit_availability.py` → **27/27 OK** (`57.250s`)
  - `tests/test_frontend_integration.py` → **8/8 OK** (`19.065s`)
  - `tests/test_management_access.py`, `tests/test_payment_service_selection.py`, `tests/test_whatsapp_transport.py` → **OK** (`exit code 0`)
  - `tests/run_familia_agendamentos_postgresql.py` (PostgreSQL 15.18 descartável) → **9/9 OK** (`172.383s`; container e dados descartáveis removidos)
  - `py_compile`, `node --check` e `git diff --check` → **OK**.
- **Parecer do Revisor Independente (`revisor-barbearia`, somente leitura):** **APROVADO** após correção e reconferência direta em disco dos 5 apontamentos (2 Médios + 3 Baixas).



## Bloco 3 — Infraestrutura Resiliente (Logs, Healthchecks, Backup Automático) + Subida na Porta 8003 — 04/12/2026

- **Solicitação autorizada pelo usuário:** aplicar o Bloco 3 (rotação de logs nos 3 containers, `healthcheck` real em `app` via `/health/ready` e em `evolution`, rotina de backup diário automático do PostgreSQL com retenção de 14 dias) e atualizar a instância `barbearia-uso-real` (porta `8003`) com Bloco 1 + Bloco 2 + Bloco 3 (preservando as 29 tabelas, volumes e `.env` intactos, com backup prévio e tag de rollback).
- **Arquivos reservados:** `local_data/uso-real/compose.yaml` e novo `scripts/backup_postgres_8003.ps1`.
- **Estado:** **EM ANDAMENTO**.


### Conclusão do Bloco 3 + Atualização Autorizada na Porta 8003 (Blocos 1 + 2 + 3) NO AR — 04/12/2026

- **Estado:** **NO AR E 100% HEALTHY** em `http://127.0.0.1:8003` (e na rede local pela porta `8003`) com **Bloco 1 + Bloco 2 + Bloco 3** ativos juntos, preservando as 29 tabelas, volumes e `.env` intactos.
- **Backup prévio e rollback:**
  - Backup consistente com manifesto das 29 tabelas: `C:\Users\Thiago Silva\AppData\Local\BarbeariaBackups\promocoes-8003\20261204T114701Z-c333e014\banco-8003.dump` (`sha256: 1d888d4a4ae91c867933ef58426d18bf3d49acd9949ed445232bf8d4a5614191`).
  - Primeiro backup diário automatizado testado e salvo: `C:\Users\Thiago Silva\AppData\Local\BarbeariaBackups\diario\barbearia-20261204-084652.dump` (`84.876` bytes, assinatura `PGDMP`, `sha256: 2a24c2d36c966538facb90efb97907e57c6acbd459f3c66f3a2e89a4525b09de`).
  - Tag de rollback da imagem anterior: `barbearia-alerta-diario-8003:antes-blocos123-20261204` (`077a93f6cc91`).
- **Infraestrutura aplicada:**
  - `local_data/uso-real/compose.yaml`: rotação de logs `json-file` (`max-size: 10m`, `max-file: 5`) nos 3 serviços (`app`, `db`, `evolution`); `healthcheck` real em `app` (`/health/ready` via `/usr/local/bin/python`, forma exec compatível com `FROM scratch`) e em `evolution` (`http://127.0.0.1:8080/` via `/usr/bin/wget`).
  - `scripts/backup_postgres_8003.ps1` (novo — backup somente leitura com assinatura `PGDMP`, hash `.sha256`, log e retenção automática dos últimos 14 backups).
  - Tarefa agendada no Windows `BarbeariaAutomatica_BackupDiarioPG` (`Ready`), executando diariamente às `23:30` com `StartWhenAvailable` e suporte a bateria.
- **Imagem no ar e conferência pós-subida:**
  - `barbearia-alerta-diario-8003:candidata` (`sha256:5153455c6a48f969b41537336bc8906c937c7bce89b708eff5a49443f4e87bf6`), contexto temporário removido após o build.
  - Todos os 3 containers `Up` e **`healthy`**: `barbearia-uso-real-app-1`, `barbearia-uso-real-db-1` e `barbearia-uso-real-evolution-1`, todos com `LogConfig=json-file (max-size=10m, max-file=5)`.
  - `GET /health` → `200 healthy`; `GET /health/ready` → `200 ready (database=ok)`; `WHATSAPP_OPEN=True`; 29 tabelas íntegras; logs de startup limpos sem erros.


## Etapa 1 Pós-Auditoria — Correções de Backend (Alto #1 + Médios #1, #2, #3, #4, #6 parcial) — 04/12/2026

- **Agente:** Backend (`@backend`)
- **Estado:** **EM ANDAMENTO** (arquivos reservados, sem alterar métodos HTTP/contratos existentes, `.env`, banco real ou porta `8003`).
- **Arquivos reservados:**
  - `app/routers/cliente_publico.py` (validação, normalização, bloqueio de duplicidade, `rollback` e `quote_plus` em `POST /cliente/cadastrar`; deduplicação e validação mínima de `servico` em `POST /cliente/editar/{agendamento_id}`; sanitização de redirects de erro com `quote_plus`).
  - `app/routers/agenda.py` (sanitização de redirects de erro com `quote_plus` e separação `ValueError`/`Exception` com `rollback`; deduplicação preservando ordem de `servico` em `POST /editar-agendamento/{agendamento_id}` mantendo fallback de 30 min quando vazio).
  - `app/routers/cadastros.py` (sanitização de redirects de erro com `quote_plus` e proteção contra exposição de SQL cru em `POST /editar-cliente/{cliente_id}`, `GET /excluir-servico/{servico_id}` e demais rotas de cadastro).
  - `app/utils/phone_utils.py` e `app/routers/api_clientes.py` (correção de DDD 55, prefixo `0055` e string vazia em `format_phone_for_storage`/`format_phone_for_display`; retorno `404` para entrada sem dígitos válidos em `GET /api/clientes/telefone/{telefone}`).
  - `app/routers/auth.py` (`hmac.compare_digest` em UTF-8 seguro contra `None`, limpeza de sessão prévia no login de staff e proteção leve contra falhas consecutivas de senha sem impactar logins válidos).
  - `tests/test_promotions_alerts_preferencias_html.py` (alinhamento do teste da área pública do cliente à descontinuação de `exibir_preferencias_ofertas` pelo Alerta Diário).
  - `tests/test_pos_auditoria_etapa1.py` (nova suíte focada da Etapa 1).

### Conclusão da Etapa 1 Pós-Auditoria (Backend) — 04/12/2026

- **Estado:** **AGUARDANDO REVISÃO** (`@revisor` acionado; sem alterações em `.env`, banco real, porta `8003`, métodos HTTP ou templates HTML/JS).
- **Arquivos liberados:**
  - `app/routers/cliente_publico.py`: `.strip()` e validação de nome/telefone (>=10 dígitos válidos)/data em `POST /cliente/cadastrar`, normalização para `55` + DDD + número, bloqueio de duplicidade verificando variantes normalizadas antes do `INSERT`, `await db.rollback()` + `logger.exception` + mensagem genérica com `quote_plus` no `except`; sanitização com `quote_plus` em `/cliente/agendar/confirmar` e `/cliente/editar/{agendamento_id}`; deduplicação preservando ordem de `servico` com validação mínima (>=1 serviço válido) em `POST /cliente/editar/{agendamento_id}`.
  - `app/routers/agenda.py`: `quote_plus` nos redirects de erro controlado (`ValueError`) e `await db.rollback()` + `logger.exception` + mensagem genérica em `Exception` inesperada (`/marcar-horario`, `/confirmar-pagamento/{agendamento_id}`, `/editar-agendamento/{agendamento_id}`); deduplicação preservando ordem de `servico` em `POST /editar-agendamento/{agendamento_id}` mantendo fallback de 30 min quando vazio.
  - `app/routers/cadastros.py`: separação `ValueError` (com `quote_plus`) vs. `Exception`/`SQLAlchemyError` (com `await db.rollback()`, `logger.exception` e mensagem genérica sem SQL cru) em `/cadastrar-cliente`, `/editar-cliente/{cliente_id}` e `/excluir-servico/{servico_id}`.
  - `app/utils/phone_utils.py` e `app/routers/api_clientes.py`: correção de DDD 55 nacional (10/11 dígitos), prefixo `0055`, `0` + DDD e entrada vazia (`""`) em `format_phone_for_storage`; preservação de DDD 55 em `format_phone_for_display` (só remove DDI `55` quando `len(digits) >= 12`); retorno `404` em `GET /api/clientes/telefone/{telefone}` para entrada sem dígitos válidos suficientes (`len(digitos) < 8`).
  - `app/routers/auth.py`: comparação segura com `hmac.compare_digest` em UTF-8 (`_senha_confere`), `request.session.clear()` antes de gravar sessão de staff (removendo eventual sessão prévia de cliente), e limitação leve de falhas consecutivas por IP (`10` falhas em janela de `60s`, limpa ao acertar).
  - `tests/test_promotions_alerts_preferencias_html.py`: atualizado `test_cliente_publico_flag_opt_in_exibir_preferencias_ofertas` para refletir o contrato ativo pós-Alerta Diário (ausência de `exibir_preferencias_ofertas` e de `/cliente/preferencias/ofertas` na área pública do cliente).
  - `tests/test_pos_auditoria_etapa1.py` (novo, 5 testes): cobertura completa dos itens da Etapa 1.
- **Verificações executadas após a edição final (SQLite descartável; WhatsApp simulado):**
  - `tests/test_pos_auditoria_etapa1.py` + `tests/test_promotions_alerts_preferencias_html.py` + `tests/test_customer_edit_availability.py` + `tests/test_admin_edit_availability.py` + `tests/test_customer_list.py` → **72/72 OK** (`229.540s`)
  - `tests/test_bloco2_correcoes.py` (isolado por usar `SECRET_KEY` padrão distinta de `test_auth_access.py`) → **9/9 OK** (`23.037s`)
  - `tests/test_auth_access.py` → **174/174 OK** (`472.473s`)
  - `git diff --check` → **OK (exit 0)**


### Parecer da Revisão Independente e Ponto de Continuação (Handoff) — 04/12/2026

- **Parecer do Revisor Independente (`revisor`, somente leitura):** **APROVADO** para a Etapa 1 Pós-Auditoria (sem achados Críticos, Altos ou Médios remanescentes; conferência direta em disco + `72/72 OK` + `9/9 OK` em `test_bloco2_correcoes.py` + `git diff --check` OK; zero alteração pelo revisor).
- **Estado atual da porta `8003` (`barbearia-uso-real`):** no ar e saudável com **Blocos 1 + 2 + 3**. A **Etapa 1 Pós-Auditoria** já está implementada e aprovada no código local, mas **ainda não foi publicada na imagem da porta `8003`** (rebuild/subida pendente para após a Etapa 2 ou quando o usuário autorizar).
- **Configuração de agentes definida pelo usuário para próximas sessões (`/swarm`):**
  - **Backend:** `Claude Opus 5.5 (High)`
  - **Frontend:** `Gemini 4 Neon (High)`
  - **Revisor:** `Claude Opus 5.5 (High)`
- **Pendências registradas para a Etapa 2 (aguardando autorização/decisão do usuário):**
  1. **[Alto #2 — mudança de contrato HTTP]:** migrar cancelamento/exclusões de `GET` para `POST` com token CSRF (`cliente_publico.py`, `agenda.py`, `cadastros.py`, templates e testes) — *requer autorização explícita*.
  2. **[Médio #5 — negócio]:** decidir se o agendamento em família (`familia_agendamento_service.py`) deve congelar o preço promocional na reserva (como o fluxo individual) ou manter aplicando a promoção ativa no pagamento.
  3. **[Baixo — melhorias opcionais]:** leitura assíncrona de `StandardError` + timeout em `scripts/backup_postgres_8003.ps1`; padronizar `America/Sao_Paulo` nos `date.today()`/`datetime.now()` remanescentes; desacoplar spinner global da classe `bg-red-600` em `app/templates/base.html`; corrigir link obsoleto em `notificacao_service.py:173`; migrar `class Config` (Pydantic V2) e `TemplateResponse(request, name)`.
  4. **Publicação na porta `8003`:** após concluir a Etapa 2 (ou quando autorizado), rodar os executores PostgreSQL descartáveis e atualizar a instância `barbearia-uso-real` na porta `8003`.



## Revisor - chat separado | Preparação da Etapa 2 Pós-Auditoria | 04/12/2026

**Mapeamento inicial.** Seis caminhos HTML ativos ainda usam GET para mutações: cancelamento público em `app/routers/cliente_publico.py:715`; remoção na Agenda em `app/routers/agenda.py:338`; exclusões de cliente, serviço, produto e barbeiro em `app/routers/cadastros.py:175`, `:287`, `:372` e `:467`. Conferir os consumidores em Meus agendamentos, cartões e tabela da Agenda, as duas listas de clientes e as telas de catálogo. Usar Bloqueios como referência para GET de confirmação sem escrita e POST com CSRF. Preservar URLs, permissões, posse, proteção de pagos/garantias e filtros de retorno. Após autorização explícita de mudança de método, Backend e Frontend devem alinhar contrato e reservar arquivos antes de editar. Verificar GET sem efeitos, recusa de CSRF e de acesso indevido, sucesso e regressões em ambiente descartável.

**Família.** A regra comercial ainda exige escolha do usuário. Recomendo garantir na reserva o preço promocional aceito, coerente com o agendamento individual, e validar em etapa própria o aceite, a revisão e a cobrança de cada atendimento. Não implementar por inferência.

Preparação por leitura e mapeamento, sem testes, alterações de código ou operação na porta 8003. Registro apenas por acréscimo.


## Decisão do usuário - Início autorizado da Etapa 2 Pós-Auditoria - 04/12/2026

O usuário autorizou trocar para POST protegido por CSRF as seis mutações HTML mapeadas no parecer anterior e confirmou que agendamento em família deve garantir o preço promocional aceito na reserva, como no fluxo individual.

- Backend: alinhar com o Frontend os seis caminhos, mantendo GET sem efeitos para confirmação e POST protegido para gravar. Preservar permissões, posse, proteção de pagos e garantias, efeitos e retornos. Para família, mapear criação e remarcação, definir cotação e aceite do grupo e como os valores por atendimento são preservados até o caixa. Validar as duas modalidades de horários da família, novo aceite se a seleção mudar materialmente e rollback do conjunto. Registrar contrato e testes descartáveis antes da integração.
- Frontend: integrar confirmações e POSTs com token nos consumidores dos seis caminhos, inclusive nos dois layouts da Agenda. Após o contrato da família, exibir os itens e o total da cotação, pedir confirmação de valor atualizado quando aplicável e testar os fluxos em navegador com dados fictícios.
- Escopo local e descartável. Nenhuma autorização de migração persistente, atualização da porta 8003, WhatsApp real, commit, push ou deploy. Revisor verifica as entregas quando ambas forem registradas.


## Frontend - reserva e alinhamento da Etapa 2 Pós-Auditoria - 04/12/2026

Li `AGENTS.md`, a autorização e o parecer. Reservo os consumidores dos seis caminhos: `app/templates/cliente/meus_agendamentos.html`, `app/templates/agendamentos/agendamentos.html` (cartões e tabela), `app/templates/clientes/lista_clientes.html`, `app/templates/clientes/cadastrar_cliente.html`, `app/templates/administrador/servicos.html`, `app/templates/administrador/produtos.html` e `app/templates/admin/barbeiros.html`. Para a confirmação reservada ao Frontend, proponho `app/templates/confirmacao_mutacao.html` ou a parcial correspondente que o contrato indicar. Para Família, reservo `app/templates/cliente/agendar.html`, `app/templates/marcar_horario.html` e `app/static/js/familia_agendamentos.js`, além de uma parcial de preços caso os dois fluxos usem a mesma estrutura. Nenhum router, model, schema ou serviço Python será editado pelo Frontend.

**Alinhamento com o Backend.** Confirmar o contexto Jinja da confirmação em GET e os campos do POST com CSRF, mantendo paths e filtros no retorno. A Agenda já usa `retorno_data`/`retorno_barbeiro`. A lista completa de clientes tem seus próprios filtros e paginação. Manter a tela de origem e seus filtros ao confirmar ou cancelar, usando destino validado pelo servidor. Os controles dos dois layouts da Agenda e das duas listas de clientes devem chegar à confirmação sem escrita.

Para Família, publicar o endpoint e formato da cotação, sinal de habilitação, identificação de cada atendimento, valores, token, aceite e payload de 409. Informar como cotar a seleção em sequência e com profissionais diferentes nas duas telas e o recorte autorizado de remarcação. O Frontend exibirá os valores do servidor por atendimento e no total, invalidará a cotação ao mudar seleção e manterá a seleção no conflito até nova confirmação. Validação só com dados fictícios, sem uso da porta 8003, WhatsApp real ou publicação. A integração fica condicionada à liberação dos contratos.


## Backend — reserva e contrato inicial da Etapa 2 Pós-Auditoria — 04/12/2026

AGENTS.md, autorização de 04/12 e status/branch `preparacao/ambiente-seguro` conferidos. Reservo `app/routers/cliente_publico.py`, `app/routers/agenda.py`, `app/routers/cadastros.py`, `app/routers/familia_agendamentos.py`, `app/services/familia_agendamento_service.py`, novos helpers `app/core/csrf_exclusoes.py`/`app/services/promocao_grupo_service.py`, novo template compartilhado `confirmar_exclusao.html`, testes pertinentes e acréscimos nesta coordenação. Preservarei alterações anteriores. Templates/JS existentes continuam com o Frontend; nenhum deles será editado incidentalmente.

**Contrato das seis exclusões:** URLs preservadas; GET autentica/confere posse e apenas apresenta confirmação. POST na mesma URL exige campo `csrf_token`, gerado na confirmação e validado pela sessão (`exclusoes_csrf_token`), antes de locks/escritas/efeitos. Token ausente/incorreto: 403. Permissões e regras atuais de pagos, catálogo/garantias permanecem revalidadas no POST. Agenda conserva `retorno_data`/`retorno_barbeiro`, inclusive como campos ocultos, e o 303 filtrado. Confirmação usa contexto `acao`, `cancelar_url`, `titulo`, `descricao`, `csrf_token`, `campos_retorno` no novo template; os links GET atuais passam a abrir essa confirmação segura.

**Família — desenho:** mesmas duas modalidades (`mesmo_barbeiro` em sequência; `individual` com horários/profissionais próprios) e mesmas rotas de criação. Novas consultas POST autenticadas de cotação em `/cliente/agendar/grupo/cotacao` e `/marcar-horario-grupo/cotacao`, com os mesmos participantes JSON/form e cliente titular atual. Retorno conterá itens/total em Decimal serializado com 2 casas e `cotacao_token`. Confirmar nas rotas atuais enviando `promocoes_cotacao` e `promocoes_aceite=1` no corpo JSON/form; ausência, expiração ou alteração relevante retorna 409 `cotacao_desatualizada` com nova `cotacao` e nenhum grupo parcial. Snapshot individual por reserva gravado antes do commit único do grupo. Sem módulo de promoções, comportamento legado preservado.

Não existe rota de remarcação de grupo inteiro: cada atendimento continua usando a edição individual já integrada ao snapshot/novo aceite, sem alterar automaticamente irmãos. O caixa lê cada snapshot individual garantido. Reservas e snapshots da criação serão revertidos juntos se qualquer integrante falhar.

Frontend: manter URLs, IDs e nomes existentes; trocar apenas a ação destrutiva por POST com token, nos dois layouts da Agenda e nas listas. Para família, aguardar os campos finais e validar novo aceite de todos os termos atualizados. Integração/contrato final e testes serão acrescentados nesta entrega. Nada de porta 8003, banco em uso, Evolution, migração persistente, stage, commit, push ou deploy.

## Frontend - contrato inicial conferido e cenários de validação da Etapa 2

Li a reserva do Backend. `app/templates/confirmar_exclusao.html` fica com o Backend. As telas de origem ficam com o Frontend e continuarão abrindo o GET de confirmação pelos mesmos caminhos. A confirmação na página enviará POST com `csrf_token` e os campos de retorno. Quando as rotas estiverem liberadas, removerei a dupla confirmação dos links de origem. Para a lista completa de clientes, confirmar no contrato final se a exclusão usará `origem=lista`, `q` e `pagina`, como a edição atual, e o retorno à página anterior se a própria exclusão esvaziar a última página.

**Cenários preparados para a validação.** Em desktop e celular, abrir a confirmação de cancelamento em Meus agendamentos, remoção nos cartões e na tabela da Agenda, exclusão nas duas listas de clientes e remoções de serviço, produto e barbeiro. Conferir que voltar preserva os filtros e que a operação é gravada apenas após confirmar. Usar data e profissional na Agenda e uma busca paginada em clientes. Conferir retorno, aviso exibido, operação única, proteção de registros pagos ou com garantia quando aplicável e recusa de POST sem token no ambiente descartável.

**Família.** Cotar na área do cliente e na criação administrativa, com dois atendimentos em sequência e com profissionais distintos. Conferir o preço de cada atendimento e o total da cotação do servidor, invalidar o preço ao mudar a seleção e confirmar de novo após 409. Conferir que o conflito mantém a seleção e que só a nova confirmação grava o grupo. Repetir com Promoções desligadas. A remarcação individual segue o fluxo de edição existente.

Preparação por leitura. Aguardando o contrato final e a liberação das rotas para a integração e os testes em navegador.


## Backend — contrato liberado ao Frontend: Etapa 2 Pós-Auditoria — 05/12/2026

Os seis GETs de confirmação e POSTs correspondentes estão implementados localmente. A integração de cotação/snapshot da família também está implementada; os testes finais complementares estão em execução. Templates/JS de origem continuam com o Frontend. Novo `app/templates/confirmar_exclusao.html` permanece reservado ao Backend até o fechamento da rodada.

### Cancelamento e exclusões

| Caminho preservado | Permissão preservada | Retorno padrão |
| --- | --- | --- |
| `/cliente/cancelar/{agendamento_id}` | Cliente autenticado, somente reserva própria não paga | `/cliente/meus-agendamentos` |
| `/remover-agendamento/{agendamento_id}` | Equipe administrativa (`admin`, `super_admin`, `recepcao`) | `/agendamentos`, com filtros |
| `/excluir-cliente/{cliente_id}` | Equipe administrativa; recusa cliente com atendimento pago | `/cadastrar-cliente` ou lista filtrada |
| `/excluir-servico/{servico_id}` | `admin` e `super_admin`, guardas existentes | `/servicos` |
| `/excluir-produto/{produto_id}` | `admin` e `super_admin`, guardas existentes | `/produtos` |
| `/remover-barbeiro/{barbeiro_id}` | `admin` e `super_admin`, guardas existentes | `/cadastrar-barbeiro` |

- GET não executa locks de mutação, deletes, notificações, auditoria ou WhatsApp. Renderiza `confirmar_exclusao.html`, com formulário `method=post`, `action=acao`, `csrf_token` e `campos_retorno` ocultos. Cliente sem sessão, posse inválida, agendamento pago ou item inexistente seguem os bloqueios/retornos aplicáveis; o POST revalida a regra após obter os locks existentes.
- POST exige token da sessão, com campo **`csrf_token`**. Ausente, incorreto, não ASCII ou de outra sessão: **403**, antes de qualquer escrita/efeito. Não reutilizar tokens de Promoções/Bloqueios. O GET da confirmação entrega o token `exclusoes_csrf_token` da sessão como `csrf_token` do formulário; não é necessário adicionar um token aos links de origem.
- O sucesso/erro de negócio preserva **303**, destinos e mensagens existentes. URLs externas não são recebidas como destino. Sem mudança nas APIs REST de DELETE, nas outras operações de cadastro ou nas permissões.
- **Agenda:** enviar `retorno_data` e `retorno_barbeiro` no GET; a confirmação os preserva ocultos no POST e no botão Voltar. O POST aceita os campos ocultos e mantém o fallback de query, normalizados por `ler_retorno_agenda`. Os dois layouts usam o mesmo contrato.
- **Lista de clientes — resposta à solicitação do Frontend:** usar GET `/excluir-cliente/{id}?origem=lista&q=...&pagina=...`, igual à edição. `origem` só aceita `lista`; `q` tem até 200 caracteres; `pagina>=1`. Confirmação preserva os três campos ocultos e o Voltar. POST retorna à lista com a mesma busca; após excluir, recalcula a página disponível para que remover o último cliente da última página retorne à anterior. Sem `origem=lista`, preserva o retorno a `/cadastrar-cliente`.
- O Frontend pode manter links GET para abrir a nova confirmação e remover os `confirm()` antigos que duplicam essa etapa. Preservar IDs, URLs e seletores existentes. Não transformar a navegação GET em exclusão por JavaScript.

### Cotação e aceite da família

- Consultas reais **POST** `/cliente/agendar/grupo/cotacao` (sessão do titular) e **POST** `/marcar-horario-grupo/cotacao` (equipe). Header de retorno `Cache-Control: no-store`. Sem Promoções: 404 na consulta; criação legada continua sem exigir cotação.
- Corpo JSON igual à criação: `participantes: [...]`; na administrativa, `cliente_id`. Cada participante mantém `dependente_id`/`nome_avulso`, `barbeiro_id`, `data`, `hora`, `servico_ids`. Também aceita formulário com `participantes_json` (ou `participantes` JSON em string) e cliente administrativo `cliente_id`/`cliente`.
- Cotação **200**, com `grupo=true`, `moeda=BRL`, `estimativa=false`, `cliente_id`, `itens`, `bruto`, `desconto`, `liquido`, `cotacao_token` e `expira_em`. Cada item tem `ordem`, `dependente_id`, `nome_atendido`, `selecao`, serviços/aplicações e os três valores monetários individuais. Valores e totais vêm de `Decimal`, serializados como strings de duas casas; a interface não recalcula desconto.
- Confirmar nos **mesmos POSTs existentes** `/cliente/agendar/grupo/confirmar` ou `/marcar-horario-grupo`, enviando o mesmo corpo e **`promocoes_cotacao=<cotacao_token>`**, **`promocoes_aceite="1"`**. Token de grupo vinculado ao operador/titular, nonce da sessão, participantes/seleções e termos atuais de cada atendimento, com validade de 600s. Um token individual não substitui o do grupo.
- Token ausente/expirado, troca de sessão/seleção ou mudança relevante de catálogo/oferta: **409**, JSON `{codigo: "cotacao_desatualizada", mensagem: "Confira o preço atualizado e confirme novamente.", cotacao: {...nova cotação...}}`. Preservar a seleção local, mostrar os itens/total atualizados e aguardar outro aceite explícito; não reenviar automaticamente.
- Consulta apenas calcula: não reserva, não grava snapshot e não notifica. Na confirmação, o servidor revalida sob o mutex de Promoções antes dos locks ordenados de profissionais. Cria grupo, reservas, vínculos e snapshots individuais, com **um único commit**. Falha em qualquer participante/snapshot reverte tudo, antes de notificação/WhatsApp.
- Modalidades preservadas: sequência sem intervalo no mesmo barbeiro (`mesmo_barbeiro`) e seleções independentes/profissionais distintos (`individual`). São expressas pelos próprios participantes, como antes; não há novo campo obrigatório `modo` na criação.
- Sucesso mantém 201 JSON com `grupo_id`, `itens`, `redirect_url`, ou 303 HTML quando esse for o transporte usado. Erros de conflito/entrada continuam 400 JSON ou retorno HTML existente, sem limpeza automática da seleção no Backend.
- Cada reserva possui seu `SnapshotPromocoes` vigente. O caixa e histórico existentes consomem esse snapshot e mantêm o valor líquido garantido por atendimento, inclusive após pausa da oferta/alteração do catálogo. A reordenação dos mesmos serviços não altera os termos aceitos.
- Não há remarcação coletiva implementada. Editar um atendimento usa as rotas individuais atuais: preserva garantia sem alteração elegível; quando o preço muda, 409 e novo aceite antes de gravar nova revisão. O irmão não é modificado.

Testes iniciais já aprovados: 17 da Etapa 2 (72.818s), 36 regressões de pagos/cancelamentos/exclusão/concorrência (60.196s) e 8 anteriores de família (554.368s). Resultados finais dos cenários adicionais de paginação/seleção equivalente e regressões serão acrescidos após conclusão. Esses números não são resultados PostgreSQL.

Nenhuma atualização na porta 8003, banco em uso, migração persistente, WhatsApp real, stage, commit, push ou deploy. Confirmação final da rodada e liberação de reservas pendentes dos testes em andamento.


## Backend — fechamento local da Etapa 2 Pós-Auditoria — 05/12/2026

**Estado:** Backend implementado e validado em SQLite descartável; contrato publicado na seção imediatamente anterior. Reservas de arquivos desta tarefa liberadas para revisão. Frontend pode integrar os consumidores existentes e validar em navegador. Não significa liberação para atualizar a imagem da porta 8003. PostgreSQL permanece pendente por indisponibilidade do Docker.

### Entrega e impacto

1. **Seis mutações HTML protegidas:** GETs apenas confirmam; POSTs na mesma URL validam `csrf_token` antes de alterar dados. Preservadas autenticação/perfis, posse do agendamento, recusa de pagos e cliente com pago, guardas de catálogo para reservas futuras, efeitos existentes de notificação/auditoria e redirects 303. APIs REST não alteradas.
2. **Navegação:** Agenda mantém data/profissional em Voltar, campos ocultos e retorno após POST. Exclusão de clientes com `origem=lista`, `q`, `pagina` mantém a busca e recalcula a página disponível se a última esvaziar. Se a leitura secundária de paginação falhar após a exclusão já confirmada, retorna sucesso à página 1 com a mesma busca; não apresenta falsa falha de exclusão.
3. **Família:** cotação autenticada por grupo; aceite assinado vinculado à sessão e aos termos de cada participante; 409 e nenhuma gravação parcial quando os termos mudam. Cada atendimento recebe snapshot vigente no mesmo commit da reserva e do grupo. O caixa usa o valor líquido garantido individual; promoção pausada e preço do catálogo alterado não o apagam. Não há migração ou nova tabela necessária para essa garantia: usa os snapshots existentes.
4. **Atomicidade e remarcação:** falha após a gravação do segundo snapshot reverte grupo, duas reservas, vínculos e snapshots nas duas modalidades. A remarcação individual mantém o irmão; mudança de preço exige novo aceite e nova revisão, mantendo o histórico anterior. Reordenação dos mesmos serviços é canônica e preserva o aceite.
5. **Compatibilidade:** sem `app.state.promocoes`, família mantém o comportamento legado e não consulta/grava snapshots promocionais. Com Promoções ativo, o Frontend precisa integrar o novo contrato antes da publicação; a confirmação antiga sem token retorna 409. Links antigos das exclusões continuam funcionais, abrindo a confirmação segura; remover a dupla confirmação visual fica com o Frontend.

### Arquivos desta tarefa

Produto:

- `app/core/csrf_exclusoes.py` (novo), `app/templates/confirmar_exclusao.html` (novo).
- `app/routers/cliente_publico.py`, `app/routers/agenda.py`, `app/routers/cadastros.py`.
- `app/services/promocao_grupo_service.py` (novo), `app/services/familia_agendamento_service.py`, `app/routers/familia_agendamentos.py`.

Testes:

- Novos `tests/test_pos_auditoria_etapa2.py`, `tests/run_pos_auditoria_etapa2_postgresql.py`, `tests/exclusoes_test_support.py`.
- Consumidores de mutações atualizados para GET de confirmação seguido de POST real com CSRF em `test_auth_access.py`, `test_agenda_return_context.py`, `test_management_access.py`, `test_promotions_phase3.py`, `test_promotions_8003_preparation.py`, `test_pos_auditoria_etapa1.py` e `test_bloco2_correcoes.py`. As expectativas de posse/pagos/notificações/concorrência continuam verificadas. O helper não tenta excluir se o GET já recusou o acesso/pago; a nova suíte cobre explicitamente POST com pago alterado depois da confirmação.

Documentação: somente acréscimos nesta coordenação. Nenhum template/JavaScript existente do Frontend editado. Nenhum model, migração, dependência, `.env`, configuração sensível ou arquivo de operação da 8003 alterado. Alterações anteriores dos demais agentes preservadas.

### Evidências executadas — resultados SQLite desta entrega

**181 execuções de testes aprovadas nas últimas baterias correspondentes (20 + 43 + 101 + 9 + 8); não é a suíte global do repositório.**

1. Suíte da Etapa 2:

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_pos_auditoria_etapa2.py -q
```

**20 testes em 85.165s — OK.** Cobertura: seis GETs sem INSERT/UPDATE/DELETE e sem notificações; CSRF ausente/inválido/outra sessão; posse/perfis; pago entre confirmação e POST; sucesso das exclusões; catálogo/garantias; cliente com pago; filtros Agenda; lista filtrada e última página; falha secundária de paginação; sequência pelo cliente; horários simultâneos com profissionais distintos pela administração e formulário; pausa da promoção e novo aceite; seleção/sessão alteradas; rollback integral após segundo snapshot nas duas modalidades; valor garantido até pagamento, histórico e baixa de estoque por atendimento; remarcação individual com 409 e irmão preservado; reordenação de serviços; módulo desligado.

2. Autenticação e regressões de cancelamento, exclusão, pagos e concorrência:

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_auth_access.py -k AccessTests -k Cancellation -k ClientDeletion -k PaidBookingLock -q
```

**43 testes em 99.432s — OK.** Inclui dependências de autenticação dos novos GETs/POSTs, notificações e competição com pagamento/criação/edição. Inspeções de SQL PostgreSQL com mocks neste lote não equivalem a execução em PostgreSQL real.

3. Regressões de navegação, gestão, caixa/relatórios, clientes, Etapa 1 e preparação da imagem (tudo descartável, sem usar a instância real):

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B -c "import sys, unittest; sys.path.insert(0, 'tests'); unittest.main(module=None, argv=['unittest', 'test_agenda_return_context', 'test_management_access', 'test_promotions_phase3', 'test_customer_list', 'test_pos_auditoria_etapa1', 'test_promotions_8003_preparation', '-q'])"
```

**101 testes em 150.444s — OK.** As exceções exibidas durante os casos de falha são injetadas com dados fictícios; os casos passaram.

4. Bloco 2, executado isoladamente por usar chave fictícia própria:

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_bloco2_correcoes.py -q
```

**9 testes em 18.117s — OK.**

5. Regressões anteriores da família com módulo promocional desligado:

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_familia_agendamentos.py -q
```

**8 testes em 554.368s — OK.** Inclui lembretes com transporte simulado e estrutura exclusivamente descartável. Este tempo inclui a lentidão da primeira rodada do ambiente.

### Falhas e reexecuções registradas

- Primeira suíte nova: **16 testes em 261.878s — 16 erros de preparação**, por telefone obrigatório ausente no barbeiro fictício. Corrigida a fixture.
- Reexecução com `-f -q`: **5 testes em 36.378s — 1 erro de dados fictícios**, nascimento obrigatório ausente em cliente criado no caso. Completados os dados obrigatórios.
- Primeira bateria funcional após essas correções: **17 testes em 72.818s — OK**. Lote inicial de cancelamentos/pagos/exclusões: **36 testes em 60.196s — OK**; posteriormente ampliado/reexecutado no lote final de 43.
- Após acrescentar paginação/reordenação: **19 testes em 129.864s — 1 falha**. O caso de reordenar serviços também aumentava a duração e criava conflito real com o segundo atendimento no mesmo profissional; o servidor recusou corretamente. Ajustado o cenário para profissionais distintos. Reexecução: **19 em 70.025s — OK**.
- Primeira tentativa do lote de seis módulos não executou casos: import auxiliar fora da ordem de `__future__` em teste adaptado. Corrigida a posição dos imports, preservando docstrings; compilação dos sete testes adaptados aprovada. Reexecução final do lote: 101 OK, conforme acima.
- Acrescentada proteção/teste da falha de paginação após exclusão confirmada; nova execução completa da suíte: **20 em 85.165s — OK**, resultado final utilizado no total de 181.

### PostgreSQL — separado do histórico, pendente nesta etapa

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B tests/run_pos_auditoria_etapa2_postgresql.py
```

**Nenhum teste PostgreSQL executado.** Tentativa encerrada na inspeção da imagem local por ausência do pipe `dockerDesktopLinuxEngine`/daemon indisponível, antes de criar container ou banco. O runner está preparado para executar os 20 casos em esquema/container tmpfs próprios quando o Docker estiver disponível. Não iniciei/reiniciei o Docker nem serviços compartilhados: a instância em uso pode ter automações reais ativas. Não se atribuem a esta mudança os resultados PostgreSQL históricos dos Blocos/Família/Promoções.

### Conferência final e próximos passos

- Compilação em memória dos 17 arquivos Python modificados/novos, sem importar aplicação nem gerar pyc: aprovada. Template novo compilado em Jinja2 e exercitado pelos testes ASGI; seis pares GET/POST conferidos. `git diff --check`: exit 0. Sem refatorações não solicitadas.
- Frontend: aplicar o contrato liberado acima nas telas de origem, integrar a cotação/aceite da família e validar navegador desktop/celular com dados fictícios, inclusive 409 mantendo seleção e filtros. O Backend não declara essa validação visual executada.
- Revisor: revisar os limites de transação/CSRF/permissões/garantias e o contrato de retorno. Arquivos reservados nesta tarefa, inclusive o template novo, agora liberados para revisão coordenada.
- Backend: executar o runner PostgreSQL após disponibilidade segura do Docker. A suíte global não foi executada nesta rodada; usar os resultados específicos acima.
- Toda a entrega permanece local. Porta 8003, seu banco, Evolution e automações preservados; nenhum WhatsApp real, migração persistente, stage, commit, push ou deploy.


## Revisor - chat separado | Verificação do Backend da Etapa 2 Pós-Auditoria | 05/12/2026

**Backend aprovado no recorte SQLite.** Conferidos os seis pares GET/POST, confirmação somente leitura, CSRF vinculado à sessão e retorno conforme o contrato. Em Família, a cotação do grupo é vinculada à sessão e à seleção em app/services/promocao_grupo_service.py; o snapshot individual é gravado antes do commit do conjunto em app/services/familia_agendamento_service.py:417 e :440. A exceção desfaz o grupo e seus snapshots.

**Testes desta revisão.** Quatro testes dirigidos passaram em SQLite descartável em 23,772 s: seis GETs sem mutação, seis POSTs sem CSRF válido recusados, rollback após falha no segundo snapshot nas duas modalidades e garantia preservada até o pagamento após pausa. Git diff --check passou. Os 20 testes da etapa e as demais regressões são registros do Backend. PostgreSQL ainda pendente por indisponibilidade do Docker no registro da entrega. Não foram iniciados serviços ou executado navegador nesta revisão.

**Integração pendente.** Último registro do Frontend é de preparação; não localizei ponte de cotação/aceite da família nos templates/JS. Com Promoções ativas, formulário antigo sem token não conclui a criação promocional. Links legados das exclusões abrem a nova confirmação segura; retirar confirmações duplicadas e preservar o retorno das listas e Agenda é trabalho do Frontend. Esta etapa ainda não está pronta para a porta 8003. Registro apenas por acréscimo.


## Backend — verificação de disponibilidade para PostgreSQL da Etapa 2 — 05/12/2026

Pedido do usuário: executar `tests/run_pos_auditoria_etapa2_postgresql.py` quando o Docker estiver disponível em condições seguras, somente com PostgreSQL descartável e WhatsApp simulado, sem alterar a porta 8003.

AGENTS.md, branch `preparacao/ambiente-seguro`, status do Git, parecer do Revisor e runner/infra de isolamento conferidos em leitura. Verificações realizadas:

```powershell
docker --context desktop-linux version --format '{{.Server.Version}}'
docker --context desktop-linux context inspect desktop-linux --format '{{.Endpoints.docker.Host}}'
```

**Resultado:** contexto aponta para o endpoint local esperado `npipe:////./pipe/dockerDesktopLinuxEngine`, porém o daemon está indisponível: pipe não encontrado. Nenhuma versão de servidor Docker retornada. Assim, a condição de disponibilidade não foi atendida e o runner não foi iniciado nesta rodada.

**PostgreSQL nesta rodada: 0 testes executados; sem duração de suíte, falhas de casos ou reexecuções.** Nenhum container/banco criado. Os 20 casos permanecem preparados no runner; repetir o comando abaixo após o Docker ficar disponível e o isolamento local ser confirmado:

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B tests/run_pos_auditoria_etapa2_postgresql.py
```

O runner usa imagem já existente (sem pull), container com identificação exclusiva e tmpfs, porta aleatória apenas em loopback, esquema próprio por caso, transporte WhatsApp simulado e bloqueio de HTTP externo. Limpeza limitada ao próprio container identificado. Não utiliza o volume/banco da 8003.

Resultados SQLite anteriores e PostgreSQL históricos preservados separadamente; nenhum deles é declarado reexecutado. Nesta rodada só foi acrescentado este registro: nenhum código, configuração, banco em uso, serviço Docker, porta 8003, Evolution ou automação alterado; sem início/reinício do Docker, WhatsApp real, migração persistente, stage, commit, push ou deploy.

## Frontend — integração e validação da Etapa 2 Pós-Auditoria — 05/12/2026

**Família.** Integrei as consultas de cotação em `/cliente/agendar/grupo/cotacao` e `/marcar-horario-grupo/cotacao` nos templates `cliente/agendar.html` e `marcar_horario.html`, com a parcial `cliente/resumo_cotacao_familia.html` e `app/static/js/familia_agendamentos.js`. O primeiro clique mostra os preços líquidos do servidor por atendimento e o total garantido ao confirmar. O clique seguinte envia o token e `promocoes_aceite="1"` às rotas de criação existentes. Mudanças na seleção invalidam a cotação, inclusive quando a resposta chega atrasada. Em 409, a seleção atual é mantida e o resumo atualizado recebe foco. O operador ou cliente precisa confirmar novamente.

**Cancelamento e exclusões.** Retirei a confirmação duplicada em Meus agendamentos, cartões e tabela da Agenda, clientes recentes, lista completa de clientes, Serviços, Produtos e Barbeiros. Os oito pontos de entrada continuam abrindo a confirmação do Backend. O formulário daquela página mantém o POST com CSRF. Na lista completa, o link envia `origem=lista`, `q` e `pagina`; na Agenda, os dois layouts continuam levando `retorno_data` e `retorno_barbeiro`.

**Evidências de navegador.** Rodada final aprovada em 54,356 s no Chromium com larguras de 375 e 1.440 px. Usei as rotas reais FastAPI, SQLite descartável em memória, sessão e cadastros fictícios, CSS Tailwind compilado localmente e WhatsApp simulado. Servidor em porta aleatória de loopback, com a inicialização da aplicação desativada e rede externa bloqueada.

- Área pública e criação administrativa aprovadas nas duas modalidades, com dois atendimentos no mesmo profissional em sequência e dois em profissionais distintos no mesmo horário. Conferi as reservas e os dois snapshots após a criação.
- Cotação de R$ 40,00 por atendimento e R$ 80,00 no total antes de gravar. Ao pausar a oferta fictícia, a sequência pública a 375 px e o modo individual administrativo a 1.440 px retornaram 409. O navegador mostrou R$ 80,00 por atendimento e R$ 160,00 no total, com o dependente ainda selecionado. As contagens de grupo, atendimentos, vínculos e snapshots ficaram iguais até o novo clique, que retornou 201. Os snapshots de cada atendimento registraram o preço aceito.
- Atraso controlado da resposta de cotação na sequência administrativa. Troquei o horário durante a consulta e a resposta anterior foi descartada. Com Promoções desligadas, o fluxo público e o administrativo criaram o grupo com um POST 201 direto, sem consulta ou snapshot.
- Oito pontos de entrada dos seis fluxos passaram. Em cada painel de confirmação, conferi método POST, presença do token, retorno pelo botão Voltar sem envio e um único POST 303 ao confirmar. Agenda em cartões a 375 px e em tabela a 1.440 px preservou data e profissional nos dois retornos. Na lista completa, a busca fictícia `Filtro & (A)` e a página 2 chegaram à confirmação. Voltar preservou a página 2 e excluir seu último resultado retornou à página 1 com a mesma busca.
- O foco chegou ao título do resumo e a área de preço coube nas larguras testadas. `node --check` e `git diff --check` passaram. As tentativas intermediárias ajustaram somente a fixture para selecionar o serviço elegível à promoção e desligar cotação e caixa juntos durante o cenário legado.

**Limites.** A validação desta entrega foi em Chromium, com larguras emuladas e SQLite. PostgreSQL, aparelhos físicos, leitores de tela e outros navegadores ficam fora desta rodada. O Frontend editou somente templates, JavaScript e este registro. Porta 8003 e banco em uso ficaram intactos. Nenhum envio real, stage, commit, push ou deploy.


## Backend — PostgreSQL descartável da Etapa 2 executado — 05/12/2026

Após o usuário informar que o Docker estava disponível, confirmei o engine local (`desktop-linux`, Docker Server 29.3.1). Branch `preparacao/ambiente-seguro`, registros recentes e runner de isolamento conferidos. Nenhum serviço foi iniciado/reiniciado por esta operação.

### Resultado PostgreSQL desta rodada — separado do SQLite

Comando executado:

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B tests/run_pos_auditoria_etapa2_postgresql.py
```

**20 testes em 119.608s — OK; exit 0; zero falhas e zero erros. Uma execução completa, sem reexecuções nesta rodada.** Python 3.11.15 e PostgreSQL 15.18, imagem local já disponível, sem pull. A indisponibilidade registrada nas tentativas anteriores foi superada; não foi necessário modificar código ou testes.

Isolamento aplicado pelo runner: container novo com identificação exclusiva e tmpfs, porta aleatória publicada somente em `127.0.0.1`, esquema próprio por caso, variáveis fictícias somente no processo de teste, WhatsApp simulado e HTTP externo bloqueado. Ao término, o runner confirmou **“Container e dados descartáveis removidos.”** Não utilizou banco, volume ou credenciais da instância 8003.

Cenários aprovados:

- Seis GETs de confirmação sem escrita/notificação e seis POSTs com recusa de CSRF ausente, inválido ou de outra sessão.
- Posse e permissões; proteção de agendamento pago inclusive entre GET e POST; recusa da exclusão de cliente com pagamento; guardas do catálogo para reservas futuras/garantias.
- Sucesso das exclusões e preservação dos filtros da Agenda; busca/paginação da lista de clientes, retorno da última página e falha secundária de paginação após exclusão confirmada.
- Família em sequência e em profissionais distintos, com cotação/aceite e snapshots individuais na reserva; módulo desligado; token de outra sessão/seleção modificada; reordenação equivalente de serviços.
- Mudança de oferta exige novo aceite, sem grupo parcial; falha após o segundo snapshot reverte o conjunto nas duas modalidades.
- Garantia individual preservada após pausa da oferta/alteração do catálogo, pagamento com histórico e baixa de estoque; remarcação de um atendimento exige novo aceite sem alterar o irmão.

O aviso de falha de paginação exibido durante um caso foi provocado pelo teste e o caso passou; não houve falha de infraestrutura ou de teste nesta execução. A suíte não adiciona cenários extras de concorrência real além dos 20 casos compartilhados com SQLite; resultados de outras suítes de concorrência permanecem históricos e separados.

### Relação com os registros anteriores e próximo passo

- Os **20 SQLite em 85.165s** e as demais regressões SQLite anteriores **não foram reexecutados nem sobrescritos**. Estes **20 PostgreSQL em 119.608s** são uma evidência nova e separada, não uma atualização daqueles tempos/contagens.
- Pendência de execução deste runner resolvida. O registro recente do Frontend informa validação própria em Chromium/SQLite; isso não foi reexecutado pelo Backend nesta rodada. Revisor pode conferir as duas entregas e a nova evidência PostgreSQL para o parecer conjunto.
- Nesta rodada, somente este acréscimo documental foi realizado. Nenhuma alteração de código, template, JavaScript, migração, configuração ou arquivo sensível. Porta 8003, banco em uso, Evolution e automações preservados; sem WhatsApp real nos testes, migração persistente, stage, commit, push ou deploy. Esta execução não autoriza publicação ou atualização da instância em uso.


## Revisor - chat separado | Fechamento da Etapa 2 Pós-Auditoria | 05/12/2026

**Etapa 2 aprovada no escopo validado.** Conferi os oito pontos de entrada dos seis cancelamentos/exclusões: os links abrem a confirmação e o formulário envia POST com CSRF da sessão, preservando filtros e retorno. Na família, `app/static/js/familia_agendamentos.js:133` separa cotação e gravação; token e aceite seguem no POST final. A mudança de seleção invalida a cotação anterior e o 409 reapresenta os valores sem repetir o POST. Os preços individuais e o total vêm do servidor; a transação salva o grupo e os snapshots juntos. O modo sem Promoções preserva a confirmação direta.

**Evidências.** Backend registrou 20 testes PostgreSQL descartáveis aprovados em 119,608 s, além dos 20 SQLite e das regressões da entrega anterior. Frontend registrou Chromium a 375 e 1.440 px com rotas reais em fixture, nas duas modalidades de família, inclusive 409, retorno e modo desligado, e nos oito pontos de entrada de cancelamento/exclusão. Nesta rodada fiz revisão estática, `node --check app/static/js/familia_agendamentos.js` e `git diff --check`, ambos aprovados. Os quatro testes SQLite independentes constam do parecer anterior. PostgreSQL e navegador não foram repetidos pelo Revisor nesta rodada. Nenhum novo bloqueio identificado no escopo.

A atualização da imagem da porta 8003, incluindo Etapas 1 e 2, fica para autorização operacional própria. Nenhuma alteração de código ou ambiente em uso, envio real, migração persistente, stage, commit, push ou deploy. Registro somente por acréscimo.


## Backend — reserva operacional: atualização autorizada das Etapas 1 e 2 na 8003 — 05/12/2026

Pareceres aprovados e autorização operacional do usuário conferidos. Branch `preparacao/ambiente-seguro` verificada; alterações de todos os agentes preservadas. Esta operação reserva apenas acréscimos na coordenação e artefatos privados de backup/build/validação, sem editar código, `.env`, Compose aprovado ou migrações. Será construída/validada a candidata, gerado backup consistente com restauração isolada verificada e recriado somente `app` com o override em uso (`compose.alerta-diario-8003.disparo-real.yaml`). PostgreSQL/Evolution/volumes/configurações serão preservados. A imagem atual foi identificada e recebeu tag exclusiva de rollback; detalhes completos ficarão no fechamento. Nenhuma autorização de migração persistente ou envio de teste por WhatsApp.


## Backend — Etapas 1 e 2 Pós-Auditoria atualizadas na porta 8003 — 05/12/2026

**Estado: NO AR, aplicação saudável.** Atualização operacional explicitamente autorizada pelo usuário após os pareceres de aprovação de Backend/Frontend/Revisor. Branch `preparacao/ambiente-seguro`; nenhum stage/commit/push/deploy externo. Reserva operacional encerrada.

### Imagem candidata e imagem em execução

- Candidata construída de contexto sanitizado com **164 arquivos** do checkout, incluindo CSRF/POSTs, cotação/snapshot do grupo, parcial de preços e JavaScript integrado pelo Frontend. Sem `.env`, banco, backup, logs ou credenciais de fallback no contexto. Manifesto de fontes conferido antes e depois da operação; nenhuma divergência.
- Tag imutável desta operação: `barbearia-alerta-diario-8003:pos-auditoria-etapas12-20261205-4658cf97`.
- **Imagem em execução:** `sha256:50ad49b97f736c21b821fc2502fbb17db4bada8d551c14d3c3ae8174669ecc1d`; tag operacional `barbearia-alerta-diario-8003:candidata` aponta para essa imagem.
- Novo container da aplicação: `59b9acdf9d7febd8e3afe4b57a65b9d7847fd68861587c6c55aeb44f2f6d8c09`.
- Contexto selecionado: `C:\Users\Thiago Silva\AppData\Local\BarbeariaPreparacao\promocoes-8003\8d2e322c97fc42ee8b73ef58452eefbe`. Mantido para rastreabilidade e uso do Compose/rollback, sem backups ou configurações sensíveis.
- Dependências conferidas em container sem rede: FastAPI 0.135.1, Starlette 0.52.1, SQLAlchemy 2.0.48, asyncpg 0.31.0, Pillow 11.2.1, itsdangerous 2.2.0 e cryptography 46.0.5. Nenhuma dependência instalada/atualizada nesta operação.

### Backup atualizado e restauração isolada verificada

- Backup privado: `C:\Users\Thiago Silva\AppData\Local\BarbeariaBackups\promocoes-8003\20261205T130140Z-f97195a0\banco-8003.dump`.
- SHA-256: `741d13cde42c0f8f8f29c33ba2688db977713e47e581091403658b8124b22495`; tamanho: **84946 bytes**; **29 tabelas**.
- Backup consistente, somente leitura, com snapshot PostgreSQL exportado; manifesto `manifesto.json` no mesmo diretório. ACL restrita ao usuário e SYSTEM. Arquivo fora do repositório e do contexto Docker.
- **Restauração aprovada:** `pg_restore --exit-on-error --single-transaction --no-owner --no-acl` em PostgreSQL temporário, usando a mesma imagem do PostgreSQL existente, sem volumes da instância em uso.
- Contagens e hashes SHA-256 de **todas as 29 tabelas** restauradas coincidiram com o mesmo snapshot do backup. Tabelas preservadas; **nenhuma migração aplicada**. Manifesto atualizado com `restore_verified=true`.
- Candidata iniciou nessa cópia restaurada com banco somente leitura, rede Docker interna, credenciais fictícias e robôs/disparo real desativados **somente na validação isolada**. `/health` e `/health/ready` retornaram 200; JS de família/notificações e CSS conferidos por hash. Integridade da cópia reavaliada após a validação, sem alteração dos registros.
- Containers temporários e rede interna da validação removidos. Build: 5.546s; backup: 1.219s; restauração/validação isolada: 16.921s. Esses tempos são operacionais, separados das suítes SQLite/PostgreSQL já registradas.

### Recriação e preservação da configuração

Foi usado o Compose existente `local_data/uso-real/compose.yaml` com o **override aprovado e já em uso** `compose.alerta-diario-8003.disparo-real.yaml`. Antes de recriar, comparei em memória todas as variáveis efetivas do Compose/candidata com o ambiente do container atual; igualdade confirmada, sem exibir valores sensíveis. Comando de operação, mounts, porta, redes, política de reinício, rotação de logs e healthcheck preservados. Nenhum Compose ou `.env` editado.

Comando aplicado, com `PROMOCOES_CONTEXTO_CANDIDATO` definido apenas no processo para o contexto privado validado:

```powershell
docker --context desktop-linux compose --project-name barbearia-uso-real --file local_data/uso-real/compose.yaml --file compose.alerta-diario-8003.disparo-real.yaml up --detach --no-deps --no-build --pull never --force-recreate app
```

**Somente `app` foi recriado.** Pós-conferência:

- PostgreSQL: container `e6455df5ba11c1da4c21c226bf2a31455eb3d850a98258c8e949174115f66731` — mesmo ID e instante de início anteriores, **healthy**; volume `barbearia-uso-real_pg_data` preservado.
- Evolution: container `be5e6fd9e30402f94c3085c322d56004501f765d6c970eb6d9dbff35f17b31e5` — mesmo ID e instante de início anteriores, **healthy**; volumes de instâncias/store preservados.
- Aplicação: apenas volume de logs existente `barbearia-uso-real_app_logs`; nenhum bind de código. Porta **8003** mantida.
- Flags existentes preservadas: ATIVAR=1, AUTOMACOES=1, FAMILIA=1, ALERTA_DIARIO=1, ALERTA_DIARIO_DISPARO_REAL=1, REPESCAGEM_10H=1, AVISOS_V2=0, CONTINGENCIA=0. As automações usuais continuam na configuração previamente autorizada; nenhuma campanha/envio de teste foi criado.
- Esquema em uso conferido em consulta somente leitura: mesmas **29 tabelas** do backup, sem aplicação de migração ou restauração no banco em uso.

### Conferência operacional publicada

- `http://127.0.0.1:8003/health` → **200**, `status=healthy`.
- `http://127.0.0.1:8003/health/ready` → **200**, `status=ready`; healthcheck do container **healthy**.
- `/static/js/familia_agendamentos.js`, `/static/js/notificacoes.js`, `/static/css/ofertas_cliente.css` → **200**, bytes/hashes iguais aos da candidata isolada.
- `/openapi.json` confirmou os seis pares GET/POST de cancelamento/exclusão e as duas consultas POST de cotação familiar, `/cliente/agendar/grupo/cotacao` e `/marcar-horario-grupo/cotacao`.
- Conferência restrita a saúde, recursos estáticos, metadados de rotas e esquema. Não abriu a Agenda, não fez login de teste, não criou/remarcou/cancelou reservas e não acionou WhatsApp de teste.
- Os testes de negócio já aprovados em SQLite/PostgreSQL descartáveis e Chromium permanecem os registros anteriores; não foram repetidos com dados em uso. `git diff --check` aprovado; nenhuma edição de código nesta operação.

### Rollback de imagem disponível

Imagem anterior preservada: `sha256:5153455c6a48f969b41537336bc8906c937c7bce89b708eff5a49443f4e87bf6`.

Tag exclusiva de retorno: **`barbearia-alerta-diario-8003:antes-pos-auditoria-etapas12-20261205-42361550`**. Existência e hash verificados antes e depois da atualização. Rollback automático estava preparado para falha da recriação/saúde; **não foi necessário**.

Procedimento de contingência, a partir da raiz do clone, para recriar somente a aplicação com a imagem anterior:

```powershell
$env:PROMOCOES_CONTEXTO_CANDIDATO = 'C:\Users\Thiago Silva\AppData\Local\BarbeariaPreparacao\promocoes-8003\8d2e322c97fc42ee8b73ef58452eefbe'
docker --context desktop-linux image tag barbearia-alerta-diario-8003:antes-pos-auditoria-etapas12-20261205-42361550 barbearia-alerta-diario-8003:candidata
docker --context desktop-linux compose --project-name barbearia-uso-real --file local_data/uso-real/compose.yaml --file compose.alerta-diario-8003.disparo-real.yaml up --detach --no-deps --no-build --pull never --force-recreate app
```

Esse retorno troca a imagem e **mantém o banco atual**, inclusive snapshots e registros produzidos após a atualização. Não restaurar automaticamente o dump sobre o banco em uso, pois isso perderia alterações posteriores. A imagem anterior volta também ao comportamento anterior às Etapas 1/2; usar somente como contingência. Uma restauração real do banco exigiria decisão operacional específica.

Estado técnico e logs de operação sem exposição de variáveis/credenciais: `C:\Users\Thiago Silva\AppData\Local\BarbeariaPreparacao\operacoes\pos-auditoria-etapas12-20261205-2e712d951c`. Backup e artefatos privados mantidos. Nenhum push ao GitHub, alteração no Fly.io, migração persistente ou envio de teste por WhatsApp.


## Revisor Técnico — Conferência pós-atualização na porta 8003 — 06/12/2026

**Parecer: atualização operacional confirmada para as Etapas 1 e 2 Pós-Auditoria.** Nenhum problema comprovado nas verificações abaixo. Branch verificada: `preparacao/ambiente-seguro`, com alterações locais pendentes.

- **Verificações executadas na instância:** `/health` e `/health/ready` responderam HTTP 200 com `healthy` e `ready`. O Docker mostrou aplicação, PostgreSQL e Evolution saudáveis. A imagem efetivamente usada pelo app coincide com o SHA-256 registrado pelo Backend na seção anterior. Os IDs dos serviços coincidem com o registro operacional e os volumes de banco e Evolution estão montados.
- **Contrato e arquivos publicados:** `/openapi.json` mostrou os seis pares GET/POST de cancelamento e remoção nas rotas previstas na Etapa 2, além dos dois POSTs de cotação familiar. Os arquivos estáticos `familia_agendamentos.js`, `notificacoes.js` e `ofertas_cliente.css` responderam HTTP 200 e seus SHA-256 coincidiram com os dos arquivos locais. A consulta ao OpenAPI verifica a publicação das rotas. O comportamento de CSRF e do snapshot está coberto pelos testes isolados do parecer local anterior.
- **Revisão documental:** a evidência de integridade e restauração das 29 tabelas em PostgreSQL descartável é do Backend. A restauração e as suítes de negócio não foram repetidas nesta conferência operacional. `git diff --check` passou.
- **Encaminhamento:** as Etapas 1 e 2 podem ser usadas na demonstração local. Eventual publicação no GitHub segue como decisão separada. A conferência usou metadados do Docker e requisições de leitura a saúde, OpenAPI e arquivos estáticos, sem operações de negócio ou envios de teste.


## Revisor Técnico — Checkpoint publicado no GitHub — 06/12/2026

Publicado e confirmado no remoto `origin`, branch `preparacao/ambiente-seguro`, commit `b3d8d69486614d3641a2a3e482daefadd40d8320`. A seleção abrangeu 178 arquivos de código, templates, recursos visuais com licenças, testes, migrações, configurações e documentação técnica. As alterações desta coordenação, as notas locais de operação e os arquivos privados ficaram fora do commit. O pacote inclui os componentes opcionais de Avisos V2, já presentes nas fontes da imagem, com essa opção desligada no Compose em uso.

Antes do commit, os hashes dos 164 arquivos do checkout registrados no manifesto da imagem em execução coincidiram. Foram executados 25 testes de regressão das Etapas 1 e 2 em SQLite descartável. Após a troca de uma entrada de senha por um valor fictício, o teste de autenticação afetado também passou em nova execução. A revisão do índice incluiu `git diff --cached --check`, conferência dos caminhos e busca por padrões de segredos. A operação no GitHub não envolveu deploy, migrações ou comandos na instância da porta 8003.


## Proposta / Plano — Redesign Tema Escuro e Novo Fluxo da Área do Cliente (50+ Cortes com Fotos) — 06/12/2026

- **Estado:** **PLANEJAMENTO REGISTRADO** (nenhum código de aplicação, template ou banco alterado nesta etapa; protótipo visual validado com o usuário fora do repositório).
- **Objetivo:** modernizar toda a área pública do cliente para **tema escuro fixo** (preto/grafite com detalhes em dourado/âmbar e verde de confirmação) e transformar `/cliente/agendar` em um fluxo rápido em 4 passos preparado para **~50 opções de serviços/cortes com fotos**, mantendo 100% dos contratos de negócio atuais (horários, promoções com snapshot/409, modo Família com cotação/aceite, CSRF nas exclusões/cancelamentos).

### 1. Escopo Backend (a reservar quando autorizado)
- **Catálogo de Serviços (`app/models/servico.py`, `app/routers/cadastros.py` e migração explícita se houver nova coluna):**
  - Adicionar suporte opcional a `categoria` (ex.: `Cortes`, `Barba`, `Combos`, `Outros`) e `imagem_url` / upload controlado de foto para cada serviço, gerenciável pelo painel `/servicos` (com fallback visual elegante quando o serviço não tiver foto).
- **Atalho "Repetir último corte" (`app/routers/cliente_publico.py`):**
  - Consultar o último agendamento do cliente autenticado (serviços + último barbeiro ativo) e expor no contexto de `GET /cliente/agendar` para pré-seleção em 1 toque.
- **Preservação de contratos:**
  - Manter rotas, métodos HTTP, nomes de campos (`data`, `barbeiro`, `servico`, `hora`), validações de duração/conflito, `POST /cliente/agendar/confirmar`, `POST /cliente/agendar/grupo/cotacao`, `POST /cliente/agendar/grupo/confirmar` (com `promocoes_cotacao` e `promocoes_aceite`) e `GET/POST /cliente/cancelar/{id}` com `csrf_token`.

### 2. Escopo Frontend (a reservar quando autorizado)
- **Base e telas da área pública do cliente (painel administrativo permanece intacto):**
  - `app/templates/cliente/base_cliente.html`: cabeçalho, menu mobile, fundo escuro (`zinc-950`/`zinc-900`), acentos dourados (`amber-500`) e barra de resumo fixa.
  - `app/templates/cliente/acesso.html`: abas *"Já sou cliente"* e *"Primeiro acesso"* no novo tema escuro.
  - `app/templates/cliente/agendar.html`: fluxo em 4 passos no mesmo formulário:
    1. **Escolha do Corte (50+ opções):** atalho *"Repetir meu último corte"*, busca instantânea por nome, abas de categoria (`Todos`, `Cortes`, `Barba`, `Combos`, `Promo`), grade em 2 colunas com foto, duração, preço e selo `PROMO`.
    2. **Profissional e Data:** cards de barbeiros (com opção *"Qualquer disponível"* se habilitada) e pílulas rápidas de data (`Hoje`, `Amanhã`, próximas datas + seletor de calendário).
    3. **Horário em 1 Toque:** grade de horários disponíveis via `/cliente/agendar` (preservando atualização dinâmica atual) + alternância para modo **Família** (`exibir_familia`, cotação e tratamento de `409`).
    4. **Revisão e Confirmação:** resumo final com total (e desconto promocional garantido) + botão de confirmação.
  - `app/templates/cliente/meus_agendamentos.html` e `app/templates/cliente/editar_agendamento.html`: alinhados ao tema escuro, preservando links GET de confirmação com CSRF no cancelamento e regras de disponibilidade na edição.

### 3. Validação prevista antes de publicar na porta `8003`
- Testes automatizados em SQLite descartável + PostgreSQL 15.18 descartável (incluindo migração das colunas de foto/categoria se aplicável).
- Testes em navegador (Chromium `375px` e `1440px`) cobrindo: login/cadastro, busca e filtro entre 50 serviços, *"Repetir último"*, seleção múltipla, modo Família com cotação/`409`, edição e cancelamento com CSRF.
- Parecer do Revisor Independente antes de qualquer build/atualização na instância `barbearia-uso-real` (porta `8003`).



## Revisor Técnico — Parecer sobre o redesign da Área do Cliente — 06/12/2026

**Parecer de desenho:** iniciar pela apresentação e pelo fluxo em quatro passos, após autorização, usando os endpoints atuais e um catálogo descartável de 50+ serviços. Ajustar os contratos abaixo antes de implementar as respectivas telas. Foto/categoria persistidas e histórico para repetição podem entrar depois, com escopo próprio. Revisão estática do checkout na branch `preparacao/ambiente-seguro`. Nenhum teste de execução nesta etapa.

- **Alta — Cadastro novo.** `app/templates/cliente/acesso.html:34` e `app/routers/cliente_publico.py:44` usam quatro dígitos no login. `app/templates/cliente/cadastro.html:53` exige data completa para o POST de cadastro em `app/routers/cliente_publico.py:84`. A aba proposta com apenas ano rejeitaria cadastros ou exigiria mudar o dado persistido. Usar ano no login e data completa no primeiro acesso, preservar a tela de continuação para telefone ainda não cadastrado e validar preenchimento, erros e duplicidade.
- **Alta — Preço e disponibilidade na revisão final.** `app/templates/cliente/agendar.html:307` carrega horários com o contrato existente. A oferta individual vem de `app/routers/promocoes_consulta.py:52`; `app/static/js/promocoes_cliente.js:30` distingue estimativa de cotação vinculada à seleção, e `app/static/js/familia_agendamentos.js:133` trata token e reconfirmação do grupo. A soma da vitrine pode divergir do valor válido para a data, hora, profissional e participantes. Rotular a soma inicial como estimativa. Exibir o valor cotado no passo final, invalidar horário/cotação quando houver mudança relevante, impedir que uma resposta antiga substitua a seleção atual e, em 409, manter entradas e pedir nova confirmação quando o preço mudou. Preservar o preço já garantido ao remarcar conforme o contrato existente. Fotos/categorias não devem redefinir as regras de combo ou desconto.
- **Média — Repetição, data e profissional.** `app/routers/cliente_publico.py:178` não fornece histórico pronto para repetição e calcula o dia em fuso da barbearia. `app/models/agendamento.py:22` tem data, hora e flags de pagamento/confirmação e `app/models/barbeiro.py:6` não tem campo ativo. Definir atendimento elegível como atendimento próprio concluído segundo regra de negócio acordada (proposta inicial: passado e pago). Pré-selecionar apenas serviços ainda disponíveis e profissional ainda selecionável. Em ausência de histórico, ocultar o atalho. Se o profissional ou parte do corte estiver indisponível, abrir a etapa correspondente mostrando o que precisa ser escolhido. Só pular para horários quando houver data válida no fuso da barbearia e profissional definido. A opção “Qualquer disponível” fica para contrato separado: o GET tolera barbeiro vazio, mas o formulário atual o exige e o POST espera um ID concreto (`app/templates/cliente/agendar.html:36`, `app/routers/cliente_publico.py:221` e `:260`).
- **Média — Catálogo e gestão de fotos.** `app/models/servico.py:15` ainda não tem categoria nem imagem e `app/routers/cadastros.py:227` e `:259` já atendem o cadastro administrativo. Permitir sua alteração mínima apenas se a gestão pelo painel for aprovada. Propor categoria opcional com fallback “Outros” e foto ausente com placeholder. Começar por mídia própria ou origem permitida. Se houver upload, definir formato raster, limites, validação no servidor, autorização, armazenamento persistente e substituição. Para novas colunas, testar migração aditiva e compatibilidade com registros antigos nos dois bancos descartáveis. “Promo” deve ser derivado da elegibilidade que o backend conhece, com regra explícita antes de haver data/hora; “Combos” precisa distinguir categoria de serviço de combinação promocional.
- **Média — Tema e preço histórico.** `app/core/csrf_exclusoes.py:29` usa confirmação compartilhada entre cliente e administração. Restringir o tema ao contexto cliente e incluir no teste cadastro de continuação, edição, confirmação de cancelamento, estados vazios e rotas opcionais montadas. A lista em `app/routers/cliente_publico.py:346` e `app/templates/cliente/meus_agendamentos.html:44` ainda não apresenta valor histórico. Se o cartão mostrar valor, acordar antes a fonte de valor reservado/pago e a exibição para registros legados; não recalcular o histórico com o preço atual do catálogo.

**Critérios de aceite para o revisor:** em Chromium a 375 px e 1440 px, verificar navegação por teclado, foco ao trocar etapa, fotos lentas/ausentes e barra fixa sem cobrir ações. Cobrir busca sem acentos, seleção preservada ao buscar/filtrar/voltar, mudanças rápidas de data/profissional, envio único, sessão expirada, ambos os modos Família, 409 e cancelamento com CSRF. Validar o redesign em fixture isolada e, quando houver mudança de backend, testar também os contratos e a migração nos bancos descartáveis. A publicação em GitHub e a atualização da porta 8003 dependem de autorização posterior.



## Backend — reserva: Fase 1 do redesign da Área do Cliente — 06/12/2026

AGENTS.md, plano/parecer de 06/12 e checkout atual conferidos na branch `preparacao/ambiente-seguro` (checkpoint local já inclui as Etapas 1/2). Reservo somente `docs/CONTRATO_AREA_CLIENTE_REDESIGN_FASE1.md`, `tests/cliente_redesign_fixture.py`, `tests/test_cliente_redesign_fase1.py` e acréscimos nesta coordenação. Nenhuma reserva sobre templates/JS do Frontend nem alteração em código de aplicação.

Escopo: conferir os contratos reais de login/cadastro, horários, preços/aceite, família, edição/cancelamento; propor categoria/foto e repetição/histórico para autorização posterior; preparar dados fictícios de 56 serviços em ambiente temporário para integração. Ano no login (`data_nascimento` com 4 dígitos), data completa no cadastro; propostas futuras não serão apresentadas como campos/consultas já disponíveis. Banco real, porta 8003, Evolution, migrações persistentes e publicação fora do escopo.


## Entrega — Fase 2 do Redesign da Área do Cliente (Categoria/Foto em Serviços + Repetir Último Corte) — 06/12/2026

- **Estado:** **CONCLUÍDO NO CHECKOUT LOCAL** (zero alteração em banco real, `.env` ou porta `8003`).
- **Arquivos alterados/criados:**
  - `app/models/servico.py`: adicionadas colunas opcionais `categoria` (`String(50)`) e `imagem_url` (`String(500)`).
  - `migrar_servicos_midia.py` (novo): script de migração aditiva explícita para PostgreSQL e SQLite (não executado no banco real).
  - `app/routers/cadastros.py` (`POST /servicos`): suporte a `categoria` e `imagem_url` opcionais com validação estrita (`/static/...`, `http://`, `https://`, rejeitando `javascript:`/`data:`).
  - `app/templates/administrador/servicos.html`: adicionados campos opcionais de categoria (`Cortes`, `Barba`, `Combos`, `Outros`) e URL da foto do corte.
  - `app/routers/cliente_publico.py` (`GET /cliente/agendar`): consulta do último atendimento pago/passado do cliente com serviços e barbeiro ainda disponíveis, expondo `ultimo_corte` no contexto.
  - `app/templates/cliente/agendar.html`: botão **"Repetir último"** quando `ultimo_corte` existe, exibição da miniatura da foto (com fallback `fa-cut`) e atributos `data-categoria`/`data-nome` nos cards.
  - `tests/test_servicos_midia_repetir_ultimo.py` (novo, 3 testes).
- **Verificações executadas (SQLite descartável em memória):**
  - `tests/test_servicos_midia_repetir_ultimo.py` → **3/3 OK** (`2.748s`).
  - `tests/test_frontend_integration.py` → **8/8 OK** (`19.974s`).
  - `tests/test_customer_edit_availability.py` → **27/27 OK** (`58.155s`).
  - `node --check app/static/js/agendar_cliente.js` e `git diff --check` → **OK**.
- **Observação para publicação na porta `8003`:** quando o usuário autorizar subir para `8003`, será necessário aplicar a migração aditiva `migrar_servicos_midia.py` (ou `ALTER TABLE servicos ADD COLUMN ...`) antes de iniciar a nova imagem.



## Entrega — Paginação em `GET /cliente/meus-agendamentos` — 07/12/2026

- **Estado:** **CONCLUÍDO NO CHECKOUT LOCAL** (sem alteração em templates HTML, Docker ou banco real).
- **Arquivos alterados/criados:**
  - `app/routers/cliente_publico.py`: adicionado parâmetro `pagina: int = Query(1, ge=1)` em `GET /cliente/meus-agendamentos`, tamanho fixo `por_pagina = 10`, cálculo de `total_agendamentos` (`SELECT count(...)`), `total_paginas = max(1, math.ceil(total_agendamentos / por_pagina))`, ajuste `pagina = min(pagina, total_paginas)`, busca paginada com `offset`/`limit` mantendo `order_by(Agendamento.data.desc(), Agendamento.hora.desc(), Agendamento.id.desc())`, e exposição de `pagina`, `total_paginas`, `total_agendamentos`, `tem_anterior` e `tem_proxima` no contexto do template.
  - `tests/test_meus_agendamentos_paginacao.py` (novo): testa 15 agendamentos em SQLite descartável em memória (página 1 -> 10, página 2 -> 5, página acima do total -> última página, `pagina=0` e `pagina=-1` -> 422).
- **Verificações executadas (SQLite descartável em memória):**
  - `.\.venv\compat311\Scripts\python.exe -u -X utf8 -B -m unittest discover -s tests -p test_meus_agendamentos_paginacao.py -v` → **1/1 OK** (`2.161s`).
  - `.\.venv\compat311\Scripts\python.exe -u -X utf8 -B -m unittest discover -s tests -p test_frontend_integration.py -v` → **8/8 OK** (`15.562s`).


## Validação Completa do Redesign da Área do Cliente (`bfabd4e`) e Setup PC Novo — 07/12/2026

- **Estado:** **NÃO APROVADO para publicação direta na porta `8003`** (requer pacote curto de correções nos bloqueadores listados abaixo e revalidação). Nenhuma edição em `app/`, `migrar_servicos_midia.py`, `.env`, banco real ou porta `8003` nesta rodada.
- **Setup do ambiente local no PC novo:**
  - `.venv` (Python `3.13.16`), `.venv\compat311` (Python `3.11.9`, 45/45 pacotes de `requirements.txt`), `.venv\playwright` (`playwright==1.65.3` + `chromium-1255`), Docker `postgres:15-alpine`.
  - Ajuste mínimo em `tests/run_postgresql_validation.py:1218-1225` (`+7/-1` linhas) para compatibilidade do guard de rede com `socket.socketpair` no Windows + Python `3.11.9` (mantendo `socket.__file__` e loopback estrito `127.0.0.1`/`::1`), validado com `tests/run_pos_auditoria_etapa2_postgresql.py` → **20/20 OK em `118,482s`** (PostgreSQL `15.20`, container descartável removido) e aprovado pelo Revisor.
  - Suítes SQLite descartáveis no setup (Python `3.13.16`): **41/41 OK** (`test_servicos_midia_repetir_ultimo`: 3/3; `test_meus_agendamentos_paginacao`: 1/1; `test_pos_auditoria_etapa1` + `etapa2`: 25/25; `test_frontend_integration`: 8/8; `test_promotions_alerts_preferencias_html`: 4/4) + `local_dev.py --check` OK + `node --check` 9/9 OK.
- **Evidências da validação do pacote `bfabd4e`:**
  - **PostgreSQL 15.20 descartável (`tests/run_redesign_cliente_postgresql.py`, novo, Python `3.11.9`):** **6/6 OK em `13,995s`** — migração aditiva `migrar_servicos_midia.py` em tabela legada preservando registros antigos com `NULL` + idempotência, `POST /servicos` com mídia/categoria e rejeição de `javascript:`/`data:`/`ftp:`/`>500`, *"Repetir último"* com/sem histórico pago, e paginação de 15 registros (`10/5/clamp/422`).
  - **Playwright/Chromium E2E (`375×812` e `1440×900`, script isolado fora do repo, rede externa bloqueada, WhatsApp simulado):** **`21,109s`**, **28/28 PASS**, **8 ACHADOS objetivos**, **0 FAIL**, **0 `page_errors`** em cada viewport (2 `console_errors` esperados dos testes intencionais de `409` Família e `403` sem CSRF).
- **Parecer do Revisor Independente — Bloqueadores para `8003`:**
  1. **[Alta — Contraste/Ilegibilidade]** `app/templates/cliente/base_cliente.html` não carrega `/static/css/area_cliente.css` e mantém `.glass-header` branco (`L20-24, L88`): deixa `confirmar_exclusao.html` (contexto cliente) com texto claro sobre cartão branco (`bg-white`), `agendar.html:76` (`h3 text-slate-900`) quase invisível no fundo escuro, e `cadastro.html`/`editar_agendamento.html` com `.card-modern` branco. Preservar tema claro de `confirmar_exclusao.html` no contexto admin (`base.html`).
  2. **[Média — HTML malformado]** `app/templates/cliente/base_cliente.html:86-115`: `{% endif %}` fecha antes de `</header>` (`</header>` órfão sem sessão).
  3. **[Média — Critérios de aceite em `app/templates/cliente/agendar.html`]** Alinhar badge/progresso `"Passo 1..3 de 4"` vs. 3 etapas reais (`#etapa-1..3`), normalizar busca sem acentos (`NFD`/remoção de diacríticos), mover foco em `irParaPasso()` e corrigir `campo_foco_erro='data_input'` oculto.
  4. **[Média — Operação segura]** Adicionar trava explícita de autorização CLI/preflight em `migrar_servicos_midia.py`.
- **Recomendados no mesmo pacote (Média):** hardening de `imagem_url`/`categoria` em `app/routers/cadastros.py:287-300` (`urlparse`, bloquear `..` em `/static/`, alinhar categorias às abas) e checagem de hora/término de hoje + exclusão de grupo Família em *"Repetir último"* (`app/routers/cliente_publico.py:237-261`).
- **Melhorias opcionais (Baixa):** trocar `alert()` nativo em `agendar.html:68,170` por aviso inline; remover `div` duplicado e ampliar `maxlength="11"` em `acesso.html:5-8,55`; harmonizar badges claros residuais em `meus_agendamentos.html:18,22,42`.
- **Arquivos no checkout local:** `M tests/run_postgresql_validation.py`, `?? tests/run_redesign_cliente_postgresql.py`, `M docs/COORDENACAO_AGENTES.md`. Nenhum commit, push ou deploy executado.


## Correções do Redesign da Área do Cliente e Aprovação Final — 07/12/2026

- **Estado:** **APROVADO** (revisão independente concluída; `0` achados E2E e `0` falhas em SQLite/PostgreSQL 15; instância Docker local nova ativa na porta `8010` com PostgreSQL 15 e dados fictícios, sem WhatsApp real).
- **Alterações aplicadas:**
  - **Frontend:** `app/templates/cliente/base_cliente.html` (inclusão de `/static/css/area_cliente.css`, `.glass-header` e footer no tema escuro, `{% endif %}` movido para depois de `</header>`), `app/static/css/area_cliente.css` (overrides escopados a `.cliente-documento`/`.cliente-area` com alto contraste em `confirmar_exclusao.html`, `cadastro.html` e `editar_agendamento.html`, preservando `base.html`), `app/templates/cliente/agendar.html` (fluxo alinhado a 3 passos, `Serviços` em `text-zinc-100`, busca normalizada sem acentos `NFD`, foco de teclado em `irParaPasso()`, `campo_foco_erro='titulo-etapa-1'`, aviso inline `#aviso-passo-agendar` no lugar de `alert()`), `app/templates/cliente/acesso.html` (`div` de fundo duplicado removido e `maxlength="20"` no telefone) e `app/templates/cliente/meus_agendamentos.html` (alertas e badge Família harmonizados ao tema escuro).
  - **Backend:** `app/routers/cadastros.py` (`_validar_categoria_servico()` normalizando case-insensitive contra `Cortes|Barba|Combos|Outros` e `_validar_imagem_url_servico()` com `urlparse`/`unquote` bloqueando `..`/`%2e%2e`/`\`/sem host/credenciais/esquemas inseguros), `app/routers/cliente_publico.py` (*"Repetir último"* verificando horário do dia em `America/Sao_Paulo` e excluindo agendamentos de grupo Família com savepoint `begin_nested()`), além de expansão dos testes em `tests/test_servicos_midia_repetir_ultimo.py` (5 casos) e `tests/run_redesign_cliente_postgresql.py` (7 casos).
  - **Compatibilidade Python `3.11.9` Windows em testes:** ajuste do guard `isolated_connect` em `tests/test_auth_access.py:23-35` idêntico ao de `tests/run_postgresql_validation.py:1218-1225` (`socket.__file__` + `socketpair`/`_fallback_socketpair` + loopback estrito `127.0.0.1`/`::1`).
- **Evidências pós-correção (`.venv\compat311`, Python `3.11.9`):**
  - SQLite descartável: **39/39 OK** (`test_servicos_midia_repetir_ultimo`: 5/5 em `4,260s`; `test_meus_agendamentos_paginacao`: 1/1 em `1,167s`; `test_frontend_integration`: 8/8 em `8,180s`; `test_pos_auditoria_etapa1+2`: 25/25 em `91,923s`).
  - PostgreSQL `15.20` descartável (`tests/run_redesign_cliente_postgresql.py`): **7/7 OK em `15,955s`** (container e dados descartáveis removidos).
  - Playwright/Chromium E2E (`375×812` e `1440×900`, `22,359s`): **39/39 PASS, `0` ACHADOS, `0` FAIL, `0` `page_errors`** em cada viewport (2 `console_errors` esperados de `409` Família e `403` sem CSRF); screenshots atualizadas conferidas diretamente pelo Revisor.
  - `git diff --check`: **OK** (exit 0).
- **Ambiente Docker local novo:** Compose isolado em `local_data/docker-local/compose.yaml` (fora do Git) expondo `0.0.0.0:8010->8000` com PostgreSQL 15 dedicado, dados fictícios e `EVOLUTION_API_URL=http://whatsapp.invalid` (sem envio real). Nenhum commit, push ou deploy externo executado.


## Acabamento Final, Suporte Evolution API v2 e Checkpoint Local — 08/12/2026

- **Estado:** **CONCLUÍDO E COMMITADO LOCALMENTE** na branch `preparacao/ambiente-seguro` (sem `git push` e sem deploy no Fly.io, conforme autorização do usuário).
- **Alterações adicionais desta rodada:**
  - **Evolution API v2 (`app/services/whatsapp_service.py` e `tests/test_whatsapp_transport.py`):** adicionado suporte configurável via `EVOLUTION_API_VERSION=v2` (padrão `v1` preservado para retrocompatibilidade integral dos testes e contratos existentes), cobrindo `enviar_mensagem_detalhada` (`sendText`) e `enviar_imagem_detalhada` (`sendMedia`). Validado em testes unitários (`10/10 OK`) e em envio real autorizado via container Docker `evoapicloud/evolution-api:v2.3.7` (`aceito_api`, HTTP `201`).
  - **Alinhamento visual de `app/templates/cliente/cadastro.html` e `app/templates/cliente/editar_agendamento.html`:** redesenhados no mesmo padrão escuro limpo de `acesso.html`/`agendar.html`, eliminando sobreposição de ícones sobre texto, sombra verde residual e classes claras herdadas, com atalho `"Alterar número"` em `cadastro.html` e preservação integral de IDs, `name`s, `data-*` e scripts (`horarios_edicao_cliente.js`).
  - **Segurança CLI em `migrar_servicos_midia.py`:** exigência explícita de `--verificar` (somente leitura) ou `--executar` no `main()` CLI (preservando `async def migrar()`), verificado sem argumentos (`exit 2`).
  - **Schemas Pydantic V2 (`app/schemas/cliente.py`, `barbeiro.py`, `servico.py`, `produto.py`, `agendamento.py`):** migrados de `class Config` para `model_config = ConfigDict(from_attributes=True)`, eliminando os avisos `PydanticDeprecatedSince20`.
  - **Preservação intencional de contratos:** mantidos `TemplateResponse(name, context)` (inspecionado posicionalmente via `call_args.args[1]` por 20+ suítes de teste) e `admin_service.date` (mockado por `test_customer_list.py`).
- **Verificações finais pós-edição (`.venv\compat311`, Python `3.11.9`):**
  - SQLite descartável: **71/71 OK** (`test_servicos_midia_repetir_ultimo`: 5/5 em `4,761s`; `test_meus_agendamentos_paginacao`: 1/1 em `1,330s`; lote `test_frontend_integration` + `test_customer_edit_availability` + `test_whatsapp_transport` + `test_customer_list`: 65/65 em `50,723s`; zero `PydanticDeprecatedSince20`).
  - PostgreSQL `15.20` descartável (`tests/run_redesign_cliente_postgresql.py`): **7/7 OK em `22,179s`** (container e dados descartáveis removidos).
  - Trava CLI de `migrar_servicos_midia.py`: `CLI_GUARD_RC=2` sem argumentos.
  - Docker local atualizado (`barbearia-local-app` + `barbearia-local-postgres` + `barbearia-local-evolution` v2.3.7 + `barbearia-local-tailscale` Funnel fixo): `/health` **HTTP 200**; fluxo ponta a ponta no celular validado pelo usuário.
  - `git diff --check`: **OK** (exit 0).
