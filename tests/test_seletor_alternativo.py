"""Seletores alternativos: quando o principal quebra, o navegador usa o próximo e avisa."""

from __future__ import annotations

import pytest
from loguru import logger

from core.rpa import tracktab
from core.tratador import ErroRPA
from tests.test_comandos_extras import DriverFalso, ElementoFalso, _com_driver


@pytest.fixture
def navegador():
    pytest.importorskip("selenium")
    from core.rpa.browser import Navegador

    return Navegador(headless=True, tempo_espera=1, tempo_timeout=1)


@pytest.fixture
def avisos():
    mensagens: list[str] = []
    identificador = logger.add(lambda m: mensagens.append(m.record["message"]), level="WARNING")
    yield mensagens
    logger.remove(identificador)


def test_principal_funcionando_nao_avisa(navegador, avisos):
    botao = ElementoFalso(tag="button")
    _com_driver(navegador, DriverFalso({"#entrar": botao, "//button": ElementoFalso()}))
    navegador.clicar_elemento(["#entrar", "//button"])
    assert botao.cliques == 1
    assert navegador.seletores_corrigidos == [] and avisos == []


def test_principal_quebrado_usa_o_alternativo_e_avisa_uma_vez(navegador, avisos):
    botao = ElementoFalso(tag="button")
    _com_driver(navegador, DriverFalso({"//button[text()='Entrar']": botao}))
    seletores = ["#btn-entrar-antigo", "//button[text()='Entrar']"]
    navegador.clicar_elemento(seletores)
    navegador.clicar_elemento(seletores)
    assert botao.cliques == 2
    assert navegador.seletores_corrigidos == [
        {"principal": "#btn-entrar-antigo", "usado": "//button[text()='Entrar']", "posicao": 2}
    ]
    assert len(avisos) == 1 and "#btn-entrar-antigo" in avisos[0] and "alternativo" in avisos[0]


def test_elemento_da_captura_traz_as_tres_alternativas(navegador, tmp_path):
    import json

    captura = tmp_path / "captura.json"
    captura.write_text(
        json.dumps(
            {
                "elements": [
                    {
                        "name": "Campo e-mail",
                        "tag": "input",
                        "relativeXpath": "//input[@id='email-velho']",
                        "customPath": "#email",
                        "fullXpath": "/html/body/form/input[1]",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    elemento = tracktab.carregar(captura)["Campo e-mail"]
    assert elemento.alternativas == [
        "//input[@id='email-velho']",
        "#email",
        "/html/body/form/input[1]",
    ]
    assert str(elemento) == "Campo e-mail (//input[@id='email-velho'])"
    campo = ElementoFalso()
    _com_driver(navegador, DriverFalso({"#email": campo}))
    navegador.escrever_texto(elemento, "ana@exemplo.com")
    assert "ana@exemplo.com" in campo.digitado
    assert navegador.seletores_corrigidos[0]["usado"] == "#email"


def test_nenhuma_alternativa_lista_o_que_tentou(navegador):
    _com_driver(navegador, DriverFalso({}))
    with pytest.raises(ErroRPA, match=r"tentei 2 seletores: #a \| //b"):
        navegador.clicar_elemento(["#a", "//b"])
    with pytest.raises(ErroRPA, match="Lista de seletores vazia"):
        navegador.clicar_elemento([])


def test_leituras_e_esperas_tambem_usam_as_alternativas(navegador):
    itens = [ElementoFalso("Um"), ElementoFalso("Dois")]
    botao = ElementoFalso(tag="button")
    _com_driver(navegador, DriverFalso({"li.novo": itens, "#ok": botao}))
    assert navegador.contar_elementos(["li.antigo", "li.novo"]) == 2
    assert navegador.obter_textos(["li.antigo", "li.novo"]) == ["Um", "Dois"]
    assert navegador.elemento_existe(["#sumiu", "#ok"])
    assert navegador.aguardar_clicavel(["#sumiu", "#ok"]) is botao
    assert {c["principal"] for c in navegador.seletores_corrigidos} == {"li.antigo", "#sumiu"}


def test_aviso_aparece_no_monitor(navegador):
    from core.monitor.banco import listar_passos
    from core.monitor.monitor import Monitor

    _com_driver(navegador, DriverFalso({"#novo": ElementoFalso(tag="button")}))
    with Monitor("robo-seletor", capturar_logs=True) as monitor:
        navegador.clicar_elemento(["#velho", "#novo"])
    passos = listar_passos(monitor.execucao_id)
    avisos = [p for p in passos if p["nivel"] == "WARNING"]
    assert avisos and "#velho" in avisos[0]["descricao"]


def test_robo_gerado_pela_captura_usa_lista_quando_ha_varios_seletores():
    arquivos = tracktab.montar_robo(
        {
            "page": "https://exemplo.com",
            "elements": [
                {
                    "name": "Entrar",
                    "tag": "button",
                    "relativeXpath": "//button",
                    "fullXpath": "/html/b",
                },
                {"name": "Sair", "tag": "a", "customPath": "#sair"},
            ],
        }
    )
    main = arquivos["main.py"]
    assert "SEL_ENTRAR = ['//button', '/html/b']" in main
    assert "SEL_SAIR = '#sair'" in main
    compile(main, "main.py", "exec")


def test_espera_implicita_zerada_so_durante_as_alternativas(navegador):
    class DriverComEspera(DriverFalso):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.esperas: list[int] = []

        def implicitly_wait(self, segundos):
            self.esperas.append(segundos)

    driver = _com_driver(navegador, DriverComEspera({"#novo": ElementoFalso(tag="button")}))
    navegador.clicar_elemento(["#velho", "#novo"])
    assert driver.esperas[:2] == [0, navegador.tempo_espera]  # zera e devolve
    driver.esperas.clear()
    navegador.clicar_elemento("#novo")  # seletor único: comportamento de sempre
    assert driver.esperas == []
