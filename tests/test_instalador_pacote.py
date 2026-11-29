import io
import zipfile

import pytest

from core.control_room import instalador


def _raiz_de_teste(tmp_path):
    raiz = tmp_path / "fonte"
    for arquivo in (
        "core/control_room/agente.py",
        "settings/parametros.py",
        "bot_test/automacoes.py",
        "scripts/instalar_agente.py",
    ):
        destino = raiz / arquivo
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text("VALOR = 1  # token-falso-nao-deve-vazar\n", encoding="utf-8")
    robos = tmp_path / "robos"
    (robos / "teste_popup").mkdir(parents=True)
    (robos / "teste_popup" / "rpa.json").write_text('{"nome": "teste_popup"}', encoding="utf-8")
    (robos / "teste_popup" / "__pycache__").mkdir()
    (robos / "teste_popup" / "__pycache__" / "lixo.pyc").write_bytes(b"x")
    return raiz, robos


def test_gerar_pacote_contem_config_token_e_codigo(tmp_path):
    raiz, robos = _raiz_de_teste(tmp_path)
    pacote = instalador.gerar_pacote(
        "Practia LTDA",
        "token-super-secreto",
        url="http://192.168.15.4:8765",
        tags="wifi, sp",
        raiz=raiz,
        pasta_robos=robos,
    )

    with zipfile.ZipFile(io.BytesIO(pacote)) as zipado:
        nomes = set(zipado.namelist())
        assert "agente.env" in nomes
        assert "scripts/instalar_agente.py" in nomes
        assert "core/control_room/agente.py" in nomes
        assert "app/robos/teste_popup/rpa.json" in nomes
        assert not any("__pycache__" in nome for nome in nomes)

        env = zipado.read("agente.env").decode("utf-8")
        assert "LAGOA_URL=http://192.168.15.4:8765" in env
        assert "LAGOA_TOKEN=token-super-secreto" in env
        assert "CAPIVARA_MAQUINA=Practia LTDA" in env
        assert "CAPIVARA_TAGS=wifi, sp" in env

        permissoes = (zipado.getinfo("agente.env").external_attr >> 16) & 0o777
        assert permissoes == 0o600
        assert (zipado.getinfo("instalar.sh").external_attr >> 16) & 0o777 == 0o755

        for nome in ("instalar.sh", "LEIA-ME.txt", "scripts/instalar_agente.py"):
            assert "token-super-secreto" not in zipado.read(nome).decode("utf-8")

        requisitos = zipado.read("requirements.txt").decode("utf-8")
        assert "cryptography==42.0.8" in requisitos


def test_gerar_pacote_rejeita_quebra_de_linha(tmp_path):
    raiz, robos = _raiz_de_teste(tmp_path)
    with pytest.raises(ValueError, match="quebra de linha"):
        instalador.gerar_pacote(
            "Practia", "token", url="http://127.0.0.1:8765", tags="wifi\nmalicioso",
            raiz=raiz, pasta_robos=robos,
        )


def test_nome_arquivo_e_seguro():
    assert instalador.nome_arquivo("Practia LTDA") == "capivara-agente-practia-ltda.zip"
    assert instalador.nome_arquivo("../mac..ina") == "capivara-agente-mac-ina.zip"
