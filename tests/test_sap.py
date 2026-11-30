"""Testes dos comandos do SAP Document AI."""

import json

import pytest

from core.rpa import sap
from core.tratador import ErroRPA


class RespostaFalsa:
    def __init__(self, dados=None, status_code=200, ok=True, texto=""):
        self.dados = {} if dados is None else dados
        self.status_code = status_code
        self.ok = ok
        self.text = texto or json.dumps(self.dados)
        self.content = self.text.encode("utf-8")

    def json(self):
        return self.dados


class SessaoFalsa:
    def __init__(self, respostas=None):
        self.headers = {}
        self.respostas = list(respostas or [])
        self.chamadas = []

    def get(self, url, **kwargs):
        self.chamadas.append(("GET", url, kwargs))
        return self.respostas.pop(0)

    def request(self, metodo, url, **kwargs):
        self.chamadas.append((metodo, url, kwargs))
        return self.respostas.pop(0)


def _cliente(monkeypatch, respostas, token="tok-123", **kwargs):
    sessao = SessaoFalsa(respostas)
    monkeypatch.setattr(sap.requests, "Session", lambda: sessao)
    cliente = sap.ClienteSAP(
        api_url="https://docai.exemplo.com",
        token=token,
        **kwargs,
    )
    return cliente, sessao


def test_from_service_key_monta_urls_e_credenciais():
    chave = {
        "url": "https://api.exemplo.com",
        "uaa": {
            "url": "https://auth.exemplo.com",
            "clientid": "cliente",
            "clientsecret": "segredo",
        },
    }
    cliente = sap.ClienteSAP.from_service_key(chave)
    assert cliente.api_url == "https://api.exemplo.com/document-information-extraction/v1"
    assert cliente.token_url == "https://auth.exemplo.com/oauth/token?grant_type=client_credentials"
    assert cliente.client_id == "cliente"
    assert cliente.client_secret == "segredo"


def test_token_e_comandos_basicos(monkeypatch):
    cliente, sessao = _cliente(
        monkeypatch,
        [
            RespostaFalsa({"access_token": "novo-token"}),
            RespostaFalsa({"documentTypes": ["invoice"]}),
            RespostaFalsa({"clients": [{"clientId": "default"}]}),
        ],
        token="",
        token_url="https://auth.exemplo.com/oauth/token",
        client_id="id",
        client_secret="secret",
    )
    assert cliente.token() == "novo-token"
    assert sessao.chamadas[0][1].endswith("grant_type=client_credentials")
    assert sessao.chamadas[0][2]["auth"] == ("id", "secret")
    assert cliente.capacidades() == {"documentTypes": ["invoice"]}
    assert cliente.listar_clientes(limite=10) == [{"clientId": "default"}]
    assert sessao.chamadas[1][1].endswith("/capabilities")
    assert sessao.chamadas[2][2]["params"] == {"limit": 10}


def test_enviar_documento_monta_multipart(tmp_path, monkeypatch):
    arquivo = tmp_path / "nota.pdf"
    arquivo.write_bytes(b"%PDF-1.4 teste")
    cliente, sessao = _cliente(
        monkeypatch,
        [RespostaFalsa({"id": "job-1", "status": "PENDING"})],
    )
    resposta = cliente.enviar_documento(
        arquivo,
        campos_cabecalho=["documentNumber", "grossAmount"],
        campos_linha=["description"],
        esquema=" invoice_schema ",
    )
    assert resposta["id"] == "job-1"
    metodo, url, kwargs = sessao.chamadas[0]
    assert metodo == "POST"
    assert url.endswith("/document/jobs")
    assert "file" in kwargs["files"]
    opcoes = json.loads(kwargs["data"]["options"])
    assert opcoes["clientId"] == "default"
    assert opcoes["documentType"] == "invoice"
    assert opcoes["extraction"]["headerFields"] == ["documentNumber", "grossAmount"]
    assert opcoes["extraction"]["lineItemFields"] == ["description"]
    assert opcoes["schemaName"] == " invoice_schema "


def test_extrair_documento_espera_ate_done(tmp_path, monkeypatch):
    arquivo = tmp_path / "nota.png"
    arquivo.write_bytes(b"png")
    cliente, sessao = _cliente(
        monkeypatch,
        [
            RespostaFalsa({"id": "job-2"}),
            RespostaFalsa({"id": "job-2", "status": "PENDING"}),
            RespostaFalsa({"id": "job-2", "status": "DONE", "extraction": {"headerFields": {}}}),
        ],
    )
    monkeypatch.setattr(sap.time, "sleep", lambda _segundos: None)
    resultado = cliente.extrair_documento(arquivo, tentativas=3, intervalo=0)
    assert resultado["status"] == "DONE"
    consulta = sessao.chamadas[2]
    assert consulta[1].endswith("/document/jobs/job-2")
    assert consulta[2]["params"] == {"extractedValues": "true"}


def test_erro_em_resposta_falha(tmp_path, monkeypatch):
    arquivo = tmp_path / "nota.pdf"
    arquivo.write_bytes(b"%PDF")
    cliente, _ = _cliente(
        monkeypatch,
        [RespostaFalsa({"erro": "ruim"}, status_code=400, ok=False, texto="bad request")],
    )
    with pytest.raises(ErroRPA, match="HTTP 400"):
        cliente.enviar_documento(arquivo)


def test_arquivo_inexistente(tmp_path, monkeypatch):
    cliente, _ = _cliente(monkeypatch, [])
    with pytest.raises(ErroRPA, match="Arquivo não encontrado"):
        cliente.enviar_documento(tmp_path / "nao-existe.pdf")


def test_salvar_resultado(tmp_path):
    destino = tmp_path / "saida" / "resultado.json"
    caminho = sap.sap_salvar_resultado({"status": "DONE"}, destino)
    assert json.loads(caminho.read_text(encoding="utf-8")) == {"status": "DONE"}
