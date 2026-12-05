"""Anexos dos jobs (ex.: print da tela no momento do erro).

O agente envia a imagem em base64 (``POST /api/orq/jobs/<id>/anexo``); a Lagoa guarda o
arquivo em ``PASTA_DATA/anexos/<job>/`` e o painel mostra no detalhe do job.
"""

from __future__ import annotations

import base64
import binascii
import re
from pathlib import Path
from typing import Any

from core.control_room.banco import agora_iso, conectar
from settings.parametros import PASTA_DATA

PASTA_ANEXOS = Path(PASTA_DATA) / "anexos"
TAMANHO_MAXIMO = 10 * 1024 * 1024
TIPOS = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}


def salvar_anexo(job_id: int, nome: str, conteudo_base64: str, tipo: str = "print") -> dict[str, Any]:
    """Guarda o anexo de um job e devolve o registro."""
    extensao = Path(str(nome or "")).suffix.lower()
    if extensao not in TIPOS:
        raise ValueError("Anexo aceito: imagem .png ou .jpg.")
    try:
        conteudo = base64.b64decode(conteudo_base64 or "", validate=True)
    except (binascii.Error, ValueError) as erro:
        raise ValueError("Conteúdo do anexo precisa estar em base64.") from erro
    if not conteudo:
        raise ValueError("Anexo vazio.")
    if len(conteudo) > TAMANHO_MAXIMO:
        raise ValueError("Anexo maior que 10 MB.")
    with conectar() as conexao:
        if conexao.execute("SELECT 1 FROM jobs WHERE id = ?", (job_id,)).fetchone() is None:
            raise KeyError(job_id)
    seguro = re.sub(r"[^A-Za-z0-9_.-]+", "-", Path(nome).name).strip("-.") or f"anexo{extensao}"
    pasta = PASTA_ANEXOS / str(job_id)
    pasta.mkdir(parents=True, exist_ok=True)
    caminho = pasta / seguro
    contador = 1
    while caminho.exists():
        caminho = pasta / f"{Path(seguro).stem}-{contador}{extensao}"
        contador += 1
    caminho.write_bytes(conteudo)
    with conectar() as conexao:
        cursor = conexao.execute(
            "INSERT INTO anexos (job_id, tipo, nome, caminho, criado_em) VALUES (?, ?, ?, ?, ?)",
            (job_id, tipo, caminho.name, str(caminho), agora_iso()),
        )
        anexo_id = int(cursor.lastrowid or 0)
    return {"id": anexo_id, "job_id": job_id, "tipo": tipo, "nome": caminho.name}


def listar_anexos(job_id: int) -> list[dict[str, Any]]:
    with conectar() as conexao:
        linhas = conexao.execute(
            "SELECT id, job_id, tipo, nome, criado_em FROM anexos WHERE job_id = ? ORDER BY id",
            (job_id,),
        ).fetchall()
    return [dict(linha) for linha in linhas]


def obter_arquivo(anexo_id: int) -> tuple[bytes, str] | None:
    """Conteúdo e content-type do anexo (só arquivos dentro da pasta de anexos)."""
    with conectar() as conexao:
        linha = conexao.execute("SELECT caminho FROM anexos WHERE id = ?", (anexo_id,)).fetchone()
    if linha is None:
        return None
    caminho = Path(linha["caminho"]).resolve()
    if PASTA_ANEXOS.resolve() not in caminho.parents or not caminho.is_file():
        return None
    return caminho.read_bytes(), TIPOS.get(caminho.suffix.lower(), "application/octet-stream")
