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
  (:func:`pode_cadastrar_maquina`);
- **plano pago só vale com token assinado** (Ed25519) pelo servidor central
  (:mod:`core.control_room.licenca_token`). O token é reconferido a cada
  avaliação: editar o banco local devolve a Lagoa ao Free. O token traz
  ``valido_ate`` (24h + tolerância); sem contato depois disso, Free.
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

from core.control_room import banco, licenca_token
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
PLANO_BUSINESS = "business"
PLANO_PREMIUM = PLANO_BUSINESS  # nome antigo do plano ilimitado

# Limite de máquinas por plano (None = ilimitado). Free é o padrão sem licença.
PLANOS: dict[str, int | None] = {
    PLANO_FREE: 1,
    PLANO_STARTER: 2,
    PLANO_PRO: 10,
    PLANO_BUSINESS: None,
}

PLANO_ROTULO: dict[str, str] = {
    PLANO_FREE: "Free",
    PLANO_STARTER: "Starter",
    PLANO_PRO: "Pro",
    PLANO_BUSINESS: "Business",
}

_APELIDOS = {"premium": PLANO_BUSINESS}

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


def _expirou(texto: str | None) -> bool:
    """Validade da licença: uma data pura (AAAA-MM-DD) vale até o fim do dia."""
    if not texto:
        return False
    if len(str(texto).strip()) <= 10:
        return _agora().strftime("%Y-%m-%d") > str(texto).strip()
    return not _ainda_vale(texto)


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
    nome = _APELIDOS.get(nome, nome)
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


def _payload_valido(token: str | None, instalacao: str | None) -> dict[str, Any] | None:
    """Payload do token se a assinatura conferir e for desta instalação."""
    payload = licenca_token.ler(token)
    if payload is None or payload.get("v") != 1:
        return None
    if instalacao and payload.get("inst") != instalacao:
        return None
    return payload


def aplicar_resposta(dados: dict[str, Any]) -> dict[str, Any]:
    """Grava a resposta do servidor central como cache local.

    Só o **token assinado** importa: plano, limite, validade e cliente saem do
    payload, nunca dos campos soltos do JSON. Token inválido ou de outra
    instalação levanta ``ValueError``.
    """
    linha = _garantir()
    token = dados.get("token")
    payload = _payload_valido(token, linha.get("instalacao_id"))
    if payload is None:
        raise ValueError("resposta do servidor de licenças sem assinatura válida")
    plano = normalizar_plano(payload.get("plano"))
    limite = _normalizar_limite(plano, payload.get("limite"))
    agora = _agora()
    agora_texto = agora.strftime(_FORMATO)[:-3]
    # tolerância sem contato: a do token assinado (servidor) prevalece
    grace = payload.get("valido_ate") or (
        agora + timedelta(days=LICENCA_GRACE_DIAS)
    ).strftime(_FORMATO)[:-3]
    expira = payload.get("expira_em")
    tenant = payload.get("tenant")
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


def _liberar_no_servidor(linha: dict[str, Any]) -> None:
    """Avisa o servidor que esta Lagoa largou a licença (libera a vaga)."""
    token = linha.get("token")
    if not LICENCA_URL or not token or not _payload_valido(token, linha.get("instalacao_id")):
        return
    try:
        _post_json(
            f"{LICENCA_URL}/desativar", {"instalacao_id": linha.get("instalacao_id")}, token=token
        )
        logger.info("[licenca] licença liberada no servidor central")
    except Exception as erro:  # noqa: BLE001 — melhor esforço; o painel também desativa
        logger.warning(f"[licenca] não foi possível liberar a licença no servidor: {erro}")


def definir_chave(chave: str) -> dict[str, Any]:
    """Troca (ou remove) a chave de licença.

    Enquanto a nova chave não for validada no servidor, a Lagoa fica no Free.
    Enviar chave vazia remove a licença atual e libera a vaga no servidor.
    """
    texto = (chave or "").strip()
    linha = _garantir()
    if linha.get("token") and texto != (linha.get("chave") or ""):
        _liberar_no_servidor(linha)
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
    payload: dict[str, Any] | None = None

    if contratado != PLANO_FREE:
        # O plano pago só vale com o token assinado desta instalação; os campos
        # do banco são só cache (editar não adianta: o token é a fonte).
        payload = _payload_valido(linha.get("token"), linha.get("instalacao_id"))
        if payload is None:
            contratado = efetivo = PLANO_FREE
            motivo = "Licença local inválida (assinatura não confere); a Lagoa está no plano Free."
        else:
            contratado = efetivo = normalizar_plano(payload.get("plano"))
            linha = {
                **linha,
                "limite_maquinas": _normalizar_limite(efetivo, payload.get("limite")),
                "expira_em": payload.get("expira_em"),
                "tenant": payload.get("tenant"),
            }

    if contratado != PLANO_FREE and payload is not None:
        if payload.get("valido_ate") and not _ainda_vale(payload.get("valido_ate")):
            efetivo = PLANO_FREE
            motivo = (
                "Sem contato com o servidor de licenças desde "
                f"{payload.get('emitido_em')}; a Lagoa voltou ao plano Free."
            )
        elif _expirou(linha.get("expira_em")):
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

    # Plano sob medida: o servidor central pode assinar limites/recursos próprios.
    personalizado = payload if (payload is not None and efetivo != PLANO_FREE) else {}
    limites_token = personalizado.get("limites")
    recursos_token = personalizado.get("recursos")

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
        "limites_token": limites_token if isinstance(limites_token, dict) else {},
        "recursos_token": [str(r) for r in recursos_token] if isinstance(recursos_token, list) else [],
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

    try:
        atualizada = aplicar_resposta(resposta)
    except ValueError as erro:
        logger.warning(f"[licenca] {erro}")
        _registrar_erro(f"Resposta inválida do servidor de licenças: {erro}")
        return _avaliar(banco.obter_licenca() or linha)
    avaliado = _avaliar(atualizada)
    if resposta.get("motivo") and avaliado["plano"] == PLANO_FREE:
        logger.warning(f"[licenca] {resposta['motivo']}")
    logger.info(
        f"[licenca] plano {avaliado['plano_rotulo']} "
        f"({avaliado['maquinas_usadas']}/"
        f"{avaliado['limite_maquinas'] if avaliado['limite_maquinas'] is not None else 'ilimitadas'}"
        " máquinas)"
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
