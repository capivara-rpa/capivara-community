"""Permissões da Lagoa testadas por HTTP de verdade (login → cookie → rota).

Sobe a Lagoa numa porta livre com o login ligado e confere, para usuários com
perfis diferentes, quem recebe 200, 401 ou 403 — inclusive a prioridade de
item da fila (``filas.itens_gerir`` ou ``filas.gerir``) e a regra de negar
por padrão para rotas POST sem permissão mapeada.
"""

from __future__ import annotations

import threading
from http.server import ThreadingHTTPServer

import pytest
import requests

from core.control_room import servico
from core.control_room import servidor as servidor_orq

SENHA = "Senha-Teste-123"


@pytest.fixture
def lagoa(monkeypatch):
    """Lagoa real em 127.0.0.1:<porta livre>, com login obrigatório."""
    monkeypatch.setattr(servidor_orq, "LAGOA_AUTH", True)
    servico.garantir_admin_padrao()
    http = ThreadingHTTPServer(("127.0.0.1", 0), servidor_orq.ManipuladorControlRoom)
    http.rpa_esquema = "http"
    thread = threading.Thread(target=http.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{http.server_address[1]}"
    http.shutdown()
    http.server_close()


def _sessao(base: str, email: str, permissoes: list[str] | None, admin: bool = False):
    """Cria o usuário (com um papel só dele) e devolve uma sessão HTTP logada."""
    papeis = []
    if permissoes is not None:
        papel = f"papel-{email}"
        servico.criar_papel(papel, permissoes=permissoes)
        papeis = [papel]
    servico.criar_usuario(email, email, SENHA, papeis=papeis, admin=admin)
    cliente = requests.Session()
    resposta = cliente.post(f"{base}/api/orq/login", json={"email": email, "senha": SENHA}, timeout=5)
    assert resposta.status_code == 200, resposta.text
    return cliente


@pytest.fixture
def item_id() -> int:
    fila = servico.criar_fila("fila-permissoes")
    servico.adicionar_itens(fila["id"], [{"cliente": "ACME"}])
    return servico.listar_itens(fila["id"])[0]["id"]


def _prioridade(cliente, base: str, item: int, valor: int = 5) -> requests.Response:
    return cliente.post(
        f"{base}/api/orq/itens/{item}/prioridade", json={"prioridade": valor}, timeout=5
    )


# ----------------------------------------------------------------------
# Prioridade de item
# ----------------------------------------------------------------------
def test_sem_login_prioridade_responde_401(lagoa, item_id):
    resposta = requests.post(
        f"{lagoa}/api/orq/itens/{item_id}/prioridade", json={"prioridade": 3}, timeout=5
    )
    assert resposta.status_code == 401


def test_usuario_sem_permissao_de_filas_recebe_403(lagoa, item_id):
    cliente = _sessao(lagoa, "operador@x.com", ["painel.ver", "jobs.ver", "jobs.disparar"])
    resposta = _prioridade(cliente, lagoa, item_id)
    assert resposta.status_code == 403
    assert "filas.itens_gerir" in resposta.json()["erro"]
    assert servico.obter_item_detalhe(item_id)["prioridade"] == 0


@pytest.mark.parametrize("permissao", ["filas.itens_gerir", "filas.gerir"])
def test_qualquer_permissao_de_itens_libera_a_prioridade(lagoa, item_id, permissao):
    cliente = _sessao(lagoa, f"gestor-{permissao}@x.com", ["painel.ver", permissao])
    resposta = _prioridade(cliente, lagoa, item_id, valor=9)
    assert resposta.status_code == 200, resposta.text
    assert servico.obter_item_detalhe(item_id)["prioridade"] == 9


def test_admin_sem_papel_define_prioridade(lagoa, item_id):
    cliente = _sessao(lagoa, "chefe@x.com", None, admin=True)
    assert _prioridade(cliente, lagoa, item_id, valor=4).status_code == 200


# ----------------------------------------------------------------------
# Outras rotas (regressão do mapeamento por prefixo)
# ----------------------------------------------------------------------
def test_criar_usuario_exige_usuarios_gerir(lagoa):
    cliente = _sessao(lagoa, "fila@x.com", ["painel.ver", "filas.gerir"])
    resposta = cliente.post(
        f"{lagoa}/api/orq/usuarios",
        json={"nome": "Intruso", "email": "intruso@x.com", "senha": "abc12345"},
        timeout=5,
    )
    assert resposta.status_code == 403
    assert "usuarios.gerir" in resposta.json()["erro"]


def test_rota_post_desconhecida_exige_permissao_restrita(lagoa):
    cliente = _sessao(lagoa, "quase-tudo@x.com", ["painel.ver", "jobs.disparar", "filas.gerir"])
    resposta = cliente.post(f"{lagoa}/api/orq/rota-que-nao-existe", json={}, timeout=5)
    # negar por padrão: barra antes mesmo de descobrir que a rota não existe
    assert resposta.status_code == 403
    assert "sistema.configurar" in resposta.json()["erro"]


def test_admin_em_rota_desconhecida_recebe_404(lagoa):
    cliente = _sessao(lagoa, "admin2@x.com", None, admin=True)
    resposta = cliente.post(f"{lagoa}/api/orq/rota-que-nao-existe", json={}, timeout=5)
    assert resposta.status_code == 404


# ----------------------------------------------------------------------
# Unidades: helper de permissão
# ----------------------------------------------------------------------
def test_tem_permissao_aceita_texto_ou_alternativas():
    assert servidor_orq._tem_permissao(["filas.gerir"], "filas.gerir")
    assert not servidor_orq._tem_permissao(["jobs.ver"], "filas.gerir")
    assert servidor_orq._tem_permissao(["filas.gerir"], ("filas.itens_gerir", "filas.gerir"))
    assert servidor_orq._tem_permissao(["filas.itens_gerir"], ("filas.itens_gerir", "filas.gerir"))
    assert not servidor_orq._tem_permissao([], ("filas.itens_gerir", "filas.gerir"))


def test_rota_de_prioridade_nao_e_rota_de_agente():
    rota = "/api/orq/itens/5/prioridade"
    assert not servidor_orq._rota_de_agente("POST", rota)
    assert servidor_orq._permissao_da_rota("POST", rota) == ("filas.itens_gerir", "filas.gerir")


def test_toda_permissao_mapeada_existe_no_catalogo():
    catalogo = set(servico.PERMISSOES_PADRAO)
    usadas: set[str] = {servidor_orq._PERMISSAO_NAO_MAPEADA}
    for _, _, permissao in servidor_orq._PERMISSOES_POR_PREFIXO:
        usadas |= {permissao} if isinstance(permissao, str) else set(permissao)
    assert usadas <= catalogo, usadas - catalogo
