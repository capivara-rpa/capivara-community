# Novidades

Registro das mudanças do framework que impactam a comunidade. O código e as
releases estáveis ficam no repositório oficial.

## 2026-11-18 — Dashboard de SLA na Lagoa

- A tarja amarela de SLA no topo do painel foi removida.
- Jobs lentos ou acima do tempo limite agora aparecem em uma lista ao lado do
  gráfico de execuções dos últimos 7 dias.
- O gráfico ficou mais compacto; clicar em um job abre o detalhe com o trace.
- Commit oficial: [`495a36b`](https://github.com/capivara-rpa/capivara/commit/495a36b)
  (`main` e `next`).

## 2026-11-20 — Auto-atualização Git na Lagoa (proposta)

- Novo exemplo em `exemplos/auto-atualizacao-git-lagoa/` com polling de
  repositórios Git, troca atômica preservando `.venv` e toggle por automação.
- Inclui a correção do vazamento de file descriptors do SQLite nas duas
  camadas (`core/control_room/banco.py` e `core/monitor/banco.py`).
- **Ainda não entrou no oficial**: está apenas neste repositório da comunidade,
  aguardando avaliação via issue/RFC antes de ir para a branch `next`.

## 2026-12-03 — Agente mais robusto, cancelamento real e segurança do login

- Cada job roda num **subprocesso** do agente: o código do robô é recarregado a
  cada execução (sem reiniciar o agente), um robô que trava não derruba o
  agente e as variáveis da automação não vazam. `AGENTE_ISOLAR_ROBOS=false`
  volta ao modo antigo.
- **Cancelar** na Lagoa encerra o robô na hora, e o Monitor ganhou o status
  **Cancelado**, separado de Falha.
- Sem `ADMIN_SENHA`, a Lagoa gera uma senha forte em `data/admin_inicial.txt`
  (nunca mais `admin`/`admin`).
- Rotas POST sem permissão mapeada passam a ser negadas por padrão; a
  prioridade de item da fila exige `filas.itens_gerir` ou `filas.gerir`.
- Novo workflow de CI `qualidade` (ruff + pytest em Python 3.11 e 3.12).
- Commit oficial: [`bfc7e86`](https://github.com/capivara-rpa/capivara/commit/bfc7e86)
  (`main`; `next` em `ed538e3`).

## 2026-12-03 — Visual da Lagoa lapidado

- Corrige as tabelas de agendamentos e congelamentos que apareciam em todas as
  abas da Lagoa (um `</div>` sobrando no HTML).
- Cards de resumo numa linha só, cabeçalho de tabela sem listras, sem faixa
  vazia no topo do card, seletor de arquivo estilizado e confirmação ao
  remover agendamento.
- Commit oficial: [`6f7e297`](https://github.com/capivara-rpa/capivara/commit/6f7e297)
  (`main`; `next` em `7bdfc52`).
