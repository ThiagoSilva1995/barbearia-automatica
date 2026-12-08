# Preparação de Promoções na instância8003 — 29/11/2026

**Ativação autorizada e realizada em29/11/2026.** O app da8003 está saudável com as três fases ativas e robôs temporariamente pausados. PostgreSQL, volume e Evolution foram preservados. Este documento conserva o plano aprovado; o resultado da janela está no registro final de docs/COORDENACAO_AGENTES.md. Nenhum cadastro de teste foi inserido no banco em uso. Nova migração, recriação, roteiro com mensagens ou reativação de robôs exige nova decisão no respectivo escopo.

## Estado confirmado e impacto

Projeto Compose `barbearia-uso-real`, arquivo `local_data/uso-real/compose.yaml`; serviço app em `http://192.168.18.154:8003`. PostgreSQL no contêiner `barbearia-uso-real-db-1`, volume `barbearia-uso-real_pg_data`. Evolution no contêiner `barbearia-uso-real-evolution-1`, acesso já existente em127.0.0.1:8081. Os nomes foram lidos da configuração; credenciais não são reproduzidas.

A inspeção do banco ocorreu em transação READ ONLY. Encontrou12 tabelas públicas normais, sem as8 tabelas de Promoções e sem as2 financeiras opcionais. Portanto, para **essa instância**, o caminho é criação aditiva de10 tabelas, sem atualizar/apagar clientes, agendamentos, associações, produtos, estoque ou preços existentes. Não se inventam snapshots nem pagamentos exatos para o passado: registros antigos continuam estimativas identificadas.

A candidata recusa estrutura opcional parcial, anterior ou divergente em vez de fazer um upgrade presumido. Se o esquema mudar antes da janela, repetir a inspeção e a validação. O upgrade de uma instalação que realmente possua o financeiro antigo continua sendo outro caminho, não aplicado aqui porque não corresponde ao esquema encontrado.

O app atual monta a pasta deste checkout `app` diretamente em `/app/app`. Por isso esta preparação não editou main, routers, templates, JavaScript, serviços ou models servidos. Os novos arquivos ficam fora de app. O override proposto retira somente esse bind na futura recriação do app; passa a usar a cópia testada dentro da imagem e conserva o volume de logs. Alterações futuras no VS Code deixarão de entrar diretamente nesse contêiner; exigirão nova imagem e recriação autorizada.

O Compose candidato foi comparado em memória com o atual: serviços db/Evolution, seus volumes/configuração, porta do app e variáveis atuais permanecem iguais. Não se altera .env, credenciais, volume PostgreSQL ou instalação da Evolution. O Compose5.1.0 instalado aceita `!override`. A presença/adequação da SECRET_KEY e das variáveis de Evolution/perfis foi confirmada por booleanos, sem revelar valores.

## Artefatos e ativação conjunta

- `migrar_promocoes_8003.py`: função por conexão/autorização explícita, com savepoint envolvendo as duas estruturas e sem commit próprio. CLI só com `--aplicar-autorizado`. Não é chamada no startup.
- `promocoes_8003_app.py`: factory `criar_app`, exige `PROMOCOES_8003_ATIVAR=1`, SECRET_KEY adequada e Evolution configurada por ambiente. Não faz fallback para credenciais embutidas. Confere o esquema antes de iniciar o app/robôs e monta painel, consulta/aceite na reserva, caixa, histórico, relatórios, guardas e `exibir_menu_promocoes` juntos.
- `compose.promocoes-8003.preparacao.yaml`: imagem/entrada candidatas; inicialmente robôs desativados e contingência desligada. Não foi aplicado.
- `compose.promocoes-8003.contingencia.yaml`: acrescenta contingência e mantém as fases montadas. Não foi aplicado.
- `preparar_promocoes_8003.py`: apenas backup consistente ou geração de contexto selecionado; não aplica migração nem reinicia o app.

A imagem `barbearia-promocoes-8003:candidata` já foi construída localmente com runtime/dependências da imagem atual, sem download/instalação. A imagem final parte de scratch: não herda pasta app, .env, dados ou ambiente da base. A cópia selecionada remove defaults literais de variáveis sensíveis (usa None), sem alterar os fontes originais; as configurações reais continuam vindo exclusivamente do Compose atual. Não há banco ou .env dentro da candidata. A verificação da imagem foi feita em contêiner temporário sem rede e comprovou recusa de ativação implícita.

Contexto efetivo da imagem preparada:

`C:\Users\Thiago Silva\AppData\Local\BarbeariaPreparacao\promocoes-8003\7e5bf09813f54794b9b10c7c8cccb089`

O arquivo `fontes.sha256.json` nesse diretório identifica125 fontes/recursos originais. Antes da aplicação, conferir se o checkout ainda corresponde à cópia aprovada. Não trocar o conteúdo da imagem após a revisão sem repetir as verificações pertinentes.

## Backup e restauração verificada

Backup consistente gerado com pg_dump custom/no-owner/no-acl, snapshot exportado de transação REPEATABLE READ READ ONLY. O mesmo snapshot gerou contagens e SHA256 canônicos por tabela. A conexão de origem impôs default_transaction_read_only; não houve DDL/DML de origem.

Arquivo privado, fora do Git/contextos Docker:

`C:\Users\Thiago Silva\AppData\Local\BarbeariaBackups\promocoes-8003\20261129T190722Z-5be5ed73\banco-8003.dump`

SHA256: `567b747165ab90549902c2379483bc2f5a28cb3ae0ac6877c3f3b746828dddd4`.

Diretório com ACL restrita ao usuário atual e SYSTEM. O dump contém dados reais, inclusive configuração; não é um arquivo para anexar, publicar ou colocar no Git. O manifesto guarda integridade e resultado da restauração sem expor registros em relatórios.

O backup foi restaurado em PostgreSQL15.18 exclusivo, porta loopback e dados tmpfs. Contagens e hashes das12 tabelas restauradas coincidiram com o snapshot da origem. A migração na cópia adicionou10 tabelas e manteve os hashes/contagens originais. O executor removeu o contêiner/dados descartáveis. `manifesto.json` registra restore_verified=true. Nenhuma aplicação com dados reais da cópia foi exposta ao navegador ou conectada à Evolution.

O backup é um ponto no tempo. Ele não substitui um backup final feito na janela e não contém transações posteriores. A imagem anterior e a configuração atual também devem ser preservadas para recuperação, sem segredos em documentação.

## Verificações executadas

A coordenação contém os comandos e durações de cada rodada, falha SQLite e correção. Os testes cobrem autorização antes de SQL, rollback conjunto em falha da segunda estrutura, rollback externo, recusa de estrutura anterior/parcial, recusa de startup incompleto antes de robôs e montagem com painel/financeiro/guardas. Em contingência, novas reservas/remarcações recebem503, enquanto caixa honra40 após a oferta ser pausada, registra40 e mantém o relatório exato. Dados desses cenários são fictícios e os transportes externos ficam bloqueados/simulados.

O primeiro rollback SQLite falhou por savepoint sem BEGIN físico; corrigido apenas no arquivo candidato, usando a proteção transacional existente antes do savepoint. PostgreSQL havia passado nesse cenário. Não se corrigiu a falha no banco em uso porque nenhum DDL nele foi executado.

A revisão de Compose ocorreu sem executar up/run/stop no serviço real. O build só criou outro tag de imagem. A instância manual separada anterior foi parada e seu controlador recusa reativá-la; seus dados são fictícios e não foram usados na preparação da8003.

## Comandos PREVISTOS — somente após autorização específica

Preparação de variáveis de terminal, sem editar .env:

```powershell
$ComposeAtual = '.\local_data\uso-real\compose.yaml'
$Candidato = '.\compose.promocoes-8003.preparacao.yaml'
$env:PROMOCOES_CONTEXTO_CANDIDATO = 'C:\Users\Thiago Silva\AppData\Local\BarbeariaPreparacao\promocoes-8003\7e5bf09813f54794b9b10c7c8cccb089'
```

Antes da janela: confirmar o backup restaurado, identidade da imagem atual, fontes aprovadas e validação do Compose. A imagem anterior observada é `sha256:def4622388641983f3b0d0cbf000bc4a0c3f541a98ac5ef72cba38f791d1a14a`; não a remover nem retaggear como candidata. Build já concluído; se houver mudança aprovada de código, gerar outro contexto e testar/reconstruir antes da parada.

Na janela autorizada, suspender gravações apenas do app. O banco e a Evolution permanecem ligados:

```powershell
docker --context desktop-linux compose -p barbearia-uso-real -f $ComposeAtual stop app
.\.venv\compat311\Scripts\python.exe -X utf8 -B preparar_promocoes_8003.py backup
```

Validar a restauração do **novo backup** com o executor seguro, informando o caminho recém-gerado. O comando abaixo é um modelo, não um backup antigo presumido:

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B tests/run_promotions_8003_preparation_postgresql.py --backup '<CAMINHO_DO_NOVO_BACKUP_VERIFICADO>'
```

Se inspeção, backup ou restauração falhar, não migrar. Após aprovação e backup válido, aplicar uma vez em contêiner efêmero do app, sem portas de serviço e sem dependências reiniciadas:

```powershell
docker --context desktop-linux compose -p barbearia-uso-real -f $ComposeAtual -f $Candidato run --rm --no-deps app /usr/local/bin/python -X utf8 -B migrar_promocoes_8003.py --aplicar-autorizado
```

Só após sucesso, recriar exclusivamente o app com a imagem já testada:

```powershell
docker --context desktop-linux compose -p barbearia-uso-real -f $ComposeAtual -f $Candidato up -d --no-build --no-deps --force-recreate app
```

Conferir health e schema/flags sem abrir Agenda automaticamente. Não cadastrar ou pagar dados fictícios no banco real por consequência desses comandos. A janela termina após health, validação de configuração e decisão sobre o roteiro manual; seu tempo depende do novo backup/verificação e não é a duração dos testes históricos.

As três flags no candidato são explícitas. `PROMOCOES_8003_AUTOMACOES=0` desliga temporariamente os loops de lembretes/aniversários/fila nessa entrada; não desliga envios das rotas. Reativar robôs exige decisão operacional registrada e nova recriação autorizada somente do app, mantendo as fases/guardas. Não editar o Compose real para experimentar as flags.

## Reversão preservando os preços prometidos

Antes de existir qualquer snapshot/pagamento novo, pode-se abortar a janela e retomar a imagem/configuração anterior autorizada, mantendo as tabelas aditivas sem drop. Confirmar os contadores opcionais antes dessa decisão. Migração revertida por transação não deve deixar estrutura parcial.

Depois de haver snapshot ou pagamento, **não voltar ao código legado que ignora garantias, não desligar somente o caixa e não apagar as tabelas**. A recuperação funcional prioritária mantém a candidata compatível com garantias/histórico e aplica contingência:

```powershell
# Também exige autorização para recriar somente o app.
docker --context desktop-linux compose -p barbearia-uso-real -f $ComposeAtual -f $Candidato -f .\compose.promocoes-8003.contingencia.yaml up -d --no-build --no-deps --force-recreate app
```

Isso bloqueia novas reservas/remarcações/aceites da fila e mantém consulta, cancelamento segundo as regras existentes, caixa com garantia, relatórios e guardas. O teste comprovou pagamento40 em contingência com a oferta pausada. Se a candidata não puder executar, manter o app suspenso até uma versão compatível corrigida, sem encaminhar pagamentos a uma versão que cobre catálogo sem garantia.

Restauração integral do dump é último recurso em janela sem gravações e com autorização específica. Não restaurar o backup antigo sobre transações novas, estoque baixado e garantias assumidas: requer conciliação dos deltas e plano próprio. Nenhuma restauração sobre o volume real está autorizada nesta preparação. O volume PostgreSQL existente não é substituído ou removido por este plano.

## Passos manuais que podem enviar WhatsApp real

| Ação futura na8003 | Possível envio real |
| --- | --- |
| Entrar na equipe e seguir o redirecionamento à Agenda; abrir/recarregar Agenda; voltar do caixa para Agenda | A Agenda chama a rotina de aniversariantes; um aniversariante elegível pode receber mensagem. Login não é um ensaio puramente visual se o navegador seguir o destino. |
| Confirmar agendamento público ou administrativo | Avisos para cliente e barbearia; telefone fictício do cliente não impede o aviso para o contato real da barbearia. |
| Remarcar ou cancelar pela área do cliente | Mensagens de alteração/cancelamento para cliente/barbearia. |
| Aceitar oferta da fila e caminhos da cascata | Mensagens/tarefas conforme o ramo de aceite e processamento. |
| Clicar em links/botões manuais de WhatsApp/aniversário | Abre o WhatsApp para envio manual; revisar o destino e não enviar sem aprovação. |
| Iniciar com robôs habilitados | Lembretes/aniversários e verificação da fila podem operar nos dados reais. |
| Painel/cadastro/pausa de promoção, consulta de cotação, health e relatório isoladamente | Não foi identificado envio direto nesses handlers; navegação posterior à Agenda pode dispará-lo. |
| Confirmar pagamento | O serviço de pagamento grava histórico/baixa, sem envio direto localizado; retorno à Agenda pode enviar aniversário. |

Não repetir automaticamente POST de agendamento, fila ou pagamento para conferir uma resposta incerta. Antes do roteiro real, aprovar perfis, cadastros, vagas, contatos destinatários e quais mensagens podem sair. Pagamento de teste no banco real baixa estoque e vira histórico financeiro imutável; não será limpo automaticamente. Para ensaio fictício, usar as validações descartáveis já registradas. Sem essa autorização, limitar a conferência aos procedimentos seguros aprovados.

A aplicação da migração, interrupção/recriação do app, acionamento de robôs e roteiro que possa gerar mensagens reais são passos pendentes. Nada neste documento autoriza push ao GitHub ou deploy Fly.io.


## Estado após a janela autorizada

Painel: http://192.168.18.154:8003/admin/promocoes . Health HTTP200;22 tabelas/10 opcionais verificadas em READ ONLY. Aplicação recriada a partir da imagem aprovada, com PROMOCOES_8003_ATIVAR=1, PROMOCOES_8003_AUTOMACOES=0 e PROMOCOES_8003_CONTINGENCIA=0. Não foi feito login/retorno à Agenda, cadastro/pagamento real ou envio WhatsApp nesta validação.

Backup efetivo da janela: `C:/Users/Thiago Silva/AppData/Local/BarbeariaBackups/promocoes-8003/20261129T221139Z-f31bf996/banco-8003.dump`; SHA256 `6368af4ebfb4d1fb60da6f23b84b58fbd781a0364031df2801384a33de665bf9`. Restauração verificada antes da migração;10 testes PostgreSQL OK em25.204s. Hashes/contagens originais comparados novamente no banco em uso depois da migração e antes de subir o app, sem diferenças.

**Operação posterior:** manter Compose atual + compose.promocoes-8003.preparacao.yaml em futuras operações aprovadas do app. Não usar somente o Compose base para recriar a aplicação: isso selecionaria o escritor antigo e poderia ignorar garantias assumidas. A imagem servida é congelada, sem bind da pasta app. Não ligar robôs nem executar o roteiro manual de mensagens/pagamentos como efeito incidental de uma verificação.


## Atualização autorizada — clique único público publicado em29/11/2026

A imagem da8003 foi atualizada após parecer favorável e autorização específica, sem migração. Nova imagem `sha256:c980d2822db0dc6de6dd7b3078482f03ef4c99ac8599de2ec913073bee084ac1`; app `e43e94e42c543a7e6469020c38198a31482a94142ceebf1b83bd2354ee5408f0`, iniciado2026-11-29T23:06:22.660533945Z. Recriação até health medida em5.985s. As configurações do app e os contêineres/volumes PostgreSQL e Evolution foram preservados. Robôs continuam0.

Somente dois arquivos diferem da imagem anterior: app/static/js/promocoes_cliente.js e app/templates/cliente/resumo_promocoes.html. O contexto atual é o indicado acima (7e5bf09813f54794b9b10c7c8cccb089), com125 hashes conferidos. O Backend e a entrada são iguais aos aprovados. Health200 e GET estático200 confirmados sem navegação real; SHA256 do JS servido `2b8c3c4da16b4f37c1208566fffe98c41aa5a0e874ff7ce8d03d0e05dc4c7d54`, idêntico à cópia revisada.

Imagem anterior compatível com garantias preservada em `barbearia-promocoes-8003:anterior-clique-20261129-4dacef58588f`. Ela contém as três fases e o Backend financeiro anterior, não é a imagem legada que ignora garantias. Qualquer nova recriação/recuperação exige seu escopo autorizado. Não repetir a migração desta documentação para uma atualização somente de interface.



## Preparação candidata — Avisos V2 e Preferências HTML na porta 8003 (30/11/2026)

**Status:** preparada e validada em cópia descartável; **NÃO aplicada à instância real da porta 8003**. A instância em uso permanece intacta com `barbearia-promocoes-8003:candidata` (`c980d2822db0`), 22 tabelas públicas e contêineres preservados. **Disparo real de avisos permanece desligado (`expedicao_real_habilitada == False`, `simulacao=False`, zero worker de expedição iniciado).**

### Artefatos desta preparação (fora de `app/`)

- `migrar_avisos_8003.py`: migração aditiva de `BaseOfertas` (**18 tabelas**: 11 V1 + 7 V2) sobre as 22 tabelas validadas por `migrar_promocoes_8003.validar_instalacao`. Recusa estrutura parcial/divergente, exige autorização explícita e CLI `--aplicar-autorizado` em PostgreSQL; nunca roda em import ou startup.
- `promocoes_8003_app.py`: flag opt-in `PROMOCOES_8003_AVISOS_V2` (`0` padrão preserva o comportamento atual; `1` valida `validar_instalacao_avisos(conn)` no startup e monta `CentralAvisos(..., politica_versao=2, simulacao=False, enviar_codigo=None, enviar_oferta=None)` + `montar_ofertas(app, central)`).
- **Modelo de chaves criptográficas de ofertas (`_derivar_chaves_ofertas`):**
  - Nunca usa chaves efêmeras em memória nem valores hardcoded no código.
  - **Modo dedicado (recomendado antes de habilitar envio real no futuro):** se todas as 4 variáveis estiverem no ambiente (`OFERTAS_CHAVE_INDICE`, `OFERTAS_CHAVE_CIFRA`, `OFERTAS_CHAVE_OTP`, `OFERTAS_CHAVE_ASSINATURA`, mais `OFERTAS_VERSAO_INDICE` opcional), usa essas chaves independentes; configuração parcial (1–3 variáveis) é recusada no startup.
  - **Modo transitório determinístico (enquanto `expedicao_real_habilitada == False` e sem as 4 variáveis no `app.env`):** deriva 4 chaves disjuntas de 32 bytes via **HKDF-SHA256** sobre `SECRET_KEY` (já exigida `>= 32` chars) com `salt=b'barbearia-ofertas-v2-8003-hkdf-v1'` e domínios `ofertas:indice:v1` (`versao_indice='hkdf_v1'`), `ofertas:cifra:v1` (codificada base64url para Fernet), `ofertas:otp:v1` e `ofertas:assinatura:v1`. A versão `'hkdf_v1'` permite futura rotação sem perda de supressões via `reindexar(db)` quando chaves dedicadas forem provisionadas antes de qualquer expedição real.
- `compose.promocoes-8003.avisos-v2.yaml`: override candidato com `image: barbearia-promocoes-8003:avisos-v2-candidata`, `PROMOCOES_8003_ATIVAR=1`, `PROMOCOES_8003_AUTOMACOES=0`, `PROMOCOES_8003_CONTINGENCIA=0`, `PROMOCOES_8003_AVISOS_V2=1`, `OFERTAS_BASE_URL=http://192.168.18.154:8003` e volume externo `barbearia-uso-real_app_logs`.
- `preparar_promocoes_8003.py`: `contexto` atualizado para copiar também `migrar_avisos_promocionais.py` e `migrar_avisos_8003.py` para o contexto e `Dockerfile`.

### Backup READ ONLY, contexto e imagem candidata verificados

- **Backup privado (22 tabelas, READ ONLY, fora do Git):**
  `C:\Users\Thiago Silva\AppData\Local\BarbeariaBackups\promocoes-8003\20261130T164652Z-d1f7a38e\banco-8003.dump`
  SHA256: `ba1ec6d6b3b9129a1ca74161fb0e414c12052cd38640ff7792e8529505e87e08`
  Restauração verificada em PostgreSQL 15.18 descartável (`restore_verified=true` no manifesto privado): 22 tabelas comparadas por SHA256 e contagem antes e depois da migração aditiva (+18 tabelas = 40 total), com **100% dos registros originais preservados**.
- **Contexto revisável (142 fontes em `fontes.sha256.json`, sem `.env`/banco):**
  `C:\Users\Thiago Silva\AppData\Local\BarbeariaPreparacao\promocoes-8003\ae1062b4cf0042729e29f0b462ce5ad2`
- **Imagem candidata construída offline (`--pull=false --network=none`):**
  `barbearia-promocoes-8003:avisos-v2-candidata` (`sha256:3d5f2e0e7944e2d9cc1b38032fc70652d1ac2d7bc9005f26a4c7cb206425049d`, config `0460e20c90f2`). Smoke sem rede confirmou recusa de ativação implícita, ausência de `.env` e presença de `app/static/css/ofertas_cliente.css`.

### Comandos PREVISTOS para a futura janela autorizada (NÃO executados ainda)

```powershell
$ComposeAtual = '.\local_data\uso-real\compose.yaml'
$CandidatoV2 = '.\compose.promocoes-8003.avisos-v2.yaml'
$env:PROMOCOES_CONTEXTO_CANDIDATO = 'C:\Users\Thiago Silva\AppData\Local\BarbeariaPreparacao\promocoes-8003\ae1062b4cf0042729e29f0b462ce5ad2'

# 1) Parar somente o app (PostgreSQL e Evolution seguem ativos) e tirar backup fresco da janela
docker --context desktop-linux compose -p barbearia-uso-real -f $ComposeAtual stop app
.\.venv\compat311\Scripts\python.exe -X utf8 -B preparar_promocoes_8003.py backup

# 2) Validar restauração e migração aditiva do novo backup em PostgreSQL descartável
.\.venv\compat311\Scripts\python.exe -u -X utf8 -B tests/run_promotions_8003_avisos_v2_postgresql.py --backup '<CAMINHO_DO_NOVO_BACKUP>'

# 3) Aplicar migração aditiva das 18 tabelas BaseOfertas em contêiner efêmero sem portas
docker --context desktop-linux compose -p barbearia-uso-real -f $ComposeAtual -f $CandidatoV2 run --rm --no-deps app /usr/local/bin/python -X utf8 -B migrar_avisos_8003.py --aplicar-autorizado

# 4) Recriar exclusivamente o app com a imagem já validada (sem build, sem mexer em db/evolution)
docker --context desktop-linux compose -p barbearia-uso-real -f $ComposeAtual -f $CandidatoV2 up -d --no-build --no-deps --force-recreate app
```

- **Validação pós-janela segura:** conferir `GET /health` (200), `GET /static/css/ofertas_cliente.css` (200), `GET /admin/promocoes` (controles V2 + prévia informando expedição desligada), `GET /cliente/preferencias/ofertas` (novo layout, verificação por código indisponível enquanto envio real desligado, revogação funcional) e `GET /ofertas/descadastro/token-ficticio` (200 com CSP estrita), sem navegar para Agenda/enviar WhatsApp real.
- **Rollback seguro:** manter as 18 tabelas aditivas sem `DROP` e recriar somente o `app` voltando para `compose.promocoes-8003.preparacao.yaml` (`barbearia-promocoes-8003:candidata`, imagem `c980d2822db0`), preservando 100% das garantias de Promoções e histórico financeiro.


### Execução da janela autorizada (Avisos V2 com envio real desligado) — 30/11/2026

- **Autorização:** janela executada sob autorização explícita do usuário após aprovação de prontidão do Revisor Independente.
- **Backup fresco da janela (READ ONLY, 22 tabelas, diretório privado fora do Git):**
  `C:\Users\Thiago Silva\AppData\Local\BarbeariaBackups\promocoes-8003\20261201T002838Z-4f90c1d9\banco-8003.dump`
  SHA256: `c0a6dca278d2f10e061b69ab6496309aa740fa1f6dfd0c20dd8609f5b1393e56`
- **Validação em PostgreSQL 15.18 descartável do backup da janela:**
  `tests/run_promotions_8003_avisos_v2_postgresql.py --backup "...\20261201T002838Z-4f90c1d9\banco-8003.dump"` → **8 testes em 104.817s — OK** (22 tabelas preservadas com SHA256/contagens idênticos antes e depois da migração aditiva para 40 tabelas; container/dados descartáveis removidos).
- **Migração aditiva aplicada:** `migrar_avisos_8003.py --aplicar-autorizado` em contêiner efêmero `--rm --no-deps --pull never` → sucesso (`40` tabelas públicas confirmadas; `22` anteriores preservadas sem migrar clientes legados para opt-in).
- **Recriação somente do `app`:**
  - `barbearia-uso-real-app-1`: novo contêiner `556c4cec0041` na imagem `barbearia-promocoes-8003:avisos-v2-candidata` (`sha256:3d5f2e0e7944e2d9cc1b38032fc70652d1ac2d7bc9005f26a4c7cb206425049d`).
  - `barbearia-uso-real-db-1` (`202636af20c7`) e `barbearia-uso-real-evolution-1` (`39593d52fda9`) permaneceram intactos (não parados/recriados).
  - Tag de rollback preservada: `barbearia-promocoes-8003:anterior-avisos-v2-20261130-c980d2822db0` (`c980d2822db0`).
- **Verificações pós-subida (somente leitura / endpoints seguros, sem abrir Agenda nem disparar WhatsApp):**
  - `GET /health` → `200` (`healthy`);
  - `GET /openapi.json` → `/admin/promocoes`, `/cliente/preferencias/ofertas`, `/ofertas/descadastro/{valor}` e `/admin/promocoes/avisos/{campanha_id}/status` registradas;
  - `GET /static/css/ofertas_cliente.css` → `200`, SHA256 `44b576c0aa6440a872c85aebf663c1eb7ba4f14240a425a42d9666a6145cfe72` idêntico ao checkout;
  - `GET /admin/promocoes` anônimo → `303 /login`;
  - `GET /ofertas/descadastro/verificacao-somente-leitura` → `200`, `Cache-Control: no-store`, CSP `default-src 'none'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'`;
  - Flags ativas: `PROMOCOES_8003_ATIVAR=1`, `PROMOCOES_8003_AVISOS_V2=1`, `PROMOCOES_8003_AUTOMACOES=0`, `PROMOCOES_8003_CONTINGENCIA=0`, `OFERTAS_BASE_URL=http://192.168.18.154:8003`. **Envio real de avisos promocionais desligado (`expedicao_real_habilitada == False`).**


### Rollback executado sob autorização do usuário — 30/11/2026

- **Motivo:** o usuário informou que não deseja tela de Preferências/opt-in/OTP para o cliente nem o modelo V2 complexo; deseja um alerta automático simples no WhatsApp pela manhã conforme os dias da promoção.
- **App revertido:** `barbearia-uso-real-app-1` recriado exclusivamente (`f6fc371e3c10`) com `compose.promocoes-8003.preparacao.yaml` na imagem anterior `barbearia-promocoes-8003:candidata` (`c980d2822db0`). `db` (`202636af20c7`) e `evolution` (`39593d52fda9`) permaneceram intactos.
- **Banco revertido:** removidas exclusivamente as 18 tabelas de `BaseOfertas` em transação única (`40 → 22` tabelas públicas; todas as 22 tabelas protegidas confirmadas intactas).
- **Verificação:** `GET /health` → `200`, `GET /cliente/preferencias/ofertas` → `404` (removido), `GET /admin/promocoes` anônimo → `303 /login`.



## Ativação autorizada — Alerta Diário Simples às 08h (Opção A: painel + prévia, sem disparo real) — 02/12/2026

- **Autorização:** executada sob autorização explícita do usuário após aprovação do Revisor Independente (60/60 testes em SQLite/PostgreSQL 15.18 descartáveis + 10/10 cenários em navegador Chrome Headless real via CDP).
- **Backup consistente (22 tabelas, READ ONLY, diretório privado fora do Git):**
  `C:\Users\Thiago Silva\AppData\Local\BarbeariaBackups\promocoes-8003\20261202T164653Z-ff26aa4c\banco-8003.dump`
  SHA256: `c35f1a75791fd793df9a9a95563fa088abf6c2c80a69a21c44306bfa46d44193`
- **Contexto revisável (145 fontes, sem `.env`):**
  `C:\Users\Thiago Silva\AppData\Local\BarbeariaPreparacao\promocoes-8003\be10273feafd4acd815e5cd32fb68840`
- **Imagem construída offline (`--pull=false --network=none`):**
  `barbearia-alerta-diario-8003:candidata` (`sha256:698f376371fcae6e7370be52a0d909ca698480ff75ee3b2bacbb050489fdb373`)
- **Migração aditiva aplicada:** `migrar_alerta_diario_promocoes.py --aplicar-autorizado` em contêiner efêmero `--rm --no-deps` → **24 tabelas públicas** confirmadas (`22` anteriores preservadas + `promocao_alerta_config` + `promocao_alertas_diarios`).
- **Ajuste de bind autorizado pelo usuário:** `local_data/uso-real/compose.yaml` (fora do Git) atualizado de `192.168.18.154:8003:8000` para `127.0.0.1:8003:8000` (o IP anterior não existia mais após mudança de rede; escolha explícita do usuário por acesso local estável).
- **Container `app` recriado em modo Opção A:** `barbearia-uso-real-app-1` com `compose.alerta-diario-8003.preparacao.yaml` (`db` e `evolution` intactos).
  - Flags efetivas confirmadas: `PROMOCOES_8003_ATIVAR=1`, `PROMOCOES_8003_ALERTA_DIARIO=1`, `PROMOCOES_8003_ALERTA_DIARIO_DISPARO_REAL=0`, `PROMOCOES_8003_AVISOS_V2=0`, `PROMOCOES_8003_AUTOMACOES=0`, `PROMOCOES_8003_CONTINGENCIA=0`.
- **Verificações pós-subida em `http://127.0.0.1:8003`:**
  - `GET /health` → `200`
  - `GET /admin/promocoes` (anônimo) → `303 /login`
  - `GET /cliente/preferencias/ofertas` → `404` (área do cliente limpa)
  - `GET /cliente` → `200`
  - Startup limpo nos logs (`Application startup complete.`), **zero robô/loop de disparo automático iniciado**.



## Ativação autorizada — Alerta Diário Simples às 08h (Opção B: disparo automático real ligado) — 02/12/2026

- **Autorização:** ativação solicitada expressamente pelo usuário após validação visual e criação da promoção no painel.
- **Override utilizado:** `compose.alerta-diario-8003.disparo-real.yaml` (preservando `compose.alerta-diario-8003.preparacao.yaml` para voltar ao modo prévia e `compose.promocoes-8003.preparacao.yaml` para rollback das 22 tabelas).
- **Porta local/LAN:** `local_data/uso-real/compose.yaml` publicado em `"8003:8000"` (`0.0.0.0:8003` e `[::]:8003`), liberando acesso no computador (`http://127.0.0.1:8003`) e no celular na mesma rede (`http://192.168.30.76:8003`).
- **Container `app` recriado (`barbearia-alerta-diario-8003:candidata`):** `db` (24 tabelas) e `evolution` intactos.
  - Flags efetivas confirmadas: `PROMOCOES_8003_ATIVAR=1`, `PROMOCOES_8003_ALERTA_DIARIO=1`, `PROMOCOES_8003_ALERTA_DIARIO_DISPARO_REAL=1`, `PROMOCOES_8003_AVISOS_V2=0`, `PROMOCOES_8003_AUTOMACOES=0`, `PROMOCOES_8003_CONTINGENCIA=0`.
- **Verificações pós-subida:**
  - Evolution API (`connectionState`): HTTP `200`, `estado_conexao: "open"` (WhatsApp conectado).
  - Resumo do dia: `1` promoção ativa elegível, `2` destinatários válidos (0 inválidos, 0 duplicados), `0` enviados hoje (verificado às 16:32, fora da janela `08:00–12:00` — confirmando zero disparo fora do horário).
  - HTTP: `GET /health` → `200`, `GET /admin/promocoes` anônimo → `303 /login`, `GET /cliente` → `200`, `GET /cliente/preferencias/ofertas` → `404`.
  - Startup limpo (`Application startup complete.`). Próximo disparo automático previsto para **03/12/2026 às 08:00 (America/Sao_Paulo)** com o computador e o Docker Desktop ligados.



## Atualização autorizada — Banner Automático de Estúdio (1080×1080 PNG + `sendMedia`) na porta 8003 — 02/12/2026

- **Autorização:** aprovação visual explícita do usuário após prévia dos flyers finais com logo oficial e fundo 3D.
- **Verificações prévias concluídas:**
  - Contrato real de `sendMedia` conferido diretamente no código da imagem `evoapicloud/evolution-api:v1.8.0` (`/evolution/dist/src/validate/validate.schema.js` e `whatsapp.baileys.service.js`): confirmado `mediaMessage` com `Buffer.from(mediaMessage.media, 'base64')` (base64 puro) e `isNotEmpty('fileName', 'caption', 'media')` (ajuste defensivo em `whatsapp_service.enviar_imagem_detalhada` omitindo `caption`/`fileName` quando vazios).
  - `tests/run_alerta_diario_8003_postgresql.py` (PostgreSQL 15.18 descartável) → **8/8 OK** (`114.035s`; container e dados descartáveis removidos).
  - `tests/test_banner_promocoes.py` (SQLite descartável) → **5/5 OK** (`54.269s`).
- **Atualização da imagem Docker:**
  - Tag de backup da imagem base preservada: `barbearia-automatica-app:antes-pillow-20261202`.
  - Adicionado exclusivamente `Pillow==11.2.1` em `barbearia-automatica-app:latest` (`sha256:631122a899c4aa23a35930d14ab87a7d700ecbd1d009051a956fbb4e305d107c`).
  - Tag de backup da imagem anterior da 8003 preservada: `barbearia-alerta-diario-8003:antes-banner-20261202`.
  - Contexto limpo `cf8311cb23aa493aa2701c6ad5ced161` (`153` fontes, zero `.env`) → build offline (`--pull=false --network=none`) de `barbearia-alerta-diario-8003:candidata` (`sha256:9fc10a0f84300b00ac51d5cbaa90b7bbe675d9dbd087881db09fd87704140e22`).
  - Smoke check offline (`--network=none`) na imagem Linux confirmou `Pillow 11.2.1`, 5 fontes `.ttf`, `logo_barbearia.png`, `banner_fundo_barbearia.jpg`, zero `.env` e geração de PNG `1080×1080` RGB (`846.122` bytes).
- **Container `app` recriado na porta `8003` (`compose.alerta-diario-8003.disparo-real.yaml`):** `db` (24 tabelas) e `evolution` intactos.
  - Flags efetivas: `PROMOCOES_8003_ATIVAR=1`, `PROMOCOES_8003_ALERTA_DIARIO=1`, `PROMOCOES_8003_ALERTA_DIARIO_DISPARO_REAL=1`, `PROMOCOES_8003_AVISOS_V2=0`, `PROMOCOES_8003_AUTOMACOES=0`, `PROMOCOES_8003_CONTINGENCIA=0`.
  - Verificações no ar: `/health` `200`, `/admin/promocoes` `303 /login`, `/admin/promocoes/banner-hoje.png` anônimo `303 /login`, `/cliente` `200`, `/cliente/preferencias/ofertas` `404`, Evolution `open` (HTTP `200`), `gerar_banner_hoje_png` gerando `1080×1080` (`846.122` bytes) para `03/12/2026`, e `qtd_enviados_hoje = 0` às 22:34 (fora da janela `08:00–12:00`).



## Ativação autorizada dos Lembretes Automáticos (`24h / 1h / 30min / aniversários`) na porta 8003 — 02/12/2026

- **Autorização:** solicitada expressamente pelo usuário ("1 sim").
- **Alteração:** `PROMOCOES_8003_AUTOMACOES: "1"` em `compose.alerta-diario-8003.disparo-real.yaml`.
- **Container `app` recriado (`--no-build --no-deps --force-recreate app`):** `db` (24 tabelas) e `evolution` intactos.
- **Conferência:** flags efetivas `PROMOCOES_8003_ATIVAR=1`, `PROMOCOES_8003_AUTOMACOES=1`, `PROMOCOES_8003_ALERTA_DIARIO=1`, `PROMOCOES_8003_ALERTA_DIARIO_DISPARO_REAL=1`, `PROMOCOES_8003_AVISOS_V2=0`; logs confirmando `🤖 Robô de Lembretes e Aniversários Iniciado...` e `Application startup complete.`; `/health` `200`, `/admin/promocoes` `303 /login`, `/cliente` `200`, `/cliente/preferencias/ofertas` `404`.



## Atualização autorizada — Item 3 (Última visita e Próximo agendamento em `/lista-clientes`) na porta 8003 — 02/12/2026

- **Autorização:** solicitada expressamente pelo usuário (sem alteração de banco de dados — mantidas 24 tabelas).
- **Backup de imagem preservado:** `barbearia-alerta-diario-8003:antes-lista-datas-20261202`.
- **Nova imagem construída offline (`--pull=false --network=none`):** `barbearia-alerta-diario-8003:candidata` (`sha256:c2e3debdbe5f5594cd2f155d7de771371e0b2d557ce8f57fbb69e378f2d7ffff`) a partir do contexto limpo `0bd62da577084a358cfc706e3629a8d3` (`153` fontes, zero `.env`).
- **Conferência no ar em PostgreSQL 15 real:** `get_pagina_clientes_com_visitas` executou limpo via `asyncpg` retornando tipos nativos `date`/`time` (`pg_query_ok: true`, 2 clientes com `ultima_visita` preenchida), `/health` `200`, `/lista-clientes` anônimo `303 /login`, `/cliente/preferencias/ofertas` `404`, mantendo banner às 08h e lembretes (`AUTOMACOES=1`) ativos.



## Ativação autorizada — Item 2 (Dependentes + Agendamento em Família, `24 → 27` tabelas) na porta 8003 — 03/12/2026

- **Autorização:** solicitada expressamente pelo usuário ("sim") após aprovação definitiva do Revisor Independente.
- **Integração no pacote `8003`:** `promocoes_8003_app.py` (`PROMOCOES_8003_FAMILIA`, validação de 27 tabelas, router `familia_agendamentos`, proteção em contingência e `reminder_service.definir_usar_grupos_familia(True)`), `preparar_promocoes_8003.py` (`migrar_familia_agendamentos.py`) e `compose.alerta-diario-8003.disparo-real.yaml` (`PROMOCOES_8003_FAMILIA: "1"`).
- **Validações pré-subida:**
  - `test_alerta_diario_8003_preparation.py` → **7/7 OK** (`130.195s`).
  - `tests/run_familia_agendamentos_postgresql.py` (PostgreSQL 15.18 descartável, incluindo concorrência real e lembretes consolidados em sequência) → **9/9 OK** (`199.780s`; container e tmpfs removidos).
- **Backup consistente (24 tabelas, READ ONLY, fora do Git):**
  `C:\Users\Thiago Silva\AppData\Local\BarbeariaBackups\promocoes-8003\20261203T092604Z-7942c14c\banco-8003.dump`
  SHA256: `da5269375632e6df4ac47e88b7ce1de51d599e42ef06d819b045160aa89f8b48`
- **Imagem construída offline (`--pull=false --network=none`):**
  - Backup preservado: `barbearia-alerta-diario-8003:antes-familia-20261203`.
  - Nova imagem: `barbearia-alerta-diario-8003:candidata` (`sha256:85828f2afc1642f8c05fe42f7fff866cfca98a7bce136a41c3ef27969316732c`), contexto `fb88853981c545c8bfe50bbcd061a0c6` (`158` fontes, zero `.env`).
- **Migração aditiva aplicada:** `migrar_familia_agendamentos.py --aplicar-autorizado` → **27 tabelas públicas** confirmadas (`24` anteriores preservadas + `cliente_dependentes`, `agendamento_grupos`, `agendamento_grupo_itens`).
- **Container `app` recriado (`compose.alerta-diario-8003.disparo-real.yaml`):** `db` e `evolution` intactos.
  - Flags efetivas: `PROMOCOES_8003_ATIVAR=1`, `PROMOCOES_8003_AUTOMACOES=1`, `PROMOCOES_8003_ALERTA_DIARIO=1`, `PROMOCOES_8003_ALERTA_DIARIO_DISPARO_REAL=1`, `PROMOCOES_8003_FAMILIA=1`, `PROMOCOES_8003_AVISOS_V2=0`, `PROMOCOES_8003_CONTINGENCIA=0`.
  - Conferências no ar: todas as 5 rotas novas registradas no `/openapi.json`, `/static/js/familia_agendamentos.js` `200`, `/health` `200`, `/cliente` `200`, `/cliente/preferencias/ofertas` `404`, `/admin/promocoes` `303 /login`, `/lista-clientes` `303 /login`, Evolution `open` (HTTP `200`), banner `1080×1080` pronto para às 08:00 já com legenda *"Barbearia do Thales"* e `qtd_enviados_hoje = 0` às 06:31.



## Proteção definitiva de reconexão WhatsApp (`connectionState == "open"`) na porta 8003 — 03/12/2026

- **Incidente diagnosticado às 08:00:35:** a Evolution API estava temporariamente desconectada (`Error: Connection Closed / 428 Precondition Required`), retornando HTTP 500 e gravando os 2 registros do dia como `incerto`. Sob autorização explícita do usuário, os 2 registros `incerto` foram removidos e às `09:11:54`/`09:11:59` os **2 banners `1080×1080` foram enviados e aceitos (`HTTP 201`, `aceito_api`)**.
- **Correção definitiva aplicada e testada:**
  - `app/services/whatsapp_service.py`: adicionada `verificar_instancia_conectada()` consultando `GET /instance/connectionState/{INSTANCE_NAME}` (retorna `True` somente se HTTP `200` e `state == "open"`).
  - `app/services/alerta_diario_promocoes_service.py`: `executar_disparo_diario` e `iniciar_loop_alerta_diario` aceitam `verificar_conexao_fn` — quando há pendentes e o WhatsApp está desconectado, retorna `motivo="whatsapp_desconectado"` **sem reservar nem queimar o dia**, tentando novamente no próximo ciclo na janela `08:00–11:59`; quando `pendentes` está vazio, encerra imediatamente sem regenerar PNG nem consultar a Evolution a cada minuto.
  - `promocoes_8003_app.py`: `_verificar_conexao_padrao` conectado automaticamente no modo disparo real.
  - `tests/test_banner_promocoes.py`: **6/6 OK** (`131.828s`).
- **Atualização da `8003`:** nova imagem `barbearia-alerta-diario-8003:candidata` (`sha256:3f516ff87a0a373006ee50d78f85e8b623f5cfab08dbb15b053dbe6563a68c38`, contexto `402643b1eb14481f8f21b3d77578f56b`), `app` recriado mantendo `db` (27 tabelas e os 2 registros `aceito_api` de hoje preservados, zero reenvio duplicado) e `evolution` intactos.



## Ativação autorizada — Repescagem Automática das 10:00 (`27 → 29` tabelas) na porta 8003 — 03/12/2026

- **Autorização:** solicitada expressamente pelo usuário ("sim") após aprovação definitiva do Revisor Independente (`8/8` SQLite + `9/9` PostgreSQL 15.18 descartável).
- **Backup consistente (27 tabelas, READ ONLY, fora do Git):**
  `C:\Users\Thiago Silva\AppData\Local\BarbeariaBackups\promocoes-8003\20261203T182708Z-be353070\banco-8003.dump`
  SHA256: `a4d25fb1f76a243a70f90793782ae918ba5084dbf305e9f2e027b3affe50f4d0`
- **Imagem construída offline (`--pull=false --network=none`):**
  - Backup preservado: `barbearia-alerta-diario-8003:antes-repescagem10h-20261203`.
  - Nova imagem: `barbearia-alerta-diario-8003:candidata` (`sha256:a7fa6df6d3eae16a26f85c6b613b86c1c6b0b611bcd2d7b94a8121d8992f910f`), contexto `7e99c993ef3f4b9d9e3855339c39a583` (`160` fontes, zero `.env`).
- **Migração aditiva aplicada:** `migrar_repescagem_10h.py --aplicar-autorizado` → **29 tabelas públicas** confirmadas (`27` anteriores preservadas + `promocao_alertas_enviadas_dia` + `promocao_alertas_repescagem`).
- **Container `app` recriado (`compose.alerta-diario-8003.disparo-real.yaml`):** `db` e `evolution` intactos.
  - Flags efetivas: `PROMOCOES_8003_ATIVAR=1`, `PROMOCOES_8003_AUTOMACOES=1`, `PROMOCOES_8003_ALERTA_DIARIO=1`, `PROMOCOES_8003_ALERTA_DIARIO_DISPARO_REAL=1`, `PROMOCOES_8003_FAMILIA=1`, `PROMOCOES_8003_REPESCAGEM_10H=1`, `PROMOCOES_8003_AVISOS_V2=0`.
  - Conferências no ar às `15:30`: `/health` `200`, `/static/js/familia_agendamentos.js` `200`, `/cliente` `200`, `/cliente/preferencias/ofertas` `404`, startup limpo e zero envio fora da janela `08:00–11:59`.
