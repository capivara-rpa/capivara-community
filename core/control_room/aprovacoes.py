"""Aprovação humana no meio do robô.

O robô pede (``agente.pedir_aprovacao("Pagar R$ 12.000 ao fornecedor X?")``), a Lagoa
avisa quem decide (aba Aprovações + avisos ``aprovacao_pendente``) e o robô continua com
a resposta. Sem decisão até ``expira_em``, a aprovação expira e o robô recebe "não".
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from core.control_room.banco import agora_iso, conectar

PENDENTE = "pendente"
APROVADO = "aprovado"
REJEITADO = "rejeitado"
EXPIRADO = "expirado"
STATUS = (PENDENTE, APROVADO, REJEITADO, EXPIRADO)
EXPIRA_PADRAO = 24 * 3600


def _formato(momento: datetime) -> str:
    return momento.strftime("%Y-%m-%d %H:%M:%S")


def _expirar_vencidas() -> None:
    with conectar() as conexao:
        conexao.execute(
            "UPDATE aprovacoes SET status = ?, decidido_em = ? "
            "WHERE status = ? AND expira_em IS NOT NULL AND expira_em <= ?",
            (EXPIRADO, agora_iso(), PENDENTE, _formato(datetime.now())),
        )


def pedir(
    titulo: str,
    detalhe: str | None = None,
    job_id: int | None = None,
    maquina: str | None = None,
    expira_segundos: int | None = None,
) -> dict[str, Any]:
    """Cria o pedido e dispara o aviso ``aprovacao_pendente``."""
    titulo = str(titulo or "").strip()
    if not titulo:
        raise ValueError("Diga o que precisa ser aprovado (título).")
    segundos = int(expira_segundos or EXPIRA_PADRAO)
    if not 60 <= segundos <= 30 * 86400:
        raise ValueError("A espera precisa ficar entre 1 minuto e 30 dias.")
    processo_nome = processo_id = None
    if job_id:
        with conectar() as conexao:
            linha = conexao.execute(
                "SELECT j.processo_id, p.nome FROM jobs j "
                "LEFT JOIN processos p ON p.id = j.processo_id WHERE j.id = ?",
                (job_id,),
            ).fetchone()
        if linha:
            processo_nome, processo_id = linha["nome"], linha["processo_id"]
    with conectar() as conexao:
        cursor = conexao.execute(
            """
            INSERT INTO aprovacoes
                (job_id, processo_nome, maquina, titulo, detalhe, status, criado_em, expira_em)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                job_id,
                processo_nome,
                maquina,
                titulo[:300],
                (detalhe or "")[:4000] or None,
                PENDENTE,
                agora_iso(),
                _formato(datetime.now() + timedelta(seconds=segundos)),
            ),
        )
        aprovacao_id = int(cursor.lastrowid or 0)
    aprovacao = obter(aprovacao_id) or {}
    from core.control_room import integracoes

    integracoes.disparar_evento(
        "aprovacao_pendente",
        {
            "aprovacao": aprovacao,
            "processo_nome": processo_nome,
            "job": {"id": job_id, "processo_id": processo_id, "processo_nome": processo_nome},
        },
    )
    return aprovacao


def obter(aprovacao_id: int) -> dict[str, Any] | None:
    _expirar_vencidas()
    with conectar() as conexao:
        linha = conexao.execute(
            "SELECT * FROM aprovacoes WHERE id = ?", (aprovacao_id,)
        ).fetchone()
    return dict(linha) if linha else None


def listar(limite: int = 100) -> dict[str, list[dict[str, Any]]]:
    """Pendentes (mais antigas primeiro) e histórico recente."""
    _expirar_vencidas()
    with conectar() as conexao:
        pendentes = conexao.execute(
            "SELECT * FROM aprovacoes WHERE status = ? ORDER BY id", (PENDENTE,)
        ).fetchall()
        historico = conexao.execute(
            "SELECT * FROM aprovacoes WHERE status != ? ORDER BY id DESC LIMIT ?",
            (PENDENTE, limite),
        ).fetchall()
    return {"pendentes": [dict(a) for a in pendentes], "historico": [dict(a) for a in historico]}


def contar_pendentes() -> int:
    _expirar_vencidas()
    with conectar() as conexao:
        linha = conexao.execute("SELECT COUNT(*) FROM aprovacoes WHERE status = ?", (PENDENTE,))
        return int(linha.fetchone()[0])


def decidir(
    aprovacao_id: int, aprovado: bool, por: str | None = None, comentario: str | None = None
) -> dict[str, Any] | None:
    """Aprova ou rejeita. Só vale para pendentes (decisão não é refeita)."""
    _expirar_vencidas()
    with conectar() as conexao:
        alteradas = conexao.execute(
            """
            UPDATE aprovacoes
               SET status = ?, decidido_por = ?, comentario = ?, decidido_em = ?
             WHERE id = ? AND status = ?
            """,
            (
                APROVADO if aprovado else REJEITADO,
                por,
                (comentario or "")[:1000] or None,
                agora_iso(),
                aprovacao_id,
                PENDENTE,
            ),
        ).rowcount
    aprovacao = obter(aprovacao_id)
    if aprovacao is None:
        return None
    if not alteradas:
        raise ValueError(f"Esta aprovação já está {aprovacao['status']}.")
    return aprovacao
