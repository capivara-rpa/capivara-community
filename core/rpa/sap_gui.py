"""Automação da tela do SAP GUI (SAP GUI Scripting) — Windows.

Conecta no SAP Logon já aberto (ou abre a conexão pelo nome), faz login, abre
transações, preenche campos, clica, lê a barra de status e tabelas/ALV::

    from core.rpa.sap_gui import SapGui

    sap = SapGui()
    sap.conectar("PRD - Produção")                # nome da entrada no SAP Logon
    sap.login("100", "USUARIO", "SENHA")          # ou SAP_GUI_* no .env
    sap.abrir_transacao("XK03")
    sap.preencher("wnd[1]/usr/ctxtRF02K-LIFNR", "100123")
    sap.enter()
    print(sap.ler("wnd[0]/usr/txtLFA1-NAME1"))
    sap.verificar_status()                        # levanta erro se a barra estiver vermelha

Requisitos: Windows, SAP GUI com *scripting* habilitado no servidor
(``sapgui/user_scripting = TRUE``) e no cliente, e ``pywin32``
(``pip install "capivara-rpa[sapgui]"``). Use o gravador de scripts do SAP GUI
para descobrir os IDs dos campos (``wnd[0]/usr/...``).
"""

from __future__ import annotations

import sys
import time
from pathlib import Path
from typing import Any

from loguru import logger

from core.tratador import ErroRPA
from settings.parametros import (
    SAP_GUI_CONEXAO,
    SAP_GUI_IDIOMA,
    SAP_GUI_MANDANTE,
    SAP_GUI_SENHA,
    SAP_GUI_USUARIO,
)

# Teclas virtuais do SAP GUI (sendVKey)
TECLAS = {
    "enter": 0,
    "f1": 1,
    "f2": 2,
    "voltar": 3,
    "f3": 3,
    "f4": 4,
    "f5": 5,
    "f6": 6,
    "f7": 7,
    "executar": 8,
    "f8": 8,
    "f9": 9,
    "f10": 10,
    "salvar": 11,
    "ctrl+s": 11,
    "f12": 12,
    "cancelar": 12,
    "shift+f1": 13,
    "shift+f2": 14,
    "sair": 15,
    "shift+f3": 15,
    "shift+f4": 16,
    "shift+f5": 17,
    "shift+f6": 18,
    "shift+f7": 19,
    "shift+f8": 20,
    "ctrl+f": 71,
    "pagina_acima": 81,
    "pagina_abaixo": 82,
}
TIPOS_STATUS = {"S": "sucesso", "W": "aviso", "E": "erro", "A": "cancelamento", "I": "informação", "": ""}


class SapGui:
    """Sessão do SAP GUI com comandos em português."""

    def __init__(self, sessao: Any = None, tempo_espera: float = 30.0) -> None:
        self.sessao = sessao
        self.conexao: Any = None
        self.tempo_espera = tempo_espera

    # --------------------------------------------------------------- conexão
    @staticmethod
    def _motor() -> Any:
        if sys.platform != "win32":
            raise ErroRPA("SAP GUI Scripting só funciona no Windows (com o SAP GUI instalado).")
        try:
            import win32com.client
        except ImportError as exc:  # pragma: no cover - depende do Windows
            raise ErroRPA('Instale o pywin32: pip install "capivara-rpa[sapgui]"') from exc
        try:
            sap_gui = win32com.client.GetObject("SAPGUI")
        except Exception as exc:  # noqa: BLE001  # pragma: no cover
            raise ErroRPA("Abra o SAP Logon antes de conectar (objeto SAPGUI não encontrado).") from exc
        motor = sap_gui.GetScriptingEngine
        if motor is None:  # pragma: no cover
            raise ErroRPA("Scripting do SAP GUI desabilitado (veja sapgui/user_scripting).")
        return motor

    def conectar(self, conexao: str | None = None, nova_sessao: bool = False) -> SapGui:
        """Usa a conexão aberta (ou abre ``conexao`` pelo nome no SAP Logon) e pega a sessão."""
        motor = self._motor()
        nome = conexao or SAP_GUI_CONEXAO
        if nome:
            existentes = [motor.Children(i) for i in range(motor.Children.Count)]
            self.conexao = next((c for c in existentes if getattr(c, "Description", "") == nome), None)
            if self.conexao is None:
                self.conexao = motor.OpenConnection(nome, True)
        elif motor.Children.Count:
            self.conexao = motor.Children(0)
        else:
            raise ErroRPA("Nenhuma conexão SAP aberta. Informe o nome da conexão do SAP Logon.")
        if nova_sessao:
            quantidade = self.conexao.Children.Count
            self.conexao.Children(0).CreateSession()
            fim = time.time() + self.tempo_espera
            while self.conexao.Children.Count <= quantidade and time.time() < fim:
                time.sleep(0.5)
            self.sessao = self.conexao.Children(self.conexao.Children.Count - 1)
        else:
            self.sessao = self.conexao.Children(0)
        logger.success(f"SAP GUI conectado ({nome or 'conexão aberta'}).")
        return self

    def _sessao(self) -> Any:
        if self.sessao is None:
            raise ErroRPA("SAP GUI não conectado. Chame conectar() antes.")
        return self.sessao

    def elemento(self, id_campo: str) -> Any:
        """Objeto do SAP GUI pelo ID (``wnd[0]/usr/txtCAMPO``); erro claro se não existir."""
        sessao = self._sessao()
        try:
            objeto = sessao.findById(id_campo, False)
        except Exception as exc:  # noqa: BLE001
            raise ErroRPA(f"SAP GUI: elemento não encontrado: {id_campo}") from exc
        if objeto is None:
            raise ErroRPA(f"SAP GUI: elemento não encontrado: {id_campo}")
        return objeto

    def existe(self, id_campo: str) -> bool:
        sessao = self._sessao()
        try:
            return sessao.findById(id_campo, False) is not None
        except Exception:  # noqa: BLE001
            return False

    def aguardar(self, tempo_max: float | None = None) -> None:
        """Espera o SAP terminar de processar (``session.Busy``)."""
        fim = time.time() + (tempo_max or self.tempo_espera)
        while getattr(self._sessao(), "Busy", False):
            if time.time() > fim:
                raise ErroRPA("SAP GUI continuou ocupado além do tempo limite.")
            time.sleep(0.2)

    # ------------------------------------------------------------- login
    def login(
        self,
        mandante: str | None = None,
        usuario: str | None = None,
        senha: str | None = None,
        idioma: str | None = None,
    ) -> None:
        """Preenche a tela de logon e entra (mandante, usuário, senha, idioma)."""
        usuario = usuario or SAP_GUI_USUARIO
        senha = senha or SAP_GUI_SENHA
        if not usuario or not senha:
            raise ErroRPA("Informe usuário e senha do SAP (ou SAP_GUI_USUARIO/SAP_GUI_SENHA).")
        mandante = mandante or SAP_GUI_MANDANTE
        if mandante:
            self.preencher("wnd[0]/usr/txtRSYST-MANDT", mandante, logar=False)
        self.preencher("wnd[0]/usr/txtRSYST-BNAME", usuario, logar=False)
        self.preencher("wnd[0]/usr/pwdRSYST-BCODE", senha, logar=False)
        idioma = idioma or SAP_GUI_IDIOMA
        if idioma:
            self.preencher("wnd[0]/usr/txtRSYST-LANGU", idioma, logar=False)
        self.enter()
        if self.existe("wnd[1]/usr/radMULTI_LOGON_OPT2"):  # já logado em outro lugar
            self.selecionar("wnd[1]/usr/radMULTI_LOGON_OPT2")
            self.enter(janela=1)
        status = self.ler_status()
        if status["tipo"] in {"E", "A"}:
            raise ErroRPA(f"SAP GUI: login recusado — {status['texto']}")
        logger.success(f"SAP GUI: login de {usuario} realizado.")

    def logoff(self) -> None:
        self.abrir_transacao("/nex", direto=True)
        logger.info("SAP GUI: logoff.")

    # ---------------------------------------------------------- navegação
    def abrir_transacao(self, transacao: str, direto: bool = False) -> None:
        """Abre uma transação (``/n`` automático: ``XK03``, ``ME23N``, ``FB03``…)."""
        codigo = transacao if direto or transacao.startswith("/") else f"/n{transacao}"
        self.preencher("wnd[0]/tbar[0]/okcd", codigo, logar=False)
        self.enter()
        logger.info(f"SAP GUI: transação {transacao}")

    def tecla(self, tecla: str | int, janela: int = 0) -> None:
        """Envia uma tecla virtual (``'enter'``, ``'f8'``/``'executar'``, ``'salvar'``, ``'voltar'``…)."""
        codigo = tecla if isinstance(tecla, int) else TECLAS.get(str(tecla).lower())
        if codigo is None:
            raise ErroRPA(f"Tecla desconhecida no SAP GUI: {tecla}")
        self.elemento(f"wnd[{janela}]").sendVKey(codigo)
        self.aguardar()

    def enter(self, janela: int = 0) -> None:
        self.tecla("enter", janela)

    def executar(self) -> None:
        """F8 (executar relatório)."""
        self.tecla("executar")

    def salvar(self) -> None:
        """Ctrl+S."""
        self.tecla("salvar")

    def voltar(self) -> None:
        """F3."""
        self.tecla("voltar")

    # ------------------------------------------------------------- campos
    def preencher(self, id_campo: str, valor: Any, logar: bool = True) -> None:
        """Escreve num campo de texto (``.text``)."""
        self.elemento(id_campo).text = "" if valor is None else str(valor)
        if logar:
            logger.info(f"SAP GUI: preenchido {id_campo}")

    def preencher_varios(self, campos: dict[str, Any]) -> None:
        """Preenche vários campos ``{id: valor}`` (``bool`` marca checkbox)."""
        for id_campo, valor in campos.items():
            if isinstance(valor, bool):
                self.marcar(id_campo, valor)
            else:
                self.preencher(id_campo, valor, logar=False)
        logger.info(f"SAP GUI: {len(campos)} campo(s) preenchido(s).")

    def ler(self, id_campo: str) -> str:
        """Texto de um campo/rótulo."""
        return str(self.elemento(id_campo).text or "").strip()

    def clicar(self, id_campo: str) -> None:
        """Pressiona um botão (``.press()``)."""
        self.elemento(id_campo).press()
        self.aguardar()
        logger.info(f"SAP GUI: clique em {id_campo}")

    def marcar(self, id_campo: str, marcado: bool = True) -> None:
        """Marca/desmarca checkbox (``.selected``)."""
        self.elemento(id_campo).selected = bool(marcado)

    def selecionar(self, id_campo: str) -> None:
        """Seleciona aba, botão de rádio ou item de menu (``.select()``)."""
        self.elemento(id_campo).select()
        self.aguardar()

    def selecionar_combo(self, id_campo: str, chave: str) -> None:
        """Escolhe a opção de um combo pela chave (``.key``)."""
        self.elemento(id_campo).key = str(chave)

    def focar(self, id_campo: str) -> None:
        self.elemento(id_campo).setFocus()

    def menu(self, caminho_menu: str) -> None:
        """Abre item de menu pelo ID (ex.: ``wnd[0]/mbar/menu[0]/menu[3]``)."""
        self.selecionar(caminho_menu)

    # --------------------------------------------------------- mensagens
    def ler_status(self) -> dict[str, str]:
        """Barra de status: ``{'tipo': 'S'|'W'|'E'|'A'|'I'|'', 'descricao', 'texto'}``."""
        barra = self.elemento("wnd[0]/sbar")
        tipo = str(getattr(barra, "MessageType", "") or "")
        return {"tipo": tipo, "descricao": TIPOS_STATUS.get(tipo, tipo), "texto": str(barra.Text or "").strip()}

    def verificar_status(self, aceitar_aviso: bool = True) -> dict[str, str]:
        """Levanta ``ErroRPA`` se a barra mostrar erro (ou aviso, com ``aceitar_aviso=False``)."""
        status = self.ler_status()
        proibidos = {"E", "A"} if aceitar_aviso else {"E", "A", "W"}
        if status["tipo"] in proibidos:
            raise ErroRPA(f"SAP GUI: {status['descricao']} — {status['texto']}")
        return status

    def janela_aberta(self, janela: int = 1) -> bool:
        """Diz se há um pop-up (``wnd[1]``, ``wnd[2]``…)."""
        return self.existe(f"wnd[{janela}]")

    def texto_popup(self, janela: int = 1) -> str:
        """Título + texto de um pop-up de mensagem."""
        titulo = str(getattr(self.elemento(f"wnd[{janela}]"), "Text", "") or "")
        partes = [titulo]
        for id_texto in (f"wnd[{janela}]/usr/txtMESSTXT1", f"wnd[{janela}]/usr/txtMESSTXT2"):
            if self.existe(id_texto):
                partes.append(self.ler(id_texto))
        return " ".join(p for p in partes if p).strip()

    def fechar_popups(self, maximo: int = 5) -> int:
        """Fecha pop-ups abertos com Enter (confirmações e avisos). Devolve quantos fechou."""
        fechados = 0
        while fechados < maximo and self.janela_aberta(1):
            self.enter(janela=1)
            fechados += 1
        return fechados

    # ------------------------------------------------------------ tabelas
    def ler_grid(self, id_grid: str, colunas: list[str] | None = None, limite: int | None = None) -> list[dict[str, str]]:
        """Lê um ALV Grid (``GuiGridView``, ex.: ``wnd[0]/usr/cntlGRID1/shellcont/shell``).

        Devolve uma lista de dicts ``{coluna: valor}``. Rola o grid para carregar
        todas as linhas.
        """
        grid = self.elemento(id_grid)
        nomes = colunas or [str(grid.ColumnOrder(i)) for i in range(grid.ColumnCount)]
        total = int(grid.RowCount) if limite is None else min(int(grid.RowCount), limite)
        visiveis = max(int(getattr(grid, "VisibleRowCount", 0) or 0), 1)
        linhas = []
        for linha in range(total):
            if linha % visiveis == 0:
                grid.firstVisibleRow = linha  # força o SAP a carregar o bloco
            linhas.append({col: str(grid.GetCellValue(linha, col) or "").strip() for col in nomes})
        logger.info(f"SAP GUI: {len(linhas)} linha(s) lidas do grid.")
        return linhas

    def ler_tabela(self, id_tabela: str, limite: int | None = None) -> list[list[str]]:
        """Lê um Table Control (``GuiTableControl``) como lista de linhas."""
        tabela = self.elemento(id_tabela)
        total_linhas = int(tabela.RowCount) if limite is None else min(int(tabela.RowCount), limite)
        linhas = []
        for linha in range(total_linhas):
            valores = []
            for coluna in range(int(tabela.Columns.Count)):
                try:
                    valores.append(str(tabela.GetCell(linha, coluna).Text or "").strip())
                except Exception:  # noqa: BLE001 — célula fora da área visível
                    valores.append("")
            if any(valores):
                linhas.append(valores)
        return linhas

    def selecionar_linha_grid(self, id_grid: str, linha: int) -> None:
        grid = self.elemento(id_grid)
        grid.currentCellRow = int(linha)
        grid.selectedRows = str(linha)

    def duplo_clique_grid(self, id_grid: str, linha: int, coluna: str) -> None:
        grid = self.elemento(id_grid)
        grid.setCurrentCell(int(linha), coluna)
        grid.doubleClickCurrentCell()
        self.aguardar()

    # ------------------------------------------------------------- tela
    def capturar_tela(self, destino: str | Path, janela: int = 0) -> Path:
        """Salva um print da janela do SAP (``HardCopy``)."""
        caminho = Path(destino).resolve()
        caminho.parent.mkdir(parents=True, exist_ok=True)
        self.elemento(f"wnd[{janela}]").HardCopy(str(caminho), 1)
        logger.success(f"SAP GUI: tela salva em {caminho}")
        return caminho

    def titulo(self, janela: int = 0) -> str:
        return str(getattr(self.elemento(f"wnd[{janela}]"), "Text", "") or "")

    def transacao_atual(self) -> str:
        return str(getattr(self._sessao().Info, "Transaction", "") or "")

    def maximizar(self) -> None:
        self.elemento("wnd[0]").maximize()

    def fechar_sessao(self) -> None:
        """Fecha esta sessão (janela) do SAP GUI."""
        if self.conexao is not None and self.sessao is not None:
            self.conexao.CloseSession(self.sessao.Id)
            logger.info("SAP GUI: sessão fechada.")
        self.sessao = None
