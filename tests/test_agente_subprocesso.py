"""Agente executando cada robô num subprocesso próprio.

Cobre as "pegadinhas" que o modo antigo (robô no mesmo processo do agente)
causava: código velho em memória, robô que quebra derrubando o agente,
variáveis vazando para o agente e cancelamento que dependia do robô colaborar.
"""

from __future__ import annotations

import os
import sys
import textwrap
import time
from pathlib import Path

import pytest
from loguru import logger

from core.control_room import agente as agente_mod
from core.control_room.agente import MENSAGEM_CANCELADO, Agente
from core.monitor import banco as banco_mon

MODULO = "robo_teste_subprocesso"


@pytest.fixture
def pasta_robo(tmp_path, monkeypatch):
    """Pasta temporária no PYTHONPATH do subprocesso, com um módulo de robô."""
    original = Agente._pythonpath

    def _pythonpath(self) -> str:
        return os.pathsep.join([str(tmp_path), original(self)])

    monkeypatch.setattr(Agente, "_pythonpath", _pythonpath)
    sys.modules.pop(MODULO, None)
    yield tmp_path
    sys.modules.pop(MODULO, None)


def _escrever_robo(pasta: Path, corpo: str) -> None:
    (pasta / f"{MODULO}.py").write_text(textwrap.dedent(corpo), encoding="utf-8")


def _agente(**extras) -> Agente:
    # porta 1: nenhuma Lagoa responde; `cancelado()` devolve False sem travar
    return Agente(control_room="http://127.0.0.1:1", maquina="teste", capturar_logs=False, **extras)


def _job(funcao: str = "rodar", **extras) -> dict:
    return {
        "id": 99,
        "processo_nome": "robo-subprocesso",
        "fluxo": f"{MODULO}:{funcao}",
        "usa_navegador": 0,
        **extras,
    }


# ----------------------------------------------------------------------
# Escolha do interpretador
# ----------------------------------------------------------------------
def test_por_padrao_robo_sem_venv_roda_em_subprocesso():
    assert _agente()._interpretador_do_job("robo-inexistente") == Path(sys.executable)


def test_isolamento_desligado_roda_no_mesmo_processo():
    assert _agente(isolar_robos=False)._interpretador_do_job("robo-inexistente") is None


def test_binario_empacotado_roda_no_mesmo_processo(monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    assert _agente()._interpretador_do_job("robo-inexistente") is None


def test_robo_com_venv_usa_o_python_do_venv(monkeypatch, tmp_path):
    python_venv = tmp_path / "bin" / "python"
    monkeypatch.setattr(Agente, "_ambiente_do_robo", lambda self, nome: python_venv)
    assert _agente()._interpretador_do_job("qualquer") == python_venv


# ----------------------------------------------------------------------
# Comportamento do subprocesso
# ----------------------------------------------------------------------
def test_codigo_alterado_vale_no_proximo_job_sem_reiniciar_o_agente(pasta_robo):
    agente = _agente()
    _escrever_robo(pasta_robo, 'def rodar(navegador=None):\n    return "v1" == "v1"\n')
    assert agente._rodar_em_subprocesso(_job(), Path(sys.executable), None)[0] is True

    # nova versão do robô: agora falha. Antes era preciso reiniciar o agente.
    _escrever_robo(pasta_robo, "def rodar(navegador=None):\n    return False\n")
    sucesso, mensagem = agente._rodar_em_subprocesso(_job(), Path(sys.executable), None)
    assert sucesso is False
    assert "falha" in mensagem.lower()


def test_robo_que_derruba_o_processo_nao_derruba_o_agente(pasta_robo):
    _escrever_robo(pasta_robo, "import os\n\ndef rodar(navegador=None):\n    os._exit(3)\n")
    sucesso, mensagem = _agente()._rodar_em_subprocesso(_job(), Path(sys.executable), None)
    assert sucesso is False
    assert "código 3" in mensagem


def test_variaveis_chegam_ao_robo_e_nao_vazam_para_o_agente(pasta_robo, monkeypatch):
    monkeypatch.delenv("CAPIVARA_VAR_TESTE", raising=False)
    _escrever_robo(
        pasta_robo,
        """
        import os

        def rodar(navegador=None):
            ok = os.environ.get("CAPIVARA_VAR_TESTE") == "valor-do-job"
            os.environ["CAPIVARA_VAZOU"] = "sim"
            return ok
        """,
    )
    sucesso, _ = _agente()._rodar_em_subprocesso(
        _job(), Path(sys.executable), None, {"CAPIVARA_VAR_TESTE": "valor-do-job"}
    )
    assert sucesso is True
    assert "CAPIVARA_VAR_TESTE" not in os.environ
    assert "CAPIVARA_VAZOU" not in os.environ


def test_item_da_fila_chega_ao_robo(pasta_robo):
    _escrever_robo(
        pasta_robo,
        'def rodar(navegador=None, item=None):\n    return item["dados"]["uf"] == "SP"\n',
    )
    item = {"id": 7, "dados": {"uf": "SP"}}
    sucesso, _ = _agente()._rodar_em_subprocesso(_job(), Path(sys.executable), item)
    assert sucesso is True


def test_cancelamento_encerra_o_robo(pasta_robo, monkeypatch):
    _escrever_robo(pasta_robo, "import time\n\ndef rodar(navegador=None):\n    time.sleep(60)\n    return True\n")
    agente = _agente(intervalo_cancelamento=0.2)
    consultas = {"n": 0}

    def cancelado(self) -> bool:
        consultas["n"] += 1
        return consultas["n"] >= 2  # cancelado na Lagoa depois de ~0,4 s

    monkeypatch.setattr(Agente, "cancelado", cancelado)
    inicio = time.monotonic()
    sucesso, mensagem = agente._rodar_em_subprocesso(_job(), Path(sys.executable), None)

    assert sucesso is False
    assert mensagem == MENSAGEM_CANCELADO
    assert time.monotonic() - inicio < 15  # não esperou os 60 s do robô


def test_nivel_do_log_do_robo_e_preservado(pasta_robo):
    _escrever_robo(
        pasta_robo,
        """
        from loguru import logger

        def rodar(navegador=None):
            logger.info("passo normal")
            logger.error("deu ruim no portal")
            print("saida sem nivel")
            return True
        """,
    )
    recebidos: list[tuple[str, str]] = []
    sink = logger.add(lambda m: recebidos.append((m.record["level"].name, m.record["message"])))
    try:
        assert _agente()._rodar_em_subprocesso(_job(), Path(sys.executable), None)[0] is True
    finally:
        logger.remove(sink)

    assert ("ERROR", "deu ruim no portal") in recebidos
    assert ("INFO", "passo normal") in recebidos
    assert ("INFO", "saida sem nivel") in recebidos
    assert not any(agente_mod.SEPARADOR_NIVEL in msg for _, msg in recebidos)


def test_execucao_completa_grava_trace_com_niveis(pasta_robo):
    _escrever_robo(
        pasta_robo,
        """
        from loguru import logger

        def rodar(navegador=None):
            logger.warning("atenção no robô")
            return True
        """,
    )
    agente = Agente(control_room="http://127.0.0.1:1", maquina="teste", capturar_logs=True)
    execucao_id, sucesso, _ = agente.executar(_job())

    assert sucesso is True
    passos = banco_mon.listar_passos(execucao_id)
    assert any(
        p["descricao"] == "atenção no robô" and p["nivel"] == "WARNING" for p in passos
    ), passos
    assert banco_mon.obter_execucao(execucao_id)["status"] == "finalizado"
