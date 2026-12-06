# Proposta — avisos de Promoções por WhatsApp

Data: 29/11/2026. Branch: `preparacao/ambiente-seguro`.

**Estado: desenho e prova descartável, aguardando revisão/implementação.** Nenhum router, model, migration, worker ou configuração da aplicação foi alterado para este recurso. A prova fica exclusivamente em `tests/`. Não há disparo real, consulta ao banco em uso nem atualização da8003 nesta etapa.

## Evidências do código e lacunas

- `app/models/cliente.py:Cliente` contém nome, telefone, nascimento e flag de aniversário. Não há consentimento para marketing. `ClienteCreate/Update` também não o recebem. Cadastro, agendamento e aniversário não autorizam ofertas por inferência.
- `phone_utils.format_phone_for_storage` normaliza; não valida existência, titularidade nem conta WhatsApp. O schema aceita 10–15 dígitos. Não basta usar esse campo como lista de envio.
- `app/models/promocao.py:Promocao` tem UUID `chave`, versão e `ativa`, mas não registra primeira ativação. Não deduzir esse evento de `versao`, `criada_em` ou estado atual.
- `admin_promocoes.salvar` e `alternar` são POSTs com CSRF e `require_promotions_access` (admin/super_admin). Chamam os serviços e fazem commit. Hoje não há envio promocional nesses caminhos.
- `RegraPromocao` admite SERVICO, COMBO e PRODUTO; benefícios PRECO_FIXO, PERCENTUAL e VALOR_DESCONTO; datas/horas inclusivas, dias 0=segunda a6=domingo e profissionais TODOS/SELECIONADOS. A mensagem deve refletir esses mesmos campos, sem reinterpretar a elegibilidade.
- `EnvioWhatsApp` e `envio_whatsapp_service` são opcionais, fora da Base principal: chave única atômica, reserva com token, recuperação, tentativas e resultado estruturado. `worker_whatsapp_service` atualmente seleciona lembretes/aniversário, não campanhas. A existência desses arquivos não representa ativação em8003.
- `ResultadoEnvioWhatsApp.ACEITO` significa aceito pela API, não entregue/lido. Não foi encontrada implementação de webhook de descadastro/recebimento em `app/`. Não prometer “responda SAIR” antes de instalar e autenticar tal processamento.

## Recorte e comportamento propostos

Avisar somente SERVICO e COMBO na **primeira transição efetiva para ativa**, inclusive criação já ativa. Produtos, edição de promoção já ativa, pausa, exclusão, salvamento inativo, repetição do POST e reativação não criam uma segunda campanha. Uma edição que leve uma promoção nunca ativada de inativa para ativa entra no fluxo de prévia. Aviso não reserva horário nem cria garantia: continuam valendo a cotação/aceite e o snapshot das fases2/3.

A ativação pode anunciar atendimentos futuros, mesmo antes da data inicial. Não anunciar regra já vencida ou sem qualquer dia possível no intervalo. Hora da regra é horário **do atendimento**, não janela de disparo. Proposta de validade operacional da campanha: no máximo24h após ativação e nunca depois do fim da regra (23:59:59 America/Sao_Paulo); confirmar esse prazo operacional na implementação. Mudança material nos termos/catálogo, pausa, exclusão ou expiração cancela destinatários ainda não iniciados; não altera mensagens já aceitas nem garantias de reservas. Não criar nova campanha automaticamente após isso.

Promoções preexistentes terão histórico de primeira ativação desconhecido. Na futura instalação, registrá-las conservadoramente como `legado_sem_disparo`, inclusive pausadas, e **não enviar retroativamente**. Uma campanha de recuperação exigiria escopo/autorização próprios. Ativação com expedição desligada ou público vazio também consome o evento de primeira ativação: não acumular disparos surpresa para quando o worker voltar.

## Consentimento, público e descadastro

Estruturas propostas, ainda sem migração:

| Estrutura nova | Dados e invariantes |
| --- | --- |
| `preferencias_ofertas_whatsapp` | UUID próprio e UUID estável do cliente, telefone canônico, estado não autorizado/aceito/revogado, versão, instante UTC, origem e versão do texto apresentado. Referência numérica ao cliente apenas informativa/FK SET NULL. Sem opt-in implícito, campo previamente marcado ou autorização transferida a outro telefone. |
| `supressoes_ofertas_whatsapp` | Chave HMAC do telefone canônico, revogação e origem. Bloqueia aliases/cadastros duplicados e importações posteriores. Reinscrição somente por nova manifestação explícita do titular; não por editar um cadastro. |
| `tokens_descadastro_ofertas` | SHA256 de token aleatório >=32bytes, vínculo ao destino/supressão e instante. Sem telefone/cliente no URL. Link só permite revogar, nunca consultar cadastro ou reinscrever. Manter utilizável para mensagens já expedidas; tokens antigos continuam capazes de revogar após reinscrição. |
| `campanhas_promocoes` | UUID, `promocao_chave` UNIQUE sem cascata, primeira ativação, operador da sessão, versão/regra/catálogo/texto congelados, estado/motivo sem envio, validade e contagem planejada. Sobrevive à exclusão da promoção; ID reutilizado não reutiliza UUID. |
| `campanha_promocao_destinatarios` | Campanha + HMAC do telefone UNIQUE, evidência/versão do consentimento, identidade estável do titular, snapshot do destino, texto individual e referência única ao envio. Público congelado no commit da confirmação. Sem cascatas apagando histórico. |

Não alterar contratos de Cliente existentes por efeito lateral. Planejar preferências em contrato separado e uma caixa opcional, desmarcada, no cadastro; a ponte futura deverá persistir a manifestação deliberada e seu texto, sem assumir consentimento dos registros antigos. O UUID estável não pode ser inferido do ID numérico: avaliar a identidade opcional já rascunhada em `origem_whatsapp_service`/`migrar_envios_whatsapp.py` ou uma identidade própria vinculada ao cliente, sem instalar dependências de schema incidentalmente. Telefone alterado exige novo consentimento e invalida os pendentes do destino anterior. Nascimento/telefone usados no login não provam posse; para telefones compartilhados/ambíguos, não levantar supressão sem verificar titularidade. O método de reinscrição/verificação de posse precisa ser fechado antes da implementação dessa tela; não há OTP nem webhook implementados nesta proposta.

Contar destinos únicos, não linhas de Cliente. Seleção = consentimento explícito vigente **para o mesmo telefone**, cliente ainda existente, telefone estruturalmente válido e ausência de supressão. Não filtrar pelo aniversário, por já ter agendado, por profissional favorito nem inventar segmentação. Desacordo/descadastro entre aliases prevalece como supressão do telefone. Novos opt-ins após confirmação não entram na campanha já congelada.

Validação proposta nesta primeira versão: formatos nacionais brasileiros de10/11 dígitos ou DDI55 +10/11, caracteres usuais de apresentação, DDD com dois dígitos não zero e assinante estrutural de celular9+8 dígitos/fixo2–5+7. Distinguir número nacional começando por55 do DDI pelo comprimento; rejeitar letras, sufixos/extensões e prefixos internacionais ambíguos. É verificação sintática conservadora, não validação de DDD atribuído, linha ativa, titularidade ou existência de WhatsApp. Não mudar o normalizador usado pelo restante do sistema. Evoluir suporte internacional com regra explícita e testes próprios.

Descadastro funcional proposto:

1. `GET /ofertas/descadastro/{token}` somente apresenta confirmação, sem mutação por scanner/prévia de link. `Cache-Control: no-store`, `Referrer-Policy: no-referrer`, sem recursos de terceiros, sem telefone e sem token em logs de acesso/aplicação (rever proxy também).
2. `POST` na mesma URL, token válido e CSRF da página, revoga em transação e cancela envios promocionais pendentes/reservados desse destino em todas as campanhas. Resposta genérica e idempotente; link inválido não revela cadastro. Confirmação não exige lembrar senha. Não afetar lembretes, reservas ou mensagens transacionais. Antes de habilitar expedição real, verificar que o endereço HTTPS de descadastro é público, confiável e acessível pelo destinatário: URL somente local ou endpoint ainda ausente bloqueia a expedição (`descadastro_indisponivel`).
3. Alternativa autenticada: GET/POST `/cliente/preferencias/ofertas`, sessão do cliente e CSRF, permitindo revogar. Captura de opt-in/reinscrição deve exigir ação explícita e respeitar a supressão. Endpoints são **propostos, não montados**.
4. Revalidar consentimento, versão/identidade, telefone, supressão, campanha e termos imediatamente antes de marcar `enviando`. Cancelamento que vence essa fronteira impede o envio. Depois do commit de `enviando`, há uma janela até a chamada HTTP; uma revogação posterior pode não impedir essa última mensagem, mesmo se a requisição ainda estiver prestes a começar. Não prometer cancelamento do que a Evolution já recebeu.

## Mensagem derivada da regra

Texto comum gerado no servidor, sem composição pelo Frontend. Somente o link de descadastro é individual, sem nome/telefone do cliente. Não há cupom, ativação pelo cliente ou combinação de descontos criada por este recurso.

- Listar nomes de todos os serviços selecionados, em ordem estável. Combo informa que todos devem ser selecionados juntos.
- PRECO_FIXO: preço do serviço ou total do combo; PERCENTUAL: percentual sobre o serviço/conjunto; VALOR_DESCONTO: abatimento sobre o serviço/conjunto, limitado ao bruto. Usar Decimal, centavos exatos e reais com vírgula; nunca float. Não inventar preço “de” nem economia fixa para percentual sem cotação contextual.
- Mostrar datas de início/fim, inclusive limites únicos e ausência de prazo; dias da semana (ou todos), limites de hora (ou expediente/disponibilidade), fuso de atendimento e TODOS ou os profissionais selecionados. Não transformar “sem restrição da promoção” em promessa de expediente/vaga.
- Orientar a abrir o endereço público confiável da aplicação, acessar a área do cliente, selecionar serviços/data/hora/profissional aplicáveis, conferir e confirmar a cotação. Disponibilidade e preço só se garantem na reserva confirmada. Não usar URL arbitrário do formulário ou derivado de Host não confiável.
- Título/nomes normalizados para texto, sem quebras de linha injetadas; HTML da prévia escapado pelo Jinja, sem `safe`. Descrição livre não substitui os termos cadastrados. Limites de tamanho exigem validação, sem truncar condições silenciosamente. Revalidar preços do catálogo com o motor Decimal: preço fixo que não produz benefício (por exemplo, oferta40 com preço normal20) não deve virar publicidade enganosa; bloquear aviso com `sem_beneficio_efetivo`, sem impedir salvar a regra. Essa checagem contextual ainda precisa de implementação e testes próprios; não foi demonstrada pelo formatter da prova.

Exemplo fictício para regra de combo PRECO_FIXO:

```text
Oferta: Combo Corte + Barba
Combo: Corte + Barba (selecionar todos juntos)
Benefício: combo por R$ 40,00
Datas de atendimento: de 01/12/2030 até 31/12/2030 (inclusive)
Dias: segunda-feira, terça-feira
Horários de atendimento: 09:00 até 17:00 (America/Sao_Paulo)
Profissionais: Profissional A
Para aproveitar: acesse https://barbearia.example/cliente e selecione os serviços,
data, horário e profissional elegíveis. Confira e confirme a cotação.
Sujeito à disponibilidade. O preço é garantido somente na reserva confirmada.
Não quer receber ofertas? Acesse [link individual de descadastro] e confirme.
```

## Transações, fila e falhas

Na confirmação, sob o mutex de Promoções e trava/versão da oferta, revalidar token, catálogo, termos e público. Persistir promoção, marcador único de primeira ativação, campanha, audiência congelada e intenção durável **na mesma transação**. Nenhum HTTP é executado no POST/commit. Se falhar o banco antes do commit, não afirmar ativação nem envio; isso difere de falha de transporte após promoção confirmada. Não capturar erro SQL e deixar o `get_db` confirmar alterações parciais.

Depois do commit, materializador retomável produz envios em lotes; preferir tabela de destinatários já durável com cursor e UNIQUE por destino. A prova simplifica esse estágio inserindo os poucos envios na transação inicial. Reaproveitar `registrar_envio`: `origem_uuid=campanha.uuid`, `tipo=promocao_ativacao`, `referencia=HMAC(telefone)` (64caracteres), `destino=cliente`. Congelar texto/link uma vez; não regenerar token por retentativa, pois registro existente rejeita conteúdo diferente. Reinício, duplo clique e dois workers não podem gerar novo evento. Não apagar tombstones de campanha/envio para “tentar de novo”.

Worker promocional independente, somente tipo `promocao_ativacao`, com chave de ativação própria, pausável, limite25 por ciclo e intervalo/rate limit configurável. Não chamar o ciclo de lembretes/aniversários para enviar promoções, nem ativar os robôs atuais. `processar_proximo` permite validar antes de iniciar; ordem de locks proposta: promoção/campanha, preferências/supressão por destino, envio, sem manter transação durante HTTP. Na implementação, confirmar essa ordem em SQLite e PostgreSQL concorrentes, inclusive revogação/pausa e materialização em lotes.

Reusar estados da fila: pendente, reservado, enviando, aceito_api, rejeitado, incerto, cancelado. Aceito_api não significa entregue. Falha comprovadamente anterior ao HTTP pode ter até3 tentativas (60s,120s; respeitando validade). Rejeição HTTP e resultado incerto não recebem retentativa cega. Read/write timeout, exceção após possível envio e worker morto em `enviando` ficam incertos para revisão. Sem suporte confirmado de idempotência/reconciliação da Evolution, entrega exatamente uma vez não pode ser garantida; evitar duplicatas é preferível a reenvio automático de resultado ambíguo.

Falha de transporte, indisponibilidade da Evolution ou worker pausado **não reverte a promoção, reserva, pagamento ou estoque**. Registrar erro por código genérico, HTTP, tentativa/horários; não logar corpo/resposta com chave, telefone ou mensagem. Falha de persistir o resultado após HTTP deve resultar em incerto via recuperação, sem repetir. Outras notificações transacionais mantêm comportamento atual.

## Contrato proposto ao Frontend (não é endpoint já disponível)

Aceito o desenho de prévia HTML nos dois POSTs existentes: `/admin/promocoes/salvar` e `/admin/promocoes/{id}/alternar`. Preservar URLs, CSRF `csrf_token`, campos atuais e admin/super_admin; recepção não ativa ofertas. GET do painel não cria campanha. Produtos/pausa/edição de já ativa/exclusão seguem303 atual. A ponte só entra quando explicitamente instalada e habilitada.

| Entrada adicional | Contrato |
| --- | --- |
| `alerta_acao=prever` | Valida formulário/identidade sem salvar/alternar, retorna200 HTML com mesmos valores/listas. Se primeira ativação elegível, ausência desse campo também exige prévia quando a ponte estiver habilitada: não permitir bypass por POST antigo. |
| `alerta_acao=confirmar` | Reenvia os campos originais, `alerta_token` e `alerta_confirmacao=1`; CSRF e token independentes. Somente então salva/ativa e programa se aplicável. |
| `alerta_token` | Assinado, TTL600s, ligado a sessão/operador, ação salvar/alternar, UUID/id/versão, nonce da operação nova, digest HMAC dos termos/catálogo/texto, público/evidências de consentimento e estado do expedidor. Sem telefone ou lista no payload. Token para alerta não é token de cotação/reserva. |

`alerta_previa` no contexto Jinja:

```json
{
  "titulo": "Combo Corte + Barba",
  "texto": "Texto gerado pelo servidor… [link individual de descadastro]…",
  "total_elegiveis": 12,
  "vai_enviar": true,
  "motivo": null,
  "codigo_motivo": null,
  "descadastro_personalizado": true,
  "texto_observacao": "Somente o link de descadastro será individual.",
  "token": "token opaco assinado",
  "validade_segundos": 600,
  "acao": "/admin/promocoes/salvar",
  "retorno": "/admin/promocoes?editar=7"
}
```

`texto` é a mensagem-modelo integral: a única substituição será o link individual; não exibir token real de um cliente. `total_elegiveis` conta telefones únicos, inteiros>=0, não a contagem bruta de cadastros. Lista/telefones/nomes de destinatários não são enviados ao navegador. `vai_enviar` significa programar fila, nunca entrega imediata. `codigo_motivo`: `publico_vazio`, `expedicao_desligada`, `ativacao_ja_registrada`, `tipo_nao_contemplado`, `oferta_vencida`, `sem_data_elegivel`, `descadastro_indisponivel` ou `sem_beneficio_efetivo`; `motivo` é texto em português gerado pelo servidor. Para esses casos, confirmar continua podendo ativar sem aviso e registra o motivo; o botão deve dizer isso.

Termos, nomes, benefício, seleção, estado, qualquer destinatário/consentimento do público ou expedição mudaram entre prévia/confirmar:409 HTML com `alerta_codigo=previa_desatualizada`, nova `alerta_previa` e valores originais preservados, **sem salvar, ativar ou enfileirar**. Expiração de token gera409 `previa_expirada`; adulteração/sessão divergente/ausência de aceite403; regra/formulário inválido400 e registro ausente404, preservando autorização atual. Nenhuma confirmação automática após409. Repetição da mesma operação já confirmada retorna o resultado existente, sem nova campanha; operação nova usa nonce persistente para impedir nova promoção por duplo clique. Sem JavaScript, os dois POSTs de prévia/confirmação funcionam em formulários normais.

Cancelar prévia é link interno somente leitura, calculado no servidor: nova promoção/lista -> `/admin/promocoes`; edição de id7 -> `/admin/promocoes?editar=7`; alternar -> painel com paginação validada. Não salva o rascunho. Nunca confiar em campo `next`/retorno do navegador.

Sucesso preserva303 para `/admin/promocoes?...` e GET do painel. Guardar na sessão **somente UUID opaco do resultado**, não mensagem/lista/contadores confiáveis. O painel carrega e autoriza esse resultado no banco. Contexto `alerta_resultado`:

```json
{
  "campanha_id": "uuid",
  "estado": "em_fila",
  "codigo_motivo": null,
  "titulo": "Promoção ativada; avisos programados",
  "detalhe": "A aceitação pela API será acompanhada abaixo.",
  "quantidades": {
    "planejados": 12, "pendentes": 12, "reservados": 0, "enviando": 0,
    "aceitos_api": 0, "rejeitados": 0, "incertos": 0, "cancelados": 0
  },
  "status_url": "/admin/promocoes/avisos/uuid/status"
}
```

GET proposto de `status_url`: admin/super_admin, UUIDvalidado,200 JSON desse DTO;401/403 sem permissão,404 desconhecida,503 dependência indisponível, `no-store`, sem mutação e sem PII. Nunca devolver traceback/erro Evolution bruto. Nenhuma rota adicionada nesta etapa. Polling opt-in só na seção visível, a cada5s enquanto há pendentes/reservados/enviando, interrompido ao sair/terminar; não alterar polling de notificações existente.

`planejados = pendentes + reservados + enviando + aceitos_api + rejeitados + incertos + cancelados`; pendentes incluem destinatários duráveis ainda não materializados, contados uma única vez. Excluídos antes da confirmação não entram em planejados. Os estados agregados são: `sem_aviso` (motivo explícito), `em_fila` (há trabalho não terminal), `concluida` (todos aceitos_api), `concluida_com_ocorrencias` (terminou com rejeitados/incertos/cancelados). Pode haver falhas enquanto ainda está `em_fila`: contadores devem permanecer visíveis. Mostrar “aceito pela API”, “falha”, “resultado incerto” e “cancelado”; não escrever “entregue” ou “lido”.

Chaves **propostas, não configuradas**: `app.state.promocoes_avisos=None` por padrão (ponte ausente mantém fluxo atual), e configuração específica do futuro adaptador `expedicao_habilitada=False` (prévia/status/descadastro funcionam, ativa sem programar e registra motivo). Não reutilizar `PROMOCOES_8003_AUTOMACOES` nem desbloquear robôs. Sem instalação das novas estruturas a ponte não deve ser habilitada; montagem futura exige validação de schema em leitura e autorização de migração/recriação próprias.

## Impactos e sequência de implementação após revisão

1. Decidir expiração operacional, captura de opt-in/posse/reinscrição e política de legado; montar estruturas opcionais e migração em rascunho. Novos módulos previstos: model/schema/serviço de campanha e preferências, formatter puro, endpoints de descadastro. Nada instalado automaticamente.
2. Integrar ambos os serviços/POSTs de ativação com prévia/confirmar, CSRF, marcador e nonce. Arquivos envolvidos: `promocao_admin_service.py`, `admin_promocoes.py` e novos serviços; templates `admin/promocoes.html`/`admin/alerta_promocao.html` pertencem ao Frontend. Não tocar agendamento/cotação/caixa/relatórios/snapshots financeiros para enviar marketing.
3. Materializador/worker promocional isolados reutilizando fila e transporte; descadastro precisa estar funcional antes de qualquer expedição. Frontend integra a prévia e resultado conforme contrato; revisão de operações concorrentes e de ausência de PII/segredos.
4. Testes SQLite/PostgreSQL descartáveis: dois ativadores, duplo clique/nonce, alteração de público/termos, lote reiniciado, revogação/pausa concorrentes antes/durante HTTP, crash antes/depois do envio, rollback do commit, permissões/CSRF/expiração, consentimento/troca de telefone, catálogo removido e modo desativado. HTTP Evolution somente simulado. Testes de integração/endpoints reais ainda necessários: esta etapa valida o desenho, não os implementa.
5. Revisão e autorização separadas para migração persistente, nova imagem8003 e qualquer teste real. Rollback seguro é desligar somente expedição/ponte mantendo supressões, campanhas e registros; nunca apagar histórico para reexpedir e nunca reverter garantias/financeiro das fases2/3. Não restaurar backup antigo por falha de WhatsApp.

## Prova isolada desta etapa

`tests/promotional_alert_proposal_support.py` modela somente fixtures do desenho (não models de aplicação), usa `RegraPromocao`, `registrar_envio` e `processar_proximo` existentes com SQLite temporário exclusivo (arquivo removido ao final) e transporte injetado. Demonstra texto, seleção, prévia assinada, confirmação, dedup, primeira ativação, descadastro e falhas pós-commit. Não implementa rotas/CSRF reais, geração de novo cadastro administrativo, materialização em lotes, agenda, opt-in real, webhook, entrega externa ou concorrência PostgreSQL. A prova usa validade fixa24h e não implementa ainda o teto de validade pelo fim da regra, o calendário completo de dias elegíveis nem a verificação de benefício efetivo contra preços do catálogo, a publicação HTTPS do descadastro nem a fronteira concorrente entre descadastro e HTTP; esses itens continuam no plano de implementação, sem alegação de validação pronta. Os resultados medidos serão acrescentados à coordenação; resultados anteriores de PostgreSQL permanecem separados.


Validação registrada em29/11/2026: comando `.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_promotions_alert_proposal.py -q`;26 testes em33.780s, OK. Primeira rodada:24 em31.274s, OK; reexecução após ampliar os cenários de pausa (não foram50 testes distintos). Nenhuma falha. Não foi executada rodada PostgreSQL nem teste de endpoints reais nesta proposta. Evidências completas e contrato ao Frontend constam na entrada final correspondente da coordenação.


## Contrato fechado para implementação isolada — ciclo de consentimento — 29/11/2026

Esta seção substitui os pontos em aberto de consentimento/reinscrição, validade e limites da proposta anterior. Atende ao parecer documental do Revisor. **É contrato de desenvolvimento, não habilitação de envio.** A aplicação8003 não recebe código/configuração deste ciclo. Mesmo com fila formada, expedição real e transporte real de verificação continuam desligados. Sua liberação depende de revisão, HTTPS público funcional e autorização operacional próprias.

### Consentimento e prova de posse

O login telefone+ano permanece com seu contrato atual. Não é prova de posse para marketing. O cliente pode agendar normalmente sem aderir a ofertas e sem verificar o número para esse fim.

1. A adesão ocorre na área autenticada do próprio cliente, por opção separada/desmarcada: “Quero receber avisos de promoções desta barbearia pelo WhatsApp. Posso cancelar a qualquer momento pelo link das mensagens ou nas minhas preferências.” Guardar versão literal do texto apresentado, aceite explícito, instante UTC, origem, UUID estável do titular e telefone canônico exato. Não aceitar opt-in por recepção/admin, importação, simples cadastro ou aniversário. Nenhum cliente legado é migrado para aceito.
2. Estados: `nao_autorizado`, `pendente_verificacao`, `ativo`, `revogado`. Clicar em aderir cria uma intenção e um desafio de posse, **não** autorização ativa. Público elegível exige estado ativo, prova concluída para o mesmo telefone/identidade, consentimento vigente e ausência de supressão. Os aliases do mesmo telefone não multiplicam mensagens. Prova de um cliente não transfere autorização a outro titular que use o mesmo número.
3. Código aleatório de6 dígitos, uso único, expiração em5min, hash HMAC com segredo de verificação dedicado e nonce aleatório. Vincular a cliente UUID, telefone persistido, sessão, versão do texto e geração de consentimento/supressão no instante da solicitação. Comparação constante; sem código em banco/log/URL/resposta da API. Prova descartável disponibiliza o código apenas ao chamador de testes para simular sua recepção.
4. Código vai apenas ao telefone persistido, por transporte de verificação separado das campanhas e explicitamente solicitado. Não aceitar número alternativo do formulário. Transporte injetado; eventual envio real do código também permanece proibido nesta etapa. O pedido de código não é adesão a publicidade. Reenvio substitui o código anterior.
5. Máximo5 erros por desafio, intervalo mínimo60s entre solicitações e3 desafios por hora por telefone canônico, inclusive aliases; contagem persistida e compartilhada entre workers. Complementar na implementação com3/h por titular e6/h por IP de origem confiável (HMAC temporário do IP, não confiar em X-Forwarded-For arbitrário). Expiração/erros/rate limit não podem ser desfeitos por rollback ao devolver erro HTTP. Respostas genéricas e sem enumerar clientes;429/Retry-After para limite, sem expor telefone completo. Verificação tem por finalidade posse no instante, não comprovação de identidade civil permanente.
6. Sucesso consome o desafio e ativa a preferência na mesma transação; repetição desse mesmo sucesso é idempotente somente enquanto sua geração continua válida. Revogação, troca de telefone ou identidade invalidam desafios anteriores e a prova antiga. Tentativa de cadastro/edição por funcionário não levanta supressão. UUID novo para cliente excluído/recriado; nunca reaproveitar autorização pelo ID numérico.
7. Troca de telefone cancela marketing pendente do anterior, revoga sua preferência e deixa o novo sem autorização. Oferecer nova adesão com nova prova. Não transferir consentimento por sufixo de busca nem normalização parcial. Validar ambiguidades/colisão de titular; até resolver, manter supressão e não enviar.

Contrato HTTP futuro para o Frontend (não montado):

| Operação | Entrada/saída |
| --- | --- |
| GET `/cliente/preferencias/ofertas` | Sessão do cliente, somente seu estado e telefone mascarado, texto/versionamento, CSRF; no-store. Nunca lista de destinatários. |
| POST `/cliente/preferencias/ofertas/verificar-posse` | `csrf_token`, `ofertas_aceite=1`, `ofertas_texto_versao`. Telefone/identidade obtidos no servidor.202 `{estado:pendente_verificacao, desafio_id, expira_em, reenvio_em}` sem código; sem transporte habilitado retorna indisponível, sem alegar envio. |
| POST `/cliente/preferencias/ofertas/confirmar-posse` | `csrf_token`, `desafio_id`, `codigo`;200 `{estado:ativo}` quando confirmado. Código/desafio inválido ou expirado:400 genérico; geração/telefone alterado409 exige nova intenção;429 para limite. Código nunca ecoado no HTML. |
| POST `/cliente/preferencias/ofertas` | `csrf_token`, `acao=revogar`. Revoga imediatamente, sem código nem condição de campanha. Resultado genérico/idempotente e303 para preferências. |

CSRF/cliente autenticado em todos esses POSTs; recusar operações de outro cliente. Manter consentimento e nova prova independentes do aceite de preço das Promoções. Atores administrativos não recebem uma função de “aceitar pelo cliente”. Nenhuma URL, campo de agendamento ou contrato de login existente foi alterado.

### Descadastro e reinscrição

GET `/ofertas/descadastro/{token}` continua somente leitura. POST com token opaco de256bits e CSRF da página revoga sem login/senha, por capacidade limitada a essa finalidade. Guarda apenas hash do token ligado a uma identidade estável do destino. Desconhecido, já revogado ou repetido não revela cadastro. O token não autoriza listar dados nem reinscrever. Um link antigo continua válido para revogar após reinscrição; não expirar silenciosamente links que acompanham mensagens expedidas.

Revogação é uma transação: incrementar geração quando mudar para revogado, registrar supressão do destino e invalidar desafios pendentes, cancelar marketing `pendente`/`reservado` em todas as campanhas/aliases e devolver confirmação. `enviando`, `aceito_api`, `incerto` e mensagens transacionais não são movidos para pendente. Nenhuma alteração em lembretes/agendamento/pagamento. Repetição não cria um novo envio nem exige telefone/nascimento.

Reinscrição exige **nova** caixa marcada/versão do texto e **novo** desafio concluído depois da revogação, inclusive para telefone previamente verificado. Desafio emitido antes de revogar não pode levantar supressão: comparar a geração sob lock. Só essa conclusão atômica pode retirar a supressão ativa e criar nova geração de consentimento. Não reabrir destinatários de campanhas antigas/cancelados/incertos; nova preferência só vale para primeiras ativações futuras. Cancelamento vence mesmo que exista outro cadastro com o mesmo número; novo alias não contorna a supressão.

### Rotação HMAC, retenção e acesso

Separar chaves de sessão/assinatura, OTP, índices HMAC de telefone e criptografia; nenhuma chave real criada ou alterada nesta etapa. Identidade da supressão é UUID permanente, não o hash de uma versão da chave.

- Índices propostos: `supressao_id`, `chave_versao`, `telefone_hmac`, UNIQUE(versão,HMAC). Durante rotação, consultar todas as versões ainda válidas, escrever índices da versão atual e completar aliases sem trocar o UUID. Usar a versão apenas como metadado, não modificar o telefone para “migrar”.
- Manter telefone canônico mínimo cifrado da supressão, com chave de dados separada, acesso restrito e sem exportação para a interface. Reindexar sob rotação em lote verificável usando essa cópia; token de descadastro referencia UUID, portanto continua funcionando. Chave de dados usa versionamento/recriptografia próprios. Os pacotes criptográficos já estão nas dependências; nenhuma instalação foi feita.
- Só retirar uma chave HMAC antiga após auditoria de100% das supressões e tokens vinculados alcançáveis pela nova versão. Se faltar a cópia canônica/cifra não puder ser aberta, **não descartar chave/índice antigo**: manter consulta compatível e expedição bloqueada para os casos não resolvidos. Não há como recuperar telefone de um hash; não mascarar essa lacuna com limpeza de histórico. Antes de instalar, testar rotação e reindexação concorrentes em ambos os bancos.
- Cópias de destino/texto por campanha/envio: acesso operacional mínimo ao worker/banco; UI administrativa vê agregados, sem listas de números. Reter até30 dias após estado terminal para suporte, depois remover cópias pessoais do destinatário/texto da campanha e da fila, preservando UUID/chaves de evento/estado/contadores/erro genérico e marca de conteúdo removido. Não apagar dedup nem permitir que materializador regrave um evento terminal sem conteúdo. `EnvioWhatsApp` atual possui campos não nulos: a futura limpeza precisa usar marcadores explícitos e ignorar terminais na rematerialização, sem alterar mensagens transacionais incidentalmente.
- Evidência de consentimento/revogação/posse e seus hashes:24 meses após revogação/substituição da preferência, com acesso restrito ao responsável autorizado. Prova de código expirada/consumida: apagar hash do código em24h; conservar somente metadados mínimos para rate limit/segurança por7dias. Não guardar código em claro. Não alterar essas retenções por exigência legal presumida: são limites operacionais deste contrato.
- Supressão mínima (UUID, índices versionados, canônico cifrado e hashes de descadastro que já acompanharam mensagens) não expira automaticamente, para evitar reativação por importação/alias e permitir links antigos. Revisão/remoção deliberada desse conjunto exige decisão própria, sem reinterpretar ausência como opt-in. Backups que contêm cópias pessoais seguem acesso restrito e ciclo máximo30dias; restauração precisa reaplicar supressões/revogações posteriores antes de qualquer worker, nunca restaurar uma autorização perdida. Implementação/purga/rotação ainda não disponíveis na aplicação.

### Validade, janela e volume — política1

| Regra | Valor fechado |
| --- | --- |
| Validade operacional | Da primeira ativação até o menor entre ativação+24h e fim da regra, às23:59:59.999999 em America/Sao_Paulo. Guardar expiração UTC; nunca renovar por pausa, reexecução, falha, janela fechada ou reenfileiramento. |
| Janela de marketing | Todos os dias,09:00 inclusive até19:00 exclusivo, America/Sao_Paulo; revalidar antes de cada tentativa. Datas/horários da promoção são do atendimento, não da expedição. |
| Fora da janela | Aguardar próximo09:00 somente se anterior à expiração. Sem janela restante, cancelar com motivo `campanha_expirada`/`sem_janela_valida`, sem disparo retroativo ou prorrogação. |
| Público por campanha | Até1000 destinos únicos verificados/consentidos. Acima disso, não truncar nem selecionar silenciosamente: `publico_excedido`, prévia explica e permite ativar sem aviso; fracionar exigirá novo desenho/aprovação. |
| Materialização | Até100 destinatários por transação retomável, UNIQUE por campanha/destino; audiência já congelada no commit, sem incluir novos opt-ins depois. |
| Expedição | Até25 tentativas por ciclo de60s,1 HTTP promocional simultâneo global, intervalo mínimo2s entre inícios e100 inícios por hora móvel global, incluindo retentativas. São limites internos conservadores, não cotas garantidas da Evolution. |
| Concorrência e recuperação | Lease global do expedidor120s, renovação15s; reserva individual com token. Worker que perdeu lease não inicia outro HTTP. Morte após iniciar gera incerto; não usar expiração de lease para repetir envio possivelmente aceito. |
| Retentativas | Máximo3, apenas falha comprovadamente anterior ao envio;60s/120s, ajustadas à próxima janela e à validade. Rejeição/resultado incerto não repetem automaticamente. Credencial inválida pausa expedição para revisão, sem desfazer promoção. |

Os limites por hora/intervalo/lease serão persistidos e compartilhados; não manter contadores só em memória nem multiplicar limite por processo. A prova atual verifica funções de janela/validade/limite de lote e público; não implementa materializador, contador global/hora, espaçamento real ou renovação de lease. Nada está ativo em8003.

Frontend mantém contrato anterior de prévia/409/303. Acrescentar na prévia `politica_versao=1`, `expira_em`, `janela_envio` (inicio09:00/fim_exclusivo19:00/fusoAmerica/Sao_Paulo), `limite_publico=1000` e motivos `publico_excedido`, `sem_janela_valida`, `descadastro_indisponivel`. Contagem inclui apenas verificados e consentidos. `vai_enviar` significa fila sujeita a essa validade, não garantia de recebimento. Confirmar público0/off/sem infraestrutura continua podendo ativar sem aviso, com motivo claro; primeiro evento fica consumido e não reaparece ao habilitar serviço. Qualquer política alterada invalida token da prévia e exige novo clique após409. Não ligar telas a endpoints inexistentes nesta entrega.

### Fronteira concorrente e bloqueio por HTTPS

Ordem futura única antes de mutações de campanha: mutex de marketing -> promoção/campanha -> preferência/supressão -> envio. Na prova, mutex transacional PostgreSQL `(184556,7301)` e linha de controle SQLite serializam a revalidação/`marcar_envio_iniciado`, pausa e revogação. Reserva curta da fila termina antes de disputar esse mutex, sem manter lock de envio aguardando preferência. Transação nunca fica aberta durante HTTP. Integração real terá de obedecer também ao mutex existente do CRUD, sem inverter ordens; não foi conectada aos serviços ativos.

- Revogar/pausar confirma primeiro: cancela pendentes/reservados, worker posterior não passa pela validação/marcação e não chama transporte.
- Worker confirma `enviando` primeiro: revogação/pausa conclui sem aguardar HTTP e cancela o que ainda não iniciou. A tentativa em andamento pode chegar (há janela entre esse commit e HTTP); conservar o resultado efetivo, inclusive incerto. Não mover esse evento para pendente após reinscrição/reativação. As duas ordens têm testes com locks reais PostgreSQL observados em `pg_locks`.

**Gate obrigatório, ainda fechado:** antes de qualquer expedição real, verificar domínio público HTTPS com certificado válido, página de confirmação sem efeitos de GET/scanner, POST funcional/idempotente que revoga no banco e cancela fila, CSRF, link antigo após reinscrição, nenhum recurso de terceiros, no-store/no-referrer e ausência do token em logs de proxy/aplicação/erros/analytics. Revisar redirects sem vazar token. Guardar evidência da verificação e fingerprint da URL/configuração; mudança invalida aprovação. Status não pode chamar a própria URL para fingir prova de publicação. `.example`, loopback e endereço LAN da8003 não satisfazem esse gate.

A fixture usa `https_validado=False` e `expedicao=False` por padrão; os testes apenas simulam evidência para exercitar a fila. **Nenhum HTTPS público foi validado nesta entrega** e nenhum pedido de OTP ou marketing real foi enviado. As rotas de preferência/descadastro, criptografia/purga, validação pública, lote e montagem na aplicação permanecem para implementação/revisão posteriores; a expedição real continua desativada.


### Evidências do fechamento do ciclo

Comandos: `.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_promotions_alert_lifecycle.py -q` e `.\.venv\compat311\Scripts\python.exe -X utf8 -B tests/run_promotions_alert_lifecycle_postgresql.py`. Rodadas finais: **21 SQLite em27.957s;21 PostgreSQL em59.548s;ambas OK**. Rodadas iniciais:21/27.848s e21/58.954s, OK; repetidas após explicitar/assegurar estado pendente na fixture. Nenhuma falha. PostgreSQL15.18 descartável em tmpfs/loopback, container removido a cada rodada. Quatro ordens de corrida observadas com locks reais PostgreSQL; resultado incerto explícito e recuperação de worker interrompido sem reenvio.

A prova exerce o contrato em fixtures, não endpoints de produção: código recebido só pelo chamador de testes, HTTPS simulado e transporte AsyncMock. Janela/validade/cap testados como políticas puras; materializador/lease/cotas compartilhadas/purga/rotação/HTTPS público continuam não implementados/não validados nesta prova. A emissão real segue bloqueada. Os26 testes SQLite da proposta anterior permanecem históricos, sem reexecução nesta entrega. Detalhes/limitações na última entrada de fechamento do ciclo na coordenação.
