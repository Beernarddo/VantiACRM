# Vantia CRM: arquitetura

Definida em 04/12/2026 a partir dos requisitos: Docker, front em Vue 3 ou React (JS), back em
Python 3 ou Rust, PostgreSQL, e o CRM tem de se ligar a qualquer solução por API ou WebSocket.

## Decisão

| Camada | Escolha | Por quê |
|---|---|---|
| Back-end | **Python 3.13 + FastAPI** | API REST e WebSocket no mesmo framework, documentação OpenAPI gerada sozinha (é ela que o integrador lê), ecossistema pronto para os conectores (WhatsApp, lojas, e-mail, planilhas). Rust daria mais desempenho bruto, mas o gargalo de um CRM é o banco, e o custo de escrever e manter 180 rotas de regra de negócio em Rust é muito maior. |
| Banco | **PostgreSQL 17** | Requisito. Usamos o que ele tem de melhor para o caso: segurança por linha (isolamento entre empresas imposto pelo banco), JSONB (eventos, campos personalizados) e LISTEN/NOTIFY (tempo real sem um serviço de fila a mais). |
| Front-end | **Vue 3 + Vite + Vue Router + Pinia (JavaScript)** | As telas atuais são JS puro por telas; cada uma vira um componente Vue quase um para um, reaproveitando o CSS (inclusive a camada de celular). React exigiria reescrever também o jeito de montar as telas. |
| Empacotamento | **Docker Compose** | Quatro serviços: `db`, `api`, `trabalhador`, `web`. |

## Serviços (docker-compose.yml)

```
navegador / outro sistema
        │  http(s) e ws(s)
        ▼
   ┌─────────┐   /api, /ws    ┌─────────┐        ┌──────────────┐
   │   web   │ ─────────────► │   api   │ ─────► │ db (Postgres)│
   │ nginx + │                │ FastAPI │        └──────────────┘
   │ Vue 3   │                └─────────┘               ▲
   └─────────┘                                          │
                              ┌──────────────┐          │
     webhooks de saída ◄───── │ trabalhador  │ ─────────┘
                              └──────────────┘
```

- **web**: nginx servindo o Vue já compilado e repassando `/api` e `/ws` para a API. É a única porta exposta.
- **migrar**: aplica as migrações (`python -m vantia.migrar`) com a senha do dono do banco e termina. É o
  único serviço da aplicação com essa senha; `api` e `trabalhador` só sobem depois que ele termina bem.
- **api**: FastAPI (uvicorn). Conecta como `vantia_app` (sem a senha do dono). Sem estado: pode ter várias réplicas.
- **backup**: um `pg_dump` por dia na pasta `backups/` (ver README).
- **trabalhador**: mesma imagem da API, outro comando (`python -m vantia.trabalhador`). Entrega webhooks, roda as rotinas de hora em hora (teste grátis, automações por tempo) e limpa eventos antigos.
- **db**: PostgreSQL com volume.

## Como o Vantia se integra com outras soluções

Tudo que acontece de relevante vira um **evento** (`lead.criado`, `oportunidade.ganha`,
`mensagem.recebida`...; catálogo em `api/vantia/nucleo/eventos.py`). O evento é gravado na mesma
transação do dado e sai por três caminhos:

1. **WebSocket** `/ws`: o cliente conecta, manda `{"tipo":"entrar","token":"<JWT ou chave vtk_>","eventos":["lead.*"],"desde":123}` e passa a receber `{"tipo":"evento","id":..,"evento":"lead.criado","em":"..","dados":{..}}`. É o que a tela usa (chat, avisos, funil ao vivo) e o que um sistema externo usa para ouvir.
2. **Webhooks**: em Configurações > Integrações o administrador cadastra uma URL e os eventos que quer. O trabalhador faz `POST` com o evento, assinado (`X-Vantia-Assinatura: sha256=<HMAC do corpo>`), e tenta de novo com espera crescente se o outro lado falhar.
3. **Consulta**: `GET /api/integracao/v1/eventos?desde=<id>` devolve os eventos em ordem, para quem prefere buscar.

Para **entrar** dados: `POST /api/integracao/v1/leads` e `/oportunidades` (cria ou atualiza pelo
`codigoExterno`), com chave de API (`X-Api-Key: vtk_...`). A documentação navegável fica em
`/api/docs` (OpenAPI em `/api/openapi.json`).

## Isolamento entre empresas

Imposto pelo PostgreSQL (RLS), não pelo código. Detalhes em `api/vantia/nucleo/db.py`:
toda tabela com `empresa_id` tem uma política; a API conecta com o papel `vantia_app` (não é dono
das tabelas) e define a empresa a cada transação. Esquecer um filtro não vaza dado de outra empresa.

## Estrutura de pastas

```
api/
  migracoes/            V<n>__<nome>.sql|.py  (nunca editar uma que já rodou)
  vantia/
    main.py             monta o app e inclui as rotas dos módulos
    config.py           variáveis de ambiente
    migrar.py           aplica migrações
    tempo_real.py       WebSocket /ws
    trabalhador.py      webhooks e rotinas
    nucleo/             db, rotas (login/transação), acesso (papéis), erros, segurança, eventos, comum
    modelos/            tabelas (SQLAlchemy), um arquivo por assunto
    modulos/<nome>/     servico.py (regras) e rotas.py (endereços) de cada módulo
  tests/
web/
  src/                  Vue 3: telas/, componentes/, lojas (Pinia), api.js, tempo-real.js
```

## Convenções do back-end (valem para todo módulo)

1. **Mesmo contrato da versão Java**: mesmos caminhos, verbos, códigos HTTP, nomes de campo
   (camelCase) e mensagens de erro em português. Erro é sempre `{"erro": "mensagem"}`.
2. **Rota** = função síncrona decorada com `Rotas` (`nucleo/rotas.py`). Ao entrar nela já existem
   `db()` (sessão na empresa do usuário, transação confirmada no fim) e `eu()` (usuário logado).
   Papéis: `@r.get("", papeis=("ADMIN","GESTOR"))`. Criação: `status=201`.
3. **Corpo** da requisição = classe `Req` (`nucleo/comum.py`) com campos opcionais + validação
   explícita (`exigir`, `max_tam`, `email_valido`), com as mesmas mensagens do Java.
4. **Resposta** = `dict`/`list` com chaves camelCase (o que o `record` Java devolvia). Datas saem
   em ISO; dinheiro (`Decimal`) sai como número.
5. **Serviço** = funções de módulo em `modulos/<nome>/servico.py`, com o nome do método Java em
   snake_case (`OportunidadeService.ganhar` vira `oportunidade.servico.ganhar`). Um módulo chama o
   outro importando a função.
6. **Modelos** ficam em `vantia/modelos/` (nunca dentro do módulo). Entidade de cliente herda de
   `DaEmpresa`. Tabela sem entidade no Java (chat, push, auditoria, planos, console) usa SQL com `text()`.
7. **Consulta por id** de registro: `buscar(Modelo, id, "Oportunidade")` (404 se não for da empresa).
   Escopo por responsável: `Escopo.visivel().filtrar(Modelo.responsavel_id)`.
8. **Evento**: ao criar/alterar/excluir algo do catálogo, chame `publicar(...)` (`nucleo/eventos.py`).
9. **Horário**: `agora()`/`hoje()` de `nucleo/comum.py` (hora local de São Paulo, sem fuso, como as colunas).
10. Comentários e nomes em português, como no resto do projeto. Comentário explica o porquê.

## Convenções do front-end

1. Uma tela antiga (`static/js/telas/x.js`) vira `web/src/telas/X.vue`, com o mesmo endereço (`#/...`).
2. Chamadas pelo `api` de `web/src/api.js`. Estado global (sessão, empresa, tema) nas lojas Pinia.
3. O CSS é o mesmo (`web/src/estilos/app.css` e `celular.css`): as classes não mudam.
4. Tempo real pelo `web/src/tempo-real.js` (`aoEvento('chat.mensagem', fn)`), não por consulta periódica.
