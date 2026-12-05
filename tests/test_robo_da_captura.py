"""Gerar um robô a partir do JSON da Capivara Captura."""

from __future__ import annotations

import io
import json
import threading
import zipfile
from http.server import ThreadingHTTPServer

import pytest
import requests

from core.control_room import servico
from core.control_room import servidor as servidor_orq
from core.rpa import tracktab
from core.tratador import ErroRPA

CAPTURA = {
    "page": "https://portal.exemplo.com/login",
    "title": 'Portal "Fiscal" \\ Login',
    "elements": [
        {"name": "E-mail", "tag": "input", "relativeXpath": "//input[@id='email']"},
        {"name": "Senha", "tag": "input", "relativeXpath": "//input[@id='senha']"},
        {"name": "UF", "tag": "select", "customPath": "#uf"},
        {"name": "Entrar", "tag": "button", "relativeXpath": "//button[text()='Entrar']"},
        {"name": "Entrar", "tag": "a", "fullXpath": "/html/body/a"},
        {"name": "sem seletor", "tag": "div"},
    ],
}


class NavegadorGravador:
    def __init__(self):
        self.chamadas: list[tuple] = []

    def __getattr__(self, nome):
        return lambda *args, **kwargs: self.chamadas.append((nome, args, kwargs))


class AgenteFalso:
    def asset(self, nome):
        return f"<{nome}>"


def _rodar(arquivos: dict[str, str], **kwargs) -> list[tuple]:
    modulo: dict = {}
    exec(compile(arquivos["main.py"], "main.py", "exec"), modulo)  # noqa: S102 - código gerado no teste
    navegador = NavegadorGravador()
    assert modulo["rodar"](navegador=navegador, **kwargs) is True
    return navegador.chamadas


def test_robo_gerado_segue_a_captura():
    arquivos = tracktab.montar_robo(CAPTURA)
    manifesto = json.loads(arquivos["rpa.json"])
    assert manifesto["nome"] == "portal_fiscal_login"
    assert manifesto["usa_navegador"] is True and manifesto["funcao"] == "rodar"
    assert "`portal_fiscal_login_senha`" in arquivos["README.md"]
    assert "SEL_ENTRAR_2" in arquivos["main.py"]  # nomes repetidos não colidem

    chamadas = _rodar(arquivos, agente=AgenteFalso(), entrada={"e_mail": "ana@x.com", "uf": "SP"})
    assert [c[0] for c in chamadas] == [
        "abrir_url", "escrever_texto", "escrever_texto", "selecionar_opcao", "clicar_elemento", "clicar_elemento",
    ]
    assert chamadas[0][1] == ("https://portal.exemplo.com/login",)
    assert chamadas[1][1] == ("//input[@id='email']", "ana@x.com")
    assert chamadas[2][1] == ("//input[@id='senha']", "<portal_fiscal_login_senha>")  # senha do cofre
    assert chamadas[3][2] == {"texto": "SP"}
    assert chamadas[5][1] == ("/html/body/a",)


def test_item_de_fila_tambem_alimenta_os_campos():
    arquivos = tracktab.montar_robo(CAPTURA, nome="Meu Robô 1")
    assert json.loads(arquivos["rpa.json"])["nome"] == "meu_robo_1"
    chamadas = _rodar(arquivos, item={"dados": {"e_mail": "fila@x.com"}})
    assert chamadas[1][1][1] == "fila@x.com"
    assert chamadas[2][1][1] == ""  # sem agente, senha vazia (não quebra)


def test_captura_vazia_e_gerar_pasta(tmp_path):
    with pytest.raises(ErroRPA):
        tracktab.montar_robo({"elements": [{"name": "x", "tag": "div"}]})
    export = tmp_path / "captura.json"
    export.write_text(json.dumps(CAPTURA), encoding="utf-8")
    pasta = tracktab.gerar_robo(export, tmp_path / "robos", nome="emitir-nota")
    assert sorted(p.name for p in pasta.iterdir()) == ["README.md", "main.py", "rpa.json"]
    nomes = zipfile.ZipFile(io.BytesIO(tracktab.zip_do_robo(tracktab.montar_robo(CAPTURA)))).namelist()
    assert sorted(nomes) == ["README.md", "main.py", "rpa.json"]


@pytest.fixture
def lagoa():
    http = ThreadingHTTPServer(("127.0.0.1", 0), servidor_orq.ManipuladorControlRoom)
    http.rpa_esquema = "http"
    threading.Thread(target=http.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{http.server_address[1]}"
    http.shutdown()
    http.server_close()


def test_rotas_da_lagoa(lagoa):
    corpo = {"captura": CAPTURA, "nome": "portal_teste"}
    previa = requests.post(f"{lagoa}/api/orq/captura/gerar", json=corpo, timeout=5).json()
    assert previa["nome"] == "portal_teste" and "def rodar" in previa["arquivos"]["main.py"]
    arquivo = requests.post(f"{lagoa}/api/orq/captura/zip", json=corpo, timeout=5)
    assert arquivo.headers["Content-Type"] == "application/zip"
    assert "portal_teste.zip" in arquivo.headers["Content-Disposition"]
    ruim = requests.post(f"{lagoa}/api/orq/captura/gerar", json={"captura": "x"}, timeout=5)
    assert ruim.status_code == 400
    instalado = requests.post(f"{lagoa}/api/orq/captura/instalar", json=corpo, timeout=10)
    assert instalado.status_code == 201, instalado.text
    assert any(p["nome"] == "portal_teste" for p in servico.listar_processos())
