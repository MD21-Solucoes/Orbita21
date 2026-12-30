# Órbita 21

Estrutura inicial de gestão financeira e fiscal, seguindo a arquitetura Django e a navegação multiempresa do Task 21. Identidade visual com o logotipo oficial e tons de grafite e dourado.

## Executar no Windows

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python manage.py migrate
.venv\Scripts\python manage.py runserver 127.0.0.1:8022
```

Antes do primeiro acesso, crie sua conta com `.venv\Scripts\python manage.py createsuperuser`. Acesse http://127.0.0.1:8022/login/, entre com seu usuário e cadastre sua primeira empresa. Não são criadas contas, empresas ou movimentações fictícias.

O login segue o layout do Task 21 e usa autenticação do Django. “Lembrar senha” mantém a sessão por 14 dias; desmarcado, a sessão expira ao fechar o navegador. Cadastro de usuários e redefinição de senha são feitos pelo administrador em `/admin/` nesta etapa.

Para criar um acesso com as credenciais de uma conta existente no Task21 local:

```powershell
.venv\Scripts\python manage.py import_task21_user --database C:\TASK21\db.sqlite3 --username SEU_USUARIO
```

A importação lê o SQLite de origem em modo somente leitura, preserva o hash da senha e os atributos da conta, sem copiar empresas ou outros dados. Recusa contas inativas e usuários já existentes no Órbita 21. É uma cópia inicial das credenciais: alterações posteriores de senha não são sincronizadas e as sessões são independentes.

## Entrega inicial

- Cadastro persistente de empresas em SQLite e seleção pela sessão.
- Início com atalhos para notas fiscais, contas a pagar, contas a receber e fluxo de caixa.
- Início no formato do Task21: Visão 360° central, Gestão Comercial e emissão de NF-e, e financeiro, compras e estoque identificados como módulos futuros. Menu lateral recolhido ao entrar, aberto pelo botão Menu.
- Menu lateral responsivo, troca de empresa, cadastros, relatórios e configurações.
- Páginas de preparação dos módulos com o escopo de cada área.
- Arquivos estáticos locais, sem dependência de fontes, ícones ou scripts externos.

## Pedidos

Em Gestão Comercial → Pedidos, use Incluir para cadastrar um pedido ou busque por número/cliente. Abra a linha com duplo clique, Enter ou pelo número. O cadastro tem produtos, serviços, frete, informações adicionais e observações, com totais calculados no servidor, desconto validado e salvamento por empresa. A listagem tem paginação de 25 registros. O menu permanece aberto em telas grandes, seguindo a referência das propostas do Task21, e pode ser aberto no celular.

Cliente, vendedor, projeto e itens são informados diretamente nesta etapa; não há sincronização com os cadastros do CRM. Um pedido confirmado não significa NF-e emitida. A emissão fiscal continua em preparação.

## Clientes

Cadastros → Clientes segue a organização do Task21: dados principais, contato e comercial, endereço, contatos e observações. Cada seção abre e fecha pela seta do cabeçalho, sem descartar valores. Há busca, filtros por coluna, paginação, WhatsApp, visão cadastral 360° e exclusão com confirmação.

Grupos, vendedores e tags são vinculados à empresa e podem ser informados pelo nome no formulário; sugestões reutilizam os valores existentes. Clientes e contatos são gravados juntos. CNPJ/CPF repetido na mesma empresa é bloqueado. Um único contato pode ser principal.

A importação .xlsx usa os títulos de coluna do Task21, com até 1.000 clientes e um contato por linha; uma linha inválida cancela toda a importação. A consulta de CNPJ usa [BrasilAPI](https://github.com/BrasilAPI/BrasilAPI/blob/main/pages/docs/doc/cnpj.json). Consultas externas são opcionais, iniciadas pelo usuário, e não impedem o cadastro manual.

Os nomes dos campos seguem o CRM e cada cliente possui um UUID para a futura integração. Não há sincronização ativa com o Task21; os pedidos ainda usam os dados informados no próprio pedido.

## Estrutura de arquivos

`config/`: configuração e rotas. `apps/core/`: empresas, formulários e navegação. `templates/`: telas. `static/`: identidade visual, CSS e JavaScript.

## Próximas etapas

Permissões por empresa, cadastros operacionais, lançamentos financeiros e indicadores, integração fiscal e depois integração com o Task 21. As telas dos módulos são estruturas de navegação: não emitem notas nem efetuam pagamentos. A seleção atual é local e não constitui isolamento de acesso para múltiplos usuários.

Esta versão é para desenvolvimento local. Antes de disponibilizar em rede, implemente vínculo usuário/empresa e autorização em todas as consultas. Configure `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=False`, `DJANGO_ALLOWED_HOSTS`, banco de produção e entrega de arquivos estáticos.

## Verificação

```powershell
.venv\Scripts\python manage.py check
.venv\Scripts\python manage.py test
```



## Ecossistema MD21

O ?rbita 21 integra o portal MD21 e tamb?m pode ser executado de forma independente pelo login local. O reposit?rio inclui o pacote `md21_bridge/`, necess?rio para as rotas de integra??o, sem depender de instalar outro projeto para iniciar o servidor.

No ambiente integrado, mantenha `PORTAL21/` ao lado de `ORBITA21/`. Acesse o portal em http://127.0.0.1:8020, escolha ?rbita 21 e depois a empresa. O portal precisa possuir uma conta central da mesma pessoa com o mesmo nome de usu?rio de uma conta ativa j? existente no ?rbita. O receptor n?o cria usu?rios nem muda permiss?es. O acesso usa c?digos locais de uso ?nico de 60 segundos, consumidos no SQLite compartilhado `PORTAL21/tickets.sqlite3`. O bot?o Aplicativos MD21 retorna ao cat?logo.

`MD21_PORTAL_URL` configura o endere?o de retorno ao portal. A integra??o atual pressup?e processos locais na mesma m?quina; para servi?os separados utilize um provedor de identidade estabelecido. As sess?es do portal e dos aplicativos ainda s?o independentes no logout.

Testes da integra??o: `.venv\Scripts\python manage.py test md21_bridge.test_receiver`.

O Git n?o inclui bancos SQLite, arquivos `.env`, ambiente virtual, caches ou logs. Ap?s clonar, instale `requirements.txt`, execute as migra??es e crie seu pr?prio usu?rio administrativo conforme as instru??es acima.


## Kanban de pedidos

Gestão comercial abre `/pedidos/kanban/`. Todos os pedidos da empresa selecionada aparecem no quadro, com busca e filtro por situação. A lista continua disponível pelo botão Ver lista.

Em Configurações → Kan Ban, crie, renomeie e ordene as colunas. A primeira coluna criada recebe os pedidos existentes sem coluna; novos pedidos entram na primeira coluna configurada. Sem configuração, o quadro mostra Sem coluna. Arraste um card ou escolha a coluna e clique em Mover. A movimentação preserva a situação comercial e os valores do pedido. Somente colunas vazias podem ser excluídas.


Cadastros possui listas por empresa de status, tags, segmento e vendedor. Renomear status ou segmento atualiza a classificação dos clientes da mesma empresa; excluir registros em uso exige alterar os clientes vinculados primeiro. O Kan Ban permite até 10 colunas, com nome, pontuação e posição. A pontuação é informativa e não altera valores ou situação dos pedidos.

O card Propostas configura a sequência e as condições de pagamento dos pedidos atuais. Novos pedidos recebem código PED-000001 (sequência por empresa), com avanço transacional ao salvar. Os códigos existentes são preservados; editar um pedido não consome número. As condições são sugestões no formulário e ficam copiadas no pedido, preservando o histórico após mudanças na configuração. O card Parâmetros centraliza os atalhos de configuração.


## Produtos e serviços

No menu Cadastros, Produtos e Serviços reproduzem os campos, as abas, a busca e a paginação do Task21. Produtos incluem foto, código, descrição, unidade, valor, família e dados fiscais; serviços incluem código, descrição, valor, família, NBS, tributação, código municipal e ISS. Os cadastros pertencem à empresa selecionada. Nenhum dado é importado automaticamente do Task21.

Fotos PNG/JPEG/WEBP de até 5 MB são armazenadas no volume `shared/media` e entregues por rota autenticada por empresa. O backup inclui o banco e, quando presente, esse diretório de mídia. Os campos fiscais são cadastrais; esta etapa não acrescenta emissão de notas nem integração API.

O cadastro de clientes do Órbita21 não possui coordenadas ou ações de mapa. Latitude e longitude antigas permanecem preservadas no banco e não são alteradas pelo formulário; o modelo de importação também omite esses campos. A consulta externa de endereço para mapas não está disponível.

Item do SPED e origem da mercadoria são seleções com as listas fornecidas para o cadastro. São gravados os códigos (incluindo zeros à esquerda no SPED). Valores legados ficam disponíveis apenas no próprio produto até sua substituição, sem alterar dados existentes automaticamente.


## Parâmetros fiscais

Configurações → Parâmetros fiscais possui os cards NCM e CEST. A estrutura permite criar, editar, pesquisar e excluir códigos compartilhados por todas as empresas, com descrição opcional e confirmação de exclusão. Os códigos são texto, preservando zeros à esquerda. A tabela fica vazia até o cadastro; regras específicas, importações de tabelas e relacionamento entre NCM/CEST ficam para a próxima etapa. Esta configuração ainda não modifica automaticamente os campos dos produtos existentes.

No formulário de produtos, NCM e CEST possuem lupa com modal de busca por código/descrição, paginado em 30 registros e compartilhado por todas as empresas. Selecionar preenche apenas o campo fiscal correspondente. NCM usa máscara 0000.00.00 e CEST usa 00.000.00, preservando zeros à esquerda; registros maiores que o limite do campo são exibidos sem permitir seleção.

NCM usa máscara 0000.00.00 no cadastro fiscal e no produto. O comando `python manage.py import_ncm caminho.xlsx --dry-run` valida a primeira aba com colunas Código e Descrição; sem `--dry-run`, insere os códigos ausentes. A importação preserva registros existentes, descrições locais e a planilha original.

CEST pode ser importado por `python manage.py import_cest caminho.xlsx --dry-run`. Códigos repetidos são agrupados, mantendo a descrição e todas as referências NCM/SH distintas fornecidas. Descrições existentes não são substituídas; novas referências podem ser acrescentadas. O cadastro e o campo do produto usam 00.000.00.

CFOP possui card próprio em Parâmetros fiscais, com código de 4 dígitos, descrição opcional, busca, edição e exclusão. A importação por `python manage.py import_cfop caminho.xlsx --dry-run` aceita colunas CFOP e DESCRIÇÃO_CFOP (ou Código e Descrição). Códigos repetidos são ignorados quando idênticos, descrições existentes são preservadas e campos vazios da origem permanecem vazios.

NCM, CEST e CFOP usam um catálogo único, sem vínculo com empresa. Cadastrar ou alterar um código o disponibiliza para todas as empresas atuais e futuras. As importações são globais e dispensam `--company-id`; a opção é mantida apenas para compatibilidade. A migração preserva códigos, descrições e referências; duplicidades equivalentes são unificadas e conflitos de descrição interrompem a migração sem substituição silenciosa.

As ações de editar e excluir usam os ícones de `static/images/editar.png` e `excluir.png`, sem texto visível, com rótulos acessíveis e títulos. Pares de ações ficam lado a lado. Exclusões continuam usando as confirmações já existentes.

Minha empresa permite editar os dados cadastrais e fiscais da empresa selecionada e enviar um certificado A1 (.pfx/.p12, até 5 MB). O envio apenas armazena o arquivo; não valida a senha nem habilita emissão de NF-e. Os arquivos ficam em shared/private, montado em /app/.private, sem URL pública, com permissões restritas; backup.sh inclui esse diretório. A implantação deve criar shared/private com proprietário 10001:10001 e modo 0700. Impostos possui acesso próprio em Cadastros e reúne o cadastro de regras de cálculo e as simulações.

Regras de cálculo de impostos (Cadastros → Impostos) são específicas por empresa. O cadastro possui abas Dados gerais, Aplicação, Cálculo e Simulação, com edição, duplicação como rascunho, inativação e versões imutáveis pela interface. A simulação usa o formulário sem salvar, com valores separados das condições da regra, conferência de aplicação e memória de cálculo. Há modelos aritméticos percentual e por unidade, sem alíquotas predefinidas. O modo avançado aceita apenas variáveis documentadas, constantes decimais, +, -, *, / e parênteses, com limites de tamanho, profundidade e magnitude; não executa código. Os cálculos usam Decimal e arredondamento ROUND_HALF_UP em duas casas por etapa. As regras ainda não selecionam tributação automaticamente nem alteram pedidos, XML ou emissão de NF-e; referência a outras regras, composição entre tributos e validação fiscal do XML ficam para a integração com o emissor.

Na aba Aplicação, Aplicar regra por permite escolher todos os produtos, um produto, uma família de produto (categorias dos produtos da empresa) ou um ou mais NCMs. Apenas o alvo escolhido é salvo; trocar o tipo limpa critérios anteriores. Regras antigas com produto e NCM permanecem como critérios combinados. A migração preserva valores e revisões. A simulação pode receber família/NCM manualmente ou obtê-los do produto selecionado, que é a fonte de referência quando informado.

A lupa de NCM das regras de impostos usa o mesmo modal e endpoint de consulta fiscal dos produtos, com busca por código/descrição e paginação. Na regra, os códigos selecionados são acrescentados com máscara 0000.00.00, sem duplicação e respeitando o limite do campo. No produto e na simulação, a seleção continua sendo de um único NCM. Quando a simulação usa um produto cadastrado, a lupa do NCM fica desabilitada para preservar o código do produto.

Os modais de NCM, produtos e famílias permitem marcar itens individualmente ou marcar a página atual. A seleção é mantida na busca/paginação e só altera o formulário ao clicar em Aplicar seleção; Cancelar descarta alterações. Produtos e famílias são restritos à empresa selecionada. As regras guardam listas de produtos/famílias, preservando os vínculos anteriores e o histórico na migração. O cadastro de clientes tem a aba Dados fiscais (IE, IM, SUFRAMA, contribuinte do ICMS e observações fiscais), com opção de incluir as observações na NF-e. Sem IE, o cliente é definido como não contribuinte na tela e no servidor. As observações fiscais ficam separadas das internas, preparadas para a futura emissão; ainda não são gerados XMLs de NF-e.

O fluxo de Impostos considera o regime cadastrado em Minha empresa. A fase atual permite configurar Simples Nacional; regime em branco deve ser preenchido, e lucro presumido/real ficam para a próxima etapa. Nova regra inicia com nome, situação, vigência, descrição e alcance por produtos, famílias ou NCMs. Depois de salvar, são exibidos os cards CFOP/CSOSN, IPI, DIFAL, FCP, ICMS do Simples, ICMS-ST, IBPT, ajustes de ICMS, PIS, COFINS e IBS/CBS reservado. Cada card salva parâmetros independentes no JSON tax_configurations, com revisão global e controle de concorrência. IBPT usa percentuais manuais com referência de fonte; ajustes são registros auxiliares. IBS/CBS não têm ativação automática nem alíquotas/datas predefinidas. Os modelos numéricos são simuladores configuráveis e não substituem a conferência fiscal nem geram XML. A migração conserva os cálculos anteriores e revisões; a interface antiga permanece em rotas de compatibilidade sem acesso no menu.
