"""Gera o pacote de instalação do agente da Lagoa com token embutido.

O ZIP devolvido ao painel já contém:

- ``agente.env`` com URL da Lagoa, nome/tags da máquina e o token recém-emitido;
- o código necessário para o agente (``core``, ``settings``, ``bot_test`` e
  ``app/robos`` do servidor);
- ``instalar.bat`` (Windows) e ``instalar.sh`` (macOS/Linux), que chamam
  ``scripts/instalar_agente.py`` sem pedir o token no terminal.

O token é segredo: o ZIP não deve ser compartilhado nem versionado.
"""
from __future__ import annotations

import io
import re
import sys
import unicodedata
import zipfile
from collections.abc import Iterable
from pathlib import Path

from settings.parametros import PASTA_ROBOS

REQUISITOS = """requests>=2.31.0
loguru>=0.7.2
rich>=13.7.0
python-dotenv>=1.0.0
cryptography==42.0.8
pyzipper>=0.3.6
"""

INSTALAR_BAT = """@echo off
cd /d "%~dp0"
set PY=python
where python >nul 2>nul || set PY=py -3
%PY% scripts\\instalar_agente.py --config-dir "%~dp0" --usar-config --instalar-deps
echo.
pause
"""

INSTALAR_SH = """#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
PYTHON="${PYTHON:-}"
if [ -z "$PYTHON" ]; then
    for candidato in python3.11 python3 python; do
        if command -v "$candidato" >/dev/null 2>&1; then
            PYTHON="$(command -v "$candidato")"
            break
        fi
    done
fi
if [ -z "$PYTHON" ]; then
    echo "Instale Python 3.11+ ou defina PYTHON=/caminho/do/python." >&2
    exit 1
fi
"$PYTHON" scripts/instalar_agente.py --config-dir "$PWD" --usar-config --instalar-deps
"""


def raiz_fontes() -> Path:
    """Raiz de onde copiar o código do agente (fonte ou bundle PyInstaller)."""
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return Path(__file__).resolve().parents[2]


def nome_arquivo(nome: str) -> str:
    """Nome seguro para o download (sem acentos, espaços ou ``..``)."""
    bruto = unicodedata.normalize("NFKD", str(nome).strip().lower())
    ascii_nome = bruto.encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_nome).strip("-") or "maquina"
    return f"capivara-agente-{slug}.zip"


def _info(nome: str, modo: int = 0o644) -> zipfile.ZipInfo:
    info = zipfile.ZipInfo(nome, date_time=(2026, 1, 1, 0, 0, 0))
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = modo << 16
    return info


def _valor(texto: object, chave: str) -> str:
    resultado = "" if texto is None else str(texto)
    if "\n" in resultado or "\r" in resultado:
        raise ValueError(f"Valor inválido para {chave} (quebra de linha)")
    return resultado


def _arquivos_codigo(raiz: Path, pasta_robos: Path) -> Iterable[tuple[Path, str]]:
    pastas = (
        ("core", raiz / "core"),
        ("settings", raiz / "settings"),
        ("bot_test", raiz / "bot_test"),
    )
    for _, base in pastas:
        if not base.exists():
            continue
        for arquivo in sorted(base.rglob("*.py")):
            if "__pycache__" in arquivo.parts:
                continue
            yield arquivo, str(arquivo.relative_to(raiz))

    instalador = raiz / "scripts" / "instalar_agente.py"
    if instalador.exists():
        yield instalador, "scripts/instalar_agente.py"

    if pasta_robos.exists():
        for arquivo in sorted(pasta_robos.rglob("*")):
            if not arquivo.is_file() or "__pycache__" in arquivo.parts:
                continue
            if arquivo.suffix.lower() not in {".py", ".json", ".txt", ".md"}:
                continue
            destino = Path("app/robos") / arquivo.relative_to(pasta_robos)
            yield arquivo, str(destino)


def gerar_pacote(
    nome: str,
    token: str,
    *,
    url: str,
    tags: str | None = None,
    fila: str | None = None,
    raiz: Path | None = None,
    pasta_robos: Path | None = None,
) -> bytes:
    """Monta em memória o ZIP que instala o agente já autenticado."""
    base = (raiz or raiz_fontes()).resolve()
    robos = (pasta_robos or PASTA_ROBOS).resolve()

    ambiente = "\n".join(
        [
            f"LAGOA_URL={_valor(url, 'LAGOA_URL')}",
            f"LAGOA_TOKEN={_valor(token, 'LAGOA_TOKEN')}",
            f"CAPIVARA_MAQUINA={_valor(nome, 'CAPIVARA_MAQUINA')}",
            f"CAPIVARA_TAGS={_valor(tags, 'CAPIVARA_TAGS')}",
            f"CAPIVARA_FILA={_valor(fila, 'CAPIVARA_FILA')}",
            "",
        ]
    ).encode("utf-8")

    leia_me = f"""Instalador do agente Capivara · {nome}

Este ZIP contém o token da máquina em agente.env. Não compartilhe.

Windows:
  Duplo clique em instalar.bat (ou: cmd /c instalar.bat).

macOS / Linux:
  No terminal, na pasta descompactada: bash instalar.sh

O instalador cria .venv, instala as dependências e registra o serviço com
reconexão automática. Em segundos a máquina aparece ONLINE na Lagoa.

URL da Lagoa: {url}
Tags: {tags or '—'}

Para rodar jobs, o código dos robôs precisa existir nesta máquina. Este pacote
já inclui os robôs instalados no servidor em app/robos/; robôs novos exigem
baixar um instalador atualizado.
""".encode()

    memoria = io.BytesIO()
    with zipfile.ZipFile(memoria, "w", zipfile.ZIP_DEFLATED) as zipado:
        zipado.writestr(_info("agente.env", 0o600), ambiente)
        zipado.writestr("requirements.txt", REQUISITOS)
        zipado.writestr(_info("instalar.bat", 0o755), INSTALAR_BAT)
        zipado.writestr(_info("instalar.sh", 0o755), INSTALAR_SH)
        zipado.writestr("LEIA-ME.txt", leia_me)
        for caminho, destino in _arquivos_codigo(base, robos):
            zipado.write(caminho, destino)
    return memoria.getvalue()
