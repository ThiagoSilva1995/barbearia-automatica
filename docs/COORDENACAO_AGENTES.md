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
