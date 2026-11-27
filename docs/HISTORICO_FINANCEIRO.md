# Histórico financeiro - desenho da etapa 6

Estado em 23/11/2026: análise do código e reprodução isolada concluídas. Não foram criados models/migrações financeiros nem alterados pagamento, relatório, banco existente ou produção. A sequência solicitada pelo usuário autoriza avançar no plano, mas os arquivos de estrutura financeira e seus testes de DDL exigem autorização específica conforme AGENTS.md.

## Problema verificado

`confirmar_pagamento_e_baixar_estoque`, em app/services/agendamento_service.py, calcula totais Decimal, atualiza serviços/produtos/estoque, marca pago/is_confirmed e faz commit. Os totais retornados são floats para os consumidores existentes; não há registro persistido dos preços efetivamente utilizados. A rota HTML e a API de pagamento chamam esse mesmo serviço.

`app/routers/relatorios.py` soma Servico.preco e Produto.preco multiplicado pela quantidade associada, filtrando agendamentos pagos pela data do atendimento. O desempenho por barbeiro também consulta o catálogo atual e agrupa por barbeiro, mas o contexto final usa o nome como chave. As associações atuais guardam IDs de serviço e IDs/quantidades de produto, sem preços pagos. Imutabilidade do agendamento pago não impede mudança indireta da receita por edição/exclusão do catálogo.

Reprodução executada por ASGI com SQLite em memória, sem lifespan e com rede bloqueada: confirmar serviço fictício de 20,00 mais duas unidades de produto de 15,00 gera total 50,00; mudar somente esses preços para 80,00 e 25,00 faz o mesmo período mostrar 130,00. Estoque permanece 3 e o agendamento continua pago. O cenário de reprodução passou em 3,044s, comprovando a existência do defeito atual, não sua correção. O script foi executado em memória, sem acrescentar teste que normalize esse defeito como comportamento desejado.

`get_estatisticas_gerais`, em admin_service.py, também consulta preços atuais e não considera a quantidade de produtos, mas não foram encontrados chamadores ativos. `web_pages_old.py` não está registrado no main. Não ativar ou refatorar esses caminhos antigos por efeito incidental desta correção. Schemas REST e servicos[].preco continuam descrevendo o catálogo atual; não trocar seu significado silenciosamente por preço histórico.

## Decisão já recebida do usuário

Pagamentos antigos sem preços registrados permanecerão como estimativas identificadas, separadas dos valores registrados. Não inferir preço original a partir do catálogo atual, nem preencher snapshots retroativos como se fossem comprovantes. A estimativa continua dependente do catálogo disponível; mudanças/exclusões podem afetar somente essa parte não comprovada. A separação deve aparecer no Frontend antes de ativar a nova forma de relatório.

Para pagamentos novos, congelar os valores na confirmação. Não criar gateway de pagamento, descontos, estornos ou edição de produto como parte desta tarefa.

## Etapa 6.1 proposta: arquivos e estrutura somente em bancos descartáveis

Criar um model financeiro com metadata separada da Base atual e um rascunho explícito de migração. Não importar esse model em app.models.__init__, não ligá-lo ao create_all do main e não alterar o mapeamento de Cliente/Agendamento/Servico/Produto. Não ativar coleta automática ou alterar o pagamento/relatório nesta primeira etapa.

Estrutura proposta, com nomes definitivos a revisar no diff:

| Registro | Dados necessários |
| --- | --- |
| Pagamento registrado | UUID próprio, agendamento_id único, momento UTC da confirmação, data/hora do atendimento, ID/nome do barbeiro naquele momento, totais de serviços/produtos/geral em Numeric/Decimal. |
| Item registrado | Pagamento de origem, posição única dentro dele, tipo serviço/produto, ID original e nome do item, quantidade, preço unitário e subtotal. |

Não guardar telefone, nascimento, credenciais ou mensagens nesses registros. Não criar FKs/cascatas para o catálogo, cliente ou barbeiro: renomear/excluir esses cadastros não deve apagar os valores congelados. A referência ao agendamento pode usar FK RESTRICT e unicidade para impedir reutilização da origem, coerente com a proibição atual de excluir pagos. Validar isso nos dois bancos; SQLite só aplica FKs quando habilitadas, o que precisa ser conferido na ativação, sem mudar a configuração global nesta etapa. Não prometer proteção contra SQL administrativo arbitrário.

Valores monetários permanecem Decimal e com duas casas; floats somente nas fronteiras já existentes. Dimensionar totais para preço vezes quantidade sem truncamento e testar representação/arredondamento. Não inventar nova regra de desconto nem mudar silenciosamente o tratamento de valores do catálogo. Quantidades registradas correspondem às quantidades positivas efetivamente processadas; serviço tem quantidade um no fluxo atual.

A imutabilidade deve existir nos caminhos da aplicação: sem ações de atualização/exclusão do registro, com recusa de mutação ORM específica desses models e constraints de identidade/consistência. Isso não equivale a imunidade contra alterações por SQL bruto com privilégios administrativos. A criação permanece transacional; a soma dos itens precisa ser validada pelo serviço na integração posterior.

O rascunho recebe conexão e autorização explícitas, não descobre DATABASE_URL/.env nem inicia engine/servidor. Criação recusa estrutura já existente/diferente; rollback recusa tabelas com histórico. DDL de criação/reversão será testado somente em bancos novos e descartáveis, incluindo atomicidade e não alteração de tabelas atuais. Não rodar os scripts antigos para validar.

Arquivos previstos na etapa 6.1: novo app/models/pagamento_registrado.py, novo migrar_historico_financeiro.py, testes específicos e documentação. app/main.py, app/database.py, models atuais, routers, templates e .env continuam sem alteração por esta etapa. A nova metadata não será registrada automaticamente.

## Etapa 6.2 posterior: integração opcional e atômica

Após validar a estrutura, registrar o snapshot no mesmo commit da confirmação de pagamento/estoque, depois da validação de conflito/duração e dos preços/quantidades utilizados. Falha de gravação deve desfazer flags, itens e estoque. Manter o bloqueio de pagamento repetido e os códigos/retornos atuais. Snapshot não é uma chamada desacoplada após o commit.

Os produtos já são bloqueados em ordem fixa no pagamento; serviços são lidos sem lock de preço dedicado. Rever concorrência entre preço/remoção do catálogo e pagamento para que o valor registrado seja exatamente o usado no cálculo e retornado, com ordem de locks compatível com as correções anteriores. Não segurar transação durante WhatsApp. Preservar a assinatura/chamadas atuais por adoção opcional explícita enquanto bancos não migrados existirem; não consultar tabela ausente silenciosamente nem fazer fallback depois de erro real.

Relatório novo deve somar valores registrados e estimativas separadamente, sem dupla contagem. Preservar filtros inicio/fim/tipo pela data do atendimento e mostrar o momento de confirmação como informação distinta. Congelar também identidade/nome do barbeiro para não reescrever o histórico. Tratar nomes duplicados com identificação estável e coordenar apresentação/contexto com o Frontend antes de mudar o dicionário atual por nome. Definir campos adicionais de totais/contagens por origem sem alterar silenciosamente as chaves ou o significado dos contratos atuais.

Não reprocessar pagamentos antigos para criar snapshots. Um registro pago sem snapshot permanece legado, mesmo que o preço atual coincida por acaso com o valor que teria sido pago. Não zerar erros de consulta como se fossem receita zero no novo caminho.

## Testes previstos

- Nova metadata isolada, modelos atuais preservados, criação/reversão em SQLite/PostgreSQL descartáveis e recusa de rollback com histórico.
- Identidade única, itens/quantidades/preços/totais, duas casas, consistência, mutação ORM recusada e preservação após mudança de nome/preço/exclusão de catálogo.
- Integração posterior: pagamento completo, dois concorrentes, estoque insuficiente, conflito de duração, falha de registro antes do commit e rollback integral, duas compras concorrendo pelo estoque, ordem dos locks e resposta existente da API/HTML.
- Relatórios posteriores: períodos, datas de confirmação diferentes do atendimento, nomes de barbeiros duplicados, registros novos versus estimativas legadas, ausência de dupla contagem, tabela ainda não migrada e erro real sem falso zero.
- Nenhum WhatsApp, banco existente ou produção. Não apresentar testes de estrutura como correção do relatório já concluída.

## Ativação e reversão

Execução em banco local persistente ou produção exige autorização separada, backup verificado, compatibilidade do schema e plano de rollback com preservação dos registros. Depois de haver histórico financeiro, não remover tabelas/valores para reverter código. Sem integração/ativação, retirar somente os arquivos novos reverte a etapa 6.1. Futuras mudanças nos arquivos compartilhados precisam de reserva e coordenação; Frontend mantém seus templates.


## Implementação 6.1 - estrutura isolada - 25/11/2026

O usuário confirmou começar a etapa delimitada de arquivos e testes descartáveis. Foram criados app/models/pagamento_registrado.py, migrar_historico_financeiro.py e tests/test_financial_structure.py, com dois cenários no executor PostgreSQL. Esta atualização substitui o estado histórico de proposta de 23/11 apenas quanto à criação desses arquivos. Nenhum banco existente foi migrado; pagamento/relatório ativos continuam sem a integração financeira.

### Estrutura efetivamente preparada

BaseFinanceira é metadata separada, com pagamentos_registrados e pagamento_itens. Não foi acrescentada ao pacote __init__, main, database ou Base atual. Agendamento mantém todas as colunas/relações existentes. A criação normal de tabelas da aplicação não cria essas novas tabelas, mesmo após importar os models.

PagamentoRegistrado guarda UUID, referência única ao agendamento com FK RESTRICT, confirmação UTC, data/hora do atendimento, ID/nome do barbeiro e totais. PagamentoItem guarda UUID, posição única no pagamento, tipo, ID/nome originais, quantidade, preço unitário e subtotal. FK do item para pagamento também é RESTRICT. Nenhuma FK para catálogo/barbeiro/cliente; não são armazenados telefone, nascimento ou credenciais. A FK protege a referência, mas validar se a origem pode ser paga e impedir backfill legado serão responsabilidades da integração posterior, não da simples estrutura.

Valores são Decimal de duas casas com até vinte dígitos inteiros. ValorMonetario usa NUMERIC(22,2) no PostgreSQL e VARCHAR(24) decimal canônico no SQLite, preservando exatamente os centavos sem conversão para REAL/float. O teste guardou e recuperou 370370367037037036.73 sem perda. Float/bool, NaN/infinito, precisão além de centavos e overflow são recusados; zeros/trailing zeros são normalizados. Valores negativos não recebem nova proibição silenciosa; regras de negócio existentes precisam ser preservadas na integração.

**Consequência para a etapa 6.2:** no SQLite não usar SUM, comparação de faixa ou ordenação monetária implicitamente sobre o texto; carregar os Decimals e agregar com precisão, ou implementar estratégia exata equivalente. PostgreSQL pode usar a aritmética NUMERIC. Esta diferença não afeta os relatórios atuais, que não consultam a estrutura nova.

InstanteUTC exige datetime com fuso, normaliza em UTC na gravação e retorna UTC também no SQLite, que não preserva o offset no tipo nativo. Data/hora do atendimento são informações distintas da confirmação e serão usadas para preservar os filtros atuais.

Listeners específicos dos dois models validam preço x quantidade, quantidade de serviço igual a um e totais versus itens antes de INSERT ORM. Recusam UPDATE/DELETE ORM e inclusão posterior de itens pela coleção persistida. Constraints do banco cobrem identidade/posição únicas, tipo, quantidades e FKs. **Operações bulk/Core e SQL direto podem contornar listeners e somas; não há promessa de imutabilidade absoluta contra esses caminhos.** O serviço futuro precisa ser o único escritor e criar o conjunto na mesma transação do pagamento. Não há endpoints financeiros novos nesta entrega.

### Rascunho de criação e reversão

criar_estrutura_financeira/reverter_estrutura_financeira recebem AsyncConnection e autorizado=True estritamente booleano. Não descobrem URL/.env, não criam engine, não executam CLI/migração automaticamente e não fazem commit. Chamador controla a transação. Autorização inválida é recusada antes de SQL.

SQLite exige foreign_keys já habilitado na conexão fornecida; o rascunho recusa OFF sem mudar essa configuração. Usa BEGIN IMMEDIATE real e savepoint. PostgreSQL usa advisory lock transacional do rascunho e savepoint; a reversão também bloqueia as duas tabelas antes de contar/dropar. Criação recusa tabelas novas já existentes/incompletas e origem ausente/incompatível. Falha no segundo CREATE não deixa a primeira tabela mesmo quando o chamador captura a exceção; rollback externo também desfaz DDL.

Reversão confere colunas/tipos/nulabilidade, PK, unicidade, checks, FKs e índices. Trata separadamente os índices que o refletor PostgreSQL identifica como duplicados de constraints únicas. Recusa estrutura diferente ou qualquer registro, sem apagar histórico. Falha no segundo DROP desfaz o primeiro. Tabelas e registros anteriores são preservados. Sem histórico, só as duas tabelas novas são removidas.

A ativação em SQLite persistente dependerá de verificar FKs na conexão sem assumir o padrão atual da aplicação. O rascunho não foi aplicado ao banco local persistente nem a produção. As restrições de banco protegem apenas quando a estrutura for explicitamente instalada; não considerar esta preparação uma correção ativa dos relatórios.

### Verificação inicial

Vinte testes novos SQLite aprovados em Python 3.11.15/UTF-8 (50,331s), com ASGI/fixtures em memória, sem lifespan/servidor ou rede externa. Após ajustar a inspeção de índices duplicados do PostgreSQL, dois testes de reversão do mesmo conjunto foram repetidos e aprovados (3,785s); não contam como novos cenários.

Cobertura: metadata isolada, criação/reversão e rollback atômicos, autorização antes do SQL, FKs desabilitadas recusadas, estrutura desconhecida/incompleta, histórico preservado, identidade de origem, precisão e UTC, invariantes dos itens/totais, constraints, recusa de mutação ORM e append, proteção da origem, alterações/exclusões de catálogo sem reescrever snapshots e pagamento legado funcionando sem tabela financeira.

Comandos:

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_financial_structure.py -v
```

Para repetir os cenários PostgreSQL preparados, usar o executor existente com --somente test_financial_schema_migration_on_postgresql ou --somente test_financial_records_precision_and_unique_origin_on_postgresql. Resultados finais e eventual impedimento de infraestrutura serão registrados abaixo e na coordenação; não presumir aprovação a partir da existência dos testes.


### Resultado de infraestrutura e pendência PostgreSQL - 25/11/2026

Os dois cenários PostgreSQL foram preparados, mas não chegaram a executar: primeiro o Docker Desktop estava desligado; depois a preparação de containers atingiu timeout em inspect/pg_isready e na limpeza. O usuário autorizou reinício do Docker e também reiniciou manualmente. A tentativa sequencial posterior voltou a atingir timeout em inspect antes do teste. ps e logs do container também atingiram timeout. Não aumentar limites para declarar validação concluída nem tratar isso como falha de uma regra financeira já testada.

A compilação DDL PostgreSQL das duas tabelas e índices passou sem conexão. Isso não substitui execução no banco. **Status da etapa 6.1: arquivos e validação SQLite prontos; validação real PostgreSQL pendente por infraestrutura.** Não integrar/ativar o novo fluxo em banco persistente com essa pendência.

Os containers iniciais 43056bd92c62 e 190ce841269c foram confirmados ausentes após o reinício. A remoção do último container criado pelo executor não pôde ser confirmada, pois docker rm também atingiu timeout. ID completo, exclusivo desta execução: `90d8a0b94be6ed735b8d83f3c3870a8d0262975ee37142a3878bf0da81d459a4`. Ele foi criado pelo executor com postgres:15-alpine, marcador agenda.validation, porta em loopback e armazenamento tmpfs, antes de qualquer fixture financeira. Não remover containers de terceiros, executar prune/reset ou apagar volumes para concluir a limpeza.

Quando o Docker responder normalmente, confirmar/remover somente esse container próprio e executar um cenário de cada vez:

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B tests/run_postgresql_validation.py --somente test_financial_schema_migration_on_postgresql
.\.venv\compat311\Scripts\python.exe -X utf8 -B tests/run_postgresql_validation.py --somente test_financial_records_precision_and_unique_origin_on_postgresql
```

A suíte global e os testes de integração financeira ao pagamento não foram executados nesta etapa; o novo escritor e o relatório ainda não existem. Não houve alteração de banco persistente, .env, dependências, serviços/rotas ativos, templates, commit, push ou deploy. A reprodução inicial do defeito do relatório permanece válida até integração posterior. Os pagamentos antigos continuarão como estimativas separadas, conforme decisão do usuário.


### Validação PostgreSQL concluída - 25/11/2026

Esta atualização encerra o impedimento de infraestrutura descrito acima, preservando seu histórico. Na nova conferência, Docker 29.3.1 respondeu no contexto desktop-linux e endpoint local esperado. O container antigo 90d8a0b94be6ed735b8d83f3c3870a8d0262975ee37142a3878bf0da81d459a4 foi confirmado inexistente.

Os dois cenários foram executados individualmente em PostgreSQL 15.18/Python 3.11.15 e aprovados:

- test_financial_schema_migration_on_postgresql: 10,910s. Criação/reversão, recusa de criação duplicada, atomicidade após falha fictícia de DDL e respeito ao rollback externo, preservando os registros atuais da fixture.
- test_financial_records_precision_and_unique_origin_on_postgresql: 7,912s. Decimal de valor alto exato, instante UTC, recusa de alteração ORM, dois registros concorrentes para uma origem com somente um aceito e recusa de reversão com histórico. Registros de origem/estoque da fixture preservados.

Os executores confirmaram remoção dos respectivos containers e dados descartáveis. Houve apenas conexões ao PostgreSQL fictício em loopback, com HTTP externo/WhatsApp bloqueados. Nenhum banco persistente ou de produção foi acessado. Os comandos são os dois --somente registrados na seção anterior; não houve aumento de timeout ou mudança de isolamento para obter aprovação.

Status atualizado: **etapa 6.1 estrutural validada**, com os 20 cenários SQLite da execução anterior e dois cenários reais PostgreSQL agora aprovados. Não foi repetida a suíte global nem alterado código da aplicação nesta retomada. Este resultado valida a estrutura preparada, não ativa o registro no pagamento ou corrige por si só os relatórios atuais.

Próxima etapa 6.2: integrar opcionalmente o escritor financeiro na mesma transação do pagamento/estoque, testar os cenários de concorrência/rollback e só depois coordenar a consulta/apresentação dos valores registrados versus estimativas legadas. Aplicar migração em banco existente ou ativar produção permanece fora desta autorização.


## Integração 6.2 implementada e validada - 25/11/2026

Esta atualização substitui o estado de proposta da integração ao pagamento. O escritor opcional está implementado e validado em bancos descartáveis. Relatórios ainda não consultam o histórico novo; integração visual/consulta e ativação em banco persistente continuam pendentes. Nenhum preço antigo foi reconstruído.

### Comportamento e arquivos

- Novo `app/services/registro_financeiro_service.py`: `RegistroFinanceiro.preparar` relê preços, nomes, estoque e duração; `registrar` cria cabeçalho/itens e faz flush, sem commit próprio. O instante de confirmação é UTC; atendimento e identidade/nome do barbeiro são congelados separadamente.
- `confirmar_pagamento_e_baixar_estoque`, em `agendamento_service.py`, recebe argumento keyword-only `registro_financeiro=None`. Quando fornecido, prepara os valores antes das alterações e grava o histórico antes do mesmo commit das associações, flags e estoque. Falhas antes do commit e cancelamento da tarefa desfazem a transação. Pagamentos repetidos são recusados; origens antigas já pagas não recebem backfill.
- Os POSTs de pagamento em `agenda.py` e `api_agendamentos.py` passam o adaptador somente quando `request.app.state.registro_financeiro` está definido. `Request` é injeção interna, não parâmetro HTTP novo. URLs, métodos, formulários, schemas, retornos e papéis existentes foram preservados.
- Em PostgreSQL, serviços são lidos com FOR SHARE, permitindo leitores simultâneos e impedindo edição/remoção durante o cálculo; produtos antigos e selecionados são bloqueados com FOR UPDATE em ordem de ID antes de alterar associações. As duas exclusões de catálogo em `cadastros.py` obtêm o lock da linha primeiro, condicionalmente ao mesmo modo, e fazem rollback de exceções. Não houve mudança dos métodos GET existentes.
- O modo ausente conserva o caminho anterior e funciona sem as tabelas financeiras. No modo presente, tabela ausente/FKs SQLite desabilitadas são erros: rollback e mensagem genérica, sem fallback silencioso nem exposição de SQL. Serviços selecionados inexistentes passam a ser recusados nesse modo, antes de pagar; o caminho legado permanece com seu comportamento anterior.
- Serviços repetidos são cobrados uma vez; produtos com quantidade não positiva continuam ignorados. Pagamento zero e duração padrão de 30 minutos permanecem possíveis. Valores negativos não receberam regra nova. O snapshot usa os mesmos preços efetivamente cobrados e valida itens versus totais como Decimal.

### Resultados executados

Python 3.11.15/UTF-8. O lote final de regressão passou: **109 testes em 351,656s**, incluindo os 22 cenários novos de integração, estrutura financeira, autorização, imutabilidade de pagos, rollback, duração, produtos e concorrência dos caminhos anteriores. Os 22 testes também passaram na execução inicial; não somar essa repetição como cenários adicionais. O teste de cache da execução final mantém referências ORM reais e verifica atualização de preço/nome antes do cálculo.

Comando do lote final:

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -k FinancialPaymentTests -k FinancialStructureTests -k PaymentRollbackTests -k PaymentConcurrencyTests -k PaymentProductLockTests -k PaymentDurationConflictTests -k PaidBookingLockTests -k ManagementAccessTests -k AccessTests -q
```

Seis cenários executados individualmente em PostgreSQL 15.18 no Docker local, todos aprovados, sem aumento de timeout:

| Cenário do executor `tests/run_postgresql_validation.py --somente` | Tempo | Evidência principal |
| --- | --- | --- |
| `test_financial_payment_atomicity_on_postgresql` | 3,640s | Apenas um pagamento/baixa/histórico para duas confirmações concorrentes; falha após flush desfaz tudo. |
| `test_financial_payment_blocks_catalog_price_changes_on_postgresql` | 2,372s | Alteração de preço/duração espera o pagamento; histórico mantém os preços cobrados. |
| `test_financial_service_deletion_waits_for_payment_on_postgresql` | 6,053s | Exclusão do serviço espera o lock; histórico sobrevive à remoção do catálogo. |
| `test_financial_product_deletion_waits_for_payment_on_postgresql` | 3,357s | Exclusão do produto espera o lock; valores/itens registrados são preservados. |
| `test_financial_payments_different_barbers_share_catalog_on_postgresql` | 6,933s | Profissionais distintos podem confirmar usando o mesmo serviço sem serializar leitores do catálogo. |
| `test_financial_stock_contention_rolls_back_loser_on_postgresql` | 2,689s | Ordens inversas de produtos: uma compra aceita, outra recusada por estoque, com rollback de associações/flags e sem segundo histórico. |

As disputas que exigem espera verificam locks não concedidos em pg_locks. O cenário de serviços compartilhados exige a segunda confirmação concluir enquanto a primeira ainda está pausada. Cada execução usou container próprio, porta em loopback e tmpfs, com HTTP externo/WhatsApp bloqueados. Todos foram removidos; conferência final do marcador agenda.validation retornou zero containers. Não foi executada a suíte global PostgreSQL ou o servidor/lifespan. Avisos de depreciação Pydantic/TemplateResponse preexistentes não foram corrigidos nesta etapa.

### Limites, ativação futura e reversão

O adaptador continua ausente em main/local_dev: **nada foi ativado no uso normal ou em produção**. Não houve mudança de .env, dependências, models/migração, templates, banco existente, commit, push ou deploy. Para ativar depois: autorização separada, backup verificado, estrutura instalada, FKs SQLite conferidas e todos os processos/escritores de pagamento e catálogo alinhados com o mesmo modo. Não misturar chamadas financeiras diretas com exclusões legadas sem essa coordenação.

Uma falha depois do commit, por exemplo no refresh já existente, pode produzir resposta de erro com pagamento/histórico efetivamente salvos. O teste cobre esse caso: consultar o estado e repetir não duplica baixa nem registro. Não interpretar qualquer erro HTTP como prova de ausência de pagamento.

A proteção ORM não impede SQL administrativo/bulk, conforme limites da etapa 6.1. No SQLite, os valores novos continuam texto decimal exato; o relatório futuro deve agregar Decimal, sem SUM/REAL sobre essas colunas. Os relatórios atuais ainda dependem do catálogo e não foram corrigidos por esta entrega. A etapa seguinte deve separar valores registrados e estimativas legadas, sem dupla contagem, preservando filtros pela data de atendimento e coordenando o contexto com o Frontend.

Rollback de código deve retirar somente os trechos desta integração e o adaptador, preservando alterações anteriores de Backend/Frontend. Não usar reset/restore amplo. Depois de existir histórico, não remover tabelas nem registros para reverter código; eventual desativação futura precisa considerar que pagamentos posteriores sem adaptador voltarão a ser legados.


## Consulta 6.3 implementada - 25/11/2026

O Backend de GET /estatisticas agora usa app/services/relatorio_financeiro_service.py. Esta entrada substitui a pendência da consulta, mas não a da apresentação visual/ativação. Não houve mudança de models, migrações ou banco existente. A estrutura e os escritores permanecem opcionais e desativados em main/local_dev.

consultar_relatorio_financeiro recebe os períodos inclusivos selecionado/semana/mês. Se app.state.registro_financeiro não estiver definido (ou for None), não consulta tabelas opcionais e classifica pagamentos pagos como estimativas. Com o mesmo modo confiável dos escritores, lê cabeçalhos imutáveis, sua data do atendimento e identidade/nome congelados. Pagamentos pagos sem cabeçalho continuam estimados pelo catálogo atual. Data de confirmação não redefine período do atendimento. Não há preenchimento retroativo.

Uma única consulta classifica origem/cabeçalho para impedir dupla contagem entre registrado e estimado. As associações legadas são lidas em lotes de 500 IDs e preços/quantidades agregados como Decimal. Snapshots não passam por SUM, REAL ou float no contexto novo. Somatórios usam precisão decimal 50, inclusive quando o total do período ultrapassa o limite individual de um cabeçalho. A consulta carrega os pagamentos dos períodos em memória: volumes muito grandes exigirão futura estratégia de agregação/paginação exata; não há ensaio de carga nesta etapa.

Novo contexto financeiro, documentado em API_DOCUMENTATION.md: historico_habilitado, periodo/semana/mes com registrado/estimado (servicos, produtos, total, atendimentos), total/atendimentos combinados e barbeiros com ID/nome e origens de receita de serviços por semana/mês. Tudo monetário novo é Decimal. Produtos continuam fora do desempenho por barbeiro. Profissionais sem receita mantêm zero; homônimos não se sobrescrevem. O nome histórico permanece separado do nome atual caso alterado, identificado pela chave composta ID/nome.

A rota preserva filtros/permissões e chaves anteriores como totais combinados float para compatibilidade; o dicionário antigo por nome passa a somar homônimos. A apresentação precisa e discriminada deve usar o novo contexto Decimal. Nenhum template foi editado pelo Backend. Frontend deve mostrar valores registrados versus estimativas em todos os recortes antes de ativar o modo no ambiente em uso. Com modo ausente, todos os pagamentos ainda são estimativas; esta entrega não torna preços antigos imutáveis por si só.

Erro real, estrutura habilitada ausente ou cabeçalho com origem não paga/totais inconsistentes produzem 503 genérico, em vez de falso faturamento zero. A exceção alcança get_db para rollback da sessão; não há commit próprio na consulta, escrita de pagamentos/estoque ou envio de notificações/WhatsApp. Lista vazia legítima continua 200 com zeros.

19 testes novos SQLite/ASGI passaram em 119,109s em tests/test_financial_reports.py: mistura e ausência de dupla contagem; alterações/exclusões de catálogo; quantidade e vários serviços; exclusão de não pagos; datas congeladas e confirmação diferente; limites inclusivos e filtros; homônimos/nome alterado; precisão de centavos até soma de 100000000000000000000.00; somente SELECT/estado intacto; origem inconsistente; modo sem esquema; estrutura habilitada ausente e falha real com erro genérico; permissões. O modo legado renderizou a tela existente com todos os valores anteriores. Este resultado não inclui navegador nem PostgreSQL. Regressões e encaminhamento final serão registrados na coordenação ao concluir.

Ativação futura mantém os requisitos já registrados: autorização específica para banco existente, backup verificado, estrutura/FKs instaladas, todos os escritores/processos coordenados, apresentação integrada e validação do conjunto. Não desativar o leitor sem avaliar registros já existentes: no modo ausente a rota considera o catálogo como estimativa e não lê o histórico. Nenhuma ativação incidental nesta tarefa.

Rollback seletivo de código: retirar a integração de consulta/contexto do router e serviço/teste novos, preservando a autorização de admin/super_admin anterior e todas as alterações de outras frentes. Se o Frontend consumir financeiro, coordenar a reversão da apresentação. Não remover tabelas nem pagamentos para reverter código. Sem alteração de .env/credenciais, dependências, main/local_dev, Docker, produção, commit, push ou deploy.


### Encerramento da validação Backend 6.3 - 26/11/2026

Além dos 19 testes novos acima, passaram 39 regressões em 121,853s (FinancialPaymentTests, ManagementAccessTests e AccessTests). Contrato liberado para integração do Frontend; revisão independente pendente. Detalhes e comandos na entrega de 26/11/2026 em docs/COORDENACAO_AGENTES.md. Nenhuma ativação, migração ou alteração de banco existente; PostgreSQL e navegador não foram executados nesta etapa.
