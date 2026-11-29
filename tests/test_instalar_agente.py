import importlib.util
import pathlib

import pytest


def _carregar_modulo():
    caminho = pathlib.Path(__file__).resolve().parents[1] / "scripts/instalar_agente.py"
    especificacao = importlib.util.spec_from_file_location("instalar_agente", caminho)
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    return modulo


instalar_agente = _carregar_modulo()


def test_escrever_env_guarda_config_com_permissao_restrita(tmp_path):
    caminho = tmp_path / "agente.env"

    instalar_agente.escrever_env(
        caminho,
        {"LAGOA_URL": "http://127.0.0.1:8765", "LAGOA_TOKEN": "token-falso"},
    )

    conteudo = caminho.read_text(encoding="utf-8")
    assert "LAGOA_URL=http://127.0.0.1:8765" in conteudo
    assert "LAGOA_TOKEN=token-falso" in conteudo
    assert caminho.stat().st_mode & 0o777 == 0o600


def test_escrever_env_rejeita_quebra_de_linha(tmp_path):
    with pytest.raises(ValueError, match="quebra de linha"):
        instalar_agente.escrever_env(tmp_path / "agente.env", {"LAGOA_TOKEN": "a\nb"})


def test_launcher_nao_embute_token_e_compila(tmp_path):
    ambiente = tmp_path / "agente.env"
    launcher = tmp_path / "agente_launcher.py"
    instalar_agente.escrever_env(ambiente, {"LAGOA_TOKEN": "token-super-secreto"})
    instalar_agente.escrever_launcher(launcher, tmp_path, ambiente)

    conteudo = launcher.read_text(encoding="utf-8")
    assert "token-super-secreto" not in conteudo
    assert 'runpy.run_module("core.control_room.agente"' in conteudo
    compile(conteudo, str(launcher), "exec")


def test_ler_env_e_usar_config_no_dry_run(tmp_path, capsys):
    instalar_agente.escrever_env(
        tmp_path / "agente.env",
        {
            "LAGOA_URL": "http://192.168.15.4:8765",
            "LAGOA_TOKEN": "token-do-pacote",
            "CAPIVARA_MAQUINA": "PRACTIA",
            "CAPIVARA_TAGS": "wifi",
        },
    )
    projeto = tmp_path / "projeto"
    codigo = instalar_agente.main(
        ["--config-dir", str(tmp_path), "--raiz", str(projeto), "--usar-config", "--dry-run"]
    )

    saida = capsys.readouterr().out
    assert codigo == 0
    assert "Serviço não foi instalado" in saida
    assert "token-do-pacote" not in saida
    assert instalar_agente.ler_env(tmp_path / "agente.env") == {
        "LAGOA_URL": "http://192.168.15.4:8765",
        "LAGOA_TOKEN": "token-do-pacote",
        "CAPIVARA_MAQUINA": "PRACTIA",
        "CAPIVARA_TAGS": "wifi",
        "CAPIVARA_FILA": "",
    }
    assert (tmp_path / "agente_launcher.py").exists()


def test_dry_run_gera_arquivos_sem_instalar_servico(tmp_path, capsys):
    projeto = tmp_path / "projeto"
    codigo = instalar_agente.main(
        [
            "--config-dir",
            str(tmp_path),
            "--raiz",
            str(projeto),
            "--lagoa",
            "http://192.168.15.4:8765",
            "--maquina",
            "PRACTIA-TESTE",
            "--tags",
            "wifi",
            "--token",
            "token-falso",
            "--dry-run",
        ]
    )

    saida = capsys.readouterr().out
    assert codigo == 0
    assert "Serviço não foi instalado" in saida
    assert (tmp_path / "agente.env").exists()
    assert (tmp_path / "agente_launcher.py").exists()
