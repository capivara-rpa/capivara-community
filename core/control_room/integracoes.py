"""Integrações da Lagoa: avisos, chaves de API e gatilhos por evento.

**Avisos** (e-mail, Teams, Slack ou webhook) saem quando um job falha, passa do SLA,
termina ou pede aprovação. O canal ``webhook`` é a ponte com o Capivara Cloud (ou
qualquer sistema): recebe um JSON com o evento e o job, assinado com HMAC-SHA256 no
cabeçalho ``X-Capivara-Assinatura`` quando o aviso tem segredo.

**Chaves de API** deixam outro sistema disparar e acompanhar jobs sem sessão de usuário
(``Authorization: Bearer <chave>``), com permissões limitadas.

**Gatilhos por evento** criam jobs sozinhos, com os dados do evento em ``entrada``:

- ``webhook``: ``POST /api/orq/webhooks/<token>`` com um JSON qualquer;
- ``pasta``: arquivo novo numa pasta (vista pelo servidor da Lagoa);
- ``email``: mensagem nova numa caixa IMAP (anexos salvos numa pasta).

Tudo usa só a biblioteca padrão.
"""

from __future__ import annotations

import email
import fnmatch
import hashlib
import hmac
import imaplib
import json
import secrets
import smtplib
import ssl
import threading
import urllib.request
from datetime import datetime
from email.header import decode_header, make_header
from email.message import EmailMessage
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from loguru import logger

from core.control_room.banco import (
    JOB_CONCLUIDO,
    JOB_EM_EXECUCAO,
    JOB_FALHOU,
    agora_iso,
    conectar,
)
from settings.parametros import (
    LIMITE_JOB_SEGUNDOS,
    PASTA_DATA,
    SMTP_ORIGEM,
    SMTP_PORTA,
    SMTP_SENHA,
    SMTP_SERVIDOR,
    SMTP_USUARIO,
)

CANAIS = ("email", "teams", "slack", "webhook")
EVENTOS = {
    "job_falhou": "Job falhou",
    "job_sla": "Job passou do SLA",
    "job_concluido": "Job concluído",
    "aprovacao_pendente": "Aprovação pendente",
}
PERMISSOES_TOKEN = ("jobs.disparar", "jobs.ver")
TIPOS_GATILHO = ("webhook", "pasta", "email")
PASTA_GATILHOS = Path(PASTA_DATA) / "gatilhos"
_TIMEOUT = 10


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _linhas(sql: str, parametros: tuple = ()) -> list[dict[str, Any]]:
    with conectar() as conexao:
        return [dict(linha) for linha in conexao.execute(sql, parametros).fetchall()]


def _linha(sql: str, parametros: tuple = ()) -> dict[str, Any] | None:
    linhas = _linhas(sql, parametros)
    return linhas[0] if linhas else None


def _validar_url(url: str) -> str:
    url = str(url or "").strip()
    partes = urlparse(url)
    if partes.scheme not in ("http", "https") or not partes.netloc:
        raise ValueError("Informe uma URL http(s) válida.")
    return url


# ----------------------------------------------------------------------
# Avisos
# ----------------------------------------------------------------------
def _aviso_publico(aviso: dict[str, Any] | None) -> dict[str, Any] | None:
    if aviso is None:
        return None
    publico = dict(aviso)
    publico["eventos"] = [e for e in str(aviso.get("eventos") or "").split(",") if e]
    publico["tem_segredo"] = bool(aviso.get("segredo"))
    publico.pop("segredo", None)
    publico["ativo"] = bool(aviso.get("ativo"))
    return publico


def criar_aviso(
    nome: str,
    canal: str,
    destino: str,
    eventos: list[str] | str,
    processo_id: int | None = None,
    segredo: str | None = None,
) -> dict[str, Any]:
    """Cadastra um aviso. ``destino``: e-mails (vírgula) ou a URL do webhook."""
    nome = str(nome or "").strip()
    if not nome:
        raise ValueError("Dê um nome ao aviso.")
    if canal not in CANAIS:
        raise ValueError(f"Canal inválido. Use: {', '.join(CANAIS)}.")
    if isinstance(eventos, str):
        eventos = [e.strip() for e in eventos.split(",")]
    eventos = [e for e in eventos if e]
    if not eventos or any(e not in EVENTOS for e in eventos):
        raise ValueError(f"Eventos válidos: {', '.join(EVENTOS)}.")
    if canal == "email":
        enderecos = [e.strip() for e in str(destino or "").replace(";", ",").split(",")]
        enderecos = [e for e in enderecos if e]
        if not enderecos or any("@" not in e for e in enderecos):
            raise ValueError("Informe e-mails válidos, separados por vírgula.")
        destino = ", ".join(enderecos)
    else:
        destino = _validar_url(destino)
    with conectar() as conexao:
        cursor = conexao.execute(
            """
            INSERT INTO avisos (nome, canal, destino, eventos, processo_id, segredo, criado_em)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (nome, canal, destino, ",".join(eventos), processo_id, segredo or None, agora_iso()),
        )
        aviso_id = int(cursor.lastrowid or 0)
    return obter_aviso(aviso_id) or {}


def obter_aviso(aviso_id: int) -> dict[str, Any] | None:
    return _aviso_publico(_linha("SELECT * FROM avisos WHERE id = ?", (aviso_id,)))


def listar_avisos() -> list[dict[str, Any]]:
    return [_aviso_publico(a) for a in _linhas("SELECT * FROM avisos ORDER BY id")]


def apagar_aviso(aviso_id: int) -> bool:
    with conectar() as conexao:
        return conexao.execute("DELETE FROM avisos WHERE id = ?", (aviso_id,)).rowcount > 0


def definir_aviso_ativo(aviso_id: int, ativo: bool) -> dict[str, Any] | None:
    with conectar() as conexao:
        conexao.execute("UPDATE avisos SET ativo = ? WHERE id = ?", (int(ativo), aviso_id))
    return obter_aviso(aviso_id)


def _texto_do_evento(evento: str, dados: dict[str, Any]) -> tuple[str, str]:
    job = dados.get("job") or {}
    processo = job.get("processo_nome") or dados.get("processo_nome") or "processo"
    if evento == "aprovacao_pendente":
        aprovacao = dados.get("aprovacao") or {}
        return (
            f"Aprovação pendente: {aprovacao.get('titulo', '')}",
            f"O robô {processo} aguarda uma decisão: {aprovacao.get('titulo', '')}.\n"
            f"{aprovacao.get('detalhe') or ''}\nDecida na aba Aprovações da Lagoa.",
        )
    titulos = {
        "job_falhou": f"Job #{job.get('id')} falhou · {processo}",
        "job_sla": f"Job #{job.get('id')} passou do SLA · {processo}",
        "job_concluido": f"Job #{job.get('id')} concluído · {processo}",
    }
    linhas = [
        f"Processo: {processo}",
        f"Máquina: {job.get('maquina_nome') or '-'}",
        f"Status: {job.get('status')}",
    ]
    if job.get("mensagem"):
        linhas.append(f"Mensagem: {job['mensagem']}")
    if evento == "job_sla":
        linhas.append(f"Limite do SLA: {LIMITE_JOB_SEGUNDOS} s")
    return titulos.get(evento, evento), "\n".join(linhas)


def _post_json(url: str, corpo: dict[str, Any], cabecalhos: dict[str, str] | None = None) -> None:
    dados = json.dumps(corpo, ensure_ascii=False, default=str).encode("utf-8")
    pedido = urllib.request.Request(
        url,
        data=dados,
        method="POST",
        headers={"Content-Type": "application/json", **(cabecalhos or {})},
    )
    with urllib.request.urlopen(pedido, timeout=_TIMEOUT) as resposta:  # noqa: S310 - URL validada
        resposta.read()


def _enviar_email(destinos: str, titulo: str, texto: str) -> None:
    if not SMTP_SERVIDOR:
        raise ValueError("Configure SMTP_SERVIDOR no .env da Lagoa para avisos por e-mail.")
    mensagem = EmailMessage()
    mensagem["From"] = SMTP_ORIGEM or SMTP_USUARIO
    mensagem["To"] = destinos
    mensagem["Subject"] = f"[Lagoa] {titulo}"
    mensagem.set_content(texto)
    contexto = ssl.create_default_context()
    if SMTP_PORTA == 465:
        with smtplib.SMTP_SSL(SMTP_SERVIDOR, SMTP_PORTA, context=contexto, timeout=20) as smtp:
            if SMTP_USUARIO:
                smtp.login(SMTP_USUARIO, SMTP_SENHA)
            smtp.send_message(mensagem)
    else:
        with smtplib.SMTP(SMTP_SERVIDOR, SMTP_PORTA, timeout=20) as smtp:
            smtp.starttls(context=contexto)
            if SMTP_USUARIO:
                smtp.login(SMTP_USUARIO, SMTP_SENHA)
            smtp.send_message(mensagem)


def enviar_aviso(aviso: dict[str, Any], evento: str, dados: dict[str, Any]) -> None:
    """Entrega um aviso (levanta erro se o canal recusar)."""
    titulo, texto = _texto_do_evento(evento, dados)
    canal, destino = aviso["canal"], aviso["destino"]
    if canal == "email":
        _enviar_email(destino, titulo, texto)
    elif canal == "teams":
        _post_json(destino, {"text": f"**{titulo}**\n\n{texto}".replace("\n", "  \n")})
    elif canal == "slack":
        _post_json(destino, {"text": f"*{titulo}*\n{texto}"})
    else:
        corpo = {"evento": evento, "titulo": titulo, "quando": agora_iso(), **dados}
        bruto = json.dumps(corpo, ensure_ascii=False, default=str).encode("utf-8")
        cabecalhos = {}
        if aviso.get("segredo"):
            assinatura = hmac.new(str(aviso["segredo"]).encode(), bruto, "sha256").hexdigest()
            cabecalhos["X-Capivara-Assinatura"] = f"sha256={assinatura}"
        _post_json(destino, corpo, cabecalhos)


def _registrar_envio(aviso_id: int, erro: str | None) -> None:
    with conectar() as conexao:
        conexao.execute(
            """
            UPDATE avisos SET ultimo_envio = ?, ultimo_erro = ?,
                              envios = envios + (CASE WHEN ? IS NULL THEN 1 ELSE 0 END)
             WHERE id = ?
            """,
            (agora_iso(), erro, erro, aviso_id),
        )


def _entregar(aviso: dict[str, Any], evento: str, dados: dict[str, Any]) -> None:
    try:
        enviar_aviso(aviso, evento, dados)
        _registrar_envio(aviso["id"], None)
    except Exception as erro:  # noqa: BLE001 - o erro fica visível no aviso
        logger.warning(f"[avisos] '{aviso['nome']}' falhou: {erro}")
        _registrar_envio(aviso["id"], str(erro)[:300])


# Testes trocam por uma função síncrona para não depender de threads.
def _em_segundo_plano(funcao, *args) -> None:
    threading.Thread(target=funcao, args=args, daemon=True).start()


def disparar_evento(evento: str, dados: dict[str, Any]) -> int:
    """Envia o evento a todos os avisos ativos inscritos nele. Devolve quantos."""
    processo_id = (dados.get("job") or {}).get("processo_id")
    alvos = [
        aviso
        for aviso in _linhas("SELECT * FROM avisos WHERE ativo = 1")
        if evento in str(aviso["eventos"]).split(",")
        and (aviso["processo_id"] is None or aviso["processo_id"] == processo_id)
    ]
    for aviso in alvos:
        _em_segundo_plano(_entregar, aviso, evento, dados)
    return len(alvos)


def testar_aviso(aviso_id: int) -> dict[str, Any]:
    """Envia uma mensagem de teste agora (síncrono) e devolve o resultado."""
    aviso = _linha("SELECT * FROM avisos WHERE id = ?", (aviso_id,))
    if aviso is None:
        raise KeyError(aviso_id)
    job = {"id": 0, "processo_nome": "Teste de aviso", "status": "falhou",
           "mensagem": "Mensagem de teste enviada pela Lagoa.", "maquina_nome": "-"}
    try:
        enviar_aviso(aviso, "job_falhou", {"job": job, "teste": True})
    except Exception as erro:  # noqa: BLE001
        _registrar_envio(aviso_id, str(erro)[:300])
        return {"ok": False, "erro": str(erro)}
    _registrar_envio(aviso_id, None)
    return {"ok": True}


def notificar_job(job: dict[str, Any]) -> None:
    """Chamado ao concluir um job: dispara ``job_falhou`` ou ``job_concluido``."""
    if job.get("status") == JOB_FALHOU:
        disparar_evento("job_falhou", {"job": job})
    elif job.get("status") == JOB_CONCLUIDO:
        disparar_evento("job_concluido", {"job": job})


def verificar_sla() -> int:
    """Avisa (uma vez por job) os jobs em execução que passaram do limite do SLA."""
    if not LIMITE_JOB_SEGUNDOS:
        return 0
    from core.control_room import servico

    avisados = 0
    for job in _linhas("SELECT id FROM jobs WHERE status = ? AND sla_avisado = 0", (JOB_EM_EXECUCAO,)):
        completo = servico.obter_job(job["id"]) or {}
        duracao = servico.duracao_segundos(completo) or 0
        if duracao < LIMITE_JOB_SEGUNDOS:
            continue
        with conectar() as conexao:
            marcado = conexao.execute(
                "UPDATE jobs SET sla_avisado = 1 WHERE id = ? AND sla_avisado = 0", (job["id"],)
            ).rowcount
        if marcado:
            disparar_evento("job_sla", {"job": completo, "duracao_segundos": round(duracao)})
            avisados += 1
    return avisados


# ----------------------------------------------------------------------
# Chaves de API
# ----------------------------------------------------------------------
def criar_token_api(
    nome: str, permissoes: list[str] | None = None, criado_por: str | None = None
) -> dict[str, Any]:
    """Cria uma chave de API. O valor só aparece aqui, uma vez (o banco guarda o hash)."""
    nome = str(nome or "").strip()
    if not nome:
        raise ValueError("Dê um nome à chave (ex.: Capivara Cloud).")
    permissoes = list(permissoes or PERMISSOES_TOKEN)
    if any(p not in PERMISSOES_TOKEN for p in permissoes):
        raise ValueError(f"Permissões possíveis: {', '.join(PERMISSOES_TOKEN)}.")
    token = "capi_" + secrets.token_urlsafe(32)
    with conectar() as conexao:
        cursor = conexao.execute(
            """
            INSERT INTO tokens_api (nome, token_hash, permissoes, criado_em, criado_por)
            VALUES (?, ?, ?, ?, ?)
            """,
            (nome, _hash(token), ",".join(permissoes), agora_iso(), criado_por),
        )
        token_id = int(cursor.lastrowid or 0)
    return {**(obter_token_api(token_id) or {}), "token": token}


def _token_publico(linha: dict[str, Any] | None) -> dict[str, Any] | None:
    if linha is None:
        return None
    publico = {k: v for k, v in linha.items() if k != "token_hash"}
    publico["permissoes"] = [p for p in str(linha.get("permissoes") or "").split(",") if p]
    publico["ativo"] = bool(linha.get("ativo"))
    return publico


def obter_token_api(token_id: int) -> dict[str, Any] | None:
    return _token_publico(_linha("SELECT * FROM tokens_api WHERE id = ?", (token_id,)))


def listar_tokens_api() -> list[dict[str, Any]]:
    return [_token_publico(t) for t in _linhas("SELECT * FROM tokens_api ORDER BY id")]


def revogar_token_api(token_id: int) -> bool:
    with conectar() as conexao:
        return conexao.execute("DELETE FROM tokens_api WHERE id = ?", (token_id,)).rowcount > 0


def validar_token_api(token: str | None) -> dict[str, Any] | None:
    if not token or not token.startswith("capi_"):
        return None
    linha = _linha("SELECT * FROM tokens_api WHERE token_hash = ? AND ativo = 1", (_hash(token),))
    if linha is None:
        return None
    with conectar() as conexao:
        conexao.execute("UPDATE tokens_api SET ultimo_uso = ? WHERE id = ?", (agora_iso(), linha["id"]))
    return _token_publico(linha)


# ----------------------------------------------------------------------
# Gatilhos por evento
# ----------------------------------------------------------------------
def _gatilho_publico(linha: dict[str, Any] | None) -> dict[str, Any] | None:
    if linha is None:
        return None
    publico = {k: v for k, v in linha.items() if k != "token_hash"}
    publico["config"] = json.loads(linha.get("config") or "{}")
    publico["ativo"] = bool(linha.get("ativo"))
    if publico["config"].get("senha"):
        publico["config"]["senha"] = "••••••"
    return publico


def obter_gatilho(gatilho_id: int) -> dict[str, Any] | None:
    return _gatilho_publico(_linha("SELECT * FROM gatilhos_evento WHERE id = ?", (gatilho_id,)))


def listar_gatilhos() -> list[dict[str, Any]]:
    linhas = _linhas(
        """
        SELECT g.*, p.nome AS processo_nome FROM gatilhos_evento g
          LEFT JOIN processos p ON p.id = g.processo_id ORDER BY g.id
        """
    )
    return [_gatilho_publico(g) for g in linhas]


def _marcar_vistos(gatilho_id: int, chaves: list[str]) -> None:
    with conectar() as conexao:
        conexao.executemany(
            "INSERT OR IGNORE INTO gatilhos_vistos (gatilho_id, chave, criado_em) VALUES (?, ?, ?)",
            [(gatilho_id, chave, agora_iso()) for chave in chaves],
        )


def _ja_visto(gatilho_id: int, chave: str) -> bool:
    return (
        _linha(
            "SELECT 1 AS ok FROM gatilhos_vistos WHERE gatilho_id = ? AND chave = ?",
            (gatilho_id, chave),
        )
        is not None
    )


def _arquivos_da_pasta(config: dict[str, Any]) -> list[Path]:
    pasta = Path(str(config.get("pasta") or "")).expanduser()
    if not pasta.is_dir():
        raise ValueError(f"Pasta não encontrada no servidor da Lagoa: {pasta}")
    padrao = str(config.get("padrao") or "*")
    return sorted(
        arquivo
        for arquivo in pasta.iterdir()
        if arquivo.is_file()
        and not arquivo.name.startswith(".")
        and fnmatch.fnmatch(arquivo.name.lower(), padrao.lower())
    )


def _chave_arquivo(arquivo: Path) -> str:
    info = arquivo.stat()
    return f"{arquivo.name}|{info.st_size}|{int(info.st_mtime)}"


def criar_gatilho(
    nome: str,
    tipo: str,
    processo_id: int,
    config: dict[str, Any] | None = None,
    maquina_id: int | None = None,
    requisito_tag: str | None = None,
) -> dict[str, Any]:
    """Cria um gatilho. Para ``webhook``, devolve uma única vez o ``token`` da URL."""
    nome = str(nome or "").strip()
    if not nome:
        raise ValueError("Dê um nome ao gatilho.")
    if tipo not in TIPOS_GATILHO:
        raise ValueError(f"Tipo inválido. Use: {', '.join(TIPOS_GATILHO)}.")
    if not isinstance(processo_id, int):
        raise ValueError("Escolha a automação que o gatilho dispara.")
    config = dict(config or {})
    token = None
    token_hash = None
    if tipo == "webhook":
        token = secrets.token_urlsafe(24)
        token_hash = _hash(token)
    elif tipo == "pasta":
        if not config.get("pasta"):
            raise ValueError("Informe a pasta a vigiar.")
        _arquivos_da_pasta(config)  # valida que existe
    elif tipo == "email":
        for campo in ("servidor", "usuario", "senha"):
            if not config.get(campo):
                raise ValueError(f"Informe '{campo}' da caixa de e-mail (IMAP).")
    with conectar() as conexao:
        cursor = conexao.execute(
            """
            INSERT INTO gatilhos_evento
                (nome, tipo, processo_id, maquina_id, requisito_tag, config, token_hash, criado_em)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                nome,
                tipo,
                processo_id,
                maquina_id,
                (requisito_tag or "").strip() or None,
                json.dumps(config, ensure_ascii=False),
                token_hash,
                agora_iso(),
            ),
        )
        gatilho_id = int(cursor.lastrowid or 0)
    # Ponto de partida: o que já existe não dispara (salvo pedido explícito).
    if tipo == "pasta" and not config.get("processar_existentes"):
        _marcar_vistos(gatilho_id, [_chave_arquivo(a) for a in _arquivos_da_pasta(config)])
    publico = obter_gatilho(gatilho_id) or {}
    if token:
        publico["token"] = token
    return publico


def apagar_gatilho(gatilho_id: int) -> bool:
    with conectar() as conexao:
        conexao.execute("DELETE FROM gatilhos_vistos WHERE gatilho_id = ?", (gatilho_id,))
        return conexao.execute("DELETE FROM gatilhos_evento WHERE id = ?", (gatilho_id,)).rowcount > 0


def definir_gatilho_ativo(gatilho_id: int, ativo: bool) -> dict[str, Any] | None:
    with conectar() as conexao:
        conexao.execute("UPDATE gatilhos_evento SET ativo = ? WHERE id = ?", (int(ativo), gatilho_id))
    return obter_gatilho(gatilho_id)


def _disparar(gatilho: dict[str, Any], entrada: dict[str, Any], origem: str) -> dict[str, Any]:
    from core.control_room import servico

    job = servico.criar_job(
        gatilho["processo_id"],
        gatilho.get("maquina_id"),
        requisito_tag=gatilho.get("requisito_tag"),
        mensagem=f"Gatilho '{gatilho['nome']}'",
        entrada=entrada,
        origem=origem,
    )
    with conectar() as conexao:
        conexao.execute(
            "UPDATE gatilhos_evento SET disparos = disparos + 1 WHERE id = ?", (gatilho["id"],)
        )
    return job


def disparar_webhook(token: str, corpo: Any) -> dict[str, Any] | None:
    """Recebe o POST do webhook e cria o job (``None`` = token inválido ou pausado)."""
    gatilho = _linha(
        "SELECT * FROM gatilhos_evento WHERE tipo = 'webhook' AND token_hash = ? AND ativo = 1",
        (_hash(str(token or "")),),
    )
    if gatilho is None:
        return None
    entrada = corpo if isinstance(corpo, dict) else {"dados": corpo}
    return _disparar(gatilho, entrada, origem=f"webhook:{gatilho['id']}")


def _verificar_pasta(gatilho: dict[str, Any], config: dict[str, Any]) -> int:
    disparos = 0
    for arquivo in _arquivos_da_pasta(config):
        chave = _chave_arquivo(arquivo)
        if _ja_visto(gatilho["id"], chave):
            continue
        _marcar_vistos(gatilho["id"], [chave])
        _disparar(
            gatilho,
            {"arquivo": str(arquivo.resolve()), "nome": arquivo.name,
             "tamanho": arquivo.stat().st_size},
            origem=f"pasta:{gatilho['id']}",
        )
        disparos += 1
    return disparos


def _decodificar(valor: str | None) -> str:
    if not valor:
        return ""
    try:
        return str(make_header(decode_header(valor)))
    except Exception:  # noqa: BLE001
        return str(valor)


def _conectar_imap(config: dict[str, Any]) -> imaplib.IMAP4:
    porta = int(config.get("porta") or 993)
    if porta == 993 or config.get("ssl", True):
        imap: imaplib.IMAP4 = imaplib.IMAP4_SSL(str(config["servidor"]), porta, timeout=30)
    else:
        imap = imaplib.IMAP4(str(config["servidor"]), porta, timeout=30)
    imap.login(str(config["usuario"]), str(config["senha"]))
    imap.select(str(config.get("pasta_email") or "INBOX"), readonly=True)
    return imap


def _verificar_email(gatilho: dict[str, Any], config: dict[str, Any]) -> int:
    imap = _conectar_imap(config)
    try:
        status, dados = imap.uid("search", None, "ALL")
        if status != "OK":
            raise ValueError("Não foi possível listar as mensagens da caixa.")
        uids = [int(u) for u in (dados[0] or b"").split()]
        marcador = _linha(
            "SELECT chave FROM gatilhos_vistos WHERE gatilho_id = ? AND chave LIKE 'uid_max:%'",
            (gatilho["id"],),
        )
        if marcador is None:  # primeira vez: só marca o ponto de partida
            _marcar_vistos(gatilho["id"], [f"uid_max:{max(uids, default=0)}"])
            return 0
        ultimo = int(marcador["chave"].split(":", 1)[1])
        filtro = str(config.get("filtro_assunto") or "").lower().strip()
        destino_anexos = PASTA_GATILHOS / str(gatilho["id"])
        disparos = 0
        for uid in [u for u in uids if u > ultimo]:
            status, partes = imap.uid("fetch", str(uid), "(RFC822)")
            if status != "OK" or not partes or not isinstance(partes[0], tuple):
                continue
            mensagem = email.message_from_bytes(partes[0][1])
            assunto = _decodificar(mensagem.get("Subject"))
            if filtro and filtro not in assunto.lower():
                continue
            anexos = []
            corpo = ""
            for parte in mensagem.walk():
                nome = parte.get_filename()
                if nome:
                    pasta = destino_anexos / str(uid)
                    pasta.mkdir(parents=True, exist_ok=True)
                    caminho = pasta / Path(_decodificar(nome)).name
                    caminho.write_bytes(parte.get_payload(decode=True) or b"")
                    anexos.append(str(caminho))
                elif parte.get_content_type() == "text/plain" and not corpo:
                    bruto = parte.get_payload(decode=True) or b""
                    corpo = bruto.decode(parte.get_content_charset() or "utf-8", "replace")
            _disparar(
                gatilho,
                {
                    "assunto": assunto,
                    "remetente": _decodificar(mensagem.get("From")),
                    "data": mensagem.get("Date"),
                    "corpo": corpo[:5000],
                    "anexos": anexos,
                },
                origem=f"email:{gatilho['id']}",
            )
            disparos += 1
        if uids and max(uids) > ultimo:
            with conectar() as conexao:
                conexao.execute(
                    "UPDATE gatilhos_vistos SET chave = ? WHERE gatilho_id = ? AND chave = ?",
                    (f"uid_max:{max(uids)}", gatilho["id"], marcador["chave"]),
                )
        return disparos
    finally:
        try:
            imap.logout()
        except Exception:  # noqa: BLE001
            pass


def verificar_gatilhos_evento(forcar: int | None = None) -> dict[str, int]:
    """Vigia pastas e caixas de e-mail (intervalo por gatilho, padrão 60 s)."""
    contadores = {"verificados": 0, "disparos": 0, "erros": 0}
    agora = datetime.now()
    for gatilho in _linhas(
        "SELECT * FROM gatilhos_evento WHERE ativo = 1 AND tipo IN ('pasta', 'email')"
    ):
        if forcar is not None and gatilho["id"] != forcar:
            continue
        config = json.loads(gatilho.get("config") or "{}")
        intervalo = max(15, int(config.get("intervalo_segundos") or 60))
        ultima = gatilho.get("ultima_verificacao")
        if forcar is None and ultima:
            if (agora - datetime.fromisoformat(ultima)).total_seconds() < intervalo:
                continue
        contadores["verificados"] += 1
        erro = None
        try:
            if gatilho["tipo"] == "pasta":
                contadores["disparos"] += _verificar_pasta(gatilho, config)
            else:
                contadores["disparos"] += _verificar_email(gatilho, config)
        except Exception as exc:  # noqa: BLE001 - erro aparece na tela
            erro = str(exc)[:300]
            contadores["erros"] += 1
            logger.warning(f"[gatilhos] '{gatilho['nome']}': {erro}")
        with conectar() as conexao:
            conexao.execute(
                "UPDATE gatilhos_evento SET ultima_verificacao = ?, ultimo_erro = ? WHERE id = ?",
                (agora_iso(), erro, gatilho["id"]),
            )
    return contadores


def resumo_integracoes() -> dict[str, Any]:
    """Payload da aba Integrações."""
    return {
        "avisos": listar_avisos(),
        "tokens_api": listar_tokens_api(),
        "gatilhos_evento": listar_gatilhos(),
        "eventos": EVENTOS,
        "canais": list(CANAIS),
        "tipos_gatilho": list(TIPOS_GATILHO),
        "smtp_configurado": bool(SMTP_SERVIDOR),
    }
