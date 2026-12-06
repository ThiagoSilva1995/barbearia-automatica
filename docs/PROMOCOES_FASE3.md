# Promoções — contrato do caixa e dos relatórios (Fase 3)

Contrato Backend local de 29/11/2026. Execução exclusivamente em aplicações ASGI de teste, SQLite/PostgreSQL descartáveis e integrações simuladas. A entrega não instala nem ativa o módulo. O Frontend mantém a apresentação em seus arquivos reservados.

## Montagem e seleção

A aplicação de teste fornece `app.state.promocoes` da Fase 2 e `app.state.promocoes_caixa = CaixaPromocoes(chave_propria_do_teste)`, além do router opcional `app/routers/promocoes_caixa.py`. As duas estruturas opcionais precisam existir no banco descartável. Não há registro em `main.py`, `local_dev.py` ou import na Base normal. A ausência do objeto do caixa preserva pagamento legado; o header não ativa o recurso. A presença do caixa sem a Fase 2 recusa pagamento/exclusão em vez de operar parcialmente.

Contextos HTML: `exibir_promocoes_pagamento` em confirmar_pagamento e `exibir_promocoes_relatorio` em estatisticas. Ambos falsos por padrão. São os nomes já preparados pelo Frontend. O Backend não conecta automaticamente o JavaScript de preparação visual; a integração e o teste de navegador cabem ao Frontend após a liberação.

## Cotação autenticada

`GET /api/agendamentos/{agendamento_id}/promocoes-caixa` exige sessão de `admin`, `super_admin` ou `recepcao`. Não é consulta pública. Sucesso 200/`Cache-Control: no-store`; módulo ausente 404, reserva ausente 404, seleção/estoque/motivo inválidos 422, retirada sem permissão 403, indisponibilidade interna 503. A dependência de autenticação mantém os códigos 401/403 existentes.

Query:

- `servico_ids` repetido: seleção atual dos serviços (ex.: `servico_ids=1&servico_ids=2`). IDs presentes prevalecem, inclusive com o indicador abaixo.
- `servicos_explicitos`: `0` (padrão) ou `1`. Enviar `1` sempre que a consulta representar a seleção atual da tela. Com `1` e nenhum `servico_ids`, a seleção é explicitamente vazia (apenas produtos). Sem IDs e sem o indicador, ou com `0`, preserva o fallback para os serviços da reserva. `servico_ids=` não representa lista vazia: é entrada inválida422. Este indicador pertence somente ao GET, não é autorização de retirada e não deve ser adicionado ao POST.
- `produtos_qtd`: objeto JSON com ID textual e quantidade inteira (ex.: `{"1":2,"3":1}`). Enviar `{}` quando não houver produtos. Omitir na consulta usa as associações existentes da reserva; omitir no POST da API significa nenhum produto, como antes. Não omitir na ponte do caixa.
- `retirada_garantia`: `0` (padrão) ou `1`.
- `motivo_retirada`: texto; obrigatório após strip quando retirada=1, máximo de 500 caracteres. `URLSearchParams` codifica o texto na consulta.

Para cotar apenas produtos: `?servicos_explicitos=1&produtos_qtd=%7B%221%22%3A2%7D` (objeto `{"1":2}` codificado com URLSearchParams), sem chaves servico_ids. Sem snapshot é permitido; com garantia deve enviar também retirada_garantia=1 e motivo_retirada, exigindo admin/super_admin. Manter garantia com serviços originais desmarcados continua422; recepção tentando retirá-la continua403; motivo obrigatório. A omissão dos serviços no GET não altera a reserva. Após aceite, o POST HTML mantém a ausência do campo servico para a lista vazia, os produtos/quantidades atuais e os campos de cotação/aceite/retirada. A API de pagamento conserva seu contrato de lista servico_ids obrigatória: este ajuste não amplia o POST REST.

O Frontend deve retirar somente o bloqueio genérico de seleção vazia, consultar a seleção explícita e apresentar a recusa do servidor se a garantia deva permanecer. Não inferir retirada a partir de uma lista vazia. Garantia, papéis, motivo, estoque e aceite continuam revalidados no pagamento.

Quantidades não aceitam frações, negativos, booleanos, IDs duplicados ou aliases duplicados como `1` e `01`. Zero não compõe o pagamento. IDs/quantidades limitados a inteiro de 32 bits positivo/não negativo. Estoque insuficiente recusa a seleção. O servidor lê preço, estoque, reserva, snapshot e regras; não recebe valores monetários calculados pelo navegador.

DTO de sucesso:

```json
{
  "moeda": "BRL",
  "agendamento_id": 1,
  "data": "2030-01-02",
  "hora": "09:00:00",
  "barbeiro": 1,
  "bruto": "80.00",
  "desconto": "40.00",
  "liquido": "40.00",
  "total_servicos": "40.00",
  "total_produtos": "0.00",
  "itens": [{"tipo":"SERVICO","id":1,"nome":"Corte","quantidade":1,"preco_unitario":"80.00","bruto":"80.00","desconto":"40.00","liquido":"40.00"}],
  "aplicacoes": [{"id":1,"chave":"uuid","versao":1,"titulo":"Preço garantido na reserva","tipo_alvo":"SERVICO","origem":"GARANTIDA","itens":[["SERVICO",1]],"bruto":"80.00","desconto":"40.00","liquido":"40.00"}],
  "garantia": {"snapshot_id":"uuid","revisao":1,"bruto_reservado":"80.00","desconto_reservado":"40.00","liquido_reservado":"40.00","servico_ids":[1],"data":"2030-01-02","hora":"09:00:00","barbeiro":1},
  "retirada_garantia": false,
  "pode_retirar_garantia": true,
  "caixa_cotacao": "token_assinado",
  "validade_segundos": 600
}
```

`aplicacoes` contém as ofertas efetivamente escolhidas, cada uma com `id`, `chave`, `versao`, `titulo`, `tipo_alvo`, `origem` (`VIGENTE` ou `GARANTIDA`), `itens` (pares tipo/ID), `bruto`, `desconto`, `liquido`. `garantia` é null em reserva sem snapshot. Pode haver garantia mesmo se uma oferta vigente melhor vencer. `pode_retirar_garantia` informa o papel, não a existência da garantia.

Na preparação visual já existente, `servicos`/`produtos` do resumo em centavos representam bruto por categoria, pois somam o subtotal. O adaptador deve somar `itens[].bruto` por tipo para esses dois campos; `total_servicos`/`total_produtos` do DTO são líquidos. Mapear `subtotal=bruto`, `total=liquido` e `desconto=desconto`. A presença de `garantia` não significa que ela venceu: derive `aplicada` das aplicações de origem GARANTIDA; uma oferta atual melhor pode vencer com a garantia ainda preservada. Converter strings para centavos com exatidão e recusar valores fora da capacidade do componente; não arredondar silenciosamente com parseFloat.

Todos os valores monetários são strings decimais de duas casas. O navegador deve formatar para exibição sem recalcular a decisão comercial. Descartar resposta atrasada quando a seleção mudar; bloquear confirmação enquanto carrega/falha. Nova seleção, retirada ou motivo exigem nova cotação.

## Aceite e pagamento

HTML mantém `POST /confirmar-pagamento/{id}` e os campos atuais `servico`, `produto_id`, `quantidade`, `retorno_data`, `retorno_barbeiro`. Acrescentar:

- `caixa_cotacao`: token da última cotação mostrada.
- `caixa_aceite=1`: somente após confirmação explícita dos termos exibidos.
- `retirada_garantia=0|1`, `motivo_retirada` quando retirada.

API mantém `POST /api/agendamentos/{id}/pagar`, os parâmetros query `servico_ids` e `produtos_qtd`, e o schema de sucesso `AgendamentoResponse` existente. Headers adicionais:

- `X-Promocoes-Caixa-Cotacao`: token.
- `X-Promocoes-Caixa-Aceite: 1`.
- `X-Promocoes-Retirada-Garantia: 0|1`.
- `X-Promocoes-Motivo-Retirada`: motivo codificado com `encodeURIComponent` (percent-encoding UTF-8), para não depender de caracteres não ASCII no transporte de headers. Limite efetivo de 500 caracteres após decodificar/strip.

Nunca enviar operador/perfil como prova de autorização: são obtidos exclusivamente da sessão e copiados para o registro financeiro. Só admin/super_admin retiram garantia; recepção pode pagar normalmente. Retirada exige snapshot existente e motivo. O motivo também integra a cotação; alterá-lo exige novo aceite. Retirar a garantia não desabilita ofertas vigentes elegíveis.

Revalidação executada sob locks no servidor. Token expira após 600 segundos e vincula ator, nonce da sessão, origem/contexto, revisão da garantia, seleção, duração, catálogo, estoque solicitado e todas as regras candidatas elegíveis. Mudanças relevantes, token ausente/adulterado/expirado ou falta de aceite retornam:

```json
{"codigo":"cotacao_caixa_desatualizada","mensagem":"Confira os valores atualizados do caixa e confirme novamente.","cotacao":{"caixa_cotacao":"novo_token","liquido":"40.00"}}
```

HTTP 409/no-store. `cotacao` é o DTO completo de sucesso, abreviado no exemplo. Não há `Location` ou `destino`. Preservar seleção e mostrar os novos termos; limpar aceite e exigir outro clique explícito. Não repetir POST automaticamente. O 409 preserva reserva, snapshot anterior, estoque e histórico financeiro. Uma regra elegível alterada invalida o aceite mesmo se o líquido continuar igual; regras sem relação com a seleção não entram no fingerprint. Garantia comercial continua preservada.

Retirada não autorizada: 403/no-store com `codigo=retirada_garantia_negada` e `mensagem`. Demais erros de domínio preservam os retornos existentes (HTML303 ou envelope opt-in abaixo; API400). Sessão inválida é tratada pela autenticação existente. Não converter indisponibilidade ou erro em sucesso visual.

### Navegação HTML opt-in

O POST HTML pode enviar `X-Promocoes-Resposta: destino-v1` com `fetch` usando `redirect: 'error'`. Sucesso OU erro legado de formulário responde 200/no-store com `{"codigo":"navegar","destino":"/caminho-interno?..."}`, sem Location. Validar destino interno/mesma origem e navegar uma única vez. O destino de sucesso é Agenda com filtros de retorno; erro é confirmar_pagamento com mensagem e retorno preservado. O envelope indica navegação, não comprova pagamento. Sessão administrativa expirada no POST opt-in retorna 401, sem Location; oferecer login sem reenviar. O 409 e o 403 estruturados continuam na tela. Sem header exato ou módulo ausente o formulário conserva 303. API não usa esse envelope.

## Garantia, cálculo e congelamento

A garantia conserva o líquido do conjunto de serviços do snapshot, inclusive uma reserva originalmente sem desconto. Independe da existência/estado atual da promoção. O conjunto original deve permanecer selecionado ao manter a garantia; serviços adicionais são permitidos. Remover componentes exige retirada autorizada. Contexto divergente do snapshot (data/hora/profissional) recusa pagamento: corrigir a reserva pelos fluxos da Fase 2 antes de pagar.

O motor Decimal escolhe o menor preço elegível entre garantia e ofertas atuais, sem empilhar descontos sobre os mesmos itens. Produtos usam dia/hora/profissional do atendimento, não o instante atual do pagamento. Percentual é aplicado sobre a linha completa de quantidade, HALF_UP; combos usam o rateio já validado do motor. Exemplo: 3 unidades de R$0,05 com 50% resultam em bruto0,15, desconto0,08 e líquido0,07.

Bruto financeiro é preço do catálogo no pagamento × quantidade. Se a reserva era bruto80/líquido40 e o catálogo subiu a200, o pagamento registra bruto200/desconto160/líquido40. Os valores originais80/40 continuam copiados em `promocoes_detalhes.garantia`; não confundir desconto financeiro atual com desconto original da oferta.

Pagamento, flags, serviços/duração, produtos, baixa de estoque, cabeçalho e itens financeiros são gravados na mesma transação/commit. Falha de qualquer INSERT reverte o conjunto. Mutex de Promoções precede locks de reserva/profissional/catálogo/estoque. Segundo pagamento, inclusive concorrente, é recusado e não baixa estoque novamente.

Na BaseFinanceira opcional: `PagamentoRegistrado.valor_bruto`, `desconto_total`, totais existentes agora líquidos e `promocoes_detalhes`; itens preservam `preco_unitario`, `quantidade`, `subtotal` bruto e acrescentam `desconto`, `valor_liquido`. Validações ORM conferem bruto−desconto=líquido e somas. Escritor legado deriva desconto zero. Composição das ofertas, garantia, retirada/motivo, operador/perfil são copiados. Imutabilidade é pelo escritor/eventos ORM; não protege SQL direto ou alteração in-place de JSON por código arbitrário.

## Relatórios para o Frontend

Não foi criada API pública de relatório. O contexto Jinja `financeiro` de estatisticas mantém os campos anteriores e Decimal exato:

- `financeiro.periodo|semana|mes.registrado.total`: líquido efetivamente pago e congelado; `.servicos`, `.produtos`, `.atendimentos` preservados.
- `.estimado`: valor recalculado do catálogo para pagamentos antigos sem registro; rotular sempre “Estimativa legada”.
- `.total`: soma das duas origens; identificar que inclui estimativas.
- `financeiro.barbeiros`: mesmos campos por profissional; parcelas registradas de serviços agora líquidas, estimadas continuam separadas.
- Apenas no modo caixa: `financeiro.promocoes[periodo|semana|mes].registrado.{bruto,desconto,liquido}`. `.estimado.{valor_estimado,desconto_conhecido:false}`. Não inventar bruto/desconto histórico onde não existe registro.

Não usar floats de compatibilidade do contexto para apresentar valores exatos. Alterar/pausar/excluir oferta ou alterar catálogo depois do pagamento não muda o registrado. Valores congelados não dependem do snapshot vivo de Promoções para somar o relatório.

## Catálogo e impedimentos para instalação persistente

Guardas opt-in conectadas às rotas ativas de excluir serviço, produto e barbeiro quando as duas fases estão montadas: vínculo com atendimento futuro (inclusive snapshot vigente) impede exclusão; sem futuro, vínculos promocionais são removidos e regras afetadas ficam pausadas/pendentes de revisão. A verificação e reserva compartilham o mutex. Valor financeiro passado é copiado e não desaparece com exclusão de serviço. Os métodos HTTP legados dessas rotas foram preservados, sem refatoração de catálogo.

Antes de qualquer instalação persistente: revisar todos os escritores/exclusores, ativar as guardas junto das duas fases e validar o catálogo/bancos reais com autorização específica. Métodos diretos de `admin_service.excluir_servico/excluir_produto` e router antigo não registrado não recebem automaticamente o opt-in da requisição; não reativá-los ou expô-los sem integração. Barbeiro com referências passadas permanece limitado pela FK não anulável de Agendamento/relacionamento existente; não apagar agendamentos/histórico para forçar remoção. Arquivamento de profissional exige tarefa própria.

`migrar_historico_financeiro.py` é somente rascunho de criação nova com as colunas da Fase3. Não faz ALTER/backfill de tabelas financeiras existentes: implantação em banco com estrutura anterior exige migração dedicada, backup, testes e autorização, preservando os pagamentos anteriores. Não executar o rascunho como upgrade. Não remover histórico para reverter schema; rollback de instalação persistente precisa de plano específico. Nenhuma instalação persistente está autorizada nesta entrega. Desligar somente o caixa preserva deliberadamente o cálculo legado e não é um rollback comercial seguro quando já existem reservas garantidas: a instalação futura deverá tratar ativação conjunta das fases/guardas e manutenção do pagamento garantido durante qualquer reversão. Essa operação persistente continua bloqueada até plano e autorização específicos. As rotas de exclusão do catálogo ainda usam GET legado; as guardas de vínculo não substituem uma futura mudança autorizada para POST/CSRF.

Resultados executados são registrados por acréscimo na coordenação, separados das evidências históricas. Frontend deve validar navegador com rotas/serviços reais em ASGI descartável, incluindo409, novo aceite,401/403, retirada auditada, filtros/uma navegação, modo desligado e relatório por origem. Revisor deve conferir antes de encerrar a fase.
