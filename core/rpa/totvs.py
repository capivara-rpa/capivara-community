"""Comandos prontos para o TOTVS (Protheus e RM) — API padrão Cliente/Fornecedor.

Usa a API REST padronizada da TOTVS ``/api/crm/v1/customerVendor`` (contrato
``CustomerVendor`` v2 do repositório público ``totvs/ttalk-standard-message``),
disponível no Protheus a partir da 12.1.21 (adapter ``mats030``) e no RM a
partir da 12.1.29. Fornecedor = ``entityType`` ``Vendor`` e ``type`` ``"2"``.

Uso rápido::

    from core.rpa.totvs import ClienteTOTVS

    totvs = ClienteTOTVS()  # TOTVS_URL, TOTVS_USUARIO, TOTVS_SENHA no .env
    totvs.criar_fornecedor(
        "F00001", "01", "ACME Ltda", nome_fantasia="ACME", cnpj="12345678000190",
        endereco={"logradouro": "Av. Paulista", "numero": "1000", "bairro": "Bela Vista",
                  "cep": "01310100", "cidade_codigo": "50308", "cidade": "São Paulo", "uf": "SP"},
        email="fiscal@acme.com",
    )
    totvs.adicionar_conta_bancaria("F00001", "01", banco="341", agencia="1234", conta="56789", digito_conta="0")

No Protheus, ``TOTVS_URL`` costuma terminar em ``/rest`` (ex.:
``http://servidor:8080/rest``). Autenticação Basic (padrão) ou OAuth2
(``/api/oauth2/v1/token``, ``TOTVS_AUTENTICACAO=oauth2``). ``TOTVS_TENANT``
(``"01,01"`` = empresa,filial) vai no cabeçalho ``tenantId``.
"""

from __future__ import annotations

import time
from typing import Any
from urllib.parse import quote

import requests
from loguru import logger

from core.tratador import ErroRPA, tentar_novamente
from settings.parametros import (
    TOTVS_AUTENTICACAO,
    TOTVS_SENHA,
    TOTVS_SEPARADOR_ID,
    TOTVS_TENANT,
    TOTVS_URL,
    TOTVS_USUARIO,
)

CAMINHO_API = "api/crm/v1/customerVendor"
CAMINHO_TOKEN = "api/oauth2/v1/token"
ENTIDADE_FORNECEDOR = "Vendor"
TIPO_FORNECEDOR = "2"  # 1 cliente, 2 fornecedor, 3 ambos (o Protheus não aceita "ambos")
SITUACAO_ATIVO = "1"
SITUACAO_INATIVO = "2"


def _somente_digitos(valor: Any) -> str:
    return "".join(c for c in str(valor or "") if c.isdigit())


def montar_endereco(
    logradouro: str | None = None,
    numero: str | None = None,
    complemento: str | None = None,
    bairro: str | None = None,
    cep: str | None = None,
    cidade: str | None = None,
    cidade_codigo: str | None = None,
    uf: str | None = None,
    pais: str | None = None,
) -> dict[str, Any]:
    """Endereço no formato ``Address`` da TOTVS (``cidade_codigo`` = código IBGE do município)."""
    endereco: dict[str, Any] = {}
    for chave, valor in (
        ("address", logradouro),
        ("number", numero),
        ("complement", complemento),
        ("district", bairro),
        ("zipCode", _somente_digitos(cep) if cep else None),
    ):
        if valor not in (None, ""):
            endereco[chave] = valor
    if cidade or cidade_codigo:
        endereco["city"] = {
            k: v for k, v in (("cityCode", cidade_codigo), ("cityDescription", cidade)) if v
        }
    if uf:
        endereco["state"] = {"stateId": str(uf).upper()}
    if pais:
        endereco["country"] = {"countryCode": pais}
    return endereco


def montar_conta_bancaria(
    banco: str,
    agencia: str,
    conta: str,
    digito_agencia: str | None = None,
    digito_conta: str | None = None,
    poupanca: bool = False,
    principal: bool = True,
    nome_banco: str | None = None,
) -> dict[str, Any]:
    """Conta no formato ``bankingInformation`` (no Protheus grava na tabela FIL)."""
    conta_bancaria: dict[str, Any] = {
        "bankCode": str(banco),
        "branchCode": str(agencia),
        "checkingAccountNumber": str(conta),
        "checkingAccountType": "2" if poupanca else "1",
        "mainAccount": "1" if principal else "2",
    }
    if digito_agencia:
        conta_bancaria["branchKey"] = str(digito_agencia)
    if digito_conta:
        conta_bancaria["checkingAccountNumberKey"] = str(digito_conta)
    if nome_banco:
        conta_bancaria["bankName"] = nome_banco
    return conta_bancaria


def montar_contato(
    nome: str,
    email: str | None = None,
    telefone: str | None = None,
    ddd: str | None = None,
    cargo: str | None = None,
    departamento: str | None = None,
) -> dict[str, Any]:
    """Contato no formato ``ContactInformation`` da TOTVS."""
    contato: dict[str, Any] = {"ContactInformationName": nome}
    if cargo:
        contato["ContactInformationTitle"] = cargo
    if departamento:
        contato["ContactInformationDepartment"] = departamento
    comunicacao = {
        k: v for k, v in (("Email", email), ("PhoneNumber", telefone), ("DiallingCode", ddd)) if v
    }
    if comunicacao:
        contato["CommunicationInformation"] = comunicacao
    return contato


def montar_fornecedor(
    codigo: str | None = None,
    loja: str | None = None,
    nome: str | None = None,
    nome_fantasia: str | None = None,
    cnpj: str | None = None,
    cpf: str | None = None,
    inscricao_estadual: str | None = None,
    inscricao_municipal: str | None = None,
    endereco: dict[str, Any] | None = None,
    email: str | None = None,
    telefone: str | None = None,
    ddd: str | None = None,
    site: str | None = None,
    condicao_pagamento: str | None = None,
    filial: str | None = None,
    ativo: bool | None = None,
    contas: list[dict[str, Any]] | None = None,
    contatos: list[dict[str, Any]] | None = None,
    **campos: Any,
) -> dict[str, Any]:
    """Monta o corpo ``customerVendorInfo`` a partir de parâmetros em português.

    ``endereco`` aceita os parâmetros de :func:`montar_endereco`; ``contas`` e
    ``contatos`` aceitam dicts prontos ou os parâmetros de
    :func:`montar_conta_bancaria` / :func:`montar_contato`. Campos extras vão
    com o nome da TOTVS (``paymentConditionCode``, ``strategicCustomerType``…).
    """
    corpo: dict[str, Any] = {}
    for chave, valor in (
        ("branchId", filial),
        ("code", codigo),
        ("storeId", loja),
        ("name", nome),
        ("shortName", nome_fantasia),
        ("paymentConditionCode", condicao_pagamento),
    ):
        if valor not in (None, ""):
            corpo[chave] = valor
    if cnpj or cpf:
        corpo["entityType"] = "J" if cnpj else "F"

    documentos = []
    if cnpj:
        documentos.append({"name": "CNPJ", "scope": "Federal", "Id": [_somente_digitos(cnpj)]})
    if cpf:
        documentos.append({"name": "CPF", "scope": "Federal", "Id": [_somente_digitos(cpf)]})
    if inscricao_estadual:
        documentos.append(
            {"name": "INSCRICAO ESTADUAL", "scope": "State", "Id": [str(inscricao_estadual)]}
        )
    if inscricao_municipal:
        documentos.append(
            {"name": "INSCRICAO MUNICIPAL", "scope": "Municipal", "Id": [str(inscricao_municipal)]}
        )
    if documentos:
        corpo["governmentalInformation"] = documentos

    if endereco:
        corpo["address"] = (
            endereco if "address" in endereco or "city" in endereco else montar_endereco(**endereco)
        )
    comunicacao = {
        k: v
        for k, v in (("Email", email), ("PhoneNumber", telefone), ("DiallingCode", ddd), ("HomePage", site))
        if v
    }
    if comunicacao:
        corpo["listOfCommunicationInformation"] = [{"Type": "1", **comunicacao}]
    if contas:
        corpo["listOfBankingInformation"] = [
            c if "bankCode" in c else montar_conta_bancaria(**c) for c in contas
        ]
    if contatos:
        corpo["listOfContacts"] = [
            c if "ContactInformationName" in c else montar_contato(**c) for c in contatos
        ]
    if ativo is not None:
        corpo["registerSituation"] = SITUACAO_ATIVO if ativo else SITUACAO_INATIVO
    corpo.update({k: v for k, v in campos.items() if v is not None})
    return corpo


class ClienteTOTVS:
    """Cliente REST da API padrão Cliente/Fornecedor (Protheus/RM)."""

    def __init__(
        self,
        url: str | None = None,
        usuario: str | None = None,
        senha: str | None = None,
        autenticacao: str | None = None,
        tenant: str | None = None,
        separador_id: str | None = None,
        token: str | None = None,
        tempo_timeout: int = 60,
        verificar_ssl: bool = True,
    ) -> None:
        self.url = str(url or TOTVS_URL or "").rstrip("/")
        if not self.url:
            raise ErroRPA(
                "Informe url ou configure TOTVS_URL no .env (ex.: http://servidor:8080/rest)."
            )
        self.usuario = str(usuario or TOTVS_USUARIO or "")
        self._senha = str(senha or TOTVS_SENHA or "")
        self.autenticacao = str(autenticacao or TOTVS_AUTENTICACAO or "basic").lower()
        if self.autenticacao not in {"basic", "oauth2"}:
            raise ErroRPA("autenticacao deve ser 'basic' ou 'oauth2'.")
        self.separador_id = TOTVS_SEPARADOR_ID if separador_id is None else separador_id
        self.tempo_timeout = tempo_timeout
        self.verificar_ssl = verificar_ssl
        self._token = str(token or "")
        self._token_expira = 0.0
        if not self._token and not (self.usuario and self._senha):
            raise ErroRPA("Informe usuario/senha (TOTVS_USUARIO/TOTVS_SENHA) ou token.")
        self.sessao = requests.Session()
        self.sessao.headers.update({"Accept": "application/json", "User-Agent": "Capivara/1.0"})
        tenant = tenant or TOTVS_TENANT
        if tenant:
            self.sessao.headers["tenantId"] = str(tenant)
        if self._token:
            self.sessao.headers["Authorization"] = f"Bearer {self._token}"
        elif self.autenticacao == "basic":
            self.sessao.auth = (self.usuario, self._senha)

    # ------------------------------------------------------------------ base
    def token(self, forcar: bool = False) -> str:
        """Obtém (ou reaproveita) o token OAuth2 da TOTVS (``grant_type=password``)."""
        if self._token and not forcar and (not self._token_expira or time.time() < self._token_expira):
            return self._token
        resposta = self._enviar(
            "POST",
            f"{self.url}/{CAMINHO_TOKEN}",
            params={"grant_type": "password", "username": self.usuario, "password": self._senha},
        )
        if not resposta.ok:
            raise ErroRPA(f"TOTVS negou o token: HTTP {resposta.status_code} — {_mensagem_erro(resposta)}")
        try:
            dados = resposta.json()
        except ValueError as exc:
            raise ErroRPA("TOTVS devolveu um token inválido.") from exc
        self._token = str(dados.get("access_token") or "")
        if not self._token:
            raise ErroRPA("TOTVS não devolveu access_token.")
        expira = float(dados.get("expires_in") or 0)
        self._token_expira = time.time() + expira - 30 if expira else 0.0
        self.sessao.headers["Authorization"] = f"Bearer {self._token}"
        logger.success("TOTVS: token OAuth2 obtido.")
        return self._token

    @tentar_novamente(
        vezes=3,
        espera=1.0,
        excecoes=(requests.exceptions.ConnectionError, requests.exceptions.Timeout),
    )
    def _enviar(self, metodo: str, url: str, **kwargs: Any) -> requests.Response:
        kwargs.setdefault("timeout", self.tempo_timeout)
        kwargs.setdefault("verify", self.verificar_ssl)
        inicio = time.perf_counter()
        resposta = self.sessao.request(metodo, url, **kwargs)
        duracao = time.perf_counter() - inicio
        caminho = url.removeprefix(self.url)
        if resposta.ok:
            logger.success(f"TOTVS {metodo} {caminho} -> {resposta.status_code} ({duracao:.2f}s)")
        else:
            logger.error(f"TOTVS {metodo} {caminho} -> {resposta.status_code} ({duracao:.2f}s)")
        return resposta

    def requisitar(
        self,
        metodo: str,
        caminho: str,
        dados: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Chama qualquer rota REST da TOTVS (caminho relativo à ``url``)."""
        if self.autenticacao == "oauth2":
            self.token()
        metodo = metodo.upper()
        url = f"{self.url}/{caminho.lstrip('/')}"
        resposta = self._enviar(metodo, url, json=dados, params=params)
        if resposta.status_code == 401 and self.autenticacao == "oauth2":
            self.token(forcar=True)
            resposta = self._enviar(metodo, url, json=dados, params=params)
        if not resposta.ok:
            raise ErroRPA(
                f"TOTVS recusou {metodo} {caminho}: HTTP {resposta.status_code} — {_mensagem_erro(resposta)}"
            )
        if not resposta.content:
            return {}
        try:
            corpo = resposta.json()
        except ValueError as exc:
            raise ErroRPA(f"TOTVS devolveu uma resposta que não é JSON em {caminho}.") from exc
        return corpo if isinstance(corpo, dict) else {"items": corpo}

    def id_fornecedor(self, codigo: str, loja: str | None = None) -> str:
        """Identificador da URL: ``codigo`` + separador + ``loja`` (``TOTVS_SEPARADOR_ID``)."""
        if not str(codigo or "").strip():
            raise ErroRPA("Informe o código do fornecedor.")
        texto = f"{codigo}{self.separador_id}{loja}" if loja else str(codigo)
        return quote(texto, safe="")

    def _caminho(self, codigo: str, loja: str | None) -> str:
        return f"{CAMINHO_API}/{ENTIDADE_FORNECEDOR}/{self.id_fornecedor(codigo, loja)}"

    # ----------------------------------------------------------- fornecedor
    def listar_fornecedores(
        self,
        pagina: int = 1,
        por_pagina: int = 50,
        campos: str | None = None,
        ordem: str | None = None,
        filtro: str | None = None,
        todos: bool = False,
    ) -> list[dict[str, Any]]:
        """Lista fornecedores (``filtro`` só é aceito pelo RM)."""
        params: dict[str, Any] = {"page": pagina, "pageSize": por_pagina}
        for chave, valor in (("fields", campos), ("order", ordem), ("filter", filtro)):
            if valor:
                params[chave] = valor
        itens: list[dict[str, Any]] = []
        while True:
            dados = self.requisitar("GET", f"{CAMINHO_API}/{ENTIDADE_FORNECEDOR}", params=dict(params))
            itens.extend(dados.get("items") or dados.get("Items") or [])
            if not (todos and (dados.get("hasNext") or dados.get("hasnext"))):
                break
            params["page"] = int(params["page"]) + 1
        logger.info(f"TOTVS: {len(itens)} fornecedor(es) listado(s).")
        return itens

    def obter_fornecedor(self, codigo: str, loja: str | None = None) -> dict[str, Any]:
        """Dados do fornecedor (código + loja)."""
        return self.requisitar("GET", self._caminho(codigo, loja))

    def buscar_fornecedor(self, codigo: str, loja: str | None = None) -> dict[str, Any] | None:
        """Como :meth:`obter_fornecedor`, mas devolve ``None`` se não existir (404)."""
        try:
            return self.obter_fornecedor(codigo, loja)
        except ErroRPA as erro:
            if "HTTP 404" in str(erro):
                return None
            raise

    def criar_fornecedor(
        self, codigo: str | None, loja: str | None, nome: str, **dados: Any
    ) -> dict[str, Any]:
        """Inclui o fornecedor (POST). Aceita os parâmetros de :func:`montar_fornecedor`."""
        corpo = montar_fornecedor(codigo=codigo, loja=loja, nome=nome, **dados)
        corpo["type"] = TIPO_FORNECEDOR
        criado = self.requisitar("POST", CAMINHO_API, corpo)
        logger.success(f"TOTVS: fornecedor '{nome}' incluído ({codigo or 'código automático'}/{loja or '-'}).")
        return criado

    def editar_fornecedor(self, codigo: str, loja: str | None = None, **dados: Any) -> dict[str, Any]:
        """Altera o fornecedor (PUT) — envie só o que muda."""
        corpo = montar_fornecedor(**dados)
        if not corpo:
            raise ErroRPA("Nada para atualizar no fornecedor.")
        corpo.setdefault("type", TIPO_FORNECEDOR)
        editado = self.requisitar("PUT", self._caminho(codigo, loja), corpo)
        logger.success(f"TOTVS: fornecedor {codigo}/{loja or '-'} atualizado ({', '.join(corpo)}).")
        return editado

    def inativar_fornecedor(self, codigo: str, loja: str | None = None) -> dict[str, Any]:
        """Bloqueia o fornecedor (``registerSituation`` inativo; ``A2_MSBLQL`` no Protheus)."""
        return self.editar_fornecedor(codigo, loja, ativo=False)

    def ativar_fornecedor(self, codigo: str, loja: str | None = None) -> dict[str, Any]:
        return self.editar_fornecedor(codigo, loja, ativo=True)

    def excluir_fornecedor(self, codigo: str, loja: str | None = None) -> dict[str, Any]:
        """Exclui o fornecedor (DELETE). O ERP recusa se houver movimentação."""
        resultado = self.requisitar("DELETE", self._caminho(codigo, loja))
        logger.success(f"TOTVS: fornecedor {codigo}/{loja or '-'} excluído.")
        return resultado

    # ------------------------------------------ endereço, contas e contatos
    def atualizar_endereco(self, codigo: str, loja: str | None = None, **endereco: Any) -> dict[str, Any]:
        """Grava o endereço principal (parâmetros de :func:`montar_endereco`)."""
        corpo = montar_endereco(**endereco)
        if not corpo:
            raise ErroRPA("Informe ao menos um campo do endereço.")
        return self.editar_fornecedor(codigo, loja, address=corpo)

    def listar_contas_bancarias(self, codigo: str, loja: str | None = None) -> list[dict[str, Any]]:
        return list(self.obter_fornecedor(codigo, loja).get("listOfBankingInformation") or [])

    def adicionar_conta_bancaria(
        self, codigo: str, loja: str | None = None, manter_existentes: bool = True, **conta: Any
    ) -> dict[str, Any]:
        """Inclui uma conta bancária no fornecedor (parâmetros de :func:`montar_conta_bancaria`).

        Como o PUT pode substituir a lista, por padrão lê as contas atuais e reenvia
        todas mais a nova (``manter_existentes=False`` envia só a nova). Uma conta
        igual (banco/agência/conta) já cadastrada não é duplicada.
        """
        nova = montar_conta_bancaria(**conta)
        contas = self.listar_contas_bancarias(codigo, loja) if manter_existentes else []
        chave = (nova["bankCode"], nova["branchCode"], nova["checkingAccountNumber"])
        iguais = [
            c for c in contas
            if (str(c.get("bankCode")), str(c.get("branchCode")), str(c.get("checkingAccountNumber"))) == chave
        ]
        if iguais:
            logger.info(f"TOTVS: conta {nova['bankCode']}/{nova['branchCode']} já existe no fornecedor {codigo}.")
            return {"ja_existia": True, "conta": iguais[0]}
        if nova["mainAccount"] == "1":
            contas = [{**c, "mainAccount": "2"} for c in contas]
        return self.editar_fornecedor(codigo, loja, contas=[*contas, nova])

    def adicionar_contato(
        self, codigo: str, loja: str | None = None, manter_existentes: bool = True, **contato: Any
    ) -> dict[str, Any]:
        """Inclui um contato no fornecedor (parâmetros de :func:`montar_contato`)."""
        novo = montar_contato(**contato)
        existentes = (
            list(self.obter_fornecedor(codigo, loja).get("listOfContacts") or [])
            if manter_existentes
            else []
        )
        return self.editar_fornecedor(codigo, loja, contatos=[*existentes, novo])


def _mensagem_erro(resposta: requests.Response) -> str:
    """Mensagem útil do ``ErrorModel`` da TOTVS (``message``/``detailedMessage``)."""
    try:
        dados = resposta.json()
    except ValueError:
        return (resposta.text or "").strip()[:500]
    if isinstance(dados, dict):
        partes = [str(dados.get(k)) for k in ("message", "detailedMessage", "errorMessage") if dados.get(k)]
        if dados.get("details"):
            partes.append(str(dados["details"]))
        if partes:
            return " | ".join(partes)[:500]
    return str(dados)[:500]


# ---------------------------------------------------------------------------
# Atalhos de função (criam o cliente pelo .env ou usam ``cliente=``)
# ---------------------------------------------------------------------------
_CONFIG_CHAVES = {
    "url", "usuario", "senha", "autenticacao", "tenant", "separador_id", "token",
    "tempo_timeout", "verificar_ssl",
}


def _cliente(cliente: ClienteTOTVS | None, kwargs: dict[str, Any]) -> ClienteTOTVS:
    config = {chave: kwargs.pop(chave) for chave in list(kwargs) if chave in _CONFIG_CHAVES}
    return cliente or ClienteTOTVS(**config)


def totvs_buscar_fornecedor(
    codigo: str, loja: str | None = None, cliente: ClienteTOTVS | None = None, **kwargs: Any
) -> dict[str, Any] | None:
    return _cliente(cliente, kwargs).buscar_fornecedor(codigo, loja)


def totvs_criar_fornecedor(
    codigo: str | None, loja: str | None, nome: str, cliente: ClienteTOTVS | None = None, **kwargs: Any
) -> dict[str, Any]:
    totvs = _cliente(cliente, kwargs)
    return totvs.criar_fornecedor(codigo, loja, nome, **kwargs)


def totvs_editar_fornecedor(
    codigo: str, loja: str | None = None, cliente: ClienteTOTVS | None = None, **kwargs: Any
) -> dict[str, Any]:
    totvs = _cliente(cliente, kwargs)
    return totvs.editar_fornecedor(codigo, loja, **kwargs)


def totvs_adicionar_conta_bancaria(
    codigo: str, loja: str | None = None, cliente: ClienteTOTVS | None = None, **kwargs: Any
) -> dict[str, Any]:
    totvs = _cliente(cliente, kwargs)
    return totvs.adicionar_conta_bancaria(codigo, loja, **kwargs)
