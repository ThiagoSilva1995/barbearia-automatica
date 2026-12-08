# Área do Cliente — contrato liberado para o redesign, Fase 1

06/12/2026. Conferido no código local, branch `preparacao/ambiente-seguro`. Plano e parecer do Revisor no final de `docs/COORDENACAO_AGENTES.md`. Nenhuma regra de negócio alterada nesta fase.

## 1. Contratos existentes e liberados

A aplicação usa sessão por cookie. Manter `credentials: same-origin`, URLs, campos, IDs e seletores existentes. Página HTML sem sessão normalmente devolve 303 para `/cliente`; consultas JSON usam 401 com `detail`. Não interpretar HTML de login como JSON. Login e cadastro são formulários HTML, não APIs JSON.

### Acesso e cadastro

| Operação | Entrada atual | Resposta atual |
| --- | --- | --- |
| GET `/cliente` | Query opcional de mensagens | 200 HTML `cliente/acesso.html` |
| POST `/cliente/acessar` | Form `telefone`, `data_nascimento` **ano com 4 dígitos ASCII**, ex. `2000` | Cliente único: 303 `/cliente/meus-agendamentos`; telefone inexistente: **200 HTML `cliente/cadastro.html`**, com telefone e ano; inválido/ano errado/ambiguidade: 303 `/cliente?erro=...` |
| POST `/cliente/cadastrar` | Form `nome`, `telefone`, `data_nascimento` **completa `YYYY-MM-DD`** | Sucesso: cria cadastro, autentica e 303 `/cliente/agendar`; erro/duplicidade: 303 `/cliente?erro=...` |
| GET `/cliente/sair` | Sessão atual | Limpa a sessão do cliente e 303 `/cliente` |

Fontes: `cliente_publico.area_cliente_acessar/area_cliente_cadastrar` e `core/cliente_auth.py`. Nome não vazio, até 100 caracteres; cadastro exige data válida a partir de 1900 e não futura. Ano de login admite 1000 até o ano atual, mas não aceita data completa nesse campo. Cadastro armazena telefone normalizado com DDI 55, recusa variantes duplicadas e não concede acesso a um cadastro já existente por tentar cadastrá-lo novamente. Login aceita DDD nacional de 10/11 dígitos e DDI 55 com 12/13; não usar fragmentos do telefone. A normalização de cadastro tem variantes adicionais (0055/0), sem promessa de que todas sejam aceitas no login.

Sessão autenticada exige `cliente_autenticado=true` e `cliente_id` inteiro positivo; também guarda `cliente_nome`. Não criar sessão no JavaScript. O campo HTML `redirect`, quando presente, não é consumido pelo login atual: não prometer retorno automático à fila ou à etapa anterior. O ano conhecido do primeiro acesso não permite inventar dia/mês; manter a continuação do cadastro e pedir a data completa.

### Catálogo e consulta de horários individuais

GET `/cliente/agendar?data=YYYY-MM-DD&barbeiro=ID&servico=ID&servico=OUTRO_ID&hora=HH:MM` retorna **200 HTML completo**, não JSON. Os serviços são parâmetros repetidos, não CSV. `hora` é opcional e mantém a seleção visual. Sem sessão: 303 `/cliente`.

Contexto atual: `cliente`, `barbeiros`, `servicos`, `horarios_livres`, `data_selecionada`, `barbeiro_selecionado`, `hoje`, `duracao_total`, `servicos_selecionados_ids`, `hora_selecionada`, mensagens e flags `exibir_promocoes_cliente`/`exibir_familia`, além de `dependentes_cliente` quando aplicável. Dia padrão e `hoje` usam `America/Sao_Paulo`. Data inválida no GET cai para hoje; não depender disso para navegação. Não enviar profissional inválido/não numérico: esse GET não tem o mesmo tratamento de validação das consultas tipadas JSON.

O consumidor atual faz `fetch`, extrai `#container-horarios` e `#contador-horarios`, e preserva o formulário. Manter esses IDs, `name=hora` nos radios e `name=servico` nos serviços. Recalcular ao mudar data/profissional/serviços, limpar horário/cotação incompatíveis e descartar respostas antigas. O servidor recalcula duração/expediente/bloqueios/conflitos na confirmação; slot exibido não é reserva.

GET tolera profissional ausente para a consulta, mas o POST exige **ID concreto**. A opção “Qualquer disponível” não tem contrato de confirmação atual e fica fora da Fase 1. Não inventar ID especial/zero nem escolher profissional silenciosamente.

O catálogo atual possui `id`, `nome`, `descricao`, `preco`, `duracao_minutos`, `ativo`. **Não possui categoria nem foto.** O GET atual seleciona todos os serviços e profissionais; não filtra `Servico.ativo`. `Barbeiro` não possui campo `ativo`. Não transformar essas lacunas em nova regra apenas na interface.

### Cotação individual

GET `/cliente/promocoes-aplicaveis`, autenticado, com query `data`, `barbeiro`, `servico` repetido e `hora` opcional. Em edição, acrescentar `agendamento_id` próprio. `fila_id` existe para o fluxo de fila e não substitui campos do agendamento comum.

Retorno 200 JSON, `Cache-Control: no-store`:

- `moeda`, `estimativa`, `selecao` (`cliente`, `barbeiro`, `data`, `hora`, `servico`), `agendamento_id`, `fila_id`, `garantia_preservada`;
- `bruto`, `desconto`, `liquido`: strings decimais de duas casas; `itens` e `aplicacoes` com os detalhes;
- `cotacao_id`, `cotacao_token`, `expira_em`. Sem hora: estimativa, token/id/prazo nulos. Uma soma da grade deve ser identificada como estimativa, nunca valor pago ou garantia.

Fonte: `promocoes_consulta.consultar` e `PromocoesAgendamento.cotar`. Módulo desmontado: 404; sessão ausente: 401; seleção inválida: 422; reserva de outro cliente/inexistente: 404; falha de consulta: 503. `detail` pode ser texto ou lista de validação. Consulta de preço não garante disponibilidade do horário.

### Confirmação individual e remarcação

POST `/cliente/agendar/confirmar`: formulário `data` (`YYYY-MM-DD`), `barbeiro` (ID), `servico` repetido e `hora` (`HH:MM`). O titular vem da sessão. Com Promoções, enviar `promocoes_cotacao=<cotacao_token>` e `promocoes_aceite="1"`. Servidor revalida e grava reserva e snapshot juntos.

- HTML legado: 303 para `/cliente/meus-agendamentos?msg=...`; erros retornam 303 `/cliente/agendar?erro=...`.
- Fetch promocional opt-in com header **`X-Promocoes-Resposta: destino-v1`** e Promoções montadas: 200 JSON `{codigo:"navegar", destino:"/caminho-interno?..."}` tanto para destinos de sucesso quanto erro de negócio. Navegar somente para destino interno validado. O consumidor usa `redirect: error` para não seguir um 303 inesperado silenciosamente.
- Sessão expirada nesse opt-in pode resultar em 200 com destino `/cliente`; tratar navegação para novo acesso. Consultas JSON continuam 401.
- Cotação ausente, expirada ou alterada: 409 JSON descrito abaixo, sem reserva parcial. Token dura 600s e é vinculado à sessão/seleção/termos, não é uma senha ou prova de disponibilidade.

GET `/cliente/editar/{agendamento_id}` retorna HTML apenas para reserva própria, futura e não paga; bloqueios retornam 303 para Meus agendamentos. Contexto inclui `agendamento`, `barbeiros`, `servicos`, `horarios_sugeridos`, `servicos_atuais_ids` e flags de Promoções. POST na mesma URL usa `barbeiro`, `data`, `hora`, `servico` repetido e, quando necessário, cotação/aceite. O horário original é revalidado no POST: não editar se passou enquanto a tela estava aberta.

GET `/cliente/editar/{id}/horarios-disponiveis`: query `data`, `barbeiro`, `servico` repetido; 200 JSON com `agendamento_id`, `data`, `barbeiro_id`, `servico_ids`, `duracao_minutos`, `passo_minutos=10`, `buffer_minutos=10`, `horarios_disponiveis`. 401 sem sessão, 404 sem posse/referência, 409 pago/passado, 422 entrada inválida, 500 falha de consulta. Exclusão da própria reserva e exceção de buffer para irmãos do grupo já são tratadas no servidor.

A cotação de edição usa `agendamento_id`. Mesma seleção mantém o snapshot/garantia e pode ser salva sem token novo, como hoje. Mudança material exige novo aceite; revisar `garantia_preservada` e o 409 do servidor. Não reprificar uma reserva pela soma do catálogo atual. Remarcação de um integrante não modifica automaticamente os demais.

### Família

Flag `exibir_familia` controla a montagem visual; não presumir todos os routers montados apenas por haver arquivo.

- GET `/cliente/dependentes`: lista própria; POST `/cliente/dependentes`: `nome`, `parentesco` e `data_nascimento` opcional; POST `/cliente/dependentes/{id}/remover`: desativa somente dependente próprio. Corpo JSON ou formulário. Até 10 dependentes ativos; não trocar essas rotas/métodos nesta fase.
- GET `/cliente/agendar/horarios-grupo`: query `data`, `barbeiro_id`, `modo=mesmo_barbeiro|individual`, `servico_ids` repetido com um bloco CSV por pessoa (ex. `servico_ids=1,2&servico_ids=3`) ou `duracoes` repetidas. Preferir IDs para duração do servidor. `duracoes` devem estar em 1..720.
- Sequência: JSON `modo`, `data`, `barbeiro_id`, `duracoes`, `duracao_total`, `horarios`, sendo cada entrada `{hora_inicio, horarios:["HH:MM",...], duracao_total}`. Modo individual: JSON `modo`, `data`, `barbeiro_id`, `duracao`, `horarios:["HH:MM",...]`; consultar para cada profissional/seleção. 401 sem sessão; 404 profissional/serviço inexistente; 422 entrada/intervalo inválidos. Não é reserva.
- POST `/cliente/agendar/grupo/cotacao`: JSON `participantes:[{dependente_id ou nome_avulso, barbeiro_id, data, hora, servico_ids:[...]}]`; `dependente_id` pode ser nulo para o titular. Titular vem da sessão; não enviar um cliente arbitrário. Form também aceita `participantes_json` ou `participantes` como JSON em string.
- 200: `grupo=true`, `moeda`, `estimativa=false`, `cliente_id`, `itens`, `bruto`, `desconto`, `liquido`, `cotacao_token`, `expira_em`. `itens` representa pessoas: cada item tem `ordem`, `dependente_id`, `nome_atendido`, `selecao`, seus próprios `itens` de serviços, `aplicacoes` e valores individuais. Strings de duas casas, soma em Decimal pelo servidor.
- POST `/cliente/agendar/grupo/confirmar`: mesmo corpo, acrescentando `promocoes_cotacao` e `promocoes_aceite="1"`. Entre 1 e 6 participantes, sem repetir dependente. Não há campo `modo` obrigatório na criação; a seleção expressa os horários e profissionais.
- 201 JSON `{ok:true,grupo_id,itens,redirect_url}` para fetch/JSON; 303 HTML no transporte legado. 409 de cotação pede nova confirmação. Entrada/conflito: 400 `{ok:false,erro:...}` no transporte JSON. Sessão expirada: 401 `{ok:false,detail:...}` para JSON ou 303 HTML. Cotação com módulo desligado: 404; criação desligada preserva caminho legado sem snapshot.
- Grupo, reservas, vínculos e snapshots por atendimento são atômicos. Conflito/falha não pode deixar parte do grupo gravada. Duas modalidades: sequência no mesmo profissional e horários/profissionais independentes. Sem intervalo entre irmãos em sequência; regras contra terceiros continuam as mesmas.

### Tratamento de 409 e concorrência de interface

409 de preço individual ou Família: `{codigo:"cotacao_desatualizada", mensagem:"...", cotacao:{...termos atualizados...}}`.

1. Manter serviços, titular/dependentes, profissional, data e horários no estado da tela; não reconstruir um formulário vazio.
2. Confirmar que a resposta corresponde à seleção ainda atual (contador/revisão ou AbortController). Não aplicar resposta antiga após mudar etapa, filtros, data ou modo.
3. Invalidar token/aceite anterior, atualizar resumo com os termos recebidos, informar a mudança e mover foco ao aviso. Aguardar outro clique explícito. Não repetir POST automaticamente.
4. Se a seleção mudou ou não houver mais horário válido, consultar novamente. 409 de edição bloqueada (`detail`), pago/passado ou oferta expirada não tem necessariamente `cotacao`; não usar o mesmo tratamento cegamente.
5. Impedir envio duplo e tratar resultado de transporte incerto consultando Meus agendamentos antes de reenviar. Voltar/recarregar precisa revalidar token e disponibilidade; não guardar cotação em localStorage como garantia duradoura.

### Cancelamento com CSRF

GET `/cliente/cancelar/{agendamento_id}`: autenticação/posse e não pago; 200 HTML `confirmar_exclusao.html` **sem exclusão**. Fornece `acao`, `cancelar_url`, `titulo`, `descricao`, `csrf_token`, `campos_retorno` e `base_template=cliente/base_cliente.html`. Voltar vai a Meus agendamentos. Bloqueado: 303 conforme o caso.

POST na mesma URL: formulário **`csrf_token`** da confirmação/sessão; ausência, token inválido ou outra sessão: **403**, sem exclusão. Revalida posse/pago sob os locks atuais. Sucesso: 303 Meus agendamentos com `msg`; bloqueio: 303 com `erro`. Não usa o opt-in `destino-v1`. Não converter em link destrutivo nem reutilizar token de outro módulo. O backend de cancelamento não exige hoje que o horário seja futuro, embora a tela só mostre a ação nos futuros não pagos; não criar uma regra nova apenas no redesign.

O template de confirmação é compartilhado. Tema escuro deve ficar condicionado ao contexto cliente e preservar a administração.

## 2. Proposta futura — NÃO implementada nem liberada como API nesta fase

### Categoria/foto opcionais

Propor colunas aditivas e anuláveis `categoria` e `imagem_url`, preservando todos os campos atuais. Categorias sugeridas: `cortes`, `barba`, `combos`, `outros`, com rótulos em português; nulo/ausente usa “Outros”. “Todos” é filtro visual. “Promo” não é categoria persistida: depende de oferta elegível e cotação do servidor. Categoria “Combos” não cria combinação promocional nem altera desconto.

Foto nula/ausente usa placeholder sem impedir escolha. Propor DTO aditivo `catalogo_cliente` no contexto, sem substituir a coleção ORM `servicos`: `id`, `nome`, `descricao`, `preco_base` decimal em string, `duracao_minutos`, `categoria`, `imagem_url`. Hoje esse DTO/campos não existem: usar fallback e não enviar atributos novos aos POSTs administrativos atuais.

Proposta inicial: mídia própria/licenciada e caminhos relativos sob prefixo controlado, sem URL arbitrária buscada pelo servidor. URLs externas exigiriam HTTPS/origens permitidas definidas antes. Se upload for aprovado depois: admin/super_admin e CSRF; JPEG/PNG/WebP decodificados no servidor, proposta de limite 5 MB/4096 px por lado, reencodificação/remoção de metadados, nomes gerados pelo servidor e armazenamento persistente definido com substituição segura. Não aceitar SVG/HTML nem confiar só em extensão/MIME. Nenhum upload, armazenamento, nova permissão, pacote ou volume está autorizado nesta fase.

Migração futura deve ser aditiva, nullable, sem atribuir categoria por heurística do nome, testada em SQLite/PostgreSQL descartáveis e aprovada antes de banco em uso. Deve manter compatibilidade dos registros antigos e do pagamento/relatórios.

### “Repetir último corte”

Proposta de elegibilidade para aprovação na próxima etapa:

- Somente dados do titular da sessão; nunca aceitar cliente_id da query para consultar histórico.
- Atendimento com `pago=true` e término estimado já passado em `America/Sao_Paulo`, usando duração positiva persistida em `Agendamento.duracao_minutos`. Legado sem duração válida: considerar apenas datas anteriores a hoje; não inventar duração/preço para declarar terminado no mesmo dia. `is_confirmed` não representa um estado separado de atendimento concluído no modelo atual.
- Ordenar por data, hora e id decrescentes; não por data do pagamento. Futuro, não pago e reserva cancelada/removida não contam. Não existe registro persistido de atendimento “cancelado” nessa tabela após exclusão.
- **Família exige cautela:** todos os integrantes usam o cliente_id do titular, e `dependente_id=null` também pode ser nome avulso. A estrutura não identifica inequivocamente o atendimento pessoal do titular. Proposta conservadora inicial: excluir itens vinculados a grupo desse atalho pessoal; não inferir titular pela ordem ou pelo nome. Incluir histórico familiar/dependentes requer regra e marcador inequívoco aprovados depois. A lista de agendamentos existente continua exibindo os grupos como hoje.

Payload aditivo proposto em GET `/cliente/agendar`: `repetir_ultimo_corte` nulo ou objeto com `estado=disponivel|parcial|indisponivel`, `agendamento_id`, data/hora anteriores, `servico_ids_sugeridos`, `servicos_indisponiveis:[{id,nome,motivo}]`, `barbeiro_id_sugerido` nulo ou inteiro, `profissional_indisponivel`, `mensagem`, `exige_revisao` e `fuso`. Sem histórico elegível: nulo, atalho oculto.

Usar os IDs/nomes históricos dos itens financeiros quando disponíveis; em legado, somente as associações ainda confiáveis. Serviço removido não pode ser selecionado. A proposta de tratar `Servico.ativo=false` como indisponível precisa ser autorizada e aplicada coerentemente na consulta/validação do servidor: o GET atual não filtra esse campo. Não apenas ocultar na tela. Profissional disponível significa ainda existente e selecionável; não há campo ativo e não se deve criar um implicitamente.

Com parte dos serviços indisponível, devolver apenas IDs válidos como sugestão e listar as perdas; abrir a seleção para revisão explícita, sem confirmar silenciosamente um corte parcial. Sem qualquer serviço válido: estado indisponível, sem repetição automática. Profissional ausente: sugestão nula, pedir outro profissional. Não substituir por “Qualquer disponível”. Se o profissional existe mas não tem horários na data escolhida, a consulta atual retorna vazio e o usuário escolhe outra data/profissional.

Repetir só pré-seleciona serviços/profissional após clique; não reutiliza data passada, horário, desconto, token ou garantia antiga. Usar a data atual/selecionada válida que o servidor já fornece e recalcular horários/cotação. Não saltar para horários sem data válida, profissional concreto e revisão das indisponibilidades. Não retroceder silenciosamente a outro atendimento só porque o último ficou indisponível.

### Valor no histórico do cliente

Hoje GET `/cliente/meus-agendamentos` não consulta `PagamentoRegistrado` nem snapshots de preço e o template não mostra valor histórico. Não adicionar soma dos preços atuais como se fosse histórico nesta fase.

Proposta futura de mapa aditivo `historico_valores`, carregado em lote, separado do atalho:

| Caso | Fonte de valor | Exibição proposta |
| --- | --- | --- |
| Pago com histórico financeiro | `PagamentoRegistrado.total_geral` (serviços + produtos); componentes `total_servicos`, `total_produtos` e itens congelados | “Total pago”; opcional detalhamento; Decimal em duas casas |
| Reserva não paga com garantia | `SnapshotPromocoes.valor_liquido` vigente | “Valor reservado dos serviços”; não inclui compras futuras no caixa |
| Pago legado sem registro financeiro | Não há prova do valor pago; snapshot de reserva, se existir, não prova pagamento | “Valor pago não registrado”, valor nulo; eventual valor reservado deve estar identificado separadamente |
| Não pago sem snapshot | Valor reservado desconhecido | Omitir preço ou “Valor não registrado”; não calcular retroativamente pela tabela atual |

O mapa pode expor `valor` string ou nulo, `moeda=BRL`, `origem=pagamento_registrado|snapshot_reserva|nao_registrado` e `rotulo`, sem alterar models/contratos financeiros. A política de estimativas legadas nos relatórios administrativos continua separada: não transferi-la silenciosamente para uma afirmação de pagamento no cartão do cliente.

## 3. Validação e pendências

Fase 1 libera apresentação sobre os contratos existentes. Fixture e testes desta entrega serão registrados na coordenação com resultados reais. Não declarar categoria, foto, atalho ou mapa histórico disponíveis antes de autorização/implementação futura. Não alterar banco em uso, 8003, Evolution, migração, .env ou publicar GitHub.
