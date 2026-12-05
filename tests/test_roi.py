"""Painel de resultados (ROI): horas e dinheiro economizados por automação."""

from __future__ import annotations

import threading
from datetime import date
from http.server import ThreadingHTTPServer

import pytest
import requests

from core.control_room import roi, servico
from core.control_room import servidor as servidor_orq
from core.control_room.banco import conectar

HOJE = date(2027, 1, 20)


def _job(processo_id: int, status: str, dia: str, minutos_robo: int = 2) -> int:
    with conectar() as conexao:
        cursor = conexao.execute(
            """
            INSERT INTO jobs (processo_id, status, criado_em, iniciado_em, finalizado_em)
            VALUES (?, ?, ?, ?, ?)
            """,
            (processo_id, status, f"{dia} 09:00:00", f"{dia} 09:00:00", f"{dia} 09:{minutos_robo:02d}:00"),
        )
        return int(cursor.lastrowid)


def _itens(job_id: int, concluidos: int, falhos: int = 0) -> None:
    fila = servico.criar_fila(f"fila-{job_id}")
    with conectar() as conexao:
        for status in ["concluido"] * concluidos + ["falhou"] * falhos:
            conexao.execute(
                "INSERT INTO itens_fila (fila_id, status, job_id, criado_em, atualizado_em) "
                "VALUES (?, ?, ?, '2027-01-19 09:00:00', '2027-01-19 09:00:00')",
                (fila["id"], status, job_id),
            )


def test_calcula_horas_valor_e_serie():
    notas = servico.criar_processo("emitir-notas", None, "app.x:rodar")
    conciliar = servico.criar_processo("conciliar", None, "app.y:rodar")
    servico.criar_processo("sem-uso", None, "app.z:rodar")
    roi.configurar(custo_hora="50,00", minutos_por_processo={notas["id"]: 6, conciliar["id"]: 30})

    # emitir-notas: 1 job que processou 10 itens (8 ok) + 1 job sem itens que falhou
    _itens(_job(notas["id"], "concluido", "2027-01-19"), concluidos=8, falhos=2)
    _job(notas["id"], "falhou", "2027-01-19")
    # conciliar: 2 execuções ok sem fila, uma fora do período de 7 dias
    _job(conciliar["id"], "concluido", "2027-01-20")
    _job(conciliar["id"], "concluido", "2027-01-01")

    semana = roi.calcular(7, hoje=HOJE)
    linhas = {p["nome"]: p for p in semana["processos"]}
    assert linhas["emitir-notas"]["unidades"] == 8
    assert linhas["emitir-notas"]["horas_economizadas"] == 0.8  # 8 × 6 min
    assert linhas["emitir-notas"]["taxa_sucesso"] == 50.0
    assert linhas["conciliar"]["unidades"] == 1
    assert linhas["conciliar"]["valor_economizado"] == 25.0  # 0,5 h × R$ 50
    assert "sem-uso" not in linhas  # sem execuções nem minutos: fica fora
    assert semana["totais"]["horas_economizadas"] == 1.3
    assert semana["totais"]["valor_economizado"] == 65.0
    assert len(semana["serie"]) == 7
    assert {p["dia"]: p["horas"] for p in semana["serie"]}["2027-01-19"] == 0.8

    mes = roi.calcular(30, hoje=HOJE)
    assert {p["nome"]: p for p in mes["processos"]}["conciliar"]["unidades"] == 2
    assert roi.calcular(13, hoje=HOJE)["dias"] == 30  # período fora da lista cai no padrão


def test_configurar_valida():
    processo = servico.criar_processo("p", None, "app.x:rodar")
    with pytest.raises(ValueError, match="Custo"):
        roi.configurar(custo_hora="caro")
    with pytest.raises(ValueError, match="Minutos"):
        roi.configurar(minutos_por_processo={processo["id"]: -1})
    with pytest.raises(KeyError):
        roi.configurar(minutos_por_processo={9999: 5})
    assert roi.obter_custo_hora() == 0.0
    sem_minutos = roi.calcular(30)
    assert sem_minutos["sem_minutos"] == []
    _job(processo["id"], "concluido", date.today().isoformat())
    assert roi.calcular(30)["sem_minutos"] == ["p"]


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
    email = f"{'-'.join(permissoes)}@x.com"
    servico.criar_papel(f"papel-{email}", permissoes=permissoes)
    servico.criar_usuario(email, email, "Senha-Teste-123", papeis=[f"papel-{email}"])
    sessao = requests.Session()
    resposta = sessao.post(
        f"{base}/api/orq/login", json={"email": email, "senha": "Senha-Teste-123"}, timeout=5
    )
    assert resposta.status_code == 200, resposta.text
    return sessao


def test_rotas_exigem_permissoes(lagoa):
    processo = servico.criar_processo("p", None, "app.x:rodar")
    assert requests.get(f"{lagoa}/api/orq/roi", timeout=5).status_code == 401
    leitor = _login(lagoa, ["relatorios.ver"])
    assert leitor.get(f"{lagoa}/api/orq/roi?dias=7", timeout=5).json()["dias"] == 7
    config = {"custo_hora": 40, "minutos": {str(processo["id"]): 3}}
    assert leitor.post(f"{lagoa}/api/orq/roi/config", json=config, timeout=5).status_code == 403
    gestor = _login(lagoa, ["processos.gerir"])
    assert gestor.get(f"{lagoa}/api/orq/roi", timeout=5).status_code == 403
    resposta = gestor.post(f"{lagoa}/api/orq/roi/config", json=config, timeout=5)
    assert resposta.status_code == 200 and resposta.json()["custo_hora"] == 40
    assert servico.listar_processos()[0]["minutos_manual"] == 3
    ruim = gestor.post(f"{lagoa}/api/orq/roi/config", json={"custo_hora": "x"}, timeout=5)
    assert ruim.status_code == 400
