"""Licenciamento da Lagoa.

A Lagoa funciona sem configuração no plano **Free** (1 máquina, offline). Para
planos pagos, o cliente informa uma chave e a Lagoa revalida o plano num
servidor central de licenças a cada ``LICENCA_INTERVALO_HORAS``.

Regras principais:

- a licença é vinculada a um ``instalacao_id`` (UUID gerado no primeiro boot);
- o cache local fica na tabela ``licenca`` (linha única) do SQLite;
- se o servidor central ficar indisponível, o último cache vale por
  ``LICENCA_GRACE_DIAS`` dias; depois a Lagoa volta ao Free;
- o limite de máquinas é aplicado no cadastro/registro de máquinas
  (:func:`pode_cadastrar_maquina`).
"""

from __future__ import annotations

import json
import socket
import threading
import time
import uuid
from datetime import datetime, timedelta
from typing import Any
from urllib import error, request

from loguru import logger

from core.control_room import banco
from core.monitor.banco import agora_iso
from settings.parametros import (
    LICENCA_CHAVE,
    LICENCA_GRACE_DIAS,
    LICENCA_INTERVALO_HORAS,
    LICENCA_URL,
)

PLANO_FREE = "free"
PLANO_STARTER = "starter"
PLANO_PRO = "pro"
PLANO_PREMIUM = "premium"

# None = máquinas ilimitadas.
PLANOS: dict[str, int | None] = {
    PLANO_FREE: 1,
    PLANO_STARTER: 2,
    PLANO_PRO: 5,
    PLANO_PREMIUM: None,
}

PLANO_ROTULO: dict[str, str] = {
    PLANO_FREE: "Free",
    PLANO_STARTER: "Starter",
    PLANO_PRO: "Pro",
    PLANO_PREMIUM: "Premium",
}

_FORMATO = "%Y-%m-%d %H:%M:%S.%f"
_TENTATIVA_HORAS = 1.0
_TIMEOUT = 10


# ----------------------------------------------------------------------
# Utilidades de tempo
# ----------------------------------------------------------------------
def _agora() -> datetime:
    return datetime.now()


def _para_data(texto: str | None) -> datetime | None:
    if not texto:
        return None
    for formato in (_FORMATO, "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(str(texto)[:26], formato)
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(str(texto))
    except ValueError:
        return None


def _passou_desde(texto: str | None, delta: timedelta) -> bool:
    momento = _para_data(texto)
    return momento is None or _agora() - momento >= delta


def _ainda_vale(texto: str | None) -> bool:
    momento = _para_data(texto)
    return momento is not None and _agora() < momento


# ----------------------------------------------------------------------
# Registro local
# ----------------------------------------------------------------------
def _garantir() -> dict[str, Any]:
    linha = banco.obter_licenca()
    if linha is None:
        linha = banco.garantir_licenca(str(uuid.uuid4()), agora_iso())
    if LICENCA_CHAVE and not linha.get("chave"):
        linha = banco.atualizar_licenca(
            {"chave": LICENCA_CHAVE, "atualizado_em": agora_iso()}
        )
    return linha


def obter() -> dict[str, Any]:
    """Devolve a linha local da licença (criando o Free no primeiro uso)."""
    return _garantir()


def instalacao_id() -> str:
    return str(_garantir().get("instalacao_id") or "")


def normalizar_plano(plano: str | None) -> str:
    nome = (plano or "").strip().lower()
    return nome if nome in PLANOS else PLANO_FREE


def _normalizar_limite(plano: str, limite: Any) -> int | None:
    if plano == PLANO_FREE:
        return PLANOS[PLANO_FREE]
    if limite is None:
        return PLANOS.get(plano)
    try:
        return max(0, int(limite))
    except (TypeError, ValueError):
        return PLANOS.get(plano)


def aplicar_resposta(dados: dict[str, Any]) -> dict[str, Any]:
    """Grava a resposta do servidor central como cache local válido."""
    _garantir()
    plano = normalizar_plano(dados.get("plano"))
    limite = _normalizar_limite(plano, dados.get("limite_maquinas", dados.get("limite")))
    agora = _agora()
    agora_texto = agora.strftime(_FORMATO)[:-3]
    grace = (agora + timedelta(days=LICENCA_GRACE_DIAS)).strftime(_FORMATO)[:-3]
    expira = dados.get("expira_em") or dados.get("expira")
    token = dados.get("token")
    tenant = dados.get("tenant") or dados.get("cliente")
    return banco.atualizar_licenca(
        {
            "plano": plano,
            "limite_maquinas": limite,
            "token": token,
            "tenant": tenant,
            "verificada_em": agora_texto,
            "grace_ate": grace,
            "expira_em": str(expira) if expira else None,
            "ultimo_erro": None,
            "atualizado_em": agora_texto,
        }
    )


def definir_chave(chave: str) -> dict[str, Any]:
    """Troca (ou remove) a chave de licença.

    Enquanto a nova chave não for validada no servidor, a Lagoa fica no Free.
    Enviar chave vazia remove a licença atual.
    """
    texto = (chave or "").strip()
    _garantir()
    return banco.atualizar_licenca(
        {
            "plano": PLANO_FREE,
            "limite_maquinas": PLANOS[PLANO_FREE],
            "chave": texto or None,
            "token": None,
            "tenant": None,
            "verificada_em": None,
            "expira_em": None,
            "grace_ate": None,
            "ultimo_erro": None,
            "atualizado_em": agora_iso(),
        }
    )


def _registrar_erro(mensagem: str) -> None:
    banco.atualizar_licenca(
        {"ultimo_erro": mensagem[:500], "atualizado_em": agora_iso()}
    )


# ----------------------------------------------------------------------
# Avaliação do status efetivo (cache + expiração + grace)
# ----------------------------------------------------------------------
def _avaliar(linha: dict[str, Any]) -> dict[str, Any]:
    contratado = normalizar_plano(linha.get("plano"))
    efetivo = contratado
    motivo: str | None = None

    if contratado != PLANO_FREE:
        if linha.get("expira_em") and not _ainda_vale(linha.get("expira_em")):
            efetivo = PLANO_FREE
            motivo = "Licença expirada; a Lagoa voltou ao plano Free."
        elif linha.get("ultimo_erro") and not _ainda_vale(linha.get("grace_ate")):
            efetivo = PLANO_FREE
            motivo = (
                "Sem comunicação com o servidor de licenças há mais de "
                f"{LICENCA_GRACE_DIAS} dias; a Lagoa voltou ao plano Free."
            )

    if efetivo == PLANO_FREE:
        limite = PLANOS[PLANO_FREE]
    else:
        armazenado = linha.get("limite_maquinas")
        limite = armazenado if armazenado is not None else PLANOS.get(efetivo)
        if limite is not None:
            limite = max(0, int(limite))

    usadas = banco.contar_maquinas()
    pode = limite is None or usadas < limite
    if not pode and motivo is None:
        motivo = (
            f"O plano {PLANO_ROTULO.get(efetivo, efetivo)} permite {limite} "
            f"máquina(s) e já há {usadas} cadastrada(s). Remova uma máquina ou "
            "faça upgrade do plano."
        )

    return {
        "instalacao_id": linha.get("instalacao_id"),
        "plano": efetivo,
        "plano_contratado": contratado,
        "plano_rotulo": PLANO_ROTULO.get(efetivo, efetivo),
        "limite_maquinas": limite,
        "maquinas_usadas": usadas,
        "em_grace": bool(
            efetivo == contratado
            and contratado != PLANO_FREE
            and linha.get("ultimo_erro")
            and _ainda_vale(linha.get("grace_ate"))
        ),
        "grace_ate": linha.get("grace_ate"),
        "expira_em": linha.get("expira_em"),
        "verificada_em": linha.get("verificada_em"),
        "ultimo_erro": linha.get("ultimo_erro"),
        "tenant": linha.get("tenant"),
        "modo": "online" if LICENCA_URL else "local",
        "pode_cadastrar": pode,
        "motivo": motivo,
    }


def status() -> dict[str, Any]:
    """Resumo da licença para o painel e para o enforcement."""
    return _avaliar(_garantir())


def status_licenca() -> dict[str, Any]:
    return status()


def pode_cadastrar_maquina(nome: str | None = None) -> tuple[bool, str | None]:
    """Diz se a Lagoa pode aceitar mais uma máquina.

    Uma máquina que já existe no inventário pode sempre ser atualizada (ex.:
    heartbeat de um agente já cadastrado); o limite só bloqueia **novas**
    máquinas.
    """
    if nome:
        existente = banco.obter_maquina_por_nome(nome)
        if existente is not None:
            return True, None
    atual = status()
    return bool(atual["pode_cadastrar"]), atual.get("motivo")


# ----------------------------------------------------------------------
# Comunicação com o servidor central
# ----------------------------------------------------------------------
def _post_json(url: str, dados: dict[str, Any], token: str | None = None) -> dict[str, Any]:
    corpo = json.dumps(dados).encode("utf-8")
    cabecalhos = {"Content-Type": "application/json", "Accept": "application/json"}
    if token:
        cabecalhos["Authorization"] = f"Bearer {token}"
    pedido = request.Request(url, data=corpo, headers=cabecalhos, method="POST")
    with request.urlopen(pedido, timeout=_TIMEOUT) as resposta:  # noqa: S310
        texto = resposta.read().decode("utf-8") or "{}"
    dados_resposta = json.loads(texto)
    if not isinstance(dados_resposta, dict):
        raise ValueError("resposta do servidor de licenças inválida")
    return dados_resposta


def _mensagem_http(erro: error.HTTPError) -> str:
    try:
        corpo = erro.read().decode("utf-8")
        dados = json.loads(corpo)
        if isinstance(dados, dict):
            return str(dados.get("erro") or dados.get("detalhe") or corpo)
        return corpo
    except Exception:  # noqa: BLE001
        return str(erro.reason or "erro HTTP")


def _deve_verificar(linha: dict[str, Any]) -> bool:
    if linha.get("ultimo_erro"):
        return _passou_desde(linha.get("atualizado_em"), timedelta(hours=_TENTATIVA_HORAS))
    return _passou_desde(linha.get("verificada_em"), timedelta(hours=LICENCA_INTERVALO_HORAS))


def verificar(force: bool = False) -> dict[str, Any]:
    """Revalida a licença no servidor central (com cache e grace).

    Sem ``LICENCA_URL`` (modo local) ou sem chave/token, não faz chamada de rede
    e devolve o status atual.
    """
    linha = _garantir()
    if not LICENCA_URL:
        return _avaliar(linha)
    if not force and not _deve_verificar(linha):
        return _avaliar(linha)

    token = str(linha.get("token") or "") or None
    chave = str(linha.get("chave") or LICENCA_CHAVE or "") or None
    if not token and not chave:
        return _avaliar(linha)

    endpoint = f"{LICENCA_URL}/{'verificar' if token else 'ativar'}"
    dados: dict[str, Any] = {
        "instalacao_id": linha.get("instalacao_id"),
        "maquina": socket.gethostname(),
    }
    if chave:
        dados["chave"] = chave

    try:
        resposta = _post_json(endpoint, dados, token=token)
    except error.HTTPError as erro:
        detalhe = _mensagem_http(erro)
        logger.warning(f"[licenca] servidor recusou ({erro.code}): {detalhe}")
        _registrar_erro(f"HTTP {erro.code}: {detalhe}")
        return _avaliar(banco.obter_licenca() or linha)
    except (error.URLError, TimeoutError, OSError, ValueError) as erro:
        logger.warning(f"[licenca] sem contato com o servidor de licenças: {erro}")
        _registrar_erro(f"Sem contato com o servidor de licenças: {erro}")
        return _avaliar(banco.obter_licenca() or linha)

    atualizada = aplicar_resposta(resposta)
    avaliado = _avaliar(atualizada)
    logger.info(
        f"[licenca] plano {avaliado['plano_rotulo']} "
        f"({avaliado['maquinas_usadas']}/{avaliado['limite_maquinas']} máquinas)"
    )
    return avaliado


def iniciar_verificador() -> None:
    """Thread daemon que revalida a licença periodicamente."""
    if not LICENCA_URL:
        return

    def laco() -> None:
        while True:
            try:
                verificar()
            except Exception as erro:  # noqa: BLE001
                logger.warning(f"[licenca] erro ao verificar licença: {erro}")
            time.sleep(900)

    threading.Thread(target=laco, name="verificador-licenca", daemon=True).start()
