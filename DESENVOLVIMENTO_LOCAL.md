# Ambiente de teste local

Trabalhe em `C:\projetos\barbearia-automatica-git`.
Este ambiente não usa o `.env` nem o PostgreSQL existente.
Use somente dados fictícios, inclusive nos formulários.

## Iniciar no PowerShell

```powershell
.\.venv\Scripts\python.exe -B local_dev.py
```

Abra http://127.0.0.1:8000/login ou http://127.0.0.1:8000/cliente.
Para encerrar, pressione Ctrl+C no terminal.

Senhas exclusivas e fictícias:
- Administrador: `admin-local123`
- Recepção: `recepcao-local123`
- Superadministrador: `super-local123`
- Telefone do cliente fictício: `5500000000001` (no formulário, use `00000000001`, com DDD e sem o prefixo 55).
- Ano de nascimento para entrar com o cliente fictício: `2000` (quatro dígitos).
- Data completa do cadastro fictício: `01/01/2000`. O cadastro continua pedindo dia, mês e ano; o acesso pede somente o ano.

O login administrativo pede somente a senha, como no sistema atual.
As restrições de permissões existentes continuam valendo.
Se você alterar a senha administrativa pela interface, a alteração fica no banco local.

## Isolamento e dados

- SQLite: `local_data/desenvolvimento.db`; persiste entre inicializações.
- A primeira inicialização cria configuração, cliente, barbeiro, dois serviços,
  dois produtos e um agendamento às 09:00 do próximo dia de segunda a sexta.
- O seed só ocorre na primeira inicialização, sem duplicar nem limpar os dados.
- Um marcador identifica o banco de teste. Banco preexistente sem marcador é recusado.
- Nenhuma migração existente é executada.
- O lifespan de produção é substituído apenas neste processo. Robôs de lembrete,
  aniversários e expiração da fila não são iniciados.
- Envios de WhatsApp são simulados em `local_data/whatsapp-simulado.jsonl`.
  Esse arquivo serve para conferir as mensagens; não há entrega real.
- Links manuais de WhatsApp também são substituídos.
- Os transportes HTTP de rede do HTTPX são bloqueados neste processo.
- A configuração de banco e WhatsApp é substituída por valores locais/fictícios,
  mesmo se houver variáveis herdadas no terminal. O arquivo `.env` não é lido.
- O servidor escuta somente em `127.0.0.1`. O inicializador recusa ambiente Fly.io.
- `local_data/` é excluída do Git e da imagem Docker.
- Tailwind e ícones continuam carregados por CDN no navegador; a aparência depende
  de internet. Isso não envia WhatsApp nem conecta o banco de produção.

Não use `uvicorn app.main:app`, Compose ou os scripts antigos para estes testes:
eles não aplicam o isolamento deste inicializador.
Não copie bancos ou credenciais reais para `local_data`.
Não apague o banco com o servidor em execução. Para reiniciar os dados,
primeiro encerre o processo e preserve qualquer cenário fictício que queira manter.

## Verificações

```powershell
.\.venv\Scripts\python.exe -B local_dev.py --check
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
```

`--check` usa outro SQLite temporário, verifica páginas, login dos três perfis,
área do cliente e WhatsApp simulado, e remove seus dados ao terminar.
Não inicia servidor HTTP. `--prepare` prepara o banco persistente sem iniciar servidor.

O fluxo de produção continua usando `app.main:app`, sem estas substituições.
Alterações locais não foram publicadas. O workflow remoto antigo só muda quando
a alteração correspondente for enviada e incorporada ao GitHub.

## Ambiente virtual

Se precisar recriar o ambiente, com Python instalado:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

A imagem de produção usa Python 3.11. Informe diferenças de versão ao relatar testes.
Não faça commit de `.env`, banco, mensagens simuladas ou ambiente virtual.


## Simulação descartável das automações (etapa 5.3)

Este ambiente é separado do banco persistente da porta 8000. Execute na raiz do clone de trabalho, em um terminal próprio:

```powershell
cd C:\projetos\barbearia-automatica-git
.\.venv\compat311\Scripts\python.exe -X utf8 -B local_automacoes.py
```

Abra http://127.0.0.1:8001/login e use uma das senhas fictícias já listadas neste guia. Depois do login, consulte http://127.0.0.1:8001/_simulacao/automacoes para ver estados e tentativas. Essa consulta autenticada existe somente neste inicializador e omite telefones e mensagens. O worker simulado verifica aniversários e lembretes a cada 60 segundos, com limite de 25 candidatos por ciclo. Aniversários automáticos respeitam 08:05 até antes das 23:00, em America/Sao_Paulo.

- Cria outro SQLite em diretório temporário novo, com cadastro fictício de aniversariante e agendamento fictício para aproximadamente uma hora depois da inicialização. Não insira dados reais.
- Aplica a estrutura adicional somente nesse banco novo. Recusa diretório com estado preexistente e ambiente Fly.io.
- Usa transporte detalhado simulado; nenhum WhatsApp é enviado. Os registros simulados ficam no diretório temporário e são descartados junto com o banco.
- O cookie `session_automacoes_simuladas` e uma chave aleatória mantida somente em memória separam o login desta simulação do ambiente da porta 8000. Cookies não são separados por porta.
- Não altera `.env`, banco local persistente ou produção. O lifespan de produção é substituído; seus robôs não são iniciados.
- Encerre com Ctrl+C. O diretório temporário é removido no encerramento normal; não é um ambiente para conservar cenários entre execuções.

Para verificar os cenários por ASGI, sem abrir servidor HTTP:

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B local_automacoes.py --check
```

A verificação controla o relógio e cobre ações manuais, lembrete, aniversário em anos consecutivos, resultado incerto, autenticação e preservação do cookie antigo. O modo interativo usa o horário atual.

A interface dos cartões de aniversário ainda depende de ajuste do Frontend para mostrar estados/permissões e aguardar a resposta antes de esconder cartões. Os bloqueios no Backend já são exercitados na simulação, mas isso não equivale a validação visual. Consulte o contrato e as pendências em `docs/COORDENACAO_AGENTES.md`, conclusão da etapa 5.3. O novo processamento permanece desativado na inicialização normal de produção.
