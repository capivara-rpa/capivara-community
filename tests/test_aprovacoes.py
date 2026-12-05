"""Aprovação humana no meio do robô (aba Aprovações)."""

from __future__ import annotations

import threading
import time
from http.server import ThreadingHTTPServer

import pytest
import requests

from core.control_room import aprovacoes, integracoes, servico
from core.control_room import servidor as servidor_orq
from core.control_room.agente import Agente
from core.control_room.banco import conectar


@pytest.fixture(autouse=True)
def avisos_registrados(monkeypatch):
    disparados: list[tuple[str, dict]] = []
    monkeypatch.setattr(
        integracoes, "disparar_evento", lambda evento, dados: disparados.append((evento, dados)) or 0
    )
    return disparados


@pytest.fixture
def job():
    processo = servico.criar_processo("robo-pagamentos", None, "app.x:rodar")
    return servico.criar_job(processo["id"])


def test_pedir_decidir_e_nao_redecidir(job, avisos_registrados):
    with pytest.raises(ValueError, match="título"):
        aprovacoes.pedir("  ")
    pedido = aprovacoes.pedir("Pagar R$ 12.000?", detalhe="NF 123", job_id=job["id"], maquina="pc-1")
    assert pedido["status"] == "pendente"
    assert pedido["processo_nome"] == "robo-pagamentos"
    evento, dados = avisos_registrados[0]
    assert evento == "aprovacao_pendente"
    assert dados["job"]["processo_id"] == job["processo_id"]  # filtro de aviso por processo
    assert aprovacoes.contar_pendentes() == 1
    assert servico.montar_painel()["aprovacoes_pendentes"] == 1

    decidido = aprovacoes.decidir(pedido["id"], True, por="ana@x.com", comentario="ok")
    assert decidido["status"] == "aprovado" and decidido["decidido_por"] == "ana@x.com"
    with pytest.raises(ValueError, match="aprovado"):
        aprovacoes.decidir(pedido["id"], False)
    assert aprovacoes.decidir(999, True) is None
    listas = aprovacoes.listar()
    assert listas["pendentes"] == [] and listas["historico"][0]["id"] == pedido["id"]


def test_aprovacao_expira_e_muda_a_revisao(job):
    antes = servico.revisao()
    pedido = aprovacoes.pedir("Cancelar pedido?", job_id=job["id"])
    assert servico.revisao() != antes  # o painel recarrega via SSE
    with conectar() as conexao:
        conexao.execute(
            "UPDATE aprovacoes SET expira_em = '2020-01-01 00:00:00' WHERE id = ?", (pedido["id"],)
        )
    assert aprovacoes.obter(pedido["id"])["status"] == "expirado"
    with pytest.raises(ValueError, match="expirado"):
        aprovacoes.decidir(pedido["id"], True)


@pytest.fixture
def lagoa(monkeypatch):
    monkeypatch.setattr(servidor_orq, "LAGOA_AUTH", True)
    http = ThreadingHTTPServer(("127.0.0.1", 0), servidor_orq.ManipuladorControlRoom)
    http.rpa_esquema = "http"
    threading.Thread(target=http.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{http.server_address[1]}"
    http.shutdown()
    http.server_close()


def _login(base: str, permissoes: list[str]) -> requests.Session:
    email = f"{'-'.join(permissoes) or 'nada'}@x.com"
    papel = f"papel-{email}"
    servico.criar_papel(papel, permissoes=permissoes)
    servico.criar_usuario(email, email, "Senha-Teste-123", papeis=[papel])
    sessao = requests.Session()
    resposta = sessao.post(
        f"{base}/api/orq/login", json={"email": email, "senha": "Senha-Teste-123"}, timeout=5
    )
    assert resposta.status_code == 200, resposta.text
    return sessao


def test_robo_espera_e_continua_com_a_decisao(lagoa, job):
    servico.cadastrar_maquina("pc-aprov")
    token = servico.emitir_token_maquina("pc-aprov")
    agente = Agente(control_room=lagoa, maquina="pc-aprov", token=token)
    agente._job_atual = {"id": job["id"]}
    resultado: dict = {}
    robo = threading.Thread(
        target=lambda: resultado.update(ok=agente.pedir_aprovacao("Pagar?", intervalo=0.05)),
        daemon=True,
    )
    robo.start()
    for _ in range(100):
        if aprovacoes.contar_pendentes():
            break
        time.sleep(0.05)
    pedido = aprovacoes.listar()["pendentes"][0]

    # Sem login não se vê nem decide; o agente sem token não consulta.
    assert requests.get(f"{lagoa}/api/orq/aprovacoes", timeout=5).status_code == 401
    decidir = f"{lagoa}/api/orq/aprovacoes/{pedido['id']}/decidir"
    assert requests.post(decidir, json={"aprovado": True}, timeout=5).status_code == 401
    consulta = f"{lagoa}/api/orq/agente/pc-aprov/aprovacoes/{pedido['id']}"
    assert requests.get(consulta, timeout=5).status_code == 401

    sem_permissao = _login(lagoa, ["jobs.ver"])
    assert sem_permissao.post(decidir, json={"aprovado": True}, timeout=5).status_code == 403

    sessao = _login(lagoa, ["aprovacoes.decidir"])
    assert sessao.get(f"{lagoa}/api/orq/aprovacoes", timeout=5).json()["pendentes"][0]["titulo"] == "Pagar?"
    resposta = sessao.post(decidir, json={"aprovado": True, "comentario": "pode pagar"}, timeout=5)
    assert resposta.status_code == 200, resposta.text
    assert sessao.post(decidir, json={"aprovado": False}, timeout=5).status_code == 409
    robo.join(5)
    assert resultado == {"ok": True}
    assert aprovacoes.obter(pedido["id"])["comentario"] == "pode pagar"


def test_robo_recebe_nao_quando_rejeitado(lagoa, job):
    agente = Agente(control_room=lagoa, maquina="pc-x", token="")
    servico.cadastrar_maquina("pc-x")
    agente.token = servico.emitir_token_maquina("pc-x")
    resultado: dict = {}
    robo = threading.Thread(
        target=lambda: resultado.update(ok=agente.pedir_aprovacao("Excluir?", intervalo=0.05)),
        daemon=True,
    )
    robo.start()
    for _ in range(100):
        if aprovacoes.contar_pendentes():
            break
        time.sleep(0.05)
    aprovacoes.decidir(aprovacoes.listar()["pendentes"][0]["id"], False, por="ana")
    robo.join(5)
    assert resultado == {"ok": False}
