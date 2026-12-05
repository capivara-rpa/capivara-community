"""Captura da tela inteira da máquina (fora do navegador).

Usa só ferramentas do sistema, sem dependência extra:

- macOS: ``screencapture``;
- Windows: PowerShell + .NET (``System.Windows.Forms``);
- Linux: ``gnome-screenshot``, ``import`` (ImageMagick) ou ``scrot``, o que existir.

Precisa de uma sessão gráfica: num servidor sem tela (ou serviço sem sessão de usuário)
a captura não é possível e a função devolve ``None`` em vez de quebrar o robô.
"""

from __future__ import annotations

import platform
import shutil
import subprocess
import time
from pathlib import Path

from loguru import logger

_POWERSHELL = r"""
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
$tela = [System.Windows.Forms.SystemInformation]::VirtualScreen
$imagem = New-Object System.Drawing.Bitmap $tela.Width, $tela.Height
$grafico = [System.Drawing.Graphics]::FromImage($imagem)
$grafico.CopyFromScreen($tela.Left, $tela.Top, 0, 0, $imagem.Size)
$imagem.Save('{destino}', [System.Drawing.Imaging.ImageFormat]::Png)
"""


def _comando(destino: Path) -> list[str] | None:
    sistema = platform.system()
    if sistema == "Darwin":
        return ["screencapture", "-x", str(destino)]
    if sistema == "Windows":
        script = _POWERSHELL.replace("{destino}", str(destino).replace("'", "''"))
        return ["powershell", "-NoProfile", "-NonInteractive", "-Command", script]
    for ferramenta, argumentos in (
        ("gnome-screenshot", ["-f", str(destino)]),
        ("import", ["-window", "root", str(destino)]),
        ("scrot", ["-o", str(destino)]),
    ):
        if shutil.which(ferramenta):
            return [ferramenta, *argumentos]
    return None


def capturar_tela_inteira(destino: str | Path | None = None, tempo_max: float = 20) -> Path | None:
    """Salva um PNG com a tela inteira da máquina e devolve o caminho (ou ``None``).

    Exemplo::

        from core.rpa import capturar_tela_inteira

        caminho = capturar_tela_inteira("data/output/tela.png")
    """
    if destino is None:
        from settings.parametros import PASTA_OUTPUT

        destino = PASTA_OUTPUT / f"{time.strftime('%Y%m%d_%H%M%S')}_tela.png"
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    comando = _comando(destino)
    if comando is None:
        logger.warning("Captura de tela: nenhuma ferramenta disponível neste sistema.")
        return None
    try:
        subprocess.run(comando, capture_output=True, timeout=tempo_max, check=False)
    except (OSError, subprocess.TimeoutExpired) as erro:
        logger.warning(f"Captura de tela falhou: {erro}")
        return None
    if not destino.is_file() or destino.stat().st_size == 0:
        logger.warning("Captura de tela não gerou imagem (sem sessão gráfica?).")
        return None
    logger.success(f"Tela capturada: {destino}")
    return destino
