"""Agente de execução (o "robot" que roda dentro de cada máquina).

Fica registrado na Lagoa, envia heartbeat, busca jobs direcionados à
sua máquina, executa o fluxo Python correspondente e devolve o resultado —
registrando o passo a passo no monitor (trace).

    python -m core.control_room.agente --maquina maquina-01
    python -m core.control_room.agente --maquina maquina-01 --tags "financeiro,sp"
    python -m core.control_room.agente --maquina maquina-01 --uma-vez   # testa 1 job
    python -m core.control_room.agente --maquina maquina-01 --fila clientes
    python -m core.control_room.agente --maquina maquina-01 --token <token-da-maquina>

Cada máquina pode ter o seu próprio token (emitido na aba Acessos da Lagoa
ou via ``POST /api/orq/maquinas/<nome>/token``). Sem ``--token`` o agente
usa ``LAGOA_TOKEN`` do ``.env``.

Cada máquina tem o seu próprio processo de agente. Para simular várias
máquinas, abra vários terminais com nomes diferentes.

Fluxos executados por um agente podem receber ``agente`` e ``item`` como
parâmetros opcionais (o agente injeta o que a função declarar)::

    def meu_fluxo(navegador=None, agente=None, item=None):
        usuario = agente.asset("portal_usuario")   # do vault
        dados = item.get("dados")                   # item da fila
"""

from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Callable
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import quote

import requests
from loguru import logger

# Garante que a raiz do projeto esteja no caminho de import
RAIZ_PROJETO = Path(__file__).resolve().parents[2]
if str(RAIZ_PROJETO) not in sys.path:
    sys.path.insert(0, str(RAIZ_PROJETO))

from core.control_room import ambiente  # noqa: E402
from core.logger import configurar_logger  # noqa: E402
from core.monitor import Monitor  # noqa: E402
from core.robo import Robo  # noqa: E402
from settings.parametros import (  # noqa: E402
    AGENTE_INTERVALO_CANCELAMENTO,
    AGENTE_ISOLAR_ROBOS,
    AGENTE_SINCRONIZAR_ROBOS,
    LAGOA_TOKEN,
    LAGOA_URL,
    PASTA_ROBOS,
)

from core.control_room.executar_robo import SEPARADOR_NIVEL  # noqa: E402

_NIVEIS_LOG = {"TRACE", "DEBUG", "INFO", "SUCCESS", "WARNING", "ERROR", "CRITICAL"}

# Mensagem gravada no job quando o subprocesso do robô é encerrado por cancelamento.
MENSAGEM_CANCELADO = "Job cancelado na Lagoa; robô encerrado."


def resolver_fluxo(caminho: str) -> Callable:
    """Resolve ``"pacote.modulo:funcao"`` para a função real."""
    modulo, separador, atributo = caminho.partition(":")
    if not separador or not atributo:
        raise ValueError(f"Fluxo inválido: {caminho!r}. Esperado 'modulo:funcao'.")
    return getattr(importlib.import_module(modulo), atributo)


def entrada_do_job(job: dict | None) -> dict:
    """``entrada`` do job (JSON no banco) como dicionário."""
    bruto = (job or {}).get("entrada")
    if not bruto:
        return {}
    if isinstance(bruto, dict):
        return bruto
    try:
        dados = json.loads(bruto)
    except (TypeError, ValueError):
        return {}
    return dados if isinstance(dados, dict) else {}


# Com o token recusado não adianta insistir a cada poucos segundos (o log enchia).
ESPERA_TOKEN_RECUSADO = 30

class Agente:
    """Agente que executa jobs de uma máquina."""

    def __init__(
        self,
        control_room: str,
        maquina: str,
        tags: str | None = None,
        intervalo: float = 3.0,
        capturar_logs: bool = True,
        fila: str | None = None,
        token: str | None = None,
        isolar_robos: bool | None = None,
        intervalo_cancelamento: float | None = None,
    ) -> None:
        self.base = control_room.rstrip("/")
        self.maquina = maquina
        self.tags = tags
        self.intervalo = intervalo
        self.capturar_logs = capturar_logs
        self.fila = fila
        self.token = token if token is not None else LAGOA_TOKEN
        self.isolar_robos = AGENTE_ISOLAR_ROBOS if isolar_robos is None else isolar_robos
        self._job_foi_cancelado = False
        self.intervalo_cancelamento = float(
            intervalo_cancelamento
            if intervalo_cancelamento is not None
            else AGENTE_INTERVALO_CANCELAMENTO
        )

    # ------------------------------------------------------------------
    def _cabecalhos(self) -> dict[str, str]:
        """Cabeçalhos extras (token do agente, quando configurado)."""
        if self.token:
            return {"Authorization": f"Bearer {self.token}"}
        return {}

    def _post(self, rota: str, dados: dict | None = None) -> dict:
        resposta = requests.post(
            f"{self.base}{rota}", json=dados or {}, timeout=30, headers=self._cabecalhos()
        )
        resposta.raise_for_status()
        return resposta.json()

    def _get(self, rota: str, params: dict | None = None) -> dict:
        resposta = requests.get(
            f"{self.base}{rota}", timeout=30, headers=self._cabecalhos(), params=params
        )
        resposta.raise_for_status()
        return resposta.json()

    def asset(self, nome: str) -> str | None:
        """Busca um asset (credencial/variável) na Lagoa.

        Uso dentro de um fluxo::

            usuario = agente.asset("portal_usuario")
            senha = agente.asset("portal_senha")
        """
        dados = self._get(f"/api/orq/assets/{nome}", params={"ator": self.maquina})
        return dados.get("valor")

    def credencial(self, nome: str, processo_id: int | None = None) -> dict | None:
        """Busca uma credencial completa (``{usuario, senha, ...}``) na Lagoa.

        Uso dentro de um fluxo::

            cred = agente.credencial("portal")
            usuario, senha = cred["usuario"], cred["senha"]
        """
        dados = self._get(
            f"/api/orq/credenciais/{nome}",
            params={"ator": self.maquina, "processo_id": processo_id},
        )
        return dados.get("credencial")

    def totp(self, nome: str) -> str | None:
        """Código de verificação em duas etapas (2FA) de uma credencial do tipo TOTP.

        O segredo fica na Lagoa; o robô recebe só o código atual::

            preencher_campo("#codigo", agente.totp("banco_2fa"))
        """
        return self.asset(nome)

    def entrada(self) -> dict:
        """Dados do evento que disparou o job (webhook, arquivo, e-mail, API).

        Dentro de um fluxo::

            arquivo = agente.entrada().get("arquivo")
        """
        return dict(getattr(self, "_entrada_atual", None) or {})

    def item_atual(self) -> dict | None:
        """Devolve o item da fila sendo processado neste ciclo (ou None).

        Dentro de um fluxo que consome filas, use::

            item = agente.item_atual()
        """
        return getattr(self, "_item_atual", None)

    def cancelado(self) -> bool:
        """Diz se o job em execução foi cancelado na Lagoa.

        Fluxos longos podem checar periodicamente para encerrar mais cedo::

            for linha in linhas:
                if agente and agente.cancelado():
                    logger.warning("Job cancelado — encerrando")
                    return False
                processar(linha)

        (A checagem é uma consulta HTTP; use com moderação.)
        """
        job = getattr(self, "_job_atual", None)
        if not job:
            return False
        try:
            dados = self._get(f"/api/orq/jobs/{job['id']}")
        except requests.RequestException:
            return False
        return (dados.get("job") or {}).get("status") == "cancelado"

    def pedir_aprovacao(
        self,
        titulo: str,
        detalhe: str | None = None,
        tempo_max: float = 24 * 3600,
        intervalo: float = 10.0,
    ) -> bool:
        """Pede a decisão de uma pessoa na Lagoa e espera a resposta.

        Devolve ``True`` se aprovado; ``False`` se rejeitado, expirado ou se o job
        foi cancelado enquanto esperava. Dentro de um fluxo::

            if not agente.pedir_aprovacao("Pagar R$ 12.000 ao fornecedor X?",
                                          detalhe="NF 123 · vencimento 10/01"):
                return False

        Quem tem a permissão "Decidir aprovações" responde na aba Aprovações
        (e recebe o aviso ``aprovacao_pendente``, se configurado).
        """
        job = getattr(self, "_job_atual", None) or {}
        espera = max(60, int(tempo_max))
        pedido = self._post(
            f"/api/orq/agente/{self.maquina}/aprovacao",
            {"titulo": titulo, "detalhe": detalhe, "job_id": job.get("id"), "expira_segundos": espera},
        )["aprovacao"]
        logger.info(f"Aguardando aprovação #{pedido['id']}: {titulo}")
        limite = time.monotonic() + espera + intervalo
        while time.monotonic() < limite:
            try:
                atual = self._get(f"/api/orq/agente/{self.maquina}/aprovacoes/{pedido['id']}")
                status = (atual.get("aprovacao") or {}).get("status")
            except requests.RequestException as erro:
                logger.warning(f"Falha ao consultar a aprovação (tentando de novo): {erro}")
                status = "pendente"
            if status == "aprovado":
                logger.success(f"Aprovação #{pedido['id']} concedida")
                return True
            if status in ("rejeitado", "expirado"):
                logger.warning(f"Aprovação #{pedido['id']} {status}")
                return False
            if self.cancelado():
                logger.warning("Job cancelado enquanto aguardava aprovação")
                return False
            time.sleep(intervalo)
        logger.warning(f"Aprovação #{pedido['id']} sem resposta no tempo limite")
        return False

    def enviar_anexo(self, job_id: int, caminho: str | Path, tipo: str = "print") -> bool:
        """Envia um arquivo (ex.: print do erro) para o detalhe do job na Lagoa."""
        import base64

        caminho = Path(caminho)
        if not caminho.is_file():
            return False
        try:
            self._post(
                f"/api/orq/jobs/{job_id}/anexo",
                {
                    "nome": caminho.name,
                    "tipo": tipo,
                    "conteudo_base64": base64.b64encode(caminho.read_bytes()).decode(),
                },
            )
        except requests.RequestException as erro:
            logger.warning(f"Não foi possível enviar o print para a Lagoa: {erro}")
            return False
        logger.info(f"Print do erro enviado para o job #{job_id}")
        return True

    def registrar(self) -> None:
        """Registra a máquina na Lagoa."""
        info = f"Python {sys.version.split()[0]}"
        self._post(
            f"/api/orq/agente/{self.maquina}/registrar",
            {"tags": self.tags, "ip": self._ip, "info": info, "versao_agente": self.versao_agente},
        )
        logger.success(f"Agente registrado como '{self.maquina}' (tag: {self.tags or '-'})")

    @property
    def versao_agente(self) -> str:
        if getattr(sys, "frozen", False):
            from capivara_rpa import __version__

            return f"{__version__}+binario"
        from core.control_room.comandos import calcular_versao

        return calcular_versao(RAIZ_PROJETO)

    # ------------------------------------------------------------------ robôs publicados
    def sincronizar_robo(self, job: dict, pasta_robos: Path | None = None) -> bool:
        """Baixa a versão publicada do robô do job, se a cópia local for outra.

        Devolve ``True`` se atualizou. Falhas de rede não impedem o job: ele roda com
        a cópia local (se existir) e o aviso fica no log.
        """
        pacote = job.get("pacote") or {}
        if not (pacote.get("nome") and pacote.get("sha256")) or not AGENTE_SINCRONIZAR_ROBOS:
            return False
        from core.control_room import pacote as pacotes
        from core.control_room.publicacao import manifesto_local

        base = Path(pasta_robos or PASTA_ROBOS)
        pasta = base / pacote["nome"]
        atualizou = False
        if manifesto_local(pasta).get("sha256") != pacote["sha256"]:
            try:
                resposta = requests.get(
                    f"{self.base}/api/orq/agente/{self.maquina}/pacotes/{job['processo_id']}",
                    timeout=120, headers=self._cabecalhos(),
                )
                resposta.raise_for_status()
                if hashlib.sha256(resposta.content).hexdigest() != pacote["sha256"]:
                    raise ValueError("pacote recebido não confere com o sha256 publicado")
                pasta = pacotes.sincronizar_zip(resposta.content, pacote["nome"], base)
            except (requests.RequestException, ValueError, OSError) as erro:
                logger.warning(f"Não foi possível atualizar o robô '{pacote['nome']}': {erro}")
                return False
            (pasta / ".capivara-pacote.json").write_text(
                json.dumps({"versao": pacote.get("versao"), "sha256": pacote["sha256"]}), encoding="utf-8"
            )
            logger.success(f"Robô '{pacote['nome']}' atualizado para a versão {pacote.get('versao')}")
            atualizou = True
        try:
            self._post(
                f"/api/orq/agente/{self.maquina}/robos",
                {"processo_id": job["processo_id"], "versao": pacote.get("versao"), "sha256": pacote["sha256"]},
            )
        except requests.RequestException:
            pass
        return atualizou

    # ------------------------------------------------------------------ comandos do painel
    def processar_comandos(self, pendentes: list[dict] | None) -> None:
        """Executa os comandos do painel (ver tela, reiniciar, atualizar)."""
        for comando in pendentes or []:
            tipo = comando.get("tipo")
            reiniciar = False
            corpo: dict = {"ok": False, "mensagem": ""}
            try:
                if tipo == "print_tela":
                    corpo = self._comando_print()
                elif tipo == "reiniciar_agente":
                    corpo, reiniciar = {"ok": True, "mensagem": "Reiniciando o agente."}, True
                elif tipo == "atualizar_agente":
                    corpo = self._comando_atualizar()
                    reiniciar = corpo["ok"]
                else:
                    corpo["mensagem"] = f"Comando desconhecido: {tipo}"
            except Exception as erro:  # noqa: BLE001 - comando nunca derruba o agente
                corpo = {"ok": False, "mensagem": str(erro)[:300]}
            logger.info(f"Comando '{tipo}': {corpo.get('mensagem') or ('ok' if corpo.get('ok') else 'falhou')}")
            try:
                self._post(f"/api/orq/agente/{self.maquina}/comandos/{comando['id']}", corpo)
            except requests.RequestException as erro:
                logger.warning(f"Não foi possível devolver o comando #{comando['id']}: {erro}")
            if reiniciar:
                self._reiniciar()

    def _comando_print(self) -> dict:
        import base64

        from core.rpa.tela import capturar_tela_inteira

        with tempfile.TemporaryDirectory(prefix="capi-tela-") as tmp:
            caminho = capturar_tela_inteira(Path(tmp) / "tela.png")
            if caminho is None:
                return {"ok": False, "mensagem": "Sem sessão gráfica para capturar a tela."}
            return {
                "ok": True,
                "mensagem": "Tela capturada.",
                "imagem_base64": base64.b64encode(caminho.read_bytes()).decode(),
            }

    def _comando_atualizar(self, raiz: Path | None = None) -> dict:
        import io
        import zipfile

        from core.control_room.comandos import PREFIXOS_CODIGO

        raiz = Path(raiz or RAIZ_PROJETO)
        if getattr(sys, "frozen", False):
            return {"ok": False, "mensagem": "Agente em binário: atualize baixando o instalador novo."}
        if (raiz / ".git").exists():
            return {"ok": False, "mensagem": "Pasta de desenvolvimento (git): atualize com git pull."}
        resposta = requests.get(
            f"{self.base}/api/orq/agente/{self.maquina}/atualizacao", timeout=120, headers=self._cabecalhos()
        )
        resposta.raise_for_status()
        arquivos = 0
        with zipfile.ZipFile(io.BytesIO(resposta.content)) as zipado:
            for info in zipado.infolist():
                nome = info.filename.replace("\\", "/")
                if info.is_dir() or not nome.startswith(PREFIXOS_CODIGO) or ".." in nome.split("/"):
                    continue
                destino = raiz / nome
                destino.parent.mkdir(parents=True, exist_ok=True)
                temporario = destino.with_name(destino.name + ".novo")
                temporario.write_bytes(zipado.read(info))
                os.replace(temporario, destino)
                arquivos += 1
        return {"ok": True, "mensagem": f"{arquivos} arquivo(s) atualizados; reiniciando."}

    def _reiniciar(self) -> None:
        """Troca o processo atual por um agente novo (mesmos argumentos)."""
        logger.warning("Reiniciando o agente...")
        if getattr(sys, "frozen", False):
            os.execv(sys.executable, [sys.executable, *sys.argv[1:]])
        ambiente_novo = dict(os.environ)
        ambiente_novo["PYTHONPATH"] = os.pathsep.join(
            [str(RAIZ_PROJETO), *[c for c in ambiente_novo.get("PYTHONPATH", "").split(os.pathsep) if c]]
        )
        os.chdir(RAIZ_PROJETO)
        os.execve(
            sys.executable, [sys.executable, "-m", "core.control_room.agente", *sys.argv[1:]], ambiente_novo
        )

    @property
    def _ip(self) -> str:
        try:
            return socket.gethostbyname(socket.gethostname())
        except OSError:
            return "127.0.0.1"

    # ------------------------------------------------------------------
    def ciclo(self) -> bool:
        """Busca, executa e reporta um job. Retorna True se executou algum."""
        if self.fila:
            return self.ciclo_fila()

        resposta = self._post(f"/api/orq/agente/{self.maquina}/proximo")
        self.processar_comandos(resposta.get("comandos"))
        job = resposta.get("job")
        if not job:
            return False

        logger.info(f"Job #{job['id']} recebido: {job['processo_nome']}")
        execucao_id, sucesso, mensagem = self.executar(job)

        self._post(f"/api/orq/jobs/{job['id']}/execucao", {"execucao_id": execucao_id})
        self._post(
            f"/api/orq/jobs/{job['id']}/concluir",
            {"sucesso": sucesso, "mensagem": mensagem},
        )
        return True

    def ciclo_fila(self) -> bool:
        """Consome o próximo item de uma fila como um job (estilo filas de RPA)."""
        try:
            self.processar_comandos(self._get(f"/api/orq/agente/{self.maquina}/comandos").get("comandos"))
        except requests.RequestException:
            pass
        resposta = self._post(
            f"/api/orq/filas/{quote(self.fila)}/proximo", {"maquina": self.maquina}
        )
        item = resposta.get("item")
        if not item:
            return False

        self._item_atual = item
        try:
            job = resposta.get("job")
            if not job:
                logger.warning(
                    f"A fila '{self.fila}' não tem processo executor; abandonando item #{item['id']}"
                )
                self._post(
                    f"/api/orq/itens/{item['id']}/abandonar",
                    {"mensagem": "fila sem processo executor"},
                )
                return True

            logger.info(
                f"Item #{item['id']} da fila '{self.fila}' → job #{job['id']}"
                + (f" (ref: {item.get('referencia')})" if item.get("referencia") else "")
            )
            execucao_id, sucesso, mensagem = self.executar(job, item=item)

            self._post(f"/api/orq/jobs/{job['id']}/execucao", {"execucao_id": execucao_id})
            self._post(
                f"/api/orq/jobs/{job['id']}/concluir",
                {"sucesso": sucesso, "mensagem": mensagem},
            )
            self._post(
                f"/api/orq/itens/{item['id']}/resultado",
                {"sucesso": sucesso, "mensagem": mensagem},
            )
            return True
        finally:
            self._item_atual = None

    def executar(self, job: dict, item: dict | None = None) -> tuple[int, bool, str]:
        """Executa o fluxo do job e devolve (execucao_id, sucesso, mensagem).

        O fluxo recebe **apenas** os parâmetros que declarar. Além do
        ``navegador`` (automático), ele pode receber:
        - ``agente``: para ``agente.asset(...)`` e ``agente.item_atual()``;
        - ``item``: o item da fila (dicionário) que está sendo processado.

        Cada job roda num **subprocesso** próprio: o código do robô é
        recarregado a cada execução, uma falha/travamento do robô não derruba
        o agente, as variáveis de ambiente ficam isoladas e o cancelamento
        encerra o processo. Se o robô tiver um ``requirements.txt`` próprio, o
        subprocesso usa o ``.venv`` dele; senão, o Python do agente.
        """
        self._job_atual = job
        self._entrada_atual = entrada_do_job(job)
        self.sincronizar_robo(job)
        try:
            return self._executar_fluxo(job, item)
        finally:
            self._job_atual = None
            self._entrada_atual = None

    def _ambiente_do_robo(self, nome: str) -> Path | None:
        """Devolve o interpretador do ``.venv`` do robô (ou None se dispensa)."""
        pasta = Path(PASTA_ROBOS) / nome
        if not pasta.is_dir():
            return None
        return ambiente.garantir_ambiente(nome, pasta)

    def _interpretador_do_job(self, nome: str) -> Path | None:
        """Python que vai rodar o robô em subprocesso (ou None = mesmo processo).

        - robô com ``requirements.txt`` → ``.venv`` dele;
        - senão, com isolamento ligado → o Python do próprio agente;
        - binário empacotado (PyInstaller) sem ``.venv`` → mesmo processo, pois
          ``sys.executable`` é o próprio agente, não um interpretador.
        """
        python_venv = self._ambiente_do_robo(nome)
        if python_venv is not None:
            return python_venv
        if self.isolar_robos and not getattr(sys, "frozen", False):
            return Path(sys.executable)
        return None

    def _pythonpath(self) -> str:
        """PYTHONPATH do subprocesso: raiz do projeto + site-packages do agente."""
        caminhos = [str(RAIZ_PROJETO)]
        for caminho in sys.path:
            if not caminho or caminho in caminhos:
                continue
            if "site-packages" in caminho or "dist-packages" in caminho:
                caminhos.append(caminho)
        return os.pathsep.join(caminhos)

    @staticmethod
    def _variaveis_do_job(job: dict) -> dict[str, str]:
        """Variáveis de ambiente configuradas para a automação do job."""
        bruto = job.get("processo_variaveis")
        if not bruto:
            return {}
        try:
            dados = json.loads(bruto) if isinstance(bruto, str) else bruto
        except (TypeError, ValueError):
            logger.warning(f"[lagoa] variáveis inválidas no job #{job.get('id')}; ignorando")
            return {}
        if not isinstance(dados, dict):
            return {}
        return {
            str(chave): "" if valor is None else str(valor)
            for chave, valor in dados.items()
        }

    @contextmanager
    def _ambiente_com_variaveis(self, variaveis: dict[str, str]):
        """Aplica variáveis no processo atual e restaura o ambiente ao sair."""
        anteriores: dict[str, str | None] = {}
        try:
            for chave, valor in variaveis.items():
                anteriores[chave] = os.environ.get(chave)
                os.environ[chave] = valor
            yield
        finally:
            for chave, valor in anteriores.items():
                if valor is None:
                    os.environ.pop(chave, None)
                else:
                    os.environ[chave] = valor

    def _rodar_em_subprocesso(
        self,
        job: dict,
        python: Path,
        item: dict | None,
        variaveis: dict[str, str] | None = None,
    ) -> tuple[bool, str]:
        """Executa o robô num subprocesso com o interpretador ``python``.

        Repassa o stdout do robô para o log (e daí para o trace) e, enquanto
        ele roda, consulta a Lagoa a cada ``intervalo_cancelamento`` segundos:
        se o job foi cancelado, encerra o subprocesso (``terminate`` e, se não
        sair, ``kill``).
        """
        nome = job["processo_nome"]
        variaveis = variaveis or {}
        config = {
            "fluxo": job["fluxo"],
            "nome": nome,
            "usa_navegador": bool(job.get("usa_navegador")),
            "item": item,
            "entrada": entrada_do_job(job),
            "job_id": job.get("id"),
            "control_room": self.base,
            "token": self.token,
            "maquina": self.maquina,
        }
        amb = os.environ.copy()
        amb.update(variaveis)
        amb["PYTHONPATH"] = self._pythonpath()
        amb["PYTHONUNBUFFERED"] = "1"

        with tempfile.TemporaryDirectory(prefix="rpa-robo-") as tmp:
            config_path = Path(tmp) / "config.json"
            resultado_path = Path(tmp) / "resultado.json"
            config_path.write_text(json.dumps(config, ensure_ascii=False), encoding="utf-8")
            logger.info(f"[ambiente] executando em subprocesso: {python}")
            processo = subprocess.Popen(
                [
                    str(python),
                    "-m",
                    "core.control_room.executar_robo",
                    str(config_path),
                    str(resultado_path),
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                env=amb,
                cwd=str(RAIZ_PROJETO),
            )
            leitor = threading.Thread(
                target=self._repassar_saida, args=(processo,), daemon=True
            )
            leitor.start()
            cancelado = self._aguardar_processo(processo)
            leitor.join(timeout=5)

            if cancelado:
                self._job_foi_cancelado = True
                logger.warning(f"Job #{job.get('id')} cancelado na Lagoa; robô encerrado.")
                return False, MENSAGEM_CANCELADO
            if resultado_path.is_file():
                dados = json.loads(resultado_path.read_text(encoding="utf-8"))
                self._print_do_erro = dados.get("print")
                return bool(dados.get("sucesso")), str(dados.get("mensagem") or "")
            return False, f"O robô terminou sem resultado (código {processo.returncode})."

    # Compatibilidade: nome antigo, de quando só robôs com .venv rodavam em subprocesso.
    _rodar_no_venv = _rodar_em_subprocesso

    @staticmethod
    def _repassar_saida(processo: subprocess.Popen) -> None:
        """Lê o stdout do robô linha a linha e manda para o log do agente."""
        if processo.stdout is None:
            return
        for linha in processo.stdout:
            texto = linha.rstrip("\n")
            if not texto:
                continue
            nivel, separador, mensagem = texto.partition(SEPARADOR_NIVEL)
            if separador and nivel in _NIVEIS_LOG:
                logger.log(nivel, mensagem)
            else:  # linha sem nível (print, traceback): segue como INFO
                logger.info(texto)

    def _aguardar_processo(self, processo: subprocess.Popen) -> bool:
        """Espera o subprocesso terminar; devolve True se foi encerrado por cancelamento."""
        while True:
            try:
                processo.wait(timeout=self.intervalo_cancelamento)
                return False
            except subprocess.TimeoutExpired:
                pass
            if self.cancelado():
                self._encerrar_processo(processo)
                return True

    @staticmethod
    def _encerrar_processo(processo: subprocess.Popen, espera: float = 10.0) -> None:
        processo.terminate()
        try:
            processo.wait(timeout=espera)
        except subprocess.TimeoutExpired:
            processo.kill()
            processo.wait()

    def _executar_fluxo(self, job: dict, item: dict | None) -> tuple[int, bool, str]:
        nome = job["processo_nome"]

        robo = Robo(nome=nome, criar_navegador=bool(job.get("usa_navegador")))
        monitor = Monitor(nome, mensagem=f"job #{job['id']}", capturar_logs=self.capturar_logs)
        execucao_id = monitor.execucao_id
        monitor.capturar_logs()

        sucesso = False
        mensagem = ""
        self._job_foi_cancelado = False
        self._print_do_erro = None
        variaveis = self._variaveis_do_job(job)
        if variaveis:
            logger.info(
                f"[ambiente] {len(variaveis)} variável(is) de ambiente aplicada(s) ao job #{job['id']}"
            )
        try:
            python = self._interpretador_do_job(nome)
            if python is not None:
                sucesso, mensagem = self._rodar_em_subprocesso(job, python, item, variaveis)
            else:
                funcao = resolver_fluxo(job["fluxo"])
                if job.get("usa_navegador"):
                    robo.iniciar()
                with self._ambiente_com_variaveis(variaveis):
                    sucesso = robo.executar_fluxo(
                        nome, funcao, agente=self, item=item, entrada=entrada_do_job(job)
                    )
        except Exception as erro:  # noqa: BLE001
            mensagem = f"Erro no agente: {erro}"
            logger.error(mensagem)
        finally:
            if robo.print_do_erro:
                self._print_do_erro = str(robo.print_do_erro)
            robo.finalizar()
            monitor.parar_captura()
        if not sucesso and self._print_do_erro and job.get("id"):
            self.enviar_anexo(job["id"], self._print_do_erro)

        # Falhou? Pode ter sido cancelamento: encerrado pelo agente (subprocesso)
        # ou o robô parou sozinho ao ver ``agente.cancelado()`` (mesmo processo).
        cancelado = not sucesso and (self._job_foi_cancelado or self.cancelado())
        if cancelado:
            mensagem = mensagem or MENSAGEM_CANCELADO
            monitor.cancelado(mensagem)
        elif sucesso:
            mensagem = mensagem or "Executado com sucesso"
            monitor.finalizar(mensagem)
        else:
            mensagem = mensagem or "Fluxo retornou falha"
            monitor.falha(mensagem)

        situacao = "concluído" if sucesso else ("cancelado" if cancelado else "falhou")
        logger.success(f"Job #{job['id']} {situacao}")
        return execucao_id, sucesso, mensagem

    # ------------------------------------------------------------------
    def rodar(self, uma_vez: bool = False) -> None:
        """Loop principal do agente."""
        self._registrar_com_retry()
        logger.info(f"Aguardando jobs para '{self.maquina}'... (Ctrl+C para sair)")
        token_recusado = False
        while True:
            try:
                executou = self.ciclo()
                token_recusado = False
            except requests.HTTPError as erro:
                executou = False
                if erro.response is not None and erro.response.status_code == 401:
                    if not token_recusado:
                        logger.error(
                            f"A Lagoa recusou o token da máquina '{self.maquina}' (401): ele foi "
                            "revogado ou trocado (baixar o instalador de novo gera um token novo). "
                            "Atualize LAGOA_TOKEN nesta máquina e reinicie o agente."
                        )
                    token_recusado = True
                    if not uma_vez:
                        time.sleep(ESPERA_TOKEN_RECUSADO)
                else:
                    logger.warning(f"Lagoa indisponível ({erro}). Tentando de novo...")
            except requests.RequestException as erro:
                logger.warning(f"Lagoa indisponível ({erro}). Tentando de novo...")
                executou = False

            if uma_vez:
                return
            if not executou:
                time.sleep(self.intervalo)

    def _registrar_com_retry(self) -> None:
        """Registra a máquina; insiste se a Lagoa estiver fora do ar.

        Um erro 401 (token ausente/inválido) é definitivo: avisa e encerra.
        """
        while True:
            try:
                self.registrar()
                return
            except requests.HTTPError as erro:
                if erro.response is not None and erro.response.status_code == 401:
                    logger.error(
                        "Lagoa recusou o agente (401). Confira o token "
                        "(--token ou LAGOA_TOKEN no .env)."
                    )
                    raise
                if erro.response is not None and erro.response.status_code == 403:
                    detalhe = ""
                    try:
                        detalhe = str(erro.response.json().get("erro") or "")
                    except ValueError:
                        detalhe = erro.response.text or ""
                    logger.error(f"Lagoa recusou o agente (403). {detalhe}".strip())
                    raise
                logger.warning(f"Falha ao registrar ({erro}). Tentando de novo...")
            except requests.RequestException as erro:
                logger.warning(f"Lagoa indisponível ({erro}). Tentando de novo...")
            time.sleep(self.intervalo)


def main() -> None:
    parser = argparse.ArgumentParser(description="Agente de execução de robôs.")
    parser.add_argument(
        "--lagoa",
        "--control-room",
        dest="control_room",
        metavar="URL",
        default=LAGOA_URL,
        help="URL da Lagoa",
    )
    parser.add_argument("--maquina", default=socket.gethostname(), help="Nome desta máquina")
    parser.add_argument("--tags", default=None, help="Tags separadas por vírgula")
    parser.add_argument("--intervalo", type=float, default=3.0, help="Segundos entre consultas")
    parser.add_argument("--uma-vez", action="store_true", help="Executa no máximo 1 job e sai")
    parser.add_argument("--sem-captura", action="store_true", help="Não capturar logs no trace")
    parser.add_argument(
        "--fila",
        default=None,
        help="Consome itens de uma fila (o job é criado pelo processo executor da fila)",
    )
    parser.add_argument(
        "--token",
        default=LAGOA_TOKEN,
        help="Token do agente (Authorization: Bearer). Default: LAGOA_TOKEN do .env",
    )
    opcoes = parser.parse_args()

    configurar_logger(nome_processo=f"agente-{opcoes.maquina}")
    agente = Agente(
        control_room=opcoes.control_room,
        maquina=opcoes.maquina,
        tags=opcoes.tags,
        intervalo=opcoes.intervalo,
        capturar_logs=not opcoes.sem_captura,
        fila=opcoes.fila,
        token=opcoes.token,
    )
    try:
        agente.rodar(uma_vez=opcoes.uma_vez)
    except KeyboardInterrupt:
        logger.info("Agente encerrado.")
    except requests.HTTPError as erro:
        logger.error(f"Agente encerrado por erro HTTP: {erro}")
        sys.exit(1)


if __name__ == "__main__":
    main()
