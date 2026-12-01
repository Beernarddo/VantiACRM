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
3. Crie um teste de isolamento para o módulo, igual aos de `IsolamentoEntreEmpresasTest`.
4. Mudança de banco é sempre uma migração nova em `src/main/resources/db/migration` (nunca edite uma que já rodou).

## Produção

Perfil `prod` com PostgreSQL. Variáveis de ambiente:

| Variável | O quê |
|---|---|
| `SPRING_PROFILES_ACTIVE` | `prod` |
| `VANTIA_DB_URL` | ex.: `jdbc:postgresql://host:5432/vantia` |
| `VANTIA_DB_USER`, `VANTIA_DB_PASS` | usuário e senha do banco |
| `VANTIA_JWT_SECRET` | segredo aleatório com 32+ caracteres |
| `SERVER_PORT` | opcional (padrão 8090) |

## Papéis

- **Administrador:** tudo, inclusive usuários e dados da empresa.
- **Gestor:** acompanha a equipe toda.
- **Vendedor:** trabalha a própria carteira.
