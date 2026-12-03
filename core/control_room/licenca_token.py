"""Token de licença assinado (Ed25519) — lado da Lagoa.

O servidor central de licenças responde com um token::

    capi1.<payload base64url>.<assinatura base64url>

A Lagoa só aceita plano pago se a assinatura conferir com a **chave pública**
da Capivara (embutida abaixo; ``LICENCA_CHAVE_PUBLICA`` substitui). Assim,
editar o banco local não libera máquinas: o token deixa de bater.

Payload (v1): ``lic``, ``ativ``, ``inst`` (instalacao_id), ``tenant``,
``plano``, ``limite`` (None = ilimitado), ``expira_em``, ``emitido_em``,
``valido_ate`` (sem contato depois disso, volta ao Free) e ``motivo``.

O formato é o mesmo do servidor (``licencas/assinatura.py`` no repositório
interno ``capivara-licencas``). Mudou lá → mude aqui.
"""

from __future__ import annotations

import base64
import json
from typing import Any

from settings.parametros import LICENCA_CHAVE_PUBLICA

PREFIXO = "capi1"

# Chave pública oficial do servidor de licenças da Capivara (Ed25519, 32 bytes).
CHAVE_PUBLICA_CAPIVARA = "lfx/XWC8LkdviPCrIgCYqeO9X4PMbrXN0LeyKVX+TVw="


def _b64(dados: bytes) -> str:
    return base64.urlsafe_b64encode(dados).rstrip(b"=").decode("ascii")


def _de_b64(texto: str) -> bytes:
    return base64.urlsafe_b64decode(texto + "=" * (-len(texto) % 4))


def chave_publica() -> str:
    return LICENCA_CHAVE_PUBLICA or CHAVE_PUBLICA_CAPIVARA


def ler(token: str | None, chave_publica_b64: str | None = None) -> dict[str, Any] | None:
    """Payload do token se a assinatura conferir; senão ``None``."""
    if not token:
        return None
    try:
        prefixo, corpo, assinatura = str(token).split(".")
    except ValueError:
        return None
    if prefixo != PREFIXO:
        return None
    try:
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

        publica = Ed25519PublicKey.from_public_bytes(
            base64.b64decode(chave_publica_b64 or chave_publica())
        )
        publica.verify(_de_b64(assinatura), f"{prefixo}.{corpo}".encode())
        dados = json.loads(_de_b64(corpo))
    except (InvalidSignature, ValueError, TypeError):
        return None
    return dados if isinstance(dados, dict) else None


def assinar(payload: dict[str, Any], chave_privada) -> str:
    """Assina um payload (usado pelos testes; a Lagoa nunca tem chave privada)."""
    corpo = _b64(json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode())
    mensagem = f"{PREFIXO}.{corpo}"
    return f"{mensagem}.{_b64(chave_privada.sign(mensagem.encode()))}"
