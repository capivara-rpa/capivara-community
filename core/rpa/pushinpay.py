"""Comandos prontos para a PushinPay (gateway PIX): cobrança, consulta, saque e assinaturas.

API REST oficial (``https://api.pushinpay.com.br``; sandbox
``https://api-sandbox.pushinpay.com.br``) com ``Authorization: Bearer``.
Os comandos recebem valores em **reais** (``10``, ``"R$ 10,00"``) e convertem
para centavos, que é o que a API espera.

Uso rápido::

    from core.rpa.pushinpay import ClientePushinPay

    pix = ClientePushinPay()  # PUSHINPAY_TOKEN no .env
    cobranca = pix.criar_cobranca_pix(25.90, descricao="Pedido 123")
    print(cobranca["qr_code"])                      # copia-e-cola
    pix.salvar_qr_code(cobranca, "data/output/pix.png")
    pago = pix.aguardar_pagamento(cobranca["id"], tempo_max=900)

Regras da PushinPay respeitadas aqui:

- consulta de transação no máximo 1x por minuto (polling agressivo pode
  bloquear a conta) — :meth:`consultar_transacao` espera o intervalo sozinho;
- não existe status ``failed``: uma cobrança não paga fica ``created`` até
  expirar ou ser cancelada;
- saque só para chave PIX vinculada ao CPF/CNPJ do titular da conta;
- só informe ``webhook_url`` se houver um servidor para receber os avisos;
- Termos de Uso (item 4.10): informe nos canais de venda que a PushinPay atua
  exclusivamente como processadora de pagamentos (:data:`AVISO_PROCESSADORA`).

Referência: repositório oficial ``Pushin-Pay/pushinpay-mcp-server``
(``openapi.yaml`` e ``llms.txt``) e https://app.theneo.io/pushinpay/pix.
"""

from __future__ import annotations

import base64
import hmac
import time
from pathlib import Path
from typing import Any
from urllib.parse import quote

import requests
from loguru import logger

from core.tratador import ErroRPA, tentar_novamente
from settings.parametros import PUSHINPAY_SANDBOX, PUSHINPAY_TOKEN, PUSHINPAY_URL

URL_PRODUCAO = "https://api.pushinpay.com.br"
URL_SANDBOX = "https://api-sandbox.pushinpay.com.br"
INTERVALO_MINIMO_CONSULTA = 60.0
VALOR_MINIMO_COBRANCA = 50  # centavos
VALOR_MINIMO_SAQUE = 100  # centavos
STATUS_FINAIS = {"paid", "canceled"}
# Termos de Uso, item 4.10: o titular deve informar isto de forma clara nos canais de venda.
AVISO_PROCESSADORA = "A PUSHIN PAY atua exclusivamente como processadora de pagamentos."
FREQUENCIAS = {
    "semanal": 1,
    "mensal": 2,
    "semestral": 3,
    "anual": 4,
    "bimestral": 5,
    "trimestral": 6,
    "quadrimestral": 7,
}


def para_centavos(valor: Any, ja_em_centavos: bool = False) -> int:
    """``10`` / ``"R$ 10,00"`` → ``1000``. Com ``ja_em_centavos`` só valida o inteiro."""
    from core.rpa.numeros import arredondar_decimal

    if ja_em_centavos:
        try:
            centavos = int(valor)
        except (TypeError, ValueError) as exc:
            raise ErroRPA(f"Valor em centavos inválido: {valor!r}") from exc
        if str(valor).strip() != str(centavos):
            raise ErroRPA(f"Valor em centavos precisa ser inteiro: {valor!r}")
        return centavos
    return int(arredondar_decimal(valor, 2) * 100)


def para_reais(centavos: Any) -> float:
    """``1000`` (ou ``"1000"``) → ``10.0``."""
    try:
        return int(centavos) / 100
    except (TypeError, ValueError):
        return 0.0


def _regras_split(split: list[dict[str, Any]] | None, recorrente: bool = False) -> list[dict[str, Any]] | None:
    """Aceita ``[{'conta': UUID, 'valor': 5.00}]`` (reais) ou o formato da API."""
    if not split:
        return None
    regras = []
    for item in split:
        conta = item.get("account_id") or item.get("conta")
        if not conta:
            raise ErroRPA("Cada regra de split precisa da conta (account_id).")
        if "value" in item:
            centavos = para_centavos(item["value"], ja_em_centavos=True)
        elif "valor_centavos" in item:
            centavos = para_centavos(item["valor_centavos"], ja_em_centavos=True)
        else:
            centavos = para_centavos(item.get("valor"))
        regra: dict[str, Any] = {"value": centavos, "account_id": str(conta)}
        if recorrente:
            escopo = item.get("recurrence_scope") or item.get("escopo") or "all_paid_occurrences"
            escopo = {"primeira": "first_paid_occurrence", "todas": "all_paid_occurrences"}.get(escopo, escopo)
            regra["recurrence_scope"] = escopo
        regras.append(regra)
    return regras


def _com_reais(dados: dict[str, Any]) -> dict[str, Any]:
    """Acrescenta ``valor_reais`` (e afins) para leitura humana."""
    if isinstance(dados, dict):
        if "value" in dados:
            dados["valor_reais"] = para_reais(dados.get("value"))
        for origem, destino in (("fee", "taxa_reais"), ("total", "total_reais")):
            if dados.get(origem) is not None:
                dados[destino] = para_reais(dados[origem])
    return dados


class ClientePushinPay:
    """Cliente da API PushinPay (PIX, assinaturas, boletos, saldo)."""

    def __init__(
        self,
        token: str | None = None,
        sandbox: bool | None = None,
        url: str | None = None,
        tempo_timeout: int = 30,
        respeitar_intervalo: bool = True,
    ) -> None:
        self._token = str(token or PUSHINPAY_TOKEN or "").strip()
        if not self._token:
            raise ErroRPA("Informe o token da PushinPay (PUSHINPAY_TOKEN no .env).")
        usar_sandbox = PUSHINPAY_SANDBOX if sandbox is None else sandbox
        self.url = str(url or PUSHINPAY_URL or (URL_SANDBOX if usar_sandbox else URL_PRODUCAO)).rstrip("/")
        self.tempo_timeout = tempo_timeout
        self.respeitar_intervalo = respeitar_intervalo
        self._ultima_consulta: dict[str, float] = {}
        self.sessao = requests.Session()
        self.sessao.headers.update(
            {
                "Authorization": f"Bearer {self._token}",
                "Accept": "application/json",
                "User-Agent": "Capivara/1.0",
            }
        )

    # ------------------------------------------------------------------ base
    @tentar_novamente(
        vezes=3,
        espera=1.0,
        excecoes=(requests.exceptions.ConnectionError, requests.exceptions.Timeout),
    )
    def _enviar(self, metodo: str, url: str, **kwargs: Any) -> requests.Response:
        kwargs.setdefault("timeout", self.tempo_timeout)
        inicio = time.perf_counter()
        resposta = self.sessao.request(metodo, url, **kwargs)
        duracao = time.perf_counter() - inicio
        caminho = url.removeprefix(self.url)
        if resposta.ok:
            logger.success(f"PushinPay {metodo} {caminho} -> {resposta.status_code} ({duracao:.2f}s)")
        else:
            logger.error(f"PushinPay {metodo} {caminho} -> {resposta.status_code} ({duracao:.2f}s)")
        return resposta

    def requisitar(
        self,
        metodo: str,
        caminho: str,
        dados: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
        bruto: bool = False,
    ) -> Any:
        """Chama qualquer rota da API (caminho relativo, ex.: ``/api/balance``)."""
        metodo = metodo.upper()
        kwargs: dict[str, Any] = {}
        if params:
            kwargs["params"] = params
        if dados is not None:
            kwargs["json"] = dados
            kwargs["headers"] = {"Content-Type": "application/json"}
        resposta = self._enviar(metodo, f"{self.url}/{caminho.lstrip('/')}", **kwargs)
        if resposta.status_code == 404:
            raise ErroRPA(f"PushinPay: não encontrado ({metodo} {caminho}).")
        if not resposta.ok:
            raise ErroRPA(
                f"PushinPay recusou {metodo} {caminho}: HTTP {resposta.status_code} — {_mensagem_erro(resposta)}"
            )
        if bruto:
            return resposta
        if not resposta.content:
            return {}
        try:
            return resposta.json()
        except ValueError as exc:
            raise ErroRPA(f"PushinPay devolveu uma resposta que não é JSON em {caminho}.") from exc

    # ---------------------------------------------------------------- PIX
    def criar_cobranca_pix(
        self,
        valor: Any,
        descricao: str | None = None,
        webhook_url: str | None = None,
        split: list[dict[str, Any]] | None = None,
        valor_em_centavos: bool = False,
    ) -> dict[str, Any]:
        """Gera uma cobrança PIX. Devolve ``id``, ``status``, ``qr_code`` (copia-e-cola) e ``qr_code_base64``.

        ``split``: ``[{'conta': 'UUID', 'valor': 5.00}]`` (reais) — a soma não pode
        passar do valor total.
        """
        centavos = para_centavos(valor, valor_em_centavos)
        if centavos < VALOR_MINIMO_COBRANCA:
            raise ErroRPA("A cobrança PIX mínima da PushinPay é R$ 0,50.")
        regras = _regras_split(split)
        if regras and sum(r["value"] for r in regras) > centavos:
            raise ErroRPA("A soma do split não pode passar do valor da cobrança.")
        corpo: dict[str, Any] = {"value": centavos}
        if descricao:
            corpo["description"] = str(descricao)[:255]
        if webhook_url:
            corpo["webhook_url"] = webhook_url
        if regras:
            corpo["split_rules"] = regras
        cobranca = _com_reais(self.requisitar("POST", "/api/pix/cashIn", corpo))
        logger.success(f"PushinPay: cobrança PIX de R$ {centavos / 100:.2f} criada (id {cobranca.get('id')}).")
        return cobranca

    def consultar_transacao(self, transacao_id: str) -> dict[str, Any]:
        """Status e dados da transação (``created``, ``paid`` ou ``canceled``).

        Respeita o limite da PushinPay de 1 consulta por minuto por transação,
        esperando o tempo que faltar (desligue com ``respeitar_intervalo=False``).
        """
        identificador = str(transacao_id or "").strip()
        if not identificador:
            raise ErroRPA("Informe o id da transação.")
        if self.respeitar_intervalo and identificador in self._ultima_consulta:
            falta = INTERVALO_MINIMO_CONSULTA - (time.monotonic() - self._ultima_consulta[identificador])
            if falta > 0:
                logger.info(f"PushinPay: aguardando {falta:.0f}s (limite de 1 consulta/min por transação).")
                time.sleep(falta)
        self._ultima_consulta[identificador] = time.monotonic()
        dados = self.requisitar("GET", f"/api/transactions/{quote(identificador, safe='')}")
        if isinstance(dados, list):  # a API responde [] quando não encontra
            raise ErroRPA(f"PushinPay: transação {identificador} não encontrada.")
        return _com_reais(dados)

    def aguardar_pagamento(
        self, transacao_id: str, tempo_max: float = 900, intervalo: float = INTERVALO_MINIMO_CONSULTA
    ) -> dict[str, Any]:
        """Consulta (no ritmo permitido) até a transação ficar ``paid`` ou ``canceled``.

        Prefira webhooks em produção; use isto em robôs sem servidor. Levanta
        ``ErroRPA`` se o tempo acabar com a cobrança ainda em aberto.
        """
        intervalo = max(float(intervalo), INTERVALO_MINIMO_CONSULTA)
        limite = time.monotonic() + tempo_max
        while True:
            transacao = self.consultar_transacao(transacao_id)
            status = str(transacao.get("status") or "").lower()
            if status in STATUS_FINAIS:
                logger.success(f"PushinPay: transação {transacao_id} -> {status}.")
                return transacao
            if time.monotonic() + intervalo > limite:
                raise ErroRPA(
                    f"PushinPay: transação {transacao_id} ainda '{status or 'created'}' após {tempo_max:.0f}s."
                )
            time.sleep(intervalo)

    def esta_pago(self, transacao_id: str) -> bool:
        return str(self.consultar_transacao(transacao_id).get("status") or "").lower() == "paid"

    def reembolsar(self, transacao_id: str) -> dict[str, Any]:
        """Estorna a transação (até 30 dias). Estornar cobrança de assinatura NÃO cancela a assinatura."""
        resultado = _com_reais(self.requisitar("POST", f"/api/transactions/{quote(str(transacao_id), safe='')}/refund"))
        logger.success(f"PushinPay: transação {transacao_id} reembolsada.")
        return resultado

    def sacar_pix(
        self,
        valor: Any,
        chave_pix: str,
        cpf_cnpj_recebedor: str | None = None,
        webhook_url: str | None = None,
        valor_em_centavos: bool = False,
    ) -> dict[str, Any]:
        """Saque (cash-out) para chave PIX **vinculada ao CPF/CNPJ do titular** da conta.

        Chave de outro titular faz a PushinPay cancelar a transação. Mínimo R$ 1,00.
        """
        centavos = para_centavos(valor, valor_em_centavos)
        if centavos < VALOR_MINIMO_SAQUE:
            raise ErroRPA("O saque mínimo da PushinPay é R$ 1,00.")
        chave = str(chave_pix or "").strip()
        if not chave:
            raise ErroRPA("Informe a chave PIX do saque.")
        corpo: dict[str, Any] = {"value": centavos, "pix_key": chave, "pix_key_type": "national_registration"}
        if cpf_cnpj_recebedor:
            corpo["receiver_national_registration"] = "".join(c for c in str(cpf_cnpj_recebedor) if c.isdigit())
        if webhook_url:
            corpo["webhook_url"] = webhook_url
        saque = _com_reais(self.requisitar("POST", "/api/pix/cashOut", corpo))
        logger.success(f"PushinPay: saque de R$ {centavos / 100:.2f} solicitado (status {saque.get('status')}).")
        return saque

    def consultar_saldo(self) -> dict[str, Any]:
        """Saldo disponível e bloqueado: devolve centavos e ``*_reais``."""
        dados = self.requisitar("GET", "/api/balance")
        dados["disponivel_reais"] = para_reais(dados.get("amount"))
        dados["bloqueado_reais"] = para_reais(dados.get("blocked_balance"))
        logger.info(f"PushinPay: saldo R$ {dados['disponivel_reais']:.2f} (bloqueado R$ {dados['bloqueado_reais']:.2f}).")
        return dados

    @staticmethod
    def salvar_qr_code(cobranca: dict[str, Any] | str, destino: str | Path) -> Path:
        """Grava a imagem do QR Code (``qr_code_base64`` da cobrança) em PNG."""
        conteudo = cobranca.get("qr_code_base64") if isinstance(cobranca, dict) else cobranca
        if not conteudo:
            raise ErroRPA("A cobrança não tem qr_code_base64.")
        texto = str(conteudo)
        if texto.startswith("data:") and "," in texto:
            texto = texto.split(",", 1)[1]
        caminho = Path(destino)
        caminho.parent.mkdir(parents=True, exist_ok=True)
        caminho.write_bytes(base64.b64decode(texto))
        logger.success(f"PushinPay: QR Code salvo em {caminho}")
        return caminho

    # ---------------------------------------------------------- assinaturas
    def criar_assinatura(
        self,
        valor: Any,
        webhook_url: str,
        frequencia: str | int = "mensal",
        valor_promocional: Any = None,
        novas_tentativas: bool = True,
        nome: str | None = None,
        comentario: str | None = None,
        cliente: dict[str, Any] | None = None,
        split: list[dict[str, Any]] | None = None,
        jornada: int | None = None,
        valor_em_centavos: bool = False,
    ) -> dict[str, Any]:
        """PIX recorrente. ``frequencia``: semanal (teste), mensal, bimestral, trimestral,
        quadrimestral, semestral ou anual. ``valor_promocional`` vale só na 1ª cobrança.

        ``cliente``: ``{'name', 'email', 'phoneNumber', 'document': {'type', 'number'}, 'address': {...}}``.
        """
        if not webhook_url:
            raise ErroRPA("Assinaturas da PushinPay exigem webhook_url.")
        codigo = FREQUENCIAS.get(str(frequencia).lower(), frequencia)
        if codigo not in FREQUENCIAS.values():
            raise ErroRPA(f"Frequência inválida: {frequencia}. Use {', '.join(FREQUENCIAS)}.")
        centavos = para_centavos(valor, valor_em_centavos)
        if centavos < VALOR_MINIMO_COBRANCA:
            raise ErroRPA("O valor mínimo da assinatura é R$ 0,50.")
        corpo: dict[str, Any] = {
            "value": centavos,
            "frequency": int(codigo),
            "pix_recurring_retry_policy": 2 if novas_tentativas else 1,
            "webhook_url": webhook_url,
        }
        if valor_promocional is not None:
            promo = para_centavos(valor_promocional, valor_em_centavos)
            if not VALOR_MINIMO_COBRANCA <= promo < centavos:
                raise ErroRPA("O valor promocional deve ser de no mínimo R$ 0,50 e menor que o valor.")
            corpo["promo_value"] = promo
        if jornada is not None:
            corpo["pix_recurring_journey"] = int(jornada)
        if nome:
            corpo["name"] = str(nome)[:200]
        if comentario:
            corpo["comment"] = str(comentario)[:30]
        if cliente:
            corpo["customer"] = cliente
        regras = _regras_split(split, recorrente=True)
        if regras:
            corpo["split_rules"] = regras
        assinatura = self.requisitar("POST", "/api/pix/cashIn/subscription", corpo)
        logger.success(f"PushinPay: assinatura de R$ {centavos / 100:.2f} criada.")
        return _com_reais(assinatura) if isinstance(assinatura, dict) else assinatura

    def listar_assinaturas(self, params: dict[str, Any] | None = None) -> Any:
        return self.requisitar("GET", "/api/pix/cashIn/subscription", params=params)

    def cancelar_assinatura(self, assinatura_id: str) -> Any:
        resultado = self.requisitar("DELETE", f"/api/pix/cashIn/subscription/{quote(str(assinatura_id), safe='')}/cancel")
        logger.success(f"PushinPay: assinatura {assinatura_id} cancelada.")
        return resultado

    # -------------------------------------------------------------- boleto
    def criar_boleto(self, dados: dict[str, Any]) -> Any:
        """Cria boleto (``POST /api/transactions/bankslip``) — envie o corpo no formato da API."""
        return self.requisitar("POST", "/api/transactions/bankslip", dados)

    def consultar_boleto(self, boleto_id: str) -> Any:
        return self.requisitar("GET", f"/api/transactions/bankslip/show/{quote(str(boleto_id), safe='')}")

    def boletos_por_periodo(self, **params: Any) -> Any:
        """``GET /api/transactions/bankslip/period`` com os filtros informados."""
        return self.requisitar("GET", "/api/transactions/bankslip/period", params=params or None)

    def dados_boleto(self, transacao_id: str) -> Any:
        return self.requisitar("GET", f"/api/transactions/{quote(str(transacao_id), safe='')}/boleto")

    def baixar_pdf_boleto(self, transacao_id: str, destino: str | Path) -> Path:
        resposta = self.requisitar("GET", f"/api/transactions/{quote(str(transacao_id), safe='')}/boleto/pdf", bruto=True)
        caminho = Path(destino)
        caminho.parent.mkdir(parents=True, exist_ok=True)
        caminho.write_bytes(resposta.content)
        logger.success(f"PushinPay: PDF do boleto salvo em {caminho}")
        return caminho

    def cancelar_boleto(self, boleto_id: str) -> Any:
        return self.requisitar("POST", f"/api/transactions/bankslip/{quote(str(boleto_id), safe='')}/void")

    # --------------------------------------------------- conta e infrações
    def obter_conta(self, conta_id: str) -> Any:
        """Nome e id de outra conta PushinPay (útil para validar destino de split)."""
        return self.requisitar("GET", "/api/accounts/search", params={"id": str(conta_id)})

    def infracao_da_transacao(self, transacao_id: str) -> Any:
        """MED (Medida Especial de Devolução) de uma transação."""
        return self.requisitar("GET", f"/api/transactions/{quote(str(transacao_id), safe='')}/infraction")

    def listar_infracoes(self, **params: Any) -> Any:
        return self.requisitar("GET", "/api/infractions", params=params or None)


# ---------------------------------------------------------------- webhook
def validar_webhook(cabecalhos: dict[str, Any], nome_cabecalho: str, valor_esperado: str) -> bool:
    """Confere o cabeçalho customizado configurado no painel da PushinPay (comparação segura)."""
    recebidos = {str(k).lower(): str(v) for k, v in (cabecalhos or {}).items()}
    recebido = recebidos.get(nome_cabecalho.lower(), "")
    return bool(valor_esperado) and hmac.compare_digest(recebido, str(valor_esperado))


def ler_webhook(payload: dict[str, Any]) -> dict[str, Any]:
    """Normaliza o aviso da PushinPay: ``id``, ``status``, ``pago``, ``valor_reais``, pagador e assinatura."""
    if not isinstance(payload, dict) or not payload.get("id"):
        raise ErroRPA("Webhook da PushinPay sem id.")
    status = str(payload.get("status") or "").lower()
    return {
        "id": payload["id"],
        "status": status,
        "pago": status == "paid",
        "cancelado": status == "canceled",
        "valor_centavos": payload.get("value"),
        "valor_reais": para_reais(payload.get("value")),
        "end_to_end_id": payload.get("end_to_end_id"),
        "pagador_nome": payload.get("payer_name"),
        "pagador_documento": payload.get("payer_national_registration"),
        "assinatura_id": payload.get("subscription_id"),
        "assinatura_status": payload.get("subscription_status"),
        "parcela": payload.get("installment_number"),
    }


def _mensagem_erro(resposta: requests.Response) -> str:
    try:
        dados = resposta.json()
    except ValueError:
        return (resposta.text or "").strip()[:500]
    if isinstance(dados, dict):
        for chave in ("message", "error", "errors", "detail"):
            if dados.get(chave):
                return str(dados[chave])[:500]
    return str(dados)[:500]


# ---------------------------------------------------------------------------
# Atalhos de função (criam o cliente pelo .env ou usam ``cliente=``)
# ---------------------------------------------------------------------------
def _cliente(cliente: ClientePushinPay | None, kwargs: dict[str, Any]) -> ClientePushinPay:
    config = {c: kwargs.pop(c) for c in list(kwargs) if c in {"token", "sandbox", "url", "tempo_timeout"}}
    return cliente or ClientePushinPay(**config)


def pushinpay_criar_cobranca(valor: Any, cliente: ClientePushinPay | None = None, **kwargs: Any) -> dict[str, Any]:
    pix = _cliente(cliente, kwargs)
    return pix.criar_cobranca_pix(valor, **kwargs)


def pushinpay_consultar(transacao_id: str, cliente: ClientePushinPay | None = None, **kwargs: Any) -> dict[str, Any]:
    return _cliente(cliente, kwargs).consultar_transacao(transacao_id)


def pushinpay_saldo(cliente: ClientePushinPay | None = None, **kwargs: Any) -> dict[str, Any]:
    return _cliente(cliente, kwargs).consultar_saldo()
