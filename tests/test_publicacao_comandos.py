"""Robôs publicados para os agentes (versões/rollback) e comandos para as máquinas."""

from __future__ import annotations

import base64
import io
import json
import threading
import zipfile
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest
import requests

from core.control_room import comandos, pacote, publicacao, servico
from core.control_room import servidor as servidor_orq
from core.control_room.agente import RAIZ_PROJETO, Agente

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
)


def _zip_robo(versao: str, mensagem: str = "oi") -> bytes:
    memoria = io.BytesIO()
    with zipfile.ZipFile(memoria, "w") as zipado:
        zipado.writestr("rpa.json", json.dumps({
            "nome": "robo_pub", "versao": versao, "entrada": "main.py", "funcao": "rodar",
        }))
        zipado.writestr("main.py", f"def rodar():\n    return {mensagem!r}\n")
    return memoria.getvalue()


@pytest.fixture
def robo(tmp_path):
    return pacote.instalar_zip(_zip_robo("1.0.0"), pasta_robos=str(tmp_path / "robos-lagoa"))


def test_instalar_guarda_versao_e_rollback(robo, tmp_path):
    processo_id = robo["processo"]["id"]
    publicado = publicacao.pacote_publicado(processo_id)
    assert publicado["nome"] == "robo_pub" and publicado["versao"] == "1.0.0"
    pasta = Path(robo["pasta"])
    (pasta / "__pycache__").mkdir()
    (pasta / "__pycache__" / "x.pyc").write_bytes(b"lixo")
    # conteúdo igual (cache ignorado) não cria versão nova; zip é determinístico
    publicacao.registrar_versao(processo_id, pasta, "1.0.0")
    assert len(publicacao.detalhes(processo_id)["versoes"]) == 1
    # mesmo rótulo com conteúdo novo vira 1.0.0+2 e é publicado
    (pasta / "main.py").write_text("def rodar():\n    return 'novo'\n")
    nova = publicacao.registrar_versao(processo_id, pasta, "1.0.0")
    assert nova["versao"] == "1.0.0+2"
    assert publicacao.pacote_publicado(processo_id)["versao"] == "1.0.0+2"
    # rollback
    assert publicacao.publicar(processo_id, "1.0.0")["versao"] == "1.0.0"
    conteudo = zipfile.ZipFile(io.BytesIO(publicacao.arquivo_publicado(processo_id)))
    assert "return 'oi'" in conteudo.read("main.py").decode()
    assert "__pycache__/x.pyc" not in conteudo.namelist()
    assert publicacao.publicar(processo_id, "9.9.9") is None
    assert servico.montar_painel()["publicacao"]["processos"][processo_id]["versoes"] == 2


@pytest.fixture
def lagoa():
    http = ThreadingHTTPServer(("127.0.0.1", 0), servidor_orq.ManipuladorControlRoom)
    http.rpa_esquema = "http"
    threading.Thread(target=http.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{http.server_address[1]}"
    http.shutdown()
    http.server_close()


def test_agente_baixa_a_versao_publicada_e_informa(lagoa, robo, tmp_path):
    processo_id = robo["processo"]["id"]
    servico.cadastrar_maquina("pc-pub")
    agente = Agente(control_room=lagoa, maquina="pc-pub", token="")
    agente.registrar()
    assert servico.obter_maquina_por_nome("pc-pub")["versao_agente"] == comandos.versao_da_lagoa()

    servico.criar_job(processo_id)
    job = agente._post("/api/orq/agente/pc-pub/proximo")["job"]
    assert job["pacote"]["versao"] == "1.0.0"
    pasta_agente = tmp_path / "robos-do-agente"
    assert agente.sincronizar_robo(job, pasta_robos=pasta_agente) is True
    assert "return 'oi'" in (pasta_agente / "robo_pub" / "main.py").read_text()
    assert agente.sincronizar_robo(job, pasta_robos=pasta_agente) is False  # já em dia
    maquinas = publicacao.detalhes(processo_id)["maquinas"]
    assert maquinas == [{**maquinas[0], "maquina": "pc-pub", "versao": "1.0.0", "em_dia": True}]

    # nova versão publicada: o .venv do robô sobrevive à troca
    (pasta_agente / "robo_pub" / ".venv").mkdir()
    pasta_lagoa = Path(robo["pasta"])
    (pasta_lagoa / "main.py").write_text("def rodar():\n    return 'v2'\n")
    publicacao.registrar_versao(processo_id, pasta_lagoa, "2.0.0")
    servico.criar_job(processo_id)
    job = agente._post("/api/orq/agente/pc-pub/proximo")["job"]
    assert agente.sincronizar_robo(job, pasta_robos=pasta_agente) is True
    assert "v2" in (pasta_agente / "robo_pub" / "main.py").read_text()
    assert (pasta_agente / "robo_pub" / ".venv").is_dir()

    # pacote adulterado (sha não confere) não é instalado
    job["pacote"] = {**job["pacote"], "sha256": "0" * 64}
    assert agente.sincronizar_robo(job, pasta_robos=pasta_agente) is False


def test_comandos_ciclo_completo(lagoa, monkeypatch):
    servico.cadastrar_maquina("pc-cmd")
    with pytest.raises(ValueError):
        comandos.criar("pc-cmd", "formatar_disco")
    with pytest.raises(KeyError):
        comandos.criar("nao-existe", "print_tela")

    criado = requests.post(f"{lagoa}/api/orq/maquinas/pc-cmd/comandos", json={"tipo": "print_tela"}, timeout=5)
    assert criado.status_code == 201
    repetido = comandos.criar("pc-cmd", "print_tela")
    assert repetido["id"] == criado.json()["comando"]["id"]  # não duplica pendente
    comandos.criar("pc-cmd", "reiniciar_agente")

    import core.rpa.tela as tela

    monkeypatch.setattr(tela, "capturar_tela_inteira", lambda destino: Path(destino).write_bytes(PNG) and Path(destino))
    reinicios = []
    agente = Agente(control_room=lagoa, maquina="pc-cmd", token="")
    monkeypatch.setattr(agente, "_reiniciar", lambda: reinicios.append(True))
    resposta = agente._post("/api/orq/agente/pc-cmd/proximo")
    assert [c["tipo"] for c in resposta["comandos"]] == ["print_tela", "reiniciar_agente"]
    agente.processar_comandos(resposta["comandos"])
    assert reinicios == [True]
    assert agente._post("/api/orq/agente/pc-cmd/proximo")["comandos"] == []  # entregues uma vez

    lista = requests.get(f"{lagoa}/api/orq/maquinas/pc-cmd/comandos", timeout=5).json()["comandos"]
    assert {c["tipo"]: c["status"] for c in lista} == {"print_tela": "concluido", "reiniciar_agente": "concluido"}
    print_id = next(c["id"] for c in lista if c["tipo"] == "print_tela")
    imagem = requests.get(f"{lagoa}/api/orq/comandos/{print_id}/imagem", timeout=5)
    assert imagem.status_code == 200 and imagem.content == PNG
    with pytest.raises(KeyError):  # não conclui duas vezes
        comandos.concluir(print_id, "pc-cmd", True)


def test_comando_expira(monkeypatch):
    servico.cadastrar_maquina("pc-off")
    comando = comandos.criar("pc-off", "print_tela")
    from core.control_room.banco import conectar

    with conectar() as conexao:
        conexao.execute(
            "UPDATE comandos_maquina SET criado_em = '2020-01-01 00:00:00' WHERE id = ?", (comando["id"],)
        )
    assert comandos.listar("pc-off")[0]["status"] == "expirado"
    assert comandos.entregar("pc-off") == []


def test_atualizar_agente_so_fora_do_git(lagoa, tmp_path):
    agente = Agente(control_room=lagoa, maquina="pc-up", token="")
    (tmp_path / "dev" / ".git").mkdir(parents=True)
    assert agente._comando_atualizar(tmp_path / "dev")["ok"] is False

    instalado = tmp_path / "instalado"
    (instalado / "app").mkdir(parents=True)
    (instalado / "agente.env").write_text("LAGOA_URL=x")
    resultado = agente._comando_atualizar(instalado)
    assert resultado["ok"] is True
    assert (instalado / "core" / "control_room" / "agente.py").is_file()
    assert (instalado / "agente.env").read_text() == "LAGOA_URL=x"  # config intocada
    assert comandos.calcular_versao(instalado) == comandos.calcular_versao(RAIZ_PROJETO)
