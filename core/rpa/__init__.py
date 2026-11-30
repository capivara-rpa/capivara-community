"""Motor low-code de RPA: web, dados, arquivos, API, e-mail e utilidades.

Facilita o uso de bibliotecas complexas (Selenium, pandas, requests...)
através de funções descritivas em português: texto, validação BR, banco,
segurança, sistema, notificações e muito mais.

Os módulos são carregados sob demanda (PEP 562). Assim, quem usa apenas
``texto`` ou ``validacao`` não precisa instalar Selenium/pandas.
"""

from __future__ import annotations

import importlib
from typing import Any

__all__ = [
    "arquivo",
    "banco",
    "dados",
    "email",
    "fila",
    "interacao",
    "notificacoes",
    "sap",
    "seguranca",
    "sistema",
    "texto",
    "tracktab",
    "validacao",
    "vault",
    "ClienteAPI",
    "api_delete",
    "api_download",
    "api_get",
    "api_patch",
    "api_post",
    "api_put",
    "api_upload",
    "Navegador",
    "ClienteSAP",
    "sap_capacidades",
    "sap_consultar_job",
    "sap_criar_cliente",
    "sap_enviar_documento",
    "sap_extrair_documento",
    "sap_listar_clientes",
    "sap_remover_cliente",
    "sap_salvar_resultado",
    "sap_token",
]

_MODULOS = {
    "arquivo",
    "banco",
    "dados",
    "email",
    "fila",
    "interacao",
    "notificacoes",
    "sap",
    "seguranca",
    "sistema",
    "texto",
    "tracktab",
    "validacao",
    "vault",
}

_FUNCOES = {
    "ClienteAPI": "core.rpa.api",
    "api_delete": "core.rpa.api",
    "api_download": "core.rpa.api",
    "api_get": "core.rpa.api",
    "api_patch": "core.rpa.api",
    "api_post": "core.rpa.api",
    "api_put": "core.rpa.api",
    "api_upload": "core.rpa.api",
    "Navegador": "core.rpa.browser",
    "ClienteSAP": "core.rpa.sap",
    "sap_capacidades": "core.rpa.sap",
    "sap_consultar_job": "core.rpa.sap",
    "sap_criar_cliente": "core.rpa.sap",
    "sap_enviar_documento": "core.rpa.sap",
    "sap_extrair_documento": "core.rpa.sap",
    "sap_listar_clientes": "core.rpa.sap",
    "sap_remover_cliente": "core.rpa.sap",
    "sap_salvar_resultado": "core.rpa.sap",
    "sap_token": "core.rpa.sap",
}


def __getattr__(nome: str) -> Any:  # noqa: ANN401
    """Carrega módulos/funções só quando forem realmente usados."""
    if nome in _MODULOS:
        modulo = importlib.import_module(f"core.rpa.{nome}")
        globals()[nome] = modulo
        return modulo

    if nome in _FUNCOES:
        modulo = importlib.import_module(_FUNCOES[nome])
        valor = getattr(modulo, nome)
        globals()[nome] = valor
        return valor

    raise AttributeError(f"module 'core.rpa' has no attribute {nome!r}")
