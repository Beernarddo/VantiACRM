"""Chat interno da equipe (como a Comunicação do Nexo): conversa 1 a 1 com qualquer pessoa da empresa
e grupos. Mostra quem está online, quem já leu e quantas não lidas. As tabelas do chat não têm
entidade: SQL direto. O banco já filtra a empresa (chat_membros não tem empresa_id e só é lida
depois de conferir o grupo, que tem).
"""
from __future__ import annotations

import datetime as dt
import threading

from sqlalchemy import text

from vantia.modulos.push import servico as push
from vantia.nucleo.acesso import ADMIN, UsuarioLogado
from vantia.nucleo.acesso import eu as usuario_logado
from vantia.nucleo.comum import agora
from vantia.nucleo.db import db
from vantia.nucleo.erros import NegocioException, invalido
from vantia.nucleo.eventos import publicar

ONLINE_SEGUNDOS = 60
_INICIO = dt.datetime(1970, 1, 1)

# Última vez que cada pessoa abriu o chat (presença). Some ao reiniciar: é só "online agora".
_vistos: dict[int, dt.datetime] = {}
_trava = threading.Lock()


def _eu() -> UsuarioLogado:
    u = usuario_logado()
    with _trava:
        _vistos[u.id] = agora()
    return u


def _linhas(sql: str, **p) -> list:
    return list(db().execute(text(sql), p).mappings())


def _pessoa(linha) -> dict:
    with _trava:
        v = _vistos.get(linha["id"])
    return {"id": linha["id"], "nome": linha["nome"], "papel": linha["papel"],
            "online": v is not None and v > agora() - dt.timedelta(seconds=ONLINE_SEGUNDOS), "vistoEm": v}


def _msg(linha) -> dict:
    return {"id": linha["id"], "deId": linha["de_id"], "deNome": linha["de_nome"], "texto": "" if linha["apagada"] else linha["texto"],
            "apagada": linha["apagada"], "criadoEm": linha["criado_em"], "lida": linha["lida_em"] is not None}


def _ultima(linha, meu_id: int, *, de_grupo: bool) -> dict:
    return {"texto": "mensagem apagada" if linha["apagada"] else _corta(linha["texto"]), "quando": linha["criado_em"],
            "minha": linha["de_id"] == meu_id, "lida": False if de_grupo else linha["lida_em"] is not None,
            "deNome": linha["de_nome"] if de_grupo else None}


# ---------- lista lateral ----------


def lista() -> dict:
    eu = _eu()
    pessoas = [_pessoa(p) for p in _linhas(
        "select id, nome, papel from usuarios where ativo = true and id <> :eu order by lower(nome)", eu=eu.id)]
    ultimas: dict[int, dict] = {}
    for m in _linhas("select m.*, u.nome as de_nome from chat_mensagens m join usuarios u on u.id = m.de_id "
                     "where m.grupo_id is null and (m.de_id = :eu or m.para_id = :eu) "
                     "order by m.criado_em desc, m.id desc limit 3000", eu=eu.id):
        outro = m["para_id"] if m["de_id"] == eu.id else m["de_id"]
        ultimas.setdefault(outro, _ultima(m, eu.id, de_grupo=False))
    nao_lidas = {x["de_id"]: x["n"] for x in _linhas(
        "select de_id, count(*) as n from chat_mensagens where para_id = :eu and lida_em is null and apagada = false group by de_id",
        eu=eu.id)}
    itens = [{"pessoa": p, "ultima": ultimas.get(p["id"]), "naoLidas": nao_lidas.get(p["id"], 0)} for p in pessoas]

    grupos = []
    for g in _linhas("select g.id, g.nome, m.ultima_leitura, (select count(*) from chat_membros x where x.grupo_id = g.id) as n "
                     "from chat_grupos g join chat_membros m on m.grupo_id = g.id and m.usuario_id = :eu order by lower(g.nome)", eu=eu.id):
        u = _linhas("select m.*, u.nome as de_nome from chat_mensagens m join usuarios u on u.id = m.de_id "
                    "where m.grupo_id = :g order by m.criado_em desc, m.id desc limit 1", g=g["id"])
        nl = db().execute(text("select count(*) from chat_mensagens where grupo_id = :g and de_id <> :eu and apagada = false and criado_em > :l"),
                          {"g": g["id"], "eu": eu.id, "l": g["ultima_leitura"] or _INICIO}).scalar_one()
        grupos.append({"id": g["id"], "nome": g["nome"], "membros": g["n"],
                       "ultima": _ultima(u[0], eu.id, de_grupo=True) if u else None, "naoLidas": nl})
    return {"pessoas": itens, "grupos": grupos}


# ---------- 1 a 1 ----------


def pessoa(outro_id: int) -> dict:
    eu = _eu()
    outro = _outro(eu, outro_id)
    db().execute(text("update chat_mensagens set lida_em = :a where de_id = :o and para_id = :eu and lida_em is null"),
                 {"a": agora(), "o": outro_id, "eu": eu.id})
    msgs = _linhas("select * from (select m.*, u.nome as de_nome from chat_mensagens m join usuarios u on u.id = m.de_id "
                   "where m.grupo_id is null and ((m.de_id = :eu and m.para_id = :o) or (m.de_id = :o and m.para_id = :eu)) "
                   "order by m.criado_em desc, m.id desc limit 300) x order by criado_em, id", eu=eu.id, o=outro_id)
    return {"pessoa": outro, "mensagens": [_msg(m) for m in msgs]}


def enviar_pessoa(outro_id: int, texto_: str | None) -> dict:
    eu = _eu()
    _outro(eu, outro_id)
    t = _texto(texto_)
    m = _inserir(eu, outro_id, None, t)
    publicar("chat.mensagem", {**m, "paraId": outro_id, "grupoId": None}, usuarios=[eu.id, outro_id])
    push.enviar(outro_id, push.Aviso(f"{eu.nome} (equipe)", _corta(t), f"#/conversas/pessoa/{eu.id}", f"chat-p{eu.id}"))
    return m


def _outro(eu: UsuarioLogado, outro_id: int | None) -> dict:
    if outro_id is None or outro_id == eu.id:
        raise NegocioException.nao_encontrado("Pessoa")
    p = _linhas("select id, nome, papel from usuarios where id = :i", i=outro_id)
    if not p:
        raise NegocioException.nao_encontrado("Pessoa")
    return _pessoa(p[0])


# ---------- grupos ----------


def _marcar_leitura(grupo_id: int, usuario_id: int) -> None:
    db().execute(text("update chat_membros set ultima_leitura = :a where grupo_id = :g and usuario_id = :u"),
                 {"a": agora(), "g": grupo_id, "u": usuario_id})


def _ids_dos_membros(grupo_id: int) -> list[int]:
    return [x["usuario_id"] for x in _linhas("select usuario_id from chat_membros where grupo_id = :g", g=grupo_id)]


def grupo(grupo_id: int) -> dict:
    eu = _eu()
    g = _grupo_do_usuario(eu, grupo_id)
    _marcar_leitura(grupo_id, eu.id)
    membros = _linhas("select u.id, u.nome, u.papel from chat_membros m join usuarios u on u.id = m.usuario_id "
                      "where m.grupo_id = :g order by lower(u.nome)", g=grupo_id)
    msgs = _linhas("select * from (select m.*, u.nome as de_nome from chat_mensagens m join usuarios u on u.id = m.de_id "
                   "where m.grupo_id = :g order by m.criado_em desc, m.id desc limit 300) x order by criado_em, id", g=grupo_id)
    criador = g["criado_por_id"]
    return {"id": grupo_id, "nome": g["nome"], "criadoPorId": criador, "membros": [_pessoa(p) for p in membros],
            "mensagens": [_msg(m) for m in msgs], "podeEditar": criador == eu.id or eu.papel == ADMIN}


def enviar_grupo(grupo_id: int, texto_: str | None) -> dict:
    eu = _eu()
    g = _grupo_do_usuario(eu, grupo_id)
    t = _texto(texto_)
    m = _inserir(eu, None, grupo_id, t)
    _marcar_leitura(grupo_id, eu.id)
    membros = _ids_dos_membros(grupo_id)
    publicar("chat.mensagem", {**m, "paraId": None, "grupoId": grupo_id, "grupoNome": g["nome"]}, usuarios=membros)
    for u in membros:
        if u != eu.id:
            push.enviar(u, push.Aviso(f"{g['nome']} · {eu.nome}", _corta(t), f"#/conversas/grupo/{grupo_id}", f"chat-g{grupo_id}"))
    return m


def criar_grupo(r) -> int:
    """r: nome, membros (ids). Quem cria entra sempre."""
    eu = _eu()
    nome = _nome_grupo(r)
    membros = _membros_validos(r.membros)
    membros.setdefault(eu.id)
    if len(membros) < 2:
        raise invalido("Escolha pelo menos uma pessoa para o grupo.")
    gid = db().execute(text("insert into chat_grupos (empresa_id, nome, criado_por_id, criado_em) values (:e, :n, :c, :a) returning id"),
                       {"e": eu.empresa_id, "n": nome, "c": eu.id, "a": agora()}).scalar_one()
    for m in membros:
        db().execute(text("insert into chat_membros (grupo_id, usuario_id) values (:g, :u)"), {"g": gid, "u": m})
    return gid


def editar_grupo(grupo_id: int, r) -> None:
    """Renomear e trocar membros: quem criou o grupo ou administrador."""
    eu = _eu()
    g = _grupo_da_empresa(grupo_id)
    if g["criado_por_id"] != eu.id and eu.papel != ADMIN:
        raise NegocioException(403, "Só quem criou o grupo (ou o administrador) muda o grupo.")
    db().execute(text("update chat_grupos set nome = :n where id = :g"), {"n": _nome_grupo(r), "g": grupo_id})
    novos = _membros_validos(r.membros)
    novos.setdefault(g["criado_por_id"])
    atuais = _ids_dos_membros(grupo_id)
    for a in atuais:
        if a not in novos:
            db().execute(text("delete from chat_membros where grupo_id = :g and usuario_id = :u"), {"g": grupo_id, "u": a})
    for n in novos:
        if n not in atuais:
            db().execute(text("insert into chat_membros (grupo_id, usuario_id) values (:g, :u)"), {"g": grupo_id, "u": n})


def sair_grupo(grupo_id: int) -> None:
    eu = _eu()
    _grupo_do_usuario(eu, grupo_id)
    db().execute(text("delete from chat_membros where grupo_id = :g and usuario_id = :u"), {"g": grupo_id, "u": eu.id})


def _grupo_da_empresa(grupo_id: int):
    g = _linhas("select * from chat_grupos where id = :g", g=grupo_id)
    if not g:
        raise NegocioException.nao_encontrado("Grupo")
    return g[0]


def _grupo_do_usuario(eu: UsuarioLogado, grupo_id: int):
    g = _grupo_da_empresa(grupo_id)
    n = db().execute(text("select count(*) from chat_membros where grupo_id = :g and usuario_id = :u"), {"g": grupo_id, "u": eu.id}).scalar_one()
    if n == 0:
        raise NegocioException.nao_encontrado("Grupo")
    return g


def _membros_validos(ids: list[int | None] | None) -> dict[int, None]:
    """Ids de usuários ativos da empresa, sem repetição e na ordem pedida (dict = conjunto ordenado)."""
    s: dict[int, None] = {}
    for i in ids or []:
        if i is None:
            continue
        if db().execute(text("select count(*) from usuarios where id = :i and ativo = true"), {"i": i}).scalar_one() == 0:
            raise invalido("Pessoa inválida no grupo.")
        s.setdefault(i)
    if len(s) > 100:
        raise invalido("No máximo 100 pessoas por grupo.")
    return s


def _nome_grupo(r) -> str:
    n = "" if r is None or r.nome is None else r.nome.strip()
    if not n:
        raise invalido("Dê um nome ao grupo.")
    return n[:80]


# ---------- comum ----------


def apagar(id_: int) -> None:
    """Apaga a própria mensagem (fica "mensagem apagada" para todos)."""
    eu = _eu()
    n = db().execute(text("update chat_mensagens set apagada = true where id = :i and de_id = :eu"), {"i": id_, "eu": eu.id}).rowcount
    if n == 0:
        raise NegocioException.nao_encontrado("Mensagem")


def nao_lidas_para_sino() -> list[tuple]:
    """Não lidas para o sino: (tipo, id, nome, texto, quando, id da mensagem)."""
    eu = usuario_logado()
    linhas = [("pessoa", m["de_id"], m["nome"], m["texto"], m["criado_em"], m["id"]) for m in _linhas(
        "select m.de_id, u.nome, m.texto, m.criado_em, m.id from chat_mensagens m join usuarios u on u.id = m.de_id "
        "where m.para_id = :eu and m.lida_em is null and m.apagada = false order by m.criado_em desc", eu=eu.id)]
    linhas += [("grupo", m["id"], m["nome"], f"{m['de_nome']}: {m['texto']}", m["criado_em"], m["id_mensagem"]) for m in _linhas(
        "select g.id, g.nome, m.texto, m.criado_em, m.id as id_mensagem, u.nome as de_nome from chat_mensagens m "
        "join chat_grupos g on g.id = m.grupo_id join chat_membros b on b.grupo_id = g.id and b.usuario_id = :eu "
        "join usuarios u on u.id = m.de_id "
        "where m.de_id <> :eu and m.apagada = false "
        "and m.criado_em > coalesce(b.ultima_leitura, timestamp '1970-01-01 00:00:00') order by m.criado_em desc", eu=eu.id)]
    return linhas


def _inserir(eu: UsuarioLogado, para: int | None, grupo_: int | None, texto_: str) -> dict:
    quando = agora()
    mid = db().execute(text("insert into chat_mensagens (empresa_id, de_id, para_id, grupo_id, texto, criado_em) "
                            "values (:e, :de, :para, :g, :t, :a) returning id"),
                       {"e": eu.empresa_id, "de": eu.id, "para": para, "g": grupo_, "t": texto_, "a": quando}).scalar_one()
    return {"id": mid, "deId": eu.id, "deNome": eu.nome, "texto": texto_, "apagada": False, "criadoEm": quando, "lida": False}


def _texto(t: str | None) -> str:
    s = "" if t is None else t.strip()
    if not s:
        raise invalido("Escreva a mensagem.")
    if len(s) > 4000:
        raise invalido("Mensagem muito longa (máximo 4.000 caracteres).")
    return s


def _corta(s: str | None) -> str | None:
    return None if s is None else s[:120] + "…" if len(s) > 120 else s
