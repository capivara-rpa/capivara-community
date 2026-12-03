"""Agente: job cancelado na Lagoa aparece como ``cancelado`` no trace.

Cobre os dois modos de execução:
- subprocesso (padrão): o agente encerra o robô e marca ``cancelado``;
- mesmo processo (``isolar_robos=False``): o robô para sozinho ao ver
  ``agente.cancelado()`` e o agente também marca ``cancelado``.
E garante que uma falha comum continua sendo ``falha``.
"""

from __future__ import annotations

import os
import sys
import textwrap

import pytest

from core.control_room.agente import MENSAGEM_CANCELADO, Agente
from core.monitor import banco as banco_mon

MODULO = "robo_teste_cancelamento"


@pytest.fixture
def pasta_robo(tmp_path, monkeypatch):
    original = Agente._pythonpath
    monkeypatch.setattr(
        Agente, "_pythonpath", lambda self: os.pathsep.join([str(tmp_path), original(self)])
    )
    monkeypatch.syspath_prepend(str(tmp_path))  # para o modo "mesmo processo"
    sys.modules.pop(MODULO, None)
    yield tmp_path
    sys.modules.pop(MODULO, None)


def _robo(pasta, corpo: str) -> None:
    (pasta / f"{MODULO}.py").write_text(textwrap.dedent(corpo), encoding="utf-8")


def _job() -> dict:
    return {"id": 41, "processo_nome": "robo-cancelamento", "fluxo": f"{MODULO}:rodar", "usa_navegador": 0}


def _agente(**extras) -> Agente:
    return Agente(control_room="http://127.0.0.1:1", maquina="teste", capturar_logs=True, **extras)


def _cancelar_depois_de(n: int):
    """Simula a Lagoa: o job passa a constar como cancelado após ``n`` consultas."""
    consultas = {"n": 0}

    def cancelado(self) -> bool:
        consultas["n"] += 1
        return consultas["n"] >= n

    return cancelado, consultas


def test_subprocesso_cancelado_vira_status_cancelado(pasta_robo, monkeypatch):
    _robo(pasta_robo, "import time\n\ndef rodar(navegador=None):\n    time.sleep(60)\n")
    cancelado, _ = _cancelar_depois_de(2)
    monkeypatch.setattr(Agente, "cancelado", cancelado)

    execucao_id, sucesso, mensagem = _agente(intervalo_cancelamento=0.2).executar(_job())

    assert sucesso is False
    assert mensagem == MENSAGEM_CANCELADO
    execucao = banco_mon.obter_execucao(execucao_id)
    assert execucao["status"] == "cancelado"
    assert banco_mon.listar_passos(execucao_id)[-1]["nivel"] == "WARNING"


def test_mesmo_processo_robo_cooperativo_vira_cancelado(pasta_robo, monkeypatch):
    _robo(
        pasta_robo,
        """
        def rodar(navegador=None, agente=None):
            if agente.cancelado():
                return False
            return True
        """,
    )
    monkeypatch.setattr(Agente, "cancelado", lambda self: True)

    execucao_id, sucesso, mensagem = _agente(isolar_robos=False).executar(_job())

    assert sucesso is False
    assert mensagem == MENSAGEM_CANCELADO
    assert banco_mon.obter_execucao(execucao_id)["status"] == "cancelado"


def test_falha_comum_continua_falha(pasta_robo, monkeypatch):
    _robo(pasta_robo, "def rodar(navegador=None):\n    return False\n")
    consultas = {"n": 0}

    def nunca_cancelado(self) -> bool:
        consultas["n"] += 1
        return False

    monkeypatch.setattr(Agente, "cancelado", nunca_cancelado)

    execucao_id, sucesso, _ = _agente().executar(_job())

    assert sucesso is False
    assert banco_mon.obter_execucao(execucao_id)["status"] == "falha"
    assert consultas["n"] >= 1  # o agente perguntou à Lagoa antes de decidir


def test_sucesso_nao_consulta_cancelamento_depois(pasta_robo, monkeypatch):
    _robo(pasta_robo, "def rodar(navegador=None):\n    return True\n")
    consultas = {"n": 0}

    def contar(self) -> bool:
        consultas["n"] += 1
        return False

    monkeypatch.setattr(Agente, "cancelado", contar)
    execucao_id, sucesso, _ = _agente(intervalo_cancelamento=30).executar(_job())

    assert sucesso is True
    assert banco_mon.obter_execucao(execucao_id)["status"] == "finalizado"
    assert consultas["n"] == 0  # robô rápido: nenhuma consulta HTTP extra


def test_flag_de_cancelamento_nao_vaza_para_o_proximo_job(pasta_robo, monkeypatch):
    agente = _agente(intervalo_cancelamento=0.2)

    _robo(pasta_robo, "import time\n\ndef rodar(navegador=None):\n    time.sleep(60)\n")
    cancelado, _ = _cancelar_depois_de(1)
    monkeypatch.setattr(Agente, "cancelado", cancelado)
    assert banco_mon.obter_execucao(agente.executar(_job())[0])["status"] == "cancelado"

    # próximo job falha normalmente e a Lagoa não cancelou nada
    _robo(pasta_robo, "def rodar(navegador=None):\n    return False\n")
    monkeypatch.setattr(Agente, "cancelado", lambda self: False)
    assert banco_mon.obter_execucao(agente.executar(_job())[0])["status"] == "falha"
