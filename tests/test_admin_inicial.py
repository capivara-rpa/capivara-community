"""Admin inicial da Lagoa: nunca ``admin``/``admin``.

Sem ``ADMIN_SENHA``, a Lagoa gera uma senha forte e grava em
``PASTA_DATA/admin_inicial.txt`` (0600). A senha não pode aparecer no log.
"""

from __future__ import annotations

import pytest
from loguru import logger

from core.control_room import servico


@pytest.fixture
def sem_senha(monkeypatch, tmp_path):
    """Simula a primeira subida sem ADMIN_SENHA, com a pasta de dados num tmp."""
    monkeypatch.setattr(servico, "ADMIN_SENHA", "")
    monkeypatch.setattr(servico, "PASTA_DATA", tmp_path)
    return tmp_path


def _senha_do_arquivo(pasta) -> str:
    texto = (pasta / servico.ARQUIVO_SENHA_INICIAL).read_text(encoding="utf-8")
    linha = next(x for x in texto.splitlines() if x.startswith("Senha:"))
    return linha.split(":", 1)[1].strip()


def test_sem_senha_gera_senha_forte_em_arquivo_0600(sem_senha):
    servico.garantir_admin_padrao()

    arquivo = sem_senha / servico.ARQUIVO_SENHA_INICIAL
    assert arquivo.is_file()
    assert (arquivo.stat().st_mode & 0o777) == 0o600
    senha = _senha_do_arquivo(sem_senha)
    assert len(senha) >= 16
    assert servico.autenticar(servico.ADMIN_EMAIL, senha) is not None
    assert servico.autenticar(servico.ADMIN_EMAIL, "admin") is None


def test_arquivo_traz_email_e_orientacao(sem_senha):
    servico.garantir_admin_padrao()
    texto = (sem_senha / servico.ARQUIVO_SENHA_INICIAL).read_text(encoding="utf-8")
    assert f"E-mail: {servico.ADMIN_EMAIL}" in texto
    assert "Troque a senha" in texto


def test_senha_gerada_nao_aparece_no_log(sem_senha):
    mensagens: list[str] = []
    sink = logger.add(lambda m: mensagens.append(m.record["message"]), level="DEBUG")
    try:
        servico.garantir_admin_padrao()
    finally:
        logger.remove(sink)

    senha = _senha_do_arquivo(sem_senha)
    assert not any(senha in mensagem for mensagem in mensagens)
    assert any(servico.ARQUIVO_SENHA_INICIAL in mensagem for mensagem in mensagens)


def test_cada_instalacao_recebe_uma_senha_diferente(sem_senha):
    servico.garantir_admin_padrao()
    primeira = _senha_do_arquivo(sem_senha)

    servico.apagar_usuario(servico.obter_usuario_por_email(servico.ADMIN_EMAIL)["id"])
    servico.garantir_admin_padrao()
    assert _senha_do_arquivo(sem_senha) != primeira


def test_admin_existente_nao_e_recriado_nem_tem_senha_trocada(sem_senha):
    servico.garantir_admin_padrao()
    senha = _senha_do_arquivo(sem_senha)
    (sem_senha / servico.ARQUIVO_SENHA_INICIAL).unlink()

    servico.garantir_admin_padrao()  # nova subida da Lagoa

    assert not (sem_senha / servico.ARQUIVO_SENHA_INICIAL).exists()
    assert servico.autenticar(servico.ADMIN_EMAIL, senha) is not None
    admins = [u for u in servico.listar_usuarios() if u["admin"]]
    assert len(admins) == 1


def test_senha_definida_e_usada_e_nao_grava_arquivo(monkeypatch, tmp_path):
    monkeypatch.setattr(servico, "ADMIN_SENHA", "Senha-Forte-123")
    monkeypatch.setattr(servico, "PASTA_DATA", tmp_path)

    servico.garantir_admin_padrao()

    assert servico.autenticar(servico.ADMIN_EMAIL, "Senha-Forte-123") is not None
    assert not (tmp_path / servico.ARQUIVO_SENHA_INICIAL).exists()


def test_email_personalizado(sem_senha, monkeypatch):
    monkeypatch.setattr(servico, "ADMIN_EMAIL", "ti@empresa.com.br")
    servico.garantir_admin_padrao()
    assert servico.autenticar("ti@empresa.com.br", _senha_do_arquivo(sem_senha)) is not None


def test_padrao_das_configuracoes_nao_tem_senha_fraca():
    # Lê o código (sem recarregar o módulo, que leria o .env da máquina)
    import inspect

    import settings.parametros as parametros

    fonte = inspect.getsource(parametros)
    assert 'ADMIN_SENHA = os.getenv("ADMIN_SENHA", "")' in fonte
    exemplo = (parametros.RAIZ_PROJETO / ".env.example").read_text(encoding="utf-8")
    assert "ADMIN_SENHA=admin" not in exemplo
