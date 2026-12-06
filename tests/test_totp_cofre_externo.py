"""Código 2FA (TOTP) e cofre externo (Azure Key Vault / HashiCorp Vault)."""

from __future__ import annotations

import base64
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

import pytest

import settings.parametros as parametros
from core.control_room import cofre_externo, servico
from core.control_room import servidor as servidor_orq
from core.control_room.agente import Agente
from core.rpa.totp import gerar_codigo_totp, ler_segredo_totp, segundos_para_trocar_totp

SEGREDO_RFC = base64.b32encode(b"12345678901234567890").decode()  # GEZDGNBV...


@pytest.mark.parametrize(
    ("momento", "esperado"),
    [(59, "94287082"), (1111111109, "07081804"), (1234567890, "89005924"), (20000000000, "65353130")],
)
def test_vetores_da_rfc_6238(momento, esperado):
    uri = f"otpauth://totp/Teste:ana?secret={SEGREDO_RFC}&digits=8&issuer=Teste"
    assert gerar_codigo_totp(uri, momento=momento) == esperado


def test_sha256_espacos_e_validacao():
    chave = base64.b32encode(b"12345678901234567890123456789012").decode()
    uri = f"otpauth://totp/x?secret={chave}&digits=8&algorithm=SHA256"
    assert gerar_codigo_totp(uri, momento=59) == "46119246"
    # segredo como o site mostra: minúsculo e em blocos
    espacado = " ".join(SEGREDO_RFC[i:i + 4] for i in range(0, len(SEGREDO_RFC), 4)).lower()
    assert gerar_codigo_totp(espacado, momento=59) == "287082"  # 6 dígitos por padrão
    assert segundos_para_trocar_totp(SEGREDO_RFC, momento=59) == 1
    for ruim in ("", "não-é-base32!", "otpauth://hotp/x?secret=ABC", f"otpauth://totp/x?secret={SEGREDO_RFC}&digits=4"):
        with pytest.raises(ValueError):
            ler_segredo_totp(ruim)


def test_asset_totp_entrega_so_o_codigo():
    with pytest.raises(ValueError, match="TOTP"):
        servico.criar_asset("banco_2fa", "xx!!", tipo="totp")
    servico.criar_asset("banco_2fa", SEGREDO_RFC, tipo="totp")
    listado = next(a for a in servico.listar_assets() if a["nome"] == "banco_2fa")
    assert listado["valor"] == "••••••••" and listado["secreto"]
    antes = gerar_codigo_totp(SEGREDO_RFC)
    lido = servico.obter_asset("banco_2fa")
    depois = gerar_codigo_totp(SEGREDO_RFC)
    # a janela de 30 s pode virar entre as leituras: vale o código de antes ou de depois
    assert lido["valor"] in {antes, depois} and len(lido["valor"]) == 6
    assert 1 <= lido["valido_por"] <= 30
    with pytest.raises(ValueError):
        servico.rotacionar_asset("banco_2fa", "inválido")


# --------------------------------------------------------------------------- cofre externo


@pytest.fixture
def cofres(monkeypatch):
    """Um servidor que finge ser o login do Azure, o Key Vault e o HashiCorp Vault."""
    pedidos: list[str] = []

    class Manipulador(BaseHTTPRequestHandler):
        def _responder(self, status, corpo):
            dados = json.dumps(corpo).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(dados)))
            self.end_headers()
            self.wfile.write(dados)

        def do_POST(self):  # noqa: N802
            pedidos.append(self.path)
            corpo = parse_qs(self.rfile.read(int(self.headers["Content-Length"])).decode())
            if self.path == "/login/meu-tenant/oauth2/v2.0/token" and corpo["client_secret"] == ["s3"]:
                self._responder(200, {"access_token": "tk-azure", "expires_in": 3600})
            else:
                self._responder(401, {"error": "invalid_client"})

        def do_GET(self):  # noqa: N802
            pedidos.append(self.path)
            if self.path.startswith("/kv/cofre-financeiro/secrets/erp-senha"):
                if self.headers.get("Authorization") != "Bearer tk-azure":
                    return self._responder(401, {})
                return self._responder(200, {"value": "senha-do-azure"})
            if self.path == "/v1/secret/data/erp":
                if self.headers.get("X-Vault-Token") != "hvs.teste":
                    return self._responder(403, {})
                return self._responder(200, {"data": {"data": {"senha": "senha-do-hashicorp"}}})
            return self._responder(404, {})

        def log_message(self, *args):
            pass

    http = ThreadingHTTPServer(("127.0.0.1", 0), Manipulador)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{http.server_address[1]}"
    monkeypatch.setattr(cofre_externo, "URL_LOGIN_AZURE", f"{base}/login")
    monkeypatch.setattr(cofre_externo, "URL_COFRE_AZURE", f"{base}/kv/{{cofre}}")
    monkeypatch.setattr(parametros, "COFRE_AZURE_TENANT_ID", "meu-tenant")
    monkeypatch.setattr(parametros, "COFRE_AZURE_CLIENT_ID", "app")
    monkeypatch.setattr(parametros, "COFRE_AZURE_CLIENT_SECRET", "s3")
    monkeypatch.setattr(parametros, "COFRE_HASHICORP_URL", base)
    monkeypatch.setattr(parametros, "COFRE_HASHICORP_TOKEN", "hvs.teste")
    cofre_externo.limpar_cache()
    yield pedidos
    cofre_externo.limpar_cache()
    http.shutdown()
    http.server_close()


def test_referencias_validas():
    assert cofre_externo.validar_referencia(" azure://cofre/segredo ") == "azure://cofre/segredo"
    for ruim in ("azure://cofre", "azure://co fre/x", "hashicorp://secret/erp", "hashicorp://../x#a", "s3://x"):
        with pytest.raises(ValueError):
            cofre_externo.validar_referencia(ruim)
    with pytest.raises(ValueError):
        servico.criar_asset("erp", "ftp://x", tipo="externo")


def test_azure_e_hashicorp_com_cache(cofres):
    servico.criar_asset("erp_azure", "azure://cofre-financeiro/erp-senha", tipo="externo", usuario="robo")
    servico.criar_asset("erp_hc", "hashicorp://secret/data/erp#senha", tipo="externo")
    # a referência não é segredo: aparece na lista
    assert {a["nome"]: a["valor"] for a in servico.listar_assets()}["erp_hc"].startswith("hashicorp://")
    assert servico.obter_credencial("erp_azure") == {
        "nome": "erp_azure", "usuario": "robo", "senha": "senha-do-azure", "tipo": "externo", "versao": 1,
    }
    assert servico.obter_asset("erp_hc")["valor"] == "senha-do-hashicorp"
    antes = len(cofres)
    servico.obter_asset("erp_azure")
    servico.obter_asset("erp_hc")
    assert len(cofres) == antes  # do cache, sem ir ao cofre de novo


def test_erro_do_cofre_vira_502_e_auditoria(cofres, monkeypatch):
    monkeypatch.setattr(parametros, "COFRE_HASHICORP_TOKEN", "errado")
    servico.criar_asset("erp_hc", "hashicorp://secret/data/erp#senha", tipo="externo")
    http = ThreadingHTTPServer(("127.0.0.1", 0), servidor_orq.ManipuladorControlRoom)
    http.rpa_esquema = "http"
    threading.Thread(target=http.serve_forever, daemon=True).start()
    try:
        agente = Agente(control_room=f"http://127.0.0.1:{http.server_address[1]}", maquina="pc", token="")
        import requests

        with pytest.raises(requests.HTTPError, match="502"):
            agente.credencial("erp_hc")
        servico.criar_asset("banco_2fa", SEGREDO_RFC, tipo="totp")
        assert agente.totp("banco_2fa") == gerar_codigo_totp(SEGREDO_RFC)
    finally:
        http.shutdown()
        http.server_close()
    erros = [a for a in servico.listar_auditoria(limite=50) if a.get("resultado") == "erro"]
    assert erros and "HTTP 403" in erros[0]["detalhe"]
