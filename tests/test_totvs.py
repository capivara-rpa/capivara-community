"""Testes dos comandos TOTVS (API padrão Cliente/Fornecedor) — sem rede."""

import json

import pytest

from core.rpa import totvs
from core.tratador import ErroRPA

URL = "http://protheus.exemplo.com:8080/rest"
API = f"{URL}/api/crm/v1/customerVendor"


class RespostaFalsa:
    def __init__(self, dados=None, status_code=200, texto=None):
        self.dados = {} if dados is None else dados
        self.status_code = status_code
        self.ok = status_code < 400
        self.text = texto if texto is not None else json.dumps(self.dados)
        self.content = self.text.encode("utf-8")

    def json(self):
        if self.text and not self.text.lstrip().startswith(("{", "[")):
            raise ValueError("não é JSON")
        return self.dados


class SessaoFalsa:
    def __init__(self, respostas):
        self.headers = {}
        self.auth = None
        self.respostas = list(respostas)
        self.chamadas = []

    def request(self, metodo, url, **kwargs):
        self.chamadas.append({"metodo": metodo, "url": url, "auth_hdr": self.headers.get("Authorization"), **kwargs})
        return self.respostas.pop(0)


def _cliente(monkeypatch, *respostas, **kwargs):
    sessao = SessaoFalsa(respostas)
    monkeypatch.setattr(totvs.requests, "Session", lambda: sessao)
    kwargs.setdefault("usuario", "admin")
    kwargs.setdefault("senha", "segredo")
    return totvs.ClienteTOTVS(url=URL + "/", **kwargs), sessao


def test_configuracao_basic_e_tenant(monkeypatch):
    cliente, sessao = _cliente(monkeypatch, tenant="01,01")
    assert cliente.url == URL
    assert sessao.auth == ("admin", "segredo") and sessao.headers["tenantId"] == "01,01"
    with pytest.raises(ErroRPA, match="autenticacao"):
        _cliente(monkeypatch, autenticacao="ntlm")


def test_sem_url_ou_credencial(monkeypatch):
    monkeypatch.setattr(totvs, "TOTVS_URL", "")
    with pytest.raises(ErroRPA, match="TOTVS_URL"):
        totvs.ClienteTOTVS()
    monkeypatch.setattr(totvs, "TOTVS_USUARIO", "")
    monkeypatch.setattr(totvs, "TOTVS_SENHA", "")
    with pytest.raises(ErroRPA, match="usuario/senha"):
        totvs.ClienteTOTVS(url=URL)


def test_montar_fornecedor_completo():
    corpo = totvs.montar_fornecedor(
        codigo="F00001",
        loja="01",
        nome="ACME Ltda",
        nome_fantasia="ACME",
        cnpj="12.345.678/0001-90",
        inscricao_estadual="123456789",
        endereco={"logradouro": "Av. Paulista", "numero": "1000", "cep": "01310-100",
                  "cidade_codigo": "50308", "cidade": "São Paulo", "uf": "sp", "bairro": "Bela Vista"},
        email="fiscal@acme.com",
        ddd="11",
        telefone="30000000",
        contas=[{"banco": "341", "agencia": "1234", "conta": "56789", "digito_conta": "0"}],
        contatos=[{"nome": "Maria", "email": "maria@acme.com"}],
        paymentConditionCode="001",
    )
    assert corpo["code"] == "F00001" and corpo["storeId"] == "01" and corpo["shortName"] == "ACME"
    assert corpo["entityType"] == "J"
    assert corpo["governmentalInformation"] == [
        {"name": "CNPJ", "scope": "Federal", "Id": ["12345678000190"]},
        {"name": "INSCRICAO ESTADUAL", "scope": "State", "Id": ["123456789"]},
    ]
    assert corpo["address"] == {
        "address": "Av. Paulista",
        "number": "1000",
        "district": "Bela Vista",
        "zipCode": "01310100",
        "city": {"cityCode": "50308", "cityDescription": "São Paulo"},
        "state": {"stateId": "SP"},
    }
    assert corpo["listOfCommunicationInformation"] == [
        {"Type": "1", "Email": "fiscal@acme.com", "PhoneNumber": "30000000", "DiallingCode": "11"}
    ]
    assert corpo["listOfBankingInformation"] == [
        {
            "bankCode": "341",
            "branchCode": "1234",
            "checkingAccountNumber": "56789",
            "checkingAccountType": "1",
            "mainAccount": "1",
            "checkingAccountNumberKey": "0",
        }
    ]
    assert corpo["listOfContacts"] == [
        {"ContactInformationName": "Maria", "CommunicationInformation": {"Email": "maria@acme.com"}}
    ]
    assert corpo["paymentConditionCode"] == "001"


def test_criar_fornecedor_post_com_type_2(monkeypatch):
    cliente, sessao = _cliente(monkeypatch, RespostaFalsa({"code": "F00001"}, 201))
    cliente.criar_fornecedor("F00001", "01", "ACME", cpf="123.456.789-09")
    chamada = sessao.chamadas[0]
    assert chamada["metodo"] == "POST" and chamada["url"] == API
    assert chamada["json"]["type"] == "2" and chamada["json"]["entityType"] == "F"
    assert chamada["json"]["governmentalInformation"][0] == {"name": "CPF", "scope": "Federal", "Id": ["12345678909"]}


def test_obter_editar_inativar_excluir_usam_id_codigo_loja(monkeypatch):
    cliente, sessao = _cliente(
        monkeypatch, RespostaFalsa({"code": "F1"}), RespostaFalsa({}), RespostaFalsa({}), RespostaFalsa({})
    )
    cliente.obter_fornecedor("F1", "01")
    cliente.editar_fornecedor("F1", "01", nome_fantasia="NOVO")
    cliente.inativar_fornecedor("F1", "01")
    cliente.excluir_fornecedor("F1", "01")
    urls = [(c["metodo"], c["url"]) for c in sessao.chamadas]
    assert urls == [
        ("GET", f"{API}/Vendor/F1%7C01"),
        ("PUT", f"{API}/Vendor/F1%7C01"),
        ("PUT", f"{API}/Vendor/F1%7C01"),
        ("DELETE", f"{API}/Vendor/F1%7C01"),
    ]
    assert sessao.chamadas[1]["json"] == {"shortName": "NOVO", "type": "2"}
    assert sessao.chamadas[2]["json"] == {"registerSituation": "2", "type": "2"}
    with pytest.raises(ErroRPA, match="Nada para atualizar"):
        cliente.editar_fornecedor("F1", "01")


def test_separador_configuravel_e_buscar_404(monkeypatch):
    cliente, sessao = _cliente(
        monkeypatch,
        RespostaFalsa({"code": "404", "message": "Fornecedor não encontrado"}, 404),
        separador_id="",
    )
    assert cliente.buscar_fornecedor("F1", "01") is None
    assert sessao.chamadas[0]["url"] == f"{API}/Vendor/F101"


def test_listar_pagina_e_filtro(monkeypatch):
    cliente, sessao = _cliente(
        monkeypatch,
        RespostaFalsa({"items": [{"code": "1"}], "hasNext": True}),
        RespostaFalsa({"items": [{"code": "2"}], "hasNext": False}),
    )
    itens = cliente.listar_fornecedores(por_pagina=1, ordem="name", todos=True)
    assert [i["code"] for i in itens] == ["1", "2"]
    assert sessao.chamadas[0]["url"] == f"{API}/Vendor"
    assert sessao.chamadas[0]["params"] == {"page": 1, "pageSize": 1, "order": "name"}
    assert sessao.chamadas[1]["params"]["page"] == 2


def test_atualizar_endereco_so_cep(monkeypatch):
    cliente, sessao = _cliente(monkeypatch, RespostaFalsa({}))
    cliente.atualizar_endereco("F1", "01", cep="01310-100")
    assert sessao.chamadas[0]["json"] == {"address": {"zipCode": "01310100"}, "type": "2"}
    with pytest.raises(ErroRPA, match="endereço"):
        cliente.atualizar_endereco("F1", "01")


def test_adicionar_conta_mantem_existentes_e_nao_duplica(monkeypatch):
    existente = {"bankCode": "001", "branchCode": "0001", "checkingAccountNumber": "999", "mainAccount": "1"}
    cliente, sessao = _cliente(
        monkeypatch,
        RespostaFalsa({"listOfBankingInformation": [existente]}),
        RespostaFalsa({}),
        RespostaFalsa({"listOfBankingInformation": [existente]}),
    )
    cliente.adicionar_conta_bancaria("F1", "01", banco="341", agencia="1234", conta="56789")
    contas = sessao.chamadas[1]["json"]["listOfBankingInformation"]
    assert [c["bankCode"] for c in contas] == ["001", "341"]
    assert contas[0]["mainAccount"] == "2" and contas[1]["mainAccount"] == "1"

    repetida = cliente.adicionar_conta_bancaria("F1", "01", banco="001", agencia="0001", conta="999")
    assert repetida["ja_existia"] is True and len(sessao.chamadas) == 3


def test_adicionar_contato(monkeypatch):
    cliente, sessao = _cliente(
        monkeypatch,
        RespostaFalsa({"listOfContacts": [{"ContactInformationName": "João"}]}),
        RespostaFalsa({}),
    )
    cliente.adicionar_contato("F1", "01", nome="Maria", telefone="999", ddd="11", cargo="Compras")
    contatos = sessao.chamadas[1]["json"]["listOfContacts"]
    assert contatos[1] == {
        "ContactInformationName": "Maria",
        "ContactInformationTitle": "Compras",
        "CommunicationInformation": {"PhoneNumber": "999", "DiallingCode": "11"},
    }


def test_oauth2_pede_token_e_renova_no_401(monkeypatch):
    cliente, sessao = _cliente(
        monkeypatch,
        RespostaFalsa({"access_token": "t1", "expires_in": 3600}),
        RespostaFalsa({}, 401),
        RespostaFalsa({"access_token": "t2", "expires_in": 3600}),
        RespostaFalsa({"code": "F1"}),
        autenticacao="oauth2",
    )
    assert sessao.auth is None
    cliente.obter_fornecedor("F1", "01")
    token, primeira, renovado, segunda = sessao.chamadas
    assert token["url"] == f"{URL}/api/oauth2/v1/token"
    assert token["params"] == {"grant_type": "password", "username": "admin", "password": "segredo"}
    assert primeira["auth_hdr"] == "Bearer t1" and segunda["auth_hdr"] == "Bearer t2"


def test_erro_totvs_vira_erro_rpa(monkeypatch):
    cliente, _ = _cliente(
        monkeypatch,
        RespostaFalsa({"code": "400", "message": "CNPJ inválido", "detailedMessage": "A2_CGC"}, 400),
    )
    with pytest.raises(ErroRPA, match="HTTP 400 — CNPJ inválido | A2_CGC"):
        cliente.criar_fornecedor("F1", "01", "ACME")


def test_atalhos_e_export_lazy(monkeypatch):
    cliente, _ = _cliente(monkeypatch, RespostaFalsa({"code": "F1"}, 201))
    assert totvs.totvs_criar_fornecedor("F1", "01", "ACME", cliente=cliente)["code"] == "F1"

    import core.rpa as rpa

    assert rpa.ClienteTOTVS is totvs.ClienteTOTVS
    assert "totvs" in rpa.__all__ and "totvs_adicionar_conta_bancaria" in rpa.__all__
