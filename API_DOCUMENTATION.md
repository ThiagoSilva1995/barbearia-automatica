# 📚 Documentação da API - Barbearia do Thales

## 🚀 Acesso à Documentação Interativa

O sistema possui **documentação automática e interativa** disponível em múltiplos formatos:

### 1. **Swagger UI** (Recomendado)
- **URL**: http://localhost:8000/docs
- **Características**: 
  - Interface interativa
  - Teste de endpoints diretamente do navegador
  - Validação de schemas
  - Exemplos de request/response

### 2. **ReDoc**
- **URL**: http://localhost:8000/redoc
- **Características**:
  - Documentação em formato de página única
  - Navegação por seções
  - Visualização mais limpa

### 3. **OpenAPI JSON**
- **URL**: http://localhost:8000/openapi.json
- **Características**:
  - Schema completo em JSON
  - Para integração com outras ferramentas
  - Geração de clientes SDK

---

## 📋 Endpoints da API REST

### 👤 Clientes (`/api/clientes`)

| Método | Endpoint | Descrição |
|--------|----------|-----------|
| `GET` | `/api/clientes/` | Listar todos os clientes |
| `GET` | `/api/clientes/{id}` | Buscar cliente por ID |
| `GET` | `/api/clientes/telefone/{telefone}` | Buscar por telefone |
| `GET` | `/api/clientes/aniversariantes/{mes}/{dia}` | Aniversariantes do dia |
| `POST` | `/api/clientes/` | Criar novo cliente |
| `PUT` | `/api/clientes/{id}` | Atualizar cliente |
| `DELETE` | `/api/clientes/{id}` | Excluir cliente |
| `PATCH` | `/api/clientes/{id}/aniversario` | Marcar aniversário enviado |

### 📅 Agendamentos (`/api/agendamentos`)

| Método | Endpoint | Descrição |
|--------|----------|-----------|
| `GET` | `/api/agendamentos/` | Listar agendamentos (com filtros) |
| `GET` | `/api/agendamentos/{id}` | Buscar agendamento por ID |
| `GET` | `/api/agendamentos/cliente/{cliente_id}` | Agendamentos de um cliente |
| `GET` | `/api/agendamentos/barbeiro/{barbeiro_id}` | Agendamentos de um barbeiro |
| `GET` | `/api/agendamentos/hoje` | Agendamentos de hoje |
| `GET` | `/api/agendamentos/semana` | Agendamentos da semana |
| `GET` | `/api/agendamentos/horarios-disponiveis` | Horários da marcação administrativa por dia, profissional e serviços |
| `POST` | `/api/agendamentos/` | Criar novo agendamento |
| `PUT` | `/api/agendamentos/{id}` | Atualizar agendamento |
| `DELETE` | `/api/agendamentos/{id}` | Cancelar agendamento |
| `POST` | `/api/agendamentos/{id}/pagar` | Confirmar pagamento |

---

## 🧪 Exemplos de Uso

### Exemplo 1: Listar Clientes

```bash
curl -X GET "http://localhost:8000/api/clientes/?limit=10"
```

**Resposta:**
```json
[
  {
    "id": 1,
    "nome": "João Silva",
    "telefone": "5573999999999",
    "data_nascimento": "1990-05-15",
    "parabens_enviado": false
  }
]
```

### Exemplo 2: Criar Cliente

```bash
curl -X POST "http://localhost:8000/api/clientes/" \
  -H "Content-Type: application/json" \
  -d '{
    "nome": "Maria Santos",
    "telefone": "73988887777",
    "data_nascimento": "1995-08-20"
  }'
```

### Exemplo 3: Criar Agendamento

```bash
curl -X POST "http://localhost:8000/api/agendamentos/" \
  -H "Content-Type: application/json" \
  -d '{
    "cliente_id": 1,
    "barbeiro_id": 1,
    "data": "2026-07-10",
    "hora": "14:30",
    "servico_ids": [1, 2]
  }'
```

### Exemplo 4: Buscar Aniversariantes

```bash
curl -X GET "http://localhost:8000/api/clientes/aniversariantes/7/9"
```

**Resposta:** Clientes que fazem aniversário em 9 de julho

---

## 🔍 Filtros e Paginação

### Paginação
```bash
# Pular primeiros 10 e retornar próximos 20
GET /api/clientes/?skip=10&limit=20
```

### Filtros de Agendamentos
```bash
# Agendamentos de uma data específica
GET /api/agendamentos/?data=2026-07-10

# Agendamentos de um barbeiro
GET /api/agendamentos/?barbeiro_id=1

# Apenas agendamentos pagos
GET /api/agendamentos/?pago=true

# Combinando filtros
GET /api/agendamentos/?data=2026-07-10&barbeiro_id=1&pago=false
```

---

## 📊 Códigos de Status HTTP

| Código | Significado | Descrição |
|--------|-------------|-----------|
| `200` | OK | Requisição bem-sucedida |
| `201` | Created | Recurso criado com sucesso |
| `204` | No Content | Requisição bem-sucedida sem conteúdo (ex: DELETE) |
| `400` | Bad Request | Dados inválidos na requisição |
| `404` | Not Found | Recurso não encontrado |
| `409` | Conflict | Conflito (ex: horário já ocupado) |
| `422` | Unprocessable Entity | Erro de validação |
| `500` | Internal Server Error | Erro interno do servidor |

---

## 🔐 Autenticação

### Área Pública (Cliente)
- **Sem autenticação necessária**
- Acesso via telefone
- Endpoints: `/cliente/*`

### Área Administrativa
- **Requer login com senha**
- Session-based authentication
- Endpoints: `/home`, `/agendamentos`, `/configuracoes`, etc.

### API REST
- **Atualmente sem autenticação** (pode ser adicionada no futuro)
- Endpoints: `/api/*`

---

## 🛠️ Ferramentas Úteis

### 1. **Postman**
- Importe o OpenAPI JSON: http://localhost:8000/openapi.json
- Teste todos os endpoints com interface gráfica

### 2. **Insomnia**
- Similar ao Postman
- Importe o schema OpenAPI

### 3. **curl**
```bash
# Listar clientes
curl http://localhost:8000/api/clientes/

# Criar cliente
curl -X POST http://localhost:8000/api/clientes/ \
  -H "Content-Type: application/json" \
  -d '{"nome":"Teste","telefone":"73999999999","data_nascimento":"2000-01-01"}'
```

### 4. **Python (requests)**
```python
import requests

# Listar clientes
response = requests.get("http://localhost:8000/api/clientes/")
clientes = response.json()

# Criar agendamento
data = {
    "cliente_id": 1,
    "barbeiro_id": 1,
    "data": "2026-07-10",
    "hora": "14:30",
    "servico_ids": [1, 2]
}
response = requests.post("http://localhost:8000/api/agendamentos/", json=data)
```

---

## 📝 Schemas Pydantic

### Cliente

**ClienteCreate:**
```json
{
  "nome": "string (min 3 caracteres)",
  "telefone": "string (10-15 dígitos)",
  "data_nascimento": "date (YYYY-MM-DD)"
}
```

**ClienteResponse:**
```json
{
  "id": 1,
  "nome": "João Silva",
  "telefone": "5573999999999",
  "data_nascimento": "1990-05-15",
  "parabens_enviado": false
}
```

### Agendamento

**AgendamentoCreate:**
```json
{
  "cliente_id": 1,
  "barbeiro_id": 1,
  "data": "2026-07-10",
  "hora": "14:30",
  "servico_ids": [1, 2],
  "produto_ids": [],
  "duracao_minutos": 60
}
```

**AgendamentoResponse:**
```json
{
  "id": 1,
  "cliente_id": 1,
  "barbeiro_id": 1,
  "data": "2026-07-10",
  "hora": "14:30:00",
  "servico_ids": [1, 2],
  "produto_ids": [],
  "pago": false,
  "is_confirmed": false,
  "duracao_minutos": 60
}
```

---

## 🚨 Tratamento de Erros

Todos os endpoints retornam erros no formato:

```json
{
  "detail": "Mensagem descritiva do erro"
}
```

**Exemplos:**

```json
// 404 Not Found
{
  "detail": "Cliente com ID 999 não encontrado"
}

// 409 Conflict
{
  "detail": "Horário indisponível: já existe um agendamento neste horário"
}

// 400 Bad Request
{
  "detail": "Já existe um cliente cadastrado com o telefone 5573999999999"
}
```

---

## 🔄 Integração com Frontend

### JavaScript (Fetch API)
```javascript
// Listar clientes
fetch('http://localhost:8000/api/clientes/')
  .then(response => response.json())
  .then(clientes => console.log(clientes));

// Criar agendamento
fetch('http://localhost:8000/api/agendamentos/', {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json',
  },
  body: JSON.stringify({
    cliente_id: 1,
    barbeiro_id: 1,
    data: '2026-07-10',
    hora: '14:30',
    servico_ids: [1, 2]
  })
})
.then(response => response.json())
.then(data => console.log(data));
```

---

## 📞 Suporte

Para dúvidas sobre a API:
- **Documentação Interativa**: http://localhost:8000/docs
- **Schema OpenAPI**: http://localhost:8000/openapi.json
- **Email**: contato@barberiathales.com.br

---

**Última atualização**: Julho de 2026  
**Versão da API**: 1.0.0

## Atualização de campos financeiros pelo PUT

`PUT /api/agendamentos/{agendamento_id}` mantém os campos existentes, mas retorna
**409 Conflict**, sem aplicar as demais alterações da requisição, quando houver:

- Troca de `pago` de falso para verdadeiro ou de verdadeiro para falso.
- Mudança da lista `produto_ids`.
- Mudança de `servico_ids` em um agendamento já pago.

Em agendamentos ainda não pagos, reenviar o status e os conjuntos de IDs atuais é permitido e não movimenta estoque.
Serviços de agendamentos ainda não pagos continuam editáveis, com validação de duração e conflito.

A confirmação continua em `POST /api/agendamentos/{agendamento_id}/pagar`,
com `servico_ids` e `produtos_qtd` (JSON de produto para quantidade) nos parâmetros
já existentes. Esse fluxo calcula a cobrança e baixa o estoque.

O PUT não implementa estorno nem ajuste de venda já paga. Esses casos exigem
definição de um fluxo financeiro próprio; não devem ser simulados alternando `pago`.

## Agendamentos pagos encerrados

Após o pagamento, o agendamento é somente leitura. O PUT e o DELETE retornam 409,
inclusive para requisições sem mudanças. As telas administrativas e do cliente
bloqueiam edição e exclusão; as ações não são exibidas na agenda. A fila também
não pode remarcar um agendamento pago. A exclusão de um cliente com agendamentos
pagos é recusada para preservar o histórico. Consulta e relatórios continuam disponíveis.


## Disponibilidade da marcação administrativa

Consulta autenticada para `admin`, `recepcao` e `super_admin`, usando a sessão administrativa existente:

```text
GET /api/agendamentos/horarios-disponiveis?data=2030-01-03&barbeiro_id=1&servico_ids=1&servico_ids=2
```

`data`, `barbeiro_id` e pelo menos um `servico_ids` são obrigatórios. Enviar cada serviço como uma ocorrência da chave `servico_ids`, sem separar IDs por vírgula. IDs duplicados são considerados uma única vez; IDs desconhecidos são recusados. A duração corresponde à soma atual dos serviços cadastrados, com o mesmo fallback de 30 minutos da gravação.

Resposta de exemplo, considerando serviços fictícios de 20 e 45 minutos e dia livre:

```json
{
  "data": "2030-01-03",
  "barbeiro_id": 1,
  "servico_ids": [1, 2],
  "duracao_minutos": 65,
  "passo_minutos": 10,
  "buffer_minutos": 0,
  "horarios_disponiveis": ["00:00", "00:10"]
}
```

A lista do exemplo está abreviada. Os candidatos reais vão de 00:00 a 23:50, a cada dez minutos, filtrados pelos conflitos do profissional. A administração mantém a possibilidade de marcar fora do expediente, aos domingos, no passado e em dias com bloqueio de expediente. Não se aplica o buffer público de dez minutos: atendimentos adjacentes são permitidos. A duração pode atravessar a meia-noite, considerando também ocupações das datas vizinhas. A resposta tem `Cache-Control: no-store` e não contém dados de clientes.

Respostas: **200** para consulta válida (lista pode estar vazia); **401** sem sessão administrativa válida; **404** para profissional ou serviço inexistente; **422** para parâmetros ausentes/inválidos. Falhas internas não devem ser tratadas pela interface como uma lista vazia. A consulta não grava nem reserva horários. O `POST /marcar-horario` continua revalidando ao salvar; um horário pode ser ocupado após a consulta.

Integração do Frontend: ler os campos existentes `data`, `barbeiro` e os checkboxes `servico`; mapear estes dois últimos para `barbeiro_id` e `servico_ids` na consulta. Refazer a consulta ao mudar qualquer seleção. Limpar uma hora que deixou de ser válida, bloquear envio enquanto carrega ou ocorre erro, não consultar sem serviço/profissional/data válidos e impedir que uma resposta antiga sobrescreva uma seleção mais recente. Preservar o envio final do formulário com os nomes `cliente`, `barbeiro`, `data`, `hora` e `servico`, na rota e método existentes. Esta entrega do Backend não altera o template nem implementa seus eventos.


### Disponibilidade na edição administrativa

A mesma consulta aceita agora `agendamento_id` opcional, inteiro positivo:

```text
GET /api/agendamentos/horarios-disponiveis?agendamento_id=42&data=2030-01-03&barbeiro_id=1&servico_ids=1&servico_ids=2
```

Com esse parâmetro, o agendamento precisa existir e não estar pago. Somente esse ID é excluído do cálculo de conflitos; os demais continuam ocupando seus intervalos, independentemente de confirmação/pagamento. A autorização permanece para admin, recepcao e super_admin. A resposta conserva todas as chaves da criação e acrescenta `agendamento_id` com o ID validado. Não retorna cliente, telefone ou outros dados da reserva.

Na edição, se não houver serviços selecionados, omitir todas as ocorrências de `servico_ids`. A resposta terá `servico_ids: []` e `duracao_minutos: 30`, correspondendo ao POST atual. Não enviar valor vazio ou IDs separados por vírgula. Com serviços, somar cada ID válido uma vez e usar 30 minutos quando a soma não for positiva. Serviços desconhecidos continuam recusados. Sem `agendamento_id`, continua obrigatório informar serviços, com o contrato de criação anterior preservado.

A grade regular permanece de 00:00 a 23:50, a cada dez minutos, com buffer zero e duração completa, inclusive conflitos entre datas. Quando data e barbeiro da consulta coincidirem com os salvos, o horário atual também será incluído em HH:MM se couber na duração recalculada e não conflitar com outra reserva. Essa opção pode ter minuto fora da grade (exemplo 09:07) ou estar depois de 23:50 (exemplo 23:57). Segundos são desconsiderados, como no POST HH:MM, sem modificar o registro. A lista permanece ordenada e sem duplicações. Ao mudar data ou barbeiro, não é acrescentada essa opção especial; horários regulares disponíveis continuam válidos. `passo_minutos: 10` descreve a grade regular, não restringe o minuto salvo adicional.

Respostas adicionais: **404** para agendamento inexistente; **409** para agendamento pago; **422** para ID malformado/não positivo. Permanecem 401 para sessão inválida, 404 para profissional/serviço inexistente e 200 com lista possivelmente vazia. Sucesso mantém `Cache-Control: no-store`. É consulta sem escrita, sem envio de WhatsApp e sem reserva: o POST de edição revalida disponibilidade e pagamento ao salvar.

Integração pendente do Frontend: consultar sempre com o ID da edição e refazer ao mudar data, barbeiro ou serviços, inclusive ao desmarcar todos. Preservar a seleção apenas se ela estiver na resposta atual; não reinserir o horário salvo por conta própria quando a API o recusar. Bloquear envio durante carga/falha e descartar respostas antigas. O GET/template antigo ainda usa sua lista inicial anterior; ela não substitui esta consulta. Preservar `POST /editar-agendamento/{agendamento_id}` e os nomes `cliente`, `barbeiro`, `data`, `hora` e `servico`. O Backend não alterou templates nesta entrega.


## Lista administrativa de clientes (HTML)

`GET /lista-clientes?q=Pessoa&pagina=2` continua retornando HTML Jinja2, com autenticação administrativa existente para admin, recepcao e super_admin. Não é nova API JSON. Parâmetros: `q` opcional (padrão vazio, máximo 200 caracteres, espaços nas extremidades removidos) e `pagina` inteiro >=1 (padrão 1). Parâmetros inválidos retornam 422; acesso sem sessão administrativa mantém redirecionamento 303 para /login.

A busca parcial por nome ou telefone é aplicada antes da paginação. Nome usa a comparação do banco; não há remoção adicional de acentos. Os caracteres de LIKE % e _ são tratados literalmente. Entrada numérica/com pontuação telefônica aceita código 55 e formato nacional, normalizando espaços, +, parênteses, hífen e ponto só para comparação. Não modifica telefones persistidos nem aplica a busca por sufixos ao login. A ordem permanece por nome, com desempate por ID; páginas fixas de 25 clientes. Página acima do total ajusta para a última; vazio usa página 1 e intervalo 0..0.

Contexto mantém `request`, `clientes`, `msg` e `erro` e acrescenta:

| Campo | Significado |
| --- | --- |
| q | Busca aparada, para preencher formulário e links. |
| pagina / por_pagina | Página efetiva e tamanho fixo 25. |
| total_clientes / total_paginas | Total filtrado e páginas; total_paginas é no mínimo 1. |
| inicio / fim | Posições inclusivas exibidas, começando em 1; 0..0 quando vazio. |
| tem_anterior / tem_proxima | Existência de outra página. |

Cada item conserva `cliente` (ORM existente) e `visitas_ultima_semana`; acrescenta `visitas_total` (inteiro). Histórico conta agendamentos ainda registrados com data <= hoje, inclusive os não pagos/não confirmados. Não é comprovante de comparecimento. Registros excluídos e datas futuras ficam fora; horários posteriores no próprio dia continuam incluídos pelo critério de data. Semana conserva hoje menos sete dias até hoje, inclusivos. Mantido date.today do helper anterior; não foi alterada a regra de fuso. Cliente sem agendamentos recebe zeros. As contagens das duas métricas usam uma consulta agrupada só para os IDs da página. A lista faz no máximo três SELECTs e nenhuma escrita/WhatsApp.

### Retorno da edição de cliente

Para editar a partir da lista, criar link com os três parâmetros, escapando e codificando os valores:

```text
GET /editar-cliente/42?origem=lista&q=Pessoa&pagina=2
```

O GET conserva contexto atual e acrescenta `origem`, `q`, `pagina` e `url_retorno` (destino interno já montado). O Frontend deve usar url_retorno em Voltar/Cancelar e transportar origem, q e pagina como campos ocultos no formulário POST existente, com escape HTML. Preservar nome, telefone, data_nascimento, IDs e `POST /editar-cliente/{cliente_id}`.

No POST, esses são campos opcionais de formulário: origem só aceita lista quando informada, q tem máximo 200 e pagina >=1. Validação inválida retorna 422 antes de atualizar. Sucesso com origem=lista retorna 303 à lista com a mesma busca/página e msg. Erro nesse caminho faz rollback e retorna 303 à edição com os três parâmetros e erro genérico. Cliente inexistente no GET retorna à lista filtrada com erro. Não são aceitas URLs arbitrárias de retorno. Sem origem, preservados retorno padrão ao cadastro e tratamento anterior de edição. A lista recalcula/clampa a página; se o nome editado deixar de corresponder à busca, ele pode sair dos resultados.

Integração visual ainda pendente: formulário GET de busca, links de paginação pelos valores efetivos do contexto, coluna/cartão Total de visitas usando visitas_total, explicação da métrica e transporte dos campos na edição. Enquanto essa integração não ocorrer, a tela antiga exibe só a página solicitada e a métrica semanal; não publicar o Backend desacompanhado dos controles necessários. Nenhum template foi modificado pelo Backend nesta entrega.


## Permissões dos módulos de gestão (HTML)

Regra aprovada em 23/11/2026: admin e super_admin têm o mesmo acesso às funcionalidades existentes de Barbeiros, Serviços, Produtos e Relatórios. A sessão precisa ter is_logged estritamente True. O helper central has_management_access, em app/core/auth.py, é usado somente nos dez endpoints abaixo, mantendo require_staff_page no registro dos routers.

| Módulo | Endpoints liberados aos dois perfis |
| --- | --- |
| Serviços | GET /servicos; POST /servicos (criar/editar); GET /excluir-servico/{servico_id}. |
| Produtos | GET /produtos; POST /produtos (cadastrar); GET /excluir-produto/{produto_id}. |
| Barbeiros | GET /cadastrar-barbeiro; POST /cadastrar-barbeiro/salvar (criar/editar); GET /remover-barbeiro/{barbeiro_id}. |
| Relatórios | GET /estatisticas, com inicio/fim/tipo e cálculos atuais. |

Recepção continua sem acesso a esses endpoints. Visitantes, clientes e sessões inválidas continuam recusados pela autorização geral. URLs, métodos HTTP, nomes de campos, templates e redirecionamentos anteriores foram preservados; a recusa continua com 303 para login, conforme o contrato de cada rota. Os formulários e os campos usados pelo admin são os mesmos usados pelo super_admin. Não foi criada edição de produto inexistente.

A mudança não cria uma hierarquia global de papéis. Configurações, perfil/troca de senha administrativa e /admin/gestao-completa continuam com suas verificações anteriores exclusivas de admin. Bloqueios, Notificações, auditoria, agenda, clientes e APIs mantêm suas regras. Login/cookies/credenciais não foram modificados.

O menu base já mostra os quatro módulos aos dois perfis. Os atalhos administrativos de home ainda usam condição exclusiva de admin; sua apresentação pode ser alinhada pelo Frontend ao contrato aprovado, preservando a recepção. Esta entrega não altera templates nem os riscos existentes dos GETs de exclusão/cálculos financeiros históricos, que permanecem em tarefas próprias.


## Registro financeiro opcional no pagamento - etapa 6.2

Os POSTs existentes `/confirmar-pagamento/{agendamento_id}` e `/api/agendamentos/{agendamento_id}/pagar` mantêm URLs, campos, métodos, papéis e respostas. O segundo continua recebendo `servico_ids` e `produtos_qtd` como antes; não há parâmetro HTTP para ativar histórico nem campos financeiros novos na resposta.

Somente quando a aplicação confiável definir `app.state.registro_financeiro`, as rotas fornecem o adaptador ao serviço. Ele registra preços, itens e totais na mesma transação de pagamento/estoque. Nenhum adaptador foi ligado em main/local_dev, nenhuma migração foi aplicada a banco existente e o comportamento normal continua no modo anterior. A ativação futura exige autorização, estrutura/FKs adequadas e todos os escritores de pagamento/catálogo coordenados.

Nos dois modos, serviço selecionado inexistente é recusado antes da cobrança (API 400; HTML mantém redirecionamento de erro). A validação de todos os IDs também foi aplicada ao caminho legado em 27/11/2026; ele não ignora mais itens ausentes. Falha de estrutura/gravação antes do commit produz rollback integral e erro genérico (API 500; HTML mantém seu redirecionamento de erro interno). Pagamento repetido continua recusado; um pagamento antigo já confirmado não recebe histórico retroativo. Erro depois do commit não desfaz valores já confirmados; consultar o estado antes de repetir, sem nova baixa para agendamento pago.

A consulta/apresentação dos valores registrados versus estimativas antigas ainda está pendente nos relatórios. Detalhes, resultados dos testes e limites: `docs/HISTORICO_FINANCEIRO.md`, seção Integração 6.2 implementada e validada.


## Disponibilidade na remarcação pública do cliente

Consulta nova, sem alterar o GET HTML nem o POST de /cliente/editar/{agendamento_id}:

```http
GET /cliente/editar/{agendamento_id}/horarios-disponiveis?data=2030-01-03&barbeiro=1&servico=1&servico=2
```

Exige cookie de sessão pública verificada (cliente_autenticado estritamente True e cliente_id inteiro positivo). Sessão administrativa sozinha não dá acesso. A consulta só pode usar a origem pertencente ao cliente; não recebe cliente_id ou exclude_id para ampliar acesso. Nenhum nome, telefone ou nascimento integra a resposta.

| Entrada | Contrato |
| --- | --- |
| agendamento_id | Inteiro positivo no path; origem própria não paga e futura. |
| data | Dia alvo obrigatório, YYYY-MM-DD. |
| barbeiro | ID positivo obrigatório do profissional selecionado. |
| servico | ID positivo repetido por serviço; omitir a chave quando nenhum serviço estiver selecionado. Não enviar lista separada por vírgulas ou valor vazio. IDs repetidos contam uma vez. |

Resposta 200 JSON: agendamento_id, data (ISO), barbeiro_id, servico_ids (únicos, na ordem recebida), duracao_minutos, passo_minutos=10, buffer_minutos=10 e horarios_disponiveis (lista de HH:MM ordenados e únicos). Cache-Control: no-store. Soma a duração dos serviços finais; sem serviços usa 30 minutos como o POST público. Seleção com duração total zero/negativa mantém a regra pública atual de lista vazia, sem inventar fallback administrativo.

Reutiliza expediente/configuração, bloqueios, sábado/domingo, duração, ocupações que atravessam datas e intervalo público de dez minutos. Exclui somente a origem autenticada. Se o minuto salvo estiver fora da grade de dez minutos, só o inclui ao consultar a mesma data/profissional e após validar novamente a nova duração; nenhuma hora inválida é acrescentada apenas por ser Atual. Horários consultados não são reservados: o POST continua revalidando a disponibilidade sob os bloqueios atuais.

| Estado | HTTP e tratamento |
| --- | --- |
| Sessão do cliente ausente/inválida | 401 JSON, antes de acessar banco; encaminhar ao acesso público. |
| Origem ausente ou de outro cliente | Mesmo 404 JSON, sem distinguir posse. |
| Profissional ou algum serviço inexistente | 404 JSON. |
| Origem própria paga ou passada | 409 JSON; edição não disponível. |
| Path/query inválidos | 422 JSON de validação. detail pode ser texto ou lista, conforme a origem da validação. |
| Data alvo passada, dia fechado ou sem horários | 200 com horarios_disponiveis=[]; não confundir com erro de consulta. |
| Falha real de consulta | 500 JSON genérico, sem SQL ou detalhes internos; não converter em lista vazia de sucesso. |

Erros de domínio também usam Cache-Control no-store; erros automáticos de validação mantêm o formato padrão FastAPI. URLs, métodos, campos e respostas das rotas HTML/POST existentes permanecem inalterados. Nenhuma escrita de agenda/estoque/pagamento/notificação ou envio WhatsApp nesta consulta.

Integração Frontend pendente: refazer consulta ao mudar data, profissional ou serviços; descartar respostas fora de ordem; limpar seleção ausente na resposta mais recente; distinguir carregamento, erro e lista vazia; impedir envio durante atualização/falha. Também funcionar quando a grade inicial estiver vazia. Preservar os IDs e nomes dos campos do formulário existente. A entrega desta rota não modifica por si só o JavaScript da tela.


## Retorno aos filtros da Agenda administrativa

Os caminhos, métodos HTTP, campos de negócio, permissões e códigos de resposta existentes permanecem. Os endpoints HTML abaixo passam a aceitar metadados opcionais de navegação, sem novos campos nos models ou nas APIs REST:

| Entrada | Formato e significado |
| --- | --- |
| retorno_data | Data de origem da Agenda, YYYY-MM-DD, validada como data real. |
| retorno_barbeiro | ID inteiro positivo, de 1 a 2147483647, enviado como texto decimal. Vazio/ausente significa Todos. |

As entradas são diferentes de data/barbeiro do agendamento. Mover uma reserva para outro dia/profissional não muda a origem de navegação. Valores inválidos são descartados e não impedem a operação. Nos POSTs, o formulário tem precedência por campo sobre a query, inclusive quando o valor estiver vazio; só há fallback para a query quando a chave não vier no formulário. Não usar url_retorno, next, redirect ou Referer enviados pelo navegador como destino.

GET /agendamentos fornece os quatro campos de contexto abaixo, usando a data efetiva da visualização e o profissional filtrado. GET /marcar-horario, GET /editar-agendamento/{agendamento_id} e GET /confirmar-pagamento/{agendamento_id} fornecem os mesmos campos a partir dos metadados recebidos, sem substituir as seleções de negócio:

| Contexto Jinja2 | Uso pelo Frontend |
| --- | --- |
| retorno_data | String ISO validada ou None; campo oculto opcional nos POSTs. |
| retorno_barbeiro | ID inteiro normalizado ou None; campo oculto opcional nos POSTs, vazio para Todos. |
| query_retorno | Query codificada com os nomes prefixados; propagar nos links de criar, editar, remover e pagar, nas versões móvel e de computador. |
| url_retorno | Destino interno montado pelo Backend para Voltar/Cancelar; usar com escape normal do template, sem safe. |

Exemplo ilustrativo: abrir /editar-agendamento/123?retorno_data=2030-02-10&retorno_barbeiro=2. O formulário continua enviando seus campos de negócio e acrescenta os metadados de navegação. Ao salvar, o destino será /agendamentos?msg=Agendamento+atualizado+com+sucesso&data=2030-02-10&barbeiro=2, mesmo se a reserva tiver sido movida para outro dia/profissional. Em erro, o retorno ao formulário conserva retorno_data/retorno_barbeiro para a próxima tentativa.

Os redirecionamentos de criação, edição, remoção e pagamento, incluindo recusas de origem paga/ausente, preservam os filtros validados. Destinos para a Agenda usam data/barbeiro; erros que voltam ao formulário usam os nomes prefixados. Mensagens anteriores são mantidas. Sem contexto válido, as URLs anteriores permanecem exatamente iguais. Em Todos, a URL da Agenda omite barbeiro.

O helper só monta destinos internos explicitamente permitidos; nenhuma URL arbitrária é aceita. Esses parâmetros não concedem acesso, não escolhem o cliente e não autorizam alterar reservas pagas. O filtro Limpar da Agenda e os campos data/barbeiro do agendamento continuam independentes. O GET de remoção não foi convertido em POST nesta entrega; confirmação/POST/CSRF exige tarefa e autorização próprias.

Integração visual ainda depende do Frontend encaminhar query_retorno nos links e os campos ocultos nos POSTs de marcar_horario.html, agendamentos/editar_agendamento.html e agendamentos/confirmar_pagamento.html, além de consumir url_retorno em Voltar/Cancelar. Preservar IDs, names e actions existentes. Os testes Backend exercitam os metadados diretamente; não constituem validação do navegador após a integração.


## Relatório financeiro - consulta 6.3

GET /estatisticas mantém permissões admin/super_admin, filtros inicio/fim/tipo, datas inclusivas pelo atendimento, cartões do período/semana/mês e chaves de contexto existentes. Falha real de consulta passa a responder 503 JSON com detail genérico em português, em vez de sucesso com receita zero; não há fallback para estimativas quando a consulta financeira habilitada falha. Não há nova rota nem parâmetro HTTP de ativação.

O novo contexto Jinja financeiro é adicional. historico_habilitado é booleano e depende exclusivamente de app.state.registro_financeiro estar presente (não None), como os escritores. Ausente: funciona sem tabelas financeiras e considera os pagamentos estimativas. Presente: cabeçalhos financeiros fornecem preços, data do atendimento e identidade/nome congelados; pagamentos pagos sem cabeçalho são estimativas pelo catálogo atual. Sem backfill ou dupla contagem. O instante de confirmação não define os filtros de atendimento.

| Campo de financeiro | Conteúdo |
| --- | --- |
| periodo, semana, mes | Cada grupo tem registrado, estimado, total (Decimal combinado) e atendimentos (int combinado). Período é o selecionado; semana/mês são os atuais, independentemente do filtro personalizado. |
| registrado / estimado dentro do grupo | servicos, produtos, total como Decimal; atendimentos como int. São contagens de pagamentos, inclusive quando o valor é zero; lista sem pagamentos não significa falha. |
| barbeiros | Lista com barbeiro_id, barbeiro_nome e grupos semana/mes; cada grupo tem registrado, estimado e total como Decimal, SOMENTE serviços. Produtos não integram desempenho, conforme regra anterior. |

Barbeiros homônimos mantêm IDs distintos. Mudança de nome pode gerar linhas do mesmo ID com nomes diferentes: a receita registrada conserva o nome congelado e a estimada usa o atual. Profissionais cadastrados sem receita mantêm linha zerada. A chave composta ID/nome identifica cada linha; não agrupar apenas por nome no Frontend. Strings de nome exigem escape normal Jinja.

Compatibilidade: cortes_periodo, prods_periodo, total_periodo, total_semana, total_mes continuam floats combinados; qtd_atendimentos continua int. desempenho_barbeiros continua dicionário por nome com semana/mes floats, agora somando homônimos em vez de perder uma linha. Para a nova apresentação precisa e separada, usar financeiro com Decimal e lista por identidade. Nenhuma soma SQL ou conversão REAL é feita nos snapshots SQLite, armazenados como texto decimal exato.

Frontend: apresentar valores registrados e estimativas explicitamente separados em período, semana/mês e profissionais, identificando o total combinado quando utilizado. Todos os pagamentos de uma instalação sem histórico devem aparecer como estimados. A distinção é pré-requisito para ativar o modo financeiro no ambiente em uso; este contrato não ativa adaptador, migração ou tabelas. O Backend desta etapa não edita estatisticas.html. Preservar filtros, campos inicio/fim, IDs e links existentes. Sem reconstituir preços antigos como comprovados.


## Paginação de Notificações

GET /notificacoes/ aceita pagina (inteiro entre 1 e 2147483647; padrão 1). Mantém 100 avisos por página, contexto notificacoes/user e acrescenta paginacao. A contagem é global da lista, não o número de itens visíveis após o filtro JavaScript local de lidas/não lidas. O filtro visual continua restrito à página carregada; não foi criado filtro global novo na página HTML.

GET /notificacoes/api/notificacoes mantém limite (padrão 10, de 1 a 200), apenas_nao_lidas e tipo. Novo parâmetro pagina é OPCIONAL, com os mesmos limites inteiros:

- Sem pagina: resposta anterior exata (sucesso e notificacoes), sem contagem adicional. O sino pode continuar sua consulta existente.
- Com pagina: mesmos itens/campos e raiz acrescida de paginacao. Total e páginas correspondem aos filtros apenas_nao_lidas/tipo enviados.

Objeto paginacao, na API ou contexto Jinja: pagina efetiva (int), limite (int), total (int), total_paginas (int, mínimo 1 inclusive vazio), tem_anterior/tem_proxima (bool). Acima da última, ajusta à última existente antes de calcular o deslocamento; vazio resulta em pagina=1, total=0, total_paginas=1, ambos os indicadores falsos. Entrada inválida é 422. Exemplo ilustrativo: /notificacoes/api/notificacoes?pagina=2&limite=100&apenas_nao_lidas=true.

Ordenação criada_em DESC, id DESC; o ID desempata avisos com a mesma data. Os 12 campos de cada aviso e a semântica de todas as ações existentes permanecem: leitura/exclusão compartilhadas, marcar todas e contador de não lidas globais. Não converter ações globais em operações só da página.

Falhas conservam os contratos anteriores: API de listagem retorna HTTP 200 com sucesso=false/erro genérico, sem metadados enganosos; página HTML retorna 500 genérico. Nada de erro SQL na resposta. Paginação só executa SELECT. Contagem e lista não formam um snapshot imutável: inclusões/exclusões/leitura concorrentes podem alterar totais e posições entre consultas/requisições. Recarregar após alterações; não prometer ausência de repetição entre páginas se a lista mudar durante a navegação.

Frontend: integrar controles Anterior/Próxima em notificacoes.html usando os indicadores e a pagina efetiva, distinguir total geral dos avisos visíveis da página, preservar IDs/selectores/actions e o filtro local. Após excluir/limpar, recarregar a paginação para atualizar o total e ajustar a última página quando necessário. Não habilitar pagina na consulta do sino sem necessidade. A entrega Backend não altera templates/JS. Auditoria continua com limite atual e paginação pendente em tarefa separada.


## Paginação da Auditoria

GET /auditoria conserva dias (padrão 7, de 1 a 90), acao opcional, permissões admin/super_admin e download separado. Novo parâmetro pagina: inteiro de 1 a 2147483647, padrão 1. A lista possui até 500 registros por página, em criada_em DESC/id DESC. Página excedente é ajustada à última antes de aplicar OFFSET; vazio legítimo representa página 1 de 1 e total 0. Entradas inválidas retornam 422, com autorização antes de consulta/efeitos.

Contexto anterior preservado: registros, dias, acao, contadores (ações dos registros EXIBIDOS na página), tz_br e request. Contextos adicionais: contadores_totais (dicionário ação/quantidade do resultado filtrado inteiro) e paginacao (pagina efetiva, limite=500, total, total_paginas mínimo 1, tem_anterior e tem_proxima). Contagem e listagem compartilham os predicados de datas inclusivas e ação. O serviço também preserva filtro agendamento_id e parâmetros posicionais de buscar_auditoria; deslocamento é adicional keyword-only, padrão 0. resumir_auditoria retorna as contagens por ação sem limitar à página.

Não trocar silenciosamente o significado de contadores: para resumo global utilizar contadores_totais. Não somar os contadores de uma página para inferir total do histórico. A janela de datas continua sendo calculada em America/Sao_Paulo por requisição, como antes. Os dois SELECTs e a navegação não constituem snapshot congelado: inserções, remoções ou a janela móvel podem alterar posições/totais. Falha de resumo/listagem produz 500 genérico com detail Não foi possível carregar a auditoria., sem falso sucesso vazio ou detalhes internos.

Frontend: integrar Anterior/Próxima e total em admin/auditoria.html a partir de paginacao. Manter dias/acao nos links, codificando a query; trocar filtros deve iniciar na página 1. Preservar IDs, names, formulário e downloads. Distinguir registros exibidos, totais do filtro e contadores por página versus globais. Esta entrega Backend não altera templates/JS; os controles visuais continuam pendentes. Não há nova API JSON nem mudança de métodos, permissões, gravação de auditoria, banco ou schema.


## Guarda temporal ao salvar remarcação pública

POST /cliente/editar/{agendamento_id} revalida o início ORIGINAL após obter os bloqueios existentes e reler a origem pertencente ao cliente. Depois das recusas prioritárias de não encontrado/pago, data/hora original é localizada em America/Sao_Paulo e comparada ao instante atual obtido após o bloqueio. Se inicio_original < agora, a transação é desfeita e responde 303 para /cliente/meus-agendamentos?erro=Este+agendamento+não+pode+ser+editado, como o GET da edição. Nenhum dado de destino, serviço, lembrete, estoque ou notificação é alterado nessa recusa.

Isso impede que formulário/consulta abertos antes do atendimento autorizem uma origem já passada ao processar o POST, mesmo com um destino futuro disponível. Também verifica o tempo transcorrido durante espera no bloqueio. A comparação estrita mantém a regra atual dos GETs: igualdade exata não foi transformada em recusa por esta correção. URLs, método, campos/formulário, sessão/posse, prioridade de pago/ausente, validação de destino e sucesso anteriores permanecem. Sem mudança de fuso, schema, cancelamento ou edição administrativa. Não há integração Frontend nova; o retorno usa o aviso já existente.


## Pagamento com seleção de serviços incompleta e filtro da Agenda - 27/11/2026

POST /confirmar-pagamento/{agendamento_id} e POST /api/agendamentos/{agendamento_id}/pagar preservam métodos, permissões, nomes dos campos, retorno de sucesso e regras de estoque/duração. O serviço confirma que TODOS os IDs selecionados existem antes de alterar associações, duração, estoque ou flags. Serviço ausente, inclusive seleção mista válida/inexistente ou catálogo excluído desde abrir o formulário, gera ValueError com mensagem Um ou mais serviços não foram encontrados.; HTML conserva 303 de erro com contexto de retorno, API conserva 400 detail. Rollback protege o conjunto. Atribui os objetos previamente validados, sem reler depois um subconjunto menor e cobrá-lo como seleção completa.

IDs repetidos continuam cobrados uma vez; a seleção vazia em chamadas que já a admitiam e o fallback de duração 30 minutos continuam. Não ativou escritor financeiro nem introduziu regra nova de preço negativo/serviço inativo. O caminho financeiro mantém sua preparação/validação própria. No PostgreSQL, o catálogo legado é lido FOR SHARE por ID até o término da transação; excluir_servico obtém FOR UPDATE antes de remover associações nos dois modos. Isso coordena a ordem dos locks; não congela o histórico legado depois do pagamento ou substitui a captura financeira opcional. O Docker estava indisponível nesta validação; testes reais novos de disputa PostgreSQL estão preparados, não executados.

GET /agendamentos mantém data e barbeiro e valida o filtro de profissional uma vez. Ausente/vazio/inválido ou fora do intervalo positivo Integer (1..2147483647) significa Todos, seguindo o fallback pretendido pela consulta anterior. Valores válidos são normalizados para int e usados tanto no WHERE quanto no contexto/retorno. Formas inteiras antes aceitas por int, como zeros iniciais, sinal positivo e espaços, continuam funcionando. ID positivo válido mas inexistente continua produzindo lista vazia. Não foi criado filtro ou redirecionamento novo; modelos e nomes dos campos/templates permanecem. O novo tratamento evita ValueError no contexto e overflow SQL em valores inválidos/grandes.


## Promoções flexíveis — contrato opcional da Fase 1

Módulo não registrado em main/local_dev, sem mudança nos endpoints atuais. Disponível apenas no app ASGI de testes descartáveis. Modelos/migração/motor e limites descritos em docs/PROMOCOES.md. Não há consulta pública de preços nem integração real com agendamento/caixa/relatórios nesta fase.

Todas as rotas abaixo exigem is_logged=True e papel admin/super_admin; recepção 403, sessão administrativa ausente/inválida 303 /login. POST exige csrf_token ligado à sessão (403 antes de procurar/mutar a promoção). Chave interna promocoes_csrf_token. IDs de path/query positivos até 2147483647; inválidos 422.

| Método/URL | Entrada/resultado |
| --- | --- |
| GET /admin/promocoes | pagina opcional (1..2147483647), editar opcional (ID). HTML com formulário, lista 25/página, total, paginação e token. Página acima do fim ajustada à última. |
| POST /admin/promocoes/salvar | Cria sem id; edita com id e versao atuais. Retorna 303 /admin/promocoes?msg=sucesso. |
| POST /admin/promocoes/{id}/alternar | versao, ativa=0/1 (estado desejado explícito) e csrf_token; 303 ?msg=estado. |
| GET /admin/promocoes/remover/{id} | Confirmação com versão/token, somente SELECT no banco. |
| POST /admin/promocoes/remover/{id} | versao e csrf_token; 303 ?msg=removido. Preserva snapshot com FK da promoção SET NULL. |

Campos do salvar: id/versao (edição), titulo (1..100), descricao opcional até2000, tipo_alvo SERVICO/COMBO/PRODUTO, tipo_desconto PRECO_FIXO/PERCENTUAL/VALOR_DESCONTO, valor_beneficio decimal exato (até2 casas; aceita vírgula quando não há ponto), ativa=0/1 (ausente0), escopo_produtos TODOS/SELECIONADOS para PRODUTO, escopo_barbeiros TODOS/SELECIONADOS, servico_ids/produto_ids/barbeiro_ids/dias_semana repetidos. Dias0..6; data_inicio/data_fim ISO YYYY-MM-DD; hora_inicio/hora_fim HH:MM. Vazios opcionais sem restrição. Campos de vínculos não pertinentes ao alvo/escopo não são aplicados. Validar sempre no servidor; seleção extensa, duplicada, ausente ou incompatível é recusada. Não alterar preços do catálogo.

Falhas de domínio400 com formulário/erro; versão obsoleta409; promoção ausente404; falha de infraestrutura503 genérico sem SQL/credenciais. Rollback antes da resposta de erro. Ativar promoção marcada requer_revisao exige edição válida dos vínculos primeiro. UI tem IDs novos promocoes-/promocao-, sem renomear contratos existentes; não adicionar dependência deles em telas atuais antes da Fase2.

Garantia1-B representa o líquido final (80→40 continua40), não percentual reaplicado sobre catálogo futuro. Snapshot prepara itens/contexto/revisão/aplicações com valores exatos e independente da regra viva. Sua gravação automática e a cobrança/registro financeiro ainda dependem das Fases2/3; esta API não oferece promessa pública de preço.


## Correção de identidade de promoção — 28/11/2026

Mutações de promoção existente exigem o campo `chave` com o UUID persistido, além do ID e da versão. `salvar_promocao`, `definir_estado` e `remover_promocao` conferem chave/versão após obter o registro sob o lock existente, antes de alterar valores, vínculos ou estado. Chave ausente, vazia ou diferente em um alvo existente retorna ConflitoPromocao/HTTP409, sem alteração; registro ausente mantém404. CSRF/permissões continuam obrigatórios e independentes da chave. URLs/métodos/campos anteriores preservados.

Formulário de edição recebe `valores['chave']`; ao reapresentar erro mantém a chave originalmente enviada, sem substituir pela de eventual registro novo com mesmo ID. Formulários de estado/remoção enviam a chave do registro exibido. Criação não envia esse campo e gera UUID no servidor, ignorando eventual chave forjada. Esse UUID já existia no model: não há alteração de esquema/migração ou banco persistente. Formulários antigos sem chave precisam ser recarregados. Módulo continua inativo fora dos testes descartáveis.


## Promoções Fase 2 — consulta, cotação e aceite opcionais

Contrato completo e exemplos em `docs/PROMOCOES_FASE2.md`. Apenas apps descartáveis que montam o router `promocoes_consulta` e definem `app.state.promocoes`. Main/local_dev não ativam esse fluxo e não consultam as tabelas opcionais.

GET autenticado `/cliente/promocoes-aplicaveis`: sessão cliente verificada, data/barbeiro/servico repetido, hora opcional, agendamento_id para remarcação, fila_id para derivar oferta/reserva do próprio cliente. GET `/api/agendamentos/promocoes/cotacao`: sessão administrativa válida, mesmos campos e cliente obrigatório. Dinheiro em strings de duas casas, Cache-Control no-store, estimativa sem hora e sem token; resposta completa com selecao, itens, aplicacoes, bruto/desconto/liquido, garantia_preservada, cotacao_id, cotacao_token e expira_em.

POSTs HTML existentes recebem promocoes_cotacao e promocoes_aceite=1 após aceite explícito. API POST/PUT usa X-Promocoes-Cotacao e X-Promocoes-Aceite:1, sem mudança de schemas ou sucesso201/200. Token assinado por600 segundos e ligado à sessão/ator/seleção/origem/fila/termos. Servidor recalcula sob locks; snapshot do líquido aceito entra antes do mesmo commit da reserva. Mudança material exige nova confirmação; atualização equivalente preserva a garantia, inclusive após pausar/excluir promoção ou mudar preço do catálogo. Nome/telefone não reprecificam.

Falta de aceite/token vencido/alterado/mudança dos termos retorna409 JSON com codigo=cotacao_desatualizada, mensagem e objeto cotacao atualizado, sem reserva/snapshot/notificação. Reapresentar e exigir novo aceite; não repetir automaticamente. Conservar tratamento dos erros legados de agenda: nem todo409 é cotação e POSTs podem redirecionar303 para avisos existentes. Fila principal/fallback revalidam preço antes de gravar a hora; cascata continua separada após commit, como antes. Não há integração de caixa, produtos ou relatórios nesta fase.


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


## Promoções — caixa e relatórios opcionais (Fase 3, local) — 29/11/2026

Contrato detalhado em [docs/PROMOCOES_FASE3.md](docs/PROMOCOES_FASE3.md). GET autenticado `/api/agendamentos/{agendamento_id}/promocoes-caixa`, query `servico_ids` repetido, `produtos_qtd` JSON, `retirada_garantia` e `motivo_retirada`. Valores monetários string decimal; token `caixa_cotacao` válido por600s. HTML mantém POST/campos atuais, acrescenta `caixa_cotacao`, `caixa_aceite=1`, retirada/motivo; API de pagamento preserva query/schema e acrescenta headers `X-Promocoes-Caixa-Cotacao`, `X-Promocoes-Caixa-Aceite`, `X-Promocoes-Retirada-Garantia`, `X-Promocoes-Motivo-Retirada` (percent-encoding UTF-8). Retirada só admin/super_admin, com operador da sessão. 409 `cotacao_caixa_desatualizada` contém `cotacao` completa, mantém reserva/snapshot/estoque e exige novo aceite. POST HTML suporta `X-Promocoes-Resposta: destino-v1`/redirect:error; legado303 preservado. Relatório Jinja mantém registrado líquido separado de estimado e acrescenta `financeiro.promocoes` com bruto/desconto/líquido registrados. Módulo não montado no main/local_dev; somente testes descartáveis, sem migração de banco existente.


### Cotação do caixa — seleção explícita sem serviços — 29/11/2026

No GET `/api/agendamentos/{agendamento_id}/promocoes-caixa`, `servicos_explicitos=1` informa que a lista atual da tela é explícita. Sem qualquer `servico_ids`, representa lista vazia (cobrança apenas de produtos); com IDs presentes, esses IDs são usados. Sem IDs e com indicador omitido ou `0`, conserva os serviços da reserva. Indicador aceita apenas `0`/`1`; `servico_ids=` vazio não representa lista vazia e continua422. Exemplo: `?servicos_explicitos=1&produtos_qtd=%7B%221%22%3A2%7D`. O indicador é somente de consulta; não retira garantias. Com snapshot, desmarcar o grupo original continua recusado, salvo retirada explícita de admin/super_admin com motivo. POST HTML usa os mesmos campos e omite `servico` na seleção vazia; cotação/aceite e revalidação permanecem obrigatórios. O POST REST de pagamento conserva seu contrato existente. Detalhes em docs/PROMOCOES_FASE3.md.



## Avisos promocionais — recorrência V2 (opt-in local) — 30/11/2026

Contrato completo em [docs/AVISOS_RECORRENCIA_CONTRATO.md](docs/AVISOS_RECORRENCIA_CONTRATO.md). Ativação exclusivamente opt-in via `CentralAvisos(..., politica_versao=2)` e fixture descartável (`tests/frontend_avisos_fixture.py --politica 2`); a V1 (`politica_versao=1`, padrão) permanece inalterada e o módulo não é registrado em `app/main.py` nem na porta 8003. Expedição real continua desligada.

- `GET /admin/promocoes`: em V2, expõe `politica_versao=2`, `promocoes_avisos_v2` (resumo por promoção com `avisos_agenda`, `proximo_aviso_em`, `estado_agenda`, `ocorrencia`, `validade_desconto`, `plano_id`, `status_url`) e preenche `valores['avisos_agenda.modalidade']`/`valores['avisos_agenda.pontual_em']` em `?editar=<id>`. Promoções legadas sem plano V2 permanecem em `primeira_ativacao`.
- `POST /admin/promocoes/salvar`: aceita `avisos_agenda.modalidade` (`semanal`, `pontual`, `primeira_ativacao`, `desativado`) e `avisos_agenda.pontual_em` (`YYYY-MM-DDTHH:MM` em `America/Sao_Paulo` ou ISO 8601 com fuso). Rejeita modalidade desconhecida, horário passado, fora da janela V2 (08h–19h) ou inviável (`expira_ocorrencia <= max(agora, alvo)`) com **HTTP 422** e `detail` estruturado (`codigo`, `campo`, `mensagem`, `proximo_aviso_em: null`; no inviável, `codigo="horario_aviso_inviavel"`, `campo="avisos_agenda.pontual_em"`), sem gravar configuração nem criar fila, em JSON (`Accept: application/json`) ou HTML com formulário preservado e `erro_detalhe`. Token de prévia V2 (600s, salt exclusivo) exige novo aceite em `409`.
- `POST /admin/promocoes/{id}/alternar`: pausa cancela pendentes/reservados e suspende futuras ocorrências na mesma transação (`estado_agenda="pausada"`, `proximo_aviso_em=null`); reativação (`inativa -> ativa`) exige prévia/aceite com recibo idempotente, coincidência de 15 minutos e consumo único `UNIQUE(slot_id, destino_id)`.
- `GET /admin/promocoes/avisos/{campanha_id}/status`: aceita UUID de plano, ocorrência V2 ou campanha V1, retornando `politica_versao=2`, `estado`, `estado_programacao`, `estado_agenda`, `avisos_agenda`, `proximo_aviso_em`, `ocorrencia`, `validade_desconto` e contagens sem PII.
