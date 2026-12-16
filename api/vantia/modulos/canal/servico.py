"""Canais da empresa (WhatsApp da Meta e e-mail) e as conversas com clientes.

Configuração (Configurações › WhatsApp e e-mail, só administrador): os segredos ficam cifrados e
nunca voltam para a tela, só os 4 últimos caracteres.

Conversas: o vendedor vê as dele (e as de número ainda sem dono); administrador e gestor veem as do
seu escopo.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import threading
import time
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import joinedload

from vantia.config import config
from vantia.modelos import Canal, CanalTipo, Contato, Mensagem, MensagemDirecao, MensagemStatus, Usuario
from vantia.modulos.auditoria.servico import anotar
from vantia.modulos.canal import telefones, whatsapp
from vantia.modulos.comum import email as correio
from vantia.modulos.comum import referencias
from vantia.nucleo import rede, seguranca
from vantia.nucleo.acesso import Escopo, eu, ve_tudo
from vantia.nucleo.comum import agora, ref
from vantia.nucleo.db import db
from vantia.nucleo.erros import NegocioException, invalido
from vantia.nucleo.eventos import publicar

_PHONE_ID = re.compile(r"[0-9]{5,30}")
_EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


# ================================================================ configuração dos canais


def _do_tipo(tipo: CanalTipo) -> Canal | None:
    return db().execute(select(Canal).where(Canal.tipo == tipo)).scalars().first()


def por_chave(chave: str) -> Canal | None:
    """Usado pelo webhook, rodando como SISTEMA (ainda sem empresa)."""
    return db().execute(select(Canal).where(Canal.chave == chave)).scalars().first()


def listar() -> dict:
    w = _do_tipo(CanalTipo.WHATSAPP)
    e = _do_tipo(CanalTipo.EMAIL)
    return {
        "WHATSAPP": _dto(w) if w is not None else _canal_dto(CanalTipo.WHATSAPP, False, False, None, None, {}),
        "EMAIL": _dto(e) if e is not None else _canal_dto(
            CanalTipo.EMAIL, False, False, None, None, {"modo": "VANTIA", "vantiaConfigurado": correio.plataforma_configurada()}),
    }


def _criar_se_falta(tipo: CanalTipo) -> Canal:
    c = _do_tipo(tipo)
    if c is None:
        c = Canal(tipo=tipo, chave=seguranca.aleatorio(24))
        db().add(c)
        db().flush()
    return c


def salvar_whatsapp(r) -> dict:
    """r: phoneNumberId, token, appSecret, numero (API oficial do WhatsApp / Cloud API da Meta)."""
    c = _criar_se_falta(CanalTipo.WHATSAPP)
    atual = whatsapp_de(c)
    phone = _limpo(r.phone_number_id)
    if phone is None or not _PHONE_ID.fullmatch(phone):
        raise invalido("Informe o Phone number ID (só números, está no painel da Meta).")
    token = _manter(r.token, None if atual is None else atual.get("token"))
    if token is None:
        raise invalido("Informe o token de acesso permanente.")
    secret = _manter(r.app_secret, None if atual is None else atual.get("appSecret"))
    if secret is None:
        # Sem ele não dá para conferir quem está mandando as mensagens recebidas (qualquer um forjaria uma).
        raise invalido("Informe o App Secret (chave secreta do app, no painel da Meta). É ele que confere as mensagens recebidas.")
    verify = atual["verifyToken"] if atual is not None and atual.get("verifyToken") is not None else seguranca.aleatorio(18)
    _gravar(c, {"phoneNumberId": phone, "token": token, "appSecret": secret, "verifyToken": verify, "numero": _corta_limpo(r.numero, 30)})
    c.ativo = True
    anotar("CANAL", "Configurou o WhatsApp")
    return _dto(c)


def salvar_email(r) -> dict:
    """modo VANTIA = SMTP da Vantia (responder-para = o vendedor); PROPRIO = servidor da empresa."""
    c = _criar_se_falta(CanalTipo.EMAIL)
    atual = email_de(c)
    proprio = r.modo == "PROPRIO"
    if proprio:
        if _limpo(r.host) is None:
            raise invalido("Informe o servidor SMTP.")
        if _limpo(r.remetente) is None or not _EMAIL.fullmatch(r.remetente.strip()) or len(r.remetente) > 200:
            raise invalido("Informe o e-mail remetente.")
        if len(r.host.strip()) > 200 or (r.usuario is not None and len(r.usuario) > 200) or (r.senha is not None and len(r.senha) > 500):
            raise invalido("Dados do servidor de e-mail longos demais.")
        porta = 587 if r.porta is None else r.porta
        # Servidor público e porta de e-mail (25, 465, 587 ou 2525): a mesma trava das outras chamadas para fora.
        rede.conferir_host(r.host, porta, portas=None if rede.rede_interna_liberada() else rede.PORTAS_SMTP, ao_salvar=True)
        novo = {"modo": "PROPRIO", "host": _limpo(r.host), "porta": porta, "usuario": _limpo(r.usuario),
                "senha": _manter(r.senha, None if atual is None else atual.get("senha")), "remetente": _limpo(r.remetente),
                "tls": r.tls is None or r.tls, "nomeRemetente": _corta_limpo(r.nome_remetente, 80)}
    else:
        novo = {"modo": "VANTIA", "host": None, "porta": None, "usuario": None, "senha": None, "remetente": None, "tls": True,
                "nomeRemetente": _corta_limpo(r.nome_remetente, 80)}
    _gravar(c, novo)
    c.ativo = True
    anotar("CANAL", f"Configurou o e-mail ({'servidor próprio' if proprio else 'servidor da Vantia'})")
    return _dto(c)


def desligar(tipo: CanalTipo) -> None:
    c = _do_tipo(tipo)
    if c is not None:
        c.ativo = False
    anotar("CANAL", "Desligou o " + ("WhatsApp" if tipo == CanalTipo.WHATSAPP else "e-mail"))


def testar(tipo: CanalTipo) -> dict:
    """WhatsApp: confere o token na Meta. E-mail: manda um e-mail de teste para quem clicou."""
    if tipo == CanalTipo.WHATSAPP:
        cfg = whatsapp_ativo()
        if cfg is None:
            raise NegocioException(409, "Salve a configuração do WhatsApp antes.")
        try:
            return {"resultado": f"Conectado ao número {whatsapp.conferir(cfg)}."}
        except whatsapp.ErroWhatsapp as e:
            raise NegocioException(502, str(e)) from None
    cfg = email_ativo()
    if cfg is None:
        raise NegocioException(409, "Salve a configuração do e-mail antes.")
    u = eu()
    if cfg.get("modo") == "PROPRIO":
        _um_teste_por_vez(u.empresa_id)
    res = correio.enviar(correio.Email(u.email, "Teste do Vantia CRM", "Se você recebeu este e-mail, o envio pelo Vantia CRM está funcionando.",
                                       None, cfg.get("nomeRemetente") if cfg.get("nomeRemetente") is not None else "Vantia CRM"),
                         _smtp(cfg))
    return {"resultado": "O servidor de e-mail da Vantia ainda não foi configurado neste ambiente: o teste ficou só no registro."
            if res == correio.SIMULADO else f"E-mail de teste enviado para {u.email}."}


# Teste de e-mail: no máximo um a cada INTERVALO_TESTE segundos por empresa (o botão não vira ferramenta de
# sondagem nem prende as threads da API). Na memória do processo: é um freio, não uma regra de negócio.
INTERVALO_TESTE = 10.0
_ultimo_teste: dict[int, float] = {}
_trava_teste = threading.Lock()


def _um_teste_por_vez(empresa_id: int) -> None:
    agora_ = time.monotonic()
    with _trava_teste:
        if agora_ - _ultimo_teste.get(empresa_id, -INTERVALO_TESTE) < INTERVALO_TESTE:
            raise NegocioException(429, "Aguarde alguns segundos antes de testar o e-mail de novo.")
        _ultimo_teste[empresa_id] = agora_


# ---------- leitura para quem envia/recebe ----------


def whatsapp_ativo() -> dict | None:
    """WhatsApp ativo e configurado da empresa atual, ou None."""
    c = _do_tipo(CanalTipo.WHATSAPP)
    return whatsapp_de(c) if c is not None and c.ativo else None


def email_ativo() -> dict | None:
    """Configuração do e-mail ativo da empresa atual (modo, SMTP próprio e nome de remetente), ou None."""
    c = _do_tipo(CanalTipo.EMAIL)
    return email_de(c) if c is not None and c.ativo else None


def whatsapp_de(c: Canal | None) -> dict | None:
    return _ler(c)


def email_de(c: Canal | None) -> dict | None:
    return _ler(c)


def _ler(c: Canal | None) -> dict | None:
    if c is None or c.config is None:
        return None
    try:
        return json.loads(seguranca.decifrar(c.config))
    except Exception as e:  # noqa: BLE001
        raise RuntimeError("Configuração do canal ilegível.") from e


def _gravar(c: Canal, cfg: dict) -> None:
    c.config = seguranca.cifrar(json.dumps(cfg, ensure_ascii=False))


def _smtp(cfg: dict) -> correio.Smtp | None:
    """SMTP a usar: o da empresa no modo PROPRIO; None = o da Vantia."""
    if cfg.get("modo") != "PROPRIO":
        return None
    return correio.Smtp(cfg.get("host"), 587 if cfg.get("porta") is None else cfg["porta"], cfg.get("usuario"), cfg.get("senha"),
                        cfg.get("remetente"), cfg.get("tls") is None or cfg["tls"])


def _canal_dto(tipo: CanalTipo, ativo: bool, configurado: bool, webhook_url: str | None, verify_token: str | None, dados: dict) -> dict:
    return {"tipo": tipo, "ativo": ativo, "configurado": configurado, "webhookUrl": webhook_url, "verifyToken": verify_token, "dados": dados}


def _dto(c: Canal) -> dict:
    d: dict = {}
    if c.tipo == CanalTipo.WHATSAPP:
        w = whatsapp_de(c)
        if w is not None:
            # faltaAppSecret: canal salvo antes de o App Secret ser obrigatório. Sem ele o webhook RECUSA as
            # mensagens recebidas (a tela avisa para cadastrar).
            d = {"phoneNumberId": w.get("phoneNumberId"), "numero": w.get("numero"), "tokenFinal": _fim(w.get("token")),
                 "appSecretFinal": _fim(w.get("appSecret")), "faltaAppSecret": _limpo(w.get("appSecret")) is None}
        return _canal_dto(c.tipo, c.ativo, w is not None, f"{config().url_publica.rstrip('/')}/api/publico/whatsapp/{c.chave}",
                          None if w is None else w.get("verifyToken"), d)
    e = email_de(c)
    if e is not None:
        d = {"modo": e.get("modo"), "host": e.get("host"), "porta": e.get("porta"), "usuario": e.get("usuario"),
             "remetente": e.get("remetente"), "tls": e.get("tls"), "nomeRemetente": e.get("nomeRemetente"), "senhaFinal": _fim(e.get("senha"))}
    d["vantiaConfigurado"] = correio.plataforma_configurada()
    return _canal_dto(c.tipo, c.ativo, e is not None, None, None, d)


def _fim(s: str | None) -> str | None:
    if s is None:
        return None
    return "••••" if len(s) < 4 else "••••" + s[-4:]


def _manter(novo: str | None, atual: str | None) -> str | None:
    """Campo de segredo vazio no formulário = manter o que já estava."""
    n = _limpo(novo)
    return n if n is not None else atual


def _limpo(s: str | None) -> str | None:
    return None if s is None or not s.strip() else s.strip()


def _corta_limpo(s: str | None, maximo: int) -> str | None:
    t = _limpo(s)
    return None if t is None else t[:maximo]


# ================================================================ mensagens


@dataclass(frozen=True)
class Recebida:
    """Mensagem de cliente que acabou de chegar (os avisos no celular usam, depois de gravada)."""

    empresa_id: int
    usuario_id: int | None
    de: str
    texto: str
    link: str


def estado() -> dict:
    """Estado dos canais para a tela decidir: enviar pelo Vantia ou abrir o app (wa.me/mailto)."""
    return {"whatsapp": whatsapp_ativo() is not None, "email": email_ativo() is not None}


def canonico(canal: CanalTipo, s: str | None) -> str:
    """Número como guardamos: 55 + DDD + número, com o 9 do celular. E-mail em minúsculas."""
    if canal == CanalTipo.EMAIL:
        return "" if s is None else s.strip().lower()
    d = telefones.para_whatsapp(s)
    if d.startswith("55") and len(d) == 12 and d[4] in "6789":
        d = d[:4] + "9" + d[4:]
    return d


def mensagem_dto(m: Mensagem) -> dict:
    return {"id": m.id, "canal": m.canal, "direcao": m.direcao, "status": m.status, "numero": m.numero,
            "nomeExterno": m.nome_externo, "contato": ref(m.contato), "usuario": ref(m.usuario), "assunto": m.assunto,
            "texto": m.texto, "erro": m.erro, "criadoEm": m.criado_em}


def _dados_do_evento(m: Mensagem) -> dict:
    return {"id": m.id, "canal": m.canal, "direcao": m.direcao, "status": m.status, "numero": m.numero,
            "nome": m.contato.nome if m.contato is not None else m.nome_externo, "contatoId": m.contato_id,
            "organizacaoId": m.organizacao_id, "oportunidadeId": m.oportunidade_id, "usuarioId": m.usuario_id,
            "texto": _corta(m.texto, 300), "criadoEm": m.criado_em}


def _guardar_enviada(m: Mensagem) -> dict:
    db().add(m)
    db().flush()
    publicar("mensagem.enviada", _dados_do_evento(m), responsavel_id=m.usuario_id)
    return mensagem_dto(m)


def enviar(r) -> dict:
    """r: canal, para, contatoId, organizacaoId, oportunidadeId, assunto, texto, modeloMeta."""
    if r is None or r.canal is None:
        raise invalido("Escolha WhatsApp ou e-mail.")
    contato = None if r.contato_id is None else referencias.contato(r.contato_id)
    op = None
    if r.oportunidade_id is not None:
        from vantia.modulos.oportunidade.servico import buscar as buscar_oportunidade

        op = buscar_oportunidade(r.oportunidade_id)
    if r.organizacao_id is not None:
        org = referencias.organizacao(r.organizacao_id)
    else:
        org = contato.organizacao if contato is not None else op.organizacao if op is not None else None
    if contato is None and op is not None:
        contato = op.contato
    texto = "" if r.texto is None else r.texto.strip()
    eu_ = referencias.eu_usuario()

    if r.canal == CanalTipo.WHATSAPP:
        cfg = whatsapp_ativo()
        if cfg is None:
            raise NegocioException(409, "O WhatsApp da empresa não está ligado ao Vantia.")
        if r.para is not None and r.para.strip():
            destino = r.para
        else:
            destino = None if contato is None else contato.celular if contato.celular is not None else contato.telefone
        numero = canonico(CanalTipo.WHATSAPP, destino)
        if len(numero) < 12:
            raise invalido("Telefone inválido para WhatsApp. Use DDD + número.")
        modelo = r.modelo_meta.strip() if r.modelo_meta is not None and r.modelo_meta.strip() else None
        if modelo is None and not texto:
            raise invalido("Escreva a mensagem.")
        if len(texto) > 4000:
            raise invalido("Mensagem muito longa (máximo 4.000 caracteres).")
        env = whatsapp.modelo(cfg, numero, modelo, "pt_BR") if modelo is not None else whatsapp.texto(cfg, numero, texto)
        m = Mensagem(canal=CanalTipo.WHATSAPP, direcao=MensagemDirecao.ENVIADA, numero=numero,
                     texto=texto if modelo is None else f"[modelo {modelo}]" + (f" {texto}" if texto else ""))
        _ligar(m, contato, org, op, eu_)
        if env.erro is not None:
            m.status = MensagemStatus.FALHOU
            m.erro = _corta(env.erro, 300)
        m.id_externo = env.id_externo
        return _guardar_enviada(m)

    cfg = email_ativo()
    if cfg is None:
        raise NegocioException(409, "O e-mail da empresa não está ligado ao Vantia.")
    para = r.para.strip() if r.para is not None and r.para.strip() else None if contato is None else contato.email
    if para is None or not _EMAIL.fullmatch(para):
        raise invalido("E-mail do destinatário inválido.")
    if not texto:
        raise invalido("Escreva a mensagem.")
    assunto = "(sem assunto)" if r.assunto is None or not r.assunto.strip() else r.assunto.strip()
    nome_rem = cfg.get("nomeRemetente") if cfg.get("nomeRemetente") is not None else eu_.nome
    m = Mensagem(canal=CanalTipo.EMAIL, direcao=MensagemDirecao.ENVIADA, numero=canonico(CanalTipo.EMAIL, para), texto=texto)
    m.assunto = _corta(assunto, 200)
    _ligar(m, contato, org, op, eu_)
    try:
        if correio.enviar(correio.Email(para, assunto, texto, eu_.email, nome_rem), _smtp(cfg)) == correio.SIMULADO:
            m.status = MensagemStatus.SIMULADA
            m.erro = "Servidor de e-mail ainda não configurado: a mensagem ficou registrada, mas não saiu."
    except NegocioException as e:
        m.status = MensagemStatus.FALHOU
        m.erro = _corta(e.mensagem, 300)
    return _guardar_enviada(m)


def _ligar(m: Mensagem, c: Contato | None, o, op, u: Usuario) -> None:
    m.contato = c
    m.organizacao = o
    m.oportunidade = op
    m.usuario = u
    if c is not None:
        m.nome_externo = c.nome


def _com_pessoas(consulta):
    return consulta.options(joinedload(Mensagem.contato), joinedload(Mensagem.usuario))


def _do_numero(numero: str) -> list[Mensagem]:
    return list(db().execute(_com_pessoas(select(Mensagem)).where(Mensagem.numero == numero)
                             .order_by(Mensagem.criado_em, Mensagem.id)).scalars())


def _por_id_externo(id_externo: str | None) -> Mensagem | None:
    return db().execute(select(Mensagem).where(Mensagem.id_externo == id_externo)).scalars().first()


def conversas() -> list[dict]:
    por_numero: dict[str, dict] = {}
    nao_lidas: dict[str, int] = {}
    recentes = db().execute(_com_pessoas(select(Mensagem)).order_by(Mensagem.criado_em.desc(), Mensagem.id.desc()).limit(2000)).scalars()
    for m in _visiveis(list(recentes)):
        k = f"{m.canal}:{m.numero}"
        if not m.lida:
            nao_lidas[k] = nao_lidas.get(k, 0) + 1
        if k not in por_numero:
            por_numero[k] = {"canal": m.canal, "numero": m.numero, "contato": ref(m.contato),
                             "nome": m.contato.nome if m.contato is not None else m.nome_externo,
                             "ultimoTexto": _corta(m.texto, 120), "ultimaDirecao": m.direcao, "quando": m.criado_em,
                             "naoLidas": 0, "responsavel": ref(m.usuario)}
    return [{**c, "naoLidas": nao_lidas.get(k, 0)} for k, c in list(por_numero.items())[:200]]


def conversa(canal: CanalTipo, numero_informado: str) -> dict:
    """Abre a conversa (e marca como lidas as recebidas)."""
    numero = canonico(canal, numero_informado)
    todas = [m for m in _visiveis(_do_numero(numero)) if m.canal == canal]
    for m in todas:
        if not m.lida:
            m.lida = True
    com_contato = [m.contato for m in todas if m.contato is not None]
    c = com_contato[-1] if com_contato else _achar_contato(canal, numero)
    if c is not None:
        nome = c.nome
    else:
        nomes = [m.nome_externo for m in todas if m.nome_externo is not None]
        nome = nomes[-1] if nomes else None
    # Texto livre no WhatsApp só até 24 h depois da última mensagem recebida do cliente.
    ultima_recebida = max((m.criado_em for m in todas if m.direcao == MensagemDirecao.RECEBIDA), default=None)
    livre = canal == CanalTipo.EMAIL or (ultima_recebida is not None and ultima_recebida > agora() - dt.timedelta(hours=24))
    return {"canal": canal, "numero": numero, "contato": ref(c), "nome": nome,
            "organizacao": c.organizacao.nome if c is not None and c.organizacao is not None else None,
            "mensagens": [mensagem_dto(m) for m in todas], "podeTextoLivre": livre}


def vincular(canal: CanalTipo, numero_informado: str | None, contato_id: int | None) -> None:
    """Liga as mensagens de um número desconhecido a um contato cadastrado."""
    numero = canonico(canal, numero_informado)
    c = referencias.contato(contato_id)
    if c is None:
        raise invalido("Contato não encontrado.")
    for m in _visiveis(_do_numero(numero)):
        if m.canal != canal:
            continue
        m.contato = c
        if m.organizacao_id is None:
            m.organizacao = c.organizacao


def nao_lidas_minhas() -> list[dict]:
    """Recebidas e ainda não abertas que são minhas (ou sem dono, para a gestão). O sino usa."""
    meu_id = eu().id
    gestao = ve_tudo()
    lista = db().execute(_com_pessoas(select(Mensagem)).where(Mensagem.lida.is_(False)).order_by(Mensagem.criado_em.desc())).scalars()
    return [mensagem_dto(m) for m in _visiveis(list(lista)) if (gestao if m.usuario_id is None else m.usuario_id == meu_id)]


def contar_do_contato(contato_id: int) -> int:
    return db().execute(select(func.count()).select_from(Mensagem).where(Mensagem.contato_id == contato_id)).scalar_one()


def _visiveis(lista: list[Mensagem]) -> list[Mensagem]:
    e = Escopo.visivel()
    if e.todos:
        return lista
    return [m for m in lista if m.usuario_id is None or e.inclui(m.usuario_id)]


# ---------- webhook (já na empresa do canal, sem usuário logado) ----------

_STATUS_DA_META = {"delivered": MensagemStatus.ENTREGUE, "read": MensagemStatus.LIDA, "failed": MensagemStatus.FALHOU}


def receber(ev: whatsapp.Evento, empresa_id: int) -> list[Recebida]:
    """Grava o que a Meta mandou. Devolve as mensagens novas, para avisar no celular depois de confirmar a gravação."""
    novas: list[Recebida] = []
    for r in ev.mensagens:
        if r.id is not None and _por_id_externo(r.id) is not None:
            continue  # a Meta reenvia: não duplicar
        numero = canonico(CanalTipo.WHATSAPP, r.de)
        m = Mensagem(canal=CanalTipo.WHATSAPP, direcao=MensagemDirecao.RECEBIDA, numero=numero,
                     texto=_corta(r.texto, 4000) if r.texto else "[mensagem]")
        m.id_externo = r.id
        m.nome_externo = _corta(r.nome, 120)
        c = _achar_contato(CanalTipo.WHATSAPP, numero)
        m.contato = c
        if c is not None:
            m.organizacao = c.organizacao
        # Dono da conversa: quem mandou a última mensagem para o número; senão o responsável do contato/cliente.
        ultima = db().execute(select(Mensagem).where(Mensagem.numero == numero, Mensagem.direcao == MensagemDirecao.ENVIADA)
                              .order_by(Mensagem.criado_em.desc()).limit(1)).scalars().first()
        dono = ultima.usuario if ultima is not None else None
        if dono is None and c is not None:
            dono = c.responsavel if c.responsavel is not None else c.organizacao.responsavel if c.organizacao is not None else None
        m.usuario = dono
        db().add(m)
        db().flush()
        publicar("mensagem.recebida", _dados_do_evento(m), responsavel_id=None if dono is None else dono.id)
        novas.append(Recebida(empresa_id, None if dono is None else dono.id,
                              c.nome if c is not None else r.nome if r.nome is not None else f"+{numero}",
                              m.texto, f"#/conversas/WHATSAPP/{numero}"))
    for s in ev.status:
        m = _por_id_externo(s.id)
        novo = _STATUS_DA_META.get(s.status)
        if m is None or novo is None:
            continue
        # Não volta atrás (a Meta pode mandar "entregue" depois de "lida").
        if (m.status == MensagemStatus.ENVIADA or novo == MensagemStatus.FALHOU
                or (m.status == MensagemStatus.ENTREGUE and novo == MensagemStatus.LIDA)):
            m.status = novo
            if novo == MensagemStatus.FALHOU:
                m.erro = _corta(s.erro, 300)
    return novas


def _achar_contato(canal: CanalTipo, numero: str) -> Contato | None:
    com_org = select(Contato).options(joinedload(Contato.organizacao)).order_by(Contato.id)
    if canal == CanalTipo.EMAIL:
        return db().execute(com_org.where(func.lower(Contato.email) == numero)).scalars().first()
    f = telefones.final8(numero)
    if len(f) < 8:
        return None
    # Pré-filtro por telefone no banco; o número exato é conferido aqui.
    for c in db().execute(com_org.where(Contato.busca_telefones.like(f"%{f}%"))).scalars():
        if telefones.mesmo(c.celular, numero) or telefones.mesmo(c.telefone, numero):
            return c
    return None


def _corta(s: str | None, maximo: int) -> str | None:
    return None if s is None else s[:maximo]
