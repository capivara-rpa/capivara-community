"""Licenças assinadas para os testes (faz o papel do servidor central).

Gera um par de chaves Ed25519 só para a suíte; o ``conftest`` publica a
chave pública em ``LICENCA_CHAVE_PUBLICA`` **antes** de importar o ``core``.
"""

from __future__ import annotations

import base64
from datetime import datetime, timedelta
from typing import Any

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

CHAVE_PRIVADA = Ed25519PrivateKey.generate()
CHAVE_PUBLICA_B64 = base64.b64encode(
    CHAVE_PRIVADA.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw
    )
).decode()

_FORMATO = "%Y-%m-%d %H:%M:%S"


def resposta(
    plano: str = "business",
    limite: int | None | str = "padrao",
    expira_em: str | None = None,
    valido_ate: str | None = None,
    tenant: str = "testes",
    inst: str | None = None,
    chave_privada=None,
    motivo: str | None = None,
) -> dict[str, Any]:
    """Resposta do servidor central com token assinado (como o real devolve)."""
    from core.control_room import licenca, licenca_token

    if limite == "padrao":
        limite = licenca.PLANOS.get(licenca.normalizar_plano(plano), 1)
    agora = datetime.now()
    payload = {
        "v": 1,
        "lic": 1,
        "ativ": 1,
        "inst": inst if inst is not None else licenca.instalacao_id(),
        "tenant": tenant,
        "plano": plano,
        "limite": limite,
        "expira_em": expira_em,
        "emitido_em": agora.strftime(_FORMATO),
        "valido_ate": valido_ate or (agora + timedelta(days=8)).strftime(_FORMATO),
        "motivo": motivo,
    }
    token = licenca_token.assinar(payload, chave_privada or CHAVE_PRIVADA)
    return {"token": token, "plano": plano, "limite_maquinas": limite, "tenant": tenant}
