"""Configuração compartilhada dos testes.

Aponta os bancos SQLite para um diretório temporário **antes** de importar o
``core`` (as constantes de caminho são resolvidas no import de
``settings.parametros``) e garante bancos limpos a cada teste.
"""

import os
import tempfile

_DIRETORIO_TMP = tempfile.mkdtemp(prefix="rpa-testes-")
# Pasta de dados de teste: anexos, gatilhos, pacotes e saídas não tocam o data/ real.
os.environ["RPA_PASTA_DADOS"] = os.path.join(_DIRETORIO_TMP, "dados")
os.environ["BANCO_MONITOR"] = os.path.join(_DIRETORIO_TMP, "monitor.db")
os.environ["BANCO_ORQUESTRADOR"] = os.path.join(_DIRETORIO_TMP, "orquestrador.db")
os.environ["VAULT_CHAVE"] = "senha-de-teste-do-template"
os.environ["VAULT_ARQUIVO_CHAVE"] = os.path.join(_DIRETORIO_TMP, "vault.key")
os.environ["PASTA_ROBOS"] = os.path.join(_DIRETORIO_TMP, "robos")
os.environ["HEADLESS"] = "true"
os.environ.setdefault("LAGOA_AUTH", "false")
# Senha fixa nos testes: sem ela a Lagoa geraria uma senha e gravaria o
# arquivo admin_inicial.txt na pasta de dados real do projeto.
os.environ["ADMIN_SENHA"] = "senha-admin-dos-testes"
os.environ["LICENCA_URL"] = ""
os.environ["LICENCA_CHAVE"] = ""

# Chave pública de teste: as licenças da suíte são assinadas por apoio_licenca
# (no lugar do servidor central). Precisa estar no ambiente antes do core.
import apoio_licenca  # noqa: E402

os.environ["LICENCA_CHAVE_PUBLICA"] = apoio_licenca.CHAVE_PUBLICA_B64

import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def bancos_limpos():
    """Inicializa e limpa os bancos do monitor e da Lagoa a cada teste."""
    from core.control_room import banco as banco_orq
    from core.control_room import licenca
    from core.monitor import banco as banco_mon

    banco_orq.iniciar_banco()
    banco_mon.iniciar_banco()
    banco_orq.apagar_tudo()
    banco_mon.apagar_tudo()
    # Por padrão os testes rodam com máquinas ilimitadas; testes de licença
    # chamam ``licenca.definir_chave("")`` para voltar ao Free.
    licenca.aplicar_resposta(apoio_licenca.resposta("business"))
    yield
