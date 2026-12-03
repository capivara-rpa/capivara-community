"""Comandos prontos para o SAP S/4HANA — Business Partner (fornecedores e clientes).

Usa a API OData v2 oficial ``API_BUSINESS_PARTNER``
(``/sap/opu/odata/sap/API_BUSINESS_PARTNER``), a mesma do SAP API Business Hub.
Gravações pedem o token CSRF automaticamente (``x-csrf-token: Fetch``) e
reaproveitam os cookies da sessão.

Uso rápido::

    from core.rpa.sap_s4 import ClienteS4

    s4 = ClienteS4()  # SAP_S4_URL, SAP_S4_USUARIO, SAP_S4_SENHA, SAP_S4_MANDANTE
    bp = s4.criar_fornecedor(
        "ACME Ltda", cnpj="12.345.678/0001-90", agrupamento="BPAB",
        endereco={"rua": "Av. Paulista", "numero": "1000", "cidade": "São Paulo",
                  "uf": "SP", "cep": "01310-100", "email": "fiscal@acme.com"},
        banco={"banco": "34101234", "conta": "56789-0", "titular": "ACME Ltda"},
    )
    s4.editar_parceiro(bp["BusinessPartner"], nome_busca="ACME")

Criar é *deep insert* (parceiro + endereço + papéis + impostos + banco numa
chamada só; tudo ou nada). Editar é uma entidade por vez (a API não aceita
PATCH profundo). Os campos obrigatórios (agrupamento, papéis, empresa, org. de
compras) dependem da configuração de cada S/4 — valide em homologação; o
sandbox público da SAP não aceita criação.
"""

from __future__ import annotations

import time
from typing import Any

import requests
from loguru import logger

from core.tratador import ErroRPA, tentar_novamente
from settings.parametros import (
    SAP_S4_MANDANTE,
    SAP_S4_SENHA,
    SAP_S4_TOKEN,
    SAP_S4_URL,
    SAP_S4_USUARIO,
)

SERVICO = "sap/opu/odata/sap/API_BUSINESS_PARTNER"
PAPEIS_FORNECEDOR = ("FLVN00", "FLVN01")  # fornecedor (financeiro) e fornecedor (compras)
PAPEIS_CLIENTE = ("FLCU00", "FLCU01")  # cliente (financeiro) e cliente (vendas)
TIPO_CNPJ = "BR1"
TIPO_CPF = "BR2"
TIPO_IE = "BR3"
TIPO_IM = "BR4"

_ENDERECO = {
    "rua": "StreetName",
    "numero": "HouseNumber",
    "complemento": "HouseNumberSupplementText",
    "bairro": "District",
    "cidade": "CityName",
    "uf": "Region",
    "cep": "PostalCode",
    "pais": "Country",
    "idioma": "Language",
}
_BANCO = {
    "pais": "BankCountryKey",
    "banco": "BankNumber",
    "conta": "BankAccount",
    "titular": "BankAccountHolderName",
    "nome_conta": "BankAccountName",
    "chave_controle": "BankControlKey",
    "swift": "SWIFTCode",
    "iban": "IBAN",
    "referencia": "BankAccountReferenceText",
    "id": "BankIdentification",
}
_PARCEIRO = {
    "nome": "OrganizationBPName1",
    "nome2": "OrganizationBPName2",
    "primeiro_nome": "FirstName",
    "sobrenome": "LastName",
    "nome_busca": "SearchTerm1",
    "nome_busca2": "SearchTerm2",
    "agrupamento": "BusinessPartnerGrouping",
    "categoria": "BusinessPartnerCategory",
    "idioma": "CorrespondenceLanguage",
    "bloqueado": "BusinessPartnerIsBlocked",
}


def _montar(mapa: dict[str, str], valores: dict[str, Any]) -> dict[str, Any]:
    return {mapa.get(k, k): v for k, v in valores.items() if v is not None}


def _digitos(valor: Any) -> str:
    return "".join(c for c in str(valor or "") if c.isdigit())


def _chave(valor: Any) -> str:
    """Literal OData com aspas simples escapadas: ``'D''Ávila'``."""
    return "'" + str(valor).replace("'", "''") + "'"


def montar_endereco(dados: dict[str, Any]) -> dict[str, Any]:
    """Endereço do BP com e-mail e telefone (``to_EmailAddress``/``to_PhoneNumber``)."""
    dados = dict(dados or {})
    email = dados.pop("email", None)
    telefone = dados.pop("telefone", None)
    celular = dados.pop("celular", None)
    dados.setdefault("pais", "BR")
    if dados.get("cep") and str(dados.get("pais")).upper() == "BR":
        cep = _digitos(dados["cep"])
        dados["cep"] = f"{cep[:5]}-{cep[5:]}" if len(cep) == 8 else dados["cep"]
    endereco = _montar(_ENDERECO, dados)
    if email:
        endereco["to_EmailAddress"] = [{"EmailAddress": email, "IsDefaultEmailAddress": True}]
    if telefone:
        endereco["to_PhoneNumber"] = [
            {"PhoneNumber": str(telefone), "DestinationLocationCountry": endereco.get("Country", "BR")}
        ]
    if celular:
        endereco["to_MobilePhoneNumber"] = [
            {"PhoneNumber": str(celular), "DestinationLocationCountry": endereco.get("Country", "BR")}
        ]
    return endereco


def montar_banco(dados: dict[str, Any]) -> dict[str, Any]:
    """Conta bancária do BP. No Brasil, ``banco`` é a chave do banco (banco + agência, ex.: ``34101234``)."""
    dados = dict(dados or {})
    dados.setdefault("pais", "BR")
    dados.setdefault("id", "0001")
    if not dados.get("banco") or not dados.get("conta"):
        raise ErroRPA("Conta bancária SAP: informe banco (chave do banco) e conta.")
    return _montar(_BANCO, dados)


def montar_impostos(
    cnpj: str | None = None,
    cpf: str | None = None,
    inscricao_estadual: str | None = None,
    inscricao_municipal: str | None = None,
) -> list[dict[str, str]]:
    """Números fiscais BR do BP: CNPJ (BR1), CPF (BR2), IE (BR3) e IM (BR4)."""
    impostos = []
    for tipo, valor, numerico in (
        (TIPO_CNPJ, cnpj, True),
        (TIPO_CPF, cpf, True),
        (TIPO_IE, inscricao_estadual, False),
        (TIPO_IM, inscricao_municipal, False),
    ):
        if valor:
            impostos.append({"BPTaxType": tipo, "BPTaxNumber": _digitos(valor) if numerico else str(valor)})
    return impostos


class ClienteS4:
    """Cliente OData do ``API_BUSINESS_PARTNER`` (Basic ou Bearer, com CSRF automático)."""

    def __init__(
        self,
        url: str | None = None,
        usuario: str | None = None,
        senha: str | None = None,
        token: str | None = None,
        mandante: str | None = None,
        tempo_timeout: int = 60,
        verificar_ssl: bool = True,
    ) -> None:
        base = str(url or SAP_S4_URL or "").rstrip("/")
        if not base:
            raise ErroRPA("Informe url ou configure SAP_S4_URL (ex.: https://meu-s4.empresa.com).")
        if "/sap/opu/odata" in base:
            base = base.split("/sap/opu/odata", 1)[0]
        self.url = base
        self.api_url = f"{base}/{SERVICO}"
        self.mandante = str(mandante or SAP_S4_MANDANTE or "")
        self.tempo_timeout = tempo_timeout
        self.verificar_ssl = verificar_ssl
        self._csrf: str | None = None
        self.sessao = requests.Session()
        self.sessao.headers.update({"Accept": "application/json", "User-Agent": "Capivara/1.0"})
        token = token or SAP_S4_TOKEN
        usuario = usuario or SAP_S4_USUARIO
        senha = senha or SAP_S4_SENHA
        if token:
            self.sessao.headers["Authorization"] = f"Bearer {token}"
        elif usuario and senha:
            self.sessao.auth = (usuario, senha)
        else:
            raise ErroRPA("Informe usuario/senha (SAP_S4_USUARIO/SAP_S4_SENHA) ou token.")

    # ------------------------------------------------------------------ base
    def _params(self, params: dict[str, Any] | None = None) -> dict[str, Any]:
        resultado = {"$format": "json", **(params or {})}
        if self.mandante:
            resultado["sap-client"] = self.mandante
        return resultado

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
        caminho = url.removeprefix(self.api_url)
        if resposta.ok:
            logger.success(f"SAP S/4 {metodo} {caminho or '/'} -> {resposta.status_code} ({duracao:.2f}s)")
        else:
            logger.error(f"SAP S/4 {metodo} {caminho or '/'} -> {resposta.status_code} ({duracao:.2f}s)")
        return resposta

    def token_csrf(self, renovar: bool = False) -> str:
        """Busca o token CSRF (``x-csrf-token: Fetch``) usado nas gravações."""
        if self._csrf and not renovar:
            return self._csrf
        resposta = self._enviar(
            "GET", f"{self.api_url}/", params=self._params(), headers={"x-csrf-token": "Fetch"}
        )
        token = resposta.headers.get("x-csrf-token") or resposta.headers.get("X-CSRF-Token")
        if not resposta.ok or not token or token.lower() == "required":
            raise ErroRPA(
                f"SAP S/4 não devolveu o token CSRF (HTTP {resposta.status_code}) — {_mensagem_erro(resposta)}"
            )
        self._csrf = token
        return token

    def requisitar(
        self,
        metodo: str,
        caminho: str,
        dados: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Chama qualquer entidade do serviço (caminho relativo, ex.: ``A_Supplier('1000')``)."""
        metodo = metodo.upper()
        url = f"{self.api_url}/{caminho.lstrip('/')}"
        headers: dict[str, str] = {}
        if metodo != "GET":
            headers["x-csrf-token"] = self.token_csrf()
            headers["Content-Type"] = "application/json"
            if metodo in {"PATCH", "PUT", "MERGE", "DELETE"}:
                headers["If-Match"] = "*"
        resposta = self._enviar(metodo, url, json=dados, params=self._params(params), headers=headers)
        if resposta.status_code == 403 and metodo != "GET" and "required" in str(
            resposta.headers.get("x-csrf-token", "")
        ).lower():
            headers["x-csrf-token"] = self.token_csrf(renovar=True)
            resposta = self._enviar(metodo, url, json=dados, params=self._params(params), headers=headers)
        if not resposta.ok:
            raise ErroRPA(
                f"SAP S/4 recusou {metodo} {caminho}: HTTP {resposta.status_code} — {_mensagem_erro(resposta)}"
            )
        if not resposta.content:
            return {}
        try:
            corpo = resposta.json()
        except ValueError as exc:
            raise ErroRPA(f"SAP S/4 devolveu uma resposta que não é JSON em {caminho}.") from exc
        dados_d = corpo.get("d", corpo) if isinstance(corpo, dict) else corpo
        return dados_d if isinstance(dados_d, dict) else {"results": dados_d}

    def listar(
        self,
        entidade: str,
        filtro: str | None = None,
        limite: int = 50,
        pular: int = 0,
        campos: str | None = None,
        expandir: str | None = None,
        ordenar: str | None = None,
    ) -> list[dict[str, Any]]:
        """Lista uma entidade com ``$filter``, ``$top``, ``$skip``, ``$select``, ``$expand``, ``$orderby``."""
        params: dict[str, Any] = {"$top": limite, "$skip": pular}
        for chave, valor in (("$filter", filtro), ("$select", campos), ("$expand", expandir), ("$orderby", ordenar)):
            if valor:
                params[chave] = valor
        dados = self.requisitar("GET", entidade, params=params)
        itens = dados.get("results", []) if isinstance(dados, dict) else []
        logger.info(f"SAP S/4: {len(itens)} item(ns) em {entidade}.")
        return itens

    # ------------------------------------------------------------ parceiro
    def buscar_parceiros(
        self,
        nome: str | None = None,
        cnpj: str | None = None,
        cpf: str | None = None,
        fornecedor: bool | None = None,
        filtro: str | None = None,
        limite: int = 50,
    ) -> list[dict[str, Any]]:
        """Busca BPs por nome (contém), CNPJ/CPF ou só fornecedores. CNPJ/CPF consultam ``A_BusinessPartnerTaxNumber``."""
        if cnpj or cpf:
            tipo, numero = (TIPO_CNPJ, cnpj) if cnpj else (TIPO_CPF, cpf)
            impostos = self.listar(
                "A_BusinessPartnerTaxNumber",
                f"BPTaxType eq '{tipo}' and BPTaxNumber eq {_chave(_digitos(numero))}",
                limite,
            )
            return [self.obter_parceiro(i["BusinessPartner"]) for i in impostos]
        condicoes = [filtro] if filtro else []
        if nome:
            condicoes.append(f"substringof({_chave(nome)}, BusinessPartnerFullName)")
        if fornecedor:
            condicoes.append("Supplier ne ''")
        return self.listar("A_BusinessPartner", " and ".join(condicoes) or None, limite)

    def obter_parceiro(self, parceiro: str, expandir: str | None = None) -> dict[str, Any]:
        """Dados do BP (``expandir='to_BusinessPartnerAddress,to_BusinessPartnerBank'`` traz os filhos)."""
        params = {"$expand": expandir} if expandir else None
        return self.requisitar("GET", f"A_BusinessPartner({_chave(parceiro)})", params=params)

    def _criar(
        self,
        papeis: tuple[str, ...],
        nome: str | None,
        cnpj: str | None,
        cpf: str | None,
        endereco: dict[str, Any] | None,
        banco: dict[str, Any] | list[dict[str, Any]] | None,
        inscricao_estadual: str | None,
        pessoa_fisica: bool,
        extras_filho: dict[str, Any],
        campos: dict[str, Any],
    ) -> dict[str, Any]:
        corpo = _montar(_PARCEIRO, campos)
        corpo.setdefault("BusinessPartnerCategory", "1" if pessoa_fisica else "2")
        if nome:
            if pessoa_fisica:
                partes = str(nome).split(" ", 1)
                corpo.setdefault("FirstName", partes[0])
                corpo.setdefault("LastName", partes[1] if len(partes) > 1 else partes[0])
            else:
                corpo.setdefault("OrganizationBPName1", str(nome)[:40])
            corpo.setdefault("SearchTerm1", str(nome)[:20].upper())
        corpo["to_BusinessPartnerRole"] = [{"BusinessPartnerRole": papel} for papel in papeis]
        impostos = montar_impostos(cnpj, cpf, inscricao_estadual)
        if impostos:
            corpo["to_BusinessPartnerTax"] = impostos
        if endereco:
            corpo["to_BusinessPartnerAddress"] = [montar_endereco(endereco)]
        if banco:
            contas = banco if isinstance(banco, list) else [banco]
            corpo["to_BusinessPartnerBank"] = [
                montar_banco({**c, "id": c.get("id") or f"{i + 1:04d}"}) for i, c in enumerate(contas)
            ]
        corpo.update(extras_filho)
        return self.requisitar("POST", "A_BusinessPartner", corpo)

    def criar_fornecedor(
        self,
        nome: str,
        cnpj: str | None = None,
        cpf: str | None = None,
        endereco: dict[str, Any] | None = None,
        banco: dict[str, Any] | list[dict[str, Any]] | None = None,
        inscricao_estadual: str | None = None,
        empresa: str | None = None,
        conta_conciliacao: str | None = None,
        condicao_pagamento: str | None = None,
        org_compras: str | None = None,
        moeda_pedido: str = "BRL",
        papeis: tuple[str, ...] = PAPEIS_FORNECEDOR,
        **campos: Any,
    ) -> dict[str, Any]:
        """Cria o BP já como fornecedor (papéis FLVN00/FLVN01), com endereço, CNPJ/CPF e banco.

        ``empresa`` (+ ``conta_conciliacao``) estende para a empresa (``A_SupplierCompany``);
        ``org_compras`` estende para a organização de compras (``A_SupplierPurchasingOrg``).
        Devolve o registro com ``BusinessPartner`` e ``Supplier``.
        """
        fornecedor: dict[str, Any] = {}
        if empresa:
            fornecedor["to_SupplierCompany"] = [
                _montar(
                    {},
                    {
                        "CompanyCode": empresa,
                        "ReconciliationAccount": conta_conciliacao,
                        "PaymentTerms": condicao_pagamento,
                    },
                )
            ]
        if org_compras:
            fornecedor["to_SupplierPurchasingOrg"] = [
                _montar(
                    {},
                    {
                        "PurchasingOrganization": org_compras,
                        "PurchaseOrderCurrency": moeda_pedido,
                        "PaymentTerms": condicao_pagamento,
                    },
                )
            ]
        extras = {"to_Supplier": fornecedor} if fornecedor else {}
        criado = self._criar(
            papeis, nome, cnpj, cpf, endereco, banco, inscricao_estadual, bool(cpf and not cnpj), extras, campos
        )
        logger.success(
            f"SAP S/4: fornecedor '{nome}' criado (BP {criado.get('BusinessPartner')}, "
            f"Supplier {criado.get('Supplier') or criado.get('BusinessPartner')})."
        )
        return criado

    def criar_cliente(
        self,
        nome: str,
        cnpj: str | None = None,
        cpf: str | None = None,
        endereco: dict[str, Any] | None = None,
        banco: dict[str, Any] | list[dict[str, Any]] | None = None,
        inscricao_estadual: str | None = None,
        papeis: tuple[str, ...] = PAPEIS_CLIENTE,
        **campos: Any,
    ) -> dict[str, Any]:
        """Cria o BP como cliente (papéis FLCU00/FLCU01)."""
        criado = self._criar(
            papeis, nome, cnpj, cpf, endereco, banco, inscricao_estadual, bool(cpf and not cnpj), {}, campos
        )
        logger.success(f"SAP S/4: cliente '{nome}' criado (BP {criado.get('BusinessPartner')}).")
        return criado

    def editar_parceiro(self, parceiro: str, **campos: Any) -> dict[str, Any]:
        """Altera campos do BP (``nome``, ``nome_busca``, ``bloqueado``… ou nomes da SAP)."""
        corpo = _montar(_PARCEIRO, campos)
        if not corpo:
            raise ErroRPA("Nada para atualizar no parceiro.")
        resultado = self.requisitar("PATCH", f"A_BusinessPartner({_chave(parceiro)})", corpo)
        logger.success(f"SAP S/4: BP {parceiro} atualizado ({', '.join(corpo)}).")
        return resultado

    def adicionar_papel(self, parceiro: str, papel: str) -> dict[str, Any]:
        """Acrescenta um papel ao BP (ex.: ``FLVN01`` para virar fornecedor de compras)."""
        return self.requisitar(
            "POST",
            f"A_BusinessPartner({_chave(parceiro)})/to_BusinessPartnerRole",
            {"BusinessPartnerRole": papel},
        )

    def bloquear_fornecedor(
        self, fornecedor: str, lancamentos: bool = True, compras: bool = True
    ) -> dict[str, Any]:
        """Bloqueia (ou desbloqueia, com False) lançamentos e compras do fornecedor."""
        return self.requisitar(
            "PATCH",
            f"A_Supplier({_chave(fornecedor)})",
            {"PostingIsBlocked": lancamentos, "PurchasingIsBlocked": compras},
        )

    def estender_fornecedor_empresa(
        self, fornecedor: str, empresa: str, conta_conciliacao: str | None = None, **campos: Any
    ) -> dict[str, Any]:
        """Cria os dados do fornecedor na empresa (``A_SupplierCompany``)."""
        corpo = {"Supplier": fornecedor, "CompanyCode": empresa, **campos}
        if conta_conciliacao:
            corpo["ReconciliationAccount"] = conta_conciliacao
        return self.requisitar("POST", "A_SupplierCompany", corpo)

    def estender_fornecedor_compras(
        self, fornecedor: str, org_compras: str, moeda: str = "BRL", **campos: Any
    ) -> dict[str, Any]:
        """Cria os dados do fornecedor na organização de compras (``A_SupplierPurchasingOrg``)."""
        corpo = {"Supplier": fornecedor, "PurchasingOrganization": org_compras, "PurchaseOrderCurrency": moeda}
        return self.requisitar("POST", "A_SupplierPurchasingOrg", {**corpo, **campos})

    # ----------------------------------------------- endereço, banco, impostos
    def listar_enderecos(self, parceiro: str) -> list[dict[str, Any]]:
        dados = self.requisitar("GET", f"A_BusinessPartner({_chave(parceiro)})/to_BusinessPartnerAddress")
        return dados.get("results", [])

    def adicionar_endereco(self, parceiro: str, **endereco: Any) -> dict[str, Any]:
        """Novo endereço (``rua``, ``numero``, ``bairro``, ``cidade``, ``uf``, ``cep``, ``email``, ``telefone``)."""
        corpo = {"BusinessPartner": parceiro, **montar_endereco(endereco)}
        criado = self.requisitar("POST", "A_BusinessPartnerAddress", corpo)
        logger.success(f"SAP S/4: endereço {criado.get('AddressID')} incluído no BP {parceiro}.")
        return criado

    def editar_endereco(self, parceiro: str, endereco_id: str, **campos: Any) -> dict[str, Any]:
        """Altera um endereço (só os campos do endereço; e-mail/telefone têm entidades próprias)."""
        corpo = _montar(_ENDERECO, {k: v for k, v in campos.items() if k not in {"email", "telefone", "celular"}})
        if not corpo:
            raise ErroRPA("Nada para atualizar no endereço.")
        chave = f"A_BusinessPartnerAddress(BusinessPartner={_chave(parceiro)},AddressID={_chave(endereco_id)})"
        return self.requisitar("PATCH", chave, corpo)

    def listar_contas_bancarias(self, parceiro: str) -> list[dict[str, Any]]:
        dados = self.requisitar("GET", f"A_BusinessPartner({_chave(parceiro)})/to_BusinessPartnerBank")
        return dados.get("results", [])

    def adicionar_conta_bancaria(self, parceiro: str, **conta: Any) -> dict[str, Any]:
        """Nova conta (``banco`` = chave do banco, ``conta``, ``titular``…); o id vira o próximo livre."""
        if not conta.get("id"):
            usados = {c.get("BankIdentification") for c in self.listar_contas_bancarias(parceiro)}
            proximo = next(f"{i:04d}" for i in range(1, 10000) if f"{i:04d}" not in usados)
            conta["id"] = proximo
        corpo = {"BusinessPartner": parceiro, **montar_banco(conta)}
        criado = self.requisitar("POST", "A_BusinessPartnerBank", corpo)
        logger.success(f"SAP S/4: conta {conta['id']} incluída no BP {parceiro}.")
        return criado

    def editar_conta_bancaria(self, parceiro: str, conta_id: str, **campos: Any) -> dict[str, Any]:
        corpo = _montar(_BANCO, {k: v for k, v in campos.items() if k != "id"})
        if not corpo:
            raise ErroRPA("Nada para atualizar na conta bancária.")
        chave = f"A_BusinessPartnerBank(BusinessPartner={_chave(parceiro)},BankIdentification={_chave(conta_id)})"
        return self.requisitar("PATCH", chave, corpo)

    def remover_conta_bancaria(self, parceiro: str, conta_id: str) -> dict[str, Any]:
        chave = f"A_BusinessPartnerBank(BusinessPartner={_chave(parceiro)},BankIdentification={_chave(conta_id)})"
        return self.requisitar("DELETE", chave)

    def adicionar_imposto(self, parceiro: str, tipo: str, numero: str) -> dict[str, Any]:
        """Número fiscal (``BR1`` CNPJ, ``BR2`` CPF, ``BR3`` IE, ``BR4`` IM)."""
        numero_limpo = _digitos(numero) if tipo in {TIPO_CNPJ, TIPO_CPF} else str(numero)
        return self.requisitar(
            "POST",
            "A_BusinessPartnerTaxNumber",
            {"BusinessPartner": parceiro, "BPTaxType": tipo, "BPTaxNumber": numero_limpo},
        )

    def adicionar_email(self, parceiro: str, endereco_id: str, email: str) -> dict[str, Any]:
        return self.requisitar(
            "POST",
            "A_AddressEmailAddress",
            {"AddressID": endereco_id, "Person": "", "OrdinalNumber": "1", "EmailAddress": email, "IsDefaultEmailAddress": True},
        )


def _mensagem_erro(resposta: requests.Response) -> str:
    """Mensagem do erro OData (``error.message.value`` + detalhes)."""
    try:
        dados = resposta.json()
    except ValueError:
        return (resposta.text or "").strip()[:500]
    erro = dados.get("error") if isinstance(dados, dict) else None
    if not isinstance(erro, dict):
        return str(dados)[:500]
    mensagem = erro.get("message")
    texto = mensagem.get("value") if isinstance(mensagem, dict) else str(mensagem or "")
    detalhes = [
        d.get("message")
        for d in (erro.get("innererror") or {}).get("errordetails") or []
        if isinstance(d, dict) and d.get("message") and d.get("message") != texto
    ]
    return " | ".join([texto, *detalhes])[:500]
