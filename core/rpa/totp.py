"""Códigos de verificação em duas etapas (TOTP, RFC 6238) — o "código do app autenticador".

Muitos portais (bancos, prefeituras, ERPs na nuvem) pedem um código de 6 dígitos que
muda a cada 30 segundos. Com o **segredo** que o site mostra ao configurar o 2FA (o
texto por trás do QR Code, em base32, ou o link ``otpauth://``), o robô gera o mesmo
código que o Google Authenticator geraria — sem celular.

Exemplo::

    from core.rpa import gerar_codigo_totp

    codigo = gerar_codigo_totp(os.environ["PORTAL_SEGREDO_2FA"])
    preencher_campo("#codigo", codigo)

Na Lagoa, prefira guardar o segredo como credencial do tipo **TOTP**: o robô chama
``agente.totp("portal_2fa")`` e recebe só o código — o segredo não sai do servidor.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import struct
import time
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

from loguru import logger

_ALGORITMOS = {"SHA1": hashlib.sha1, "SHA256": hashlib.sha256, "SHA512": hashlib.sha512}


def ler_segredo_totp(segredo: str) -> dict[str, Any]:
    """Interpreta o segredo (base32 ou ``otpauth://totp/...``) e devolve a configuração.

    Devolve ``{"chave": bytes, "digitos": 6, "intervalo": 30, "algoritmo": "SHA1"}``.
    Levanta ``ValueError`` se o segredo não for válido.
    """
    texto = str(segredo or "").strip()
    config: dict[str, Any] = {"digitos": 6, "intervalo": 30, "algoritmo": "SHA1"}
    if texto.lower().startswith("otpauth://"):
        endereco = urlparse(texto)
        if endereco.netloc.lower() != "totp":
            raise ValueError("Só códigos por tempo (otpauth://totp/...) são aceitos.")
        parametros = {chave.lower(): valores[0] for chave, valores in parse_qs(endereco.query).items()}
        texto = unquote(parametros.get("secret", ""))
        config["digitos"] = int(parametros.get("digits", 6))
        config["intervalo"] = int(parametros.get("period", 30))
        config["algoritmo"] = parametros.get("algorithm", "SHA1").upper()
    limpo = texto.replace(" ", "").replace("-", "").upper()
    if not limpo:
        raise ValueError("Segredo TOTP vazio.")
    try:
        chave = base64.b32decode(limpo + "=" * (-len(limpo) % 8))
    except (binascii.Error, ValueError) as erro:
        raise ValueError("Segredo TOTP inválido: use o texto base32 mostrado pelo site.") from erro
    if config["algoritmo"] not in _ALGORITMOS:
        raise ValueError(f"Algoritmo TOTP não suportado: {config['algoritmo']}.")
    if config["digitos"] not in (6, 7, 8) or not 10 <= config["intervalo"] <= 300:
        raise ValueError("Configuração TOTP fora do padrão (dígitos 6–8, período 10–300 s).")
    config["chave"] = chave
    return config


def gerar_codigo_totp(segredo: str, momento: float | None = None) -> str:
    """Gera o código TOTP atual (ou do ``momento``, em segundos Unix) para o segredo."""
    config = ler_segredo_totp(segredo)
    instante = time.time() if momento is None else momento
    contador = int(instante // config["intervalo"])
    resumo = hmac.new(
        config["chave"], struct.pack(">Q", contador), _ALGORITMOS[config["algoritmo"]]
    ).digest()
    deslocamento = resumo[-1] & 0x0F
    numero = struct.unpack(">I", resumo[deslocamento:deslocamento + 4])[0] & 0x7FFFFFFF
    codigo = str(numero % 10 ** config["digitos"]).zfill(config["digitos"])
    logger.info("Código TOTP gerado")
    return codigo


def segundos_para_trocar_totp(segredo: str, momento: float | None = None) -> int:
    """Quantos segundos o código atual ainda vale (útil para esperar o próximo)."""
    intervalo = ler_segredo_totp(segredo)["intervalo"]
    instante = time.time() if momento is None else momento
    return int(intervalo - instante % intervalo)
