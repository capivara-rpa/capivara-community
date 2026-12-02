"""Testes do licenciamento local da Lagoa (plano Free + cache/grace)."""

from __future__ import annotations

import io
from datetime import datetime, timedelta
from urllib import error

import pytest

from core.control_room import banco, licenca, servico


def _texto(momento: datetime) -> str:
    return momento.strftime("%Y-%m-%d %H:%M:%S")


def _ontem() -> str:
    return _texto(datetime.now() - timedelta(days=1))


def _daqui_a(dias: int) -> str:
    return _texto(datetime.now() + timedelta(days=dias))


def test_free_limita_uma_maquina():
    licenca.definir_chave("")

    atual = licenca.status()
    assert atual["plano"] == "free"
    assert atual["plano_rotulo"] == "Free"
    assert atual["limite_maquinas"] == 1
    assert atual["pode_cadastrar"] is True
    assert atual["instalacao_id"]

    servico.registrar_maquina("maq-01")
    # Re-registrar a mesma máquina (heartbeat) continua permitido.
    servico.registrar_maquina("maq-01")

    with pytest.raises(ValueError, match="Free"):
        servico.registrar_maquina("maq-02")
    with pytest.raises(ValueError):
        servico.cadastrar_maquina("maq-03")

    assert licenca.status()["maquinas_usadas"] == 1
    assert licenca.status()["pode_cadastrar"] is False

    servico.apagar_maquina("maq-01")
    servico.cadastrar_maquina("maq-03")
    assert licenca.status()["maquinas_usadas"] == 1


def test_planos_e_limites():
    esperado = {"free": 1, "starter": 2, "pro": 5, "premium": None}
    for plano, limite in esperado.items():
        licenca.aplicar_resposta({"plano": plano})
        atual = licenca.status()
        assert atual["plano"] == plano
        assert atual["limite_maquinas"] == limite


def test_plano_desconhecido_cai_no_free():
    licenca.aplicar_resposta({"plano": "enterprise-mega"})
    atual = licenca.status()
    assert atual["plano"] == "free"
    assert atual["limite_maquinas"] == 1


def test_limite_customizado_da_resposta():
    licenca.aplicar_resposta({"plano": "pro", "limite_maquinas": 12})
    assert licenca.status()["limite_maquinas"] == 12


def test_grace_mantem_plano_quando_servidor_falha():
    licenca.aplicar_resposta({"plano": "pro", "token": "tok"})
    banco.atualizar_licenca({"ultimo_erro": "sem rede"})

    atual = licenca.status()
    assert atual["plano"] == "pro"
    assert atual["em_grace"] is True


def test_grace_vencido_volta_ao_free():
    licenca.aplicar_resposta({"plano": "pro", "token": "tok"})
    banco.atualizar_licenca(
        {"ultimo_erro": "sem rede", "grace_ate": _texto(datetime.now() - timedelta(minutes=1))}
    )

    atual = licenca.status()
    assert atual["plano"] == "free"
    assert atual["limite_maquinas"] == 1
    assert "Free" in (atual["motivo"] or "")


def test_licenca_expirada_volta_ao_free():
    licenca.aplicar_resposta({"plano": "starter", "expira_em": _ontem()})
    atual = licenca.status()
    assert atual["plano"] == "free"
    assert "expirada" in (atual["motivo"] or "").lower()


def test_sem_url_nao_chama_rede(monkeypatch):
    monkeypatch.setattr(licenca, "LICENCA_URL", "")
    chamadas: list[int] = []
    monkeypatch.setattr(licenca, "_post_json", lambda *a, **k: chamadas.append(1) or {})

    licenca.verificar(force=True)
    assert chamadas == []


def test_verificar_ativa_chave_e_depois_revalida(monkeypatch):
    monkeypatch.setattr(licenca, "LICENCA_URL", "https://licencas.test")
    licenca.definir_chave("CHAVE-ABC")

    chamadas: list[tuple[str, dict, str | None]] = []

    def falso(url, dados, token=None):
        chamadas.append((url, dados, token))
        return {
            "plano": "starter",
            "limite_maquinas": 2,
            "token": "token-central",
            "tenant": "Empresa X",
        }

    monkeypatch.setattr(licenca, "_post_json", falso)
    atual = licenca.verificar(force=True)
    assert atual["plano"] == "starter"
    assert atual["tenant"] == "Empresa X"
    assert chamadas[0][0] == "https://licencas.test/ativar"
    assert chamadas[0][1]["chave"] == "CHAVE-ABC"
    assert chamadas[0][2] is None

    licenca.verificar(force=True)
    assert chamadas[1][0] == "https://licencas.test/verificar"
    assert chamadas[1][2] == "token-central"


def test_verificar_nao_repete_dentro_do_intervalo(monkeypatch):
    monkeypatch.setattr(licenca, "LICENCA_URL", "https://licencas.test")
    licenca.aplicar_resposta({"plano": "pro", "token": "tok"})
    chamadas: list[int] = []
    monkeypatch.setattr(licenca, "_post_json", lambda *a, **k: chamadas.append(1) or {})

    licenca.verificar()
    assert chamadas == []


def test_erro_http_mantem_cache_e_registra_erro(monkeypatch):
    monkeypatch.setattr(licenca, "LICENCA_URL", "https://licencas.test")
    licenca.aplicar_resposta({"plano": "pro", "token": "tok"})

    def falha(url, dados, token=None):
        raise error.HTTPError(url, 402, "Pagamento", {}, io.BytesIO(b'{"erro": "sem pagamento"}'))

    monkeypatch.setattr(licenca, "_post_json", falha)
    atual = licenca.verificar(force=True)
    assert atual["plano"] == "pro"
    assert atual["em_grace"] is True
    assert "HTTP 402" in (atual["ultimo_erro"] or "")


def test_sem_rede_mantem_cache(monkeypatch):
    monkeypatch.setattr(licenca, "LICENCA_URL", "https://licencas.test")
    licenca.aplicar_resposta({"plano": "starter", "token": "tok"})

    def sem_rede(url, dados, token=None):
        raise error.URLError("sem rede")

    monkeypatch.setattr(licenca, "_post_json", sem_rede)
    atual = licenca.verificar(force=True)
    assert atual["plano"] == "starter"
    assert "servidor de licenças" in (atual["ultimo_erro"] or "")


def test_remover_chave_volta_ao_free():
    licenca.aplicar_resposta({"plano": "premium"})
    assert licenca.status()["plano"] == "premium"

    licenca.definir_chave("")
    atual = licenca.status()
    assert atual["plano"] == "free"
    assert atual["limite_maquinas"] == 1


def test_painel_inclui_licenca():
    painel = servico.montar_painel()
    assert painel["licenca"]["plano"] in {"free", "starter", "pro", "premium"}
    assert "pode_cadastrar" in painel["licenca"]


def test_rota_de_licenca_exige_permissao_de_sistema(monkeypatch):
    from core.control_room import servidor as servidor_orq

    assert servidor_orq._permissao_da_rota("POST", "/api/orq/licenca") == "sistema.configurar"
    assert (
        servidor_orq._permissao_da_rota("POST", "/api/orq/licenca/verificar")
        == "sistema.configurar"
    )
    monkeypatch.setattr(servidor_orq, "LAGOA_AUTH", True)
    assert servidor_orq._exige_sessao("GET", "/api/orq/licenca") is True


def test_verificador_nao_sobe_sem_url(monkeypatch):
    monkeypatch.setattr(licenca, "LICENCA_URL", "")
    antes = {t.name for t in __import__("threading").enumerate()}
    licenca.iniciar_verificador()
    depois = {t.name for t in __import__("threading").enumerate()}
    assert "verificador-licenca" not in (depois - antes)


def test_cadastro_de_maquina_bloqueado_pelo_plano_responde_403():
    from core.control_room import servidor as servidor_orq

    licenca.definir_chave("")
    servico.cadastrar_maquina("lic-maq-01")

    manipulador = servidor_orq.ManipuladorControlRoom.__new__(
        servidor_orq.ManipuladorControlRoom
    )
    respostas: list[tuple[int, dict]] = []
    manipulador._json = lambda codigo, dados: respostas.append((codigo, dados))

    manipulador._criar_maquina({"nome": "lic-maq-02"})

    codigo, dados = respostas[0]
    assert codigo == 403
    assert "Free" in dados["erro"]
    assert dados["licenca"]["plano"] == "free"
