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
- Commit oficial: [`77c94be`](https://github.com/capivara-rpa/capivara/commit/77c94be)
  (`main`; `next` em `3352020`).

## 2026-12-03 — Visual da Lagoa lapidado

- Corrige as tabelas de agendamentos e congelamentos que apareciam em todas as
  abas da Lagoa (um `</div>` sobrando no HTML).
- Cards de resumo numa linha só, cabeçalho de tabela sem listras, sem faixa
  vazia no topo do card, seletor de arquivo estilizado e confirmação ao
  remover agendamento.
- Commit oficial: [`4734c54`](https://github.com/capivara-rpa/capivara/commit/4734c54)
  (`main`; `next` em `cdc9739`).

## 2026-12-03 — Licença da Lagoa com token assinado

- Planos: **Free** (1 máquina, para sempre), **Starter** (2), **Pro** (10) e
  **Business** (ilimitado). `premium` continua aceito como apelido de Business.
- Plano pago só vale com um token **assinado (Ed25519)** pelo servidor de
  licenças da Capivara e emitido para aquela instalação. Editar o banco local
  não libera máquinas.
- Sem contato com o servidor por 8 dias, a Lagoa volta ao Free. Remover a
  chave libera a vaga para outra instalação.
- O limite só bloqueia o **cadastro de máquina nova**; máquinas já cadastradas
  continuam funcionando.
- Guia: seção "10b. Licença da Lagoa" no `GUIA.md`.
- Commit oficial: [`085bfb5`](https://github.com/capivara-rpa/capivara/commit/085bfb5)
  (`main`; `next` em `7da6e1f`).

## 2026-12-03 — Ajustes de experiência na Lagoa

- Avisos aparecem como notificações na tela, no lugar das janelas `alert()`.
- O resumo do topo aparece só na tela de jobs.
- A lista de SLA mostra 4 itens inteiros e indica quando há mais.
- Os botões da tela de Usuários ficam alinhados à direita.
- Commit oficial: [`9cb9761`](https://github.com/capivara-rpa/capivara/commit/9cb9761)
  (`main`; `next` em `5ca06e3`).

## 2026-12-03 — Release 2.0.0: integrações de ERP, PIX e +200 comandos

- **Oracle Fusion Cloud ERP** (`core/rpa/oracle.py`): fornecedor, endereço, site,
  atribuição à BU, contato e conta bancária pela REST API.
- **TOTVS Protheus/RM** (`core/rpa/totvs.py`): fornecedores pela API padrão
  `customerVendor` — endereço, conta bancária e contatos (Basic ou OAuth2).
- **PushinPay** (`core/rpa/pushinpay.py`): cobrança PIX com QR Code, consulta
  respeitando o limite de 1 por minuto, aguardar pagamento, estorno, saque, saldo,
  assinaturas, boletos e leitura de webhook.
- Módulos novos **`datas`**, **`numeros`** e **`variaveis`**: dias úteis com
  feriados nacionais, competência, valor por extenso, rateio sem perder centavos,
  caminhos em JSON, lotes, agrupar e ordenar registros.
- **Navegador** +46 comandos (rolar para topo/fim, rolagem infinita, janela e
  zoom, duplo clique, formulários, PDF da página), **texto** +23 (extrair
  CPF/CNPJ/valores, campos posicionais, máscaras) e **validacao** +17 (PIS, placa,
  RENAVAM, cartão, chave NF-e, boleto, chave Pix).
- Correção: a segunda **e** a terça de Carnaval contam como feriado.
- Commits oficiais: [`9b86c56`](https://github.com/capivara-rpa/capivara/commit/9b86c56),
  [`a369221`](https://github.com/capivara-rpa/capivara/commit/a369221) e
  [`8615ab7`](https://github.com/capivara-rpa/capivara/commit/8615ab7) (`main`).

## 2026-12-03 — Release 2.1.0: SAP S/4HANA e SAP GUI

- **SAP S/4HANA — Business Partner** (`core/rpa/sap_s4.py`): fornecedores e clientes
  pela API oficial `API_BUSINESS_PARTNER`, com endereço (e-mail e telefone), CNPJ/CPF,
  conta bancária, papéis, bloqueio e extensão para empresa e compras. O token CSRF é
  tratado sozinho.
- **SAP GUI Scripting** (`core/rpa/sap_gui.py`, Windows): login, transações, campos,
  teclas, barra de status, pop-ups, ALV Grid, Table Control e print da tela. Extra
  opcional `pip install "capivara-rpa[sapgui]"`.
- Commits oficiais: [`3f91f7b`](https://github.com/capivara-rpa/capivara/commit/3f91f7b) e
  [`2f93a64`](https://github.com/capivara-rpa/capivara/commit/2f93a64) (`main`).

## 2026-12-05 — Release 2.2.0: Lagoa de janeiro

- **Robôs publicados nos agentes**: cada instalação vira uma versão; o agente baixa
  sozinho a versão publicada antes do job (conferindo o sha256 e mantendo o `.venv`) e
  informa a versão em uso. Voltar para uma versão anterior é um clique (Automações →
  Versões).
- **Tela e agente** (Dispositivos): ver a tela da máquina agora, reiniciar e atualizar o
  agente; o painel mostra quem está com o agente desatualizado.
- **Integrações**: avisos por e-mail, Teams, Slack ou webhook assinado (falha, SLA,
  conclusão, aprovação); chaves de API `capi_` para disparar jobs com `entrada`;
  gatilhos por webhook, pasta monitorada e e-mail (IMAP).
- **Print automático** quando o robô falha, anexado ao job.
- **Aprovação humana**: `agente.pedir_aprovacao("...")` pausa o robô até alguém decidir
  na aba Aprovações.
- **Resultados (ROI)**: horas e reais economizados por automação.
- **Código 2FA (TOTP)** e **cofre externo** (Azure Key Vault e HashiCorp Vault) como tipos
  de credencial; na lib, `gerar_codigo_totp` e `capturar_tela_inteira`.
- **Robô a partir da Capivara Captura**: `tracktab.gerar_robo` e o botão em Automações.
- Commits oficiais: [`2cb01e8`](https://github.com/capivara-rpa/capivara/commit/2cb01e8) a
  [`75f8f2b`](https://github.com/capivara-rpa/capivara/commit/75f8f2b) (`main`).

## 2026-12-05 — Pacote fiscal na biblioteca

- `consultar_cnpj` (Receita Federal: situação, CNAE, Simples/MEI, endereço e sócios) e
  `consultar_cep`, com fonte reserva quando a primeira API falha ou está no limite.
- `ler_nfe`, `ler_nfse` (padrão nacional e ABRASF 1.0/2.x) e `ler_nota`: o XML da nota vira
  um dicionário em português, com itens, impostos, totais, pagamentos e protocolo.
- `notas_para_excel("pasta", "notas.xlsx")`: uma pasta de XMLs vira planilha com abas Notas,
  Itens e Erros.
- Sem certificado digital nem dependência nova. Commit oficial:
  [`052de21`](https://github.com/capivara-rpa/capivara/commit/052de21) (`main`) e
  [`a0a614b`](https://github.com/capivara-rpa/capivara/commit/a0a614b) (`next`).

## 2026-12-05 — Seletores alternativos: o robô se corrige sozinho

- Todo comando do `Navegador` aceita uma **lista de seletores** (o 1º é o principal) ou o
  **elemento da Capivara Captura**, que traz três seletores (relativo, custom e completo).
- Se o principal quebrar, o robô usa o próximo que funcionar, segue o trabalho e avisa no log,
  no Monitor e no job da Lagoa qual seletor quebrou e qual funcionou
  (`navegador.seletores_corrigidos`).
- Robôs gerados pela Captura já saem com os seletores em lista.
- Commit oficial: [`54f5875`](https://github.com/capivara-rpa/capivara/commit/54f5875) (`main`) e
  [`7867ca4`](https://github.com/capivara-rpa/capivara/commit/7867ca4) (`next`).

## 2026-12-05 — Release 2.3.0: fiscal e seletores que se corrigem

- **Pacote fiscal**: `consultar_cnpj`, `consultar_cep`, `ler_nfe`, `ler_nfse`, `ler_nota` e
  `notas_para_excel` (detalhes na entrada "Pacote fiscal na biblioteca").
- **Seletores alternativos**: lista de seletores ou elemento da Capivara Captura; o robô se corrige
  quando o principal quebra e avisa no Monitor.
- `pip install -U capivara-rpa` traz a 2.3.0. Commit oficial:
  [`6c35169`](https://github.com/capivara-rpa/capivara/commit/6c35169) (`main`).

## 2026-12-09 — Lagoa: menu agrupado, auditoria com filtros e PDF de Resultados

- Menu lateral da Lagoa agrupado por área.
- Auditoria com data/hora e filtros.
- Permissões de usuário organizadas por área na tela de Usuários.
- Painel de Resultados exportado em PDF, para levar à diretoria.
- O agente avisa quando o token é recusado (por exemplo, depois de baixar um instalador novo para
  a máquina) e a Lagoa mostra o aviso.
- Commit oficial: [`5512008`](https://github.com/capivara-rpa/capivara/commit/5512008) (`main`) e
  [`94299c1`](https://github.com/capivara-rpa/capivara/commit/94299c1) (`next`).

## 2026-12-10 — Lagoa: plano Free e planos pagos

- O Free continua grátis para sempre: 1 máquina, 1 usuário, 2 automações ativas, 1 fila e 7 dias
  de histórico. Biblioteca, Capivara Captura e rodar robôs seguem sem limite.
- Recursos dos planos pagos (perfis de acesso, aprovações, credenciais TOTP e cofre externo, avisos,
  gatilhos por evento, voltar versão do robô, PDF de Resultados, chaves de API e exportar a
  auditoria) aparecem com cadeado e mensagem clara quando o plano não libera.
- Nada que já roda é desligado: a automação nova além do limite nasce pausada, e o histórico antigo
  só fica escondido (volta a aparecer ao assinar).
- A tela de Licença mostra o uso de cada limite e compara os planos.
- Commit oficial: `e746714` (`main`) e `1a25311` (`next`).
