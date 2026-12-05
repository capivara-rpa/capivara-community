"""Print automático quando o robô falha, anexado ao job na Lagoa."""

from __future__ import annotations

import base64
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest
import requests

from core.control_room import anexos, servico
from core.control_room import servidor as servidor_orq
from core.control_room.agente import Agente
from core.robo import Robo

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
)


class DriverFalso:
    def save_screenshot(self, caminho: str) -> bool:
        Path(caminho).write_bytes(PNG)
        return True


class NavegadorFalso:
    def __init__(self):
        self._driver = DriverFalso()

    def finalizar(self):
        pass


def _falha(navegador=None):
    raise RuntimeError("botão não encontrado")


def test_robo_tira_print_do_navegador_quando_falha():
    robo = Robo(nome="t", navegador=NavegadorFalso())
    assert robo.executar_fluxo("Emitir nota", _falha) is False
    assert robo.print_do_erro and robo.print_do_erro.read_bytes() == PNG
    assert "Emitir-nota" in robo.print_do_erro.name
    assert robo.executar_fluxo("ok", lambda navegador=None: True) is True
    assert robo.print_do_erro is None  # sucesso limpa o print anterior


def test_sem_navegador_nao_tira_print_por_padrao(monkeypatch):
    robo = Robo(nome="t", criar_navegador=False)
    assert robo.executar_fluxo("dados", _falha) is False
    assert robo.print_do_erro is None

    import core.rpa.tela as tela
    import settings.parametros as parametros

    monkeypatch.setattr(parametros, "PRINT_TELA_INTEIRA_NO_ERRO", True)
    monkeypatch.setattr(tela, "capturar_tela_inteira", lambda destino: Path(destino).write_bytes(PNG) and Path(destino))
    assert robo.executar_fluxo("dados", _falha) is False
    assert robo.print_do_erro is not None


def test_print_desligado(monkeypatch):
    import settings.parametros as parametros

    monkeypatch.setattr(parametros, "PRINT_NO_ERRO", False)
    robo = Robo(nome="t", navegador=NavegadorFalso())
    robo.executar_fluxo("x", _falha)
    assert robo.print_do_erro is None


def test_salvar_anexo_valida_e_guarda_na_pasta_de_anexos():
    processo = servico.criar_processo("robo-print", None, "app.x:rodar")
    job = servico.criar_job(processo["id"])
    conteudo = base64.b64encode(PNG).decode()
    with pytest.raises(ValueError, match="png"):
        anexos.salvar_anexo(job["id"], "script.sh", conteudo)
    with pytest.raises(ValueError, match="base64"):
        anexos.salvar_anexo(job["id"], "a.png", "não é base64!")
    with pytest.raises(KeyError):
        anexos.salvar_anexo(99999, "a.png", conteudo)
    salvo = anexos.salvar_anexo(job["id"], "../../fora.png", conteudo)
    assert salvo["nome"] == "fora.png"  # caminho limpo: não sai da pasta de anexos
    assert anexos.obter_arquivo(salvo["id"]) == (PNG, "image/png")
    assert [a["nome"] for a in anexos.listar_anexos(job["id"])] == ["fora.png"]


@pytest.fixture
def lagoa(monkeypatch):
    monkeypatch.setattr(servidor_orq, "LAGOA_AUTH", True)
    http = ThreadingHTTPServer(("127.0.0.1", 0), servidor_orq.ManipuladorControlRoom)
    http.rpa_esquema = "http"
    threading.Thread(target=http.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{http.server_address[1]}"
    http.shutdown()
    http.server_close()


def test_agente_envia_print_e_painel_ve_no_job(lagoa, tmp_path):
    servico.cadastrar_maquina("pc-print")
    token = servico.emitir_token_maquina("pc-print")
    processo = servico.criar_processo("robo-print", None, "app.x:rodar")
    job = servico.criar_job(processo["id"])
    imagem = tmp_path / "erro.png"
    imagem.write_bytes(PNG)

    sem_token = Agente(control_room=lagoa, maquina="pc-print", token="")
    assert sem_token.enviar_anexo(job["id"], imagem) is False  # 401: rota de agente

    agente = Agente(control_room=lagoa, maquina="pc-print", token=token)
    assert agente.enviar_anexo(job["id"], imagem) is True
    detalhe = requests.get(f"{lagoa}/api/orq/jobs/{job['id']}", timeout=5).json()
    assert detalhe["anexos"][0]["tipo"] == "print"
    # A imagem exige login (pode mostrar dados da tela).
    anexo_id = detalhe["anexos"][0]["id"]
    assert requests.get(f"{lagoa}/api/orq/anexos/{anexo_id}", timeout=5).status_code == 401
