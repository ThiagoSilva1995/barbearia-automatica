# Avisos promocionais — contrato V2 de recorrência

Data: 30/11/2026. Parecer de origem: “Base integral e recorrência dos avisos”, em `docs/COORDENACAO_AGENTES.md`.

## Estado e limites desta entrega

Contrato fechado para implementação e revisão. A política pura está em `app/services/ofertas_whatsapp_ocorrencias.py`; a prova transacional está exclusivamente em `tests/promotion_recurrence_support.py`. Nenhum desses arquivos é montado na aplicação ou no expedidor atual.

**Não é uma API V2 disponível.** Painel, rotas, worker V1, models e migração existentes não foram alterados. A V1 continua com primeira ativação e janela 09h–19h. Os campos abaixo são o contrato da próxima integração, que deve rejeitar uma política desconhecida em vez de ignorá-la. Não habilitar controles de recorrência no Frontend contra a V1.

Não houve instalação persistente, ativação, consulta ao banco em uso nem alteração na porta 8003. Expedição real permanece desligada.

## Calendário do aviso e calendário do desconto

- Fuso de negócio: `America/Sao_Paulo`; persistência e intercâmbio: ISO 8601 com fuso, normalizados em UTC. Instantes sem fuso são rejeitados. Avisos usam precisão de minuto.
- **Quando avisar** define a entrada de uma ocorrência na fila. Não modifica `data_inicio`, `data_fim`, `dias_semana`, `hora_inicio` ou `hora_fim` da promoção.
- **Quando o desconto vale** continua definido pela regra comercial e pelo motor de preços. Receber um aviso não cria reserva nem preço garantido; a garantia nasce da cotação aceita junto com o agendamento.
- Na V2, a janela de tentativas será **08:00 inclusive até 19:00 exclusive**, todos os dias. Isso requer integração explícita; a janela V1 permanece inalterada nesta entrega.
- 08h é o início da programação/envio em fila, sem promessa de entrega simultânea a todos os clientes. Limites, falhas, descadastros e expiração podem impedir a entrega.

| Modalidade | Primeira ativação | Próximos avisos enquanto ativa |
| --- | --- | --- |
| `semanal` | Aguarda a próxima segunda-feira às 08h elegível; não dispara imediatamente | Segunda-feira às 08h, somente nas semanas com alguma data elegível de desconto |
| `pontual` | Aguarda `pontual_em`, data e hora próprias da promoção relâmpago | Uma ocorrência na hora definida; sem repetição semanal |
| `primeira_ativacao` | Um aviso na próxima abertura da janela V2 | Sem recorrência; modo de compatibilidade para o comportamento de disparo único |
| `desativado` | Sem aviso | Sem aviso, inclusive na reativação |

A futura adaptação deve tratar configuração ausente como `primeira_ativacao`, preservando a opção existente. O valor padrão da classe pura `AgendaAvisos` não é autorização para converter promoções antigas em semanais.

O pontual exige minuto válido na janela 08h–19h e uma oportunidade futura de desconto. Na futura gravação administrativa, validar também que o horário configurado está no futuro; o construtor puro não tem relógio e não substitui essa validação. É permitido avisar antes do início do desconto. Exemplo: aviso às 08h para desconto válido das 14h às 16h. Nunca anunciar uma regra já encerrada.

Uma promoção que só começa no mês seguinte não recebe avisos semanais nas semanas anteriores: a primeira semana candidata é a que contém sua primeira data de desconto. Dias da semana são `0=segunda` até `6=domingo`, iguais à regra atual.

## Reativação e pausa

1. Reativação é uma transição real de **inativa para ativa**, com nova sequência de ativação. Repetir o mesmo POST, atualizar título ou solicitar novamente o estado já ativo não cria nova sequência nem aviso.
2. A transição deve ser idempotente por recibo da operação e estado desejado, usando o mecanismo existente de prévia/aceite, autenticação de `admin`/`super_admin` e CSRF. Reexecutar um recibo antigo depois de outra pausa não reativa novamente.
3. Reativar uma promoção válida cria aviso na abertura da janela V2: no minuto atual se aberta; às 08h do mesmo dia se antes disso; às 08h do dia seguinte se após o fechamento. A disponibilidade real nunca é anterior ao comando de reativação.
4. “Válida” exige ao menos um intervalo futuro elegível pelo calendário e a validação comercial/catálogo existente. A política pura testa o calendário; não substitui a conferência dos serviços, produtos e benefício no servidor.
5. Na pausa, a mesma transação muda o estado e cancela todos os pendentes/reservados ainda não iniciados, inclusive intenções futuras. Nenhuma nova ocorrência é produzida enquanto pausada. Configuração e histórico são preservados; `proximo_aviso_em` fica `null`.
6. Antes de iniciar cada tentativa, revalidar estado, sequência, validade, catálogo, consentimento atual, telefone e supressão, sob o mesmo bloqueio da pausa/reativação. Uma requisição já iniciada pode chegar ao destinatário mesmo após a pausa; não pode ser recolhida.
7. Reativação não recupera avisos antigos cancelados. Pode criar nova revisão da mesma ocorrência lógica para quem ainda não teve tentativa iniciada, conforme a regra abaixo.

## Coincidência e prevenção de duplicidade

Identidade lógica: **UUID estável do plano da promoção + minuto UTC canônico do aviso** (`slot`). A origem — semanal, pontual ou reativação — não compõe essa chave.

- Uma reativação cuja abertura caia entre o horário agendado e os 15 minutos seguintes, limite superior exclusivo, reutiliza o horário agendado e agrega as origens. Exemplo: segunda às 08h05 compartilha a ocorrência de segunda às 08h.
- Reativar domingo às 20h também compartilha a segunda às 08h, pois a abertura efetiva será nesse horário. O cron e a reativação podem disputar o bloqueio em qualquer ordem: deve haver um único aviso por destino.
- Fora dessa tolerância há um aviso deliberado distinto. Exemplo: reativação às 08h16 gera outro horário; não foi adotado bloqueio geral de um aviso por dia. A prévia deve deixar claro esse novo aviso.
- Cada sequência de ativação pode ter uma revisão do `slot`, com histórico próprio. A restrição de consumo é transversal às revisões: **UNIQUE(slot, destino canônico estável)**.
- O consumo é gravado na mesma transação que marca a tentativa como `enviando`, antes de chamar o transporte. `enviando`, aceito ou resultado incerto impedem outro envio automático do mesmo `slot`, inclusive após pausa/reativação ou reinício do processo.
- Pendentes/reservados cancelados antes do início não consomem o destino. Uma nova revisão pode substituí-los, mantendo o cancelado no histórico e apenas um envio efetivo.
- Falha comprovadamente anterior ao envio pode repetir com o orçamento existente, até três tentativas por destino/slot; pausa, revisão e reativação não reiniciam esse orçamento. Resultado incerto nunca é repetido automaticamente.
- A próxima semana é outro `slot`; a proibição de repetir um resultado incerto é por ocorrência, não um bloqueio permanente do cliente.

Na integração, a identidade será o `DestinoOferta.id` persistente, preservado por rotação dos índices HMAC. Não usar cliente_id, origem do aviso, nova chave HMAC ou telefone em texto puro como identidade de consumo. A prova descartável usa hash de telefone fictício apenas para demonstrar a restrição; esse hash não é modelo de segurança para produção.

## Materialização, validade e recuperação

- A cada ocorrência, calcular o público a partir de **todos os clientes cadastrados**, sem filtro por profissional, serviço ou histórico. Normalização, invalidade, duplicidade, descadastro e consentimento/prova de posse seguem o contrato já implementado em `ofertas_whatsapp_service.py`.
- O público é congelado por ocorrência/revisão na materialização, não na edição de uma promoção que durará meses. Novas adesões entram na próxima ocorrência; revogações sempre bloqueiam tentativas ainda não iniciadas. Clientes antigos continuam sem autorização automática: adesão explícita e verificação de posse pelo próprio cliente antes do envio.
- Cron atrasado tem tolerância **inferior a 15 minutos** para materializar uma ocorrência ainda não criada. A partir de 08h15, não cria retroativamente o aviso semanal das 08h. Calcula o próximo válido; não acumula campanhas perdidas.
- A tolerância de criação não é o prazo da fila já criada. O prazo é `min(aviso_em + 24 horas, último término elegível do desconto)`. O último término considera data final, dias da semana e hora final; sem data final, usa 24 horas.
- Falhas, indisponibilidade e pausa não prorrogam esse prazo. Mensagens ainda pendentes podem expirar sem envio. No pontual já perdido, mostrar ausência de próximo aviso; só uma nova configuração/reativação válida pode criar outro.
- A futura integração deve cancelar ocorrências cujos termos deixaram de ser válidos antes da tentativa e obter nova prévia para decisões administrativas alteradas. Não reutilizar silenciosamente conteúdo antigo nem modificar os snapshots financeiros/reservas garantidas.
- Manter os limites atuais: materialização de até 100 por lote, até 25 tentativas por ciclo de 60 segundos, no máximo 100 inícios por hora global, uma requisição em curso e intervalo mínimo de 2 segundos entre inícios. Público superior a 1.000 não é truncado silenciosamente: informar bloqueio/necessidade de nova decisão, como na V1.

## Contrato proposto para Frontend

Os campos são **aditivos**, sem trocar URLs, campos de formulário ou respostas existentes. A V2 deve ser disponibilizada explicitamente pelo Backend antes do consumo. Nenhum endpoint V2 foi implementado nesta rodada.

| Campo | Tipo e significado |
| --- | --- |
| `politica_versao` | Inteiro `2`, necessário para distinguir esta política da V1 |
| `avisos_agenda.modalidade` | `semanal`, `pontual`, `primeira_ativacao` ou `desativado` |
| `avisos_agenda.fuso` | `America/Sao_Paulo` |
| `avisos_agenda.dia_semana` | `0` no semanal; `null` nos demais |
| `avisos_agenda.hora_local` | `08:00` no semanal; `null` nos demais |
| `avisos_agenda.pontual_em` | ISO 8601 UTC no pontual; `null` nos demais |
| `proximo_aviso_em` | ISO 8601 UTC ou `null`, calculado pelo servidor, incluindo intenção de reativação pendente |
| `estado_agenda` | `ativa`, `pausada`, `desativada` ou `encerrada`; estado da programação, distinto do estado de cada envio |
| `ocorrencia` | Objeto opcional: `slot_id`, `aviso_em`, `origens`, `ativacao_seq`, `expira_em`; identificação/status da ocorrência consultada |
| `validade_desconto` | `data_inicio`, `data_fim`, `dias_semana`, `hora_inicio`, `hora_fim`, `fuso`, copiados da regra; datas `YYYY-MM-DD`, horas `HH:MM:SS`, ausências `null` |

`proximo_aviso_em` deve considerar tanto o próximo agendado da função pura quanto intenções/ocorrências pendentes persistidas. A função `proximo_agendado` isolada não resolve uma reativação já enfileirada nem substitui o status do expedidor. O Frontend não deve recalcular recorrência, encerrar aviso às 08h15 por conta própria, nem exibir “enviado” com base apenas no relógio.

Preservar na prévia `base_clientes`, `total_clientes_cadastrados`, `total_elegiveis`, `total_programados`, `exclusoes`, `motivo_sem_envio`, `aviso_expiracao` e o fluxo de 409 que pede novo aceite. `total_elegiveis` mede números únicos autorizados hoje; `total_programados` mede o que a confirmação atual realmente grava, não estimativa de toda a série futura. Uma ocorrência semanal futura ainda não materializada não tem destinatários já programados. Na simulação, identificar explicitamente que nenhum aviso real será expedido.

Mostrar **Quando avisar**, **Próximo aviso** e **Quando o desconto vale** separadamente, com fuso e motivo quando não houver próxima ocorrência. Pausa retorna `proximo_aviso_em=null`; histórico cancelado permanece consultável. Prévia da reativação informa se compartilha uma ocorrência existente e quantos destinos foram excluídos por já consumidos/incertos.

A assinatura da prévia deve vincular política, agenda, sequência/estado, regra/catálogo, contagens/público e decisões de deduplicação relevantes; manter validade de 600 segundos e ligação com operador/sessão/nonce existente. Mudanças relevantes retornam nova prévia no 409 e exigem confirmação explícita. Não inferir aceite de um aviso recorrente a partir de token antigo da V1.

## Correção de limite pontual e resposta na integração futura — 30/11/2026

A previsão pontual só retorna uma ocorrência quando `expira_ocorrencia(regra, aviso_em) > max(agora, aviso_em)`. Portanto o aviso deve ser estritamente anterior ao último término elegível do desconto. Igualdade também é inviável: não existe tempo útil para uma tentativa. A conferência usa o último dia elegível e sua hora final, não apenas o campo `data_fim`.

Cenário testado com consulta às 14h e término elegível às 16h:

| Horário do aviso | Previsão e execução |
| --- | --- |
| 15h59 | Próxima ocorrência retornada; uma tentativa simulada válida antes de expirar às 16h |
| 16h | Nenhuma próxima ocorrência; nenhuma fila/tentativa criada |
| 17h | Nenhuma próxima ocorrência; nenhuma fila/tentativa criada |

**Obrigação da futura integração V2 às rotas reais (ainda não implementada):**

- A resposta de prévia/status deve retornar `proximo_aviso_em` calculado no servidor, considerando as intenções pendentes conforme o contrato acima. O Frontend apenas formata o instante recebido no fuso informado.
- Ao configurar um aviso inviável, responder **HTTP 422** com `detail` estruturado: `codigo="horario_aviso_inviavel"`, `campo="avisos_agenda.pontual_em"`, `mensagem="O aviso deve ocorrer antes do término da validade do desconto."` e `proximo_aviso_em=null`. Não gravar a configuração inviável nem criar fila. Manter os valores do formulário para correção.
- Aviso pontual no passado é outra entrada inválida, com mensagem específica; não confundir configuração inválida com promoção pausada ou com ocorrência antiga já encerrada, cujo status pode legitimamente ter próximo aviso nulo.
- Se os termos mudarem entre prévia e aceite, preservar o 409 de revisão/nova confirmação já previsto; isso não autoriza gravar um novo horário impossível. Revalidar calendário e validade no servidor antes de persistir.

Esta correção não monta o V2 em nenhuma rota, não altera respostas V1 e não demonstra teste HTTP do contrato futuro. Os testes usam a política pura com persistência/registro de envios em bancos descartáveis e transporte simulado.

## Persistência e integração pendentes

`CampanhaOferta.promocao_chave` possui unicidade por promoção na V1. Não permite armazenar semanas diferentes sem mudança de desenho. Não remover essa proteção nem sobrescrever campanhas existentes incidentalmente.

Desenho para a próxima etapa: tabelas V2 aditivas de plano/agenda, slot lógico, ocorrência por sequência, intenção/outbox e consumo por destino, com recibo idempotente e chaves estrangeiras. Os nomes SQL definitivos e a migração devem passar por revisão própria. Uma promoção não pode ser processada simultaneamente por V1 e V2: selecionar uma única política sob bloqueio transacional. Conteúdo e telefones permanecem criptografados, índices por HMAC versionado, sem PII no status/prévia/logs.

A prova usa tabelas `recorrencia_*_fixture` que só existem nos bancos descartáveis, junto ao registro genérico `EnvioWhatsApp`. Isso comprova ordenação/rollback/restrições da estratégia, não representa migração de produção. Ela não integra a tabela de promoções, as rotas, o adapter de consentimento nem todos os limites/leases do worker V1. Esses contratos existentes precisam ser integrados e revalidados antes de considerar a V2 operacional.

Expedição real continuará bloqueada até validação do descadastro público por HTTPS, proteção dos logs dos proxies e autorização operacional específica. Nada nesta entrega autoriza instalar esquema persistente, atualizar a imagem da porta 8003 ou enviar WhatsApp real.

## Evidências executadas nesta entrega

SQLite temporário, com chaves estrangeiras habilitadas:

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_promotions_alerts_recurrence.py -q
```

- Primeira execução: 17 testes em 21.862s, uma falha de asserção de fuso na leitura SQLite de `EnvioWhatsApp.expira_em` (driver retorna o campo antigo sem tzinfo). Corrigida a leitura no teste com `_utc_banco`, já usado pelo serviço existente; nenhum model alterado.
- Reexecução, acrescentados dois casos de primeira ativação/compatibilidade: **19 testes em 23.060s — OK**.

PostgreSQL 15.18 descartável, loopback, container tmpfs e esquema exclusivo:

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B tests/run_promotions_alerts_recurrence_postgresql.py
```

- Primeira execução: **17 testes em 60.279s — OK**.
- Reexecução com os dois casos adicionais: **19 testes em 50.814s — OK**. Container e dados descartáveis removidos pelo runner.

As duas baterias finais cobrem: segunda às 08h independente do desconto às 14h; semanas distintas sem replay; pontual e expiração; pausa de reservado e suspensão de futuras; reativação e recibo idempotente; coincidência após fechamento; concorrência nas duas ordens (contenção comprovada por `pg_locks` em PostgreSQL); consumo aceito/incerto; substituição de cancelado antes do envio; promoção vencida; rejeição de horário fora da janela/sem fuso; rollback antes do consumo; limite de três repetições seguras; público congelado por ocorrência; atraso sem avalanche; primeira ativação semanal e modo de disparo único.

Transporte exclusivamente `AsyncMock`, com relógio e contatos fictícios. Não foram reexecutadas as suítes da base integral, integração HTML/ASGI, worker V1, demais fases de Promoções nem a suíte completa. Seus resultados anteriores permanecem registrados separadamente na coordenação.


### Resultados da correção pontual — 30/11/2026

- Regressão antes da correção, comando `python -X utf8 -B -m unittest discover -s tests -p test_promotions_alerts_recurrence.py -k pontual_termino -q` pelo interpretador `.venv/compat311`: **3 testes em 4.547s; 2 falhas esperadas**, exatamente no limite e depois do fim. O caso anterior ao fim passou.
- Após a alteração de comparação, suíte completa de recorrência SQLite: **22 testes em 23.624s — OK**, com banco temporário/FK habilitada e WhatsApp simulado. Inclui os 19 cenários anteriores e os três novos, considerando inclusive data final cujo dia da semana não é elegível.
- Tentativa do runner PostgreSQL da recorrência: **não executou testes**, pois o daemon `dockerDesktopLinuxEngine` estava indisponível na inspeção da imagem. Falha de infraestrutura anterior à criação de container; nenhum banco de teste PostgreSQL criado nesta tentativa. Consulta de diagnóstico somente leitura confirmou indisponibilidade. Os resultados PostgreSQL da entrega anterior permanecem históricos, não validam os três casos novos nessa engine.
- AST dos dois Python modificados, UTF-8/espaços finais dos três arquivos e `git diff --check`: OK. Rotas/HTTP V2 e suíte global não testadas nesta rodada; a integração continua pendente.


## Integração V2 às rotas, persistência, worker e fixture (opt-in local) — 30/11/2026

A política V2 foi integrada de forma **opt-in** (`CentralAvisos(..., politica_versao=2)`), mantendo a V1 (`politica_versao=1`, padrão) intacta e sem montar ou alterar `app/main.py` ou a porta 8003. Expedição real permanece desligada (`expedicao_real_habilitada == False`).

### Persistência V2 aditiva (`app/models/ofertas_whatsapp.py` e `migrar_avisos_promocionais.py`)

Preservou-se integralmente `CampanhaOferta` e sua unicidade V1 (`CampanhaOferta.promocao_chave`). Foram adicionadas tabelas aditivas em `BaseOfertas`:

- `ofertas_planos_aviso` (`PlanoAvisoOferta`): uma política/plano ativo por promoção (`promocao_chave` única), modalidade, `pontual_em`, `ativa`, `ativacao_seq`, snapshots e agregados.
- `ofertas_slots_aviso` (`SlotAvisoOferta`): identidade lógica `UNIQUE(plano_id, aviso_em)`.
- `ofertas_ocorrencias_aviso` (`OcorrenciaAvisoOferta`): revisão por sequência `UNIQUE(slot_id, ativacao_seq)`, origens agregadas, termos/snapshot, contagens e `expira_em`.
- `ofertas_recibos_operacao` (`ReciboOperacaoAvisoOferta`): recibo idempotente (`operacao_digest`) vinculado ao plano, sequência, estado desejado e `campos_digest`.
- `ofertas_intencoes_envio` (`IntencaoEnvioOferta`): fila V2 por `(ocorrencia_id, destino_id)`, com payload cifrado e revalidação antes do envio.
- `ofertas_consumos_slot` (`ConsumoSlotOferta`): consumo único `PRIMARY KEY(slot_id, destino_id)` usando `DestinoOferta.id` persistente, gravado na mesma transação em que a tentativa passa para `enviando`.
- `ofertas_tentativas_v2` (`TentativaIntencaoOferta`): registro para limite global de 100 inícios/hora compartilhado com V1.

### Contrato HTTP V2 liberado ao Frontend

Todas as rotas existentes foram preservadas (sem novas URLs obrigatórias):

| Rota | Método | Comportamento V2 (`politica_versao == 2`) |
| --- | --- | --- |
| `/admin/promocoes` | `GET` | Contexto inclui `politica_versao=2`, `promocoes_avisos_v2` (dict por `promocao.id` com `plano_id`, `status_url`, `avisos_agenda`, `proximo_aviso_em`, `estado_agenda`, `ocorrencia`, `validade_desconto`, `pontual_em_local`), `avisos_agenda_editar` e em `?editar=<id>` preenche `valores['avisos_agenda.modalidade']` e `valores['avisos_agenda.pontual_em']` (`YYYY-MM-DDTHH:MM` em `America/Sao_Paulo`). Promoções legadas sem plano V2 permanecem em `primeira_ativacao` (sem conversão automática para `semanal`). |
| `/admin/promocoes/salvar` | `POST` | Aceita `avisos_agenda.modalidade` (alias `avisos_modalidade`: `semanal`, `pontual`, `primeira_ativacao`, `desativado`) e `avisos_agenda.pontual_em` (alias `avisos_pontual_em`: `YYYY-MM-DDTHH:MM` em `America/Sao_Paulo` ou ISO 8601 com fuso). Retorna prévia `200`, revisão `409`, validação `422` ou confirmação `303`. **Frontend:** incluir `avisos_agenda.modalidade` e `avisos_agenda.pontual_em` nos inputs ocultos do formulário de confirmação da prévia (`alerta_acao=confirmar`, `alerta_token`, `alerta_confirmacao=1`). |
| `/admin/promocoes/{id}/alternar` | `POST` | Pausa (`ativa=0`): na mesma transação desativa promoção e plano, cancela pendentes/reservados não iniciados e suspende futuras ocorrências (`estado_agenda='pausada'`, `proximo_aviso_em=null`), preservando histórico e agenda. Reativação (`ativa=1`, `ativacao_seq >= 1`): exige prévia (`200`), confirmação com recibo idempotente (`303`) ou revisão (`409`); replay de recibo antigo após nova pausa não reativa novamente. |
| `/admin/promocoes/remover/{id}` | `POST` | Cancela pendentes/reservados V1 e V2 e suspende o plano V2 na mesma transação. |
| `/admin/promocoes/avisos/{campanha_id}/status` | `GET` | Aceita UUID de `PlanoAvisoOferta`, `OcorrenciaAvisoOferta` ou `CampanhaOferta`. Retorna JSON `no-store` com `politica_versao=2`, `campanha_id`, `plano_id`, `estado` (`em_fila`, `sem_aviso`, `concluida`, `concluida_com_ocorrencias`), `estado_programacao`, `estado_agenda`, `avisos_agenda`, `proximo_aviso_em`, `ocorrencia`, `validade_desconto`, `quantidades`, `simulacao`, `expedicao_real_habilitada=false` e zero PII. |

### Respostas HTTP 422 (validação de agenda)

- **Chamada com `Accept: application/json`:** retorna HTTP `422` JSON `{"detail": {"codigo": "...", "campo": "...", "mensagem": "...", "proximo_aviso_em": null}}` (`Cache-Control: no-store`).
- **Submissão HTML do painel:** retorna HTTP `422` renderizando `admin/promocoes.html` com todos os campos do formulário preservados em `valores`/`selecionados`, `erro = detail["mensagem"]` e `erro_detalhe = detail` para foco no campo.
- Nenhuma configuração inviável é gravada nem cria fila.
- Códigos estruturados:
  - `horario_aviso_inviavel` (`campo="avisos_agenda.pontual_em"`, `mensagem="O aviso deve ocorrer antes do término da validade do desconto."`, `proximo_aviso_em=null`);
  - `horario_aviso_passado` (`campo="avisos_agenda.pontual_em"`);
  - `horario_aviso_fora_da_janela` (`campo="avisos_agenda.pontual_em"`);
  - `horario_aviso_obrigatorio`, `horario_aviso_invalido`, `pontual_em_nao_permitido` (`campo="avisos_agenda.pontual_em"`);
  - `modalidade_aviso_invalida` (`campo="avisos_agenda.modalidade"`).

### Distinção entre “aviso agendado para depois” e “ativado sem aviso”

- **Na prévia (`alerta_previa`):**
  - Envio imediato (`primeira_ativacao` ou `reativacao` com destinos disponíveis): `vai_enviar=true`, `vai_agendar=false`, `estado_programacao="programar_agora"`, `total_programados > 0`, `estado_agenda="ativa"`, `proximo_aviso_em=<ISO UTC>`.
  - Agendado para depois (`semanal` ou `pontual` futuro na primeira ativação): `vai_enviar=false`, `vai_agendar=true`, `estado_programacao="agendado_para_depois"`, `total_programados=0`, `estado_agenda="ativa"`, `proximo_aviso_em=<ISO UTC>`.
  - Sem aviso (`desativado`, `expedicao_desligada`, `publico_vazio`, `publico_excedido`, etc.): `vai_enviar=false`, `vai_agendar=false`, `estado_programacao="sem_aviso"`, `total_programados=0`, `proximo_aviso_em=null`, `motivo_sem_envio=<texto>`.
  - Na prévia de reativação: `reativacao=true`, `compartilha_ocorrencia` (bool) e `destinos_ja_consumidos` (int).
- **No resultado e status (`alerta_resultado` e `/status`):**
  - `estado` mantém os 4 valores compatíveis com `promocoes_avisos_status.js` (`em_fila`, `sem_aviso`, `concluida`, `concluida_com_ocorrencias`).
  - `estado_programacao` distingue explicitamente `agendado_para_depois`, `em_fila`, `pausada`, `desativada`, `encerrada`, `sem_aviso`, `concluida` e `concluida_com_ocorrencias`.
  - Quando agendado para depois: `estado="sem_aviso"`, `estado_agenda="ativa"`, `proximo_aviso_em=<ISO UTC>`, `estado_programacao="agendado_para_depois"`.

### Montagem descartável da fixture V2 para o Frontend

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B tests/frontend_avisos_fixture.py --politica 2 --porta 0
```

Opções adicionais: `--agora 2030-01-02T14:00:00-03:00` e `--verificar` (smoke loopback com limpeza). Em `/__fixture/controle`: `definir_agora` (ISO 8601 com fuso), `avancar` (até 604800s), `programar` (executa cron V2 simulado), `materializar`, `ciclo`, `manter`, `modo`, `catalogo`, `publico` e `ponte`. O padrão `--politica 1` (ou `ambiente_avisos_frontend()` sem argumentos) preserva 100% a V1.
