# Montagem descartável de avisos para o Frontend

29/11/2026. Checkout: `C:/projetos/barbearia-automatica-git`, branch `preparacao/ambiente-seguro`.

Esta montagem atende à solicitação do Frontend na coordenação: rotas reais de preferência/OTP/descadastro, painel/prévia/aceite e status, com CentralAvisos e ExpedidorOfertas reais, SQLite novo e transporte só em memória. Não importa app.main, não executa lifespan da aplicação, não monta Agenda, não usa Docker/Evolution nem o banco/configuração da8003. Não modifica .env. Cada execução tem banco/chaves/sessões próprios; tudo é removido ao encerrar normalmente.

## Iniciar e parar somente a fixture

No PowerShell, em processo separado da aplicação:

```powershell
Set-Location C:\projetos\barbearia-automatica-git
.\.venv\compat311\Scripts\python.exe -X utf8 -B tests/frontend_avisos_fixture.py
```

A saída informa `http://127.0.0.1:<porta-livre>/__fixture`. Abrir esse endereço; não usar a8003. Porta padrão0 pede uma porta livre ao sistema. Para fixar outra porta, por exemplo:

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B tests/frontend_avisos_fixture.py --porta 8767
```

Se ocupada, o processo falha em bind; não encerra o serviço que a ocupa.8003/8081/5432 são recusadas. O servidor aceita somente loopback, e a fixture bloqueia DNS/conexões externas. Não aceita DATABASE_URL, banco, credencial, host remoto ou Compose por parâmetro. Não usar reload, não apontar para arquivos de banco existentes e não montar este módulo em main/entrada8003.

Parar com **Ctrl+C apenas no terminal da fixture**. O contexto fecha engine e remove seu diretório temporário próprio; não executa stop/rm em Docker ou outro processo. Encerramento forçado do processo pode impedir cleanup; prefira a saída normal. Reiniciar cria uma nova amostra vazia de promoções/consentimentos, sem reaproveitar sessões ou chaves.

Teste HTTP curto, que inicia em porta livre e encerra/limpa automaticamente:

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B tests/frontend_avisos_fixture.py --verificar
```

## Perfis e dados de amostra

Em `/__fixture`, selecionar admin, super_admin, recepcao, cliente_1, cliente_2 ou anonimo. A troca é POST com CSRF exclusivo da fixture e somente cria a sessão fictícia; não testa senhas/login reais. Os perfis usam as mesmas chaves de sessão que os endpoints reais esperam. Trocar perfil reinicia o nonce da sessão; conclua o OTP antes de trocar de cliente. Para validar cliente e administrador simultaneamente, use contextos independentes do navegador.

Amostra: dois clientes fictícios sem consentimento inicial, dois profissionais, Corte80,00 e Barba40,00. Nenhum registro real é importado. Relógio inicial **02/01/2030 às12:00UTC (09:00 America/Sao_Paulo)**. Datas da promoção devem ser coerentes com esse relógio; datas atuais da máquina podem representar oferta vencida na fixture. Pode usar promoção sem limites de data para o primeiro percurso.

Links na página de controle abrem `/admin/promocoes` e `/cliente/preferencias/ofertas`. Outros módulos do menu administrativo não são montados e podem retornar404 **nesta fixture**; não seguir para a8003 como fallback. `/login` volta ao seletor fictício. Arquivos estáticos vêm do checkout, sem alteração de templates. Contador/lista de notificações são stubs vazios para o script comum, sem acesso ao módulo de notificações real.

## Código e mensagens simulados

A própria página `/__fixture` exibe a caixa sintética; atualizar a página após solicitar código. A saída de terminal não imprime código, telefone ou link individual. O cliente deve aderir e confirmar o código pelos **endpoints reais** de preferência; nenhum atalho pré-autoriza opt-in. O código só aparece na caixa de simulação, nunca no DTO de verificar-posse.

Para harness HTTP, `GET /__fixture` com Accept application/json entrega fixture_csrf, relógio, modo, mensagens **fictícias**, campanhas agregadas/status_url e último ciclo. Esses diagnósticos são exclusivos da fixture; não são contrato de exposição de destinatários da aplicação. O endpoint real de status continua sem lista, telefone ou corpo individual.

Selecionar o perfil cliente_1 e abrir preferências: GET com Accept application/json fornece csrf_token/texto_versao; POST verificar-posse recebe ofertas_aceite=1/ofertas_texto_versao/CSRF; ler o código sintético; POST confirmar-posse envia desafio_id/codigo/CSRF na mesma sessão. A página mínima existente usa formulários e ainda aguarda a interação completa do Frontend. O contrato completo permanece em `docs/AVISOS_PROMOCIONAIS_IMPLEMENTACAO.md`.

## Controles para reproduzir cenários

`POST /__fixture/controle` recebe fixture_csrf, acao, valor. A página fornece um formulário para isso. Nenhum controle atua em outro banco ou serviço.

| Ação | Valor | Efeito descartável |
| --- | --- | --- |
| catalogo | preço exato, por exemplo90.00 | Atualiza somente o preço do corte fictício; provoca revalidação real da prévia. |
| publico |1 ou2 | Revoga a preferência desse cliente fictício pelo serviço real, mudando público e cancelando pendentes. |
| avancar |0 a172800 segundos | Avança o relógio da fixture; não altera o relógio do Windows.601 expira a prévia;301 expira OTP;86401 permite testar prazo de campanha. |
| materializar | ignorado | Gera os payloads cifrados e links uma vez, sem enviar mensagem. |
| modo |aceito_api/rejeitado/incerto/nao_enviado | Define o próximo resultado do transporte **em memória**. Não altera a Evolution. |
| ciclo |1 a25 | Executa um ciclo real de fila com transporte simulado; espaçamentos avançam o relógio fictício, sem esperar tempo real. |
| manter | ignorado | Recupera/cancela/limpa somente registros temporários; não envia. |
| ponte |0 ou1 | Liga/desliga a ponte e o modo simulado desta amostra. Com0, validar o POST legado303 do painel, sem campanha ou envio. Não muda flags/env da8003. |

`POST /__fixture/perfil` recebe fixture_csrf/perfil. CSRF ausente é403; perfil/ação/valor inválido400. A origem do Host e o cliente da conexão são restritos a loopback. Não hospedar controles de fixture na rede nem copiá-los para routers de produto.

## Percursos para o Frontend

1. **Preferência e caixa:** cliente_1, solicitar e confirmar o OTP usando a caixa. Novo opt-in deve aparecer ativo; cadastro comum não implica adesão.
2. **Serviço/Combo:** trocar para admin, cadastrar oferta e verificar texto, público elegível, total programado, janela e expiração na prévia real. Para combo selecionar os dois serviços, datas/dias/horas e profissional; concluir apenas com o clique de confirmação.
3. **409 real:** manter a prévia aberta e, em outra aba/contexto, mudar catalogo ou revogar publico. Confirmar a prévia antiga deve retornar409 com novos termos/contagens/token, sem persistir promoção/campanha. Só novo clique grava. Avançar601 reproduz a prévia expirada.
4. **Status:** após303, usar status_url publicado no resultado/diagnóstico sintético. Antes do ciclo, intenções contam como pendentes; depois do ciclo, modo aceito_api gera aceitação pela API, sem afirmar entrega. Modo incerto fica incerto e outro ciclo não repete automaticamente. Nunca presumir que os1000 destinos caberão no prazo.
5. **Descadastro:** executar um ciclo aceito e copiar o link da mensagem fictícia. Para verificar cancelamento, criar outra campanha para o mesmo cliente sem executar seu ciclo. GET do link antigo somente confirma; POST com CSRF revoga e cancela a campanha pendente, mantendo o primeiro envio aceito e mensagens transacionais fora da montagem.
6. **Expiração/Off:** avançar além do prazo e executar manter: pendentes cancelam sem envio. Ponte0 mantém o formulário/303 anterior sem registro de campanha; reativar a ponte não envia retroativamente promoções criadas no modo ausente.

## ASGI e recursos do navegador

Em teste/harness Python da raiz:

```python
from frontend_avisos_fixture import ambiente_avisos_frontend  # tests/ no sys.path

async with ambiente_avisos_frontend() as ambiente:
    app = ambiente.app
    # HTTPX ASGITransport(app=app), base_url=http://testserver
    # Ou servidor temporário próprio de loopback, passando a mesma origem à factory.
```

A factory só aceita origem HTTP de loopback/testserver, cria seu próprio SQLite e substitui get_db por sessions desse engine. Não aceita engine/DSN externos. Usar em **processo de teste descartável**, não dentro da aplicação em uso. A fixture altera variáveis somente na memória desse processo e as restaura ao sair; jamais lê ou grava .env.

Para navegador, as respostas da fixture bloqueiam recursos externos por CSP. O template base real referencia CDNs; o Frontend deve usar seus assets locais/harness para avaliação visual, respeitando a política, sem modificar produto só para acomodar a fixture. Sem CSS local, não declarar validação de aparência/responsividade. Preferências/descadastro preservam a CSP estrita fornecida pelos routers reais; necessidade de script/estilo deve ser reproduzida na integração antes de solicitar ajuste mínimo ao Backend.

O smoke/testes desta entrega verificam HTTP/ASGI e HTML dos endpoints reais. Não equivalem à navegação Chromium nem validam HTTPS público, logs de proxy ou a interface final do OTP/status. A origem loopback não atende ao gate de expedição real. Expedição real permanece indisponível.

## Evidências

Resultados medidos serão registrados por acréscimo na coordenação após a rodada de montagem. A validação anterior42 cenários por banco e21 regressões permanece histórica/separada; não será declarada reexecutada por esta fixture. Nesta entrega não há ajuste de código de produto sem lacuna reproduzida.


Validação de29/11/2026: **8 testes em91.929s, OK**, sem falhas ou reexecuções, pelo comando `.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_frontend_avisos_montagem.py -q`. Cleanup de todos os casos confirmou remoção do banco/diretório temporários. Smoke `--verificar` passou em HTTP loopback, exit0, processo5.123s; a porta54822 daquela rodada já foi encerrada. Não é URL de ambiente ainda ativo. Nenhuma lacuna de produto reproduzida, nenhum arquivo de app alterado. Sem Chromium/PostgreSQL/suíte completa nesta entrega; resultados antigos continuam separados. Detalhes na entrada de montagem descartável pronta na coordenação.
