"""Integração com a extensão TrackTab (gravador de elementos/XPath).

O TrackTab (pasta ``tracktab/`` na raiz do projeto) é uma extensão de navegador
que captura elementos de qualquer página e exporta um JSON com três variações
de seletor por elemento. Este módulo lê esse arquivo e entrega os seletores
prontos para usar com o :class:`core.rpa.browser.Navegador`.

Fluxo típico::

    from core.rpa import tracktab

    elementos = tracktab.carregar("data/input/tracktab.json")
    navegador.clicar_elemento(elementos["Botão Entrar"].relativo)

    # ou apenas os seletores, por nome
    seletores = tracktab.seletores("data/input/tracktab.json")
    navegador.escrever_texto(seletores["Input E-mail"], "eu@exemplo.com")
"""

from __future__ import annotations

import csv
import json
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from loguru import logger

from core.tratador import ErroRPA

TIPOS = {
    "relativo": "relativo",
    "relative": "relativo",
    "custom": "custom",
    "completo": "completo",
    "full": "completo",
}


@dataclass(frozen=True)
class Elemento:
    """Um elemento capturado pelo TrackTab, com seus três seletores."""

    nome: str
    tag: str
    texto: str
    completo: str
    relativo: str
    custom: str

    @property
    def seletor(self) -> str:
        """Melhor seletor disponível (relativo → custom → completo)."""
        return self.relativo or self.custom or self.completo

    @property
    def alternativas(self) -> list[str]:
        """Os seletores capturados, sem repetição (relativo → custom → completo).

        Passe o próprio elemento (ou esta lista) ao navegador: se o primeiro quebrar,
        ele tenta os outros e avisa no log/Monitor qual funcionou.
        """
        unicos: list[str] = []
        for seletor in (self.relativo, self.custom, self.completo):
            if seletor and seletor not in unicos:
                unicos.append(seletor)
        return unicos

    def __str__(self) -> str:
        return f"{self.nome} ({self.seletor})"


def _ler_export(caminho: str | Path) -> dict:
    arquivo = Path(caminho)
    if not arquivo.is_file():
        raise ErroRPA(f"Export do TrackTab não encontrado: {arquivo}")
    try:
        return json.loads(arquivo.read_text(encoding="utf-8"))
    except json.JSONDecodeError as erro:
        raise ErroRPA(f"JSON inválido em {arquivo}: {erro}") from erro


def carregar(caminho: str | Path) -> dict[str, Elemento]:
    """Lê um export do TrackTab e devolve ``{nome: Elemento}``."""
    dados = _ler_export(caminho)
    elementos: dict[str, Elemento] = {}
    for item in dados.get("elements", []):
        elemento = Elemento(
            nome=item.get("name") or item.get("tag") or "elemento",
            tag=item.get("tag", ""),
            texto=item.get("text", ""),
            completo=item.get("fullXpath", ""),
            relativo=item.get("relativeXpath", ""),
            custom=item.get("customPath", ""),
        )
        elementos[elemento.nome] = elemento

    logger.success(
        f"TrackTab: {len(elementos)} elemento(s) carregado(s) de {Path(caminho).name}"
    )
    return elementos


def seletores(caminho: str | Path, tipo: str = "relativo") -> dict[str, str]:
    """Devolve ``{nome: seletor}`` usando o tipo pedido.

    ``tipo`` aceita ``relativo`` (padrão), ``custom`` ou ``completo``.
    """
    chave = TIPOS.get(tipo)
    if chave is None:
        raise ErroRPA(
            f"Tipo de seletor inválido: {tipo!r}. Use: {', '.join(sorted(TIPOS))}."
        )
    return {
        nome: getattr(elemento, chave)
        for nome, elemento in carregar(caminho).items()
    }


def _validar_tipo(tipo: str) -> str:
    chave = TIPOS.get(tipo)
    if chave is None:
        raise ErroRPA(f"Tipo de seletor inválido: {tipo!r}. Use: {', '.join(sorted(TIPOS))}.")
    return chave


def obter(caminho: str | Path, nome: str, tipo: str = "relativo") -> str:
    """Retorna o seletor de um elemento pelo nome exato."""
    chave = _validar_tipo(tipo)
    elementos = carregar(caminho)
    elemento = elementos.get(nome)
    if elemento is None:
        raise ErroRPA(f"Elemento '{nome}' não encontrado no TrackTab.")
    return getattr(elemento, chave)


def buscar(
    caminho: str | Path,
    nome_contem: str,
    tipo: str = "relativo",
) -> dict[str, str]:
    """Busca elementos cujo nome contenha o texto (sem diferenciar maiúsculas)."""
    chave = _validar_tipo(tipo)
    alvo = nome_contem.lower()
    encontrados = {
        nome: getattr(elemento, chave)
        for nome, elemento in carregar(caminho).items()
        if alvo in nome.lower()
    }
    logger.info(f"TrackTab: {len(encontrados)} elemento(s) casaram com '{nome_contem}'.")
    return encontrados


def listar_nomes(caminho: str | Path) -> list[str]:
    """Lista os nomes dos elementos capturados."""
    return list(carregar(caminho))


def para_lista(caminho: str | Path) -> list[dict[str, Any]]:
    """Converte o export em uma lista de dicionários (pronta para DataFrame/CSV)."""
    return [
        {
            "nome": elemento.nome,
            "tag": elemento.tag,
            "texto": elemento.texto,
            "relativo": elemento.relativo,
            "custom": elemento.custom,
            "completo": elemento.completo,
        }
        for elemento in carregar(caminho).values()
    ]


def exportar_csv(
    caminho_export: str | Path,
    caminho_csv: str | Path,
    tipo: str = "relativo",
) -> Path:
    """Exporta ``nome`` e o seletor escolhido para um CSV."""
    chave = _validar_tipo(tipo)
    caminho_csv = Path(caminho_csv)
    caminho_csv.parent.mkdir(parents=True, exist_ok=True)
    with caminho_csv.open("w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=["nome", "seletor"])
        escritor.writeheader()
        for nome, elemento in carregar(caminho_export).items():
            escritor.writerow({"nome": nome, "seletor": getattr(elemento, chave)})
    logger.success(f"TrackTab exportado para CSV: {caminho_csv}")
    return caminho_csv


def resumo(caminho: str | Path) -> dict[str, Any]:
    """Resumo do export: total, tags e quantos elementos têm cada seletor."""
    elementos = carregar(caminho)
    dados = {
        "total": len(elementos),
        "tags": dict(Counter(elemento.tag for elemento in elementos.values())),
        "com_relativo": sum(1 for elemento in elementos.values() if elemento.relativo),
        "com_custom": sum(1 for elemento in elementos.values() if elemento.custom),
        "com_completo": sum(1 for elemento in elementos.values() if elemento.completo),
    }
    logger.info(f"TrackTab: resumo {dados['total']} elemento(s).")
    return dados


def combinar(*caminhos: str | Path) -> dict[str, Elemento]:
    """Junta vários exports do TrackTab em um único dicionário."""
    if not caminhos:
        raise ErroRPA("Informe ao menos um export do TrackTab.")
    combinados: dict[str, Elemento] = {}
    for caminho in caminhos:
        combinados.update(carregar(caminho))
    logger.success(f"TrackTab: {len(combinados)} elemento(s) combinados.")
    return combinados


# --------------------------------------------------------------------------- gerar robô

_CAMPOS_DE_TEXTO = {"input", "textarea"}
_PALAVRAS_SENHA = ("senha", "password", "passwd", "pin")


def _identificador(texto: str, padrao: str = "elemento") -> str:
    """'E-mail do usuário' -> 'e_mail_do_usuario' (seguro para Python)."""
    import re
    import unicodedata

    sem_acento = unicodedata.normalize("NFKD", str(texto or "")).encode("ascii", "ignore").decode()
    limpo = re.sub(r"[^a-zA-Z0-9]+", "_", sem_acento).strip("_").lower()[:40].strip("_")
    if not limpo:
        limpo = padrao
    return f"_{limpo}" if limpo[0].isdigit() else limpo


def _linha_segura(texto: str) -> str:
    return " ".join(str(texto or "").split())[:80]


def montar_robo(dados: dict[str, Any], nome: str | None = None) -> dict[str, str]:
    """Monta os arquivos de um robô a partir de um export da Capivara Captura.

    Devolve ``{"rpa.json": ..., "main.py": ..., "README.md": ...}``. A ordem dos
    elementos é a ordem da captura: campos (``input``/``textarea``) viram
    ``escrever_texto`` com o valor vindo de ``entrada``; ``select`` vira
    ``selecionar_opcao``; o resto vira ``clicar_elemento``. Campos de senha leem o
    valor do cofre da Lagoa (``agente.asset``), nunca do código.
    """
    itens = [e for e in (dados or {}).get("elements") or [] if isinstance(e, dict)]
    itens = [e for e in itens if e.get("relativeXpath") or e.get("customPath") or e.get("fullXpath")]
    if not itens:
        raise ErroRPA("A captura não tem elementos com seletor.")
    pagina = str(dados.get("page") or "").strip()
    titulo = _linha_segura(dados.get("title") or "") or "página capturada"
    robo = _identificador(nome or dados.get("title") or "robo_capturado", "robo_capturado").strip("_")
    robo = robo or "robo_capturado"

    constantes: list[str] = []
    passos: list[str] = []
    campos: list[str] = []
    segredos: list[str] = []
    usados: Counter[str] = Counter()
    for item in itens:
        rotulo = _linha_segura(item.get("name") or item.get("text") or item.get("tag") or "elemento")
        base = _identificador(rotulo)
        usados[base] += 1
        chave = base if usados[base] == 1 else f"{base}_{usados[base]}"
        constante = f"SEL_{chave.lstrip('_').upper()}"
        alternativas = list(
            dict.fromkeys(
                s for s in (item.get("relativeXpath"), item.get("customPath"), item.get("fullXpath")) if s
            )
        )
        # Com mais de um seletor, vira lista: se o 1º quebrar, o navegador tenta os outros.
        seletor = alternativas if len(alternativas) > 1 else alternativas[0]
        constantes.append(f"{constante} = {seletor!r}  # {item.get('tag') or '?'} · {rotulo}")
        tag = str(item.get("tag") or "").lower()
        if tag in _CAMPOS_DE_TEXTO and any(p in chave for p in _PALAVRAS_SENHA):
            asset = f"{robo}_{chave.lstrip('_')}"
            segredos.append(asset)
            passos.append(
                f"    navegador.escrever_texto({constante}, agente.asset({asset!r}) if agente else \"\", "
                f"descricao={rotulo!r})"
            )
        elif tag in _CAMPOS_DE_TEXTO:
            campos.append(chave)
            passos.append(
                f"    navegador.escrever_texto({constante}, str(dados.get({chave!r}, \"\")), "
                f"descricao={rotulo!r})"
            )
        elif tag == "select":
            campos.append(chave)
            passos.append(
                f"    navegador.selecionar_opcao({constante}, texto=str(dados.get({chave!r}, \"\")))"
            )
        else:
            passos.append(f"    navegador.clicar_elemento({constante}, descricao={rotulo!r})")

    titulo_doc = titulo.replace("\\", "/").replace('"', "'")
    exemplo = ", ".join(f"{c!r}: \"...\"" for c in campos)
    main = f'''"""Robô gerado pela Capivara Captura a partir de: {titulo_doc}.

Revise os passos, ajuste as esperas se a página for lenta e publique na Lagoa.
Os valores dos campos chegam em ``entrada`` (webhook, API, gatilho ou fila); as
senhas vêm do cofre da Lagoa.
"""

from loguru import logger

URL = {pagina!r}

# Seletores capturados (relativo → custom → completo). Listas = alternativas: se o 1º
# quebrar, o navegador tenta os outros e avisa no Monitor qual funcionou.
{chr(10).join(constantes)}


def rodar(navegador=None, agente=None, entrada=None, item=None):
    """Executa a sequência capturada.

    Exemplo de entrada: {{{exemplo}}}
    """
    dados = dict(entrada or {{}})
    if item is not None:
        dados.update(item.get("dados") or {{}})
    logger.info({"Abrindo " + titulo!r})
    navegador.abrir_url(URL)
{chr(10).join(passos)}
    logger.success("Sequência capturada concluída")
    return True
'''
    manifesto = {
        "nome": robo,
        "versao": "0.1.0",
        "descricao": f"Gerado da Capivara Captura: {titulo}",
        "entrada": "main.py",
        "funcao": "rodar",
        "usa_navegador": True,
    }
    leia = [
        f"# {robo}",
        "",
        f"Gerado pela Capivara Captura a partir de **{titulo}** ({pagina or 'sem URL'}).",
        "",
        f"- {len(itens)} passo(s) capturado(s).",
        f"- Campos lidos de `entrada`: {', '.join(f'`{c}`' for c in campos) or 'nenhum'}.",
        f"- Credenciais esperadas no cofre da Lagoa: {', '.join(f'`{s}`' for s in segredos) or 'nenhuma'}.",
        "",
        "Para publicar: compacte esta pasta em .zip e envie na aba **Automações** da Lagoa.",
    ]
    return {
        "rpa.json": json.dumps(manifesto, ensure_ascii=False, indent=2) + "\n",
        "main.py": main,
        "README.md": "\n".join(leia) + "\n",
    }


def zip_do_robo(arquivos: dict[str, str]) -> bytes:
    """Compacta os arquivos de :func:`montar_robo` num .zip pronto para a Lagoa."""
    import io
    import zipfile

    memoria = io.BytesIO()
    with zipfile.ZipFile(memoria, "w", zipfile.ZIP_DEFLATED) as zipado:
        for caminho, conteudo in arquivos.items():
            zipado.writestr(caminho, conteudo)
    return memoria.getvalue()


def gerar_robo(
    caminho_export: str | Path, destino: str | Path, nome: str | None = None
) -> Path:
    """Gera a pasta de um robô a partir de um export da Capivara Captura.

    Exemplo::

        from core.rpa import tracktab

        pasta = tracktab.gerar_robo("capivara-captura.json", "robos/", nome="emitir-nota")
    """
    arquivos = montar_robo(_ler_export(caminho_export), nome)
    pasta = Path(destino) / json.loads(arquivos["rpa.json"])["nome"]
    pasta.mkdir(parents=True, exist_ok=True)
    for caminho, conteudo in arquivos.items():
        (pasta / caminho).write_text(conteudo, encoding="utf-8")
    logger.success(f"Robô gerado em {pasta}")
    return pasta


__all__ = [
    "Elemento",
    "TIPOS",
    "carregar",
    "seletores",
    "obter",
    "buscar",
    "listar_nomes",
    "para_lista",
    "exportar_csv",
    "resumo",
    "combinar",
    "montar_robo",
    "zip_do_robo",
    "gerar_robo",
]
