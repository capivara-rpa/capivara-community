"""Testes dos comandos PushinPay — sem rede."""

import base64
import json

import pytest

from core.rpa import pushinpay
from core.tratador import ErroRPA

URL = pushinpay.URL_PRODUCAO
ID = "9c29870c-9f69-4bb6-90d3-2dce9453bb45"


class RespostaFalsa:
    def __init__(self, dados=None, status_code=200, conteudo=None):
        self.dados = {} if dados is None else dados
        self.status_code = status_code
        self.ok = status_code < 400
        self.text = json.dumps(self.dados)
        self.content = conteudo if conteudo is not None else self.text.encode()

    def json(self):
        return self.dados


class SessaoFalsa:
    def __init__(self, respostas):
        self.headers = {}
        self.respostas = list(respostas)
        self.chamadas = []

    def request(self, metodo, url, **kwargs):
        self.chamadas.append({"metodo": metodo, "url": url, **kwargs})
        return self.respostas.pop(0)


class Relogio:
    def __init__(self):
        self.agora = 1000.0
        self.dormidas = []

    def monotonic(self):
        return self.agora

    def sleep(self, segundos):
        self.dormidas.append(round(segundos))
        self.agora += segundos

    def perf_counter(self):
        return self.agora


@pytest.fixture
def relogio(monkeypatch):
    falso = Relogio()
    monkeypatch.setattr(pushinpay.time, "monotonic", falso.monotonic)
    monkeypatch.setattr(pushinpay.time, "sleep", falso.sleep)
    monkeypatch.setattr(pushinpay.time, "perf_counter", falso.perf_counter)
    return falso


def _cliente(monkeypatch, *respostas, **kwargs):
    sessao = SessaoFalsa(respostas)
    monkeypatch.setattr(pushinpay.requests, "Session", lambda: sessao)
    kwargs.setdefault("token", "tok-123")
    return pushinpay.ClientePushinPay(**kwargs), sessao


def test_configuracao_token_e_sandbox(monkeypatch):
    cliente, sessao = _cliente(monkeypatch)
    assert cliente.url == URL
    assert sessao.headers["Authorization"] == "Bearer tok-123" and sessao.headers["Accept"] == "application/json"
    sandbox, _ = _cliente(monkeypatch, sandbox=True)
    assert sandbox.url == pushinpay.URL_SANDBOX
    monkeypatch.setattr(pushinpay, "PUSHINPAY_TOKEN", "")
    with pytest.raises(ErroRPA, match="PUSHINPAY_TOKEN"):
        pushinpay.ClientePushinPay()


@pytest.mark.parametrize(
    "valor,centavos",
    [(10, 1000), ("R$ 25,90", 2590), (0.5, 50), ("1.234,56", 123456), (19.999, 2000)],
)
def test_para_centavos(valor, centavos):
    assert pushinpay.para_centavos(valor) == centavos


def test_para_centavos_inteiro_e_reais():
    assert pushinpay.para_centavos(1000, ja_em_centavos=True) == 1000
    with pytest.raises(ErroRPA, match="inteiro"):
        pushinpay.para_centavos(10.5, ja_em_centavos=True)
    assert pushinpay.para_reais("3634") == 36.34 and pushinpay.para_reais(None) == 0.0


def test_criar_cobranca_converte_reais_e_split(monkeypatch):
    resposta = {"id": ID, "status": "created", "value": 2590, "qr_code": "000201...", "qr_code_base64": "x"}
    cliente, sessao = _cliente(monkeypatch, RespostaFalsa(resposta))
    cobranca = cliente.criar_cobranca_pix(
        "R$ 25,90",
        descricao="Pedido 123",
        webhook_url="https://meusite.com/pix",
        split=[{"conta": "conta-uuid", "valor": 5}],
    )
    chamada = sessao.chamadas[0]
    assert chamada["metodo"] == "POST" and chamada["url"] == f"{URL}/api/pix/cashIn"
    assert chamada["json"] == {
        "value": 2590,
        "description": "Pedido 123",
        "webhook_url": "https://meusite.com/pix",
        "split_rules": [{"value": 500, "account_id": "conta-uuid"}],
    }
    assert chamada["headers"]["Content-Type"] == "application/json"
    assert cobranca["valor_reais"] == 25.9


def test_cobranca_valida_minimo_e_split(monkeypatch):
    cliente, sessao = _cliente(monkeypatch)
    with pytest.raises(ErroRPA, match="R\\$ 0,50"):
        cliente.criar_cobranca_pix(0.49)
    with pytest.raises(ErroRPA, match="soma do split"):
        cliente.criar_cobranca_pix(10, split=[{"account_id": "a", "value": 1001}])
    with pytest.raises(ErroRPA, match="conta"):
        cliente.criar_cobranca_pix(10, split=[{"valor": 1}])
    assert sessao.chamadas == []


def test_sem_webhook_nao_envia_campo(monkeypatch):
    cliente, sessao = _cliente(monkeypatch, RespostaFalsa({"id": ID, "value": 50}))
    cliente.criar_cobranca_pix(50, valor_em_centavos=True)
    assert sessao.chamadas[0]["json"] == {"value": 50}


def test_consultar_respeita_um_minuto_por_transacao(monkeypatch, relogio):
    cliente, sessao = _cliente(
        monkeypatch,
        RespostaFalsa({"id": ID, "status": "created", "value": 1000, "fee": 35, "total": 965}),
        RespostaFalsa({"id": ID, "status": "paid", "value": 1000}),
    )
    primeira = cliente.consultar_transacao(ID)
    relogio.agora += 20
    segunda = cliente.consultar_transacao(ID)
    assert relogio.dormidas == [40]
    assert primeira["taxa_reais"] == 0.35 and primeira["total_reais"] == 9.65
    assert segunda["status"] == "paid"
    assert sessao.chamadas[0]["url"] == f"{URL}/api/transactions/{ID}"


def test_consulta_nao_encontrada(monkeypatch, relogio):
    cliente, _ = _cliente(monkeypatch, RespostaFalsa([], 404), RespostaFalsa([]))
    with pytest.raises(ErroRPA, match="não encontrad"):
        cliente.consultar_transacao(ID)
    with pytest.raises(ErroRPA, match="não encontrada"):
        cliente.consultar_transacao("outro-id")
    with pytest.raises(ErroRPA, match="id da transação"):
        cliente.consultar_transacao("")


def test_aguardar_pagamento(monkeypatch, relogio):
    cliente, sessao = _cliente(
        monkeypatch,
        RespostaFalsa({"id": ID, "status": "created", "value": 1000}),
        RespostaFalsa({"id": ID, "status": "created", "value": 1000}),
        RespostaFalsa({"id": ID, "status": "paid", "value": 1000}),
    )
    pago = cliente.aguardar_pagamento(ID, tempo_max=600, intervalo=10)  # intervalo sobe para 60s
    assert pago["status"] == "paid" and len(sessao.chamadas) == 3
    assert relogio.dormidas == [60, 60]


def test_aguardar_pagamento_estoura_tempo(monkeypatch, relogio):
    cliente, _ = _cliente(monkeypatch, *[RespostaFalsa({"id": ID, "status": "created"}) for _ in range(5)])
    with pytest.raises(ErroRPA, match="ainda 'created'"):
        cliente.aguardar_pagamento(ID, tempo_max=150)


def test_reembolso_saque_e_saldo(monkeypatch):
    cliente, sessao = _cliente(
        monkeypatch,
        RespostaFalsa({"id": ID, "status": "canceled", "value": 1000}),
        RespostaFalsa({"id": "s1", "status": "created", "value": 5000}),
        RespostaFalsa({"amount": 65439, "blocked_balance": "3634"}),
    )
    cliente.reembolsar(ID)
    cliente.sacar_pix(50, "123.456.789-09", cpf_cnpj_recebedor="123.456.789-09")
    saldo = cliente.consultar_saldo()
    reembolso, saque, chamada_saldo = sessao.chamadas
    assert reembolso["metodo"] == "POST" and reembolso["url"] == f"{URL}/api/transactions/{ID}/refund"
    assert saque["json"] == {
        "value": 5000,
        "pix_key": "123.456.789-09",
        "pix_key_type": "national_registration",
        "receiver_national_registration": "12345678909",
    }
    assert chamada_saldo["url"] == f"{URL}/api/balance"
    assert saldo["disponivel_reais"] == 654.39 and saldo["bloqueado_reais"] == 36.34


def test_saque_minimo(monkeypatch):
    cliente, _ = _cliente(monkeypatch)
    with pytest.raises(ErroRPA, match="R\\$ 1,00"):
        cliente.sacar_pix(0.99, "chave")
    with pytest.raises(ErroRPA, match="chave PIX"):
        cliente.sacar_pix(10, " ")


def test_assinatura(monkeypatch):
    cliente, sessao = _cliente(monkeypatch, RespostaFalsa({"id": "a1", "value": 2990}), RespostaFalsa([]), RespostaFalsa({}))
    cliente.criar_assinatura(
        29.90,
        "https://meusite.com/assinatura",
        frequencia="trimestral",
        valor_promocional=9.90,
        nome="Plano VIP",
        comentario="c" * 40,
        cliente={"name": "Ana", "document": {"type": "cpf", "number": "12345678909"}},
        split=[{"conta": "c1", "valor": 5, "escopo": "primeira"}],
    )
    corpo = sessao.chamadas[0]["json"]
    assert sessao.chamadas[0]["url"] == f"{URL}/api/pix/cashIn/subscription"
    assert corpo["value"] == 2990 and corpo["promo_value"] == 990 and corpo["frequency"] == 6
    assert corpo["pix_recurring_retry_policy"] == 2 and len(corpo["comment"]) == 30
    assert corpo["split_rules"] == [{"value": 500, "account_id": "c1", "recurrence_scope": "first_paid_occurrence"}]
    cliente.listar_assinaturas()
    cliente.cancelar_assinatura("a1")
    assert sessao.chamadas[2]["metodo"] == "DELETE"
    assert sessao.chamadas[2]["url"] == f"{URL}/api/pix/cashIn/subscription/a1/cancel"


def test_assinatura_valida_regras(monkeypatch):
    cliente, _ = _cliente(monkeypatch)
    with pytest.raises(ErroRPA, match="webhook_url"):
        cliente.criar_assinatura(10, "")
    with pytest.raises(ErroRPA, match="Frequência"):
        cliente.criar_assinatura(10, "https://x.com", frequencia="diaria")
    with pytest.raises(ErroRPA, match="promocional"):
        cliente.criar_assinatura(10, "https://x.com", valor_promocional=10)


def test_boleto_conta_e_infracoes(monkeypatch, tmp_path):
    cliente, sessao = _cliente(
        monkeypatch,
        RespostaFalsa({"id": "b1"}),
        RespostaFalsa({}),
        RespostaFalsa([]),
        RespostaFalsa({}),
        RespostaFalsa(conteudo=b"%PDF-1.4"),
        RespostaFalsa({}),
        RespostaFalsa({"name": "Fulano", "id": "c1"}),
        RespostaFalsa({}),
        RespostaFalsa([]),
    )
    cliente.criar_boleto({"value": 1000})
    cliente.consultar_boleto("b1")
    cliente.boletos_por_periodo(start_date="2026-12-01")
    cliente.dados_boleto(ID)
    pdf = cliente.baixar_pdf_boleto(ID, tmp_path / "boleto.pdf")
    cliente.cancelar_boleto("b1")
    assert cliente.obter_conta("c1")["name"] == "Fulano"
    cliente.infracao_da_transacao(ID)
    cliente.listar_infracoes()
    rotas = [(c["metodo"], c["url"].removeprefix(URL)) for c in sessao.chamadas]
    assert rotas == [
        ("POST", "/api/transactions/bankslip"),
        ("GET", "/api/transactions/bankslip/show/b1"),
        ("GET", "/api/transactions/bankslip/period"),
        ("GET", f"/api/transactions/{ID}/boleto"),
        ("GET", f"/api/transactions/{ID}/boleto/pdf"),
        ("POST", "/api/transactions/bankslip/b1/void"),
        ("GET", "/api/accounts/search"),
        ("GET", f"/api/transactions/{ID}/infraction"),
        ("GET", "/api/infractions"),
    ]
    assert sessao.chamadas[2]["params"] == {"start_date": "2026-12-01"}
    assert sessao.chamadas[6]["params"] == {"id": "c1"}
    assert pdf.read_bytes() == b"%PDF-1.4"


def test_erros_da_api(monkeypatch):
    cliente, _ = _cliente(
        monkeypatch,
        RespostaFalsa({"message": "IP não configurado"}, 401),
        RespostaFalsa({"errors": {"value": ["O valor máximo é 1000"]}}, 422),
    )
    with pytest.raises(ErroRPA, match="HTTP 401 — IP não configurado"):
        cliente.consultar_saldo()
    with pytest.raises(ErroRPA, match="valor máximo"):
        cliente.criar_cobranca_pix(5000)


def test_salvar_qr_code(tmp_path):
    png = base64.b64encode(b"\x89PNG teste").decode()
    caminho = pushinpay.ClientePushinPay.salvar_qr_code({"qr_code_base64": f"data:image/png;base64,{png}"}, tmp_path / "qr.png")
    assert caminho.read_bytes() == b"\x89PNG teste"
    with pytest.raises(ErroRPA):
        pushinpay.ClientePushinPay.salvar_qr_code({}, tmp_path / "x.png")


def test_webhook():
    assert pushinpay.validar_webhook({"X-Capivara": "segredo"}, "x-capivara", "segredo")
    assert not pushinpay.validar_webhook({"X-Capivara": "outro"}, "X-Capivara", "segredo")
    assert not pushinpay.validar_webhook({}, "X-Capivara", "")
    aviso = pushinpay.ler_webhook(
        {"id": ID, "value": 1000, "status": "paid", "end_to_end_id": "E1", "payer_name": "Ana", "subscription_id": "s1"}
    )
    assert aviso["pago"] and aviso["valor_reais"] == 10.0 and aviso["pagador_nome"] == "Ana"
    assert aviso["assinatura_id"] == "s1"
    with pytest.raises(ErroRPA):
        pushinpay.ler_webhook({"status": "paid"})
    assert "processadora de pagamentos" in pushinpay.AVISO_PROCESSADORA


def test_export_lazy():
    import core.rpa as rpa

    assert rpa.ClientePushinPay is pushinpay.ClientePushinPay
    assert "pushinpay" in rpa.__all__
