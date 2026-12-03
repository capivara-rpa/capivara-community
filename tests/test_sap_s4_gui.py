"""Testes do SAP S/4HANA (Business Partner) e do SAP GUI Scripting — sem SAP real."""

import json
import sys

import pytest

from core.rpa import sap_gui, sap_s4
from core.tratador import ErroRPA

BASE = "https://s4.exemplo.com/sap/opu/odata/sap/API_BUSINESS_PARTNER"


# ------------------------------------------------------------------ S/4HANA
class RespostaFalsa:
    def __init__(self, dados=None, status_code=200, headers=None):
        self.dados = {} if dados is None else dados
        self.status_code = status_code
        self.ok = status_code < 400
        self.text = json.dumps(self.dados)
        self.content = self.text.encode()
        self.headers = headers or {}

    def json(self):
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


def _csrf(token="tok-csrf"):
    return RespostaFalsa({}, 200, {"x-csrf-token": token})


def _s4(monkeypatch, *respostas, **kwargs):
    sessao = SessaoFalsa(respostas)
    monkeypatch.setattr(sap_s4.requests, "Session", lambda: sessao)
    kwargs.setdefault("usuario", "COMM_USER")
    kwargs.setdefault("senha", "segredo")
    return sap_s4.ClienteS4(url="https://s4.exemplo.com/", mandante="100", **kwargs), sessao


def test_configuracao(monkeypatch):
    cliente, sessao = _s4(monkeypatch)
    assert cliente.api_url == BASE and sessao.auth == ("COMM_USER", "segredo")
    outro, sessao2 = _s4(monkeypatch, token="bearer-1", usuario=None, senha=None)
    assert sessao2.headers["Authorization"] == "Bearer bearer-1"
    monkeypatch.setattr(sap_s4, "SAP_S4_URL", "")
    with pytest.raises(ErroRPA, match="SAP_S4_URL"):
        sap_s4.ClienteS4()


def test_criar_fornecedor_deep_insert_com_csrf(monkeypatch):
    cliente, sessao = _s4(
        monkeypatch,
        _csrf(),
        RespostaFalsa({"d": {"BusinessPartner": "1000123", "Supplier": "1000123"}}, 201),
    )
    criado = cliente.criar_fornecedor(
        "ACME Ltda",
        cnpj="12.345.678/0001-90",
        inscricao_estadual="123.456.789.111",
        agrupamento="BPAB",
        endereco={
            "rua": "Av. Paulista",
            "numero": "1000",
            "cidade": "São Paulo",
            "uf": "SP",
            "cep": "01310100",
            "email": "fiscal@acme.com",
            "telefone": "1130000000",
        },
        banco={"banco": "34101234", "conta": "56789-0", "titular": "ACME Ltda"},
        empresa="1010",
        conta_conciliacao="21100000",
        org_compras="1010",
    )
    token, post = sessao.chamadas
    assert token["headers"] == {"x-csrf-token": "Fetch"} and token["params"]["sap-client"] == "100"
    assert post["metodo"] == "POST" and post["url"] == f"{BASE}/A_BusinessPartner"
    assert post["headers"]["x-csrf-token"] == "tok-csrf"
    corpo = post["json"]
    assert corpo["BusinessPartnerCategory"] == "2" and corpo["OrganizationBPName1"] == "ACME Ltda"
    assert corpo["BusinessPartnerGrouping"] == "BPAB" and corpo["SearchTerm1"] == "ACME LTDA"
    assert corpo["to_BusinessPartnerRole"] == [{"BusinessPartnerRole": "FLVN00"}, {"BusinessPartnerRole": "FLVN01"}]
    assert corpo["to_BusinessPartnerTax"] == [
        {"BPTaxType": "BR1", "BPTaxNumber": "12345678000190"},
        {"BPTaxType": "BR3", "BPTaxNumber": "123.456.789.111"},
    ]
    endereco = corpo["to_BusinessPartnerAddress"][0]
    assert endereco["PostalCode"] == "01310-100" and endereco["Country"] == "BR" and endereco["Region"] == "SP"
    assert endereco["to_EmailAddress"][0]["EmailAddress"] == "fiscal@acme.com"
    assert endereco["to_PhoneNumber"][0]["PhoneNumber"] == "1130000000"
    assert corpo["to_BusinessPartnerBank"] == [
        {
            "BankAccountHolderName": "ACME Ltda",
            "BankNumber": "34101234",
            "BankAccount": "56789-0",
            "BankCountryKey": "BR",
            "BankIdentification": "0001",
        }
    ]
    assert corpo["to_Supplier"] == {
        "to_SupplierCompany": [{"CompanyCode": "1010", "ReconciliationAccount": "21100000"}],
        "to_SupplierPurchasingOrg": [{"PurchasingOrganization": "1010", "PurchaseOrderCurrency": "BRL"}],
    }
    assert criado["BusinessPartner"] == "1000123"


def test_cliente_pessoa_fisica(monkeypatch):
    cliente, sessao = _s4(monkeypatch, _csrf(), RespostaFalsa({"d": {"BusinessPartner": "9"}}, 201))
    cliente.criar_cliente("Maria da Silva", cpf="123.456.789-09")
    corpo = sessao.chamadas[1]["json"]
    assert corpo["BusinessPartnerCategory"] == "1"
    assert corpo["FirstName"] == "Maria" and corpo["LastName"] == "da Silva"
    assert corpo["to_BusinessPartnerRole"][0]["BusinessPartnerRole"] == "FLCU00"
    assert corpo["to_BusinessPartnerTax"] == [{"BPTaxType": "BR2", "BPTaxNumber": "12345678909"}]


def test_edicoes_usam_patch_if_match_e_chaves_compostas(monkeypatch):
    cliente, sessao = _s4(monkeypatch, _csrf(), RespostaFalsa(), RespostaFalsa(), RespostaFalsa(), RespostaFalsa())
    cliente.editar_parceiro("1000123", nome_busca="ACME", bloqueado=False)
    cliente.editar_endereco("1000123", "22", cep="01310-100", email="ignorado@x.com")
    cliente.editar_conta_bancaria("1000123", "0001", conta="999")
    cliente.bloquear_fornecedor("1000123")
    _, parceiro, endereco, banco, fornecedor = sessao.chamadas
    assert parceiro["metodo"] == "PATCH" and parceiro["url"] == f"{BASE}/A_BusinessPartner('1000123')"
    assert parceiro["headers"]["If-Match"] == "*"
    assert parceiro["json"] == {"SearchTerm1": "ACME", "BusinessPartnerIsBlocked": False}
    assert endereco["url"] == f"{BASE}/A_BusinessPartnerAddress(BusinessPartner='1000123',AddressID='22')"
    assert endereco["json"] == {"PostalCode": "01310-100"}
    assert banco["url"] == f"{BASE}/A_BusinessPartnerBank(BusinessPartner='1000123',BankIdentification='0001')"
    assert fornecedor["json"] == {"PostingIsBlocked": True, "PurchasingIsBlocked": True}
    with pytest.raises(ErroRPA, match="Nada para atualizar"):
        cliente.editar_parceiro("1")


def test_adicionar_conta_escolhe_proximo_id(monkeypatch):
    cliente, sessao = _s4(
        monkeypatch,
        RespostaFalsa({"d": {"results": [{"BankIdentification": "0001"}, {"BankIdentification": "0002"}]}}),
        _csrf(),
        RespostaFalsa({"d": {"BankIdentification": "0003"}}, 201),
    )
    cliente.adicionar_conta_bancaria("1000123", banco="23700001", conta="1234")
    lista, _, post = sessao.chamadas
    assert lista["url"] == f"{BASE}/A_BusinessPartner('1000123')/to_BusinessPartnerBank"
    assert post["json"]["BankIdentification"] == "0003" and post["json"]["BusinessPartner"] == "1000123"
    with pytest.raises(ErroRPA, match="banco"):
        sap_s4.montar_banco({"conta": "1"})


def test_buscas(monkeypatch):
    cliente, sessao = _s4(
        monkeypatch,
        RespostaFalsa({"d": {"results": [{"BusinessPartner": "1"}]}}),
        RespostaFalsa({"d": {"results": [{"BusinessPartner": "7", "BPTaxType": "BR1"}]}}),
        RespostaFalsa({"d": {"BusinessPartner": "7"}}),
    )
    assert cliente.buscar_parceiros(nome="D'Ávila", fornecedor=True, limite=5) == [{"BusinessPartner": "1"}]
    params = sessao.chamadas[0]["params"]
    assert params["$filter"] == "substringof('D''Ávila', BusinessPartnerFullName) and Supplier ne ''"
    assert params["$top"] == 5 and params["$format"] == "json"
    assert cliente.buscar_parceiros(cnpj="12.345.678/0001-90") == [{"BusinessPartner": "7"}]
    assert sessao.chamadas[1]["params"]["$filter"] == "BPTaxType eq 'BR1' and BPTaxNumber eq '12345678000190'"
    assert sessao.chamadas[2]["url"] == f"{BASE}/A_BusinessPartner('7')"


def test_csrf_renova_quando_expira_e_erros(monkeypatch):
    erro = {"error": {"message": {"value": "Grupo BPAB inválido"}, "innererror": {"errordetails": [{"message": "Verifique o agrupamento"}]}}}
    cliente, sessao = _s4(
        monkeypatch,
        _csrf("velho"),
        RespostaFalsa({}, 403, {"x-csrf-token": "Required"}),
        _csrf("novo"),
        RespostaFalsa({}, 201),
        RespostaFalsa(erro, 400),
        RespostaFalsa({}, 200, {}),
    )
    cliente.adicionar_papel("1", "FLVN01")
    assert sessao.chamadas[3]["headers"]["x-csrf-token"] == "novo"
    assert sessao.chamadas[3]["url"] == f"{BASE}/A_BusinessPartner('1')/to_BusinessPartnerRole"
    with pytest.raises(ErroRPA, match="Grupo BPAB inválido | Verifique o agrupamento"):
        cliente.adicionar_imposto("1", "BR1", "12.345.678/0001-90")
    cliente._csrf = None
    with pytest.raises(ErroRPA, match="token CSRF"):
        cliente.token_csrf()


# ----------------------------------------------------------------- SAP GUI
class ElementoGui:
    def __init__(self, texto="", **attrs):
        self.text = texto
        self.Text = texto
        self.acoes = []
        for chave, valor in attrs.items():
            setattr(self, chave, valor)

    def press(self):
        self.acoes.append("press")

    def select(self):
        self.acoes.append("select")

    def sendVKey(self, codigo):
        self.acoes.append(("vkey", codigo))

    def setFocus(self):
        self.acoes.append("foco")

    def HardCopy(self, caminho, formato):
        from pathlib import Path

        Path(caminho).write_bytes(b"BMP")


class GridFalso(ElementoGui):
    def __init__(self, dados):
        super().__init__()
        self.dados = dados
        self.ColumnCount = len(dados[0])
        self.RowCount = len(dados)
        self.VisibleRowCount = 2
        self.firstVisibleRow = 0
        self.rolagens = []

    def ColumnOrder(self, indice):
        return list(self.dados[0])[indice]

    def GetCellValue(self, linha, coluna):
        if linha % 2 == 0:
            self.rolagens.append(self.firstVisibleRow)
        return self.dados[linha][coluna]


class SessaoGui:
    def __init__(self, elementos):
        self.elementos = elementos
        self.Busy = False
        self.Info = type("Info", (), {"Transaction": "XK03"})()

    def findById(self, id_campo, levantar=True):
        return self.elementos.get(id_campo)


@pytest.fixture
def gui():
    elementos = {
        "wnd[0]": ElementoGui("SAP Easy Access"),
        "wnd[0]/tbar[0]/okcd": ElementoGui(),
        "wnd[0]/sbar": ElementoGui("Fornecedor 100123 gravado", MessageType="S"),
        "wnd[0]/usr/txtRSYST-MANDT": ElementoGui(),
        "wnd[0]/usr/txtRSYST-BNAME": ElementoGui(),
        "wnd[0]/usr/pwdRSYST-BCODE": ElementoGui(),
        "wnd[0]/usr/txtRSYST-LANGU": ElementoGui(),
        "wnd[0]/usr/txtLFA1-NAME1": ElementoGui("  ACME Ltda "),
        "wnd[0]/usr/chkX": ElementoGui(selected=False),
        "wnd[0]/usr/btnSALVAR": ElementoGui(),
        "wnd[0]/usr/cmbTIPO": ElementoGui(key=""),
        "grid": GridFalso([{"LIFNR": "1", "NAME1": "A"}, {"LIFNR": "2", "NAME1": "B"}, {"LIFNR": "3", "NAME1": "C"}]),
    }
    return sap_gui.SapGui(sessao=SessaoGui(elementos)), elementos


def test_gui_login_transacao_e_campos(gui):
    sap, el = gui
    sap.login("100", "USUARIO", "senha", "PT")
    assert el["wnd[0]/usr/txtRSYST-MANDT"].text == "100" and el["wnd[0]/usr/pwdRSYST-BCODE"].text == "senha"
    assert ("vkey", 0) in el["wnd[0]"].acoes
    sap.abrir_transacao("XK03")
    assert el["wnd[0]/tbar[0]/okcd"].text == "/nXK03"
    sap.abrir_transacao("/nex")
    assert el["wnd[0]/tbar[0]/okcd"].text == "/nex"
    assert sap.ler("wnd[0]/usr/txtLFA1-NAME1") == "ACME Ltda"
    sap.preencher_varios({"wnd[0]/usr/txtLFA1-NAME1": "Novo", "wnd[0]/usr/chkX": True})
    assert el["wnd[0]/usr/txtLFA1-NAME1"].text == "Novo" and el["wnd[0]/usr/chkX"].selected is True
    sap.clicar("wnd[0]/usr/btnSALVAR")
    sap.selecionar_combo("wnd[0]/usr/cmbTIPO", "02")
    sap.executar()
    sap.salvar()
    assert el["wnd[0]/usr/btnSALVAR"].acoes == ["press"] and el["wnd[0]/usr/cmbTIPO"].key == "02"
    assert ("vkey", 8) in el["wnd[0]"].acoes and ("vkey", 11) in el["wnd[0]"].acoes
    assert sap.transacao_atual() == "XK03"


def test_gui_status_e_erros(gui):
    sap, el = gui
    assert sap.verificar_status() == {"tipo": "S", "descricao": "sucesso", "texto": "Fornecedor 100123 gravado"}
    el["wnd[0]/sbar"] = ElementoGui("Fornecedor não existe", MessageType="E")
    with pytest.raises(ErroRPA, match="erro — Fornecedor não existe"):
        sap.verificar_status()
    with pytest.raises(ErroRPA, match="login recusado"):
        sap.login("100", "U", "S")
    with pytest.raises(ErroRPA, match="não encontrado"):
        sap.ler("wnd[0]/usr/txtNAO_EXISTE")
    with pytest.raises(ErroRPA, match="Tecla desconhecida"):
        sap.tecla("f99")
    assert not sap.existe("wnd[1]") and sap.fechar_popups() == 0
    with pytest.raises(ErroRPA, match="não conectado"):
        sap_gui.SapGui().ler("x")


def test_gui_grid_e_print(gui, tmp_path):
    sap, el = gui
    linhas = sap.ler_grid("grid")
    assert linhas == [{"LIFNR": "1", "NAME1": "A"}, {"LIFNR": "2", "NAME1": "B"}, {"LIFNR": "3", "NAME1": "C"}]
    assert sorted(set(el["grid"].rolagens)) == [0, 2]  # rolou para carregar o 2º bloco
    assert sap.ler_grid("grid", colunas=["NAME1"], limite=1) == [{"NAME1": "A"}]
    assert sap.capturar_tela(tmp_path / "tela.bmp").read_bytes() == b"BMP"


def test_gui_conectar_fora_do_windows(monkeypatch):
    monkeypatch.setattr(sys, "platform", "darwin")
    with pytest.raises(ErroRPA, match="Windows"):
        sap_gui.SapGui().conectar("PRD")


def test_exports_lazy():
    import core.rpa as rpa

    assert rpa.ClienteS4 is sap_s4.ClienteS4 and rpa.SapGui is sap_gui.SapGui
    assert {"sap_s4", "sap_gui"} <= set(rpa.__all__)
