# Promoções flexíveis — Fase 1

Implementação opcional, autorizada exclusivamente em ambientes descartáveis. Não registrada em `app/main.py`/`local_dev.py`, não importada pelo `app/models/__init__.py`, sem menu e sem alteração no banco existente. Não ativar em uso real antes de integrar e homologar agendamento, caixa e financeiro.

## Regra de preço garantido

O valor líquido confirmado é a garantia: serviço de R$ 80 reservado por R$ 40 mantém R$ 40 mesmo após pausar/excluir a promoção ou alterar o preço do catálogo. A garantia copia itens, preços unitários, quantidades, bruto, desconto, líquido, regra/versionamento, contexto e instante. Não reaplicar uma porcentagem antiga sobre preço novo. No caixa futuro, comparar a garantia com ofertas atuais e escolher o menor total; promoção atual melhor pode reduzir ainda mais.

Na Fase 1 isso foi implementado/testado no motor, no construtor e na persistência de snapshots descartáveis. Nenhum agendamento ou pagamento real já utiliza a garantia. Relatórios atuais não foram alterados. Nas fases 2/3, criação/remarcação e pagamento precisam gravar os respectivos termos na mesma transação das operações existentes; não publicar uma promessa de desconto antes disso.

## Arquivos e estrutura

- `app/services/promocao_service.py`: motor puro sem banco/rede/relógio global.
- `app/models/promocao.py`: `BasePromocoes` separada; oito tabelas opcionais.
- `app/services/promocao_admin_service.py`: persistência, versões, transações sem commit próprio e construção de snapshots.
- `app/routers/admin_promocoes.py` e `app/templates/admin/promocoes.html`: painel montado somente no aplicativo ASGI de teste.
- `app/core/auth.py`: helper adicional `require_promotions_access`; não muda permissões das rotas atuais.
- `migrar_promocoes.py`: funções explícitas de criação/reversão, sem URL, engine, leitura de .env, CLI ou commit automático.

| Tabela | Responsabilidade |
| --- | --- |
| `promocoes` | Identidade UUID, versão, alvo/desconto, vigência, estado e revisão de vínculos. |
| `promocao_servicos` | Serviço avulso ou componentes completos do combo. |
| `promocao_produtos` | Produtos selecionados; escopo TODOS não precisa de vínculos. |
| `promocao_barbeiros` | Profissionais selecionados; escopo TODOS não precisa de vínculos. |
| `promocao_dias_semana` | Segunda=0 a domingo=6; vazio significa todos. |
| `agendamento_promocoes_snapshot` | Revisão/contexto e totais garantidos de um agendamento. |
| `agendamento_promocao_itens` | Itens, nomes, quantidade, preço bruto unitário e rateio congelados. |
| `agendamento_promocao_aplicacoes` | Composição das ofertas, regra e líquido de cada grupo coberto. |

Uma revisão vigente por agendamento (índice único parcial) e número de revisão único por agendamento. Desativar a revisão antiga antes de inserir a nova, na mesma transação. Campos copiados não dependem do catálogo; promoção viva tem FK nullable ON DELETE SET NULL e identidade/versionamento copiados. O snapshot acompanha a exclusão do agendamento por CASCADE: não é um histórico financeiro independente e não substitui o registro de pagamento.

Representação monetária reutiliza `ValorMonetario`: exata em SQLite e PostgreSQL, validada em Decimal. Valores não negativos, menores que 10²⁰ e com no máximo duas casas; sem conversão por float. Validações ORM conferem somas, bruto = unitário × quantidade, líquido = bruto − desconto, referências e ausência de sobreposição. Atualizações dos termos via ORM são recusadas; somente `vigente=False` é permitido na raiz. SQL direto/inserções avulsas fora do escritor não têm todas essas garantias: não autorizar novos escritores sem validar o conjunto. A migração confere tipos, colunas, PK, unicidades, checks, FKs e índices.

## Cálculo

- Contexto recebido explicitamente: data e hora locais de America/Sao_Paulo e profissional. O motor não converte fuso nem escolhe a data atual. A integração deverá fornecer o contexto do atendimento, inclusive produtos adicionados no caixa.
- Datas/horas inclusivas; limites opcionais significam ausência de restrição. Faixa cruzando meia-noite é recusada. Sem hora, oferta com faixa horária não é elegível; futura vitrine deve indicar estimativa quando o contexto estiver incompleto.
- Alvos SERVICO (um ID), COMBO (dois ou mais distintos) e PRODUTO (TODOS/SELECIONADOS). Sem links duplicados/incompatíveis; catálogos/profissionais devem existir no cadastro.
- PRECO_FIXO, PERCENTUAL (>0 até 100) ou VALOR_DESCONTO (>0); preço fixo zero permitido. Não aumenta o preço e não produz líquido negativo.
- Serviço tem quantidade 1. Produtos são linhas independentes por SKU: fixo e abatimento por unidade, percentual sobre total da linha com arredondamento HALF_UP em centavos. Não há combo de produtos.
- Busca global exata entre combos/avulsos compatíveis, sem empilhar sobre o mesmo item. Um combo compete com a soma das ofertas independentes; não usa escolha gulosa. Desempate estável por ID e metadados, com preferência da garantia na identidade empatada.
- Rateio por maiores restos em centavos, desempate pela chave do item, preservando exatamente o desconto total.
- Limites por cálculo: 64 linhas, 16 serviços e 128 regras/garantias. Excesso gera erro; não truncar catálogo nem ocultar ofertas para caber. A futura consulta deve filtrar regras elegíveis sem perder candidatas e tratar o erro explicitamente.
- Garantias recebidas como `GarantiaPromocao` são preços finais dos grupos completos de serviços; exigem contexto compatível. Alteração material deve reconstruir o conjunto com novo aceite (Fase 2); mudanças só de nome/telefone não devem reprecificar.

## Painel e transações

Contrato detalhado em `API_DOCUMENTATION.md`. Sessão administrativa válida, papéis admin/super_admin; recepção recebe 403. Visitante/cliente sem sessão administrativa válida é redirecionado ao login. Todos os POSTs têm CSRF da sessão; GET de remoção só confirma. Não há API pública nova.

Edições, mudança de estado e remoção exigem versão atual. Ativar/pausar envia estado desejado; repetição não inverte o estado. Versão antiga retorna 409. Paginação de 25 registros, ID decrescente. Domínio inválido retorna 400, ausente 404, infraestrutura 503 genérico; rollback evita persistência parcial. Router confirma a transação; serviços só fazem flush.

PostgreSQL usa mutex transacional do módulo antes dos locks de promoção/catálogo. SQLite exige FKs habilitadas e reserva escrita antes das alterações. O teste concorrente PostgreSQL observa espera real em pg_locks, sem aumentar timeouts.

O helper de exclusão de catálogo é apenas preparação: bloqueia se houver atendimento futuro, inclusive referência em snapshot vigente; para passado permite desvincular, pausa e marca ofertas para revisão. Não exclui o próprio catálogo. Não está conectado às rotas atuais. Antes de instalar essas tabelas em qualquer banco persistente, integrar a guarda, seus locks e as regras de exclusão aos caminhos reais; FKs RESTRICT impedem remoção cega dos vínculos. Revisar todos os caminhos HTML/API e concorrência com criação/remarcação.

## Migração e reversão

Somente testes descartáveis podem chamar `criar_estrutura_promocoes(conn, autorizado=True)` dentro da transação controlada. Exige tabelas-pai compatíveis e nenhuma tabela opcional existente; SQLite exige PRAGMA foreign_keys=ON previamente. Não executar contra o banco local em uso ou produção. A autorização desta entrega não inclui instalação persistente.

`reverter_estrutura_promocoes(conn, autorizado=True)` confere o esquema, bloqueia a estrutura e recusa reversão se qualquer tabela opcional contiver dados. Em teste, encerrar e descartar o banco/contêiner é o rollback preferido. Com dados futuros reais será necessário plano separado de backup/reconciliação; não apagar snapshots para permitir downgrade. Como o módulo não foi registrado nem aplicado, o comportamento existente permanece fora dele. Para desfazer arquivos, revisar o diff próprio e preservar alterações de outros agentes; não usar reset/checkout geral.

## Verificações

Comandos na raiz do checkout `preparacao/ambiente-seguro`:

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p 'test_promotions_*.py' -q
.\.venv\compat311\Scripts\python.exe -X utf8 -B tests/run_promotions_postgresql.py
```

As fixtures usam SQLite em memória e app ASGI próprio sem lifespan; bloqueiam integrações externas e simulam credenciais. O executor PostgreSQL aceita apenas contexto Docker Desktop local, imagem já disponível, contêiner novo identificado, armazenamento descartável, porta aleatória em loopback e bloqueio de rede externa/WhatsApp; remove o contêiner ao finalizar. Não usar docker compose do projeto como teste deste módulo.

Cobertura: menor total global, sobreposição/desempate, precisão/rateio/quantidade, contextos, limites, autorização, CSRF, CRUD/versão, erro e rollback, HTML escapado, paginação, preço de catálogo intacto, snapshot40 após pausar/excluir, revisão vigente única, exclusão futura/passada de catálogo, migração/reversão segura e concorrência PostgreSQL. Resultados efetivamente executados ficam por acréscimo em `docs/COORDENACAO_AGENTES.md`, separados dos resultados PostgreSQL históricos. Renderização testada por ASGI/Jinja; responsividade/interação visual em navegador ainda requer revisão Frontend.

## Próximas fases

Fase 2: fechar consulta autenticada de preços, estimativa versus garantia, consentimento do novo valor em remarcação e snapshot atômico em todos os caminhos de criação/edição (público/admin/API/fila). Mapear ordem de locks, alteração concorrente de regras/catálogo e reconstrução das garantias.

Fase 3: caixa recalcula no servidor, preserva preço garantido/aceita oferta melhor, calcula produtos pelo contexto do atendimento e restringe retirada da garantia a admin/super_admin com motivo auditado. Congelar bruto, desconto e líquido efetivamente pagos, estoque e flags na mesma transação; atualizar estrutura/escritor financeiro e relatórios sem quebrar a igualdade subtotal = unitário × quantidade nem misturar estimativas legadas com valores registrados.

Não ativar menu/painel ou prometer descontos no sistema em uso antes da autorização de integração e da homologação final. Sem commit, push ou deploy nesta entrega.


## Correção de identidade de promoção — 28/11/2026

Mutações de promoção existente exigem o campo `chave` com o UUID persistido, além do ID e da versão. `salvar_promocao`, `definir_estado` e `remover_promocao` conferem chave/versão após obter o registro sob o lock existente, antes de alterar valores, vínculos ou estado. Chave ausente, vazia ou diferente em um alvo existente retorna ConflitoPromocao/HTTP409, sem alteração; registro ausente mantém404. CSRF/permissões continuam obrigatórios e independentes da chave. URLs/métodos/campos anteriores preservados.

Formulário de edição recebe `valores['chave']`; ao reapresentar erro mantém a chave originalmente enviada, sem substituir pela de eventual registro novo com mesmo ID. Formulários de estado/remoção enviam a chave do registro exibido. Criação não envia esse campo e gera UUID no servidor, ignorando eventual chave forjada. Esse UUID já existia no model: não há alteração de esquema/migração ou banco persistente. Formulários antigos sem chave precisam ser recarregados. Módulo continua inativo fora dos testes descartáveis.
