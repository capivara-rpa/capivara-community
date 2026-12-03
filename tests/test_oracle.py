"""Testes dos comandos do Oracle Fusion Cloud (fornecedores) — sem rede."""

import json

import pytest

from core.rpa import oracle
from core.tratador import ErroRPA

BASE = "https://erp.exemplo.com/fscmRestApi/resources/11.13.18.05"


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
        self.chamadas.append({"metodo": metodo, "url": url, **kwargs})
        return self.respostas.pop(0)


def _cliente(monkeypatch, *respostas, **kwargs):
    sessao = SessaoFalsa(respostas)
    monkeypatch.setattr(oracle.requests, "Session", lambda: sessao)
    kwargs.setdefault("usuario", "integracao")
    kwargs.setdefault("senha", "segredo")
    return oracle.ClienteOracle(url="https://erp.exemplo.com/", **kwargs), sessao


def test_configuracao_basic_bearer_e_url(monkeypatch):
    cliente, sessao = _cliente(monkeypatch)
    assert cliente.api_url == BASE
    assert sessao.auth == ("integracao", "segredo")

    sessao2 = SessaoFalsa([])
    monkeypatch.setattr(oracle.requests, "Session", lambda: sessao2)
    cliente2 = oracle.ClienteOracle(
        url="https://erp.exemplo.com/fscmRestApi/resources/11.13.18.05/", token="tok", versao="11.13.18.05"
    )
    assert cliente2.api_url == BASE
    assert sessao2.headers["Authorization"] == "Bearer tok" and sessao2.auth is None


def test_sem_url_ou_sem_credencial_da_erro(monkeypatch):
    monkeypatch.setattr(oracle, "ORACLE_URL", "")
    with pytest.raises(ErroRPA, match="ORACLE_URL"):
        oracle.ClienteOracle()
    monkeypatch.setattr(oracle, "ORACLE_USUARIO", "")
    monkeypatch.setattr(oracle, "ORACLE_SENHA", "")
    monkeypatch.setattr(oracle, "ORACLE_TOKEN", "")
    with pytest.raises(ErroRPA, match="usuario/senha ou token"):
        oracle.ClienteOracle(url="https://erp.exemplo.com")


def test_criar_fornecedor_traduz_campos(monkeypatch):
    cliente, sessao = _cliente(
        monkeypatch, RespostaFalsa({"SupplierId": 300, "SupplierPartyId": 900}, 201)
    )
    criado = cliente.criar_fornecedor("ACME Ltda", cnpj="12345678000190", tipo="SUPPLIER", PaymentTermsId=7)
    chamada = sessao.chamadas[0]
    assert chamada["metodo"] == "POST" and chamada["url"] == f"{BASE}/suppliers"
    assert chamada["json"] == {
        "Supplier": "ACME Ltda",
        "SupplierTypeCode": "SUPPLIER",
        "TaxpayerId": "12345678000190",
        "TaxpayerCountryCode": "BR",
        "PaymentTermsId": 7,
    }
    assert chamada["headers"]["Content-Type"] == oracle.TIPO_ITEM
    assert criado["SupplierId"] == 300


def test_editar_e_inativar_fornecedor_usam_patch(monkeypatch):
    cliente, sessao = _cliente(monkeypatch, RespostaFalsa({"SupplierId": 300}), RespostaFalsa({}))
    cliente.editar_fornecedor(300, nome="ACME S/A", nome_alternativo="ACME")
    cliente.inativar_fornecedor(300, data="2026-12-31")
    assert sessao.chamadas[0]["metodo"] == "PATCH"
    assert sessao.chamadas[0]["url"] == f"{BASE}/suppliers/300"
    assert sessao.chamadas[0]["json"] == {"Supplier": "ACME S/A", "AlternateName": "ACME"}
    assert sessao.chamadas[1]["json"] == {"InactiveDate": "2026-12-31"}
    with pytest.raises(ErroRPA, match="Nada para atualizar"):
        cliente.editar_fornecedor(300)


def test_buscar_fornecedor_monta_q_e_escapa_aspas(monkeypatch):
    cliente, sessao = _cliente(
        monkeypatch,
        RespostaFalsa({"items": [{"SupplierId": 1}], "hasMore": False}),
        RespostaFalsa({"items": [], "hasMore": False}),
    )
    assert cliente.buscar_fornecedor(nome="D'Ávila%", cnpj="123")["SupplierId"] == 1
    params = sessao.chamadas[0]["params"]
    assert params["q"] == "Supplier LIKE 'D''Ávila%';TaxpayerId='123'"
    assert params["onlyData"] == "true" and params["limit"] == 1
    assert cliente.buscar_fornecedor(numero="999") is None
    with pytest.raises(ErroRPA):
        cliente.buscar_fornecedor()


def test_listar_todos_pagina(monkeypatch):
    cliente, sessao = _cliente(
        monkeypatch,
        RespostaFalsa({"items": [{"a": 1}, {"a": 2}], "count": 2, "hasMore": True}),
        RespostaFalsa({"items": [{"a": 3}], "count": 1, "hasMore": False}),
    )
    itens = cliente.listar("suppliers", limite=2, todos=True)
    assert [i["a"] for i in itens] == [1, 2, 3]
    assert sessao.chamadas[1]["params"]["offset"] == 2


def test_endereco_site_atribuicao_e_contato(monkeypatch):
    cliente, sessao = _cliente(
        monkeypatch,
        RespostaFalsa({"SupplierAddressId": 11}, 201),
        RespostaFalsa({"SupplierSiteId": 22}, 201),
        RespostaFalsa({"AssignmentId": 33}, 201),
        RespostaFalsa({"SupplierContactId": 44}, 201),
        RespostaFalsa({}),
    )
    cliente.criar_endereco(300, "MATRIZ", logradouro="Av. Paulista, 1000", cidade="São Paulo", estado="SP",
                           cep="01310-100", email="fiscal@acme.com", bairro="Bela Vista")
    cliente.criar_site(300, "MATRIZ-SP", unidade_negocio="BU Brasil", endereco_id=11)
    cliente.atribuir_site(300, 22, "BU Brasil")
    cliente.criar_contato(300, "Maria", "Silva", "maria@acme.com", administrativo=True)
    cliente.editar_contato(300, 44, telefone="999990000")

    end, site, atr, cont, edit = sessao.chamadas
    assert end["url"] == f"{BASE}/suppliers/300/child/addresses"
    assert end["json"]["CountryCode"] == "BR" and end["json"]["AddressLine3"] == "Bela Vista"
    assert end["json"]["AddressPurposeOrderingFlag"] is True
    assert end["json"]["AddressPurposeRFQOrBiddingFlag"] is False
    assert site["url"] == f"{BASE}/suppliers/300/child/sites"
    assert site["json"]["ProcurementBU"] == "BU Brasil" and site["json"]["SupplierAddressId"] == 11
    assert site["json"]["SitePurposePayFlag"] is True
    assert atr["url"] == f"{BASE}/suppliers/300/child/sites/22/child/assignments"
    assert atr["json"] == {"ClientBU": "BU Brasil"}
    assert cont["json"]["FirstName"] == "Maria" and cont["json"]["AdministrativeContactFlag"] is True
    assert edit["metodo"] == "PATCH" and edit["url"] == f"{BASE}/suppliers/300/child/contacts/44"
    assert edit["json"] == {"PhoneNumber": "999990000"}


def test_site_exige_bu(monkeypatch):
    cliente, _ = _cliente(monkeypatch)
    with pytest.raises(ErroRPA, match="unidade_negocio"):
        cliente.criar_site(300, "SEM-BU")
    with pytest.raises(ErroRPA, match="fornecedor_id"):
        cliente.criar_endereco("", "X")


def test_conta_bancaria_e_vinculo(monkeypatch):
    cliente, sessao = _cliente(
        monkeypatch,
        RespostaFalsa({"BankAccountId": 555}, 201),
        RespostaFalsa({"items": [{"PayeeId": 77, "SupplierSiteIdentifier": None}], "hasMore": False}),
        RespostaFalsa({"PaymentInstrumentAssignmentId": 88}, 201),
    )
    cliente.criar_conta_bancaria(900, "123456", digito="7", banco_id=1001, agencia_id=2002)
    vinculo = cliente.vincular_conta_fornecedor(900, 555)

    conta, payee, atr = sessao.chamadas
    assert conta["url"] == f"{BASE}/externalBankAccounts"
    assert conta["json"]["BankAccountNumber"] == "123456" and conta["json"]["CheckDigits"] == "7"
    assert conta["json"]["BankIdentifier"] == 1001 and conta["json"]["BankBranchIdentifier"] == 2002
    assert conta["json"]["CurrencyCode"] == "BRL" and conta["json"]["CountryCode"] == "BR"
    assert conta["json"]["accountOwners"] == [{"AccountOwnerPartyIdentifier": 900, "PrimaryOwnerIndicator": "Y"}]
    assert payee["url"] == f"{BASE}/paymentsExternalPayees"
    assert payee["params"]["q"] == "PayeePartyIdentifier=900"
    assert atr["json"]["PaymentPartyId"] == 77 and atr["json"]["PaymentInstrumentId"] == 555
    assert atr["json"]["PaymentInstrumentType"] == "BANKACCOUNT"
    assert atr["json"]["PaymentFlow"] == "DISBURSEMENTS"
    assert vinculo["PaymentInstrumentAssignmentId"] == 88


def test_vincular_sem_beneficiario_da_erro_claro(monkeypatch):
    cliente, _ = _cliente(monkeypatch, RespostaFalsa({"items": [], "hasMore": False}))
    with pytest.raises(ErroRPA, match="beneficiário"):
        cliente.vincular_conta_fornecedor(900, 555, site_id=22)


def test_erro_da_oracle_vira_erro_rpa_com_detalhe(monkeypatch):
    erro_json = {"title": "Bad Request", "o:errorDetails": [{"detail": "Supplier já existe."}]}
    cliente, _ = _cliente(
        monkeypatch,
        RespostaFalsa(erro_json, 400),
        RespostaFalsa(status_code=400, texto="Attribute Foo is not valid."),
    )
    with pytest.raises(ErroRPA, match="HTTP 400 — Supplier já existe"):
        cliente.criar_fornecedor("ACME")
    with pytest.raises(ErroRPA, match="Attribute Foo is not valid"):
        cliente.criar_fornecedor("ACME")


def test_cadastro_completo_encadeia_ids(monkeypatch):
    cliente, sessao = _cliente(
        monkeypatch,
        RespostaFalsa({"SupplierId": 300, "SupplierPartyId": 900}, 201),
        RespostaFalsa({"SupplierAddressId": 11}, 201),
        RespostaFalsa({"SupplierSiteId": 22}, 201),
        RespostaFalsa({"AssignmentId": 33}, 201),
        RespostaFalsa({"SupplierContactId": 44}, 201),
        RespostaFalsa({"BankAccountId": 555}, 201),
        RespostaFalsa({"items": [{"PayeeId": 77}], "hasMore": False}),
        RespostaFalsa({"PaymentInstrumentAssignmentId": 88}, 201),
    )
    resultado = cliente.cadastrar_fornecedor_completo(
        fornecedor={"nome": "ACME"},
        endereco={"nome": "MATRIZ", "email": "a@acme.com"},
        site={"nome": "MATRIZ-SP", "unidade_negocio": "BU Brasil"},
        atribuicao={},
        contato={"nome": "Maria", "sobrenome": "Silva", "email": "m@acme.com"},
        conta={"numero_conta": "123", "banco_id": 1, "agencia_id": 2},
    )
    assert list(resultado) == ["fornecedor", "endereco", "site", "atribuicao", "contato", "conta", "vinculo"]
    assert sessao.chamadas[2]["json"]["SupplierAddressId"] == 11
    assert sessao.chamadas[3]["json"] == {"ClientBU": "BU Brasil"}
    assert sessao.chamadas[5]["json"]["accountOwners"][0]["AccountOwnerPartyIdentifier"] == 900


def test_cadastro_completo_informa_o_que_ja_criou(monkeypatch):
    cliente, _ = _cliente(
        monkeypatch,
        RespostaFalsa({"SupplierId": 300, "SupplierPartyId": 900}, 201),
        RespostaFalsa({"o:errorDetails": [{"detail": "CountryCode inválido"}]}, 400),
    )
    with pytest.raises(ErroRPA, match=r"já criado: fornecedor"):
        cliente.cadastrar_fornecedor_completo({"nome": "ACME"}, endereco={"nome": "X", "pais": "ZZ"})


def test_atalhos_e_export_lazy(monkeypatch):
    cliente, sessao = _cliente(monkeypatch, RespostaFalsa({"SupplierId": 1}, 201))
    assert oracle.oracle_criar_fornecedor("ACME", cliente=cliente)["SupplierId"] == 1

    import core.rpa as rpa

    assert rpa.ClienteOracle is oracle.ClienteOracle
    assert "oracle" in rpa.__all__ and "oracle_cadastrar_fornecedor_completo" in rpa.__all__
