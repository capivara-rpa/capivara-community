"""Planos da Lagoa: o que o Grátis limita e o que cada plano libera.

Sobe a Lagoa por HTTP de verdade (sem login, como o Grátis costuma rodar) e
confere os 402 com mensagem clara, a automação nova que nasce pausada e o
corte de histórico. Nada que já existe é desligado quando o plano cai.
"""

from __future__ import annotations

import threading
from datetime import datetime, timedelta
from http.server import ThreadingHTTPServer

import apoio_licenca
import pytest
import requests

from core.control_room import banco, licenca, planos, servico
from core.control_room import servidor as servidor_orq
from core.monitor import banco as banco_monitor


@pytest.fixture
def lagoa():
    http = ThreadingHTTPServer(("127.0.0.1", 0), servidor_orq.ManipuladorControlRoom)
    http.rpa_esquema = "http"
    thread = threading.Thread(target=http.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{http.server_address[1]}"
    http.shutdown()
    http.server_close()


@pytest.fixture
def gratis():
    licenca.definir_chave("")
    assert planos.plano_atual() == planos.PLANO_FREE


def _plano(nome: str, **extras) -> None:
    resposta = apoio_licenca.resposta(nome)
    if extras:
        from core.control_room import licenca_token

        payload = licenca_token.ler(resposta["token"])
        payload.update(extras)
        resposta["token"] = licenca_token.assinar(payload, apoio_licenca.CHAVE_PRIVADA)
    licenca.aplicar_resposta(resposta)


def _processo(nome: str) -> int:
    return servico.criar_processo(nome, None, "app.fluxos.exemplo:executar")["id"]


def _post(base: str, rota: str, corpo: dict | None = None) -> requests.Response:
    return requests.post(f"{base}{rota}", json=corpo or {}, timeout=5)


# ----------------------------------------------------------------------
# Tabela e recursos
# ----------------------------------------------------------------------
def test_gratis_tem_os_limites_combinados(gratis):
    limites = planos.limites()
    assert limites == {
        "usuarios": 1, "automacoes": 2, "filas": 1, "historico_dias": 7, "maquinas": 1,
    }
    assert not planos.recurso_liberado("chaves_api")
    assert not planos.recurso_liberado("aprovacoes")


def test_business_libera_tudo():
    # o conftest deixa a suíte no Business
    assert all(planos.recurso_liberado(nome) for nome in planos.RECURSOS)
    assert planos.limites()["automacoes"] is None
    assert planos.corte_historico() is None


def test_recursos_sobem_por_plano():
    _plano("starter")
    assert planos.recurso_liberado("aprovacoes")
    assert not planos.recurso_liberado("chaves_api")
    _plano("pro")
    assert planos.recurso_liberado("chaves_api")
    assert planos.limites()["automacoes"] == 15


def test_token_assinado_pode_trazer_plano_sob_medida():
    _plano("starter", limites={"automacoes": 50}, recursos=["chaves_api"])
    assert planos.limites()["automacoes"] == 50
    assert planos.recurso_liberado("chaves_api")


def test_limites_do_token_nao_valem_no_gratis(gratis):
    # sem assinatura válida não há plano sob medida: o banco local não manda
    banco.atualizar_licenca({"plano": "free"})
    assert planos.limites()["automacoes"] == 2


# ----------------------------------------------------------------------
# Limites por HTTP
# ----------------------------------------------------------------------
def test_gratis_nao_cria_segundo_usuario(lagoa, gratis):
    servico.garantir_admin_padrao()
    resposta = _post(lagoa, "/api/orq/usuarios", {"nome": "Ana", "email": "ana@x.com", "senha": "S3nha-forte!"})
    assert resposta.status_code == 402
    corpo = resposta.json()
    assert corpo["limite_do_plano"] is True
    assert corpo["plano_necessario"] == "starter"
    assert "1 usuários" in corpo["erro"]


def test_gratis_terceira_automacao_nasce_pausada(lagoa, gratis):
    ids = [_processo(f"robo-{n}") for n in range(3)]
    for processo_id in ids[:2]:
        resposta = _post(lagoa, "/api/orq/triggers", {"processo_id": processo_id, "intervalo_min": 30})
        assert resposta.status_code == 201
        assert resposta.json()["trigger"]["ativo"] == 1

    # segundo agendamento do mesmo processo não conta outra automação
    mesma = _post(lagoa, "/api/orq/triggers", {"processo_id": ids[0], "intervalo_min": 60})
    assert mesma.json()["trigger"]["ativo"] == 1

    terceira = _post(lagoa, "/api/orq/triggers", {"processo_id": ids[2], "intervalo_min": 30})
    assert terceira.status_code == 201
    corpo = terceira.json()
    assert corpo["trigger"]["ativo"] == 0
    assert "pausado" in corpo["aviso"]

    # ligar a pausada não cabe; pausar uma das outras libera a vaga
    ligar = _post(lagoa, f"/api/orq/triggers/{corpo['trigger']['id']}/ativo", {"ativo": True})
    assert ligar.status_code == 402
    for trigger in banco.listar_triggers():
        if trigger["processo_id"] == ids[1]:
            _post(lagoa, f"/api/orq/triggers/{trigger['id']}/ativo", {"ativo": False})
    ligar = _post(lagoa, f"/api/orq/triggers/{corpo['trigger']['id']}/ativo", {"ativo": True})
    assert ligar.status_code == 200


def test_cair_de_plano_nao_desliga_o_que_ja_roda(lagoa):
    ids = [_processo(f"robo-{n}") for n in range(4)]
    for processo_id in ids:
        servico.criar_trigger(processo_id, intervalo_min=30)
    licenca.definir_chave("")
    assert all(t["ativo"] for t in banco.listar_triggers())
    assert planos.uso()["automacoes"] == 4
    # mas uma nova já nasce pausada
    nova = _post(lagoa, "/api/orq/triggers", {"processo_id": _processo("robo-novo"), "intervalo_min": 30})
    assert nova.json()["trigger"]["ativo"] == 0


def test_gratis_tem_uma_fila(lagoa, gratis):
    assert _post(lagoa, "/api/orq/filas", {"nome": "notas"}).status_code == 201
    # atualizar a mesma fila continua valendo
    assert _post(lagoa, "/api/orq/filas", {"nome": "notas", "descricao": "NF-e"}).status_code == 201
    assert _post(lagoa, "/api/orq/filas", {"nome": "boletos"}).status_code == 402


@pytest.mark.parametrize(
    ("rota", "corpo", "recurso"),
    [
        ("/api/orq/tokens-api", {"nome": "erp", "permissoes": ["jobs.disparar"]}, "chaves_api"),
        ("/api/orq/papeis", {"nome": "operador", "permissoes": []}, "perfis"),
        ("/api/orq/avisos", {"nome": "x", "canal": "webhook", "destino": "https://x"}, "avisos"),
        ("/api/orq/assets", {"nome": "otp", "valor": "JBSWY3DPEHPK3PXP", "tipo": "totp"}, "credencial_totp"),
        ("/api/orq/agente/pc1/aprovacao", {"titulo": "Pagar?"}, "aprovacoes"),
    ],
)
def test_gratis_barra_recursos_pagos(lagoa, gratis, rota, corpo, recurso):
    resposta = _post(lagoa, rota, corpo)
    assert resposta.status_code == 402, resposta.text
    assert resposta.json()["recurso"] == recurso


def test_gratis_cria_credencial_comum(lagoa, gratis):
    resposta = _post(lagoa, "/api/orq/assets", {"nome": "senha-erp", "valor": "x"})
    assert resposta.status_code == 201


def test_gatilho_por_evento_e_do_essencial(lagoa, gratis):
    corpo = {"nome": "nf", "tipo": "webhook", "processo_id": _processo("robo-nf")}
    assert _post(lagoa, "/api/orq/gatilhos", corpo).status_code == 402
    _plano("starter")
    resposta = _post(lagoa, "/api/orq/gatilhos", corpo)
    assert resposta.status_code == 201
    assert resposta.json()["gatilho"]["ativo"] == 1


def test_exportar_auditoria_e_do_operacao(lagoa, gratis):
    assert requests.get(f"{lagoa}/api/orq/auditoria/exportar", timeout=5).status_code == 402
    _plano("pro")
    assert requests.get(f"{lagoa}/api/orq/auditoria/exportar", timeout=5).status_code == 200


def test_chave_de_api_para_de_valer_fora_do_plano(lagoa, monkeypatch):
    from core.control_room import integracoes

    monkeypatch.setattr(servidor_orq, "LAGOA_AUTH", True)
    token = integracoes.criar_token_api("erp", ["jobs.disparar"])["token"]
    cabecalho = {"Authorization": f"Bearer {token}"}
    corpo = {"processo_id": _processo("robo-api")}
    ok = requests.post(f"{lagoa}/api/orq/jobs", json=corpo, headers=cabecalho, timeout=5)
    assert ok.status_code in (200, 201)
    licenca.definir_chave("")
    negado = requests.post(f"{lagoa}/api/orq/jobs", json=corpo, headers=cabecalho, timeout=5)
    assert negado.status_code == 401


# ----------------------------------------------------------------------
# Histórico
# ----------------------------------------------------------------------
def test_gratis_mostra_so_sete_dias(lagoa, gratis):
    antigo = (datetime.now() - timedelta(days=10)).strftime("%Y-%m-%d %H:%M:%S.000")
    banco_monitor.iniciar_execucao("robo-velho", quando=antigo)
    banco_monitor.iniciar_execucao("robo-novo")
    servico.registrar_auditoria("teste_novo", recurso="x")
    with banco.conectar() as conexao:
        conexao.execute(
            "INSERT INTO auditoria (quando, acao, recurso) VALUES (?, 'teste_velho', 'x')", (antigo,)
        )

    painel = requests.get(f"{lagoa}/api/painel", timeout=5).json()
    robos = {e["robo"] for e in painel["execucoes"]}
    assert robos == {"robo-novo"}
    assert painel["resumo"]["total"] == 1

    acoes = {e["acao"] for e in servico.listar_auditoria()}
    assert "teste_novo" in acoes and "teste_velho" not in acoes

    # o dado continua no banco: quem assina volta a ver tudo
    _plano("business")
    painel = requests.get(f"{lagoa}/api/painel", timeout=5).json()
    assert {e["robo"] for e in painel["execucoes"]} == {"robo-velho", "robo-novo"}


def test_resultados_no_gratis_limitados_a_sete_dias(lagoa, gratis):
    resposta = requests.get(f"{lagoa}/api/orq/roi?dias=90", timeout=5).json()
    assert resposta["dias"] == 7


def test_painel_traz_resumo_do_plano(lagoa, gratis):
    painel = requests.get(f"{lagoa}/api/orq/painel", timeout=5).json()
    plano = painel["plano"]
    assert plano["plano"] == "free"
    assert plano["limites"]["automacoes"] == 2
    assert plano["recursos"]["chaves_api"]["plano_minimo_rotulo"] == "Pro"
    assert set(plano["tabela"]) == {"free", "starter", "pro", "business"}
