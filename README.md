# Vantia CRM

CRM de vendas multiempresa da Vantia Tech. Cada empresa cliente cria a própria conta e só enxerga os próprios dados.

## Arquitetura

| Parte | Tecnologia | Pasta |
|---|---|---|
| Tela | Vue 3 + Vite + Pinia (JavaScript), servida por nginx | `web/` |
| API | Python 3.13 + FastAPI + SQLAlchemy 2 | `api/` |
| Trabalhador (webhooks, lembretes, automações) | o mesmo código da API, outro processo | `api/vantia/trabalhador.py` |
| Banco | PostgreSQL 17, com isolamento por empresa no próprio banco (RLS) | migrações em `api/migracoes/` |

Tudo roda em Docker. O desenho completo, com os porquês, está em [docs/ARQUITETURA.md](docs/ARQUITETURA.md).

> A versão anterior (Java/Spring, pastas `src/` e `pom.xml`, porta 8090) continua no repositório como
> referência até a troca ser concluída. O banco dela (H2, pasta `data/`) **não** é lido pela versão nova.

## Rodar no computador

```
copy .env.example .env      (troque as senhas e segredos)
docker compose up -d --build
```

Abra http://localhost:8091 e crie a conta da empresa em "Criar conta". A documentação da API fica em
http://localhost:8091/api/docs.

Para começar do zero: `docker compose down -v` (apaga o banco).

**Console da plataforma** (http://localhost:8091/console.html): coloque o seu e-mail em
`VANTIA_PLATAFORMA_ADMINS` no `.env` e suba de novo. Quem já tem login no CRM entra com a mesma senha.
As abas "Vantia (suporte)" das Configurações (API, webhooks, campos, auditoria) aparecem quando se entra
na conta do cliente pelo Console.

## Testes

```
docker compose run --rm --no-deps -e VANTIA_DB_NOME=vantia_teste api pytest -q
```

Usa um banco à parte (`vantia_teste`), recriado a cada rodada. `test_banco_isolado.py` e os testes de
isolamento de cada módulo são os mais importantes: provam que uma empresa não vê nem altera dados de outra.

## Como funciona o isolamento entre empresas

- Toda tabela de dados de cliente tem `empresa_id` e uma política de RLS criada por `select vantia_isolar('tabela')`.
- A API conecta com o papel `vantia_app` (sem privilégio de dono). A cada requisição, a transação define
  `vantia.empresa` com a empresa do token; o **banco** filtra toda consulta e recusa gravação em outra empresa,
  inclusive em SQL puro.
- Rotinas da plataforma (Console, trabalhador) abrem `como_sistema()` de forma explícita.

Regras para módulos novos:

1. Tabela nova de cliente: `empresa_id` + `select vantia_isolar('tabela')` na migração; modelo herda `DaEmpresa`.
2. Mudança de banco é sempre um arquivo novo em `api/migracoes` (nunca edite um que já rodou).
3. Rotas em `api/vantia/modulos/<modulo>/rotas.py`, com a classe `Rotas` (autentica, abre a transação, confere papel e plano).
4. O que interessa a outros sistemas vira evento: `eventos.publicar("coisa.acao", dados)`.
5. Crie um teste de isolamento para o módulo.

## Integrar com outros sistemas

- **API REST**: chave `vtk_...` (Configurações > API) no cabeçalho `Authorization: Bearer`. Rotas em `/api/integracao/v1`.
- **WebSocket** `/ws`: primeira mensagem `{"tipo":"entrar","token":"<chave ou sessão>","eventos":["lead.*"],"desde":123}`;
  o servidor manda `{"tipo":"evento", ...}` na hora em que as coisas acontecem.
- **Webhooks**: o Vantia chama a URL cadastrada a cada evento, com `X-Vantia-Assinatura: sha256=<HMAC do corpo>`.
  Tenta de novo em 1, 5, 30, 120 e 360 minutos.
- **Consulta de eventos**: `GET /api/integracao/v1/eventos?desde=<id>` para quem prefere buscar.

## Produção

O mesmo `docker compose`, com o `.env` de produção (segredos fortes, `VANTIA_URL_PUBLICA` com o endereço real)
e um proxy com HTTPS na frente da porta do serviço `web`. Faça cópia do volume `banco` e guarde a
`VANTIA_COFRE_CHAVE`: sem ela os tokens salvos (WhatsApp, lojas, SMTP) não abrem.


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
