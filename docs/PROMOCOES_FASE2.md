# Promoções — contrato Backend da Fase 2

Entrega local, opt-in, somente ambientes descartáveis. Não registrar router nem objeto em main/local_dev, não aplicar migração persistente e não publicar. Caixa/financeiro/relatórios ficam para a Fase3. Resultados e liberação ao Frontend serão registrados na coordenação após validar esta implementação.

## Montagem e modo desativado

As fixtures instanciam `PromocoesAgendamento(chave_ficticia_propria)` em `app.state.promocoes` e montam `app.routers.promocoes_consulta.router`. A chave de assinatura deve ser exclusiva do ambiente isolado, não copiada de credenciais reais. A estrutura opcional da Fase1 só é criada no banco descartável.

Sem esse objeto, os hooks retornam sem carregar models opcionais ou consultar tabelas de promoções. Os POSTs/PUTs mantêm os fluxos anteriores e os templates públicos recebem `exibir_promocoes_cliente=False`. Com objeto, o contexto é verdadeiro e disponibiliza o parcial preparado pelo Frontend; este sinal não faz sozinho a ponte HTTP, o aceite ou a cobrança. Não é uma flag de .env e não ativa nada na aplicação em uso. Router opcional montado sem objeto responde404.

## Mapa de criação, remarcação e aceite

| Caminho | Gravação e integração | Como obter aceite |
| --- | --- | --- |
| POST /cliente/agendar/confirmar | criar_agendamento: snapshot antes do commit próprio do serviço | Cliente consulta com sessão verificada, vê o total e confirma os campos de aceite no POST existente. |
| POST /marcar-horario | Mesmo serviço, preservando ignorar_regras_horario=True | Operador autenticado consulta o preço para o cliente selecionado, confirma termos apresentados e envia os campos. |
| POST /api/agendamentos/ | Mesmo serviço, mesmas validações e201 de sucesso | Consumidor administrativo consulta, apresenta os termos e envia token/aceite nos headers. |
| POST /cliente/editar/{id} | Escrita local do router, snapshot antes do mesmo commit | Cliente dono consulta o destino com agendamento_id; mudança material exige novo aceite. |
| POST /editar-agendamento/{id} | Escrita local do router, mesma transação e exceção administrativa de expediente | Operador consulta o destino e confirma os termos no POST. |
| PUT /api/agendamentos/{id} | Escrita local do router, snapshot antes do commit | Consumidor consulta o destino completo com agendamento_id e envia headers no PUT parcial. |
| atualizar_agendamento, serviço Python | Parâmetro opcional cotacao, mesma transação | Chamador explícito deve construir o aceite a partir de contexto autenticado/cotação apresentada; ausência mantém serviço legado. |
| POST /fila-espera/confirmar/{fila_id}/aceitar | Ambos os ramos (principal/fallback) preparam a cotação e gravam o snapshot antes do commit da hora | Cliente consulta por fila_id; servidor deriva a reserva/destino. Mostrar valor e obter aceite explícito, sem deduzir aceite monetário de um botão antigo da fila. |
| FilaInteligenteService._processar_aceite | Atualiza status/cascata; não muda a reserva | Não calcula preço nem presume aceite. A confirmação da reserva é feita pelo router acima. |

A fila conserva sua arquitetura anterior: reserva/garantia são atômicas entre si; processamento da cascata ocorre depois em outra sessão. Uma falha posterior de cascata pode manter o horário já salvo, como antes. Não afirmar que a Fase2 tornou esses dois commits uma transação única. Recusa/expiração sem remarcação não cria snapshot. Testes simulam cascata/WhatsApp.

## Consulta autenticada

`GET /cliente/promocoes-aplicaveis`: exige require_cliente_api, sessão cliente_autenticado e cliente_id inteiro positivo. O cliente é obtido da sessão, nunca da query. Posse de agendamento e oferta é verificada; não encontrado e de outro cliente respondem404.

`GET /api/agendamentos/promocoes/cotacao`: exige sessão administrativa válida (admin, super_admin ou recepcao, como operação de agenda). A gestão de regras permanece restrita a admin/super_admin; consultar/reservar não concede gestão. Falta de sessão responde401.

Query normal:

- `data`: YYYY-MM-DD, obrigatória para seleção válida.
- `barbeiro`: ID positivo até2147483647, obrigatório para seleção válida.
- `servico`: repetido, IDs positivos dos serviços; ordem e repetições são normalizadas. De1 a16 distintos.
- `hora`: opcional. Ausência produz estimativa sem token; data/hora locais de America/Sao_Paulo, sem timezone. Resposta normaliza hora com segundos.
- `cliente`: obrigatório somente no endpoint administrativo, ID positivo.
- `agendamento_id`: opcional; indicar sempre ao cotar uma remarcação. Origem/contexto/revisão vigente vinculados ao token. No administrativo, cliente continua indicando o destinatário, inclusive troca material de cliente.
- `fila_id`: somente endpoint cliente. Deriva seleção completa e reserva do cliente a partir da oferta; demais campos de seleção não substituem o contexto da oferta. Retorna agendamento_id, fila_id e seleção derivada para a interface.

Todos os resultados de sucesso usam Cache-Control:no-store. Fazer fetch same-origin com credentials same-origin; preservar cookies da sessão, que vinculam a cotação à navegação. O endpoint não reserva slot nem envia mensagens. Usa mutex transacional do módulo para ler um conjunto consistente; SQLite adquire reserva de escrita com UPDATE sem alteração de valores, PostgreSQL mutex/locks de catálogo. Não há INSERT de cotação, snapshot ou reserva no GET.

Resposta ilustrativa (IDs fictícios; token opaco omitido):

```json
{
  "moeda": "BRL",
  "estimativa": false,
  "selecao": {"cliente": 1, "barbeiro": 1, "data": "2030-01-02", "hora": "10:00:00", "servico": [1]},
  "agendamento_id": null,
  "fila_id": null,
  "garantia_preservada": false,
  "cotacao_id": "UUID-da-cotacao",
  "cotacao_token": "token-opaco-assinado",
  "expira_em": "2030-01-01T12:10:00+00:00",
  "bruto": "80.00", "desconto": "40.00", "liquido": "40.00",
  "itens": [{"tipo":"SERVICO","id":1,"nome":"Corte","quantidade":1,"preco_unitario":"80.00","bruto":"80.00","desconto":"40.00","liquido":"40.00"}],
  "aplicacoes": [{"id":1,"chave":"UUID-da-regra","versao":1,"titulo":"Oferta","tipo_alvo":"SERVICO","origem":"VIGENTE","itens":[["SERVICO",1]],"bruto":"80.00","desconto":"40.00","liquido":"40.00"}]
}
```

Dinheiro é sempre string decimal com ponto e duas casas, nunca float. Frontend pode converter para centavos inteiros para apresentação, sem recalcular regras nem enviar valores como autoridade. Aplicações de COMBO têm os itens cobertos e título; não reconstruir combo somando descontos incompatíveis. Sem oferta, aplicacoes=[]/desconto=0.00 e total normal. Estimativa tem cotacao_token/cotacao_id/expira_em=null e não permite aceite; hora escolhida exige nova consulta. Preço confirmado depende do sucesso da reserva, não da prévia.

## Aceite e revalidação

Formulários público/admin/fila: acrescentar `promocoes_cotacao=<cotacao_token>` e `promocoes_aceite=1` somente depois do aceite explícito dos termos exibidos. Conservar nomes data/barbeiro/servico/hora/cliente, actions, métodos e seletores atuais. No formulário administrativo de criação, hora_manual continua tendo precedência; a consulta precisa usar esse horário efetivo.

API POST/PUT: headers `X-Promocoes-Cotacao:<cotacao_token>` e `X-Promocoes-Aceite:1`. Não foram acrescentados campos nos schemas Pydantic nem alteradas respostas de sucesso. O token é opaco; não usar cotacao_id como token. Não armazená-lo em URL/log/persistência do navegador nem expor cookie/segredo. O UUID do snapshot é a identificação da cotação aceita, permitindo conferir reserva e termos gravados.

Assinatura com validade de600 segundos, vinculada ao ator, nonce da sessão, seleção, cliente, origem/revisão vigente, contexto da oferta de fila, catálogo (preço/duração/nome) e regras ativas de serviços/combos lidas pelo motor. Recalcular no servidor no POST/PUT sob locks. Valor enviado pelo navegador não é lido como preço. Alterar seleção, preço, duração ou regras pode exigir novo aceite mesmo quando o líquido coincidir. Regras de produtos não fazem parte da garantia na reserva; serão calculadas na Fase3 pela data/hora do atendimento.

Seleção material: data/hora/profissional/serviços ou destinatário diferentes da origem. Atualização equivalente da seleção (IDs normalizados) preserva a revisão vigente, inclusive após pausar/excluir regra ou alterar preço do catálogo; nome/telefone do cliente não reprecificam. No legado sem snapshot, alteração não material não inventa garantia retroativa. Mudança material sempre faz nova cotação e nova revisão; não mantém oferta antiga fora do contexto original. Um token apresentado é validado mesmo numa atualização equivalente; sem mudança/sem token, conserva o estado sem exigir aceite artificial. Fila sempre valida aceite da oferta, inclusive fallback de mesmo horário.

A assinatura representa os termos e a versão lógica dos dados lidos, não uma reserva do catálogo. Catálogos legados não têm UUID próprio de identidade; uma exclusão/recriação com mesmo ID e todos os mesmos termos é indistinguível pelo fingerprint e semanticamente tem o mesmo preço/duração/nome. Não instalar esse módulo em banco persistente antes de concluir as guardas de exclusão de catálogo e revisão final. Promoções têm UUID estável e versão, e sua substituição é distinguida.

## Respostas e integração Frontend

Quando falta aceite, token está alterado/vencido/de outra sessão ou os termos mudaram, nenhuma reserva/snapshot/notificação é gravada e responde409 JSON, inclusive nos POSTs HTML, com Cache-Control:no-store:

```json
{"codigo":"cotacao_desatualizada","mensagem":"Confira o preço atualizado e confirme novamente.","cotacao":{"moeda":"BRL","estimativa":false,"cotacao_token":"novo-token","bruto":"80.00","desconto":"0.00","liquido":"80.00"}}
```

O objeto cotacao é a resposta completa da consulta, com seleção/itens/aplicações/ID/validade. Invalidar aceite anterior, apresentar o novo total e pedir nova ação explícita. Não repetir o POST automaticamente. O formulário de remarcação e o estado anterior da reserva permanecem intactos. Troca de seleção durante a consulta deve invalidar cotação/aceite e descartar respostas fora de ordem. Tratar bfcache/retorno de navegação como necessidade de reconferência.

Erros de consulta:422 entrada inválida,401 sessão,404 recurso/posse ou módulo desativado,409 oferta da fila expirada/respondida,503 indisponibilidade genérica sem SQL. Erros de disponibilidade/pago/horário/estoque seguem seus contratos anteriores; nem todo409 é cotacao_desatualizada. Nos POSTs de página, erros legados podem continuar retornando303 com aviso. Sucesso continua303 nos formulários,201 na criação API e200 no PUT. A interface deve distinguir JSON409 de redirecionamento de sucesso/erro legado. Não habilitar promessa real de desconto antes da Fase3.

Frontend é responsável por conectar seu módulo de apresentação a estes endpoints e campos e validar o POST real. Os templates públicos recebem exibir_promocoes_cliente; os templates administrativos/fila ainda precisam da ponte visual usando os campos existentes. Em fixtures, montar a consulta e o objeto explicitamente; não alterar main/local_dev para testar. Conferir todas as telas necessárias, e registrar cobertura/limites sem considerar API testada como UI pronta.

## Transação e concorrência

Ordem: mutex de Promoções antes da coordenação da agenda, reserva/profissional e catálogo. CRUD de promoção compartilha o mutex. PostgreSQL protege preços/identidades do catálogo por FOR SHARE até commit; alterações concorrentes são reavaliadas após espera. SQLite reserva escrita antes das leituras decisivas. A busca de disponibilidade e a regra administrativa continuam nos caminhos originais.

O escritor não faz commit. Na criação, flush da reserva para obter ID, insert do snapshot e commit do serviço. Nas remarcações, revisão antiga torna-se vigente=False, nova revisão entra e commit do router/serviço confirma o conjunto. Falha de snapshot desfaz reserva, associações e inativação anterior. Há índice único de revisão vigente e de número por agendamento. Notificações/cascata só são chamadas depois da reserva garantida; não fazem parte desse commit. Os testes usam mocks.

Proteção de alteração monetária não substitui autenticação/posse nem autorização de pagamento. Não modifica serviço de caixa, estoque ou registro financeiro. Não iniciar robôs como teste. Antes de uso persistente: concluir guardas de exclusão, integração financeira Fase3, revisão independente e autorização de migração/ativação.

## Testes e reversão

Executar apenas as fixtures SQLite descartáveis e executores Docker locais descritos na coordenação. Testes cobrem criação por três canais, remarcações por três routers/serviço, fila principal/fallback, token/aceite/expiração/sessão, mudança de catálogo/regras, garantia40, rollback de criação/remarcação/fila, concorrência e modo desativado. Evidências reais e reexecuções são registradas por acréscimo, separadas da Fase1.

Rollback local: ausência do objeto e do router opcionais mantém modo anterior; os arquivos de código podem ser revistos pelo diff próprio sem desfazer trabalho do Frontend. Não apagar snapshots de bancos existentes. A migração opcional continua somente em bancos descartáveis e recusa downgrade com dados. Nenhum stage, commit, push ou deploy nesta fase.


## Candidatas da cotação — correção do parecer de 28/11/2026

O cálculo e o fingerprint recebem somente regras ativas de serviço/combo com alvo completo na seleção e elegibilidade satisfeita para data, dia, hora e profissional. A elegibilidade é a mesma função do motor, sem duplicar regras de negócio. Ordem por ID preservada. Ofertas concorrentes elegíveis são mantidas mesmo quando não ganham o cálculo; nenhuma lista é truncada.

Mais de128 regras alheias não bloqueiam uma seleção com poucas/nenhuma candidata, e editar uma dessas regras sem torná-la aplicável não invalida seu aceite. Ao tornar uma oferta aplicável, removê-la do contexto ou editar uma candidata, o conjunto/fingerprint é reavaliado; exigir novo aceite quando houver divergência, mesmo se o líquido coincidir. Mais de128 candidatas efetivas continua sendo erro explícito de complexidade, não cálculo aproximado.

O recorte é aplicado após carregar/validar as regras persistidas: não é paginação/truncamento SQL e não elimina validações do domínio. Não muda campos, rotas, token, valores decimais, locks, garantias existentes ou modo desativado.


## Ponte administrativa e da fila — alinhamento de 28/11/2026

Frontend confirmou na coordenação a reserva de `marcar_horario.html`, `agendamentos/editar_agendamento.html`, `fila_espera/confirmar.html`, do resumo compartilhado e do JS. Backend fornece `exibir_promocoes_admin` nos dois GETs administrativos e `exibir_promocoes_fila` na confirmação válida da fila. Ambos são falsos sem o objeto explícito app.state.promocoes; não ativar main/local_dev.

| Tela | Consulta de mesma origem | Envio após aceite explícito |
| --- | --- | --- |
| Marcar horário administrativo | GET /api/agendamentos/promocoes/cotacao com cliente, barbeiro, data, servico repetido e hora efetiva; hora_manual preenchida prevalece sobre hora | POST /marcar-horario, preservando FormData, retorno e campos existentes, mais promocoes_cotacao=cotacao_token e promocoes_aceite=1 |
| Editar agendamento administrativo | Mesmo GET, com agendamento_id e seleção completa de destino, incluindo o cliente selecionado | POST /editar-agendamento/{id} com campos legados e aceite de mudança material. Seleção equivalente preserva a garantia sem campos de aceite |
| Confirmar horário da fila | GET /cliente/promocoes-aplicaveis?fila_id={id}; sessão do cliente, reserva/seleção derivadas pelo servidor | POST /fila-espera/confirmar/{id}/aceitar com os dois campos. Recusar conserva seu POST independente, sem depender de cotação |

Nos três, 409 com codigo=cotacao_desatualizada traz o objeto cotacao completo, inclusive novo token, seleção, valores, ID e validade. Preservar os campos da tela, atualizar a exibição, remover aceite antigo e exigir novo clique; receber nova cotação não significa aceitá-la. Não reenviar automaticamente. Outros409 podem ser de disponibilidade/oferta expirada, e303 também pode redirecionar para erro legado: seguir Location e não inferir sucesso pelo status isolado. Em mudança de seleção, cliente ou hora efetiva, invalidar aceite e descartar respostas antigas. Fila usa a seleção/ID de reserva retornados pelo servidor para a oferta atual, sem deduzi-los de campos inexistentes.

Validação Backend de apoio usa rotas/formulários HTTP reais via ASGI, sem executar JS. Em cada um dos três POSTs, uma promoção pausada após cotar provoca409 e conserva integralmente a reserva e revisão anterior; reenviar sem aceite explícito continua409. Falha injetada no INSERT de snapshot desfaz a reserva e a inativação da revisão antiga. Só o novo aceite seguido de gravação bem-sucedida confirma reserva e snapshot juntos. O teste da criação também verifica precedência de hora_manual sobre o select. GETs das três telas foram renderizados nos modos ligado/desligado, com confirmação das flags no contexto. Resultados e comandos estão na coordenação.

Esses testes não substituem a conferência do adaptador JS, do navegador e da acessibilidade: a integração visual dos três caminhos pertence à entrega Frontend, seguida de revisão independente. Preservar a ponte pública já aprovada. Não há mudança de regra/rota/método, schema, banco em uso, caixa ou relatórios.


## Retorno opt-in dos POSTs via fetch — destino-v1 — 28/11/2026

Contrato alinhado com Frontend e liberado após validação Backend. Para POSTs de criação/edição pública e administrativa e resposta da fila, quando o módulo está explicitamente montado, enviar header `X-Promocoes-Resposta: destino-v1`. O header é de transporte; não substitui sessão, posse, cotação ou promocoes_aceite. Sem o header exato ou sem objeto de Promoções, os303 legados permanecem intactos.

Os redirecionamentos303 produzidos por esses POSTs tornam-se HTTP200 application/json, sem Location:

```json
{"codigo":"navegar","destino":"/agendamentos?msg=sucesso&data=2030-01-02&barbeiro=1"}
```

Cache-Control:no-store e Vary:Cookie,X-Promocoes-Resposta. O destino é copiado do Location que o fluxo existente produziria (mesma codificação/query), validado contra caminhos internos de Agenda, formulários, área do cliente/login e confirmação da fila. Não pode ser URL externa, protocol-relative, esquema especial, caminho desconhecido ou conter controles/backslash. Falha dessa validação retorna503 genérico sem Location. O servidor não aceita um destino enviado pelo formulário. Filtros data/barbeiro em sucesso e retorno_data/retorno_barbeiro em erro continuam sendo definidos pelo helper legado.

`codigo=navegar` não significa sucesso do negócio. Erros legados também devolvem o destino de erro, com a mensagem/query existente. Campo `destino` nunca é inferido de resposta.url. O409 de cotacao_desatualizada permanece igual (codigo/mensagem/cotacao completa), sem destino e sem navegação, aguardando novo aceite. Outros errosHTTP conservam tratamento próprio.

Frontend: fetch POST de mesma origem com esse header e `redirect:'error'`. No200, verificar Content-Type/estrutura/codigo e destino de caminho interno/origem atual, então executar location.assign uma única vez. Não seguir303 via fetch, usar resposta.redirected como fallback, reenviar automaticamente ou converter um200 inesperado em sucesso. Se aparecer redirecionamento por incompatibilidade/modo desligado, falhar sem visitar o destino nem repetir POST; orientar conferência do resultado/recarregamento. Preservar FormData, todos os campos/ações/retornos e a recusa independente da fila.

Sessão expirada em POST de Agenda é barrada pela dependência antes da gravação: no opt-in somente,401 genérico/no-store sem Location. Sem opt-in, mantém303 /login. Frontend trata reautenticação sem repetir POST. Cliente/fila com sessão expirada recebem200 navegar com destino /cliente no opt-in, conforme o redirecionamento antigo; no legado continuam303. APIs REST e GETs não adotam esse novo envelope.

Cobertura de apoio ASGI, SQLite e PostgreSQL descartáveis: sucesso/erro de criação/edição administrativa e cliente, fila, filtros, opt-in estrito/desativado,401,409 e destinos não permitidos. follow_redirects=True no cliente de teste não executa GET em resposta opt-in; GET explícito posterior é contado uma vez. Na Agenda com aniversariante fictício, uma rotina simulada chama um envio AsyncMock: antes de navegar são0 GET/0 envios, após navegar1 GET/1 envio. Em erro de formulário,1 GET de formulário/0 envios. Não se alterou a rotina de aniversários nem sua flag; este contrato elimina a carga automática extra dos POSTs via fetch. Navegador e transporte simulado real da rotina são conferência Frontend separada, não executados pelos testes Python de apoio.

Módulo permanece local/inativo na aplicação em uso. Sem migração persistente, banco existente, WhatsApp real, stage/commit/push/deploy. Resultados e comandos na coordenação.


## Confirmação pública em um clique — decisão de29/11/2026

O Backend existente suporta que o clique final em Agendar/Salvar remarcação represente o aceite da cotação exibida para a seleção atual. Não há endpoint separado obrigatório para aceitar preços. O ajuste da interação é do Frontend e fica restrito às telas públicas; a imagem ativa da8003 aguarda revisão e autorização para atualização.

Contrato preservado: GET autenticado `/cliente/promocoes-aplicaveis`, com os mesmos campos de seleção. Resposta completa não estimada contém `cotacao_token`, `cotacao_id`, `expira_em`, preços exatos e seleção. No clique final, enviar no POST HTML existente `promocoes_cotacao=<token mostrado>` e `promocoes_aceite=1`, além dos campos atuais. Não enviar aceite ao carregar a página ou concluir uma consulta; é a confirmação final do usuário que o autoriza. Sem seleção completa/hora, token, resposta válida ou enquanto houver carregamento/erro/resposta atrasada, não confirmar. Mudou seleção, invalidar a cotação local anterior.

O servidor continua responsável pelo melhor preço elegível e pela confirmação dos termos: assinatura/TTL600s, ator/nonce de sessão, seleção/origem, catálogo e regras elegíveis são revalidados sob lock. A quantidade de botões na interface não altera essa proteção. Valores enviados pelo navegador não substituem o cálculo Decimal do servidor.

Se os termos mudarem, o POST continua devolvendo409/no-store com `codigo=cotacao_desatualizada`, `mensagem` e `cotacao` completa. Mostrar os termos atualizados e aguardar outro clique no MESMO botão final; não reenviar automaticamente e não marcar um aceite anterior como consentimento para o novo preço. Esse novo clique envia o novo token e `promocoes_aceite=1`. Reserva/snapshot anteriores ficam preservados no409. Uma mudança pode exigir reconfirmação mesmo com o mesmo líquido, pois bruto/regra/origem também fazem parte dos termos.

Criação e remarcação material mantêm snapshot do líquido aceito na mesma transação da reserva/revisão. Falha de gravação reverte o conjunto antes de mensagens de sucesso/avisos. Edição equivalente continua preservando a garantia existente sem reprecificar ou exigir aceite adicional, conforme a exceção atual. Contratos de administração, fila, caixa, APIs e modo desligado não mudam nesta decisão.

O transporte `destino-v1` permanece: POST fetch com redirect:error pode receber200/navegar/destino interno, sem GET automático;409 fica na tela e exige outra confirmação explícita.303 legado,401 e controles de sessão permanecem. A validação de navegador, escopo das duas telas públicas, foco/Enter e comportamento da interface têm evidência própria do Frontend; testes ASGI do Backend não simulam cliques físicos.
