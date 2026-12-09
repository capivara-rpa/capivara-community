"""Token do agente revogado/trocado: aviso claro uma vez, sem encher o log a cada ciclo."""

from __future__ import annotations

import requests
from loguru import logger

from core.control_room import agente as modulo
from core.control_room.agente import Agente


def _erro_http(status: int) -> requests.HTTPError:
    resposta = requests.Response()
    resposta.status_code = status
    return requests.HTTPError(f"{status} Client Error", response=resposta)


def test_token_recusado_avisa_uma_vez_e_espera_mais(monkeypatch):
    agente = Agente(control_room="http://127.0.0.1:1", maquina="PC-01", capturar_logs=False)
    monkeypatch.setattr(agente, "_registrar_com_retry", lambda: None)
    ciclos = {"n": 0}

    def ciclo():
        ciclos["n"] += 1
        if ciclos["n"] > 3:
            raise KeyboardInterrupt  # encerra o laço do teste
        raise _erro_http(401)

    esperas: list[float] = []
    monkeypatch.setattr(agente, "ciclo", ciclo)
    monkeypatch.setattr(modulo.time, "sleep", esperas.append)
    mensagens: list[tuple[str, str]] = []
    ident = logger.add(lambda m: mensagens.append((m.record["level"].name, m.record["message"])))
    try:
        try:
            agente.rodar()
        except KeyboardInterrupt:
            pass
    finally:
        logger.remove(ident)

    erros = [texto for nivel, texto in mensagens if nivel == "ERROR"]
    assert len(erros) == 1 and "LAGOA_TOKEN" in erros[0] and "PC-01" in erros[0]
    assert not any("indisponível" in texto for _, texto in mensagens)
    assert modulo.ESPERA_TOKEN_RECUSADO in esperas


def test_outros_erros_http_seguem_como_lagoa_indisponivel(monkeypatch):
    agente = Agente(control_room="http://127.0.0.1:1", maquina="PC-01", capturar_logs=False)
    monkeypatch.setattr(agente, "_registrar_com_retry", lambda: None)
    monkeypatch.setattr(agente, "ciclo", lambda: (_ for _ in ()).throw(_erro_http(502)))
    mensagens: list[str] = []
    ident = logger.add(lambda m: mensagens.append(m.record["message"]), level="WARNING")
    try:
        agente.rodar(uma_vez=True)
    finally:
        logger.remove(ident)
    assert any("indisponível" in texto for texto in mensagens)
