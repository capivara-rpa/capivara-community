"""Painel de resultados (ROI): quanto tempo e dinheiro os robôs economizaram.

Cada automação diz quantos minutos uma pessoa levaria para fazer **uma unidade** do
trabalho (``processos.minutos_manual``) e a instalação tem um custo/hora
(``configuracoes['roi.custo_hora']``). Uma unidade é:

- cada item de fila concluído pelo robô (``itens_fila.job_id`` aponta o job); ou
- cada job concluído que não processou itens de fila.

Economia = unidades × minutos ÷ 60 × custo/hora.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

from core.control_room.banco import JOB_CANCELADO, JOB_CONCLUIDO, JOB_FALHOU, ITEM_CONCLUIDO, conectar

CHAVE_CUSTO_HORA = "roi.custo_hora"
DIAS_VALIDOS = (7, 30, 90, 365)


def _numero(valor: Any, nome: str, maximo: float) -> float:
    try:
        numero = float(str(valor).replace(",", "."))
    except (TypeError, ValueError) as erro:
        raise ValueError(f"{nome} precisa ser um número.") from erro
    if not 0 <= numero <= maximo:
        raise ValueError(f"{nome} precisa ficar entre 0 e {maximo:g}.")
    return round(numero, 2)


def obter_custo_hora() -> float:
    with conectar() as conexao:
        linha = conexao.execute(
            "SELECT valor FROM configuracoes WHERE chave = ?", (CHAVE_CUSTO_HORA,)
        ).fetchone()
    try:
        return float(linha["valor"]) if linha else 0.0
    except (TypeError, ValueError):
        return 0.0


def configurar(
    custo_hora: Any = None, minutos_por_processo: dict[Any, Any] | None = None
) -> dict[str, Any]:
    """Grava o custo/hora e/ou os minutos manuais de cada automação."""
    minutos = {
        int(processo_id): _numero(valor, "Minutos por unidade", 24 * 60)
        for processo_id, valor in (minutos_por_processo or {}).items()
        if valor not in (None, "")
    }
    with conectar() as conexao:
        if custo_hora not in (None, ""):
            conexao.execute(
                "INSERT INTO configuracoes (chave, valor) VALUES (?, ?) "
                "ON CONFLICT (chave) DO UPDATE SET valor = excluded.valor",
                (CHAVE_CUSTO_HORA, str(_numero(custo_hora, "Custo por hora", 100_000))),
            )
        for processo_id, valor in minutos.items():
            alteradas = conexao.execute(
                "UPDATE processos SET minutos_manual = ? WHERE id = ?", (valor, processo_id)
            ).rowcount
            if not alteradas:
                raise KeyError(processo_id)
    return {"custo_hora": obter_custo_hora()}


def calcular(dias: int = 30, hoje: date | None = None) -> dict[str, Any]:
    """Resultados dos últimos ``dias`` (por automação, totais e série diária)."""
    dias = int(dias) if int(dias) in DIAS_VALIDOS else 30
    hoje = hoje or datetime.now().date()
    inicio = hoje - timedelta(days=dias - 1)
    inicio_txt = f"{inicio.isoformat()} 00:00:00"
    custo_hora = obter_custo_hora()

    with conectar() as conexao:
        processos = [
            dict(p)
            for p in conexao.execute(
                "SELECT id, nome, minutos_manual FROM processos ORDER BY nome"
            ).fetchall()
        ]
        jobs = conexao.execute(
            """
            SELECT j.id, j.processo_id, j.status, substr(COALESCE(j.finalizado_em, j.criado_em), 1, 10) AS dia,
                   CASE WHEN j.iniciado_em IS NOT NULL AND j.finalizado_em IS NOT NULL
                        THEN (julianday(j.finalizado_em) - julianday(j.iniciado_em)) * 86400 END AS segundos,
                   (SELECT COUNT(*) FROM itens_fila i WHERE i.job_id = j.id) AS itens,
                   (SELECT COUNT(*) FROM itens_fila i
                     WHERE i.job_id = j.id AND i.status = ?) AS itens_ok
              FROM jobs j
             WHERE COALESCE(j.finalizado_em, j.criado_em) >= ?
               AND j.status IN (?, ?, ?)
            """,
            (ITEM_CONCLUIDO, inicio_txt, JOB_CONCLUIDO, JOB_FALHOU, JOB_CANCELADO),
        ).fetchall()

    por_processo: dict[int, dict[str, Any]] = {
        p["id"]: {
            "processo_id": p["id"],
            "nome": p["nome"],
            "minutos_manual": float(p["minutos_manual"] or 0),
            "execucoes": 0,
            "sucessos": 0,
            "falhas": 0,
            "unidades": 0,
            "segundos_robo": 0.0,
        }
        for p in processos
    }
    serie = {(inicio + timedelta(days=i)).isoformat(): 0.0 for i in range(dias)}
    for job in jobs:
        linha = por_processo.get(job["processo_id"])
        if linha is None:
            continue
        linha["execucoes"] += 1
        if job["status"] == JOB_CONCLUIDO:
            linha["sucessos"] += 1
        elif job["status"] == JOB_FALHOU:
            linha["falhas"] += 1
        linha["segundos_robo"] += max(0.0, float(job["segundos"] or 0))
        unidades = job["itens_ok"] if job["itens"] else int(job["status"] == JOB_CONCLUIDO)
        linha["unidades"] += unidades
        if job["dia"] in serie:
            serie[job["dia"]] += unidades * linha["minutos_manual"] / 60

    linhas = []
    for linha in por_processo.values():
        horas = linha["unidades"] * linha["minutos_manual"] / 60
        finalizados = linha["sucessos"] + linha["falhas"]
        linha.update(
            horas_economizadas=round(horas, 2),
            valor_economizado=round(horas * custo_hora, 2),
            horas_robo=round(linha.pop("segundos_robo") / 3600, 2),
            taxa_sucesso=round(100 * linha["sucessos"] / finalizados, 1) if finalizados else None,
        )
        if linha["execucoes"] or linha["minutos_manual"]:
            linhas.append(linha)
    linhas.sort(key=lambda item: (-item["horas_economizadas"], item["nome"]))

    sucessos = sum(item["sucessos"] for item in linhas)
    falhas = sum(item["falhas"] for item in linhas)
    horas_total = sum(item["horas_economizadas"] for item in linhas)
    return {
        "dias": dias,
        "inicio": inicio.isoformat(),
        "fim": hoje.isoformat(),
        "custo_hora": custo_hora,
        "totais": {
            "execucoes": sum(item["execucoes"] for item in linhas),
            "sucessos": sucessos,
            "falhas": falhas,
            "unidades": sum(item["unidades"] for item in linhas),
            "horas_economizadas": round(horas_total, 2),
            "valor_economizado": round(horas_total * custo_hora, 2),
            "horas_robo": round(sum(item["horas_robo"] for item in linhas), 2),
            "taxa_sucesso": round(100 * sucessos / (sucessos + falhas), 1) if sucessos + falhas else None,
        },
        "processos": linhas,
        "sem_minutos": [item["nome"] for item in linhas if not item["minutos_manual"]],
        "serie": [{"dia": dia, "horas": round(horas, 2)} for dia, horas in serie.items()],
    }
