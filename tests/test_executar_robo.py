"""Runner ``core.control_room.executar_robo`` (o lado do subprocesso do robô).

Roda o módulo como processo de verdade, do jeito que o agente chama, e
confere o ``resultado.json`` e o formato das linhas de log no stdout.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path

from core.control_room.agente import RAIZ_PROJETO
from core.control_room.executar_robo import SEPARADOR_NIVEL, executar

MODULO = "robo_teste_runner"


def _rodar_runner(tmp_path: Path, corpo: str, **cfg_extra) -> tuple[int, dict | None, list[str]]:
    (tmp_path / f"{MODULO}.py").write_text(textwrap.dedent(corpo), encoding="utf-8")
    cfg = {"fluxo": f"{MODULO}:rodar", "nome": "runner", "usa_navegador": False, **cfg_extra}
    config = tmp_path / "config.json"
    resultado = tmp_path / "resultado.json"
    config.write_text(json.dumps(cfg), encoding="utf-8")
    amb = os.environ.copy()
    amb["PYTHONPATH"] = os.pathsep.join([str(tmp_path), str(RAIZ_PROJETO)])
    processo = subprocess.run(
        [sys.executable, "-m", "core.control_room.executar_robo", str(config), str(resultado)],
        capture_output=True,
        text=True,
        env=amb,
        cwd=str(RAIZ_PROJETO),
        timeout=60,
    )
    dados = json.loads(resultado.read_text(encoding="utf-8")) if resultado.is_file() else None
    return processo.returncode, dados, processo.stdout.splitlines()


def test_sucesso_grava_resultado_e_sai_com_zero(tmp_path):
    codigo, dados, _ = _rodar_runner(tmp_path, "def rodar(navegador=None):\n    return True\n")
    assert codigo == 0
    assert dados == {"sucesso": True, "mensagem": "Executado com sucesso"}


def test_fluxo_que_retorna_false_sai_com_um(tmp_path):
    codigo, dados, _ = _rodar_runner(tmp_path, "def rodar(navegador=None):\n    return False\n")
    assert codigo == 1
    assert dados["sucesso"] is False
    assert dados["mensagem"] == "Fluxo retornou falha"


def test_excecao_no_fluxo_vira_falha_sem_traceback_perdido(tmp_path):
    codigo, dados, linhas = _rodar_runner(
        tmp_path, "def rodar(navegador=None):\n    raise RuntimeError('portal caiu')\n"
    )
    assert codigo == 1
    assert dados["sucesso"] is False
    assert any("portal caiu" in linha for linha in linhas)


def test_fluxo_inexistente_e_reportado(tmp_path):
    codigo, dados, _ = _rodar_runner(
        tmp_path, "def outra(navegador=None):\n    return True\n"
    )
    assert codigo == 1
    assert "Erro no robô" in dados["mensagem"]


def test_logs_saem_como_nivel_separador_mensagem(tmp_path):
    corpo = """
        from loguru import logger

        def rodar(navegador=None):
            logger.info("lendo planilha")
            logger.warning("linha 7 vazia")
            logger.error("CNPJ inválido")
            return True
    """
    _, _, linhas = _rodar_runner(tmp_path, corpo)
    pares = [linha.split(SEPARADOR_NIVEL, 1) for linha in linhas if SEPARADOR_NIVEL in linha]
    assert ["INFO", "lendo planilha"] in pares
    assert ["WARNING", "linha 7 vazia"] in pares
    assert ["ERROR", "CNPJ inválido"] in pares


def test_item_e_agente_proxy_chegam_ao_fluxo(tmp_path):
    corpo = """
        def rodar(navegador=None, item=None, agente=None):
            return (
                item["dados"]["pedido"] == 123
                and agente.maquina == "maq-runner"
                and agente.item_atual()["id"] == 5
            )
    """
    codigo, dados, _ = _rodar_runner(
        tmp_path,
        corpo,
        item={"id": 5, "dados": {"pedido": 123}},
        maquina="maq-runner",
        control_room="http://127.0.0.1:1",
        job_id=77,
    )
    assert codigo == 0, dados
    assert dados["sucesso"] is True


def test_executar_direto_com_fluxo_mal_formado():
    resultado = executar({"fluxo": "sem_dois_pontos", "nome": "x"})
    assert resultado["sucesso"] is False
    assert "Fluxo inválido" in resultado["mensagem"]
