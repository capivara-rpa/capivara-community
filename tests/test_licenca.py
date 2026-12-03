"""Licenciamento da Lagoa: Free local + licença paga com token assinado."""

from __future__ import annotations

import io
from datetime import datetime, timedelta
from urllib import error

import pytest
from apoio_licenca import resposta
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from core.control_room import banco, licenca, licenca_token, servico


def _texto(momento: datetime) -> str:
    return momento.strftime("%Y-%m-%d %H:%M:%S")


def _ontem() -> str:
    return (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")


# ----------------------------------------------------------------------
# Free
# ----------------------------------------------------------------------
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


# ----------------------------------------------------------------------
# Planos e limites (do token assinado)
# ----------------------------------------------------------------------
def test_planos_e_limites():
    esperado = {"free": 1, "starter": 2, "pro": 10, "business": None}
    for plano, limite in esperado.items():
        licenca.aplicar_resposta(resposta(plano))
        atual = licenca.status()
        assert atual["plano"] == plano
        assert atual["limite_maquinas"] == limite
    assert licenca.status()["plano_rotulo"] == "Business"


def test_premium_antigo_vira_business():
    licenca.aplicar_resposta(resposta("premium", limite=None))
    atual = licenca.status()
    assert atual["plano"] == "business" and atual["limite_maquinas"] is None


def test_plano_desconhecido_cai_no_free():
    licenca.aplicar_resposta(resposta("enterprise-mega", limite=50))
    atual = licenca.status()
    assert atual["plano"] == "free"
    assert atual["limite_maquinas"] == 1


def test_limite_personalizado_vem_do_token():
    licenca.aplicar_resposta(resposta("pro", limite=12))
    assert licenca.status()["limite_maquinas"] == 12


def test_tenant_e_validade_vem_do_token():
    licenca.aplicar_resposta(resposta("pro", tenant="Empresa X", expira_em="2099-12-31"))
    atual = licenca.status()
    assert atual["tenant"] == "Empresa X" and atual["expira_em"] == "2099-12-31"


# ----------------------------------------------------------------------
# Segurança do token (Fase 2)
# ----------------------------------------------------------------------
def test_resposta_sem_token_e_recusada():
    with pytest.raises(ValueError, match="assinatura"):
        licenca.aplicar_resposta({"plano": "business", "limite_maquinas": None})


def test_token_assinado_por_outra_chave_e_recusado():
    impostor = Ed25519PrivateKey.generate()
    with pytest.raises(ValueError):
        licenca.aplicar_resposta(resposta("business", chave_privada=impostor))


def test_token_de_outra_instalacao_e_recusado():
    with pytest.raises(ValueError):
        licenca.aplicar_resposta(resposta("business", inst="outra-lagoa"))


def test_editar_o_banco_local_nao_libera_maquinas():
    licenca.aplicar_resposta(resposta("starter"))
    # alguém edita o SQLite para ganhar Business ilimitado...
    banco.atualizar_licenca({"plano": "business", "limite_maquinas": None})
    atual = licenca.status()
    # ...mas o token assinado continua dizendo Starter/2
    assert atual["plano"] == "starter" and atual["limite_maquinas"] == 2


def test_trocar_o_token_por_lixo_volta_ao_free():
    licenca.aplicar_resposta(resposta("business"))
    banco.atualizar_licenca({"token": "capi1.eyJwbGFubyI6ImJ1c2luZXNzIn0.xxxx"})
    atual = licenca.status()
    assert atual["plano"] == "free" and atual["limite_maquinas"] == 1
    assert "assinatura" in (atual["motivo"] or "")


def test_plano_pago_sem_token_volta_ao_free():
    banco.atualizar_licenca({"plano": "business", "limite_maquinas": None, "token": None})
    assert licenca.status()["plano"] == "free"


def test_token_vencido_volta_ao_free_mesmo_sem_erro_registrado():
    passado = _texto(datetime.now() - timedelta(minutes=1))
    licenca.aplicar_resposta(resposta("pro", valido_ate=passado))
    atual = licenca.status()
    assert atual["plano"] == "free"
    assert "Sem contato" in (atual["motivo"] or "")


def test_ler_token_confere_assinatura():
    token = resposta("pro")["token"]
    assert licenca_token.ler(token)["plano"] == "pro"
    assert licenca_token.ler(token + "x") is None
    assert licenca_token.ler("nao-e-token") is None
    assert licenca_token.ler(None) is None


def test_chave_publica_oficial_embutida():
    import base64

    assert len(base64.b64decode(licenca_token.CHAVE_PUBLICA_CAPIVARA)) == 32


# ----------------------------------------------------------------------
# Validade, grace e expiração
# ----------------------------------------------------------------------
def test_grace_mantem_plano_quando_servidor_falha():
    licenca.aplicar_resposta(resposta("pro"))
    banco.atualizar_licenca({"ultimo_erro": "sem rede"})

    atual = licenca.status()
    assert atual["plano"] == "pro"
    assert atual["em_grace"] is True


def test_grace_vencido_volta_ao_free():
    licenca.aplicar_resposta(resposta("pro"))
    banco.atualizar_licenca(
        {"ultimo_erro": "sem rede", "grace_ate": _texto(datetime.now() - timedelta(minutes=1))}
    )

    atual = licenca.status()
    assert atual["plano"] == "free"
    assert atual["limite_maquinas"] == 1
    assert "Free" in (atual["motivo"] or "")


def test_licenca_expirada_volta_ao_free():
    licenca.aplicar_resposta(resposta("starter", expira_em=_ontem()))
    atual = licenca.status()
    assert atual["plano"] == "free"
    assert "expirada" in (atual["motivo"] or "").lower()


def test_validade_vale_ate_o_fim_do_dia():
    hoje = datetime.now().strftime("%Y-%m-%d")
    licenca.aplicar_resposta(resposta("starter", expira_em=hoje))
    assert licenca.status()["plano"] == "starter"


# ----------------------------------------------------------------------
# Comunicação com o servidor central
# ----------------------------------------------------------------------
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
    respostas = [resposta("starter", tenant="Empresa X"), resposta("pro", tenant="Empresa X")]

    def falso(url, dados, token=None):
        chamadas.append((url, dados, token))
        return respostas[len(chamadas) - 1]

    monkeypatch.setattr(licenca, "_post_json", falso)
    atual = licenca.verificar(force=True)
    assert atual["plano"] == "starter"
    assert atual["tenant"] == "Empresa X"
    assert chamadas[0][0] == "https://licencas.test/ativar"
    assert chamadas[0][1]["chave"] == "CHAVE-ABC"
    assert chamadas[0][2] is None

    # upgrade no painel central chega no /verificar, com o token como Bearer
    atual = licenca.verificar(force=True)
    assert chamadas[1][0] == "https://licencas.test/verificar"
    assert chamadas[1][2] == respostas[0]["token"]
    assert atual["plano"] == "pro"


def test_revogacao_no_servidor_volta_ao_free(monkeypatch):
    monkeypatch.setattr(licenca, "LICENCA_URL", "https://licencas.test")
    licenca.aplicar_resposta(resposta("business"))
    revogada = resposta("free", limite=1, motivo="Licença revogada; a Lagoa voltou ao Free.")
    monkeypatch.setattr(licenca, "_post_json", lambda *a, **k: revogada)
    atual = licenca.verificar(force=True)
    assert atual["plano"] == "free" and atual["limite_maquinas"] == 1


def test_resposta_invalida_do_servidor_mantem_cache(monkeypatch):
    monkeypatch.setattr(licenca, "LICENCA_URL", "https://licencas.test")
    licenca.aplicar_resposta(resposta("pro"))
    impostor = resposta("business", chave_privada=Ed25519PrivateKey.generate())
    monkeypatch.setattr(licenca, "_post_json", lambda *a, **k: impostor)
    atual = licenca.verificar(force=True)
    assert atual["plano"] == "pro"
    assert "inválida" in (atual["ultimo_erro"] or "")


def test_verificar_nao_repete_dentro_do_intervalo(monkeypatch):
    monkeypatch.setattr(licenca, "LICENCA_URL", "https://licencas.test")
    licenca.aplicar_resposta(resposta("pro"))
    chamadas: list[int] = []
    monkeypatch.setattr(licenca, "_post_json", lambda *a, **k: chamadas.append(1) or {})

    licenca.verificar()
    assert chamadas == []


def test_erro_http_mantem_cache_e_registra_erro(monkeypatch):
    monkeypatch.setattr(licenca, "LICENCA_URL", "https://licencas.test")
    licenca.aplicar_resposta(resposta("pro"))

    def falha(url, dados, token=None):
        raise error.HTTPError(url, 402, "Pagamento", {}, io.BytesIO(b'{"erro": "sem pagamento"}'))

    monkeypatch.setattr(licenca, "_post_json", falha)
    atual = licenca.verificar(force=True)
    assert atual["plano"] == "pro"
    assert atual["em_grace"] is True
    assert "HTTP 402" in (atual["ultimo_erro"] or "")


def test_sem_rede_mantem_cache(monkeypatch):
    monkeypatch.setattr(licenca, "LICENCA_URL", "https://licencas.test")
    licenca.aplicar_resposta(resposta("starter"))

    def sem_rede(url, dados, token=None):
        raise error.URLError("sem rede")

    monkeypatch.setattr(licenca, "_post_json", sem_rede)
    atual = licenca.verificar(force=True)
    assert atual["plano"] == "starter"
    assert "servidor de licenças" in (atual["ultimo_erro"] or "")


def test_remover_chave_volta_ao_free_e_libera_no_servidor(monkeypatch):
    monkeypatch.setattr(licenca, "LICENCA_URL", "https://licencas.test")
    licenca.aplicar_resposta(resposta("business"))
    banco.atualizar_licenca({"chave": "CAPI-AAAA"})
    chamadas: list[str] = []
    monkeypatch.setattr(licenca, "_post_json", lambda url, *a, **k: chamadas.append(url) or {})

    licenca.definir_chave("")
    atual = licenca.status()
    assert atual["plano"] == "free" and atual["limite_maquinas"] == 1
    assert chamadas == ["https://licencas.test/desativar"]


def test_remover_chave_sem_servidor_nao_quebra(monkeypatch):
    monkeypatch.setattr(licenca, "LICENCA_URL", "https://licencas.test")
    licenca.aplicar_resposta(resposta("business"))

    def fora(*a, **k):
        raise error.URLError("fora do ar")

    monkeypatch.setattr(licenca, "_post_json", fora)
    licenca.definir_chave("")
    assert licenca.status()["plano"] == "free"


# ----------------------------------------------------------------------
# Painel e rotas
# ----------------------------------------------------------------------
def test_painel_inclui_licenca():
    painel = servico.montar_painel()
    assert painel["licenca"]["plano"] in {"free", "starter", "pro", "business"}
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
