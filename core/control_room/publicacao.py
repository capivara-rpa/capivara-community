"""Publicação de robôs para os agentes: versões, rollback e versão por máquina.

Cada instalação de robô na Lagoa (.zip, Git ou Capivara Captura) gera um pacote
**determinístico** guardado em ``PASTA_DATA/publicados/<robo>/`` e uma linha em
``processo_versoes``. ``processos.versao_publicada`` diz qual versão os agentes devem
rodar: quando um agente recebe um job, compara o ``sha256`` com a cópia local, baixa o
pacote se mudou e informa a versão em uso (``maquina_robos``). Voltar uma versão é só
publicar a anterior de novo.
"""

from __future__ import annotations

import hashlib
import io
import json
import zipfile
from pathlib import Path
from typing import Any

from loguru import logger

from core.control_room.banco import agora_iso, conectar
from settings.parametros import PASTA_DATA

PASTA_PUBLICADOS = Path(PASTA_DATA) / "publicados"
_IGNORAR = {".venv", "__pycache__", ".git", ".pytest_cache"}
_DATA_FIXA = (2020, 1, 1, 0, 0, 0)  # zip igual para conteúdo igual (sha estável)


def zip_da_pasta(pasta: Path) -> bytes:
    """Compacta a pasta do robô de forma determinística (sem .venv/__pycache__/.git)."""
    memoria = io.BytesIO()
    with zipfile.ZipFile(memoria, "w", zipfile.ZIP_DEFLATED) as zipado:
        for arquivo in sorted(pasta.rglob("*")):
            relativo = arquivo.relative_to(pasta)
            if not arquivo.is_file() or _IGNORAR.intersection(relativo.parts):
                continue
            if arquivo.suffix in (".pyc", ".pyo"):
                continue
            info = zipfile.ZipInfo(relativo.as_posix(), date_time=_DATA_FIXA)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            zipado.writestr(info, arquivo.read_bytes())
    return memoria.getvalue()


def _linha(sql: str, parametros: tuple = ()) -> dict[str, Any] | None:
    with conectar() as conexao:
        linha = conexao.execute(sql, parametros).fetchone()
    return dict(linha) if linha else None


def registrar_versao(
    processo_id: int, pasta_robo: str | Path, versao: str | None = None, criado_por: str | None = None
) -> dict[str, Any]:
    """Guarda o pacote da pasta instalada como nova versão e a publica.

    Conteúdo igual a uma versão já guardada não cria versão nova (só republica).
    Mesmo rótulo com conteúdo diferente vira ``<versao>+2``, ``+3``...
    """
    pasta = Path(pasta_robo)
    conteudo = zip_da_pasta(pasta)
    sha = hashlib.sha256(conteudo).hexdigest()
    existente = _linha(
        "SELECT * FROM processo_versoes WHERE processo_id = ? AND sha256 = ?", (processo_id, sha)
    )
    if existente:
        return publicar(processo_id, existente["versao"]) or existente
    rotulo = str(versao or "").strip() or "0.0.0"
    with conectar() as conexao:
        usados = {
            linha["versao"]
            for linha in conexao.execute(
                "SELECT versao FROM processo_versoes WHERE processo_id = ?", (processo_id,)
            )
        }
    candidato, contador = rotulo, 1
    while candidato in usados:
        contador += 1
        candidato = f"{rotulo}+{contador}"
    destino = PASTA_PUBLICADOS / pasta.name / f"{candidato}-{sha[:12]}.zip"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(conteudo)
    with conectar() as conexao:
        conexao.execute(
            "INSERT INTO processo_versoes (processo_id, versao, arquivo, sha256, criado_por, criado_em) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (processo_id, candidato, str(destino), sha, criado_por, agora_iso()),
        )
    logger.info(f"[lagoa] robô '{pasta.name}' versão {candidato} guardada para os agentes")
    return publicar(processo_id, candidato) or {}


def publicar(processo_id: int, versao: str) -> dict[str, Any] | None:
    """Faz os agentes passarem a rodar esta versão (também serve de rollback)."""
    registro = _linha(
        "SELECT * FROM processo_versoes WHERE processo_id = ? AND versao = ?", (processo_id, versao)
    )
    if registro is None or not Path(registro["arquivo"]).is_file():
        return None
    with conectar() as conexao:
        conexao.execute(
            "UPDATE processos SET versao_publicada = ? WHERE id = ?", (versao, processo_id)
        )
    return registro


def pacote_publicado(processo_id: int | None) -> dict[str, Any] | None:
    """``{nome, versao, sha256}`` do pacote que os agentes devem usar (ou ``None``)."""
    if not processo_id:
        return None
    linha = _linha(
        """
        SELECT p.nome, v.versao, v.sha256
          FROM processos p
          JOIN processo_versoes v ON v.processo_id = p.id AND v.versao = p.versao_publicada
         WHERE p.id = ?
        """,
        (processo_id,),
    )
    return linha


def arquivo_publicado(processo_id: int) -> bytes | None:
    """Bytes do .zip da versão publicada (só arquivos dentro de ``PASTA_PUBLICADOS``)."""
    linha = _linha(
        """
        SELECT v.arquivo FROM processos p
          JOIN processo_versoes v ON v.processo_id = p.id AND v.versao = p.versao_publicada
         WHERE p.id = ?
        """,
        (processo_id,),
    )
    if linha is None:
        return None
    caminho = Path(linha["arquivo"]).resolve()
    if PASTA_PUBLICADOS.resolve() not in caminho.parents or not caminho.is_file():
        return None
    return caminho.read_bytes()


def registrar_versao_na_maquina(
    maquina_nome: str, processo_id: int, versao: str | None, sha256: str | None
) -> None:
    with conectar() as conexao:
        maquina = conexao.execute("SELECT id FROM maquinas WHERE nome = ?", (maquina_nome,)).fetchone()
        if maquina is None:
            raise KeyError(maquina_nome)
        conexao.execute(
            """
            INSERT INTO maquina_robos (maquina_id, processo_id, versao, sha256, atualizado_em)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT (maquina_id, processo_id) DO UPDATE SET
                versao = excluded.versao, sha256 = excluded.sha256,
                atualizado_em = excluded.atualizado_em
            """,
            (maquina["id"], processo_id, versao, sha256, agora_iso()),
        )


def detalhes(processo_id: int) -> dict[str, Any] | None:
    """Versões guardadas, a publicada e a versão em cada máquina."""
    processo = _linha(
        "SELECT id, nome, versao_publicada FROM processos WHERE id = ?", (processo_id,)
    )
    if processo is None:
        return None
    publicado = pacote_publicado(processo_id) or {}
    with conectar() as conexao:
        versoes = [
            {k: v for k, v in dict(linha).items() if k != "arquivo"}
            for linha in conexao.execute(
                "SELECT * FROM processo_versoes WHERE processo_id = ? ORDER BY id DESC", (processo_id,)
            )
        ]
        maquinas = [
            dict(linha)
            for linha in conexao.execute(
                """
                SELECT m.nome AS maquina, r.versao, r.sha256, r.atualizado_em
                  FROM maquina_robos r JOIN maquinas m ON m.id = r.maquina_id
                 WHERE r.processo_id = ? ORDER BY m.nome
                """,
                (processo_id,),
            )
        ]
    for maquina in maquinas:
        maquina["em_dia"] = bool(publicado) and maquina["sha256"] == publicado.get("sha256")
    return {**processo, "versoes": versoes, "maquinas": maquinas}


def resumo_por_processo() -> dict[int, dict[str, Any]]:
    """Para a tabela de Automações: versão publicada e quantas máquinas estão em dia."""
    with conectar() as conexao:
        linhas = conexao.execute(
            """
            SELECT p.id, p.versao_publicada, v.sha256,
                   (SELECT COUNT(*) FROM processo_versoes x WHERE x.processo_id = p.id) AS versoes,
                   (SELECT COUNT(*) FROM maquina_robos r WHERE r.processo_id = p.id) AS maquinas,
                   (SELECT COUNT(*) FROM maquina_robos r
                     WHERE r.processo_id = p.id AND r.sha256 = v.sha256) AS em_dia
              FROM processos p
              LEFT JOIN processo_versoes v ON v.processo_id = p.id AND v.versao = p.versao_publicada
            """
        ).fetchall()
    return {
        linha["id"]: {
            "versao": linha["versao_publicada"],
            "versoes": linha["versoes"],
            "maquinas": linha["maquinas"],
            "em_dia": linha["em_dia"],
        }
        for linha in linhas
        if linha["versoes"]
    }


def manifesto_local(pasta_robo: Path) -> dict[str, Any]:
    """Marca gravada pelo agente na pasta do robô sincronizado."""
    marca = pasta_robo / ".capivara-pacote.json"
    try:
        return json.loads(marca.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
