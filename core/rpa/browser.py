"""Motor de automação web (Selenium) com "cara" de ferramenta low-code.

Todas as ações registram logs coloridos automaticamente, para que o
desenvolvedor saiba exatamente o que o robô está fazendo a cada momento.

Exemplo de uso::

    navegador = Navegador()
    navegador.iniciar()
    navegador.abrir_url("https://exemplo.com.br")
    navegador.escrever_texto("#usuario", "fulano")
    navegador.clicar_elemento("//button[@type='submit']")
    navegador.capturar_tela("tela_apos_login")
    navegador.finalizar()
"""

from __future__ import annotations

import json
from contextlib import contextmanager
import time
from pathlib import Path
from typing import Any

from loguru import logger
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait

from core.tratador import ErroCriticoRPA, ErroRPA
from settings.parametros import HEADLESS, PASTA_OUTPUT, TEMPO_ESPERA_PADRAO, TEMPO_TIMEOUT


class Navegador:
    """Abstração sobre o Selenium com ações descritivas em português."""

    def __init__(
        self,
        headless: bool | None = None,
        download_dir: str | Path | None = None,
        tempo_espera: int | None = None,
        tempo_timeout: int | None = None,
    ) -> None:
        self.headless = HEADLESS if headless is None else headless
        self.download_dir = Path(download_dir or PASTA_OUTPUT)
        self.tempo_espera = tempo_espera or TEMPO_ESPERA_PADRAO
        self.tempo_timeout = tempo_timeout or TEMPO_TIMEOUT
        self._driver: webdriver.Chrome | None = None

    # ------------------------------------------------------------------
    # Inicialização
    # ------------------------------------------------------------------
    def iniciar(self, url: str | None = None) -> None:
        """Abre o navegador Chrome e, opcionalmente, uma URL.

        Se ``HEADLESS`` for True (ambiente prod), roda sem janela.
        """
        opcoes = Options()

        if self.headless:
            opcoes.add_argument("--headless=new")
            opcoes.add_argument("--window-size=1366,768")
        else:
            opcoes.add_argument("--start-maximized")

        opcoes.add_argument("--no-sandbox")
        opcoes.add_argument("--disable-gpu")
        opcoes.add_argument("--disable-dev-shm-usage")
        opcoes.add_argument("--lang=pt-BR")
        opcoes.add_argument("--disable-blink-features=AutomationControlled")

        opcoes.add_experimental_option(
            "prefs",
            {
                # Salvar downloads direto na pasta do robô
                "download.default_directory": str(self.download_dir),
                "download.prompt_for_download": False,
                "download.directory_upgrade": True,
                "safebrowsing.enabled": True,
                "profile.default_content_setting_values.automatic_downloads": 1,
            },
        )

        try:
            self._driver = webdriver.Chrome(options=opcoes)
        except Exception as erro:  # noqa: BLE001
            raise ErroCriticoRPA(
                "Não foi possível abrir o Chrome. Verifique se ele está instalado "
                f"(ou se o versionamento está correto). Detalhe: {erro}"
            ) from erro

        self._driver.implicitly_wait(self.tempo_espera)
        logger.success(f"Navegador iniciado (modo {'headless' if self.headless else 'janela'})")

        if url:
            self.abrir_url(url)

    def finalizar(self) -> None:
        """Fecha o navegador de forma segura."""
        if self._driver is not None:
            try:
                self._driver.quit()
                logger.success("Navegador finalizado.")
            except Exception:  # noqa: BLE001
                self._driver = None
            finally:
                self._driver = None

    # ------------------------------------------------------------------
    # Suporte (context manager)
    # ------------------------------------------------------------------
    def __enter__(self) -> Navegador:
        self.iniciar()
        return self

    def __exit__(self, *exc_info) -> None:
        self.finalizar()

    # ------------------------------------------------------------------
    # Métodos internos
    # ------------------------------------------------------------------
    @property
    def driver(self) -> webdriver.Chrome:
        if self._driver is None:
            raise ErroCriticoRPA("Navegador não iniciado. Execute navegador.iniciar() antes.")
        return self._driver

    def _checar_iniciado(self) -> None:
        self.driver  # noqa: B018  (a property já valida)

    @staticmethod
    def _converter_seletor(seletor) -> tuple[str, str]:
        """Transforma uma string amigável em uma tupla (By, valor).

        Regras:
        - ``//...`` ou ``(...)`` ou ``*[...]``  -> XPATH
        - ``@id``                                -> ID
        - qualquer outra coisa                   -> CSS
        """
        if isinstance(seletor, tuple):
            return seletor

        seletor = str(seletor).strip()
        if not seletor:
            raise ErroRPA("Seletor vazio não é permitido.")

        if seletor.startswith(("//", "((", "*")):
            return (By.XPATH, seletor)
        if seletor.startswith("@"):
            return (By.ID, seletor[1:])
        return (By.CSS_SELECTOR, seletor)

    # ------------------------------------------------------------------
    # Seletores alternativos (o robô se corrige quando o principal quebra)
    # ------------------------------------------------------------------
    @staticmethod
    def _alternativas(seletor) -> list:
        """Seletores a tentar, em ordem de preferência.

        Aceita um seletor comum, uma **lista** de seletores (o 1º é o principal) ou um
        elemento da Capivara Captura (``tracktab.carregar(...)["Nome"]``), que traz três
        seletores: relativo, custom e completo.
        """
        if all(hasattr(seletor, campo) for campo in ("relativo", "custom", "completo")):
            candidatos = [seletor.relativo, seletor.custom, seletor.completo]
        elif isinstance(seletor, list):
            candidatos = list(seletor)
        else:
            return [seletor]
        unicos: list = []
        for candidato in candidatos:
            if candidato and candidato not in unicos:
                unicos.append(candidato)
        if not unicos:
            raise ErroRPA("Lista de seletores vazia.")
        return unicos

    @property
    def seletores_corrigidos(self) -> list[dict[str, Any]]:
        """Seletores principais que quebraram nesta sessão e o alternativo que funcionou."""
        return list(getattr(self, "_corrigidos", {}).values())

    def _registrar_correcao(self, alternativas: list, indice: int) -> None:
        corrigidos = self.__dict__.setdefault("_corrigidos", {})
        chave = tuple(str(a) for a in alternativas)
        if chave in corrigidos:
            return
        principal, usado = alternativas[0], alternativas[indice]
        corrigidos[chave] = {"principal": str(principal), "usado": str(usado), "posicao": indice + 1}
        logger.warning(
            f"Seletor principal não encontrou o elemento: {principal} — funcionou o alternativo "
            f"nº {indice + 1}: {usado}. Atualize o seletor do robô (ou refaça a captura)."
        )

    @contextmanager
    def _sem_espera_implicita(self, ativo: bool = True):
        """Zera a espera implícita do Selenium enquanto testa alternativas.

        Sem isso, cada seletor ausente travaria ``tempo_espera`` segundos antes de passar
        para o próximo.
        """
        definir = getattr(self.driver, "implicitly_wait", None) if ativo else None
        if definir:
            definir(0)
        try:
            yield
        finally:
            if definir:
                definir(self.tempo_espera)

    def _localizador(self, seletor, tempo_max: int | None = None) -> tuple[str, str] | None:
        """Espera algum dos seletores aparecer e devolve o (By, valor) que funcionou.

        Com várias alternativas, todas são tentadas a cada volta da espera, na ordem —
        o principal ganha sempre que estiver presente.
        """
        self._checar_iniciado()
        tempo = tempo_max if tempo_max is not None else self.tempo_timeout
        alternativas = self._alternativas(seletor)
        localizadores = [self._converter_seletor(a) for a in alternativas]

        def algum_presente(driver):
            for indice, localizador in enumerate(localizadores):
                try:
                    if driver.find_elements(*localizador):
                        return indice + 1  # o WebDriverWait trata 0 como "ainda não"
                except Exception:  # noqa: BLE001 - seletor inválido nesta página: tenta o próximo
                    continue
            return False

        try:
            with self._sem_espera_implicita(len(localizadores) > 1):
                indice = WebDriverWait(self.driver, tempo).until(algum_presente) - 1
        except Exception:  # noqa: BLE001
            return None
        if indice:
            self._registrar_correcao(alternativas, indice)
        return localizadores[indice]

    def _resolver(self, seletor) -> tuple[str, str]:
        """(By, valor) sem esperar: a 1ª alternativa presente agora, ou a principal."""
        alternativas = self._alternativas(seletor)
        if len(alternativas) == 1:
            return self._converter_seletor(alternativas[0])
        with self._sem_espera_implicita():
            for indice, alternativa in enumerate(alternativas):
                localizador = self._converter_seletor(alternativa)
                try:
                    if self.driver.find_elements(*localizador):
                        if indice:
                            self._registrar_correcao(alternativas, indice)
                        return localizador
                except Exception:  # noqa: BLE001
                    continue
        return self._converter_seletor(alternativas[0])

    def _localizar(self, seletor, tempo_max: int | None = None):
        """Aguarda e retorna o elemento (ou None se não encontrado)."""
        localizador = self._localizador(seletor, tempo_max)
        if localizador is None:
            return None
        try:
            return self.driver.find_element(*localizador)
        except Exception:  # noqa: BLE001
            return None

    def _localizar_ou_erro(self, seletor, acao: str):
        elemento = self._localizar(seletor)
        if elemento is None:
            alternativas = self._alternativas(seletor)
            tentados = " | ".join(str(a) for a in alternativas)
            extra = f" (tentei {len(alternativas)} seletores: {tentados})" if len(alternativas) > 1 else ""
            raise ErroRPA(f"Elemento não encontrado para '{acao}': {alternativas[0]}{extra}")
        return elemento

    def _esperar_carregamento(self) -> None:
        try:
            WebDriverWait(self.driver, self.tempo_timeout).until(
                lambda d: d.execute_script("return document.readyState") == "complete"
            )
        except Exception:  # noqa: BLE001
            logger.warning("Tempo de carregamento da página excedido; seguindo adiante.")

    # ------------------------------------------------------------------
    # Navegação
    # ------------------------------------------------------------------
    def abrir_url(self, url: str) -> None:
        """Navega até uma URL."""
        self._checar_iniciado()
        logger.info(f"Navegando para: {url}")
        self.driver.get(url)
        self._esperar_carregamento()
        logger.success(f"Página aberta: {url}")

    # Alias amigável
    abrir_site = abrir_url

    def voltar_pagina(self) -> None:
        """Volta para a página anterior."""
        self._checar_iniciado()
        self.driver.back()
        self._esperar_carregamento()
        logger.info("Voltou para a página anterior.")

    def recarregar_pagina(self) -> None:
        """Recarrega a página atual."""
        self._checar_iniciado()
        self.driver.refresh()
        self._esperar_carregamento()
        logger.info("Página recarregada.")

    def obter_url_atual(self) -> str:
        """Retorna a URL atual da página."""
        url = self.driver.current_url
        logger.info(f"URL atual: {url}")
        return url

    def obter_titulo(self) -> str:
        """Retorna o título da página atual."""
        titulo = self.driver.title
        logger.info(f"Título da página: {titulo}")
        return titulo

    def aguardar_url_contem(
        self, fragmento: str, tempo_max: int | None = None
    ) -> bool:
        """Aguarda a URL atual conter um fragmento de texto.

        Exemplo: ``navegador.aguardar_url_contem("/search")``
        """
        tempo = tempo_max if tempo_max is not None else self.tempo_timeout
        try:
            WebDriverWait(self.driver, tempo).until(
                EC.url_contains(fragmento)
            )
            logger.success(f"URL passou a conter: {fragmento}")
            return True
        except Exception:  # noqa: BLE001
            logger.warning(f"URL não passou a conter '{fragmento}' em {tempo}s.")
            return False

    # ------------------------------------------------------------------
    # Aguardar / checagens
    # ------------------------------------------------------------------
    def aguardar_elemento(self, seletor, tempo_max: int | None = None, descricao: str | None = None):
        """Aguarda um elemento aparecer na tela. Retorna o elemento ou None."""
        nome = descricao or str(seletor)
        logger.info(f"Aguardando elemento: {nome}")
        elemento = self._localizar(seletor, tempo_max)
        if elemento is None:
            logger.warning(f"Elemento não encontrado: {nome}")
            return None
        logger.success(f"Elemento presente: {nome}")
        return elemento

    def elemento_existe(self, seletor) -> bool:
        """Verifica rapidamente se o elemento existe na página."""
        encontrado = self._localizar(seletor, tempo_max=1) is not None
        logger.debug(f"Elemento existe? {encontrado} <- {seletor}")
        return encontrado

    def elemento_visivel(self, seletor) -> bool:
        """Verifica se o elemento existe e está visível."""
        self._checar_iniciado()
        by, valor = self._resolver(seletor)
        try:
            visivel = EC.visibility_of_element_located((by, valor))(self.driver)
        except Exception:  # noqa: BLE001
            visivel = False
        logger.debug(f"Elemento visível? {visivel} <- {seletor}")
        return bool(visivel)

    def aguardar_tempo(self, segundos: float = 1.0) -> None:
        """Pausa o robô por alguns segundos (pequena espera fixa)."""
        logger.debug(f"Aguardando {segundos}s...")
        time.sleep(segundos)

    # ------------------------------------------------------------------
    # Interação com elementos
    # ------------------------------------------------------------------
    def clicar_elemento(self, seletor, descricao: str | None = None) -> None:
        """Clica em um elemento."""
        nome = descricao or str(seletor)
        elemento = self._localizar_ou_erro(seletor, f"clicar em '{nome}'")
        self.rolar_ate_elemento(seletor, logar=False)
        elemento.click()
        logger.success(f"Clique realizado em: {nome}")

    def clicar_por_texto(self, texto: str, tag: str = "*") -> None:
        """Clica no elemento que contém o texto informado."""
        seletor = f"//{tag}[contains(text(), '{texto}') or contains(@value, '{texto}')]"
        self.clicar_elemento(seletor, descricao=f"texto '{texto}'")

    def escrever_texto(
        self,
        seletor,
        texto: str,
        limpar: bool = True,
        enter: bool = False,
        descricao: str | None = None,
    ) -> None:
        """Escreve um texto em um campo, limpando antes (opcional)."""
        nome = descricao or str(seletor)
        elemento = self._localizar_ou_erro(seletor, f"escrever no campo '{nome}'")
        if limpar:
            elemento.clear()
        elemento.send_keys(str(texto))
        if enter:
            elemento.send_keys(Keys.RETURN)
        trecho = str(texto)[:40] + ("..." if len(str(texto)) > 40 else "")
        logger.success(f"Texto escrito em '{nome}': {trecho}")

    def ler_texto(self, seletor) -> str:
        """Lê o texto visível de um elemento."""
        elemento = self._localizar_ou_erro(seletor, "ler texto")
        texto = elemento.text
        logger.info(f"Texto lido: {texto[:60]}")
        return texto

    def pegar_valor_campo(self, seletor) -> str:
        """Obtém o valor (atributo ``value``) de um campo."""
        elemento = self._localizar_ou_erro(seletor, "obter valor do campo")
        valor = elemento.get_attribute("value") or ""
        logger.info(f"Valor do campo: {valor[:60]}")
        return valor

    def pegar_atributo(self, seletor, atributo: str) -> str:
        """Retorna o valor de um atributo do elemento."""
        elemento = self._localizar_ou_erro(seletor, f"obter atributo '{atributo}'")
        valor = elemento.get_attribute(atributo) or ""
        logger.info(f"Atributo '{atributo}': {valor[:60]}")
        return valor

    def pressionar_tecla(self, tecla: str) -> None:
        """Pressiona uma tecla (ex.: 'enter', 'tab', 'escape', 'f5'...)."""
        tecla = tecla.upper()
        if not hasattr(Keys, tecla):
            raise ErroRPA(f"Tecla inválida: {tecla}")
        self.driver.switch_to.active_element.send_keys(getattr(Keys, tecla))
        logger.info(f"Tecla pressionada: {tecla.lower()}")

    def pressionar_enter(self) -> None:
        self.pressionar_tecla("enter")

    def pressionar_tab(self) -> None:
        self.pressionar_tecla("tab")

    def pressionar_escape(self) -> None:
        self.pressionar_tecla("escape")

    def pressionar_combinacao(self, *teclas: str) -> None:
        """Pressiona uma combinação de teclas (ex.: ctrl, c).

        Exemplo: ``navegador.pressionar_combinacao("CONTROL", "A")``
        """
        lista = []
        for tecla in teclas:
            tecla = tecla.upper()
            if not hasattr(Keys, tecla):
                raise ErroRPA(f"Tecla inválida: {tecla}")
            lista.append(getattr(Keys, tecla))
        self.driver.switch_to.active_element.send_keys(*lista)
        logger.info(f"Combinação pressionada: {' + '.join(t.lower() for t in teclas)}")

    def selecionar_opcao(self, seletor, valor: str | None = None, texto: str | None = None, indice: int | None = None) -> None:
        """Seleciona uma opção em um campo ``<select>``.

        Informe apenas um dos parâmetros: ``valor``, ``texto`` ou ``indice``.
        """
        elemento = self._localizar_ou_erro(seletor, "selecionar opção")
        select = Select(elemento)
        if valor is not None:
            select.select_by_value(str(valor))
        elif texto is not None:
            select.select_by_visible_text(str(texto))
        elif indice is not None:
            select.select_by_index(int(indice))
        else:
            raise ErroRPA("Informe 'valor', 'texto' ou 'indice' para selecionar a opção.")
        logger.success(f"Opção selecionada no campo {seletor}: {valor or texto or indice}")

    def marcar_checkbox(self, seletor, marcar: bool = True) -> None:
        """Marca ou desmarca um checkbox (conforme o estado atual)."""
        elemento = self._localizar_ou_erro(seletor, "marcar checkbox")
        marcado = elemento.is_selected()
        if marcado != marcar:
            elemento.click()
        estado = "marcado" if marcar else "desmarcado"
        logger.success(f"Checkbox {estado}: {seletor}")

    def fazer_upload(self, seletor, caminho: str | Path) -> None:
        """Envia um arquivo para um campo de upload (input[type=file])."""
        caminho = Path(caminho)
        if not caminho.exists():
            raise ErroRPA(f"Arquivo não encontrado para upload: {caminho}")
        elemento = self._localizar_ou_erro(seletor, "fazer upload")
        elemento.send_keys(str(caminho.resolve()))
        logger.success(f"Upload enviado: {caminho.name}")

    def arrastar_e_soltar(self, origem, destino) -> None:
        """Arrasta um elemento até outro (drag and drop)."""
        el_origem = self._localizar_ou_erro(origem, "arrastar (origem)")
        el_destino = self._localizar_ou_erro(destino, "soltar (destino)")
        ActionChains(self.driver).drag_and_drop(el_origem, el_destino).perform()
        logger.success("Arrastar e soltar concluído.")

    # ------------------------------------------------------------------
    # Rolagem
    # ------------------------------------------------------------------
    def rolar_pagina(self, para: str = "baixo", quantidade: int = 600) -> None:
        """Rola a página (para='baixo' | 'cima' | 'topo' | 'fim')."""
        para = para.lower()
        if para == "topo":
            self.driver.execute_script("window.scrollTo(0, 0)")
        elif para == "fim":
            self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight)")
        else:
            sentido = 1 if para == "baixo" else -1
            self.driver.execute_script(f"window.scrollBy(0, {quantidade * sentido})")
        logger.info(f"Página rolada: {para}")

    def rolar_ate_elemento(self, seletor, logar: bool = True) -> None:
        """Rola a página até que o elemento fique visível."""
        elemento = self._localizar(seletor)
        if elemento is None:
            return
        self.driver.execute_script("arguments[0].scrollIntoView({block:'center'})", elemento)
        if logar:
            logger.info(f"Página rolada até o elemento: {seletor}")

    # ------------------------------------------------------------------
    # Captura de tela
    # ------------------------------------------------------------------
    def capturar_tela(self, nome: str = "captura") -> Path:
        """Salva uma captura de tela em ``data/output``."""
        self._checar_iniciado()
        stamp = time.strftime("%Y%m%d_%H%M%S")
        caminho = PASTA_OUTPUT / f"{stamp}_{nome}.png"
        self.driver.save_screenshot(str(caminho))
        logger.success(f"Captura de tela salva: {caminho}")
        return caminho

    # ------------------------------------------------------------------
    # Frames / janelas
    # ------------------------------------------------------------------
    def entrar_iframe(self, seletor) -> None:
        """Entra em um iframe para interagir com o conteúdo dele."""
        elemento = self._localizar_ou_erro(seletor, "entrar em iframe")
        self.driver.switch_to.frame(elemento)
        logger.success(f"Entrou no iframe: {seletor}")

    def sair_iframe(self, voltar_ao_principal: bool = True) -> None:
        """Sai do iframe (volta ao conteúdo principal da página)."""
        if voltar_ao_principal:
            self.driver.switch_to.default_content()
        else:
            self.driver.switch_to.parent_frame()
        logger.info("Saiu do iframe.")

    def lista_titulos_janelas(self) -> list[str]:
        """Retorna os títulos de todas as janelas/abas abertas."""
        titulos = [self.driver.switch_to.window(j).title for j in self.driver.window_handles]
        self.driver.switch_to.window(self.driver.window_handles[0])
        logger.debug(f"Janelas abertas: {titulos}")
        return titulos

    def mudar_janela_por_titulo(self, titulo: str) -> None:
        """Troca para a janela/aba que contenha parte do título."""
        for handle in self.driver.window_handles:
            self.driver.switch_to.window(handle)
            if titulo.lower() in self.driver.title.lower():
                logger.success(f"Janela ativada: {self.driver.title}")
                return
        raise ErroRPA(f"Nenhuma janela com título contendo '{titulo}' foi encontrada.")

    def mudar_para_ultima_janela(self) -> None:
        """Troca para a janela/aba mais recente."""
        self.driver.switch_to.window(self.driver.window_handles[-1])
        logger.info("Trocado para a última janela/aba.")

    def fechar_janela_por_titulo(self, titulo: str) -> None:
        """Fecha a janela/aba que contenha parte do título."""
        for handle in self.driver.window_handles:
            self.driver.switch_to.window(handle)
            if titulo.lower() in self.driver.title.lower():
                self.driver.close()
                self.driver.switch_to.window(self.driver.window_handles[0])
                logger.success(f"Janela fechada: {titulo}")
                return
        raise ErroRPA(f"Nenhuma janela com título contendo '{titulo}' foi encontrada.")

    # ------------------------------------------------------------------
    # Leitura da página / elementos extras
    # ------------------------------------------------------------------
    def obter_texto_pagina(self) -> str:
        """Retorna todo o texto visível da página."""
        texto = self.driver.find_element(By.TAG_NAME, "body").text
        logger.info(f"Texto da página obtido ({len(texto)} caracteres).")
        return texto

    def obter_html(self) -> str:
        """Retorna o HTML completo da página atual."""
        html = self.driver.page_source
        logger.info(f"HTML da página obtido ({len(html)} caracteres).")
        return html

    def contar_elementos(self, seletor) -> int:
        """Conta quantos elementos casam com o seletor."""
        self._checar_iniciado()
        by, valor = self._resolver(seletor)
        total = len(self.driver.find_elements(by, valor))
        logger.info(f"{total} elemento(s) encontrados para {seletor}")
        return total

    def aguardar_pagina_carregar(self) -> None:
        """Aguarda a página terminar de carregar (document.readyState)."""
        self._esperar_carregamento()
        logger.success("Página carregada.")

    def aguardar_texto_na_pagina(self, texto: str, tempo_max: int | None = None) -> bool:
        """Aguarda um texto aparecer em qualquer lugar da página."""
        tempo = tempo_max if tempo_max is not None else self.tempo_timeout
        try:
            WebDriverWait(self.driver, tempo).until(
                EC.text_to_be_present_in_element((By.TAG_NAME, "body"), texto)
            )
            logger.success(f"Texto encontrado na página: {texto[:40]}")
            return True
        except Exception:  # noqa: BLE001
            logger.warning(f"Texto não apareceu na página em {tempo}s: {texto[:40]}")
            return False

    def aguardar_elemento_sumir(self, seletor, tempo_max: int | None = None) -> bool:
        """Aguarda um elemento desaparecer da página."""
        tempo = tempo_max if tempo_max is not None else self.tempo_timeout
        self._checar_iniciado()
        by, valor = self._resolver(seletor)
        try:
            WebDriverWait(self.driver, tempo).until(
                EC.invisibility_of_element_located((by, valor))
            )
            logger.success(f"Elemento sumiu: {seletor}")
            return True
        except Exception:  # noqa: BLE001
            logger.warning(f"Elemento continuou visível após {tempo}s: {seletor}")
            return False

    def clicar_se_existir(self, seletor) -> bool:
        """Clica no elemento apenas se ele existir; devolve se clicou."""
        if not self.elemento_existe(seletor):
            logger.warning(f"Elemento não existe (clique ignorado): {seletor}")
            return False
        self.clicar_elemento(seletor)
        return True

    def limpar_campo(self, seletor) -> None:
        """Limpa o conteúdo de um campo de texto."""
        elemento = self._localizar_ou_erro(seletor, "limpar campo")
        elemento.clear()
        logger.success(f"Campo limpo: {seletor}")

    def focar_elemento(self, seletor) -> None:
        """Coloca o foco em um elemento."""
        elemento = self._localizar_ou_erro(seletor, "focar elemento")
        self.driver.execute_script("arguments[0].focus();", elemento)
        logger.info(f"Foco colocado em: {seletor}")

    def executar_js(self, script: str, *argumentos) -> Any:
        """Executa JavaScript na página e devolve o resultado."""
        resultado = self.driver.execute_script(script, *argumentos)
        logger.info("JavaScript executado.")
        return resultado

    def obter_opcoes_select(self, seletor) -> list[str]:
        """Lista os textos das opções de um ``<select>``."""
        elemento = self._localizar_ou_erro(seletor, "listar opções do select")
        opcoes = [opcao.text for opcao in Select(elemento).options]
        logger.info(f"Opções do select {seletor}: {opcoes}")
        return opcoes

    def obter_valor_select(self, seletor) -> str:
        """Retorna o valor selecionado em um ``<select>``."""
        elemento = self._localizar_ou_erro(seletor, "obter valor do select")
        valor = Select(elemento).first_selected_option.get_attribute("value") or ""
        logger.info(f"Valor selecionado em {seletor}: {valor}")
        return valor

    def ler_tabela(self, seletor) -> list[list[str]]:
        """Lê uma tabela HTML e devolve uma lista de linhas (listas de células)."""
        tabela = self._localizar_ou_erro(seletor, "ler tabela")
        linhas: list[list[str]] = []
        for linha in tabela.find_elements(By.CSS_SELECTOR, "tr"):
            celulas = [celula.text.strip() for celula in linha.find_elements(By.CSS_SELECTOR, "th,td")]
            if celulas:
                linhas.append(celulas)
        logger.success(f"Tabela lida: {len(linhas)} linha(s).")
        return linhas

    def capturar_elemento(self, seletor, nome: str = "elemento") -> Path:
        """Salva uma captura de tela apenas do elemento."""
        elemento = self._localizar_ou_erro(seletor, "capturar elemento")
        stamp = time.strftime("%Y%m%d_%H%M%S")
        caminho = PASTA_OUTPUT / f"{stamp}_{nome}.png"
        elemento.screenshot(str(caminho))
        logger.success(f"Captura do elemento salva: {caminho}")
        return caminho

    # ------------------------------------------------------------------
    # Cookies / abas / alertas
    # ------------------------------------------------------------------
    def obter_cookies(self) -> list[dict[str, Any]]:
        """Retorna os cookies da sessão atual."""
        cookies = self.driver.get_cookies()
        logger.info(f"{len(cookies)} cookie(s) obtidos.")
        return cookies

    def adicionar_cookie(
        self,
        nome: str,
        valor: str,
        dominio: str | None = None,
        caminho: str = "/",
    ) -> None:
        """Adiciona um cookie à sessão atual."""
        cookie: dict[str, Any] = {"name": nome, "value": valor, "path": caminho}
        if dominio:
            cookie["domain"] = dominio
        self.driver.add_cookie(cookie)
        logger.success(f"Cookie adicionado: {nome}")

    def salvar_cookies(self, caminho: str | Path) -> Path:
        """Salva os cookies atuais em um arquivo JSON."""
        caminho = Path(caminho)
        caminho.parent.mkdir(parents=True, exist_ok=True)
        caminho.write_text(
            json.dumps(self.driver.get_cookies(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        logger.success(f"Cookies salvos em: {caminho}")
        return caminho

    def carregar_cookies(self, caminho: str | Path) -> int:
        """Carrega cookies de um arquivo JSON e devolve quantos foram adicionados."""
        caminho = Path(caminho)
        if not caminho.is_file():
            raise ErroRPA(f"Arquivo de cookies não encontrado: {caminho}")
        cookies = json.loads(caminho.read_text(encoding="utf-8"))
        total = 0
        for cookie in cookies:
            try:
                self.driver.add_cookie(cookie)
                total += 1
            except Exception:  # noqa: BLE001
                logger.warning(f"Cookie ignorado: {cookie.get('name')}")
        logger.success(f"{total} cookie(s) carregados de {caminho.name}")
        return total

    def abrir_nova_aba(self, url: str | None = None) -> None:
        """Abre uma nova aba e, opcionalmente, navega para uma URL."""
        self.driver.switch_to.new_window("tab")
        if url:
            self.driver.get(url)
            self._esperar_carregamento()
        logger.success(f"Nova aba aberta{' em ' + url if url else ''}.")

    def fechar_aba_atual(self) -> None:
        """Fecha a aba atual e volta para a última aba restante."""
        self.driver.close()
        abas = self.driver.window_handles
        if abas:
            self.driver.switch_to.window(abas[-1])
            logger.success("Aba atual fechada.")
        else:
            logger.warning("Última aba fechada; o navegador ficou sem janelas.")

    def mudar_para_aba(self, indice: int = -1) -> None:
        """Troca para a aba pelo índice (0 = primeira, -1 = última)."""
        abas = self.driver.window_handles
        if not abas:
            raise ErroRPA("Não há abas abertas.")
        self.driver.switch_to.window(abas[indice])
        logger.info(f"Trocado para a aba {indice}.")

    def _alerta(self):
        try:
            return WebDriverWait(self.driver, self.tempo_espera).until(EC.alert_is_present())
        except Exception as erro:  # noqa: BLE001
            raise ErroRPA("Nenhum alerta/diálogo presente na página.") from erro

    def aceitar_alerta(self) -> str:
        """Aceita um alerta/diálogo e devolve o texto dele."""
        alerta = self._alerta()
        texto = alerta.text
        alerta.accept()
        logger.success(f"Alerta aceito: {texto[:60]}")
        return texto

    def recusar_alerta(self) -> str:
        """Recusa (cancela) um alerta/diálogo e devolve o texto dele."""
        alerta = self._alerta()
        texto = alerta.text
        alerta.dismiss()
        logger.info(f"Alerta recusado: {texto[:60]}")
        return texto

    def obter_texto_alerta(self) -> str:
        """Retorna o texto de um alerta/diálogo sem fechá-lo."""
        texto = self._alerta().text
        logger.info(f"Texto do alerta: {texto[:60]}")
        return texto

    # ------------------------------------------------------------------
    # Downloads
    # ------------------------------------------------------------------
    def encontrar_ultimo_download(self, pasta: str | Path | None = None) -> Path | None:
        """Retorna o arquivo mais recente baixado na pasta de downloads."""
        pasta = Path(pasta or self.download_dir)
        arquivos = sorted(pasta.glob("*"), key=lambda p: p.stat().st_mtime, reverse=True)
        arquivo = next((a for a in arquivos if a.is_file()), None)
        if arquivo:
            logger.info(f"Último download: {arquivo.name}")
        return arquivo

    def aguardar_download(
        self, nome_parcial: str = "", pasta: str | Path | None = None, tempo_max: int | None = None
    ) -> Path | None:
        """Aguarda um download terminar e retorna o caminho do arquivo.

        O download é considerado pronto quando o nome do arquivo não muda
        por alguns segundos (downloads do Chrome usam a extensão ``.crdownload``).
        """
        pasta = Path(pasta or self.download_dir)
        tempo = tempo_max or self.tempo_timeout
        inicio = time.time()
        anterior: Path | None = None
        arquivo: Path | None = None

        while time.time() - inicio < tempo:
            candidatos = [p for p in pasta.glob("*") if p.is_file() and not p.name.endswith(".crdownload")]
            candidatos = [p for p in candidatos if nome_parcial.lower() in p.name.lower()] if nome_parcial else candidatos
            if candidatos:
                arquivo = max(candidatos, key=lambda p: p.stat().st_mtime)
                if anterior == arquivo:  # tamanho estável há 1s -> download concluído
                    logger.success(f"Download concluído: {arquivo.name}")
                    return arquivo
                anterior = arquivo
            time.sleep(1)

        logger.warning(f"Download não finalizado em {tempo}s.")
        return arquivo
    # ------------------------------------------------------------------
    # Rolagem
    # ------------------------------------------------------------------
    def rolar_para_topo(self) -> None:
        """Vai para o topo da página."""
        self.driver.execute_script("window.scrollTo(0, 0)")
        logger.info("Página rolada até o topo.")

    def rolar_para_fim(self) -> None:
        """Vai para o fim da página."""
        self.driver.execute_script(
            "window.scrollTo(0, Math.max(document.body.scrollHeight, document.documentElement.scrollHeight))"
        )
        logger.info("Página rolada até o fim.")

    def rolar_para_baixo(self, pixels: int = 600) -> None:
        """Desce ``pixels`` na página."""
        self.driver.execute_script("window.scrollBy(0, arguments[0])", int(pixels))
        logger.info(f"Página rolada {pixels}px para baixo.")

    def rolar_para_cima(self, pixels: int = 600) -> None:
        """Sobe ``pixels`` na página."""
        self.driver.execute_script("window.scrollBy(0, arguments[0])", -int(pixels))
        logger.info(f"Página rolada {pixels}px para cima.")

    def rolar_horizontal(self, pixels: int = 400) -> None:
        """Rola para a direita (positivo) ou esquerda (negativo)."""
        self.driver.execute_script("window.scrollBy(arguments[0], 0)", int(pixels))
        logger.info(f"Página rolada {pixels}px na horizontal.")

    def rolar_elemento(self, seletor, pixels: int = 400, para: str = "baixo") -> None:
        """Rola o conteúdo de um elemento com barra própria (tabelas, modais, listas)."""
        elemento = self._localizar_ou_erro(seletor, "rolar elemento")
        if para == "topo":
            self.driver.execute_script("arguments[0].scrollTop = 0", elemento)
        elif para == "fim":
            self.driver.execute_script("arguments[0].scrollTop = arguments[0].scrollHeight", elemento)
        else:
            sentido = -1 if para == "cima" else 1
            self.driver.execute_script("arguments[0].scrollTop += arguments[1]", elemento, int(pixels) * sentido)
        logger.info(f"Elemento rolado ({para}): {seletor}")

    def rolar_ate_texto(self, texto: str) -> bool:
        """Rola até o primeiro elemento que contém ``texto``. Devolve se encontrou."""
        literal = _literal_xpath(texto)
        xpath = f"//*[contains(normalize-space(text()), {literal})]"
        elemento = self._localizar(xpath, tempo_max=self.tempo_espera)
        if elemento is None:
            logger.warning(f"Texto não encontrado para rolar: {texto}")
            return False
        self.driver.execute_script("arguments[0].scrollIntoView({block:'center'})", elemento)
        logger.info(f"Página rolada até o texto: {texto}")
        return True

    def obter_posicao_rolagem(self) -> dict[str, int]:
        """Posição atual da rolagem e altura total: ``{'x', 'y', 'altura', 'altura_janela'}``."""
        dados = self.driver.execute_script(
            "return {x: window.scrollX, y: window.scrollY,"
            " altura: Math.max(document.body.scrollHeight, document.documentElement.scrollHeight),"
            " altura_janela: window.innerHeight}"
        )
        return {chave: int(valor or 0) for chave, valor in dict(dados or {}).items()}

    def chegou_ao_fim_da_pagina(self, margem: int = 5) -> bool:
        """Diz se a rolagem já está no fim da página."""
        posicao = self.obter_posicao_rolagem()
        return posicao["y"] + posicao["altura_janela"] >= posicao["altura"] - margem

    def rolar_ate_carregar_tudo(self, maximo_rolagens: int = 30, pausa: float = 1.0) -> int:
        """Rola até o fim repetidamente (rolagem infinita) até a página parar de crescer.

        Devolve quantas rolagens fez.
        """
        altura_anterior = -1
        for rolagem in range(1, maximo_rolagens + 1):
            self.rolar_para_fim()
            time.sleep(pausa)
            altura = self.obter_posicao_rolagem()["altura"]
            if altura == altura_anterior:
                logger.success(f"Conteúdo todo carregado após {rolagem} rolagem(ns).")
                return rolagem
            altura_anterior = altura
        logger.warning(f"Parou após {maximo_rolagens} rolagens (a página ainda crescia).")
        return maximo_rolagens

    # ------------------------------------------------------------------
    # Navegação e janela
    # ------------------------------------------------------------------
    def atualizar_pagina(self, ignorar_cache: bool = False) -> None:
        """Atualiza a página (F5). ``ignorar_cache=True`` força recarregar do servidor."""
        if ignorar_cache:
            self.driver.execute_script("location.reload(true)")
            self._esperar_carregamento()
            logger.info("Página atualizada (sem cache).")
        else:
            self.recarregar_pagina()

    def avancar_pagina(self) -> None:
        """Avança para a próxima página do histórico."""
        self.driver.forward()
        self._esperar_carregamento()
        logger.info("Avançou para a próxima página.")

    def abrir_url_em_nova_aba(self, url: str) -> None:
        """Abre a URL numa aba nova e muda o foco para ela."""
        self.driver.switch_to.new_window("tab")
        self.abrir_url(url)

    def quantidade_abas(self) -> int:
        return len(self.driver.window_handles)

    def maximizar_janela(self) -> None:
        self.driver.maximize_window()
        logger.info("Janela maximizada.")

    def minimizar_janela(self) -> None:
        self.driver.minimize_window()
        logger.info("Janela minimizada.")

    def tela_cheia(self) -> None:
        self.driver.fullscreen_window()
        logger.info("Janela em tela cheia.")

    def redimensionar_janela(self, largura: int = 1366, altura: int = 768) -> None:
        """Define o tamanho da janela (ex.: simular notebook ou celular)."""
        self.driver.set_window_size(int(largura), int(altura))
        logger.info(f"Janela redimensionada para {largura}x{altura}.")

    def definir_zoom(self, percentual: int = 100) -> None:
        """Zoom da página em % (ex.: 80 para caber mais conteúdo na captura)."""
        self.driver.execute_script("document.body.style.zoom = arguments[0]", f"{int(percentual)}%")
        logger.info(f"Zoom da página: {percentual}%")

    # ------------------------------------------------------------------
    # Mouse e cliques
    # ------------------------------------------------------------------
    def duplo_clique(self, seletor) -> None:
        elemento = self._localizar_ou_erro(seletor, "duplo clique")
        ActionChains(self.driver).double_click(elemento).perform()
        logger.success(f"Duplo clique em: {seletor}")

    def clique_direito(self, seletor) -> None:
        elemento = self._localizar_ou_erro(seletor, "clique direito")
        ActionChains(self.driver).context_click(elemento).perform()
        logger.success(f"Clique direito em: {seletor}")

    def passar_mouse(self, seletor) -> None:
        """Posiciona o mouse sobre o elemento (abre menus de hover)."""
        elemento = self._localizar_ou_erro(seletor, "passar o mouse")
        ActionChains(self.driver).move_to_element(elemento).perform()
        logger.info(f"Mouse sobre: {seletor}")

    def clicar_via_js(self, seletor) -> None:
        """Clica via JavaScript (quando há sobreposição que bloqueia o clique normal)."""
        elemento = self._localizar_ou_erro(seletor, "clicar via JavaScript")
        self.driver.execute_script("arguments[0].click()", elemento)
        logger.success(f"Clique (JS) em: {seletor}")

    def aguardar_clicavel(self, seletor, tempo_max: int | None = None):
        """Aguarda o elemento ficar visível e habilitado. Devolve o elemento ou None."""
        tempo = tempo_max if tempo_max is not None else self.tempo_timeout
        try:
            localizador = self._localizador(seletor, tempo) or self._resolver(seletor)
            elemento = WebDriverWait(self.driver, tempo).until(
                EC.element_to_be_clickable(localizador)
            )
            logger.success(f"Elemento clicável: {seletor}")
            return elemento
        except Exception:  # noqa: BLE001
            logger.warning(f"Elemento não ficou clicável em {tempo}s: {seletor}")
            return None

    def aguardar_e_clicar(self, seletor, tempo_max: int | None = None) -> None:
        """Espera ficar clicável e clica (erro se não ficar)."""
        elemento = self.aguardar_clicavel(seletor, tempo_max)
        if elemento is None:
            raise ErroRPA(f"Elemento não ficou clicável: {seletor}")
        self.driver.execute_script("arguments[0].scrollIntoView({block:'center'})", elemento)
        elemento.click()
        logger.success(f"Clique realizado em: {seletor}")

    def clicar_e_aguardar(self, seletor, seletor_esperado, tempo_max: int | None = None) -> bool:
        """Clica e espera outro elemento aparecer (ex.: clicar em 'Buscar' e aguardar a tabela)."""
        self.clicar_elemento(seletor)
        return self.aguardar_elemento(seletor_esperado, tempo_max) is not None

    def clicar_em_todos(self, seletor, pausa: float = 0.2) -> int:
        """Clica em todos os elementos que batem com o seletor. Devolve quantos."""
        self._checar_iniciado()
        elementos = self.driver.find_elements(*self._resolver(seletor))
        for elemento in elementos:
            self.driver.execute_script("arguments[0].scrollIntoView({block:'center'})", elemento)
            elemento.click()
            time.sleep(pausa)
        logger.success(f"{len(elementos)} clique(s) em: {seletor}")
        return len(elementos)

    def destacar_elemento(self, seletor, cor: str = "#ff6b00", segundos: float = 1.0) -> None:
        """Contorna o elemento por alguns segundos (bom para depurar e gravar vídeos)."""
        elemento = self._localizar_ou_erro(seletor, "destacar elemento")
        original = elemento.get_attribute("style") or ""
        self.driver.execute_script(
            "arguments[0].setAttribute('style', arguments[1])", elemento, f"{original}; outline: 3px solid {cor};"
        )
        time.sleep(segundos)
        self.driver.execute_script("arguments[0].setAttribute('style', arguments[1])", elemento, original)

    # ------------------------------------------------------------------
    # Formulários e leitura
    # ------------------------------------------------------------------
    def preencher_formulario(self, campos: dict[str, Any], enviar: str | None = None) -> None:
        """Preenche vários campos de uma vez: ``{seletor: valor}``.

        ``bool`` marca/desmarca checkbox; o resto é digitado. ``enviar`` clica no
        botão informado ao final.
        """
        for seletor, valor in campos.items():
            if isinstance(valor, bool):
                self.marcar_checkbox(seletor, valor)
            else:
                elemento = self._localizar_ou_erro(seletor, "preencher formulário")
                if (elemento.tag_name or "").lower() == "select":
                    self.selecionar_opcao(seletor, texto=str(valor))
                else:
                    self.escrever_texto(seletor, "" if valor is None else str(valor))
        logger.success(f"Formulário preenchido ({len(campos)} campo(s)).")
        if enviar:
            self.clicar_elemento(enviar)

    def digitar_e_confirmar(self, seletor, texto: str) -> None:
        """Digita e pressiona Enter (buscas, filtros, campos de login)."""
        self.escrever_texto(seletor, texto, enter=True)

    def definir_valor_via_js(self, seletor, valor: str) -> None:
        """Grava o valor direto no campo (campos com máscara que rejeitam digitação)."""
        elemento = self._localizar_ou_erro(seletor, "definir valor via JavaScript")
        self.driver.execute_script(
            "arguments[0].value = arguments[1];"
            "arguments[0].dispatchEvent(new Event('input', {bubbles: true}));"
            "arguments[0].dispatchEvent(new Event('change', {bubbles: true}));",
            elemento,
            str(valor),
        )
        logger.success(f"Valor definido (JS) em: {seletor}")

    def desmarcar_checkbox(self, seletor) -> None:
        self.marcar_checkbox(seletor, marcar=False)

    def checkbox_marcado(self, seletor) -> bool:
        elemento = self._localizar_ou_erro(seletor, "ler checkbox")
        return bool(elemento.is_selected())

    def elemento_habilitado(self, seletor) -> bool:
        elemento = self._localizar(seletor, tempo_max=1)
        return bool(elemento is not None and elemento.is_enabled())

    def obter_textos(self, seletor, ignorar_vazios: bool = True) -> list[str]:
        """Texto de todos os elementos do seletor (ex.: itens de uma lista)."""
        self._checar_iniciado()
        textos = [e.text.strip() for e in self.driver.find_elements(*self._resolver(seletor))]
        textos = [t for t in textos if t] if ignorar_vazios else textos
        logger.info(f"{len(textos)} texto(s) lido(s) de: {seletor}")
        return textos

    def obter_atributos(self, seletor, atributo: str) -> list[str]:
        """Um atributo de todos os elementos (ex.: todos os ``href`` de uma lista)."""
        self._checar_iniciado()
        valores = [e.get_attribute(atributo) for e in self.driver.find_elements(*self._resolver(seletor))]
        return [v for v in valores if v is not None]

    def obter_links(self, seletor: str = "a") -> list[dict[str, str]]:
        """Links da página (ou dentro do seletor): ``[{'texto', 'url'}]``."""
        self._checar_iniciado()
        links = []
        for elemento in self.driver.find_elements(*self._resolver(seletor)):
            url = elemento.get_attribute("href")
            if url:
                links.append({"texto": (elemento.text or "").strip(), "url": url})
        logger.info(f"{len(links)} link(s) encontrado(s).")
        return links

    def obter_estilo(self, seletor, propriedade: str) -> str:
        """Valor CSS calculado (ex.: ``'color'``, ``'display'``)."""
        elemento = self._localizar_ou_erro(seletor, "ler estilo")
        return elemento.value_of_css_property(propriedade)

    def remover_elemento(self, seletor) -> bool:
        """Remove o elemento da página (banners de cookies, pop-ups que atrapalham)."""
        elemento = self._localizar(seletor, tempo_max=1)
        if elemento is None:
            return False
        self.driver.execute_script("arguments[0].remove()", elemento)
        logger.info(f"Elemento removido da página: {seletor}")
        return True

    # ------------------------------------------------------------------
    # Página, armazenamento e arquivos
    # ------------------------------------------------------------------
    def salvar_pagina_pdf(self, nome: str = "pagina") -> Path:
        """Salva a página atual em PDF (``data/output``), como "Imprimir → PDF"."""
        import base64

        self._checar_iniciado()
        conteudo = self.driver.print_page()
        caminho = PASTA_OUTPUT / f"{time.strftime('%Y%m%d_%H%M%S')}_{nome}.pdf"
        caminho.write_bytes(base64.b64decode(conteudo))
        logger.success(f"Página salva em PDF: {caminho}")
        return caminho

    def salvar_html(self, nome: str = "pagina") -> Path:
        """Salva o HTML atual em ``data/output`` (útil para depurar seletores)."""
        caminho = PASTA_OUTPUT / f"{time.strftime('%Y%m%d_%H%M%S')}_{nome}.html"
        caminho.write_text(self.driver.page_source, encoding="utf-8")
        logger.success(f"HTML salvo: {caminho}")
        return caminho

    def limpar_cookies(self) -> None:
        self.driver.delete_all_cookies()
        logger.info("Cookies apagados.")

    def ler_local_storage(self, chave: str | None = None) -> Any:
        """Lê uma chave do ``localStorage`` (ou tudo, se ``chave`` for None)."""
        if chave is None:
            return self.driver.execute_script("return Object.assign({}, window.localStorage)")
        return self.driver.execute_script("return window.localStorage.getItem(arguments[0])", chave)

    def gravar_local_storage(self, chave: str, valor: Any) -> None:
        texto = valor if isinstance(valor, str) else json.dumps(valor, ensure_ascii=False)
        self.driver.execute_script("window.localStorage.setItem(arguments[0], arguments[1])", chave, texto)
        logger.info(f"localStorage['{chave}'] gravado.")

    def limpar_local_storage(self) -> None:
        self.driver.execute_script("window.localStorage.clear(); window.sessionStorage.clear();")
        logger.info("localStorage e sessionStorage limpos.")

    def aguardar_requisicoes(self, tempo_max: int | None = None) -> bool:
        """Aguarda a página terminar de carregar e o jQuery (se houver) ficar ocioso."""
        tempo = tempo_max if tempo_max is not None else self.tempo_timeout
        try:
            WebDriverWait(self.driver, tempo).until(
                lambda d: d.execute_script(
                    "return document.readyState === 'complete' &&"
                    " (typeof jQuery === 'undefined' || jQuery.active === 0)"
                )
            )
            return True
        except Exception:  # noqa: BLE001
            logger.warning(f"Requisições da página não terminaram em {tempo}s.")
            return False


def _literal_xpath(texto: str) -> str:
    """Texto como literal XPath seguro (trata aspas simples e duplas)."""
    texto = str(texto)
    if "'" not in texto:
        return f"'{texto}'"
    if '"' not in texto:
        return f'"{texto}"'
    partes = texto.split("'")
    return "concat(" + ", \"'\", ".join(f"'{p}'" for p in partes) + ")"
