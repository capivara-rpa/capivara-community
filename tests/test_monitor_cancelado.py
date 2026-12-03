"""Status ``cancelado`` no monitor (trace das execuções)."""

from __future__ import annotations

import threading
from http.server import ThreadingHTTPServer

import requests

from core.monitor import STATUS_CANCELADO, STATUS_ENCERRADO, STATUS_VALIDOS, Monitor
from core.monitor import banco as banco_mon
from core.monitor import dados_exemplo
from core.monitor.servidor import ManipuladorPainel


def test_cancelado_e_um_status_valido_e_encerrado():
    assert STATUS_CANCELADO == "cancelado"
    assert STATUS_CANCELADO in STATUS_VALIDOS
    assert STATUS_CANCELADO in STATUS_ENCERRADO
    assert banco_mon.STATUS_ROTULO[STATUS_CANCELADO] == "Cancelado"
    assert banco_mon.STATUS_COR[STATUS_CANCELADO].startswith("#")


def test_todo_status_tem_rotulo_e_cor():
    for status in STATUS_VALIDOS:
        assert banco_mon.STATUS_ROTULO.get(status), status
        assert banco_mon.STATUS_COR.get(status, "").startswith("#"), status


def test_monitor_cancelado_encerra_com_passo_de_aviso():
    monitor = Monitor("robo-cancelavel")
    monitor.passo("Abrindo o portal")
    monitor.cancelado("Job cancelado na Lagoa")

    execucao = banco_mon.obter_execucao(monitor.execucao_id)
    assert execucao["status"] == "cancelado"
    assert execucao["mensagem"] == "Job cancelado na Lagoa"
    assert execucao["fim"]  # status encerrado preenche o fim

    ultimo = banco_mon.listar_passos(monitor.execucao_id)[-1]
    assert ultimo["descricao"] == "Job cancelado na Lagoa"
    assert ultimo["nivel"] == "WARNING"  # não é erro: alguém pediu para parar
    assert ultimo["status"] == "cancelado"


def test_cancelado_sem_mensagem_nao_cria_passo():
    monitor = Monitor("robo-sem-mensagem")
    monitor.passo("único passo")
    monitor.cancelado()
    passos = banco_mon.listar_passos(monitor.execucao_id)
    assert [p["descricao"] for p in passos] == ["único passo"]
    assert banco_mon.obter_execucao(monitor.execucao_id)["status"] == "cancelado"


def test_falha_continua_critica_e_distinta_de_cancelado():
    monitor = Monitor("robo-falho")
    monitor.falha("Portal fora do ar")
    assert banco_mon.obter_execucao(monitor.execucao_id)["status"] == "falha"
    assert banco_mon.listar_passos(monitor.execucao_id)[-1]["nivel"] == "CRITICAL"


def test_resumo_conta_cancelados_separado_de_falhas():
    Monitor("a").cancelado("parado")
    Monitor("b").cancelado("parado")
    Monitor("c").falha("quebrou")
    resumo = banco_mon.resumo_status()
    assert resumo["cancelado"] == 2
    assert resumo["falha"] == 1


def test_dados_de_exemplo_cobrem_todos_os_status():
    dados_exemplo.popular(reimprimir=False)
    presentes = {e["status"] for e in banco_mon.listar_execucoes(100)}
    assert set(STATUS_VALIDOS) <= presentes, set(STATUS_VALIDOS) - presentes


def test_api_do_monitor_expoe_rotulo_e_cor_do_cancelado():
    Monitor("robo-api").cancelado("parado pela Lagoa")
    http = ThreadingHTTPServer(("127.0.0.1", 0), ManipuladorPainel)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    try:
        painel = requests.get(f"http://127.0.0.1:{http.server_address[1]}/api/painel", timeout=5).json()
    finally:
        http.shutdown()
        http.server_close()

    assert painel["status_info"]["cancelado"]["rotulo"] == "Cancelado"
    assert any(e["status"] == "cancelado" for e in painel["execucoes"])
