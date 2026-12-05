"""Avisos, chaves de API e gatilhos por evento (aba Integrações)."""

from __future__ import annotations

import hashlib
import hmac
import json
import threading
from email.message import EmailMessage
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
import requests

from core.control_room import integracoes, servico
from core.control_room import servidor as servidor_orq
from core.control_room.agente import entrada_do_job
from core.robo import Robo


@pytest.fixture(autouse=True)
def avisos_sincronos(monkeypatch):
    """Entrega os avisos na hora (sem thread) para o teste conferir o resultado."""
    monkeypatch.setattr(integracoes, "_em_segundo_plano", lambda funcao, *args: funcao(*args))


@pytest.fixture
def receptor():
    """Servidor HTTP que guarda o que recebe (simula Teams, Slack ou o Cloud)."""
    recebidos: list[dict] = []

    class Manipulador(BaseHTTPRequestHandler):
        def do_POST(self):  # noqa: N802
            tamanho = int(self.headers.get("Content-Length") or 0)
            bruto = self.rfile.read(tamanho)
            recebidos.append({"corpo": json.loads(bruto), "bruto": bruto, "headers": dict(self.headers)})
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"ok")

        def log_message(self, *args):
            pass

    http = ThreadingHTTPServer(("127.0.0.1", 0), Manipulador)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{http.server_address[1]}/gancho", recebidos
    http.shutdown()
    http.server_close()


@pytest.fixture
def processo():
    return servico.criar_processo("robo-integracoes", None, "app.robos.x:rodar")


def _job_falho(processo):
    job = servico.criar_job(processo["id"])
    servico.reservar_proximo_job("pc-1")
    return servico.concluir_job(job["id"], False, "seletor não encontrado")


# --------------------------------------------------------------------------- avisos


def test_criar_aviso_valida_canal_destino_e_eventos():
    with pytest.raises(ValueError, match="Canal"):
        integracoes.criar_aviso("x", "fax", "1234", ["job_falhou"])
    with pytest.raises(ValueError, match="e-mails"):
        integracoes.criar_aviso("x", "email", "sem-arroba", ["job_falhou"])
    with pytest.raises(ValueError, match="URL"):
        integracoes.criar_aviso("x", "teams", "ftp://x", ["job_falhou"])
    with pytest.raises(ValueError, match="Eventos"):
        integracoes.criar_aviso("x", "slack", "https://hooks.slack.com/x", ["inventado"])
    aviso = integracoes.criar_aviso("Time", "email", "a@x.com; b@x.com", "job_falhou,job_sla")
    assert aviso["destino"] == "a@x.com, b@x.com"
    assert aviso["eventos"] == ["job_falhou", "job_sla"]


def test_job_que_falha_avisa_no_webhook_com_assinatura(receptor, processo):
    url, recebidos = receptor
    integracoes.criar_aviso("Cloud", "webhook", url, ["job_falhou"], segredo="s3gr3d0")
    integracoes.criar_aviso("Só concluídos", "webhook", url, ["job_concluido"])
    _job_falho(processo)
    assert len(recebidos) == 1
    pedido = recebidos[0]
    assert pedido["corpo"]["evento"] == "job_falhou"
    assert pedido["corpo"]["job"]["processo_nome"] == "robo-integracoes"
    assert pedido["corpo"]["job"]["mensagem"] == "seletor não encontrado"
    esperado = hmac.new(b"s3gr3d0", pedido["bruto"], hashlib.sha256).hexdigest()
    assert pedido["headers"]["X-Capivara-Assinatura"] == f"sha256={esperado}"
    aviso = integracoes.listar_avisos()[0]
    assert aviso["envios"] == 1 and aviso["ultimo_erro"] is None


def test_aviso_teams_e_filtro_por_processo(receptor, processo):
    url, recebidos = receptor
    outro = servico.criar_processo("outro-robo", None, "app.robos.y:rodar")
    integracoes.criar_aviso("Teams do outro", "teams", url, ["job_falhou"], processo_id=outro["id"])
    _job_falho(processo)
    assert recebidos == []  # aviso é só do outro robô
    integracoes.criar_aviso("Teams geral", "teams", url, ["job_falhou"])
    _job_falho(processo)
    assert "falhou" in recebidos[0]["corpo"]["text"]


def test_aviso_com_erro_fica_registrado_e_testar_responde():
    aviso = integracoes.criar_aviso("Quebrado", "slack", "http://127.0.0.1:9/nada", ["job_falhou"])
    resultado = integracoes.testar_aviso(aviso["id"])
    assert resultado["ok"] is False
    assert integracoes.obter_aviso(aviso["id"])["ultimo_erro"]


def test_sla_avisa_uma_vez(receptor, processo, monkeypatch):
    url, recebidos = receptor
    monkeypatch.setattr(integracoes, "LIMITE_JOB_SEGUNDOS", 60)
    integracoes.criar_aviso("SLA", "webhook", url, ["job_sla"])
    job = servico.criar_job(processo["id"])
    servico.reservar_proximo_job("pc-1")
    from core.control_room.banco import conectar

    with conectar() as conexao:
        conexao.execute(
            "UPDATE jobs SET iniciado_em = '2020-01-01 00:00:00' WHERE id = ?", (job["id"],)
        )
    assert integracoes.verificar_sla() == 1
    assert integracoes.verificar_sla() == 0
    assert recebidos[0]["corpo"]["evento"] == "job_sla"


# --------------------------------------------------------------------------- HTTP: chave e webhook


@pytest.fixture
def lagoa(monkeypatch):
    monkeypatch.setattr(servidor_orq, "LAGOA_AUTH", True)
    http = ThreadingHTTPServer(("127.0.0.1", 0), servidor_orq.ManipuladorControlRoom)
    http.rpa_esquema = "http"
    threading.Thread(target=http.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{http.server_address[1]}"
    http.shutdown()
    http.server_close()


def test_chave_de_api_dispara_job_com_entrada(lagoa, processo):
    chave = integracoes.criar_token_api("Capivara Cloud")
    assert chave["token"].startswith("capi_")
    corpo = {"processo": "robo-integracoes", "entrada": {"pedido": 42}}
    assert requests.post(f"{lagoa}/api/orq/jobs", json=corpo, timeout=5).status_code == 401
    resposta = requests.post(
        f"{lagoa}/api/orq/jobs",
        json=corpo,
        headers={"Authorization": f"Bearer {chave['token']}"},
        timeout=5,
    )
    assert resposta.status_code == 201, resposta.text
    job = resposta.json()["job"]
    assert json.loads(job["entrada"]) == {"pedido": 42}
    assert job["origem"] == "api:Capivara Cloud"
    # A chave não serve para o resto da administração.
    outra = requests.post(
        f"{lagoa}/api/orq/filas",
        json={"nome": "x"},
        headers={"Authorization": f"Bearer {chave['token']}"},
        timeout=5,
    )
    assert outra.status_code == 401
    integracoes.revogar_token_api(chave["id"])
    assert integracoes.validar_token_api(chave["token"]) is None


def test_webhook_de_entrada_cria_job(lagoa, processo):
    gatilho = integracoes.criar_gatilho("Pedido da loja", "webhook", processo["id"])
    token = gatilho["token"]
    resposta = requests.post(f"{lagoa}/api/orq/webhooks/{token}", json={"id": 7}, timeout=5)
    assert resposta.status_code == 202
    job = servico.obter_job(resposta.json()["job_id"])
    assert json.loads(job["entrada"]) == {"id": 7}
    assert job["origem"] == f"webhook:{gatilho['id']}"
    assert requests.post(f"{lagoa}/api/orq/webhooks/errado", json={}, timeout=5).status_code == 404
    integracoes.definir_gatilho_ativo(gatilho["id"], False)
    assert requests.post(f"{lagoa}/api/orq/webhooks/{token}", json={}, timeout=5).status_code == 404
    assert integracoes.obter_gatilho(gatilho["id"])["disparos"] == 1


# --------------------------------------------------------------------------- pasta e e-mail


def test_gatilho_de_pasta_dispara_so_para_arquivo_novo(tmp_path, processo):
    (tmp_path / "antigo.pdf").write_bytes(b"1")
    gatilho = integracoes.criar_gatilho(
        "Notas", "pasta", processo["id"], config={"pasta": str(tmp_path), "padrao": "*.pdf"}
    )
    assert integracoes.verificar_gatilhos_evento(forcar=gatilho["id"])["disparos"] == 0
    (tmp_path / "nova.pdf").write_bytes(b"22")
    (tmp_path / "ignorar.txt").write_text("x")
    assert integracoes.verificar_gatilhos_evento(forcar=gatilho["id"])["disparos"] == 1
    assert integracoes.verificar_gatilhos_evento(forcar=gatilho["id"])["disparos"] == 0
    job = servico.listar_jobs(limite=1)[0]
    assert json.loads(job["entrada"])["nome"] == "nova.pdf"
    with pytest.raises(ValueError, match="Pasta"):
        integracoes.criar_gatilho("x", "pasta", processo["id"], config={"pasta": "/nao/existe"})


class ImapFalso:
    def __init__(self, mensagens: dict[int, bytes]):
        self.mensagens = mensagens

    def uid(self, comando, *args):
        if comando == "search":
            return "OK", [" ".join(str(u) for u in sorted(self.mensagens)).encode()]
        return "OK", [(b"1", self.mensagens[int(args[0])])]

    def logout(self):
        pass


def _email(assunto: str, anexo: bytes | None = None) -> bytes:
    mensagem = EmailMessage()
    mensagem["Subject"] = assunto
    mensagem["From"] = "Fornecedor <nf@fornecedor.com>"
    mensagem.set_content("Segue a nota.")
    if anexo:
        mensagem.add_attachment(anexo, maintype="application", subtype="pdf", filename="nota.pdf")
    return mensagem.as_bytes()


def test_gatilho_de_email_salva_anexo_e_filtra_assunto(processo, monkeypatch, tmp_path):
    monkeypatch.setattr(integracoes, "PASTA_GATILHOS", tmp_path / "gatilhos")
    caixa = {1: _email("Antiga")}
    monkeypatch.setattr(integracoes, "_conectar_imap", lambda config: ImapFalso(caixa))
    gatilho = integracoes.criar_gatilho(
        "NF por e-mail", "email", processo["id"],
        config={"servidor": "imap.x.com", "usuario": "u", "senha": "s", "filtro_assunto": "nota"},
    )
    assert integracoes.verificar_gatilhos_evento(forcar=gatilho["id"])["disparos"] == 0
    caixa[2] = _email("Nota fiscal 123", anexo=b"%PDF")
    caixa[3] = _email("Promoção")
    assert integracoes.verificar_gatilhos_evento(forcar=gatilho["id"])["disparos"] == 1
    assert integracoes.verificar_gatilhos_evento(forcar=gatilho["id"])["disparos"] == 0
    entrada = json.loads(servico.listar_jobs(limite=1)[0]["entrada"])
    assert entrada["assunto"] == "Nota fiscal 123"
    assert entrada["remetente"].endswith("<nf@fornecedor.com>")
    assert open(entrada["anexos"][0], "rb").read() == b"%PDF"
    assert entrada["anexos"][0].startswith(str(tmp_path))
    assert integracoes.obter_gatilho(gatilho["id"])["config"]["senha"] == "••••••"


# --------------------------------------------------------------------------- robô recebe a entrada


def test_robo_recebe_entrada_do_job():
    assert entrada_do_job({"entrada": '{"a": 1}'}) == {"a": 1}
    assert entrada_do_job({"entrada": None}) == {}
    recebido = {}

    def fluxo(navegador=None, entrada=None):
        recebido.update(entrada)
        return True

    robo = Robo(nome="t", criar_navegador=False)
    assert robo.executar_fluxo("t", fluxo, entrada={"arquivo": "x.pdf"})
    assert recebido == {"arquivo": "x.pdf"}
