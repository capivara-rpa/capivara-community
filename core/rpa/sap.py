"""Comandos prontos para o SAP Document AI (Document Information Extraction).

Uso rápido::

    from core.rpa.sap import ClienteSAP, sap_extrair_documento

    cliente = ClienteSAP.from_service_key(service_key)
    resultado = cliente.extrair_documento("data/input/nota-fiscal.pdf")

    resultado = sap_extrair_documento(
        "data/input/nota-fiscal.pdf",
        cliente_id="default",
        tipo_documento="invoice",
        campos_cabecalho=["documentNumber", "grossAmount"],
    )
"""

from __future__ import annotations

import json
import mimetypes
import time
from pathlib import Path
from urllib.parse import urlparse
from typing import Any

import requests
from loguru import logger

from core.tratador import ErroRPA, tentar_novamente
from settings.parametros import (
    SAP_DOCAI_API_URL,
    SAP_DOCAI_CLIENTE_ID,
    SAP_DOCAI_CLIENT_ID,
    SAP_DOCAI_CLIENT_SECRET,
    SAP_DOCAI_SERVICE_KEY,
    SAP_DOCAI_TIPO_DOCUMENTO,
    SAP_DOCAI_TOKEN_URL,
)

_PREFIXO_API = "/document-information-extraction/v1"
_STATUS_FINALIZADO = "DONE"
_STATUS_FALHOU = "FAILED"


class ClienteSAP:
    """Cliente de comandos SAP Document AI com token OAuth automático."""

    def __init__(
        self,
        api_url: str | None = None,
        token_url: str | None = None,
        client_id: str | None = None,
        client_secret: str | None = None,
        cliente_id: str | None = None,
        tipo_documento: str | None = None,
        token: str | None = None,
        tempo_timeout: int = 60,
        verificar_ssl: bool = True,
    ) -> None:
        chave = _carregar_chave(SAP_DOCAI_SERVICE_KEY) if SAP_DOCAI_SERVICE_KEY else {}
        uaa = chave.get("uaa") if isinstance(chave.get("uaa"), dict) else {}

        api = api_url or chave.get("api_url") or chave.get("url") or SAP_DOCAI_API_URL
        if not api:
            raise ErroRPA("Informe api_url ou configure SAP_DOCAI_API_URL no .env.")

        self.api_url = str(api).rstrip("/")
        if _PREFIXO_API not in self.api_url:
            self.api_url = f"{self.api_url}{_PREFIXO_API}"
        self.token_url = str(
            token_url
            or chave.get("token_url")
            or uaa.get("url")
            or SAP_DOCAI_TOKEN_URL
            or ""
        ).rstrip("/")
        if self.token_url and urlparse(self.token_url).path in {"", "/"}:
            self.token_url = f"{self.token_url}/oauth/token"
        if self.token_url and "grant_type=" not in self.token_url:
            separador = "&" if "?" in self.token_url else "?"
            self.token_url = f"{self.token_url}{separador}grant_type=client_credentials"
        self.client_id = str(
            client_id or chave.get("clientid") or uaa.get("clientid") or SAP_DOCAI_CLIENT_ID or ""
        )
        self.client_secret = str(
            client_secret
            or chave.get("clientsecret")
            or uaa.get("clientsecret")
            or SAP_DOCAI_CLIENT_SECRET
            or ""
        )
        self.cliente_id = str(cliente_id or SAP_DOCAI_CLIENTE_ID or "default")
        self.tipo_documento = str(tipo_documento or SAP_DOCAI_TIPO_DOCUMENTO or "invoice")
        self.tempo_timeout = tempo_timeout
        self.verificar_ssl = verificar_ssl
        self._token = str(token or "")
        self.sessao = requests.Session()
        self.sessao.headers.update({"Accept": "application/json", "User-Agent": "Capivara/1.0"})

    @classmethod
    def from_service_key(
        cls,
        chave: dict[str, Any] | str,
        cliente_id: str | None = None,
        tipo_documento: str | None = None,
        **kwargs: Any,
    ) -> ClienteSAP:
        """Cria o cliente a partir do service key do SAP BTP."""
        dados = _carregar_chave(chave)
        uaa = dados.get("uaa") if isinstance(dados.get("uaa"), dict) else {}
        return cls(
            api_url=str(dados.get("api_url") or dados.get("url") or ""),
            token_url=str(uaa.get("url") or dados.get("token_url") or ""),
            client_id=str(uaa.get("clientid") or dados.get("clientid") or ""),
            client_secret=str(uaa.get("clientsecret") or dados.get("clientsecret") or ""),
            cliente_id=cliente_id,
            tipo_documento=tipo_documento,
            **kwargs,
        )

    @tentar_novamente(vezes=3, espera=1.0, excecoes=(requests.exceptions.RequestException,))
    def _requisitar(self, metodo: str, caminho: str, **kwargs: Any) -> requests.Response:
        url = f"{self.api_url}/{caminho.lstrip('/')}" if caminho else self.api_url
        kwargs.setdefault("timeout", self.tempo_timeout)
        kwargs.setdefault("verify", self.verificar_ssl)
        inicio = time.perf_counter()
        resposta = self.sessao.request(metodo.upper(), url, **kwargs)
        duracao = time.perf_counter() - inicio
        if resposta.ok:
            logger.success(f"SAP Document AI {metodo.upper()} {url} -> {resposta.status_code} ({duracao:.2f}s)")
        else:
            logger.error(f"SAP Document AI {metodo.upper()} {url} -> {resposta.status_code} ({duracao:.2f}s)")
        return resposta

    def _resposta_json(self, resposta: requests.Response, operacao: str) -> Any:
        if not resposta.ok:
            detalhe = resposta.text[:500]
            raise ErroRPA(f"SAP Document AI falhou em {operacao}: HTTP {resposta.status_code} — {detalhe}")
        if not resposta.content:
            return {}
        try:
            return resposta.json()
        except ValueError as exc:
            raise ErroRPA(f"SAP Document AI devolveu uma resposta inválida em {operacao}.") from exc

    def token(self, forcar: bool = False) -> str:
        """Obtém (ou reutiliza) o token OAuth do SAP Document AI."""
        if self._token and not forcar:
            return self._token
        if not self.token_url or not self.client_id or not self.client_secret:
            raise ErroRPA(
                "Configure token_url, client_id e client_secret (ou use from_service_key)."
            )
        resposta = self.sessao.get(
            self.token_url,
            auth=(self.client_id, self.client_secret),
            timeout=self.tempo_timeout,
            verify=self.verificar_ssl,
        )
        if not resposta.ok:
            raise ErroRPA(f"SAP Document AI negou o token: HTTP {resposta.status_code}")
        try:
            dados = resposta.json()
        except ValueError as exc:
            raise ErroRPA("SAP Document AI devolveu um token inválido.") from exc
        self._token = str(dados.get("access_token") or "")
        if not self._token:
            raise ErroRPA("SAP Document AI não devolveu access_token.")
        logger.success("SAP Document AI: token OAuth obtido.")
        return self._token

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.token()}"}

    def capacidades(self) -> dict[str, Any]:
        """Lista documentos/campos e enriquecimentos suportados."""
        resposta = self._requisitar("GET", "capabilities", headers=self._headers())
        return self._resposta_json(resposta, "capacidades")

    def listar_clientes(self, limite: int = 100) -> list[Any]:
        """Lista os clientes ( tenants lógicos ) do SAP Document AI."""
        resposta = self._requisitar(
            "GET", "clients", params={"limit": limite}, headers=self._headers()
        )
        dados = self._resposta_json(resposta, "listar clientes")
        if isinstance(dados, list):
            return dados
        for chave in ("clients", "items", "results"):
            if isinstance(dados.get(chave), list):
                return dados[chave]
        return list(dados.values())

    def criar_cliente(self, cliente_id: str, nome: str) -> dict[str, Any]:
        """Cria um cliente lógico no SAP Document AI."""
        resposta = self._requisitar(
            "POST",
            "clients",
            json={"clientId": cliente_id, "clientName": nome},
            headers=self._headers(),
        )
        return self._resposta_json(resposta, "criar cliente")

    def remover_cliente(self, cliente_id: str) -> dict[str, Any]:
        """Remove um cliente lógico do SAP Document AI."""
        resposta = self._requisitar(
            "DELETE", "clients", json={"clientId": cliente_id}, headers=self._headers()
        )
        return self._resposta_json(resposta, "remover cliente")

    def _montar_opcoes(
        self,
        cliente_id: str | None,
        tipo_documento: str | None,
        campos_cabecalho: list[str] | None,
        campos_linha: list[str] | None,
        esquema: str | None,
        versao_esquema: str | None,
        enriquecimento: dict[str, Any] | None,
        opcoes: dict[str, Any] | None,
    ) -> dict[str, Any]:
        resultado: dict[str, Any] = json.loads(json.dumps(opcoes or {}))
        resultado.setdefault("clientId", cliente_id or self.cliente_id)
        resultado.setdefault("documentType", tipo_documento or self.tipo_documento)
        extracao = resultado.setdefault("extraction", {})
        if not isinstance(extracao, dict):
            raise ErroRPA("O campo extraction das opções precisa ser um objeto.")
        if campos_cabecalho:
            extracao.setdefault("headerFields", campos_cabecalho)
        if campos_linha:
            extracao.setdefault("lineItemFields", campos_linha)
        if esquema:
            resultado.setdefault("schemaName", esquema)
        if versao_esquema:
            resultado.setdefault("schemaVersion", versao_esquema)
        if enriquecimento:
            resultado.setdefault("enrichment", enriquecimento)
        return resultado

    def enviar_documento(
        self,
        arquivo: str | Path,
        cliente_id: str | None = None,
        tipo_documento: str | None = None,
        campos_cabecalho: list[str] | None = None,
        campos_linha: list[str] | None = None,
        esquema: str | None = None,
        versao_esquema: str | None = None,
        enriquecimento: dict[str, Any] | None = None,
        opcoes: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Envia um PDF/JPEG/PNG e retorna o id do job de extração."""
        caminho = Path(arquivo)
        if not caminho.is_file():
            raise ErroRPA(f"Arquivo não encontrado para o SAP Document AI: {caminho}")
        opcoes_json = self._montar_opcoes(
            cliente_id,
            tipo_documento,
            campos_cabecalho,
            campos_linha,
            esquema,
            versao_esquema,
            enriquecimento,
            opcoes,
        )
        tipo_mime = mimetypes.guess_type(caminho.name)[0] or "application/octet-stream"
        with caminho.open("rb") as aberto:
            resposta = self._requisitar(
                "POST",
                "document/jobs",
                files={"file": (caminho.name, aberto, tipo_mime)},
                data={"options": json.dumps(opcoes_json, ensure_ascii=False)},
                headers=self._headers(),
            )
        return self._resposta_json(resposta, "enviar documento")

    def consultar_job(self, job_id: str, valores_extraidos: bool = True) -> dict[str, Any]:
        """Consulta o status/resultado de um job de extração."""
        resposta = self._requisitar(
            "GET",
            f"document/jobs/{job_id}",
            params={"extractedValues": str(valores_extraidos).lower()},
            headers=self._headers(),
        )
        return self._resposta_json(resposta, "consultar job")

    def extrair_documento(
        self,
        arquivo: str | Path,
        cliente_id: str | None = None,
        tipo_documento: str | None = None,
        campos_cabecalho: list[str] | None = None,
        campos_linha: list[str] | None = None,
        esquema: str | None = None,
        versao_esquema: str | None = None,
        enriquecimento: dict[str, Any] | None = None,
        opcoes: dict[str, Any] | None = None,
        esperar: bool = True,
        tentativas: int = 30,
        intervalo: int = 5,
    ) -> dict[str, Any]:
        """Envia o documento e espera o resultado final (DONE/FAILED)."""
        envio = self.enviar_documento(
            arquivo,
            cliente_id=cliente_id,
            tipo_documento=tipo_documento,
            campos_cabecalho=campos_cabecalho,
            campos_linha=campos_linha,
            esquema=esquema,
            versao_esquema=versao_esquema,
            enriquecimento=enriquecimento,
            opcoes=opcoes,
        )
        job_id = str(envio.get("id") or envio.get("jobId") or "")
        if not job_id:
            raise ErroRPA("SAP Document AI não devolveu o id do job de extração.")
        if not esperar:
            return envio
        for tentativa in range(1, max(1, tentativas) + 1):
            resultado = self.consultar_job(job_id)
            status = str(resultado.get("status") or "").upper()
            if status == _STATUS_FINALIZADO:
                logger.success(f"SAP Document AI: job {job_id} concluído.")
                return resultado
            if status == _STATUS_FALHOU:
                raise ErroRPA(f"SAP Document AI: job {job_id} falhou — {resultado}")
            logger.info(f"SAP Document AI: job {job_id} {status} ({tentativa}/{tentativas}).")
            if tentativa < tentativas:
                time.sleep(max(0, intervalo))
        raise ErroRPA(f"SAP Document AI: job {job_id} não concluiu após {tentativas} consultas.")

    @staticmethod
    def salvar_resultado(dados: Any, destino: str | Path) -> Path:
        """Salva o JSON retornado pelo SAP Document AI."""
        caminho = Path(destino)
        caminho.parent.mkdir(parents=True, exist_ok=True)
        caminho.write_text(
            json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        logger.success(f"Resultado SAP Document AI salvo em {caminho}")
        return caminho


def _carregar_chave(chave: dict[str, Any] | str) -> dict[str, Any]:
    if isinstance(chave, dict):
        return chave
    try:
        dados = json.loads(chave)
    except ValueError as exc:
        raise ErroRPA("SAP_DOCAI_SERVICE_KEY precisa ser um JSON válido.") from exc
    if not isinstance(dados, dict):
        raise ErroRPA("SAP_DOCAI_SERVICE_KEY precisa ser um objeto JSON.")
    return dados


_CONFIG_CHAVES = {
    "api_url",
    "token_url",
    "client_id",
    "client_secret",
    "cliente_id",
    "tipo_documento",
    "token",
    "tempo_timeout",
    "verificar_ssl",
}


def _separar_config(cliente: ClienteSAP | None, kwargs: dict[str, Any]) -> tuple[ClienteSAP, dict[str, Any]]:
    config = {chave: kwargs.pop(chave) for chave in list(kwargs) if chave in _CONFIG_CHAVES}
    return cliente or ClienteSAP(**config), kwargs


def sap_token(cliente: ClienteSAP | None = None, forcar: bool = False, **kwargs: Any) -> str:
    cliente, _ = _separar_config(cliente, kwargs)
    return cliente.token(forcar)


def sap_capacidades(cliente: ClienteSAP | None = None, **kwargs: Any) -> dict[str, Any]:
    cliente, _ = _separar_config(cliente, kwargs)
    return cliente.capacidades()


def sap_listar_clientes(cliente: ClienteSAP | None = None, **kwargs: Any) -> list[Any]:
    cliente, _ = _separar_config(cliente, kwargs)
    return cliente.listar_clientes()


def sap_criar_cliente(cliente_id: str, nome: str, cliente: ClienteSAP | None = None, **kwargs: Any) -> dict[str, Any]:
    cliente, _ = _separar_config(cliente, kwargs)
    return cliente.criar_cliente(cliente_id, nome)


def sap_remover_cliente(cliente_id: str, cliente: ClienteSAP | None = None, **kwargs: Any) -> dict[str, Any]:
    cliente, _ = _separar_config(cliente, kwargs)
    return cliente.remover_cliente(cliente_id)


def sap_enviar_documento(arquivo: str | Path, cliente: ClienteSAP | None = None, **kwargs: Any) -> dict[str, Any]:
    cliente, opcoes = _separar_config(cliente, kwargs)
    return cliente.enviar_documento(arquivo, **opcoes)


def sap_consultar_job(
    job_id: str,
    cliente: ClienteSAP | None = None,
    valores_extraidos: bool = True,
    **kwargs: Any,
) -> dict[str, Any]:
    cliente, _ = _separar_config(cliente, kwargs)
    return cliente.consultar_job(job_id, valores_extraidos)


def sap_extrair_documento(arquivo: str | Path, cliente: ClienteSAP | None = None, **kwargs: Any) -> dict[str, Any]:
    cliente, opcoes = _separar_config(cliente, kwargs)
    return cliente.extrair_documento(arquivo, **opcoes)


def sap_salvar_resultado(dados: Any, destino: str | Path) -> Path:
    return ClienteSAP.salvar_resultado(dados, destino)
