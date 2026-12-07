# Guia do porte do back-end (Java -> Python)

Para quem está portando um módulo do Vantia CRM de Spring Boot para FastAPI. Leia junto com
`docs/ARQUITETURA.md` (seção "Convenções do back-end").

## Fonte da verdade

- Java: `src/main/java/tech/vantia/crm/<pacote>/` (controllers, services, repositories).
- Testes Java: `src/test/java/tech/vantia/crm/*Test.java` (dizem o comportamento esperado).
- Banco: `api/migracoes/V*.sql`.
- Tela que consome a API: `src/main/resources/static/js/` (para tirar dúvida de formato de resposta).

O contrato NÃO muda: mesmos caminhos, verbos, parâmetros, códigos HTTP, nomes de campo no JSON
(camelCase), mesmas mensagens de erro em português (copie o texto, com acentos), mesmas regras
de permissão. Erro é sempre `{"erro": "mensagem"}`.

## Fundação pronta (leia o código, é curto)

| Arquivo | O que tem |
|---|---|
| `api/vantia/nucleo/db.py` | `db()` (sessão SQLAlchemy da requisição), `transacao(empresa_id)`, `como_sistema()`, `como_empresa(id)`, `empresa_atual()`, `Base`, `DaEmpresa` |
| `api/vantia/nucleo/rotas.py` | `Rotas` (decoradores das rotas com login/papéis/transação), `para_json`, `definir_trava_de_modulo` |
| `api/vantia/nucleo/acesso.py` | `eu()`, `operador()`, `Escopo`, `ve_tudo()`, `ids_visiveis()`, `exigir_ver()`, `exigir_gestao()`, `exigir_papel()`, `ip_atual()` |
| `api/vantia/nucleo/erros.py` | `NegocioException(status, msg)`, `.nao_encontrado("Lead")`, `invalido(msg)`, `conflito(msg)`, `AcessoNegado` |
| `api/vantia/nucleo/comum.py` | `Req` (corpo JSON), `exigir`, `max_tam`, `email_valido`, `texto`, `um_de`, `so_digitos`, `normalizar_email`, `agora()`, `hoje()`, `like`, `paginar`, `pagina_de`, `ref`, `buscar` |
| `api/vantia/nucleo/seguranca.py` | senhas (bcrypt), JWT, cofre (`cifrar`/`decifrar`/`aleatorio`/`sha256_hex`), TOTP, `limite` (tentativas) |
| `api/vantia/nucleo/eventos.py` | `publicar(tipo, dados, responsavel_id=, usuarios=)` e o `CATALOGO` |
| `api/vantia/modelos/` | as 30 entidades e enums (`from vantia.modelos import Lead, LeadStatus, ...`). Leia o docstring de cada classe e `_base.py`. |
| `api/vantia/modulos/webhooks/` | módulo de exemplo já pronto (rotas + serviço com SQL `text()`) |
| `api/tests/conftest.py` | fixtures `cliente`, `conta`, `nova_conta`, classes `Conta`/`Pessoa` |

## Como fica um módulo

```
api/vantia/modulos/<pacote>/__init__.py      (vazio)
api/vantia/modulos/<pacote>/servico.py       regras (funções de módulo)
api/vantia/modulos/<pacote>/rotas.py         endereços (um ou mais `Rotas`)
api/tests/test_<pacote>.py                   testes (porte dos testes Java do assunto + os seus)
```

O nome do pacote Python é o do pacote Java. `main.py` acha sozinho todo `Rotas` declarado em
`modulos/*/rotas.py`; não registre nada em lugar nenhum.

```python
# rotas.py
from vantia.modulos.perda import servico
from vantia.nucleo.comum import Req
from vantia.nucleo.rotas import Rotas

r = Rotas("/api/motivos-perda")

class MotivoReq(Req):
    id: int | None = None
    nome: str | None = None
    ativo: bool | None = None

@r.get("")
def listar(inativos: bool = False):
    return servico.listar(inativos)

@r.put("", papeis=("ADMIN", "GESTOR"))
def salvar(itens: list[MotivoReq]):
    return servico.salvar(itens)
```

### Tabela de equivalência

| Java | Python |
|---|---|
| `@PreAuthorize("hasAnyRole('ADMIN','GESTOR')")` | `@r.get(..., papeis=("ADMIN","GESTOR"))` |
| `hasRole('SUPORTE')` junto com papel | `papeis=(...), suporte=True` |
| `@ResponseStatus(CREATED)` | `status=201` |
| método `void` de controller | função sem `return` (responde 200 vazio) |
| `@RequestParam(required=false) Long x` | `x: int \| None = None` (o nome do parâmetro na URL é o do Java, camelCase: use `Query(alias="responsavelId")` quando o nome Python for diferente) |
| `@RequestParam LocalDate de` | `de: datetime.date \| None = None` |
| `MultipartFile arquivo` | `arquivo: UploadFile` (rota continua síncrona: `arquivo.file.read()`) |
| `ResponseEntity` com arquivo | devolva `starlette.responses.Response(conteudo, media_type=..., headers=...)` |
| `record XReq(@NotBlank(message="M") String a)` | `class XReq(Req): a: str \| None = None` + `exigir(req.a, "M")` na rota ou no serviço |
| `@Size(max=120, message="M")` | `max_tam(req.a, 120, "M")` |
| `record XDto(...)` + `XDto.de(e)` | função `dto(e) -> dict` com as MESMAS chaves em camelCase |
| `Ref.de(u)` | `ref(u)` |
| `Pagina.de(page, mapa)` / `Pagina.pedir(p)` | `paginar(select(...), pagina, mapa)` |
| `Pagina.like(q)` | `like(q)` |
| `repo.buscar(id)` / `findById` | `buscar(Modelo, id)` (None se não existe NA EMPRESA) ou `buscar(Modelo, id, "Lead")` (404) |
| `repo.save(novo)` | `db().add(novo); db().flush()` (o flush dá o id) |
| alterar entidade carregada | só atribuir; a transação da rota grava no fim |
| `repo.delete(e)` | `db().delete(e)` |
| consulta JPQL do repository | `db().execute(select(Modelo).where(...)).scalars().all()` |
| `JdbcTemplate` | `db().execute(text("... :p"), {"p": v})` (`.mappings()` para ler por nome) |
| `Acesso.eu()` / `UsuarioLogado.atual()` | `eu()` |
| `Acesso.Escopo.visivel()` em consulta | `Escopo.visivel().filtrar(Modelo.responsavel_id)` |
| `Acesso.exigirVer(op.getResponsavel(), "Oportunidade")` | `exigir_ver(op.responsavel_id, "Oportunidade")` |
| `Referencias.responsavel(id)` etc. | `vantia.modulos.comum.referencias` (módulo do agente do núcleo: `responsavel(id)`, `organizacao(id)`, `contato(id)`, `etapa(id)`, `eu_usuario()`) |
| `TenantContext.comoSistema(() -> tx.execute(...))` | `with como_sistema(): ...` (transação PRÓPRIA, separada da rota) |
| `AuditoriaService.anotar(acao, detalhe)` | `from vantia.modulos.auditoria.servico import anotar` |
| `LocalDateTime.now()` / `LocalDate.now()` | `agora()` / `hoje()` |
| `@Scheduled` | função sem argumentos que abre a própria transação (`como_sistema()` / `como_empresa(id)`); o `vantia/trabalhador.py` chama pelo nome (veja a lista `ROTINAS` lá e mantenha o nome esperado) |
| `@Value("${vantia.x}")` | `config().x` (`vantia/config.py`) |
| `Cofre.cifrar` / `sha256Hex` / `aleatorio` | `seguranca.cifrar` / `sha256_hex` / `aleatorio` |

### Regras que evitam erro

1. **Isolamento**: o banco filtra por empresa sozinho. Não escreva `where empresa_id = ...` (não faz
   mal, mas não é a trava). `empresa_id` é preenchido sozinho no insert de entidade `DaEmpresa`;
   em `insert` com `text()` informe `empresa_id` (`eu().empresa_id` ou `empresa_atual()`).
   Como SISTEMA, informe `empresa_id` sempre.
2. **Rota pública** (`acesso="publico"`) e **rotina** não têm transação: abra com
   `como_sistema()` ou `como_empresa(id)`. Objetos carregados continuam legíveis depois de fechar.
3. **Chamada a outro módulo**: `from vantia.modulos.<outro>.servico import funcao`, com o nome do
   método Java em snake_case. Se o outro módulo é de outro agente e pode não existir ainda, faça o
   import DENTRO da função (import tardio), nunca no topo do arquivo. Não escreva o módulo do outro.
4. **Validação**: a ordem e o texto das mensagens são os do Java (`@Valid` primeiro, depois as regras do serviço).
   JSON malformado ou tipo errado já responde 400 "Dados inválidos." sozinho.
5. **Enum na resposta** sai como o nome ("ABERTA"). Enum na entrada: declare o campo como `str`
   e converta (`LeadStatus(valor)`), respondendo 400 "Dados inválidos." se não existir.
6. **Dinheiro** é `Decimal` (nunca float). Na resposta sai como número sozinho.
7. **Eventos**: publique os do catálogo nos pontos certos (criar, alterar, mudar etapa, ganhar,
   perder, excluir...), com `responsavel_id` quando o registro tem dono. `dados` pequeno, camelCase,
   com `id`. Se precisar de um tipo novo, acrescente no `CATALOGO`.
8. **Não mexa** em `nucleo/`, `modelos/`, `main.py`, `migrar.py`, migrações existentes nem em módulo de
   outro agente. Faltou algo na fundação ou no modelo? Resolva dentro do seu módulo e relate no final.
   Precisa de tabela/coluna nova? Não deve precisar: o banco é o mesmo.
9. Comentários em português explicando o porquê (traga os do Java). Sem código morto.

## Como testar

Não há Python na máquina: tudo roda em Docker. O PostgreSQL do projeto (`vantia-db-1`) já está no ar.
Cada agente usa um banco de teste com nome próprio (é recriado do zero a cada rodada) e carrega só os módulos de que precisa:

```
cd C:/Users/bfontoura/Desktop/vantia-crm
MSYS_NO_PATHCONV=1 docker compose run --rm --no-deps \
  -v "C:/Users/bfontoura/Desktop/vantia-crm/api:/app" \
  -e VANTIA_DB_NOME=vantia_teste_<seu_nome> \
  -e VANTIA_SO_MODULOS=<modulos,separados,por,virgula> \
  api pytest -q tests/test_<pacote>.py
```

(`VANTIA_SO_MODULOS` vazio carrega todos; use a lista enquanto outros módulos estão em obra. Inclua
sempre os do núcleo: `auth,usuario,empresa,auditoria,plano,funil,perda,campo,comum,notificacao`.)

Os testes usam `conta` / `nova_conta()` de `tests/conftest.py` (cria empresa + admin logado pela
API). Porte os testes Java do seu assunto e acrescente os casos de permissão (vendedor não vê o do
outro) e de isolamento (empresa B recebe 404 no registro da empresa A). Rode até passar.

## O que o núcleo já entrega (assinaturas)

- Serviços devolvem `dict` em camelCase. `auth.servico`: `cadastrar`, `criar_conta_cliente(nome_empresa, nome, email, segmento, plano_id)`
  (devolve `{empresaId, usuarioId, email, senhaProvisoria}`), `entrar`, `entrar_com_codigo`, `esqueci_senha`, `redefinir_senha`, `entrar_como_suporte`.
- `plano.servico`: `liberado(empresa_id)` (objeto com `.tem(Modulo.X)`, `plano`, `modulos`, `extras`, `max_usuarios`, `teste_ate`), `esquecer(empresa_id | None)`,
  `plano_padrao()`, `planos()`, `criar(PlanoReq)`, `atualizar(id, PlanoReq)`, `definir_conta(empresa_id, plano_id, extras, max_usuarios)`,
  `precos_modulos()`, `definir_preco_modulo(chave, valor)`, `preco(p)`; `Modulo` e `PlanoReq` importáveis de lá.
- `empresa.servico`: `aplicar_segmento`, `salvar_descontos`, `salvar_personalizacao`, `limite_desconto(papel)`, `aplicar(empresa, segmento)`, `ler(empresa)`.
- `campo.servico`: `aplicar(entidade, atual_json, valores)`, `ler(json)`, `listar(entidade)`, `entidade_de(texto)`.
- `funil.servico`: `chaves(json)`, `etapas()`, `dto(e)`, `criar_padrao(empresa_id, lista=None)`, `campos_disponiveis()`.
- `perda.servico`: `nomes_ativos()`, `listar(inativos)`, `criar_padrao(empresa_id, nomes=None)`.
- `comum.email`: `enviar(Email(para, assunto, texto, responder_para, nome_remetente), proprio=None)` -> "ENVIADO" | "SIMULADO"; `simulados()`.
- `comum.qrcode.svg(texto)`; `comum.extras.extras_ler(json)`; `comum.referencias`: `eu_usuario`, `responsavel`, `organizacao`, `contato`, `etapa`.
- `auth.dois_fatores`: `iniciar`, `ativar`, `desativar`, `desativar_de`, `confere(usuario, codigo)`.
- `auditoria.servico`: `anotar(acao, detalhe)`, `registrar(empresa_id, usuario_id, usuario_nome, acao, detalhe)`.
- `tests/conftest.py`: além de `cliente`/`conta`/`nova_conta`, `Conta.novo_usuario(papel)` e `Conta.suporte()` (sessão de suporte da Vantia).
- O sino (`notificacao.servico`) espera, por import tardio: `canal.servico.nao_lidas_minhas()` (lista de dicts no formato do MensagemDto:
  id, numero, canal, texto, criadoEm, contato{nome}, nomeExterno) e `chat.servico.nao_lidas_para_sino()` (lista de tuplas
  (tipo, id, nome, texto, quando, id_mensagem)).

## Divisão dos módulos restantes entre agentes

| Grupo | Pacotes |
|---|---|
| clientes | organizacao, contato, relacionamento, lead, distribuicao |
| vendas | oportunidade, atividade, produto, previsao, meta, painel |
| conversas | canal, mensagem, chat, push, anexo |
| integracoes | integracao, loja, automacao |
| console | console |

Quando seu código precisa de um módulo de outro grupo: import tardio dentro da função (regra 3). Nos testes, quando o módulo do outro
grupo ainda não existir, crie o dado pelo modelo (como SISTEMA/na empresa, com `transacao(empresa_id)`) ou pule com
`pytest.importorskip("vantia.modulos.<x>.rotas")`. Releia a pasta `modulos/` perto do fim: se o módulo do outro já chegou, rode os testes com ele.
