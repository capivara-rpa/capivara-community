"""Comandos para as máquinas: ver a tela, reiniciar e atualizar o agente.

O painel cria o comando (``comandos_maquina``); o agente recebe junto com a busca de
jobs, executa e devolve o resultado (com a imagem, no caso do print). Comandos não
entregues em ``EXPIRA_MINUTOS`` expiram — a máquina pode estar desligada.

A versão do agente é ``<versão da lib>+<hash do código>``: o painel compara com a da
Lagoa e mostra quem está desatualizado. ``atualizar_agente`` baixa o código da Lagoa
(``core``, ``settings``, ``bot_test``, ``scripts``) e reinicia o agente — só em
instalações feitas pelo instalador (nunca numa pasta com ``.git``, que é de
desenvolvimento) e não no binário (esse se atualiza pelo instalador novo).
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import io
import json
import zipfile
from datetime import datetime, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any

from core.control_room.banco import agora_iso, conectar
from settings.parametros import PASTA_DATA

TIPOS = {
    "print_tela": "Ver a tela agora",
    "reiniciar_agente": "Reiniciar o agente",
    "atualizar_agente": "Atualizar o agente",
}
EXPIRA_MINUTOS = 10
PASTA_TELAS = Path(PASTA_DATA) / "telas"
PREFIXOS_CODIGO = ("core/", "settings/", "bot_test/", "scripts/")
_TAMANHO_MAXIMO_TELA = 15 * 1024 * 1024


# --------------------------------------------------------------------------- versão do código


def _arquivos_codigo(raiz: Path) -> list[tuple[Path, str]]:
    arquivos = []
    for pasta in ("core", "settings", "bot_test"):
        base = raiz / pasta
        if base.is_dir():
            arquivos += [
                (arquivo, arquivo.relative_to(raiz).as_posix())
                for arquivo in sorted(base.rglob("*.py"))
                if "__pycache__" not in arquivo.parts
            ]
    instalador = raiz / "scripts" / "instalar_agente.py"
    if instalador.is_file():
        arquivos.append((instalador, "scripts/instalar_agente.py"))
    return arquivos


def calcular_versao(raiz: Path) -> str:
    """``2.1.0+1a2b3c4d``: versão da lib + hash do código do agente nesta pasta."""
    from capivara_rpa import __version__

    resumo = hashlib.sha256()
    for arquivo, relativo in _arquivos_codigo(raiz):
        resumo.update(relativo.encode())
        resumo.update(hashlib.sha256(arquivo.read_bytes()).digest())
    return f"{__version__}+{resumo.hexdigest()[:8]}"


@lru_cache(maxsize=1)
def versao_da_lagoa() -> str:
    from core.control_room.instalador import raiz_fontes

    return calcular_versao(raiz_fontes())


def pacote_de_atualizacao() -> bytes:
    """Zip só com o código do agente (sem token, sem robôs, sem ``.env``)."""
    from core.control_room.instalador import raiz_fontes

    memoria = io.BytesIO()
    with zipfile.ZipFile(memoria, "w", zipfile.ZIP_DEFLATED) as zipado:
        for arquivo, relativo in _arquivos_codigo(raiz_fontes()):
            zipado.writestr(zipfile.ZipInfo(relativo, date_time=(2020, 1, 1, 0, 0, 0)), arquivo.read_bytes())
    return memoria.getvalue()


def registrar_versao_agente(maquina: str, versao: str | None) -> None:
    if not versao:
        return
    with conectar() as conexao:
        conexao.execute(
            "UPDATE maquinas SET versao_agente = ? WHERE nome = ?", (str(versao)[:60], maquina)
        )


# --------------------------------------------------------------------------- comandos


def _maquina_id(nome: str) -> int:
    with conectar() as conexao:
        linha = conexao.execute("SELECT id FROM maquinas WHERE nome = ?", (nome,)).fetchone()
    if linha is None:
        raise KeyError(nome)
    return int(linha["id"])


def _publico(linha: dict[str, Any]) -> dict[str, Any]:
    comando = dict(linha)
    try:
        comando["resultado"] = json.loads(comando["resultado"]) if comando.get("resultado") else None
    except ValueError:
        comando["resultado"] = {"mensagem": comando["resultado"]}
    if comando["resultado"]:
        comando["tem_imagem"] = bool(comando["resultado"].pop("imagem", None))
    comando["rotulo"] = TIPOS.get(comando["tipo"], comando["tipo"])
    return comando


def _expirar() -> None:
    limite = (datetime.now() - timedelta(minutes=EXPIRA_MINUTOS)).strftime("%Y-%m-%d %H:%M:%S")
    with conectar() as conexao:
        conexao.execute(
            "UPDATE comandos_maquina SET status = 'expirado', concluido_em = ? "
            "WHERE status IN ('pendente', 'enviado') AND criado_em < ?",
            (agora_iso(), limite),
        )


def criar(maquina: str, tipo: str, criado_por: str | None = None) -> dict[str, Any]:
    if tipo not in TIPOS:
        raise ValueError(f"Comando desconhecido: {tipo}.")
    maquina_id = _maquina_id(maquina)
    _expirar()
    with conectar() as conexao:
        repetido = conexao.execute(
            "SELECT * FROM comandos_maquina WHERE maquina_id = ? AND tipo = ? "
            "AND status IN ('pendente', 'enviado')",
            (maquina_id, tipo),
        ).fetchone()
        if repetido:
            return _publico(repetido)
        cursor = conexao.execute(
            "INSERT INTO comandos_maquina (maquina_id, tipo, criado_por, criado_em) VALUES (?, ?, ?, ?)",
            (maquina_id, tipo, criado_por, agora_iso()),
        )
        linha = conexao.execute(
            "SELECT * FROM comandos_maquina WHERE id = ?", (cursor.lastrowid,)
        ).fetchone()
    return _publico(linha)


def entregar(maquina: str) -> list[dict[str, Any]]:
    """Comandos pendentes da máquina (marcados como enviados)."""
    try:
        maquina_id = _maquina_id(maquina)
    except KeyError:
        return []
    _expirar()
    with conectar() as conexao:
        linhas = conexao.execute(
            "UPDATE comandos_maquina SET status = 'enviado' "
            "WHERE maquina_id = ? AND status = 'pendente' RETURNING id, tipo",
            (maquina_id,),
        ).fetchall()
    return [{"id": linha["id"], "tipo": linha["tipo"]} for linha in sorted(linhas, key=lambda x: x["id"])]


def concluir(
    comando_id: int,
    maquina: str,
    ok: bool,
    mensagem: str | None = None,
    imagem_base64: str | None = None,
) -> dict[str, Any]:
    maquina_id = _maquina_id(maquina)
    resultado: dict[str, Any] = {"mensagem": (mensagem or "")[:500]}
    if imagem_base64:
        try:
            imagem = base64.b64decode(imagem_base64, validate=True)
        except (binascii.Error, ValueError) as erro:
            raise ValueError("Imagem precisa estar em base64.") from erro
        if len(imagem) > _TAMANHO_MAXIMO_TELA or not imagem.startswith(b"\x89PNG"):
            raise ValueError("Imagem da tela inválida (PNG até 15 MB).")
        PASTA_TELAS.mkdir(parents=True, exist_ok=True)
        caminho = PASTA_TELAS / f"{int(comando_id)}.png"
        caminho.write_bytes(imagem)
        resultado["imagem"] = caminho.name
    with conectar() as conexao:
        alteradas = conexao.execute(
            "UPDATE comandos_maquina SET status = ?, resultado = ?, concluido_em = ? "
            "WHERE id = ? AND maquina_id = ? AND status IN ('pendente', 'enviado')",
            ("concluido" if ok else "falhou", json.dumps(resultado, ensure_ascii=False),
             agora_iso(), comando_id, maquina_id),
        ).rowcount
        linha = conexao.execute("SELECT * FROM comandos_maquina WHERE id = ?", (comando_id,)).fetchone()
    if not alteradas or linha is None:
        raise KeyError(comando_id)
    return _publico(linha)


def listar(maquina: str, limite: int = 10) -> list[dict[str, Any]]:
    maquina_id = _maquina_id(maquina)
    _expirar()
    with conectar() as conexao:
        linhas = conexao.execute(
            "SELECT * FROM comandos_maquina WHERE maquina_id = ? ORDER BY id DESC LIMIT ?",
            (maquina_id, limite),
        ).fetchall()
    return [_publico(linha) for linha in linhas]


def imagem(comando_id: int) -> bytes | None:
    caminho = (PASTA_TELAS / f"{int(comando_id)}.png").resolve()
    if PASTA_TELAS.resolve() not in caminho.parents or not caminho.is_file():
        return None
    return caminho.read_bytes()
