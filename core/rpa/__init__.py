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
    "datas",
    "email",
    "fila",
    "fiscal",
    "interacao",
    "notificacoes",
    "numeros",
    "oracle",
    "pushinpay",
    "sap",
    "sap_gui",
    "sap_s4",
    "seguranca",
    "sistema",
    "tela",
    "texto",
    "totp",
    "totvs",
    "tracktab",
    "validacao",
    "variaveis",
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
    "capturar_tela_inteira",
    "consultar_cep",
    "consultar_cnpj",
    "ler_nfe",
    "ler_nfse",
    "ler_nota",
    "notas_para_excel",
    "gerar_codigo_totp",
    "ler_segredo_totp",
    "segundos_para_trocar_totp",
    "ClienteOracle",
    "oracle_buscar_fornecedor",
    "oracle_cadastrar_fornecedor_completo",
    "oracle_criar_conta_bancaria",
    "oracle_criar_contato",
    "oracle_criar_endereco",
    "oracle_criar_fornecedor",
    "oracle_criar_site",
    "oracle_editar_fornecedor",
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
    "ClienteS4",
    "SapGui",
    "ClientePushinPay",
    "pushinpay_consultar",
    "pushinpay_criar_cobranca",
    "pushinpay_saldo",
    "ClienteTOTVS",
    "totvs_adicionar_conta_bancaria",
    "totvs_buscar_fornecedor",
    "totvs_criar_fornecedor",
    "totvs_editar_fornecedor",
]

_MODULOS = {
    "arquivo",
    "banco",
    "dados",
    "datas",
    "email",
    "fila",
    "fiscal",
    "interacao",
    "notificacoes",
    "numeros",
    "oracle",
    "pushinpay",
    "sap",
    "sap_gui",
    "sap_s4",
    "seguranca",
    "sistema",
    "tela",
    "texto",
    "totp",
    "totvs",
    "tracktab",
    "validacao",
    "variaveis",
    "vault",
}

_FUNCOES = {
    "capturar_tela_inteira": "core.rpa.tela",
    "consultar_cep": "core.rpa.fiscal",
    "consultar_cnpj": "core.rpa.fiscal",
    "ler_nfe": "core.rpa.fiscal",
    "ler_nfse": "core.rpa.fiscal",
    "ler_nota": "core.rpa.fiscal",
    "notas_para_excel": "core.rpa.fiscal",
    "gerar_codigo_totp": "core.rpa.totp",
    "ler_segredo_totp": "core.rpa.totp",
    "segundos_para_trocar_totp": "core.rpa.totp",
    "ClienteAPI": "core.rpa.api",
    "api_delete": "core.rpa.api",
    "api_download": "core.rpa.api",
    "api_get": "core.rpa.api",
    "api_patch": "core.rpa.api",
    "api_post": "core.rpa.api",
    "api_put": "core.rpa.api",
    "api_upload": "core.rpa.api",
    "Navegador": "core.rpa.browser",
    "ClienteOracle": "core.rpa.oracle",
    "oracle_buscar_fornecedor": "core.rpa.oracle",
    "oracle_cadastrar_fornecedor_completo": "core.rpa.oracle",
    "oracle_criar_conta_bancaria": "core.rpa.oracle",
    "oracle_criar_contato": "core.rpa.oracle",
    "oracle_criar_endereco": "core.rpa.oracle",
    "oracle_criar_fornecedor": "core.rpa.oracle",
    "oracle_criar_site": "core.rpa.oracle",
    "oracle_editar_fornecedor": "core.rpa.oracle",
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
    "ClienteS4": "core.rpa.sap_s4",
    "SapGui": "core.rpa.sap_gui",
    "ClientePushinPay": "core.rpa.pushinpay",
    "pushinpay_consultar": "core.rpa.pushinpay",
    "pushinpay_criar_cobranca": "core.rpa.pushinpay",
    "pushinpay_saldo": "core.rpa.pushinpay",
    "ClienteTOTVS": "core.rpa.totvs",
    "totvs_adicionar_conta_bancaria": "core.rpa.totvs",
    "totvs_buscar_fornecedor": "core.rpa.totvs",
    "totvs_criar_fornecedor": "core.rpa.totvs",
    "totvs_editar_fornecedor": "core.rpa.totvs",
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
