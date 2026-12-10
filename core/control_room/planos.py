"""O que cada plano da Lagoa libera: limites de uso e recursos.

Regra geral (``comercial/08``): **grátis para a pessoa, pago para a empresa**.
O plano efetivo vem de :func:`core.control_room.licenca.status` (token assinado);
este módulo só traduz o plano em limites e recursos e diz se uma ação cabe.

- **Limites** são quantidades (usuários, automações ativas, filas, histórico).
  O token assinado pode trazer ``limites`` próprios (plano sob medida), que
  substituem os padrões abaixo.
- **Recursos** são funções que exigem um plano mínimo. O token pode trazer
  ``recursos`` extras liberados para o cliente.
- **Nada que já roda é desligado**: os limites só barram o que é *novo*
  (criar, ativar). Quem cai de plano mantém o que já tinha.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from core.control_room import banco, licenca

PLANO_FREE = licenca.PLANO_FREE
PLANO_STARTER = licenca.PLANO_STARTER
PLANO_PRO = licenca.PLANO_PRO
PLANO_BUSINESS = licenca.PLANO_BUSINESS

ORDEM_PLANOS = (PLANO_FREE, PLANO_STARTER, PLANO_PRO, PLANO_BUSINESS)

# None = ilimitado. Máquinas continuam em ``licenca.PLANOS``.
LIMITES: dict[str, dict[str, int | None]] = {
    PLANO_FREE: {"usuarios": 1, "automacoes": 2, "filas": 1, "historico_dias": 7},
    PLANO_STARTER: {"usuarios": 3, "automacoes": 5, "filas": 5, "historico_dias": 30},
    PLANO_PRO: {"usuarios": 10, "automacoes": 15, "filas": None, "historico_dias": 90},
    PLANO_BUSINESS: {"usuarios": None, "automacoes": None, "filas": None, "historico_dias": None},
}

ROTULO_LIMITE = {
    "maquinas": "máquinas",
    "usuarios": "usuários",
    "automacoes": "automações ativas",
    "filas": "filas",
    "historico_dias": "dias de histórico",
}

# recurso -> (plano mínimo, descrição curta para a mensagem e para a tela)
RECURSOS: dict[str, tuple[str, str]] = {
    "perfis": (PLANO_STARTER, "Perfis de acesso personalizados"),
    "aprovacoes": (PLANO_STARTER, "Aprovações (pessoa no meio do robô)"),
    "credencial_totp": (PLANO_STARTER, "Credenciais com código de verificação (TOTP)"),
    "avisos": (PLANO_STARTER, "Avisos de falha e de conclusão"),
    "gatilhos": (PLANO_STARTER, "Gatilhos por evento e webhooks de entrada"),
    "versoes": (PLANO_STARTER, "Voltar para uma versão anterior do robô"),
    "relatorio_pdf": (PLANO_STARTER, "Exportar Resultados em PDF"),
    "credencial_externa": (PLANO_PRO, "Credenciais em cofre externo"),
    "chaves_api": (PLANO_PRO, "Chaves de API"),
    "auditoria_exportar": (PLANO_PRO, "Exportar a auditoria em CSV"),
}

STATUS_PAGAMENTO = 402  # "Payment Required": o front mostra o cadeado/aviso


class LimiteDoPlano(Exception):
    """Ação que o plano atual não permite (vira HTTP 402 na API)."""

    def __init__(self, mensagem: str, recurso: str | None = None, plano_minimo: str | None = None):
        super().__init__(mensagem)
        self.recurso = recurso
        self.plano_minimo = plano_minimo

    def como_dict(self) -> dict[str, Any]:
        return {
            "erro": str(self),
            "recurso": self.recurso,
            "plano_necessario": self.plano_minimo,
            "plano_necessario_rotulo": licenca.PLANO_ROTULO.get(self.plano_minimo or "", None),
            "limite_do_plano": True,
        }


# ----------------------------------------------------------------------
# Plano atual
# ----------------------------------------------------------------------
def _status() -> dict[str, Any]:
    return licenca.status()


def plano_atual(status: dict[str, Any] | None = None) -> str:
    return licenca.normalizar_plano((status or _status()).get("plano"))


def _rotulo(plano: str) -> str:
    return licenca.PLANO_ROTULO.get(plano, plano)


def _nivel(plano: str) -> int:
    return ORDEM_PLANOS.index(plano) if plano in ORDEM_PLANOS else 0


def limites(status: dict[str, Any] | None = None) -> dict[str, int | None]:
    """Limites do plano efetivo (o token assinado pode personalizar)."""
    status = status or _status()
    plano = plano_atual(status)
    valores = dict(LIMITES.get(plano, LIMITES[PLANO_FREE]))
    if plano != PLANO_FREE:
        for chave, valor in (status.get("limites_token") or {}).items():
            if chave in valores:
                valores[chave] = None if valor is None else max(0, int(valor))
    valores["maquinas"] = status.get("limite_maquinas")
    return valores


def recurso_liberado(nome: str, status: dict[str, Any] | None = None) -> bool:
    status = status or _status()
    plano = plano_atual(status)
    if plano != PLANO_FREE and nome in (status.get("recursos_token") or []):
        return True
    minimo = RECURSOS.get(nome, (PLANO_FREE, ""))[0]
    return _nivel(plano) >= _nivel(minimo)


def exigir_recurso(nome: str, status: dict[str, Any] | None = None) -> None:
    if recurso_liberado(nome, status):
        return
    minimo, descricao = RECURSOS[nome]
    raise LimiteDoPlano(
        f"{descricao}: disponível a partir do plano {_rotulo(minimo)}. "
        f"Seu plano atual é o {_rotulo(plano_atual(status))}.",
        recurso=nome,
        plano_minimo=minimo,
    )


# ----------------------------------------------------------------------
# Uso atual
# ----------------------------------------------------------------------
def _contar(sql: str, parametros: tuple = ()) -> int:
    with banco.conectar() as conexao:
        return int(conexao.execute(sql, parametros).fetchone()[0] or 0)


_SQL_PROCESSOS_ATIVOS = """
SELECT processo_id FROM triggers WHERE ativo = 1
UNION
SELECT processo_id FROM gatilhos_evento WHERE ativo = 1
"""


def processos_com_automacao_ativa() -> set[int]:
    """Automação ativa = processo com agendamento ou gatilho ligado."""
    with banco.conectar() as conexao:
        return {int(linha[0]) for linha in conexao.execute(_SQL_PROCESSOS_ATIVOS)}


def uso() -> dict[str, int]:
    return {
        "maquinas": banco.contar_maquinas(),
        "usuarios": _contar("SELECT COUNT(*) FROM usuarios WHERE ativo = 1"),
        "automacoes": len(processos_com_automacao_ativa()),
        "filas": _contar("SELECT COUNT(*) FROM filas"),
    }


def _plano_minimo_para(chave: str, quantidade: int) -> str | None:
    """Menor plano cujo limite padrão comporta ``quantidade``."""
    for plano in ORDEM_PLANOS:
        limite = LIMITES[plano].get(chave)
        if limite is None or quantidade <= limite:
            return plano
    return PLANO_BUSINESS


def _exigir_vaga(chave: str, usados: int, status: dict[str, Any] | None = None) -> None:
    status = status or _status()
    limite = limites(status).get(chave)
    if limite is None or usados < limite:
        return
    plano = plano_atual(status)
    proximo = _plano_minimo_para(chave, usados + 1)
    raise LimiteDoPlano(
        f"O plano {_rotulo(plano)} permite {limite} {ROTULO_LIMITE[chave]} e você já usa "
        f"{usados}. Para ter mais, mude para o plano {_rotulo(proximo or PLANO_BUSINESS)}.",
        recurso=chave,
        plano_minimo=proximo,
    )


def exigir_vaga_usuario() -> None:
    _exigir_vaga("usuarios", uso()["usuarios"])


def exigir_vaga_fila() -> None:
    _exigir_vaga("filas", uso()["filas"])


def exigir_vaga_automacao(processo_id: int | None) -> None:
    """Ligar uma automação num processo que ainda não conta como ativo."""
    ativos = processos_com_automacao_ativa()
    if processo_id is not None and int(processo_id) in ativos:
        return  # mais um agendamento no mesmo processo não conta outra automação
    _exigir_vaga("automacoes", len(ativos))


def aviso_pausado() -> str:
    """Mensagem para a automação criada além do limite (fica pausada)."""
    status = _status()
    limite = limites(status).get("automacoes")
    return (
        f"Criado, mas pausado: o plano {_rotulo(plano_atual(status))} permite {limite} "
        "automações ativas. Pause outra automação ou mude de plano para ligar esta."
    )


def cabe_automacao(processo_id: int | None) -> bool:
    try:
        exigir_vaga_automacao(processo_id)
    except LimiteDoPlano:
        return False
    return True


# ----------------------------------------------------------------------
# Histórico
# ----------------------------------------------------------------------
def dias_de_historico(status: dict[str, Any] | None = None) -> int | None:
    return limites(status).get("historico_dias")


def corte_historico(status: dict[str, Any] | None = None) -> str | None:
    """Data/hora (texto ISO) a partir da qual o histórico aparece; ``None`` = tudo."""
    dias = dias_de_historico(status)
    if dias is None:
        return None
    return (datetime.now() - timedelta(days=dias)).strftime("%Y-%m-%d %H:%M:%S")


# ----------------------------------------------------------------------
# Resumo para a tela de Licença
# ----------------------------------------------------------------------
def resumo(status: dict[str, Any] | None = None) -> dict[str, Any]:
    status = status or _status()
    plano = plano_atual(status)
    return {
        "plano": plano,
        "limites": limites(status),
        "uso": uso(),
        "recursos": {
            nome: {
                "liberado": recurso_liberado(nome, status),
                "plano_minimo": minimo,
                "plano_minimo_rotulo": _rotulo(minimo),
                "descricao": descricao,
            }
            for nome, (minimo, descricao) in RECURSOS.items()
        },
        "tabela": {p: {**LIMITES[p], "maquinas": licenca.PLANOS[p]} for p in ORDEM_PLANOS},
    }
