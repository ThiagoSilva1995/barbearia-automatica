# Registro durável de WhatsApp: etapas 5.1 e 5.2

## Estado desta entrega

Base preparada e validável em bancos descartáveis; ainda não adotada pelos robôs ou rotas. O transporte atual mantém `enviar_mensagem_automatica(telefone, mensagem) -> bool`, payload, URL, normalização do telefone e timeout anteriores. Foi acrescentado `enviar_mensagem_detalhada`, que retorna resultado estruturado e registra somente estado, status HTTP e código genérico. Telefone, texto, corpo do provedor, URL e exceções brutas não são registrados por esse transporte.

Não importar o novo model para `app.models.__init__`, não registrar worker no lifespan e não aplicar a migração ao banco existente como parte desta etapa. O novo model utiliza metadata separada: `BaseEnviosWhatsApp`, sem acrescentar tabelas à `Base` atual. Mesmo após importar o model nos testes, o `create_all` da aplicação não recebe essa tabela. Nenhuma dependência foi acrescentada.

## Arquivos

- `app/models/envio_whatsapp.py`: tabela preparada e constraints.
- `app/services/resultado_whatsapp.py`: estados e resultado de transporte sem conteúdo sensível.
- `app/services/envio_whatsapp_service.py`: registro transacional, reserva atômica, recuperação e processamento de um evento.
- `migrar_envios_whatsapp.py`: rascunho de criação/reversão, sem conexão própria nem execução automática.
- `tests/test_whatsapp_outbox.py` e `tests/test_whatsapp_transport.py`: validações isoladas.
- `tests/run_postgresql_validation.py`: cenários reais de banco em container descartável, separadamente da descoberta comum.

## Estrutura preparada

A tabela `envios_whatsapp` tem UUID próprio, chave única de evento, UUID de origem, tipo, referência e destino lógico (cliente/barbearia). Também guarda destinatário e texto necessários ao envio, snapshots opcionais dos IDs de cliente/agendamento, estado, tentativas, timestamps UTC, token/prazo de reserva, status HTTP e erro genérico. Não armazena credenciais nem respostas brutas.

Não há FKs/cascatas para cliente ou agendamento: excluir uma origem não apagará, por associação de banco, o evento de cancelamento ou seu resultado. Isso não cancela automaticamente lembretes antigos: a adoção futura precisa invalidar os eventos pendentes de uma reserva alterada, cancelada ou paga.

A chave é SHA-256 de UUID persistente de origem + tipo + referência + destino lógico. IDs numéricos não definem a identidade, pois podem ser reutilizados. O produtor precisa persistir e reaproveitar o mesmo UUID para a mesma origem; uma origem recriada precisa de UUID novo. Esta etapa exige esse UUID na função, mas ainda não altera os cadastros para fornecê-lo. Não gerar UUID novo em cada ciclo de varredura. Exemplos de referência para a adoção: data/hora da reserva para lembrete; ano para aniversário. Os valores de anos/horários das funções atuais não foram migrados nem presumidos.

Registro repetido do mesmo evento devolve a linha existente. Conteúdo/destinatário/referências numéricas/expiração diferentes para a mesma chave são recusados, sem substituir silenciosamente a mensagem registrada. Alterações de agendamento precisarão de invalidação/geração coerentes, em tarefa própria.

## Transações e concorrência

`registrar_envio` não faz commit e deve integrar a mesma transação da operação que gerou o evento. Uma falha desfaz ambos. SQLite/PostgreSQL usam inserção com conflito tratado atomicamente pela chave única, sem abortar a transação no caso idempotente.

`reservar_proximo` faz UPDATE atômico com candidato limitado a um evento; PostgreSQL usa `FOR UPDATE SKIP LOCKED`, SQLite usa a serialização da escrita. Cada reserva recebe token e prazo de 120 segundos por padrão. O evento precisa estar disponível e ainda não expirado.

`processar_proximo` recebe explicitamente a fábrica de sessões e a função de transporte. Não há transporte real implícito nem agendamento automático. Ele:

1. Recupera reservas antigas, cancela eventos expirados e confirma uma reserva em transação curta.
2. Confirma o estado `enviando` e incrementa a tentativa em outra transação curta, antes de chamar o transporte.
3. Fecha a sessão antes do HTTP. Não mantém locks de agenda ou conexão durante a espera externa.
4. Registra o resultado usando o mesmo token e estado esperado.

Token vencido não pode iniciar o envio de uma reserva retomada nem sobrescrever resultado recuperado. Uma reserva abandonada antes da intenção de envio pode voltar a `pendente`. Um envio iniciado e abandonado vira `incerto`, sem retentativa automática. Se a API aceitar mas a gravação final falhar, o estado permanece `enviando` e depois será recuperado como `incerto`; não se repete cegamente a mensagem.

O retorno do processador é o ID trabalhado ou None, não uma confirmação de entrega. Não existe promessa de envio exatamente uma vez. Uma interrupção entre confirmar a intenção e efetivamente iniciar HTTP também pode resultar em evento incerto que exige revisão.

## Estados e retentativas

| Estado persistido | Significado |
| --- | --- |
| `pendente` | Disponível agora ou agendado para uma tentativa segura posterior. |
| `reservado` | Um worker reservou o evento, antes de declarar início do envio. |
| `enviando` | Intenção de HTTP confirmada; resultado ainda não persistido. |
| `aceito_api` | HTTP 200, 201 ou 202, mantendo o critério legado; não comprova entrega/leitura. |
| `rejeitado` | Rejeição HTTP conhecida ou falha anterior ao envio sem novas tentativas permitidas. |
| `incerto` | O provedor pode ter recebido a requisição; sem repetição automática. |
| `cancelado` | Evento expirou antes de iniciar envio. |

Somente ConnectError/ConnectTimeout/PoolTimeout originados na chamada POST são classificados como anteriores ao envio e permitem retentativa. Falhas de leitura, escrita, protocolo ou resultado desconhecido não permitem repetição cega. Falhas fora do POST são conservadoras; erro de encerramento do cliente não transforma resposta já aceita em falha segura para repetir.

HTTP 4xx é rejeitado sem retentativa automática nesta etapa, inclusive 429; 5xx e demais status fora do critério legado são incertos. Não foi presumido suporte de idempotência, webhook de entrega ou consulta de status no provedor. Todas essas respostas foram simuladas nos testes, sem consultar o serviço externo.

Retentativas seguras têm no máximo três chamadas, com espera de 60 segundos e depois 120 segundos. Não se agenda tentativa que ultrapasse a expiração do evento. Só códigos genéricos pré-definidos entram no resultado de transporte; texto de exceção nunca é persistido como erro pelo processador.

Datas recebidas pelo serviço precisam de fuso explícito e são convertidas para UTC. No SQLite, timestamps lidos sem tzinfo são tratados como UTC porque esse é o contrato exclusivo da nova tabela. A conversão de horários de negócio de America/Sao_Paulo continuará a cargo da integração futura.

## Migração e reversão

O rascunho não lê .env, não cria engine próprio, não recebe URL por CLI, não importa o model antes de autorização e não roda pelo terminal. Após a autorização, importar o model passa pelo pacote existente de models, que pode construir o objeto engine de app.database; a migração não usa nem abre essa conexão e trabalha somente com a AsyncConnection fornecida. Nos testes, a configuração herdada é substituída por valores fictícios antes desse import. As funções recebem uma AsyncConnection e exigem `autorizado=True`; essa flag não substitui autorização do usuário para o banco de destino. Nesta etapa estão autorizados somente bancos descartáveis.

Criação recusa tabela já existente. Reversão confere a estrutura, recusa tabela desconhecida e recusa tabela com envios: não apaga histórico como rollback automático. Rodar migração em banco local persistente ou produção exigirá backup, revisão de versão/estrutura, autorização e plano próprios. Não executar os scripts antigos de migração para validar esta entrega.

## Próxima etapa: adoção gradual

Antes de ligar o processamento real, ainda será necessário:

- Definir/persistir UUIDs de origem sem reutilização e a política de retenção dos dados pessoais.
- Integrar lembretes/aniversários ao registro único, preservando flags/horários/mensagens e definindo a transição dos booleanos legados sem inventar ano de envio.
- Incluir o envio de aniversário disparado ao abrir a agenda administrativa (`listar_agendamentos` / `enviar_parabens_aniversariantes`) na mesma regra. Mudar somente o robô não cobre todos os envios. Links/declarações manuais não comprovam envio real e precisam manter semântica explícita.
- Invalidar pendências em remarcação, pagamento e cancelamento; preservar mensagens de cancelamento e coordenar os commits próprios dos serviços. Definir a ordem/coalescência de eventos da mesma origem para que workers distintos não enviem mudanças fora de ordem. Chamadores legados ainda recebem False para resultado incerto e podem oferecer link manual; a adoção precisa tratar esse caso sem presumir que a mensagem não saiu.
- Adaptar o inicializador local para simular também o transporte detalhado, antes de ligar um worker nessa simulação.
- Planejar a ativação no lifespan com encerramento controlado e tratar resultados incertos sem criar reenvio manual incidental.
- Adotar depois criação, alteração, cancelamento e fila, em etapas separadas.

Enquanto esses itens não forem concluídos, os robôs/rotas atuais continuam com os riscos de duplicidade e perda já documentados. A base preparada e seus testes não equivalem à ativação ou correção integral do ponto 5. O Frontend não precisa alterar rotas, IDs ou formulários nesta etapa.


## Atualização 5.2: produtores integrados por opção explícita

Os itens anteriores de identidade e integração dos produtores estão agora preparados no código descrito abaixo. A ativação no main, nas sessões normais, nas rotas e no banco persistente continua pendente e não foi realizada. Os detalhes desta seção atualizam a lista histórica de pendências da etapa 5.1.

### Identidade sem quebrar os bancos ainda não migrados

O rascunho ganhou `criar_identidades_envios` e `reverter_identidades_envios`. Acrescenta somente `whatsapp_origem_uuid` nullable e índice único em `clientes` e `agendamentos`. Não altera o mapeamento ORM, nomes ou campos atuais; SELECT/INSERT normais não incluem a nova coluna. Isso foi validado inclusive executando o lembrete legado após retirar a coluna do banco descartável.

`app/services/origem_whatsapp_service.py` acessa a nova coluna por projeções Core exclusivas do modo durável. Atribuição é um UPDATE atômico: conserva UUID existente e só gera quando a coluna é NULL. Não há backfill automático de dados reais. Excluir/recriar um registro numérico gera outra identidade quando o novo fluxo o processar.

Em agendamentos, esse UUID identifica também a revisão do horário: uma alteração real de data/hora em sessão preparada limpa a identidade na mesma transação. A próxima coleta atribui uma nova. Assim, A→B→A pode receber um novo lembrete, mesmo havendo envio aceito da primeira revisão de A. Os eventos antigos conservam sua identidade como histórico.

Reversão exige as colunas/índices esperados, nenhum UUID atribuído e nenhum histórico de envio. Não zera identidades nem apaga mensagens para permitir rollback. SQLite usa BEGIN real para DDL; PostgreSQL bloqueia as tabelas de origem durante a mudança. Somente conexões descartáveis estão autorizadas nesta etapa.

### Sessões e transações

`AutomacaoWhatsAppDuravel.preparar_sessao(db)` instala um hook somente naquela sessão. Não há listener global ativado por import. O hook invalida lembretes/aniversários pendentes ou reservados em remarcação, pagamento, mudança de dados relevantes e exclusão. Não apaga históricos aceitos/incertos nem invalida eventos de cancelamento ou tipos de outros fluxos.

A invalidação usa coordenação da agenda e bloqueia a origem antes de atualizar o evento, na mesma ordem da validação de envio. Isso evita a inversão entre edição de cliente e confirmação da intenção de envio. Alterações de flags após aceitação não ativam essa invalidação. Rollback também desfaz a revisão/invalidação.

É obrigatório preparar todas as sessões que alteram origens quando o novo modo for ativado. O hook observa alterações ORM; SQL bruto/bulk não participa desse rastreamento. A validação final ainda recusa horário/destinatário inválido, mas não reconstrói o histórico de uma sequência A→B→A feita por SQL bruto. Revisar os chamadores antes de ativar, sem prometer rastreamento fora dos caminhos preparados.

### Produtores e processamento

As funções `verificar_e_enviar_lembretes_agendamento`, `verificar_e_enviar_aniversariantes` e `enviar_parabens_aniversariantes` aceitam somente um novo argumento keyword-only opcional: `envios_duraveis`. Sem ele, seguem o caminho legado. Com o adaptador, registram os eventos na transação do chamador, sem enviar HTTP e sem commit próprio. Os textos e janelas dos três lembretes são compartilhados com o caminho antigo pela função `selecionar_conteudo_lembrete`.

O adaptador coleta só hoje/amanhã e agendamentos não pagos, respeitando os flags atuais. Repete consultas sem duplicar o evento. Conteúdo/destinatário podem ser atualizados enquanto não houve tentativa, revogando a reserva antiga; um evento aceito/incerto nunca é repetido por simples mudança de texto. A referência do lembrete inclui a data/hora da revisão. Expira no fim da janela original: 24h (1380–1500 minutos restantes), 1h (50–70), 30min (20–40).

Usar `AutomacaoWhatsAppDuravel.processar` para estes eventos. Ele filtra exclusivamente os três tipos de lembrete e aniversário, valida origem/revisão, horário, pagamento, destinatário e flags antes de declarar a intenção e persiste os flags somente após aceitação da API, na transação do resultado. Eventos de outros fluxos não são consumidos por esse adaptador. Se a origem mudar depois da intenção e antes do retorno HTTP, o histórico do envio é mantido e o novo horário não recebe o flag da revisão antiga.

O HTTP continua fora das transações. Resultado incerto não marca flag nem é reenviado automaticamente. Receber False pelo wrapper legado ainda não permite concluir que a mensagem não saiu; não misturar esse caminho com o processador durável.

### Aniversário uma vez por ano

O usuário pediu explicitamente envio em todos os anos. A configuração prevista para a ativação é `pular_aniversario_legado=False`: um booleano antigo sem ano não é prova de envio no ano corrente. Foi informado na conversa que isso pode repetir um parabéns no primeiro ano caso ele já tenha sido enviado pelo sistema antigo. A migração não inventa data/ano de envio nem transforma esse booleano em comprovante.

Uma vez no novo fluxo, a chave contém a identidade do cliente e o ano em America/Sao_Paulo. Envio aceito num ano não bloqueia o próximo, mesmo com `parabens_enviado=True`. Repetir a coleta no mesmo ano não cria outro evento. O construtor exige escolher a política antes de usar aniversário; None impede esse uso sem configuração explícita. Não foi ativada a alternativa de suprimir o primeiro aniversário.

Robô e serviço de aniversário usado pela agenda podem compartilhar o mesmo adaptador e o mesmo evento anual. O novo modo usa a mensagem personalizada da configuração quando disponível. Os produtores novos respeitam a janela de automação de 08:05 até antes das 23:00; o atraso inicial conserva a antiga faixa ocupada pelo reset 08:00–08:04. Não existe o reset diário no novo caminho. A aplicação dessa janela também ao serviço da agenda precisa integrar a revisão da ativação, pois o caminho legado da página pode disparar em outros horários.

### Requisitos antes de ativar

1. Não ativar somente o robô. O GET da agenda ainda chama o serviço sem adaptador, filtra pelo booleano antigo e pode enviar pelo caminho legado. A ligação efetiva da rota permanece pendente; o serviço compartilhado já aceita a integração opcional.
2. Coordenar com o Frontend a exibição de estados pendente/reservado/enviando/incerto e o bloqueio de ações manuais que possam duplicar mensagens. O template atual oferece Enviar sem distinguir esses estados. No retorno do helper, `enviado_auto` conserva o valor legado para aceitação pela API; não significa entrega.
3. Integrar as rotas de declaração/envio manual ao evento anual. O teste do booleano manual antes da intenção já impede um envio automático naquele cenário, mas não elimina uma disputa depois da intenção HTTP. Não gerar link manual como fallback de resultado incerto.
4. Preparar todas as sessões dos escritores, definir retenção dos dados pessoais conservando as chaves necessárias à deduplicação, adaptar o inicializador local para o transporte detalhado simulado e revisar logs do futuro loop.
5. Aplicar a migração somente em nova simulação ou banco explicitamente autorizado, após backup/revisão apropriados. Ativação em produção segue separada. Não usar create_all da aplicação como migração das colunas.

Esta etapa não modifica main, get_db, local_dev, rotas, models, templates, JavaScript, .env ou dependências. Não cria nova tarefa automática. O Backend entregue está disponível para integração controlada, sem declarar a correção de produção concluída.


### Verificação da etapa 5.2

23 testes novos de integração aprovados; após ajustar a ordem dos locks, foram repetidos e passaram em 55,449s. Também passaram 52 regressões direcionadas em 101,166s: infraestrutura de envios, transporte, lembretes legados, cancelamento, fila e inicializador isolado. São 75 cenários Python distintos, executados em baterias separadas, não uma repetição da suíte global completa.

Três cenários PostgreSQL 15.18 aprovados na revisão final: edição de cliente versus intenção de envio, com espera real observada em pg_locks (4,053s); produtores concorrentes/UUID/revisão A→B→A (8,204s); aniversário uma vez em cada ano, incluindo flag legado verdadeiro (8,750s). Os containers foram removidos pelo próprio executor. Python 3.11.15, modo UTF-8, sem HTTP real/lifespan de produção.

Comandos da nova integração: `.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_whatsapp_producers.py -v`; os três cenários novos de `tests/run_postgresql_validation.py` são executados com `--somente`, usando o mesmo interpretador. Os comandos completos/resultados e arquivos liberados constam na coordenação.


## Atualização 5.3: simulação descartável e ações manuais

A ligação opcional da agenda e das rotas manuais foi implementada. Esta seção atualiza as pendências históricas da etapa 5.2: a integração agora funciona no novo inicializador descartável, mas não foi ativada no main nem em banco persistente.

`app/routers/agenda.py` consulta `request.app.state.envios_duraveis`. Sem esse atributo, mantém o caminho legado. Com o adaptador, a agenda consulta o histórico anual, inclui aniversariantes mesmo com o booleano antigo marcado e passa `envios_duraveis_ativo` ao template. O helper compartilhado de aniversário delega a `listar_aniversarios_painel`. Cada item conserva `cliente`, `status` e `mensagem`, acrescentando `estado_envio`, `pode_enviar_manual`, `pode_marcar_manual` e `motivo_bloqueio`.

### Coordenação das ações manuais

`registrar_acao_manual` bloqueia a mesma origem que a validação de intenção do worker. Na transação do chamador, cancela o evento pendente/reservado antes de gerar o link e revoga sua reserva. Eventos rejeitados/cancelados sem início manual também admitem ação. Eventos enviando, aceitos pela API ou incertos bloqueiam as duas ações. Não existe reenvio incidental para resultado incerto.

O início manual fica como evento cancelado com código `manual_iniciado`; a declaração usa `manual_declarado`. Iniciar novamente é bloqueado, mas marcar depois do início e repetir a declaração são permitidos sem novo link. A flag antiga é preservada para compatibilidade; o histórico anual determina a decisão no novo modo. A ação manual não comprova entrega. Aceitação automática conserva o alias `status=enviado_auto`, também sem significar entrega.

As rotas existentes e seus métodos GET foram preservados. Recusa de domínio produz redirecionamento 303 para `/agendamentos?erro=...`, com mensagem genérica e rollback. Mudança para POST/CSRF continua sendo tarefa separada, sujeita à autorização de contrato; os bloqueios desta etapa não eliminam esse risco.

### Worker e ambiente local

`app/services/worker_whatsapp_service.py` recebe fábrica de sessões, adaptador e transporte explicitamente. Coleta em transação, processa até 25 candidatos por ciclo por padrão e verifica se existe trabalho elegível após invalidar um candidato. O loop espera 60 segundos, admite sinal de parada e propaga cancelamento. Falhas do ciclo têm log genérico; cancelamento após intenção deixa resultado que será recuperado como incerto, sem reenvio automático.

`local_automacoes.py` cria exclusivamente um SQLite temporário novo, prepara a estrutura adicional e todas as sessões dessa fábrica dentro do processo de simulação. Restaura a classe da fábrica e remove o adaptador ao encerrar. Usa o isolamento do `local_dev.py`, transporte detalhado falso e dados fictícios. O argumento opcional `port` de `create_local_app` mantém 8000 por padrão; a nova simulação usa 8001. O cookie próprio e a chave efêmera evitam sobrescrever a sessão do ambiente 8000. O comando `--check` exercita ASGI e ciclos explícitos, sem servidor HTTP. O comando sem argumentos deixa o servidor disponível para execução manual; ele não foi iniciado durante esta entrega.

O diagnóstico `/_simulacao/automacoes` é autenticado e registrado somente pelo inicializador novo. Exibe identificadores, tipo, referência, estado, tentativas e códigos técnicos, sem telefone/conteúdo. O banco e os registros simulados são descartados ao encerrar. Instruções em `DESENVOLVIMENTO_LOCAL.md`.

### Validação e limites

Na etapa 5.3 passaram 60 testes Python direcionados em 107,501s e um teste adicional de telefone inválido em 6,708s: 61 cenários distintos, incluindo 21 novos, sem repetir a suíte global completa. Também passou o cenário PostgreSQL 15.18 de concorrência entre ações manuais e intenção do worker (3,198s), com espera real confirmada em pg_locks e remoção do container descartável. O `--check` foi aprovado novamente após isolar o cookie, em 23/11/2026; verificou os três perfis e a preservação do cookie antigo. Não houve WhatsApp real nem migração em banco existente.

Ainda falta o Frontend consumir estados/permissões e mostrar recusas antes de esconder os cartões. Nenhum template/JavaScript foi alterado pelo Backend nesta etapa. Não houve inspeção visual em navegador. Retenção de dados pessoais, adoção por criação/alteração/cancelamento/fila, preparação de todos os escritores reais e ativação no lifespan/banco persistente permanecem pendentes. A infraestrutura opcional e a simulação não significam correção já ativa em produção.
