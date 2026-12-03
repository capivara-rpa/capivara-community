"""Comandos prontos para o Oracle Fusion Cloud ERP (REST ``fscmRestApi``).

Cobre o cadastro de fornecedores (Procurement → Suppliers) e as contas
bancárias de fornecedor (Financials → External Bank Accounts / Instrument
Assignments).

Uso rápido::

    from core.rpa.oracle import ClienteOracle

    oracle = ClienteOracle()  # ORACLE_URL, ORACLE_USUARIO, ORACLE_SENHA no .env
    fornecedor = oracle.criar_fornecedor("ACME Ltda", cnpj="12345678000190")
    endereco = oracle.criar_endereco(
        fornecedor["SupplierId"], "MATRIZ", logradouro="Av. Paulista, 1000",
        cidade="São Paulo", estado="SP", cep="01310-100", email="fiscal@acme.com",
    )
    site = oracle.criar_site(
        fornecedor["SupplierId"], "MATRIZ-SP", unidade_negocio="BU Brasil",
        endereco_id=endereco["SupplierAddressId"],
    )
    oracle.atribuir_site(fornecedor["SupplierId"], site["SupplierSiteId"], "BU Brasil")

Os parâmetros em português são convertidos para os campos da Oracle; qualquer
campo extra pode ir direto com o nome da Oracle (``PaymentTermsId=...``).

Referência: Oracle Fusion Cloud Procurement — REST API (``/suppliers``) e
Financials — REST API (``/externalBankAccounts``, ``/instrumentAssignments``,
``/paymentsExternalPayees``). Os nomes de campos e as obrigatoriedades podem
variar por release: confira na documentação da versão do seu ambiente.
"""

from __future__ import annotations

import time
from datetime import date
from typing import Any
from urllib.parse import quote

import requests
from loguru import logger

from core.tratador import ErroRPA, tentar_novamente
from settings.parametros import (
    ORACLE_SENHA,
    ORACLE_TOKEN,
    ORACLE_URL,
    ORACLE_USUARIO,
    ORACLE_VERSAO_API,
)

VERSAO_PADRAO = "11.13.18.05"
TIPO_ITEM = "application/vnd.oracle.adf.resourceitem+json"

# Parâmetro em português → campo da Oracle.
_CAMPOS_FORNECEDOR = {
    "nome": "Supplier",
    "numero": "SupplierNumber",
    "tipo": "SupplierTypeCode",
    "tipo_organizacao": "TaxOrganizationTypeCode",
    "cnpj": "TaxpayerId",
    "pais_fiscal": "TaxpayerCountryCode",
    "inscricao": "TaxRegistrationNumber",
    "nome_alternativo": "AlternateName",
    "fornecedor_pai_id": "ParentSupplierId",
    "moeda": "PreferredFunctionalCurrencyCode",
    "eventual": "OneTimeSupplierFlag",
    "data_inativacao": "InactiveDate",
}
_CAMPOS_ENDERECO = {
    "nome": "AddressName",
    "pais": "CountryCode",
    "logradouro": "AddressLine1",
    "complemento": "AddressLine2",
    "bairro": "AddressLine3",
    "linha4": "AddressLine4",
    "cidade": "City",
    "estado": "State",
    "municipio": "County",
    "cep": "PostalCode",
    "email": "Email",
    "ddi": "PhoneCountryCode",
    "ddd": "PhoneAreaCode",
    "telefone": "PhoneNumber",
    "ramal": "PhoneExtension",
    "pedido": "AddressPurposeOrderingFlag",
    "pagamento": "AddressPurposeRemitToFlag",
    "cotacao": "AddressPurposeRFQOrBiddingFlag",
    "data_inativacao": "InactiveDate",
}
_CAMPOS_SITE = {
    "nome": "SupplierSite",
    "unidade_negocio": "ProcurementBU",
    "unidade_negocio_id": "ProcurementBUId",
    "endereco": "SupplierAddressName",
    "endereco_id": "SupplierAddressId",
    "compra": "SitePurposePurchasingFlag",
    "pagamento": "SitePurposePayFlag",
    "somente_cotacao": "SitePurposeSourcingOnlyFlag",
    "cartao_compras": "SitePurposeProcurementCardFlag",
    "condicao_pagamento": "PaymentTerms",
    "condicao_pagamento_id": "PaymentTermsId",
    "grupo_pagamento": "PayGroupCode",
    "moeda_pagamento": "PaymentCurrencyCode",
    "moeda_fatura": "InvoiceCurrencyCode",
    "bloquear_faturas": "HoldAllInvoicesFlag",
    "data_inativacao": "InactiveDate",
}
_CAMPOS_ATRIBUICAO = {
    "unidade_negocio": "ClientBU",
    "unidade_negocio_id": "ClientBUId",
    "unidade_cobranca": "BillToBU",
    "unidade_cobranca_id": "BillToBUId",
    "local_cobranca": "BillToLocationCode",
    "local_entrega": "ShipToLocationCode",
    "data_inativacao": "InactiveDate",
}
_CAMPOS_CONTATO = {
    "nome": "FirstName",
    "nome_meio": "MiddleName",
    "sobrenome": "LastName",
    "cargo": "JobTitle",
    "email": "Email",
    "ddi": "PhoneCountryCode",
    "ddd": "PhoneAreaCode",
    "telefone": "PhoneNumber",
    "ramal": "PhoneExtension",
    "celular_ddi": "MobileCountryCode",
    "celular_ddd": "MobileAreaCode",
    "celular": "MobileNumber",
    "administrativo": "AdministrativeContactFlag",
    "data_inativacao": "InactiveDate",
}
_CAMPOS_CONTA = {
    "numero_conta": "BankAccountNumber",
    "nome_conta": "BankAccountName",
    "pais": "CountryCode",
    "moeda": "CurrencyCode",
    "banco": "BankName",
    "banco_numero": "BankNumber",
    "banco_id": "BankIdentifier",
    "agencia": "BankBranchName",
    "agencia_numero": "BankBranchNumber",
    "agencia_id": "BankBranchIdentifier",
    "digito": "CheckDigits",
    "tipo_conta": "AccountType",
    "iban": "IBAN",
    "bic": "BIC",
    "inicio": "StartDate",
    "fim": "EndDate",
    "descricao": "Description",
}


def _montar(mapa: dict[str, str], valores: dict[str, Any]) -> dict[str, Any]:
    """Converte parâmetros em português para campos Oracle, ignorando ``None``."""
    corpo: dict[str, Any] = {}
    for chave, valor in valores.items():
        if valor is None:
            continue
        corpo[mapa.get(chave, chave)] = valor
    return corpo


def _texto_q(valor: Any) -> str:
    return str(valor).replace("'", "''")


def _id(valor: Any, nome: str) -> str:
    texto = str(valor if valor is not None else "").strip()
    if not texto:
        raise ErroRPA(f"Informe {nome}.")
    return quote(texto, safe="")


def _hoje() -> str:
    return date.today().isoformat()


class ClienteOracle:
    """Cliente REST do Oracle Fusion Cloud (Basic ou Bearer)."""

    def __init__(
        self,
        url: str | None = None,
        usuario: str | None = None,
        senha: str | None = None,
        token: str | None = None,
        versao: str | None = None,
        versao_framework: str | None = None,
        tempo_timeout: int = 60,
        verificar_ssl: bool = True,
    ) -> None:
        base = str(url or ORACLE_URL or "").rstrip("/")
        if not base:
            raise ErroRPA("Informe url ou configure ORACLE_URL no .env (ex.: https://xxxx.fa.ocs.oraclecloud.com).")
        if "/fscmRestApi" in base:
            base = base.split("/fscmRestApi", 1)[0]
        self.url = base
        self.versao = str(versao or ORACLE_VERSAO_API or VERSAO_PADRAO)
        self.api_url = f"{self.url}/fscmRestApi/resources/{self.versao}"
        self.tempo_timeout = tempo_timeout
        self.verificar_ssl = verificar_ssl
        self.sessao = requests.Session()
        self.sessao.headers.update({"Accept": "application/json", "User-Agent": "Capivara/1.0"})
        if versao_framework:
            self.sessao.headers["REST-Framework-Version"] = str(versao_framework)

        token = token or ORACLE_TOKEN
        usuario = usuario or ORACLE_USUARIO
        senha = senha or ORACLE_SENHA
        if token:
            self.sessao.headers["Authorization"] = f"Bearer {token}"
        elif usuario and senha:
            self.sessao.auth = (usuario, senha)
        else:
            raise ErroRPA("Informe usuario/senha ou token (ORACLE_USUARIO/ORACLE_SENHA ou ORACLE_TOKEN).")

    # ------------------------------------------------------------------ base
    @tentar_novamente(vezes=3, espera=1.0, excecoes=(requests.exceptions.ConnectionError, requests.exceptions.Timeout))
    def _enviar(self, metodo: str, url: str, **kwargs: Any) -> requests.Response:
        kwargs.setdefault("timeout", self.tempo_timeout)
        kwargs.setdefault("verify", self.verificar_ssl)
        inicio = time.perf_counter()
        resposta = self.sessao.request(metodo, url, **kwargs)
        duracao = time.perf_counter() - inicio
        caminho = url.removeprefix(self.api_url)
        if resposta.ok:
            logger.success(f"Oracle {metodo} {caminho} -> {resposta.status_code} ({duracao:.2f}s)")
        else:
            logger.error(f"Oracle {metodo} {caminho} -> {resposta.status_code} ({duracao:.2f}s)")
        return resposta

    def requisitar(
        self,
        metodo: str,
        caminho: str,
        dados: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
        upsert: bool = False,
    ) -> dict[str, Any]:
        """Chama qualquer recurso de ``fscmRestApi`` (caminho relativo à versão)."""
        metodo = metodo.upper()
        url = caminho if caminho.startswith("http") else f"{self.api_url}/{caminho.lstrip('/')}"
        headers: dict[str, str] = {}
        if dados is not None:
            headers["Content-Type"] = TIPO_ITEM
        if upsert:
            headers["Upsert-Mode"] = "true"
        resposta = self._enviar(metodo, url, json=dados, params=params, headers=headers)
        if not resposta.ok:
            raise ErroRPA(
                f"Oracle recusou {metodo} {caminho}: HTTP {resposta.status_code} — {_mensagem_erro(resposta)}"
            )
        if not resposta.content:
            return {}
        try:
            corpo = resposta.json()
        except ValueError as exc:
            raise ErroRPA(f"Oracle devolveu uma resposta que não é JSON em {caminho}.") from exc
        return corpo if isinstance(corpo, dict) else {"items": corpo}

    def listar(
        self,
        caminho: str,
        filtro: str | None = None,
        limite: int = 25,
        deslocamento: int = 0,
        campos: str | None = None,
        expandir: str | None = None,
        todos: bool = False,
    ) -> list[dict[str, Any]]:
        """Lista itens de um recurso (``q``, ``fields``, ``expand``; ``todos`` pagina)."""
        params: dict[str, Any] = {"onlyData": "true", "limit": limite, "offset": deslocamento}
        if filtro:
            params["q"] = filtro
        if campos:
            params["fields"] = campos
        if expandir:
            params["expand"] = expandir
        itens: list[dict[str, Any]] = []
        while True:
            pagina = self.requisitar("GET", caminho, params=dict(params))
            itens.extend(pagina.get("items") or [])
            if not (todos and pagina.get("hasMore")):
                break
            params["offset"] = int(params["offset"]) + int(pagina.get("count") or limite)
        logger.info(f"Oracle: {len(itens)} item(ns) em {caminho}.")
        return itens

    # ----------------------------------------------------------- fornecedor
    def listar_fornecedores(
        self,
        nome: str | None = None,
        numero: str | None = None,
        cnpj: str | None = None,
        filtro: str | None = None,
        limite: int = 25,
        todos: bool = False,
    ) -> list[dict[str, Any]]:
        """Lista fornecedores. ``nome`` aceita curinga (``ACME%``)."""
        condicoes = [filtro] if filtro else []
        if nome:
            operador = " LIKE " if "%" in nome else "="
            condicoes.append(f"Supplier{operador}'{_texto_q(nome)}'")
        if numero:
            condicoes.append(f"SupplierNumber='{_texto_q(numero)}'")
        if cnpj:
            condicoes.append(f"TaxpayerId='{_texto_q(cnpj)}'")
        return self.listar("suppliers", ";".join(condicoes) or None, limite=limite, todos=todos)

    def buscar_fornecedor(
        self, nome: str | None = None, numero: str | None = None, cnpj: str | None = None
    ) -> dict[str, Any] | None:
        """Primeiro fornecedor que bate com nome/número/CNPJ, ou ``None``."""
        if not (nome or numero or cnpj):
            raise ErroRPA("Informe nome, numero ou cnpj para buscar o fornecedor.")
        itens = self.listar_fornecedores(nome=nome, numero=numero, cnpj=cnpj, limite=1)
        return itens[0] if itens else None

    def obter_fornecedor(self, fornecedor_id: Any, expandir: str | None = None) -> dict[str, Any]:
        """Dados do fornecedor (``expandir="addresses,sites,contacts"`` traz os filhos)."""
        params = {"onlyData": "true", **({"expand": expandir} if expandir else {})}
        return self.requisitar("GET", f"suppliers/{_id(fornecedor_id, 'o fornecedor_id')}", params=params)

    def criar_fornecedor(
        self,
        nome: str,
        numero: str | None = None,
        tipo: str | None = None,
        cnpj: str | None = None,
        pais_fiscal: str | None = None,
        tipo_organizacao: str | None = None,
        **campos: Any,
    ) -> dict[str, Any]:
        """Cria um fornecedor. Devolve o registro com ``SupplierId`` e ``SupplierPartyId``."""
        corpo = _montar(
            _CAMPOS_FORNECEDOR,
            {
                "nome": nome,
                "numero": numero,
                "tipo": tipo,
                "cnpj": cnpj,
                "pais_fiscal": pais_fiscal or ("BR" if cnpj else None),
                "tipo_organizacao": tipo_organizacao,
                **campos,
            },
        )
        criado = self.requisitar("POST", "suppliers", corpo)
        logger.success(f"Oracle: fornecedor '{nome}' criado (SupplierId {criado.get('SupplierId')}).")
        return criado

    def editar_fornecedor(self, fornecedor_id: Any, **campos: Any) -> dict[str, Any]:
        """Atualiza campos do fornecedor (PATCH)."""
        corpo = _montar(_CAMPOS_FORNECEDOR, campos)
        if not corpo:
            raise ErroRPA("Nada para atualizar no fornecedor.")
        editado = self.requisitar("PATCH", f"suppliers/{_id(fornecedor_id, 'o fornecedor_id')}", corpo)
        logger.success(f"Oracle: fornecedor {fornecedor_id} atualizado ({', '.join(corpo)}).")
        return editado

    def inativar_fornecedor(self, fornecedor_id: Any, data: str | None = None) -> dict[str, Any]:
        """Inativa o fornecedor a partir de ``data`` (padrão: hoje)."""
        return self.editar_fornecedor(fornecedor_id, data_inativacao=data or _hoje())

    # ------------------------------------------------------------- endereço
    def listar_enderecos(self, fornecedor_id: Any) -> list[dict[str, Any]]:
        return self.listar(f"suppliers/{_id(fornecedor_id, 'o fornecedor_id')}/child/addresses", limite=500)

    def criar_endereco(
        self,
        fornecedor_id: Any,
        nome: str,
        pais: str = "BR",
        logradouro: str | None = None,
        cidade: str | None = None,
        estado: str | None = None,
        cep: str | None = None,
        email: str | None = None,
        pedido: bool = True,
        pagamento: bool = True,
        cotacao: bool = False,
        **campos: Any,
    ) -> dict[str, Any]:
        """Cadastra um endereço do fornecedor. Devolve ``SupplierAddressId``."""
        corpo = _montar(
            _CAMPOS_ENDERECO,
            {
                "nome": nome,
                "pais": pais,
                "logradouro": logradouro,
                "cidade": cidade,
                "estado": estado,
                "cep": cep,
                "email": email,
                "pedido": pedido,
                "pagamento": pagamento,
                "cotacao": cotacao,
                **campos,
            },
        )
        criado = self.requisitar("POST", f"suppliers/{_id(fornecedor_id, 'o fornecedor_id')}/child/addresses", corpo)
        logger.success(f"Oracle: endereço '{nome}' cadastrado (SupplierAddressId {criado.get('SupplierAddressId')}).")
        return criado

    def editar_endereco(self, fornecedor_id: Any, endereco_id: Any, **campos: Any) -> dict[str, Any]:
        corpo = _montar(_CAMPOS_ENDERECO, campos)
        if not corpo:
            raise ErroRPA("Nada para atualizar no endereço.")
        caminho = (
            f"suppliers/{_id(fornecedor_id, 'o fornecedor_id')}/child/addresses/"
            f"{_id(endereco_id, 'o endereco_id')}"
        )
        editado = self.requisitar("PATCH", caminho, corpo)
        logger.success(f"Oracle: endereço {endereco_id} atualizado ({', '.join(corpo)}).")
        return editado

    # ----------------------------------------------------------------- site
    def listar_sites(self, fornecedor_id: Any) -> list[dict[str, Any]]:
        return self.listar(f"suppliers/{_id(fornecedor_id, 'o fornecedor_id')}/child/sites", limite=500)

    def criar_site(
        self,
        fornecedor_id: Any,
        nome: str,
        unidade_negocio: str | None = None,
        unidade_negocio_id: Any = None,
        endereco_id: Any = None,
        endereco: str | None = None,
        compra: bool = True,
        pagamento: bool = True,
        **campos: Any,
    ) -> dict[str, Any]:
        """Cria o site (local) do fornecedor numa BU de compras. Devolve ``SupplierSiteId``."""
        if not (unidade_negocio or unidade_negocio_id):
            raise ErroRPA("Informe unidade_negocio (nome da BU de compras) ou unidade_negocio_id.")
        corpo = _montar(
            _CAMPOS_SITE,
            {
                "nome": nome,
                "unidade_negocio": unidade_negocio,
                "unidade_negocio_id": unidade_negocio_id,
                "endereco_id": endereco_id,
                "endereco": endereco,
                "compra": compra,
                "pagamento": pagamento,
                **campos,
            },
        )
        criado = self.requisitar("POST", f"suppliers/{_id(fornecedor_id, 'o fornecedor_id')}/child/sites", corpo)
        logger.success(f"Oracle: site '{nome}' criado (SupplierSiteId {criado.get('SupplierSiteId')}).")
        return criado

    def editar_site(self, fornecedor_id: Any, site_id: Any, **campos: Any) -> dict[str, Any]:
        corpo = _montar(_CAMPOS_SITE, campos)
        if not corpo:
            raise ErroRPA("Nada para atualizar no site.")
        caminho = f"suppliers/{_id(fornecedor_id, 'o fornecedor_id')}/child/sites/{_id(site_id, 'o site_id')}"
        editado = self.requisitar("PATCH", caminho, corpo)
        logger.success(f"Oracle: site {site_id} atualizado ({', '.join(corpo)}).")
        return editado

    def atribuir_site(
        self,
        fornecedor_id: Any,
        site_id: Any,
        unidade_negocio: str | None = None,
        unidade_negocio_id: Any = None,
        **campos: Any,
    ) -> dict[str, Any]:
        """Atribui o site a uma BU cliente (quem pode comprar/faturar). Devolve ``AssignmentId``."""
        if not (unidade_negocio or unidade_negocio_id):
            raise ErroRPA("Informe unidade_negocio (BU cliente) ou unidade_negocio_id.")
        corpo = _montar(
            _CAMPOS_ATRIBUICAO,
            {"unidade_negocio": unidade_negocio, "unidade_negocio_id": unidade_negocio_id, **campos},
        )
        caminho = (
            f"suppliers/{_id(fornecedor_id, 'o fornecedor_id')}/child/sites/"
            f"{_id(site_id, 'o site_id')}/child/assignments"
        )
        criado = self.requisitar("POST", caminho, corpo)
        logger.success(f"Oracle: site {site_id} atribuído (AssignmentId {criado.get('AssignmentId')}).")
        return criado

    # -------------------------------------------------------------- contato
    def listar_contatos(self, fornecedor_id: Any) -> list[dict[str, Any]]:
        return self.listar(f"suppliers/{_id(fornecedor_id, 'o fornecedor_id')}/child/contacts", limite=500)

    def criar_contato(
        self,
        fornecedor_id: Any,
        nome: str,
        sobrenome: str,
        email: str,
        telefone: str | None = None,
        cargo: str | None = None,
        administrativo: bool = False,
        **campos: Any,
    ) -> dict[str, Any]:
        """Cadastra um contato do fornecedor. Devolve ``SupplierContactId``."""
        corpo = _montar(
            _CAMPOS_CONTATO,
            {
                "nome": nome,
                "sobrenome": sobrenome,
                "email": email,
                "telefone": telefone,
                "cargo": cargo,
                "administrativo": administrativo,
                **campos,
            },
        )
        criado = self.requisitar("POST", f"suppliers/{_id(fornecedor_id, 'o fornecedor_id')}/child/contacts", corpo)
        logger.success(f"Oracle: contato '{nome} {sobrenome}' cadastrado (SupplierContactId {criado.get('SupplierContactId')}).")
        return criado

    def editar_contato(self, fornecedor_id: Any, contato_id: Any, **campos: Any) -> dict[str, Any]:
        corpo = _montar(_CAMPOS_CONTATO, campos)
        if not corpo:
            raise ErroRPA("Nada para atualizar no contato.")
        caminho = (
            f"suppliers/{_id(fornecedor_id, 'o fornecedor_id')}/child/contacts/"
            f"{_id(contato_id, 'o contato_id')}"
        )
        editado = self.requisitar("PATCH", caminho, corpo)
        logger.success(f"Oracle: contato {contato_id} atualizado ({', '.join(corpo)}).")
        return editado

    # ------------------------------------------------------- conta bancária
    def listar_contas_bancarias(self, party_id: Any = None, filtro: str | None = None) -> list[dict[str, Any]]:
        """Contas bancárias externas (filtra pelo dono quando ``party_id`` é informado)."""
        condicoes = [filtro] if filtro else []
        if party_id is not None:
            condicoes.append(f"PartyId={int(party_id)}")
        return self.listar("externalBankAccounts", ";".join(condicoes) or None, limite=100)

    def criar_conta_bancaria(
        self,
        party_id: Any,
        numero_conta: str,
        pais: str = "BR",
        moeda: str | None = "BRL",
        banco_id: Any = None,
        agencia_id: Any = None,
        banco: str | None = None,
        agencia: str | None = None,
        digito: str | None = None,
        tipo_conta: str | None = None,
        **campos: Any,
    ) -> dict[str, Any]:
        """Cria a conta bancária externa tendo o fornecedor (``SupplierPartyId``) como dono.

        Devolve o registro com ``BankAccountId``. Depois, use
        :meth:`vincular_conta_fornecedor` para que ela apareça no fornecedor.
        """
        corpo = _montar(
            _CAMPOS_CONTA,
            {
                "numero_conta": numero_conta,
                "pais": pais,
                "moeda": moeda,
                "banco_id": banco_id,
                "agencia_id": agencia_id,
                "banco": banco,
                "agencia": agencia,
                "digito": digito,
                "tipo_conta": tipo_conta,
                **campos,
            },
        )
        corpo.setdefault(
            "accountOwners",
            [{"AccountOwnerPartyIdentifier": int(party_id), "PrimaryOwnerIndicator": "Y"}],
        )
        criado = self.requisitar("POST", "externalBankAccounts", corpo)
        final = str(numero_conta)[-4:]
        logger.success(f"Oracle: conta bancária final {final} criada (BankAccountId {criado.get('BankAccountId')}).")
        return criado

    def editar_conta_bancaria(self, conta_id: Any, **campos: Any) -> dict[str, Any]:
        corpo = _montar(_CAMPOS_CONTA, campos)
        if not corpo:
            raise ErroRPA("Nada para atualizar na conta bancária.")
        editado = self.requisitar("PATCH", f"externalBankAccounts/{_id(conta_id, 'o conta_id')}", corpo)
        logger.success(f"Oracle: conta bancária {conta_id} atualizada ({', '.join(corpo)}).")
        return editado

    def buscar_beneficiario(self, party_id: Any, site_id: Any = None) -> dict[str, Any] | None:
        """Beneficiário de pagamento (external payee) do fornecedor ou do site."""
        filtro = f"PayeePartyIdentifier={int(party_id)}"
        if site_id is not None:
            filtro += f";SupplierSiteIdentifier={int(site_id)}"
        itens = self.listar("paymentsExternalPayees", filtro, limite=50)
        if site_id is None:
            sem_site = [i for i in itens if not i.get("SupplierSiteIdentifier")]
            itens = sem_site or itens
        return itens[0] if itens else None

    def atribuir_conta(
        self,
        beneficiario_id: Any,
        conta_id: Any,
        inicio: str | None = None,
        principal: bool = True,
    ) -> dict[str, Any]:
        """Atribui a conta ao beneficiário (``PaymentPartyId``). Devolve ``PaymentInstrumentAssignmentId``."""
        corpo: dict[str, Any] = {
            "PaymentPartyId": int(beneficiario_id),
            "PaymentInstrumentId": int(conta_id),
            "PaymentInstrumentType": "BANKACCOUNT",
            "PaymentFlow": "DISBURSEMENTS",
            "Intent": "Supplier",
        }
        if inicio:
            corpo["StartDate"] = inicio
        if principal:
            corpo["PrimaryIndicator"] = "Y"
        criado = self.requisitar("POST", "instrumentAssignments", corpo)
        logger.success(
            f"Oracle: conta {conta_id} atribuída (PaymentInstrumentAssignmentId "
            f"{criado.get('PaymentInstrumentAssignmentId')})."
        )
        return criado

    def vincular_conta_fornecedor(
        self, party_id: Any, conta_id: Any, site_id: Any = None, **kwargs: Any
    ) -> dict[str, Any]:
        """Acha o beneficiário do fornecedor (ou do site) e atribui a conta a ele."""
        beneficiario = self.buscar_beneficiario(party_id, site_id)
        if not beneficiario:
            raise ErroRPA(
                f"Nenhum beneficiário de pagamento encontrado para o party {party_id}"
                + (f" / site {site_id}" if site_id is not None else "")
                + ". Confira se o fornecedor (e o site de pagamento) já existem."
            )
        beneficiario_id = beneficiario.get("PayeeId") or beneficiario.get("PaymentPartyId")
        return self.atribuir_conta(beneficiario_id, conta_id, **kwargs)

    # ------------------------------------------------------------- completo
    def cadastrar_fornecedor_completo(
        self,
        fornecedor: dict[str, Any],
        endereco: dict[str, Any] | None = None,
        site: dict[str, Any] | None = None,
        atribuicao: dict[str, Any] | None = None,
        contato: dict[str, Any] | None = None,
        conta: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Fornecedor → endereço → site → atribuição → contato → conta, na ordem certa.

        Cada bloco é um dict com os parâmetros do método correspondente. O site
        usa o endereço recém-criado e a atribuição usa a BU do site quando não
        informadas. Para ao primeiro erro (``ErroRPA``) e devolve o que já criou
        em ``erro``/``criado`` para conferência.
        """
        resultado: dict[str, Any] = {}
        try:
            criado = self.criar_fornecedor(**fornecedor)
            resultado["fornecedor"] = criado
            fornecedor_id = criado.get("SupplierId")
            party_id = criado.get("SupplierPartyId")
            if endereco:
                resultado["endereco"] = self.criar_endereco(fornecedor_id, **endereco)
            if site:
                dados_site = dict(site)
                if "endereco_id" not in dados_site and "endereco" not in dados_site and "endereco" in resultado:
                    dados_site["endereco_id"] = resultado["endereco"].get("SupplierAddressId")
                resultado["site"] = self.criar_site(fornecedor_id, **dados_site)
                if atribuicao is not None:
                    dados_atr = dict(atribuicao)
                    if not (dados_atr.get("unidade_negocio") or dados_atr.get("unidade_negocio_id")):
                        dados_atr["unidade_negocio"] = site.get("unidade_negocio")
                        dados_atr["unidade_negocio_id"] = site.get("unidade_negocio_id")
                    resultado["atribuicao"] = self.atribuir_site(
                        fornecedor_id, resultado["site"].get("SupplierSiteId"), **dados_atr
                    )
            if contato:
                resultado["contato"] = self.criar_contato(fornecedor_id, **contato)
            if conta:
                dados_conta = dict(conta)
                vincular = dados_conta.pop("vincular", True)
                resultado["conta"] = self.criar_conta_bancaria(party_id, **dados_conta)
                if vincular:
                    resultado["vinculo"] = self.vincular_conta_fornecedor(
                        party_id, resultado["conta"].get("BankAccountId")
                    )
        except ErroRPA as erro:
            logger.error(f"Oracle: cadastro completo parou em {len(resultado)} etapa(s): {erro}")
            raise ErroRPA(f"{erro} (já criado: {', '.join(resultado) or 'nada'})") from erro
        logger.success(f"Oracle: cadastro completo concluído ({', '.join(resultado)}).")
        return resultado


def _mensagem_erro(resposta: requests.Response) -> str:
    """Extrai a mensagem útil do erro da Oracle (JSON ``o:errorDetails`` ou texto)."""
    try:
        dados = resposta.json()
    except ValueError:
        return (resposta.text or "").strip()[:500]
    if isinstance(dados, dict):
        detalhes = dados.get("o:errorDetails") or []
        textos = [str(d.get("detail") or d.get("title") or "") for d in detalhes if isinstance(d, dict)]
        textos = [t for t in textos if t]
        if textos:
            return " | ".join(textos)[:500]
        return str(dados.get("detail") or dados.get("title") or dados)[:500]
    return str(dados)[:500]


# ---------------------------------------------------------------------------
# Atalhos de função (criam o cliente pelo .env ou usam ``cliente=``)
# ---------------------------------------------------------------------------
_CONFIG_CHAVES = {"url", "usuario", "senha", "token", "versao", "versao_framework", "tempo_timeout", "verificar_ssl"}


def _cliente(cliente: ClienteOracle | None, kwargs: dict[str, Any]) -> ClienteOracle:
    config = {chave: kwargs.pop(chave) for chave in list(kwargs) if chave in _CONFIG_CHAVES}
    return cliente or ClienteOracle(**config)


def oracle_buscar_fornecedor(cliente: ClienteOracle | None = None, **kwargs: Any) -> dict[str, Any] | None:
    oracle = _cliente(cliente, kwargs)
    return oracle.buscar_fornecedor(**kwargs)


def oracle_criar_fornecedor(nome: str, cliente: ClienteOracle | None = None, **kwargs: Any) -> dict[str, Any]:
    oracle = _cliente(cliente, kwargs)
    return oracle.criar_fornecedor(nome, **kwargs)


def oracle_editar_fornecedor(fornecedor_id: Any, cliente: ClienteOracle | None = None, **kwargs: Any) -> dict[str, Any]:
    oracle = _cliente(cliente, kwargs)
    return oracle.editar_fornecedor(fornecedor_id, **kwargs)


def oracle_criar_endereco(fornecedor_id: Any, nome: str, cliente: ClienteOracle | None = None, **kwargs: Any) -> dict[str, Any]:
    oracle = _cliente(cliente, kwargs)
    return oracle.criar_endereco(fornecedor_id, nome, **kwargs)


def oracle_criar_site(fornecedor_id: Any, nome: str, cliente: ClienteOracle | None = None, **kwargs: Any) -> dict[str, Any]:
    oracle = _cliente(cliente, kwargs)
    return oracle.criar_site(fornecedor_id, nome, **kwargs)


def oracle_criar_contato(
    fornecedor_id: Any, nome: str, sobrenome: str, email: str, cliente: ClienteOracle | None = None, **kwargs: Any
) -> dict[str, Any]:
    oracle = _cliente(cliente, kwargs)
    return oracle.criar_contato(fornecedor_id, nome, sobrenome, email, **kwargs)


def oracle_criar_conta_bancaria(
    party_id: Any, numero_conta: str, cliente: ClienteOracle | None = None, **kwargs: Any
) -> dict[str, Any]:
    oracle = _cliente(cliente, kwargs)
    return oracle.criar_conta_bancaria(party_id, numero_conta, **kwargs)


def oracle_cadastrar_fornecedor_completo(
    fornecedor: dict[str, Any], cliente: ClienteOracle | None = None, **kwargs: Any
) -> dict[str, Any]:
    oracle = _cliente(cliente, kwargs)
    return oracle.cadastrar_fornecedor_completo(fornecedor, **kwargs)
