# Vantia CRM

CRM de vendas multiempresa da Vantia Tech. Cada empresa cliente cria a própria conta e só enxerga os próprios dados.

## Rodar no computador

Duplo clique em `rodar.bat`, ou:

```
mvn package -DskipTests
java -jar target/vantia-crm.jar
```

Abra http://localhost:8090. O banco local fica em `data/` (H2, modo PostgreSQL). Para começar do zero, pare o sistema e apague essa pasta.

## Testes

```
mvn test
```

`IsolamentoEntreEmpresasTest` é o teste mais importante: prova que uma empresa não vê nem altera dados de outra.

## Como funciona o isolamento entre empresas

- Toda entidade de dados de cliente estende `EntidadeDaEmpresa` (coluna `empresa_id`).
- O `JwtFilter` lê a empresa do token e a coloca no `TenantContext`.
- O Hibernate (`@TenantId`) filtra **toda consulta JPQL** por essa empresa e preenche o `empresa_id` nos inserts.
- A `GuardaDeEmpresa` confere **toda entidade carregada** (inclusive `findById` e relacionamentos, que o filtro do Hibernate não cobre). Se vier de outra empresa, a operação falha como "não encontrado".

Regras para módulos novos:

1. Entidade nova de cliente: `extends EntidadeDaEmpresa`, com `empresa_id` na migração.
2. Não use `nativeQuery` nessas tabelas: SQL puro não passa pelo filtro.
3. Id que chega na requisição e vira vínculo (organização, contato, responsável, etapa) passa sempre pela
   `Referencias`, que busca com o filtro de empresa. Nunca use `getReferenceById` com id vindo de fora.
4. Crie um teste de isolamento para o módulo, igual aos de `IsolamentoEntreEmpresasTest` e `VendasTest`.
5. Mudança de banco é sempre uma migração nova em `src/main/resources/db/migration` (nunca edite uma que já rodou).

## Produção

Perfil `prod` com PostgreSQL. Variáveis de ambiente:

| Variável | O quê |
|---|---|
| `SPRING_PROFILES_ACTIVE` | `prod` |
| `VANTIA_DB_URL` | ex.: `jdbc:postgresql://host:5432/vantia` |
| `VANTIA_DB_USER`, `VANTIA_DB_PASS` | usuário e senha do banco |
| `VANTIA_JWT_SECRET` | segredo aleatório com 32+ caracteres |
| `SERVER_PORT` | opcional (padrão 8090) |

## Menu (no formato do Nexo)

- **CRM** (Prospecção, como o CRM da empresa): **Buscar** (clientes, leads e contatos por nome, CNPJ,
  e-mail ou telefone; mostra se já existe e de quem é) e **Criar lead** (página com aviso de duplicidade).
- **Visão Geral:** abas **Oportunidades** e **Leads** (tabelas com filtros e totais) e **Atividades**.
- **Pipeline:** quadro do funil.
- **Relacionamento** (o Pós Venda do Nexo): **Carteira** (farol, periodicidade, último contato,
  "sem contato +30d", "fora da periodicidade") e **Contatos**. Venda ganha vira Cliente ativo.
- **Agenda, Equipe, Relatórios**; no rodapé, **Configurações** (conta, funil, integrações, perfil e
  tema claro/escuro/automático).

Detalhes do relacionamento:

- **Ficha do cliente:** pós-venda (farol, periodicidade, status, potencial, share, PA, comentário)
  com "quem mudou o quê", contatos com papéis (Legal, Cobrança, Autorização, Instalação) e botões de
  ligar/WhatsApp/e-mail, e "Registrar contato" + histórico de relacionamento (tipos e motivos do Nexo).

## Tabela padrão do CRM (para integração)

A aba **CRM** é a tabela que uma integração com outro CRM (ou uma planilha importada) preenche,
com as mesmas colunas que o Nexo puxa do CRM externo:

- **Leads** (`/api/leads`): codigoExterno, razaoSocial, cnpj, contatoNome, telefone, email, interesse,
  status (NOVO, EM_CONTATO, QUALIFICADO, CONVERTIDO, DESCARTADO), campanha, origem, responsável.
- **Oportunidades** (`/api/oportunidades`): codigoExterno, título, empresa/CNPJ, produto, tipo, etapa,
  status, mensalidade, instalação, valor total, previsão de fechamento, responsável.

`codigoExterno` é o id do registro no outro CRM, único por empresa: é por ele que a integração
atualiza em vez de duplicar. "Gerar oportunidade" (`POST /api/leads/{id}/converter`) acha a
empresa pelo CNPJ (ou cadastra), cadastra o contato e cria a oportunidade.

## Integração com outros CRMs (caminho pronto)

Duas entradas, com a mesma regra (cria ou atualiza pelo `codigoExterno`, linha a linha, um erro
não desfaz as outras linhas, campo que não vier mantém o valor atual):

1. **API:** o admin gera uma chave em Configurações > Integrações (aparece uma vez; guardamos só o
   hash; pode ser revogada). Cabeçalho `X-Api-Key: vtk_...` (ou `Authorization: Bearer vtk_...`).
   - `GET  /api/integracao/v1/ping` testa a chave.
   - `POST /api/integracao/v1/leads` e `POST /api/integracao/v1/oportunidades`: lista JSON, até 500 por chamada.
   - A chave só abre `/api/integracao/**` e só grava na empresa dela. Age em nome de quem a criou,
     que precisa continuar administrador ativo.
2. **Planilha CSV:** botão "Importar planilha" no CRM (`POST /api/importacao/{leads|oportunidades}`).
   Entende o CSV do Excel brasileiro (`;`, Windows-1252 ou UTF-8, vírgula decimal) e reconhece
   as colunas pelo nome, com sinônimos (ex.: "Razão social", "Assessor", "Situação").

Para ligar um CRM específico (RD Station, Pipedrive, HubSpot...) basta um conector que leia de lá
e chame a API acima. Nada no Vantia precisa mudar.

## Módulos

- **Painel:** em aberto, previsão ponderada (valor × chance da etapa), ganhas/perdidas do mês, atrasadas, funil por etapa.
- **Funil:** quadro com arrastar e soltar. Etapas configuráveis pelo administrador (tela Empresa).
- **Oportunidades:** lista e ficha com histórico automático; ganhar, perder (com motivo) e reabrir.
- **Atividades:** tarefa, reunião, ligação (resultado e duração), e-mail, WhatsApp e nota.
- **Contatos e Organizações:** base comum da empresa.
- **Relatórios:** por vendedor no período e motivos de perda.

## Papéis

- **Administrador:** tudo, inclusive usuários, dados da empresa e etapas do funil.
- **Gestor:** vê e gerencia o trabalho da equipe toda; pode excluir registros.
- **Vendedor:** vê só as próprias oportunidades e atividades; contatos e organizações são de todos.
