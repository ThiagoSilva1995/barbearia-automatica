> PLANO SUBSTITUÍDO em29/11/2026. Não iniciar outra instância manual. Seguir [PROMOCOES_ATIVACAO_8003.md](PROMOCOES_ATIVACAO_8003.md). O registro abaixo permanece apenas como histórico do plano interrompido; não constitui ambiente liberado.

# Homologação Docker das três fases de Promoções

Ambiente separado, somente local e com dados fictícios. Autorizado em29/11/2026 para homologação manual. Não usa o banco, o .env, a rede ou a Evolution da aplicação real da porta8003. A ativação ocorre exclusivamente em `homologacao_promocoes.py`; o inicializador normal continua inalterado.

## Iniciar, consultar e parar

Executar no PowerShell, na raiz `C:\projetos\barbearia-automatica-git`, branch `preparacao/ambiente-seguro`:

```powershell
.\.venv\compat311\Scripts\python.exe -X utf8 -B homologacao_promocoes_docker.py iniciar
.\.venv\compat311\Scripts\python.exe -X utf8 -B homologacao_promocoes_docker.py status
.\.venv\compat311\Scripts\python.exe -X utf8 -B homologacao_promocoes_docker.py verificar
.\.venv\compat311\Scripts\python.exe -X utf8 -B homologacao_promocoes_docker.py logs
.\.venv\compat311\Scripts\python.exe -X utf8 -B homologacao_promocoes_docker.py parar
```

`iniciar` cria a imagem e os recursos identificados na primeira vez; depois inicia a mesma instância, preservando seu banco. `parar` atua somente no contêiner com os marcadores esperados e preserva o volume de homologação. Não usar Compose nem comandos globais de limpeza. Não há reset ou adoção automática de bancos anteriores. Se um recurso tiver nome igual mas outros marcadores, o controlador recusa a operação.

Contêiner `barbearia-promocoes-homologacao`, volume `barbearia-promocoes-homologacao-dados`, rede interna exclusiva `barbearia-promocoes-homologacao-rede`, imagem `barbearia-promocoes-homologacao:local`. Porta escolhida entre8010–8079, publicada somente em127.0.0.1. O comando informa o link efetivo; `status` mostra a porta. Não expõe a instância à rede local.

A primeira construção usa as dependências da imagem já armazenada `barbearia-automatica-app:latest`, sem pull/instalação/rede de build. A imagem final parte de scratch e copia runtime/bibliotecas, certificados públicos e apenas uma seleção de fontes/recursos do checkout. Não herda a pasta /app da imagem base, seus metadados de ambiente ou dados. Não usa build no diretório real nem copia .env, bancos, credenciais, logs, uploads, repositório ou diretório local_data. Defaults literais de variáveis sensíveis são substituídos somente na cópia temporária de build; os arquivos do projeto permanecem intactos.

A imagem contém uma cópia do código no instante da construção. Não há bind mount do checkout ou reload automático. Alterações posteriores do Frontend não entram em uma instância já criada. Atualizar essa cópia exige operação própria coordenada, mantendo seu banco e verificando compatibilidade; não remover volumes para atualizar código.

## Acesso de teste

Abrir o endereço `/homologacao/promocoes` na porta informada. A página tem os links, o dia dinâmico do roteiro e as instruções. Login da equipe em `/login`, campo de senha existente, sem usuário separado:

| Perfil fictício | Senha exclusiva desta homologação |
| --- | --- |
| Administrador | `promo-admin-teste` |
| Recepção | `promo-recepcao-teste` |
| Superadministrador | `promo-super-teste` |

Essas senhas são dados fictícios públicos de teste. Não são as credenciais do sistema real. Fazer logout antes de trocar perfil. A homologação usa o cookie `sessao_homologacao_promocoes`, diferente do cookie da aplicação real, e chaves novas próprias a cada processo; reiniciar invalida sessões/cotações antigas.

Cliente fictício Maria: telefone `00000000101` (armazenado com55), ano1995. João: `00000000102`, ano1990. Ana: `00000000103`, ano2000. Acesso em `/cliente` pelos campos existentes, ano em data_nascimento. Os números não são destinados a mensagens reais. Sempre usar nomes, contatos e datas fictícios nos novos cadastros.

Links da instância, completando com a origem informada pelo controlador:

- `/admin/promocoes`: CRUD de regras, admin/super_admin e CSRF reais.
- `/marcar-horario`: criação administrativa, com cotação e aceite ativos.
- `/cliente/agendar`: criação pública após login fictício.
- `/agendamentos?data=AAAA-MM-DD`: agenda do dia indicado na página de homologação.
- `/confirmar-pagamento/1`: reserva pronta com garantia.
- `/produtos`: estoque fictício.
- `/estatisticas?inicio=AAAA-MM-DD&fim=AAAA-MM-DD`: relatório pela data de atendimento.
- `/docs`: contratos do app de homologação, incluindo routers opcionais.

## Dados e roteiro manual

O dia do roteiro é o próximo dia útil após a primeira inicialização; a página inicial conserva essa data ao reiniciar. Alfa e Beta são profissionais fictícios. Corte custa80 e Barba40. Pomada custa25 com estoque10; Shampoo20 com estoque8. Regras ativas iniciais: Corte por40 e10% na Pomada.

Reserva1: Maria, Alfa,09:00 do dia do roteiro, Corte com snapshot de40 gerado pelo serviço real de criação e aceite. Reserva2: João, Beta,10:00, Corte sem snapshot para conferir venda somente de produtos. Reserva3: Ana, Beta,11:00 de ontem, paga sem histórico financeiro, destinada à demonstração de estimativa legada80. Inicialmente não existem pagamentos no novo histórico.

1. Entrar como administrador. Em Promoções, cadastrar uma oferta de Barba ou um combo, usando as regras e o CSRF existentes. Evitar oferta concorrente com o Corte40 se quiser reproduzir exatamente o roteiro abaixo.
2. Criar outro agendamento com Corte em horário livre; conferir40, aceitar a cotação e confirmar. Verificar na Agenda. O serviço normal preserva conflitos e exceções administrativas existentes.
3. Pausar a regra “Homologação — Corte por40” no painel, depois da reserva. Não alterar ou excluir a reserva.
4. Abrir o caixa da reserva1 ou da nova reserva: Corte permanece40 pela garantia, mesmo com a oferta pausada. Selecionar duas Pomadas: bruto130, desconto45 e líquido85. Aceitar e registrar. Somente admin/super_admin podem retirar a garantia, com motivo; recepção pode pagar preservando-a.
5. Conferir Pomada10→8 após a primeira venda de duas unidades. Vendas seguintes continuam baixando o estoque atual; nada é restaurado ao reiniciar.
6. Abrir o relatório com inicio/fim iguais ao dia de atendimento; comparar85 efetivamente pagos e os campos bruto/desconto/líquido. O relatório usa data do atendimento, portanto uma reserva futura não aparece no filtro “hoje”. Incluir a data da reserva3 para ver a estimativa legada separada.
7. Na reserva2 sem snapshot, desmarcar Corte e cotar apenas produtos. Com duas Pomadas, bruto50, desconto5, líquido45. Na reserva1 com garantia, desmarcar todos os serviços sem retirada deve ser recusado, sem pagamento/baixa. Retirada autorizada exige motivo e novo aceite.

Testar mudança de termos após o aceite em outra aba:409 reapresenta valores e exige novo clique, sem gravar parcialmente. A pausa de oferta não apaga a garantia. Guardas de catálogo impedem excluir serviço/produto/profissional vinculados ao futuro, conforme o contrato aprovado.

## Isolamento e verificação

SQLite novo em `/dados/promocoes-homologacao.sqlite3`, volume próprio e identificação `ambiente.json`. Criação das tabelas normais e dos dois rascunhos opcionais acontece apenas no primeiro banco vazio. Banco sem identificação completa é recusado. Ao reiniciar, a estrutura é conferida; não há upgrade automático. Foreign keys ficam ligadas em todas as conexões.

Bootstrap monta explicitamente admin_promocoes, promocoes_consulta e promocoes_caixa. Fornece `app.state.promocoes`, `promocoes_caixa` e `registro_financeiro` compatível. As flags dos templates e guardas de catálogo usam essa montagem. `main.py` é importado com o ambiente falso já fixado e o lifespan substituído antes da execução; os robôs reais de lembretes/fila não são iniciados.

WhatsApp detalhado, automático, alternativo e links manuais usam substitutos locais. Mensagens ficam em `/dados/whatsapp-simulado.jsonl`, exclusivamente neste volume. HTTP de saída e conexões TCP são bloqueados no processo da aplicação; a rede Docker não é a da Evolution. Nenhuma credencial real é carregada. Arquivos estáticos/CDNs do navegador mantêm o comportamento do projeto; esta preparação não altera dependências da interface.

`verificar` executa o fluxo completo em outro SQLite, criado em /tmp do próprio contêiner e apagado ao finalizar. Confere login dos três papéis e cliente, CRUD/CSRF, cotação e reserva/snapshot, pausa, garantia40, pagamento85, baixa10→8, relatório, recusa de exclusão futura e bloqueio de TCP. Também consulta os endpoints do servidor de homologação pela porta publicada. A simulação não gasta os dados deixados para o teste manual. Não substitui a homologação do navegador pelo Frontend.

Parar/iniciar não é rollback de produção. Instalação real continua fora do escopo e depende dos planos de migração/ativação/reversão registrados na coordenação. Não executar commit, push, deploy ou comandos no banco/contêineres reais usando esta documentação.
