#!/usr/bin/env python3
"""Instala o agente da Lagoa como serviço e o deixa reconectando sozinho."""
from __future__ import annotations

import argparse
import getpass
import os
import pathlib
import platform
import plistlib
import shutil
import subprocess
import sys
import time

TAREFA_WINDOWS = "Capivara.Agente"
LABEL_MAC = "com.rpabrasil.agente"
SERVICO_LINUX = "capivara-agente"


def raiz_projeto() -> pathlib.Path:
    return pathlib.Path(__file__).resolve().parent.parent


def python_do_projeto(raiz: pathlib.Path, override: str | None = None) -> pathlib.Path:
    if override:
        return pathlib.Path(override).expanduser().resolve()
    nome = "Scripts/python.exe" if platform.system() == "Windows" else "bin/python"
    candidato = raiz / ".venv" / nome
    return candidato if candidato.exists() else pathlib.Path(sys.executable)


def pasta_config(override: str | None = None) -> pathlib.Path:
    if override:
        return pathlib.Path(override).expanduser().resolve()
    sistema = platform.system()
    if sistema == "Windows":
        base = pathlib.Path(os.environ.get("APPDATA", pathlib.Path.home() / "AppData/Roaming"))
        return base / "Capivara"
    if sistema == "Darwin":
        return pathlib.Path.home() / "Library/Application Support/Capivara"
    base = pathlib.Path(os.environ.get("XDG_CONFIG_HOME", pathlib.Path.home() / ".config"))
    return base / "capivara"


def escrever_env(caminho: pathlib.Path, valores: dict[str, str]) -> None:
    linhas = []
    for chave, valor in valores.items():
        texto = "" if valor is None else str(valor)
        if "\n" in texto or "\r" in texto:
            raise ValueError(f"Valor inválido para {chave} (quebra de linha)")
        linhas.append(f"{chave}={texto}")
    caminho.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    try:
        caminho.chmod(0o600)
    except OSError:
        pass


def ler_env(caminho: pathlib.Path) -> dict[str, str]:
    """Lê um ``agente.env`` já existente (pacote baixado da Lagoa)."""
    if not caminho.exists():
        return {}
    valores: dict[str, str] = {}
    for linha in caminho.read_text(encoding="utf-8").splitlines():
        if "=" not in linha or linha.startswith("#"):
            continue
        chave, valor = linha.split("=", 1)
        valores[chave.strip()] = valor
    return valores


def escrever_launcher(caminho: pathlib.Path, raiz: pathlib.Path, ambiente: pathlib.Path) -> None:
    conteudo = f'''from __future__ import annotations

import os
import pathlib
import runpy
import sys

RAIZ = {str(raiz)!r}
AMBIENTE = {str(ambiente)!r}

for linha in pathlib.Path(AMBIENTE).read_text(encoding="utf-8").splitlines():
    if "=" in linha and not linha.startswith("#"):
        chave, valor = linha.split("=", 1)
        os.environ[chave] = valor

sys.path.insert(0, RAIZ)
argumentos = ["agente", "--maquina", os.environ.get("CAPIVARA_MAQUINA", "")]
for opcao, variavel in (("--tags", "CAPIVARA_TAGS"), ("--fila", "CAPIVARA_FILA")):
    valor = os.environ.get(variavel, "")
    if valor:
        argumentos += [opcao, valor]
sys.argv = argumentos
runpy.run_module("core.control_room.agente", run_name="__main__")
'''
    caminho.write_text(conteudo, encoding="utf-8")


def escrever_bat(
    caminho: pathlib.Path, python: pathlib.Path, launcher: pathlib.Path, logs: pathlib.Path
) -> None:
    conteudo = f'''@echo off
:loop
"{python}" "{launcher}" >> "{logs / "agente.out.log"}" 2>&1
ping -n 11 127.0.0.1 >nul
goto loop
'''
    caminho.write_text(conteudo.replace("\n", "\r\n"), encoding="utf-8")


def executar(comando: list[str]) -> None:
    subprocess.run(comando, check=True)


def instalar_windows(caminho_bat: pathlib.Path) -> None:
    executar(
        [
            "schtasks",
            "/create",
            "/tn",
            TAREFA_WINDOWS,
            "/tr",
            f'"{caminho_bat}"',
            "/sc",
            "ONLOGON",
            "/rl",
            "HIGHEST",
            "/f",
        ]
    )


def instalar_mac(
    raiz: pathlib.Path, python: pathlib.Path, launcher: pathlib.Path, logs: pathlib.Path
) -> None:
    plist = pathlib.Path.home() / "Library/LaunchAgents" / f"{LABEL_MAC}.plist"
    plist.parent.mkdir(parents=True, exist_ok=True)
    if plist.exists():
        shutil.copy2(plist, plist.with_suffix(".plist.bak"))
    dados = {
        "Label": LABEL_MAC,
        "ProgramArguments": [str(python), str(launcher)],
        "WorkingDirectory": str(raiz),
        "RunAtLoad": True,
        "KeepAlive": True,
        "ThrottleInterval": 10,
        "StandardOutPath": str(logs / "agente.out.log"),
        "StandardErrorPath": str(logs / "agente.err.log"),
    }
    plist.write_bytes(plistlib.dumps(dados))
    dominio = f"gui/{os.getuid()}"
    subprocess.run(["launchctl", "bootout", f"{dominio}/{LABEL_MAC}"], check=False)
    subiu = False
    for _ in range(5):
        try:
            executar(["launchctl", "bootstrap", dominio, str(plist)])
            subiu = True
            break
        except subprocess.CalledProcessError:
            time.sleep(1)
    if not subiu:
        raise RuntimeError(
            "launchctl bootstrap falhou; rode de novo em ~2s ou verifique o serviço antigo."
        )
    executar(["launchctl", "kickstart", "-k", f"{dominio}/{LABEL_MAC}"])


def instalar_linux(
    raiz: pathlib.Path, python: pathlib.Path, launcher: pathlib.Path
) -> None:
    unidade = pathlib.Path.home() / ".config/systemd/user" / f"{SERVICO_LINUX}.service"
    unidade.parent.mkdir(parents=True, exist_ok=True)
    conteudo = f'''[Unit]
Description=Agente da Lagoa (Capivara)
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
WorkingDirectory={raiz}
ExecStart="{python}" "{launcher}"
Restart=always
RestartSec=10

[Install]
WantedBy=default.target
'''
    unidade.write_text(conteudo, encoding="utf-8")
    executar(["systemctl", "--user", "daemon-reload"])
    executar(["systemctl", "--user", "enable", "--now", SERVICO_LINUX])


def remover(config: pathlib.Path, remover_config: bool) -> None:
    sistema = platform.system()
    if sistema == "Windows":
        subprocess.run(["schtasks", "/delete", "/tn", TAREFA_WINDOWS, "/f"], check=False)
    elif sistema == "Darwin":
        dominio = f"gui/{os.getuid()}"
        plist = pathlib.Path.home() / "Library/LaunchAgents" / f"{LABEL_MAC}.plist"
        subprocess.run(["launchctl", "bootout", f"{dominio}/{LABEL_MAC}"], check=False)
        plist.unlink(missing_ok=True)
    else:
        subprocess.run(["systemctl", "--user", "disable", "--now", SERVICO_LINUX], check=False)
        unidade = pathlib.Path.home() / ".config/systemd/user" / f"{SERVICO_LINUX}.service"
        unidade.unlink(missing_ok=True)
        subprocess.run(["systemctl", "--user", "daemon-reload"], check=False)
    if remover_config:
        shutil.rmtree(config, ignore_errors=True)
    print("Agente removido do sistema.")


def status() -> None:
    sistema = platform.system()
    if sistema == "Windows":
        subprocess.run(["schtasks", "/query", "/tn", TAREFA_WINDOWS, "/fo", "LIST", "/v"])
    elif sistema == "Darwin":
        subprocess.run(["launchctl", "print", f"gui/{os.getuid()}/{LABEL_MAC}"])
    else:
        subprocess.run(["systemctl", "--user", "status", SERVICO_LINUX, "--no-pager"])


def main(argv: list[str] | None = None) -> int:
    analisador = argparse.ArgumentParser(
        description="Instala o agente da Lagoa como serviço (Windows, macOS ou Linux)."
    )
    analisador.add_argument(
        "--lagoa", default=os.getenv("LAGOA_URL", "http://127.0.0.1:8765"), help="URL da Lagoa"
    )
    analisador.add_argument("--maquina", default=platform.node(), help="Nome da máquina")
    analisador.add_argument("--tags", default="", help="Tags separadas por vírgula")
    analisador.add_argument("--fila", default="", help="Fila opcional do agente")
    analisador.add_argument("--token", default=os.getenv("LAGOA_TOKEN", ""), help="Token da máquina")
    analisador.add_argument("--config-dir", help="Pasta de configuração (avançado)")
    analisador.add_argument("--python", help="Python a usar (avançado)")
    analisador.add_argument("--raiz", help="Pasta do projeto (avançado)")
    analisador.add_argument(
        "--usar-config", action="store_true", help="Usa o agente.env existente como configuração"
    )
    analisador.add_argument(
        "--instalar-deps", action="store_true", help="Cria .venv e instala requirements.txt"
    )
    analisador.add_argument("--remover", action="store_true", help="Remove o serviço")
    analisador.add_argument(
        "--remover-config", action="store_true", help="Remove também a configuração ao remover"
    )
    analisador.add_argument("--status", action="store_true", help="Mostra o estado do serviço")
    analisador.add_argument("--dry-run", action="store_true", help="Só gera os arquivos")
    opcoes = analisador.parse_args(argv)

    raiz = pathlib.Path(opcoes.raiz).expanduser().resolve() if opcoes.raiz else raiz_projeto()
    config = pasta_config(opcoes.config_dir)
    config.mkdir(parents=True, exist_ok=True)

    if opcoes.usar_config:
        salvo = ler_env(config / "agente.env")
        opcoes.lagoa = salvo.get("LAGOA_URL", opcoes.lagoa)
        opcoes.maquina = salvo.get("CAPIVARA_MAQUINA", opcoes.maquina)
        opcoes.tags = salvo.get("CAPIVARA_TAGS", opcoes.tags)
        opcoes.fila = salvo.get("CAPIVARA_FILA", opcoes.fila)
        opcoes.token = salvo.get("LAGOA_TOKEN", opcoes.token)

    if opcoes.remover:
        remover(config, opcoes.remover_config)
        return 0
    if opcoes.status:
        status()
        return 0

    token = opcoes.token
    if not token and sys.stdin.isatty():
        token = getpass.getpass("Token da máquina (vazio se a Lagoa estiver aberta): ")

    ambiente = config / "agente.env"
    launcher = config / "agente_launcher.py"
    escrever_env(
        ambiente,
        {
            "LAGOA_URL": opcoes.lagoa,
            "LAGOA_TOKEN": token,
            "CAPIVARA_MAQUINA": opcoes.maquina,
            "CAPIVARA_TAGS": opcoes.tags,
            "CAPIVARA_FILA": opcoes.fila,
        },
    )
    escrever_launcher(launcher, raiz, ambiente)

    python = python_do_projeto(raiz, opcoes.python)
    if opcoes.instalar_deps:
        venv = raiz / ".venv"
        nome_python = "Scripts/python.exe" if platform.system() == "Windows" else "bin/python"
        if not (venv / nome_python).exists():
            executar([sys.executable, "-m", "venv", str(venv)])
        python = venv / nome_python
        requisitos = raiz / "requirements.txt"
        if requisitos.exists():
            executar([str(python), "-m", "pip", "install", "--upgrade", "pip"])
            executar([str(python), "-m", "pip", "install", "-r", str(requisitos)])
    logs = raiz / "data/logs"
    logs.mkdir(parents=True, exist_ok=True)

    if opcoes.dry_run:
        print(f"Configuração: {ambiente}")
        print(f"Launcher:     {launcher}")
        print(f"Python:       {python}")
        print("Serviço não foi instalado (--dry-run).")
        return 0

    sistema = platform.system()
    if sistema == "Windows":
        bat = config / "agente.bat"
        escrever_bat(bat, python, launcher, logs)
        instalar_windows(bat)
        print(f"Tarefa agendada: {TAREFA_WINDOWS} (ONLOGON)")
    elif sistema == "Darwin":
        instalar_mac(raiz, python, launcher, logs)
        print(f"LaunchAgent: {LABEL_MAC} (RunAtLoad + KeepAlive)")
    else:
        instalar_linux(raiz, python, launcher)
        print(f"Serviço systemd: {SERVICO_LINUX} (restart=always)")

    print(f"Máquina: {opcoes.maquina}")
    print(f"Lagoa:   {opcoes.lagoa}")
    print(f"Token:   {'definido' if token else 'não definido'}")
    print(f"Logs:    {logs}")
    print("A máquina deve ficar ONLINE no painel em segundos.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
