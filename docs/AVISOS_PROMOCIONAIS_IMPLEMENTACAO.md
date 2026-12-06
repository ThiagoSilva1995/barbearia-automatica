# Avisos promocionais — implementação local opcional

29/11/2026, branch preparacao/ambiente-seguro. Documento distingue endpoints reais locais da proposta anterior. Nenhum componente é montado em main/entrada8003, nenhum schema existente foi migrado e nenhum transporte real é aceito como expedição habilitada. Contrato só disponível em aplicação explicitamente montada com `montar_ofertas(app, adaptador)` e schema autorizado em banco descartável.

## Etapa1 — liberada para integração descartável do Frontend

Implementação: `app/models/ofertas_whatsapp.py` (10 tabelas em BaseOfertas separada), `migrar_avisos_promocionais.py` sem CLI/env/engine/commit, `ofertas_whatsapp_service.py`, `ofertas_whatsapp_politica.py` e router `ofertas_whatsapp.py`. Não há alteração de Cliente/model/login/agenda/pagamento. Rascunho exige autorização explícita na conexão e FKs, recusa esquema existente/parcial e conserva legado de Promoções sem disparo. Reversão recusa dados/evidências não vazios.

Construtor exige chaves separadas para índices versionados, OTP, assinatura e Fernet (nenhuma lida de .env). Telefones/destinos são cifrados, índices são HMAC versionados e tokens de descadastro persistem só por hash. Retirar chave antiga antes de reindexar é recusado se destinos ficarem sem índice conhecido. Não inserir credenciais em templates/documentação.

`AvisosPromocionais` funciona com simulacao=False por padrão; `expedicao_real_habilitada` é sempreFalse. Código OTP e ofertas só podem usar injeção explícita em simulacao=True. Nenhum envio/loop é importado da Evolution. Rotas ausentes sem montagem; os GETs não criam preferências nem destinatários no banco.

| Endpoint real opcional | Contrato |
| --- | --- |
| GET `/cliente/preferencias/ofertas` | Cliente autenticado. Accept JSON/default retorna estado, telefone_mascarado, texto_aceite, texto_versao, verificacao_disponivel e csrf_token; Accept text/html retorna página mínima. Cabeçalhos no-store/no-referrer. |
| POST `/cliente/preferencias/ofertas/verificar-posse` | Mesmo cliente, csrf_token, ofertas_aceite=1, ofertas_texto_versao=1. Usa telefone persistido.202 com desafio_id/expira_em/reenvio_em; nenhum código no DTO.400 sem aceite;429/Retry-After após limites;503 sem transporte de simulação ou falha de confirmação. |
| POST `/cliente/preferencias/ofertas/confirmar-posse` | csrf_token/desafio_id/codigo.200 ativo/idempotente na mesma geração;400 para código inválido/expirado/sessão divergente;409 desafio invalidado/bloqueado/revogado. Erros/tentativas são confirmados no banco, sem rollback desses contadores. |
| POST `/cliente/preferencias/ofertas` | csrf_token/acao=revogar. Revoga destino e aliases, invalida desafios e cancela pendente/reservado;303 para preferências. Não afeta mensagens transacionais. |
| GET `/ofertas/descadastro/{token}` | Sem login; página genérica igual para token válido/inválido; CSRF e nenhum acesso ao banco. Não revoga por scanner/link preview. |
| POST na mesma URL | Token opaco e CSRF da página. Revoga se aplicável; resposta genérica200 também para repetição/token inválido. Não revela cliente/telefone. Link antigo continua válido depois de reinscrição. |

Novo campo de sessão ofertas_csrf_token separado dos tokens de reserva/painel; nonce de sessão vincula o desafio. Código6 dígitos/5min/5erros;60s entre pedidos,3/h destino/titular e6/h origem obtida do socket, sem confiar em cabeçalhos de proxy. Sem nova manifestação e nova posse, não há reinscrição. Alterar telefone retira imediatamente a elegibilidade na consulta/revalidação; revogação/cancelamento persistido das preferências antigas ocorre ao aderir com o novo telefone e no ciclo posterior. Integração de invalidação nos escritores externos de cadastro ainda deve ser avaliada, sem alterar esses escritores incidentalmente.

GET/POST públicos usam página mínima independente do template base, sem scripts/recursos externos e com CSP estrita. Middleware opcional redige caminho/token no scope externo do access logger, preservando a cópia interna para roteamento. Isso não valida logs do proxy, HTTPS ou infraestrutura: expedição real permanece bloqueada. Frontend pode criar a interação completa de OTP usando os DTOs; a página mínima não é o redesenho final da área do cliente.

Validação etapa1:11 SQLite/54.534s e11 PostgreSQL/49.148s, OK. SQLite inicial11/54.097s OK. PostgreSQL inicial11/32.479s com11 erros no setup (reflexão IN convertida em ANY/ARRAY pelo PostgreSQL); corrigida a forma equivalente dos CHECKs para OR, sem remover validação. Reexecuções finais acima aprovadas. Container PostgreSQL novo/tmpfs removido; tudo com transporte simulado. Não houve validação HTTPS pública.


## Etapa2 — painel e primeira ativação liberados localmente

`CentralAvisos` estende o adaptador da etapa1. Somente a montagem explícita desse adaptador em app.state.promocoes_avisos liga a ponte em admin_promocoes; ausente ou adaptador apenas da etapa1 preserva os POSTs/303 existentes sem consultas de marketing. Nenhuma alteração de template administrativo foi necessária: o contexto já aceito pelo Frontend é preenchido pelo router real.

POST salvar/alternar elegível inicialmente retorna200 com alerta_previa e mesmos campos originais (em alternar: chave,versao,ativa). POST confirmar reenvia campos + alerta_acao=confirmar/alerta_token/alerta_confirmacao=1/CSRF. Token600s ligado a sessão/operador, ação/identidade, nonce da criação, campos, catálogo, público/evidência e política. Token e preço de reserva continuam independentes.409 previa_desatualizada ou previa_expirada sempre devolve contexto renovado e campos preservados, sem salvar ou reenviar automaticamente; confirmação malformada/ator errado403.

Novos campos da prévia: total_elegiveis e total_programados distintos; aviso_expiracao; politica_versao; expira_em UTC; janela_envio; limite_publico. O campo motivo também contém esses totais e a advertência, portanto a parcial atual já os mostra: “N destinos elegíveis; M avisos programados. Avisos pendentes podem expirar antes do envio.” Programados são intenções duráveis, não entrega nem previsão de que todos caberão no prazo. Com emissão desligada ou motivo impeditivo, M=0 mantendo N integral e botão Ativar sem aviso. Não truncar público acima1000.

Promoção/campanha/audiência congelada são confirmadas na mesma transação, sem HTTP. Mutex marketing -> mutex CRUD -> revalidação com locks de catálogo/público até commit. Duplo clique concorrente usa recibo de operação único e não cria outra promoção. Prazo mostrado fica congelado entre prévia/aceite (até24h, nunca renovado por confirmar de novo); token vencido exige nova prévia. Rascunho criado pela ponte fica marcado aguardando_primeira_ativacao, podendo anunciar quando ativado pela primeira vez. Registro preexistente/desconhecido é consumido conservadoramente sem disparo. Pausa/alteração material/exclusão cancelam pendentes/reservados, não reenviam na reativação e não afetam snapshots de preço/financeiro.

Sucesso303 ao painel; sessão guarda só UUID do resultado, que o painel carrega do banco em alerta_resultado. Mostra planejados/pendentes/aceitos_api/falhas/incertos/cancelados sem PII. Consulta JSON de status e materializador pertencem à etapa3.

Validação final etapa2:10 SQLite em54.849s e10 PostgreSQL em52.656s, OK. Houve rodada SQLite inicial21 em106.448s OK (incluiu11 casos importados da etapa1; descoberta corrigida para separar as etapas); após acrescentar locks, erro de parênteses provocou10 erros de importação em8.417s SQLite/9.375s PostgreSQL. Corrigido e conferido por AST antes das rodadas finais aprovadas. Nenhum banco em uso ou transporte real.


## Etapa3 — fila e status reais liberados em ambiente descartável

`ExpedidorOfertas` é um consumidor explícito: não registra loop no lifespan, não lê env e não importa Evolution. A fila promocional usa `ofertas_destinatarios` própria, separada da fila genérica de lembretes/aniversários; assim não depende de instalar o rascunho antigo de UUID/envios e não altera suas rotinas. Reutiliza a classificação `ResultadoEnvioWhatsApp` (aceito_api/rejeitado/nao_enviado/incerto), com dedup UNIQUE(campanha,destino), geração de consentimento e recibo de ativação.

A estrutura final possui **11 tabelas opcionais**, incluindo `ofertas_evidencias`, acrescentada no fechamento para não sobrescrever o histórico da adesão/posse/revogação na reinscrição. Snapshot desse histórico é cifrado; somente a prova vigente tem retenção aberta, as substituídas/revogadas são retidas por24meses. Os10 modelos/tabelas citados no checkpoint da etapa1 correspondem à versão anterior desse checkpoint, não ao schema final.

`materializar(limite=100)` retoma intenções ainda sem payload, revalida oferta/catálogo/profissional/titular/telefone/preferência/geração e congela **uma única vez** a mensagem individual com link de descadastro. Payload de telefone+texto é cifrado. Reexecutar não troca link, não duplica token e não recria conteúdo removido. Campos do público e preço garantido de agendamentos não são alterados.

`executar_ciclo_simulado(limite=25)` é o único caminho de expedição entregue: exige simulacao=True e transporte injetado. `expedicao_real_habilitada` continua sempreFalse. Sem isso, retorna expedicao_desligada sem HTTP, mesmo havendo intenções. Não há endpoint para disparar campanha nem chamada automática desse método. Tempo de espera pode ser injetado pelo teste para avançar relógio fictício; o código de aplicação não usa credenciais reais.

Lease global120s e renovação antes de cada tentativa, timeout de transporte15s, um envio por vez; mutex marketing -> mutex CRUD -> locks de leitura do catálogo/cliente/consentimento e marcação de enviando na transação. Contador persistido de inícios limita100/h móvel; espaçamento de2s e máximo25 por ciclo de60s. Cada lote de materialização limita100. Recusa limites inválidos, sem truncar destinatários silenciosamente. A validade da campanha/horário é reavaliada antes de iniciar, sem prorrogação por retry ou pausa.

Pausa/revogação que vence antes da marcação cancela pendentes/reservados. Se enviando foi confirmado antes, o cancelamento conclui sem aguardar HTTP; aquela tentativa pode chegar. Resultado incerto e worker interrompido após marcar enviando ficam incertos sem repetição automática. Somente falha comprovadamente anterior ao envio pode tentar novamente (até3,60s/120s, próxima janela e validade). Rejeição não repete;401/403 do transporte pausa o controle de marketing. Falhas posteriores ao commit não desfazem a promoção.

`manter()` é manutenção explícita sem envio: recupera interrupções, cancela expirados/origem alterada, remove payload terminal após30dias sem apagar dedup/estado, apaga hash OTP após24h da expiração e desafios/contadores com mais de7dias. Remove cópias cifradas de evidência vencidas em24meses e texto/dados da preferência revogada após esse prazo; mantém supressão mínima e hashes dos links de descadastro. Não há rotina de backup/limpeza automática instalada em banco em uso. Configuração/rotação de chave de dados e política de backup ainda exigem revisão operacional antes de expedição real.

### Contrato JSON de status para o Frontend

GET `/admin/promocoes/avisos/{campanha_id}/status`, somente admin/super_admin, no-store/no-referrer.401 sem sessão administrativa,403 para recepção/outros,404 UUID/resultado desconhecido,503 falha genérica. Endpoint somente leitura. Não devolve telefone, nomes de clientes, corpo de mensagem, lista de destinatários nem erro bruto do transporte.

```json
{
  "campanha_id": "uuid",
  "estado": "em_fila",
  "codigo_motivo": null,
  "titulo": "Resultado dos avisos promocionais",
  "detalhe": "1 destinos elegíveis; 1 avisos programados. Pendentes podem expirar antes do envio.",
  "total_elegiveis": 1,
  "total_programados": 1,
  "quantidades": {
    "pendentes": 1, "reservados": 0, "enviando": 0,
    "aceitos_api": 0, "rejeitados": 0, "incertos": 0, "cancelados": 0,
    "planejados": 1
  },
  "status_url": "/admin/promocoes/avisos/uuid/status",
  "expira_em": "instante UTC ISO8601"
}
```

Estados agregados: sem_aviso/em_fila/concluida/concluida_com_ocorrencias. Planejados é a soma dos estados individuais, inclusive intenções não materializadas como pendentes; total_programados é o plano congelado, total_elegiveis é o público da confirmação. Cancelamentos/expirações não reduzem retroativamente o total programado. Aceito_api não significa entregue/lido. Frontend pode consultar status_url somente enquanto visível/com trabalho; nenhum polling foi adicionado pelo Backend. A parcial atual já mostra separação de contagens e advertência pelo campo motivo; há campos dedicados para layout adicional.

### Revisão integrada final e limites

O conflito de versão de rascunho editado por outro operador agora reapresenta409 com nova prévia e versão atual no formulário; não sobrescreve silenciosamente a edição e exige novo clique. UUID divergente continua sendo conflito de identidade; não tratar registro substituído como o original. O caso de1001 elegíveis simulado confirma contagem integral e0 programados, sem truncamento. Teste completo de combo usa serviços, percentual Decimal, dias/datas/faixa/profissional reais do catálogo descartável e conclui pelo transporte simulado, sem mensagem real.

Checkpoint etapa3, antes dos complementos de histórico/versão:16 SQLite/102.837s e16 PostgreSQL/106.574s, OK. Conjunto final integrado (incluindo histórico e versão): **41 SQLite/273.094s e41 PostgreSQL/264.877s, OK**. Complemento de combo, sem nova alteração de código de aplicação: **1 SQLite/12.989s e1 PostgreSQL/11.459s, OK**. Portanto42 cenários próprios foram validados em cada banco, em duas chamadas finais, não uma única rodada42. Regressão existente `test_promotions_admin.py`: **21 testes/86.274s, OK**. Nenhuma falha nas rodadas finais; erros intermediários e correções estão nas entradas de checkpoint da coordenação.

Comandos finais:

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p 'test_promotions_alerts_*.py' -q
.\.venv\compat311\Scripts\python.exe -X utf8 -B tests/run_promotions_alerts_integration_postgresql.py --etapa todas
.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_promotions_alerts_worker.py -k combo_real -q
.\.venv\compat311\Scripts\python.exe -X utf8 -B tests/run_promotions_alerts_integration_postgresql.py --etapa 3 --somente test_combo_real_com_restricoes_ate_transporte_simulado
.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_promotions_admin.py -q
```

O primeiro comando foi executado antes de acrescentar o caso de combo ao arquivo de testes (41); o combo foi então executado separadamente. Hoje a seleção desse padrão encontra42 casos. Não declarar que uma nova bateria completa42 foi executada. PostgreSQL15.18 em containers novos/tmpfs/loopback, um schema por caso, transporte externo bloqueado; remoção dos containers confirmada pelos runners. Não foi executada a suíte Python completa de todo o repositório.

### Próxima revisão e liberação externa

Frontend pode integrar os três contratos contra aplicação ASGI descartável com montagem explícita; as fixtures reais estão em `tests/test_promotions_alerts_integration.py`, `activation.py` e `worker.py` (com prefixo test_promotions_alerts_). Não há endpoint instalado na8003. Não é autorização para ligar serviços em uso ou para enviar código real de posse.

Antes de instalação persistente/expedição real: revisão independente da implementação, validação integrada do Frontend com os endpoints reais, validação pública HTTPS do descadastro e ausência de tokens nos logs de proxy/aplicação/erros/analytics, revisão de chaves/backup/restauração e invalidação transacional de cadastro por escritores externos. O worker/consulta atual sempre impede enviar após telefone/cliente alterado ou excluído e a manutenção cancela remanescentes; não foram adicionados hooks aos escritores antigos de clientes como efeito incidental. Não prometer cancelamento síncrono nesses escritores antes dessa integração.

A origem HTTPS .example usada em testes é fictícia e **não** valida o descadastro público. Transporte real permanece indisponível por construção, fora de main/lifespan/env.8003/PostgreSQL/Evolution/robôs existentes preservados; nenhuma migração persistente, stage, commit, push ou deploy.

## Base integral de clientes, contrato da prévia e adesão de clientes antigos

### Regra da base integral (sem segmentação)

`AvisosPromocionais.calcular_publico(db, *, bloquear=False)` lê **toda a tabela `Cliente`** (ordenada por `Cliente.id`), sem qualquer filtro ou segmentação por profissional, serviço, combo, produto, histórico de agendamentos ou flags de aniversário. `publico(db, *, bloquear=False)` preserva integralmente o contrato anterior, retornando apenas a lista `destinatarios`.

A consulta nunca cria consentimento, titular, destino ou índice, nem altera ou exclui cadastros. Para suportar bases grandes sem exceder limites de parâmetros do SQLite, as buscas de `IndiceDestinoOferta`, `DestinoOferta` e `PreferenciaOferta` são executadas em lotes de 400 itens, sem truncar a base.

### Precedência exata das exclusões e conta fechada

Cada telefone de `Cliente` é normalizado por `telefone_canonico` (`app/services/ofertas_whatsapp_politica.py`, formato canônico `55` + DDD + 8/9 dígitos). As exclusões são **mutuamente exclusivas**, aplicadas na ordem determinística abaixo:

1. **Telefone inválido (`exclusoes.telefone_invalido` / `base_clientes.cadastros_telefone_invalido`)** — nível de cadastro (`Cliente`). Se `telefone_canonico(c.telefone)` for `None` (ausente, vazio, espaços, caracteres inválidos ou fora do padrão aceito), o cadastro é excluído aqui e não entra em deduplicação nem em classificação de destino.
2. **Duplicidade de telefone canônico (`exclusoes.duplicidade` / `base_clientes.cadastros_duplicados`)** — nível de cadastro (`Cliente`). Dentre os cadastros com telefone válido, agrupa-se por telefone canônico; cada número único produz exatamente 1 destino candidato (`telefones_unicos_validos`) e os `N - 1` cadastros excedentes daquele mesmo número entram em `duplicidade`, independentemente do estado final do número único.
3. **Descadastro / supressão (`exclusoes.descadastro` / `base_clientes.destinos_descadastrados`)** — nível de destino canônico único. Se `DestinoOferta.suprimido` for verdadeiro para aquele telefone canônico, o número é bloqueado por descadastro. A supressão vence qualquer autorização ou novo cadastro duplicado com o mesmo número.
4. **Sem autorização / posse ativa (`exclusoes.sem_autorizacao` / `base_clientes.destinos_sem_autorizacao`)** — nível de destino canônico único não suprimido. Se nenhum `Cliente.id` atualmente vinculado àquele telefone canônico possuir `PreferenciaOferta` com `estado == 'ativo'` e `verificado_em IS NOT NULL` para o mesmo `destino_id`, o número fica excluído aqui. Inclui clientes antigos sem opt-in, adesões `pendente_verificacao` (código ainda não confirmado) e clientes que alteraram o telefone.
5. **Elegíveis (`total_elegiveis` / `base_clientes.destinos_elegiveis`)** — destinos canônicos únicos não suprimidos com pelo menos um titular atualmente no número e com consentimento ativo + posse verificada. Quando mais de um cadastro ativo compartilha o mesmo telefone canônico, seleciona-se deterministicamente a preferência de menor `PreferenciaOferta.id`, garantindo **no máximo 1 envio por número canônico** (reforçado por `UNIQUE(campanha_id, destino_id)`).

**Relação matemática garantida (sempre fechada, sem dupla contagem):**

- `total_clientes_cadastrados == total_elegiveis + exclusoes.telefone_invalido + exclusoes.duplicidade + exclusoes.descadastro + exclusoes.sem_autorizacao`
- Decomposição equivalente via `base_clientes`:
  - `total_clientes == cadastros_telefone_invalido + cadastros_telefone_valido`
  - `cadastros_telefone_valido == telefones_unicos_validos + cadastros_duplicados`
  - `telefones_unicos_validos == destinos_elegiveis + destinos_descadastrados + destinos_sem_autorizacao`

**Casos sobrepostos — comportamento garantido:**

| Cenário na tabela `Cliente` | `telefone_invalido` | `duplicidade` | `descadastro` | `sem_autorizacao` | `total_elegiveis` |
| --- | :---: | :---: | :---: | :---: | :---: |
| 2 cadastros no mesmo telefone canônico; ambos autorizados e verificados | 0 | 1 | 0 | 0 | 1 (menor `preferencia_id`) |
| 2 cadastros no mesmo telefone canônico; 1 autorizado e 1 sem opt-in | 0 | 1 | 0 | 0 | 1 |
| 2 cadastros no mesmo telefone canônico; 1 autorizado e o outro revogou (ou descadastro via link) | 0 | 1 | 1 | 0 | 0 |
| 2 cadastros no mesmo telefone canônico; nenhum autorizado | 0 | 1 | 0 | 1 | 0 |
| 1 cadastro mudou de telefone (antigo autorizado, novo sem opt-in) + outro cliente assumiu o telefone antigo sem opt-in | 0 | 0 | 0 | 2 | 0 |

### Contrato fechado da `alerta_previa` para o Frontend (200 e 409)

Tanto na primeira prévia (`200`) quanto nas reapresentações de conflito (`409` com `alerta_codigo` `previa_desatualizada` ou `previa_expirada`), `CentralAvisos._previa` entrega **somente agregados** — nunca nomes, telefones, IDs de clientes ou destinos individuais:

```json
{
  "titulo": "Oferta local",
  "texto": "...",
  "total_clientes_cadastrados": 7,
  "total_elegiveis": 2,
  "total_programados": 2,
  "vai_enviar": true,
  "exclusoes": {
    "telefone_invalido": 1,
    "duplicidade": 1,
    "sem_autorizacao": 2,
    "descadastro": 1
  },
  "base_clientes": {
    "total_clientes": 7,
    "cadastros_telefone_invalido": 1,
    "cadastros_telefone_valido": 6,
    "telefones_unicos_validos": 5,
    "cadastros_duplicados": 1,
    "destinos_descadastrados": 1,
    "destinos_sem_autorizacao": 2,
    "destinos_elegiveis": 2
  },
  "motivo_sem_envio": null,
  "motivo": "2 destinos elegíveis; 2 avisos programados. Avisos pendentes podem expirar antes do envio. A programação não garante recebimento e o prazo não será prorrogado.",
  "codigo_motivo": null,
  "aviso_expiracao": "Avisos pendentes podem expirar antes do envio. A programação não garante recebimento e o prazo não será prorrogado.",
  "janela_envio": {"inicio": "09:00", "fim_exclusivo": "19:00", "fuso": "America/Sao_Paulo"},
  "expira_em": "instante UTC ISO8601",
  "limite_publico": 1000,
  "politica_versao": 1,
  "validade_segundos": 600,
  "descadastro_personalizado": true,
  "texto_observacao": "Somente o link de descadastro será individual.",
  "token": "assinatura opaca sem PII",
  "acao": "/admin/promocoes/salvar",
  "retorno": "/admin/promocoes"
}
```

- `motivo_sem_envio`: `null` quando `vai_enviar` é `true`; quando há impedimento (`expedicao_desligada`, `publico_vazio`, `publico_excedido`, `oferta_vencida`, `sem_data_elegivel`, `sem_beneficio_efetivo`, `sem_janela_valida`, `tipo_nao_contemplado`), contém apenas o texto limpo do motivo impeditivo, separado dos totais. `motivo` é preservado com o texto completo para compatibilidade retroativa.
- O resumo agregado (`base_clientes`) e a lista ordenada de destinatários entram na assinatura HMAC do token da prévia (sem PII no token). Qualquer alteração na base de clientes, nas exclusões ou nos elegíveis entre a prévia e a confirmação gera `409 previa_desatualizada` com todos os agregados recalculados antes de qualquer gravação.

### Como os clientes antigos vão autorizar o recebimento antes de habilitar o envio real

1. **Zero migração automática de legados para opt-in:** clientes já cadastrados na tabela `Cliente` (com ou sem agendamentos anteriores) **não** recebem autorização automática e **não** entram em envios promocionais. Enquanto não concluírem o fluxo de adesão, aparecem contabilizados exclusivamente em `exclusoes.sem_autorizacao` (`destinos_sem_autorizacao`).
2. **Fluxo obrigatório de autorização pelo próprio cliente:**
   - O cliente antigo acessa a área do cliente (sessão autenticada com telefone e data de nascimento em `cliente_auth`) e abre `/cliente/preferencias/ofertas` (estado inicial: `nao_autorizado`, com o número atual mascarado `••••XXXX`).
   - Se o telefone do cadastro estiver inválido ou desatualizado, o cliente precisa regularizar o telefone primeiro (`telefone_invalido` impede a solicitação de código).
   - Na tela de preferências, a caixa de aceite vem **desmarcada por padrão** e exibe o texto versionado (`TEXTO_VERSAO='1'`, `TEXTO_ACEITE`). O cliente precisa marcar explicitamente o aceite (`ofertas_aceite=1`).
   - Ao enviar `POST /cliente/preferencias/ofertas/verificar-posse`, o sistema registra `PreferenciaOferta` em estado `pendente_verificacao`, gera código único de 6 dígitos (validade de 5 minutos, máximo de 5 tentativas, cooldown de 60s, limite de 3/h por destino/titular e 6/h por origem) e registra evidência cifrada (`adesao_solicitada`). Nesse estágio o cliente **ainda não entra nos envios** (`sem_autorizacao`).
   - Ao confirmar o código em `POST /cliente/preferencias/ofertas/confirmar-posse` na mesma sessão, a posse do telefone atual é comprovada, a preferência passa a `ativo` com `verificado_em` gravado e evidência cifrada (`posse_confirmada`). Somente a partir daí esse telefone passa a compor `total_elegiveis` nas próximas prévias.
   - Se o cliente posteriormente alterar seu telefone no cadastro, a autorização anterior **não** é transferida para o novo número nem herdada por outro cliente que use o número antigo; será necessário novo aceite e nova verificação de posse.
   - Caso o cliente tenha se descadastrado (`revogado` via preferências ou link público `/ofertas/descadastro/{token}`), a reinscrição exige novo aceite explícito + novo código de 6 dígitos, preservando o histórico cifrado de evidências (e mantendo válidos os links antigos de descadastro).
3. **Roteiro operacional recomendado antes de habilitar o envio real:**
   - **Passo 1 — Saneamento prévio do cadastro:** usar os agregados da prévia (com expedição ainda desligada, `total_programados = 0`) para acompanhar quantos cadastros estão com `telefone_invalido` ou `duplicidade` e orientar a recepção a atualizar telefones durante o atendimento normal.
   - **Passo 2 — Coleta orgânica de adesão sem envio promocional em massa:** manter a expedição promocional desligada e disponibilizar o acesso a `/cliente/preferencias/ofertas` na área do cliente (além de divulgar presencialmente na barbearia — ex.: QR Code no balcão/espelho, no atendimento/pagamento ou na área de agendamentos) para que clientes antigos autorizem espontaneamente e confirmem a posse do WhatsApp atual.
   - **Passo 3 — Conferência dos pré-requisitos operacionais:** antes de qualquer habilitação de envio real (que hoje permanece bloqueada por código em `expedicao_real_habilitada == False`), validar HTTPS público e sanitização de logs para `/ofertas/descadastro/{token}`, política de chaves/backup/restauração, revisão independente e integração de invalidação nos escritores externos de cadastro.
   - **Passo 4 — Ativação controlada:** acompanhar a evolução de `total_elegiveis` vs `exclusoes.sem_autorizacao` diretamente na prévia do painel antes de liberar a expedição real.


## Fluxo HTML de Preferências/OTP e flag opt-in na área do cliente — 30/11/2026

Atualização aditiva em `app/routers/ofertas_whatsapp.py` e `app/routers/cliente_publico.py` mantendo **100% de retrocompatibilidade** com todos os clientes JSON/API existentes, sem montar em `app/main.py` nem alterar a porta 8003.

### Negociação HTML vs JSON (`_prefere_html`)

- Quando o cabeçalho `Accept` inclui `text/html` sem prioridade maior ou igual para `application/json` (ex.: submissão padrão de navegador), as rotas de preferências e OTP respondem em fluxo HTML (PRG com `303` em sucesso e re-renderização de `cliente/preferencias_ofertas.html` com status HTTP semântico em erro).
- Quando `Accept` omite `text/html` (`*/*`, vazio) ou prioriza `application/json`, todas as respostas JSON existentes (`200`, `202`, `400`, `409`, `429`, `503` e `303 /cliente/preferencias/ofertas` na revogação) são preservadas integralmente.

### Contrato HTML liberado ao Frontend

| Rota | Método | Comportamento HTML |
| --- | --- | --- |
| `/cliente/preferencias/ofertas` | `GET` | Renderiza `cliente/preferencias_ofertas.html` com `estado`, `telefone_mascarado`, `texto_aceite`, `texto_versao`, `verificacao_disponivel`, `csrf_token`, `desafio_id` (UUID validado no banco pertencente ao cliente/sessão, pendente e não expirado, ou `None`; nunca expõe o código OTP), `desafio_expira_em` (ISO 8601 UTC ou `None`), `msg_codigo`, `msg_sucesso` (allowlist fechada de `?msg=`: `codigo_enviado`, `autorizado`, `revogado`; valores fora da allowlist são ignorados e nunca ecoados), `erro` e `codigo_erro`. |
| `/cliente/preferencias/ofertas/verificar-posse` | `POST` | Em sucesso (`202` + envio aceito): grava somente o UUID `desafio_id` em `request.session['ofertas_desafio_id']` e redireciona `303` para `/cliente/preferencias/ofertas?msg=codigo_enviado`. Em erro (`400`, `409`, `422`, `429` com `Retry-After`, `503`): renderiza `cliente/preferencias_ofertas.html` com o respectivo status HTTP, `erro` e `codigo_erro` (em `503` limpa `ofertas_desafio_id`). |
| `/cliente/preferencias/ofertas/confirmar-posse` | `POST` | Aceita `csrf_token`, `desafio_id` (com fallback seguro para `request.session['ofertas_desafio_id']` no fluxo HTML) e `codigo` (espaços removidos com `.strip()`). Em sucesso (`200` / `estado == 'ativo'`): limpa `ofertas_desafio_id` da sessão e redireciona `303` para `/cliente/preferencias/ofertas?msg=autorizado`. Em erro (`400`/`409`): se o desafio pertence à sessão/cliente e continua pendente/não expirado, mantém `desafio_id` e retorna `codigo_erro='codigo_incorreto'` com contagem de tentativas restantes; se expirou (`desafio_expirado`), esgotou 5 tentativas (`tentativas_esgotadas`) ou é inválido (`desafio_invalido`), limpa `ofertas_desafio_id` da sessão e re-renderiza a tela com status HTTP correspondente. |
| `/cliente/preferencias/ofertas` | `POST` | Com `acao=revogar`: revoga consentimento/aliases, limpa `ofertas_desafio_id` da sessão e redireciona `303` para `/cliente/preferencias/ofertas?msg=revogado` (no fluxo HTML) ou `/cliente/preferencias/ofertas` (no fluxo não-HTML). |

### CSP exata

- **Preferências HTML (`/cliente/preferencias/ofertas` e POSTs HTML de OTP/revogação):**
  `Content-Security-Policy: default-src 'none'; style-src 'self'; img-src 'self' data:; form-action 'self'; frame-ancestors 'none'; base-uri 'none'` (com `Cache-Control: no-store` e `Referrer-Policy: no-referrer`). Permite folha CSS estática local em `/static/...` mantendo `script-src` bloqueado (`default-src 'none'`).
- **Descadastro público (`/ofertas/descadastro/{valor}`) e respostas JSON:**
  `Content-Security-Policy: default-src 'none'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'` preservada integralmente.

### Flag opt-in na área do cliente (`app/routers/cliente_publico.py`)

- `cliente/agendar.html`, `cliente/meus_agendamentos.html` e `cliente/editar_agendamento.html` agora recebem `"exibir_preferencias_ofertas": getattr(request.app.state, "promocoes_avisos", None) is not None` (`False` por padrão quando o módulo de avisos não está montado).
