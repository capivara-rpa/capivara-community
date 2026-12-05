"""Cofre externo: Azure Key Vault e HashiCorp Vault.

Uma credencial do tipo **externo** guarda só a referência; o valor é buscado no cofre
da empresa na hora em que o robô pede, com cache curto em memória
(``COFRE_EXTERNO_CACHE_SEGUNDOS``):

- ``azure://<nome-do-key-vault>/<segredo>`` (ou ``.../<segredo>/<versao>``) — login por
  *client credentials* (``COFRE_AZURE_TENANT_ID``/``CLIENT_ID``/``CLIENT_SECRET``);
- ``hashicorp://<caminho-da-api>#<campo>`` — ex.: ``secret/data/erp#senha`` (KV v2) ou
  ``kv/erp#senha`` (KV v1), com ``COFRE_HASHICORP_URL`` + ``COFRE_HASHICORP_TOKEN``.

Só usa a stdlib (``urllib``); nada de SDK.
"""

from __future__ import annotations

import json
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

import settings.parametros as parametros

URL_LOGIN_AZURE = "https://login.microsoftonline.com"
URL_COFRE_AZURE = "https://{cofre}.vault.azure.net"
VERSAO_API_AZURE = "7.4"

_NOME_AZURE = re.compile(r"^[A-Za-z0-9-]{1,127}$")
_CAMINHO_HASHICORP = re.compile(r"^[A-Za-z0-9_./-]+$")

_trava = threading.Lock()
_cache: dict[str, tuple[float, str]] = {}
_token_azure: dict[str, Any] = {}


class ErroCofreExterno(RuntimeError):
    """O cofre externo não respondeu ou recusou o pedido."""


def validar_referencia(referencia: str) -> str:
    """Confere o formato da referência e devolve-a limpa (``ValueError`` se inválida)."""
    ref = str(referencia or "").strip()
    if ref.startswith("azure://"):
        partes = ref[len("azure://"):].split("/")
        if len(partes) not in (2, 3) or not all(_NOME_AZURE.match(p) for p in partes):
            raise ValueError("Use azure://<nome-do-cofre>/<segredo>[/<versao>].")
        return ref
    if ref.startswith("hashicorp://"):
        caminho, _, campo = ref[len("hashicorp://"):].partition("#")
        if not caminho or ".." in caminho or not _CAMINHO_HASHICORP.match(caminho) or not campo:
            raise ValueError("Use hashicorp://<caminho>#<campo> (ex.: secret/data/erp#senha).")
        return ref
    raise ValueError("Referência de cofre externo deve começar com azure:// ou hashicorp://.")


def _pedir(url: str, dados: bytes | None = None, cabecalhos: dict[str, str] | None = None) -> dict:
    pedido = urllib.request.Request(url, data=dados, headers=cabecalhos or {})
    try:
        with urllib.request.urlopen(pedido, timeout=15) as resposta:  # noqa: S310 - URL do cofre
            return json.loads(resposta.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as erro:
        raise ErroCofreExterno(f"cofre respondeu HTTP {erro.code}") from erro
    except (urllib.error.URLError, TimeoutError, ValueError) as erro:
        raise ErroCofreExterno(f"cofre indisponível: {erro}") from erro


def _token_do_azure() -> str:
    if _token_azure.get("expira", 0) > time.time() + 60:
        return _token_azure["valor"]
    tenant, cliente, segredo = (
        parametros.COFRE_AZURE_TENANT_ID,
        parametros.COFRE_AZURE_CLIENT_ID,
        parametros.COFRE_AZURE_CLIENT_SECRET,
    )
    if not (tenant and cliente and segredo):
        raise ErroCofreExterno(
            "Azure Key Vault sem credenciais: defina COFRE_AZURE_TENANT_ID, "
            "COFRE_AZURE_CLIENT_ID e COFRE_AZURE_CLIENT_SECRET."
        )
    corpo = urllib.parse.urlencode({
        "grant_type": "client_credentials",
        "client_id": cliente,
        "client_secret": segredo,
        "scope": "https://vault.azure.net/.default",
    }).encode()
    resposta = _pedir(
        f"{URL_LOGIN_AZURE}/{urllib.parse.quote(tenant)}/oauth2/v2.0/token",
        corpo,
        {"Content-Type": "application/x-www-form-urlencoded"},
    )
    if not resposta.get("access_token"):
        raise ErroCofreExterno("Azure não devolveu token de acesso.")
    _token_azure.update(
        valor=resposta["access_token"], expira=time.time() + int(resposta.get("expires_in", 3600))
    )
    return _token_azure["valor"]


def _buscar_azure(referencia: str) -> str:
    cofre, *segredo = referencia[len("azure://"):].split("/")
    url = f"{URL_COFRE_AZURE.format(cofre=cofre)}/secrets/{'/'.join(segredo)}?api-version={VERSAO_API_AZURE}"
    resposta = _pedir(url, cabecalhos={"Authorization": f"Bearer {_token_do_azure()}"})
    if "value" not in resposta:
        raise ErroCofreExterno("Segredo do Azure sem valor.")
    return str(resposta["value"])


def _buscar_hashicorp(referencia: str) -> str:
    base, token = parametros.COFRE_HASHICORP_URL.rstrip("/"), parametros.COFRE_HASHICORP_TOKEN
    if not (base and token):
        raise ErroCofreExterno(
            "HashiCorp Vault sem configuração: defina COFRE_HASHICORP_URL e COFRE_HASHICORP_TOKEN."
        )
    caminho, _, campo = referencia[len("hashicorp://"):].partition("#")
    cabecalhos = {"X-Vault-Token": token}
    if parametros.COFRE_HASHICORP_NAMESPACE:
        cabecalhos["X-Vault-Namespace"] = parametros.COFRE_HASHICORP_NAMESPACE
    dados = _pedir(f"{base}/v1/{caminho}", cabecalhos=cabecalhos).get("data") or {}
    if isinstance(dados.get("data"), dict):  # KV v2 embrulha os campos em data.data
        dados = dados["data"]
    if campo not in dados:
        raise ErroCofreExterno(f"Campo '{campo}' não existe nesse segredo do HashiCorp Vault.")
    return str(dados[campo])


def resolver(referencia: str) -> str:
    """Busca o valor real da referência (com cache)."""
    ref = validar_referencia(referencia)
    agora = time.time()
    with _trava:
        guardado = _cache.get(ref)
        if guardado and guardado[0] > agora:
            return guardado[1]
    valor = _buscar_azure(ref) if ref.startswith("azure://") else _buscar_hashicorp(ref)
    with _trava:
        _cache[ref] = (agora + max(0, parametros.COFRE_EXTERNO_CACHE_SEGUNDOS), valor)
    return valor


def limpar_cache() -> None:
    with _trava:
        _cache.clear()
        _token_azure.clear()
