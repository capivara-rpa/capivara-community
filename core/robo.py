"""Orquestrador de robôs.

Centraliza a criação do navegador e a execução dos fluxos com logs bonitos.
Cada "fluxo" é uma função que recebe o parâmetro ``navegador`` e retorna
``True`` (sucesso) ou lança uma exceção.

Exemplo::

    from core.robo import Robo
    from core.logger import configurar_logger

    robo = Robo(nome="meu-primeiro-robo")
    if robo.executar_fluxo("Buscar no Google", buscar_no_google):
        logger.success("Tudo certo!")
    robo.finalizar()
"""

from __future__ import annotations

import inspect
import re
import time
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Any

from loguru import logger

from core.tratador import ErroCriticoRPA

if TYPE_CHECKING:
    from core.rpa.browser import Navegador


class Robo:
    """Gerencia o ciclo de vida do robô (navegador + execução de fluxos)."""

    def __init__(
        self,
        nome: str = "robo",
        navegador: Navegador | None = None,
        headless: bool | None = None,
        criar_navegador: bool = True,
    ) -> None:
        self.nome = nome
        self._headless = headless
        self.navegador = navegador
        # Caminho do print tirado na última falha (o agente envia para a Lagoa).
        self.print_do_erro: Path | None = None
        if navegador is None and criar_navegador:
            from core.rpa.browser import Navegador as NavegadorReal

            self.navegador = NavegadorReal(headless=headless)

    # ------------------------------------------------------------------
    def iniciar(self, url: str | None = None) -> None:
        """Abre o navegador (ou apenas prepara o robô)."""
        logger.info(f"Robô '{self.nome}' iniciando...")
        if self.navegador is None:
            from core.rpa.browser import Navegador as NavegadorReal

            self.navegador = NavegadorReal(headless=self._headless)
        self.navegador.iniciar(url=url)

    def executar_fluxo(
        self,
        nome_fluxo: str,
        funcao: Callable,
        **kwargs: Any,
    ) -> bool:
        """Executa um fluxo (função) tratando erros e registrando logs.

        O ``navegador`` é injetado automaticamente no parâmetro ``navegador``
        da função, caso ela aceite. Argumentos extras (ex.: ``item=...``) só
        são repassados se a função de fluxo os declarar — assim fluxos antigos
        continuam funcionando.

        Retorna ``True`` em caso de sucesso ou ``False`` em caso de falha.
        """
        logger.info("─" * 50)
        logger.info(f"► Iniciando fluxo: {nome_fluxo}")
        logger.info("─" * 50)

        parametros = set(inspect.signature(funcao).parameters)
        extras = {chave: valor for chave, valor in kwargs.items() if chave in parametros}

        self.print_do_erro = None
        try:
            funcionou = funcao(navegador=self.navegador, **extras)
        except ErroCriticoRPA as erro:
            logger.critical(f"Fluxo '{nome_fluxo}' interrompido (erro crítico): {erro}")
            self._capturar_print_erro(nome_fluxo)
            return False
        except Exception as erro:  # noqa: BLE001
            logger.critical(f"Fluxo '{nome_fluxo}' falhou: {erro}")
            self._capturar_print_erro(nome_fluxo)
            return False
        else:
            if funcionou is False:
                logger.error(f"Fluxo '{nome_fluxo}' retornou falha (False).")
                self._capturar_print_erro(nome_fluxo)
                return False
            logger.success(f"✓ Fluxo concluído com sucesso: {nome_fluxo}")
            return True

    def _capturar_print_erro(self, nome_fluxo: str) -> Path | None:
        """Tira um print no momento da falha (nunca levanta erro)."""
        from settings.parametros import PASTA_OUTPUT, PRINT_NO_ERRO, PRINT_TELA_INTEIRA_NO_ERRO

        if not PRINT_NO_ERRO:
            return None
        nome = re.sub(r"[^A-Za-z0-9_-]+", "-", nome_fluxo).strip("-") or "fluxo"
        destino = PASTA_OUTPUT / "erros" / f"{time.strftime('%Y%m%d_%H%M%S')}_{nome}.png"
        try:
            driver = getattr(self.navegador, "_driver", None)
            if driver is not None:
                destino.parent.mkdir(parents=True, exist_ok=True)
                driver.save_screenshot(str(destino))
            elif PRINT_TELA_INTEIRA_NO_ERRO:
                from core.rpa.tela import capturar_tela_inteira

                if capturar_tela_inteira(destino) is None:
                    return None
            else:
                return None
        except Exception as erro:  # noqa: BLE001 - print é bônus, não pode quebrar o robô
            logger.warning(f"Não foi possível tirar o print do erro: {erro}")
            return None
        if destino.is_file():
            self.print_do_erro = destino
            logger.warning(f"Print do erro salvo: {destino}")
            return destino
        return None

    def finalizar(self) -> None:
        """Fecha o navegador e finaliza o robô."""
        logger.info(f"Robô '{self.nome}' finalizando...")
        if self.navegador is not None:
            self.navegador.finalizar()
        logger.success(f"Robô '{self.nome}' finalizado com sucesso.")
