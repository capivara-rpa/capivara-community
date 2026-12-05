"""Configurações centrais do projeto.

Todos os robôs leem os parâmetros deste módulo. Você pode editar os valores
diretamente aqui ou sobrescrevê-los via arquivo ``.env`` (recomendado para
senhas, tokens e valores diferentes entre máquinas).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from settings.ambiente import carregar_variaveis

carregar_variaveis()

# Quando o app roda empacotado (PyInstaller), não existe um "projeto" físico:
# os dados ficam num diretório configurável (RPA_PASTA_DADOS) para persistirem
# entre execuções do binário instalado.
_EMBALADO = bool(getattr(sys, "frozen", False))


def _como_bool(valor: str | None, padrao: bool = False) -> bool:
    if valor is None:
        return padrao
    return valor.strip().lower() in {"1", "true", "sim", "yes", "on"}


def _como_int(valor: str | None, padrao: int) -> int:
    if valor is None or not valor.strip().isdigit():
        return padrao
    return int(valor.strip())


# ----------------------------------------------------------------------
# Caminhos do projeto
# ----------------------------------------------------------------------
_RAIZ_ARQUIVO = Path(__file__).resolve().parents[1]
# Instalada via pip, a lib fica em site-packages; nesse caso os dados do
# usuário devem ficar no diretório atual, não dentro do site-packages.
_INSTALADO = any(parte in {"site-packages", "dist-packages"} for parte in _RAIZ_ARQUIVO.parts)
RAIZ_PROJETO = Path.cwd() if _INSTALADO else _RAIZ_ARQUIVO

# Em binários instalados, os dados (bancos, logs, vault) vão para RPA_PASTA_DADOS
# para não se perderem a cada execução extraída no _MEIPASS.
_PASTA_DADOS = os.getenv("RPA_PASTA_DADOS", "")
PASTA_DATA = Path(_PASTA_DADOS) if _PASTA_DADOS else RAIZ_PROJETO / "data"
PASTA_INPUT = PASTA_DATA / "input"
PASTA_OUTPUT = PASTA_DATA / "output"
PASTA_LOGS = PASTA_DATA / "logs"


def garantir_pastas() -> None:
    """Cria as pastas de dados sob demanda.

    Importar ``settings.parametros`` não deve criar ``data/``: a biblioteca
    pública pode ser usada só com funções puras. Quem executa o app, o logger
    ou um painel chama esta função quando precisa gravar algo.
    """
    for pasta in (PASTA_INPUT, PASTA_OUTPUT, PASTA_LOGS):
        pasta.mkdir(parents=True, exist_ok=True)

# ----------------------------------------------------------------------
# Ambiente de execução
# ----------------------------------------------------------------------
# dev  -> abre a janela do navegador (ideal para desenvolvimento)
# prod -> executa em modo headless (sem janela, ideal para servidores/Docker)
AMBIENTE = os.getenv("AMBIENTE", "dev").strip().lower()

# Se AMBIENTE == "prod", o navegador roda escondido por padrão
HEADLESS = _como_bool(os.getenv("HEADLESS"), AMBIENTE == "prod")

# Tempos (segundos)
TEMPO_ESPERA_PADRAO = _como_int(os.getenv("TEMPO_ESPERA_PADRAO"), 5)
TEMPO_TIMEOUT = _como_int(os.getenv("TEMPO_TIMEOUT"), 15)

# URL utilizada pelos robôs de exemplo
SITE_DEMO = os.getenv("SITE_DEMO", "https://www.google.com.br/")

# ----------------------------------------------------------------------
# Credenciais (sempre via .env, nunca hardcoded!)
# ----------------------------------------------------------------------
USUARIO = os.getenv("USUARIO", "")
SENHA = os.getenv("SENHA", "")

# ----------------------------------------------------------------------
# API
# ----------------------------------------------------------------------
API_BASE_URL = os.getenv("API_BASE_URL", "")
API_TOKEN = os.getenv("API_TOKEN", "")

# ----------------------------------------------------------------------
# SAP Document AI (Document Information Extraction)
# ----------------------------------------------------------------------
SAP_DOCAI_API_URL = os.getenv("SAP_DOCAI_API_URL", "")
SAP_DOCAI_TOKEN_URL = os.getenv("SAP_DOCAI_TOKEN_URL", "")
SAP_DOCAI_CLIENT_ID = os.getenv("SAP_DOCAI_CLIENT_ID", "")
SAP_DOCAI_CLIENT_SECRET = os.getenv("SAP_DOCAI_CLIENT_SECRET", "")
SAP_DOCAI_CLIENTE_ID = os.getenv("SAP_DOCAI_CLIENTE_ID", "default")
SAP_DOCAI_TIPO_DOCUMENTO = os.getenv("SAP_DOCAI_TIPO_DOCUMENTO", "invoice")
SAP_DOCAI_SERVICE_KEY = os.getenv("SAP_DOCAI_SERVICE_KEY", "")

# ----------------------------------------------------------------------
# SAP S/4HANA (API_BUSINESS_PARTNER) e SAP GUI Scripting
# ----------------------------------------------------------------------
SAP_S4_URL = os.getenv("SAP_S4_URL", "")
SAP_S4_USUARIO = os.getenv("SAP_S4_USUARIO", "")
SAP_S4_SENHA = os.getenv("SAP_S4_SENHA", "")
SAP_S4_TOKEN = os.getenv("SAP_S4_TOKEN", "")
SAP_S4_MANDANTE = os.getenv("SAP_S4_MANDANTE", "")
SAP_GUI_CONEXAO = os.getenv("SAP_GUI_CONEXAO", "")
SAP_GUI_MANDANTE = os.getenv("SAP_GUI_MANDANTE", "")
SAP_GUI_USUARIO = os.getenv("SAP_GUI_USUARIO", "")
SAP_GUI_SENHA = os.getenv("SAP_GUI_SENHA", "")
SAP_GUI_IDIOMA = os.getenv("SAP_GUI_IDIOMA", "PT")

# ----------------------------------------------------------------------
# Oracle Fusion Cloud ERP (REST fscmRestApi)
# ----------------------------------------------------------------------
ORACLE_URL = os.getenv("ORACLE_URL", "")
ORACLE_USUARIO = os.getenv("ORACLE_USUARIO", "")
ORACLE_SENHA = os.getenv("ORACLE_SENHA", "")
ORACLE_TOKEN = os.getenv("ORACLE_TOKEN", "")
ORACLE_VERSAO_API = os.getenv("ORACLE_VERSAO_API", "11.13.18.05")

# ----------------------------------------------------------------------
# TOTVS (Protheus/RM) — API padrão Cliente/Fornecedor
# ----------------------------------------------------------------------
TOTVS_URL = os.getenv("TOTVS_URL", "")
TOTVS_USUARIO = os.getenv("TOTVS_USUARIO", "")
TOTVS_SENHA = os.getenv("TOTVS_SENHA", "")
TOTVS_AUTENTICACAO = os.getenv("TOTVS_AUTENTICACAO", "basic")
TOTVS_TENANT = os.getenv("TOTVS_TENANT", "")
TOTVS_SEPARADOR_ID = os.getenv("TOTVS_SEPARADOR_ID", "|")

# ----------------------------------------------------------------------
# PushinPay (gateway PIX)
# ----------------------------------------------------------------------
PUSHINPAY_TOKEN = os.getenv("PUSHINPAY_TOKEN", "")
PUSHINPAY_SANDBOX = os.getenv("PUSHINPAY_SANDBOX", "false").strip().lower() in {"1", "true", "sim", "s", "yes"}
PUSHINPAY_URL = os.getenv("PUSHINPAY_URL", "")

# ----------------------------------------------------------------------
# E-mail / SMTP
# ----------------------------------------------------------------------
SMTP_SERVIDOR = os.getenv("SMTP_SERVIDOR", "")
SMTP_PORTA = _como_int(os.getenv("SMTP_PORTA"), 465)
SMTP_USUARIO = os.getenv("SMTP_USUARIO", "")
SMTP_SENHA = os.getenv("SMTP_SENHA", "")
SMTP_ORIGEM = os.getenv("SMTP_ORIGEM", "")

# ----------------------------------------------------------------------
# Logs
# ----------------------------------------------------------------------
NOME_LOG = os.getenv("NOME_LOG", "rpa.log")
NIVEL_LOG = os.getenv("NIVEL_LOG", "DEBUG").strip().upper()

# ----------------------------------------------------------------------
# Monitor / painel web de trace (core/monitor)
# ----------------------------------------------------------------------
# Banco SQLite onde ficam as execuções e o passo a passo dos robôs.
_caminho_banco = os.getenv("BANCO_MONITOR", "").strip()
BANCO_MONITOR = Path(_caminho_banco) if _caminho_banco else PASTA_DATA / "monitor.db"

# Porta do painel local (http://localhost:8765)
PORTA_MONITOR = _como_int(os.getenv("PORTA_MONITOR"), 8765)

# Host/interface do painel. Use 0.0.0.0 para aceitar conexões da rede local.
HOST_MONITOR = os.getenv("HOST_MONITOR", "127.0.0.1").strip()

# Abrir o navegador automaticamente ao subir o painel
ABRIR_PAINEL = _como_bool(os.getenv("ABRIR_PAINEL"), True)

# ----------------------------------------------------------------------
# Orquestrador / Lagoa (core/control_room)
# ----------------------------------------------------------------------
# Banco com máquinas, processos e jobs (separado do trace do monitor)
_caminho_orq = os.getenv("BANCO_ORQUESTRADOR", "").strip()
BANCO_ORQUESTRADOR = Path(_caminho_orq) if _caminho_orq else PASTA_DATA / "orquestrador.db"


def _env(*nomes: str, padrao: str = "") -> str:
    """Lê a primeira variável definida (nomes novos antes dos legados)."""
    for nome in nomes:
        valor = os.getenv(nome)
        if valor is not None and valor.strip():
            return valor.strip()
    return padrao


# Porta da Lagoa (serve também o painel de trace em /monitor/).
# LAGOA_* é o nome novo; CONTROL_ROOM_* continua aceito por compatibilidade.
PORTA_LAGOA = _como_int(_env("PORTA_LAGOA", "PORTA_CONTROL_ROOM"), 8765)
PORTA_CONTROL_ROOM = PORTA_LAGOA

# Host/interface da Lagoa. Use 0.0.0.0 para aceitar runners da rede local.
HOST_LAGOA = _env("HOST_LAGOA", "HOST_CONTROL_ROOM", padrao="127.0.0.1")
HOST_CONTROL_ROOM = HOST_LAGOA

# Segundos sem heartbeat até considerar uma máquina "offline"
SEGUNDOS_OFFLINE = _como_int(os.getenv("SEGUNDOS_OFFLINE"), 20)

# Intervalo (segundos) da verificação de agendamentos (triggers)
INTERVALO_TRIGGERS = _como_int(os.getenv("INTERVALO_TRIGGERS"), 15)

# Atualização automática das automações instaladas de repositório Git.
# A Lagoa consulta `git ls-remote` no intervalo abaixo e troca o código quando o
# commit da branch muda. Cada automação precisa estar marcada como auto-atualizável.
AUTO_ATUALIZAR = _como_bool(os.getenv("AUTO_ATUALIZAR"), True)
INTERVALO_ATUALIZACAO = max(30, _como_int(os.getenv("INTERVALO_ATUALIZACAO"), 300))

# URL da Lagoa usada pelos robôs/CLI para consumir vault e filas
LAGOA_URL = _env("LAGOA_URL", "CONTROL_ROOM_URL", padrao="http://127.0.0.1:8765").rstrip("/")
CONTROL_ROOM_URL = LAGOA_URL

# Token que os agentes enviam à Lagoa (cabeçalho Authorization: Bearer).
# Vazio = Lagoa aberta (ideal para dev/rede local). Defina para expor a
# Lagoa fora da rede confiável (VPN/hosted): todos os agentes precisam do
# mesmo token.
LAGOA_TOKEN = _env("LAGOA_TOKEN", "CONTROL_ROOM_TOKEN", padrao="")
CONTROL_ROOM_TOKEN = LAGOA_TOKEN

# Login/RBAC da Lagoa (interface web). O primeiro admin é criado na
# primeira subida. Sem ADMIN_SENHA, a Lagoa gera uma senha aleatória e grava
# em PASTA_DATA/admin_inicial.txt (permissão 0600) — nunca usa "admin".
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "admin@rpa.local").strip()
ADMIN_SENHA = os.getenv("ADMIN_SENHA", "")

# Exigir login (sessão) para as ações do painel? Ligado por padrão (igual ao
# Cloud). Use LAGOA_AUTH=false apenas em laboratório isolado/sem rede.
LAGOA_AUTH = _como_bool(_env("LAGOA_AUTH", "CONTROL_ROOM_AUTH", padrao="true"), True)
CONTROL_ROOM_AUTH = LAGOA_AUTH

# ----------------------------------------------------------------------
# Licenciamento da Lagoa
# ----------------------------------------------------------------------
# URL da API central de licenças (ex.: https://licencas.capivara.app).
# Vazio = modo local/offline: vale o cache local, com Free permitindo 1 máquina.
LICENCA_URL = os.getenv("LICENCA_URL", "").strip().rstrip("/")

# Chave de licença informada pelo cliente (planos pagos). O plano Free não exige.
LICENCA_CHAVE = os.getenv("LICENCA_CHAVE", "").strip()
# Chave pública (Ed25519, base64) que confere os tokens do servidor de licenças.
# Vazio = chave oficial da Capivara embutida em core/control_room/licenca_token.py.
LICENCA_CHAVE_PUBLICA = os.getenv("LICENCA_CHAVE_PUBLICA", "").strip()

# De quanto em quanto tempo a Lagoa revalida a licença com o servidor central.
LICENCA_INTERVALO_HORAS = max(1, _como_int(os.getenv("LICENCA_INTERVALO_HORAS"), 24))

# Quantos dias a Lagoa continua usando o último cache válido se o servidor
# central ficar indisponível. Depois disso, volta ao Free até revalidar.
LICENCA_GRACE_DIAS = max(0, _como_int(os.getenv("LICENCA_GRACE_DIAS"), 7))

# Horas de validade de uma sessão de usuário
SESSAO_HORAS = _como_int(os.getenv("SESSAO_HORAS"), 12)

# Retenção da trilha de auditoria em dias (0 = nunca expurgar)
RETENCAO_AUDITORIA_DIAS = _como_int(os.getenv("RETENCAO_AUDITORIA_DIAS"), 90)

# SLA de execução: acima disso um job é "excedido" (e 75% disso = "lento")
LIMITE_JOB_SEGUNDOS = _como_int(os.getenv("LIMITE_JOB_SEGUNDOS"), 300)

# TLS (HTTPS) opcional para expor a Lagoa/monitor fora da rede local.
# Informe o certificado e a chave em PEM. Vazio = HTTP puro (dev/rede local).
TLS_CERT = os.getenv("TLS_CERT", "").strip()
TLS_CHAVE = os.getenv("TLS_CHAVE", "").strip()

# ----------------------------------------------------------------------
# Cofre de credenciais (vault) — segredos cifrados
# ----------------------------------------------------------------------
# Frase-senha usada para cifrar os segredos. Se vazia, o cofre gera e guarda
# uma chave local em ``data/vault.key`` (fora do Git). Em produção, defina no
# ``.env`` e mantenha a mesma chave em todas as máquinas que consomem o cofre.
VAULT_CHAVE = os.getenv("VAULT_CHAVE", "")

# Arquivo de chave local (usado só quando VAULT_CHAVE não está definida)
VAULT_ARQUIVO_CHAVE = PASTA_DATA / "vault.key"

# Guardar a chave do cofre no chaveiro do sistema (macOS Keychain, Windows
# Credential Manager, Secret Service no Linux) em vez do arquivo local. Requer
# o extra ``keyring`` (``pip install -e ".[keyring]"``). Ignorado quando
# ``VAULT_CHAVE`` está definida. Para um KMS/segredo externo, basta alimentar
# ``VAULT_CHAVE`` a partir dele.
VAULT_USAR_KEYRING = _como_bool(os.getenv("VAULT_USAR_KEYRING"), False)

# Cofre externo: credenciais da Lagoa do tipo "externo" guardam só a referência
# (azure://<cofre>/<segredo> ou hashicorp://<caminho>#<campo>) e o valor é buscado
# na hora da leitura, com cache curto.
COFRE_AZURE_TENANT_ID = os.getenv("COFRE_AZURE_TENANT_ID", "").strip()
COFRE_AZURE_CLIENT_ID = os.getenv("COFRE_AZURE_CLIENT_ID", "").strip()
COFRE_AZURE_CLIENT_SECRET = os.getenv("COFRE_AZURE_CLIENT_SECRET", "")
COFRE_HASHICORP_URL = os.getenv("COFRE_HASHICORP_URL", os.getenv("VAULT_ADDR", "")).strip()
COFRE_HASHICORP_TOKEN = os.getenv("COFRE_HASHICORP_TOKEN", os.getenv("VAULT_TOKEN", ""))
COFRE_HASHICORP_NAMESPACE = os.getenv("COFRE_HASHICORP_NAMESPACE", "").strip()
COFRE_EXTERNO_CACHE_SEGUNDOS = int(os.getenv("COFRE_EXTERNO_CACHE_SEGUNDOS", "300") or 300)

# ----------------------------------------------------------------------
# Pacotes de robôs (.zip) enviados para a Lagoa
# ----------------------------------------------------------------------
# Pasta onde os pacotes enviados são extraídos e registrados automaticamente
# Pasta onde os robôs empacotados (.zip) são instalados
if _EMBALADO:
    PASTA_ROBOS = PASTA_DATA / "robos"
else:
    PASTA_ROBOS = Path(os.getenv("PASTA_ROBOS", "") or (RAIZ_PROJETO / "app" / "robos"))

# Quando verdadeiro, robôs publicados com um requirements.txt próprio ganham um
# ambiente isolado (.venv): o agente cria a venv, atualiza o pip, instala as
# dependências e executa o fluxo nesse ambiente. Desligue com
# RPA_INSTALAR_DEPENDENCIAS=false para sempre rodar no ambiente do agente.
INSTALAR_DEPENDENCIAS = _como_bool(os.getenv("RPA_INSTALAR_DEPENDENCIAS"), True)

# O agente roda cada robô num subprocesso próprio: código sempre recarregado,
# robô que trava/quebra não derruba o agente, variáveis isoladas e
# cancelamento de verdade. AGENTE_ISOLAR_ROBOS=false volta ao modo antigo
# (no mesmo processo), útil só para depuração. O binário empacotado do
# agente sempre roda no mesmo processo (não há interpretador para chamar).
AGENTE_ISOLAR_ROBOS = _como_bool(os.getenv("AGENTE_ISOLAR_ROBOS"), True)
# Antes de cada job o agente confere se a Lagoa publicou outra versão do robô e,
# se sim, baixa o pacote para a sua PASTA_ROBOS (false = robôs só locais).
AGENTE_SINCRONIZAR_ROBOS = _como_bool(os.getenv("AGENTE_SINCRONIZAR_ROBOS"), True)
# De quanto em quanto tempo (s) o agente pergunta à Lagoa se o job em
# execução foi cancelado.
AGENTE_INTERVALO_CANCELAMENTO = _como_int(os.getenv("AGENTE_INTERVALO_CANCELAMENTO"), 5)

# Print automático quando um fluxo falha (vai para o detalhe do job na Lagoa).
# Com navegador: captura do navegador. Sem navegador, a tela inteira só se
# PRINT_TELA_INTEIRA_NO_ERRO=true (robôs de dados/API não precisam).
PRINT_NO_ERRO = _como_bool(os.getenv("PRINT_NO_ERRO"), True)
PRINT_TELA_INTEIRA_NO_ERRO = _como_bool(os.getenv("PRINT_TELA_INTEIRA_NO_ERRO"), False)