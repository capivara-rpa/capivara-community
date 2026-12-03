"""Testes dos comandos novos de texto, validação e navegador (sem abrir o Chrome)."""

from datetime import date

import pytest

from core.rpa import texto, validacao
from core.tratador import ErroRPA

FRASE = (
    "CPF 123.456.789-09, CNPJ 12.345.678/0001-90, CEP 01310-100, tel (11) 98765-4321 "
    "ou +55 11 3333-4444, em 03/12/2026 e 2026-12-31, total R$ 1.234,56 e frete R$ 10,00"
)


# ------------------------------------------------------------------ texto
def test_extracoes_brasileiras():
    assert texto.extrair_cpfs(FRASE) == ["12345678909"]
    assert texto.extrair_cpfs(FRASE, apenas_digitos=False) == ["123.456.789-09"]
    assert texto.extrair_cnpjs(FRASE) == ["12345678000190"]
    assert texto.extrair_ceps(FRASE) == ["01310100"]
    assert texto.extrair_telefones(FRASE) == ["11987654321", "1133334444"]
    assert texto.extrair_datas(FRASE) == ["03/12/2026", "2026-12-31"]
    assert texto.extrair_valores_monetarios(FRASE) == [1234.56, 10.0]


def test_extrair_trechos():
    assert texto.extrair_entre("Pedido: 123; Pedido: 456;", "Pedido:", ";") == "123"
    assert texto.extrair_entre("Pedido: 123; Pedido: 456;", "Pedido:", ";", todos=True) == ["123", "456"]
    assert texto.extrair_entre("sem marcador", "[", "]") is None
    assert texto.extrair_apos("Nome: ACME\nCNPJ: 123", "Nome:") == "ACME"
    assert texto.extrair_apos("abc", "x") is None


def test_limpezas_e_formatos():
    assert texto.remover_html("<p>Olá &amp; <b>tchau</b></p>") == "Olá & tchau"
    assert texto.remover_caracteres_especiais("Ação #1 (ok)!") == "Ação 1 ok"
    assert texto.apenas_letras("R2-D2 é robô") == "RD é robô"
    assert texto.preencher_esquerda(42, 6) == "000042"
    assert texto.preencher_direita("AB", 4, ".") == "AB.."
    assert texto.campo_posicional("João da Silva", 8) == "JOAO DA "
    assert texto.campo_posicional("R$ 12,34", 6, numerico=True) == "001234"
    assert texto.para_snake_case("Valor Total do Pedido") == "valor_total_do_pedido"
    assert texto.para_snake_case("valorTotal") == "valor_total"
    assert texto.para_camel_case("Data de Emissão") == "dataDeEmissao"
    assert texto.iniciais("Arthur de Faria Santos") == "AS"
    assert texto.iniciais("Ana", 2) == "A"
    assert texto.contar_ocorrencias("Banana", "an") == 2
    assert texto.contem_algum("Pagamento APROVADO", ["aprovado", "pago"])
    assert texto.contem_algum("Situação: emissão", ["EMISSAO"])
    assert texto.quebrar_linhas("a b c d", 3) == ["a b", "c d"]
    assert texto.mascarar_texto("12345678900") == "*******8900"
    assert texto.mascarar_texto("123", 4) == "***"
    assert texto.mascarar_documento("123.456.789-09") == "***.456.789-**"
    assert texto.mascarar_documento("12345678000190") == "12.***.***/0001-**"


# -------------------------------------------------------------- validacao
def _dv_mod11_pesos_2_a_9(numero: str) -> int:
    soma = sum(int(d) * (2 + i % 8) for i, d in enumerate(reversed(numero)))
    resto = soma % 11
    return 0 if resto < 2 else 11 - resto


def test_pis_placa_renavam_cartao():
    base = "1204567890"
    pesos = [3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    resto = sum(int(d) * p for d, p in zip(base, pesos, strict=True)) % 11
    pis = base + str(0 if resto < 2 else 11 - resto)
    assert validacao.validar_pis(pis) and not validacao.validar_pis(pis[:-1] + "0" if pis[-1] != "0" else pis[:-1] + "1")
    assert validacao.formatar_pis(pis) == f"{pis[:3]}.{pis[3:8]}.{pis[8:10]}-{pis[10]}"
    assert not validacao.validar_pis("11111111111")

    assert validacao.validar_placa("abc-1234") and validacao.validar_placa("BRA2E19")
    assert not validacao.validar_placa("AB12345")
    assert validacao.formatar_placa("abc1234") == "ABC-1234"
    assert validacao.placa_para_mercosul("ABC-1234") == "ABC1C34"
    with pytest.raises(ErroRPA):
        validacao.formatar_placa("X")

    corpo = "6396719041"
    soma = sum(int(d) * p for d, p in zip(corpo[::-1], [2, 3, 4, 5, 6, 7, 8, 9, 2, 3], strict=True))
    dv = (soma * 10) % 11
    renavam = corpo + str(0 if dv == 10 else dv)
    assert validacao.validar_renavam(renavam)
    assert not validacao.validar_renavam(renavam[:-1] + str((int(renavam[-1]) + 1) % 10))

    assert validacao.validar_cartao_credito("4111 1111 1111 1111")
    assert not validacao.validar_cartao_credito("4111111111111112")
    assert validacao.bandeira_cartao("4111111111111111") == "visa"
    assert validacao.bandeira_cartao("5555555555554444") == "mastercard"
    assert validacao.bandeira_cartao("378282246310005") == "amex"
    assert validacao.bandeira_cartao("6362970000457013") == "elo"


def test_chave_nfe():
    sem_dv = "35" + "2612" + "12345678000190" + "55" + "001" + "000012345" + "1" + "87654321"
    chave = sem_dv + str(_dv_mod11_pesos_2_a_9(sem_dv))
    assert len(chave) == 44 and validacao.validar_chave_nfe(chave)
    assert not validacao.validar_chave_nfe(chave[:-1] + str((int(chave[-1]) + 1) % 10))
    dados = validacao.dados_chave_nfe(chave)
    assert dados["uf"] == "SP" and dados["ano_mes"] == "2026-12"
    assert dados["cnpj_emitente"] == "12345678000190" and dados["modelo_nome"] == "NF-e"
    assert dados["serie"] == "1" and dados["numero"] == "12345"
    assert validacao.formatar_chave_nfe(chave).count(" ") == 10
    with pytest.raises(ErroRPA):
        validacao.dados_chave_nfe("123")


def _boleto(banco="341", fator="1234", valor="0000012345", livre="1" * 25):
    sem_dv = banco + "9" + fator + valor + livre
    total = sum(int(c) * (2 + i % 8) for i, c in enumerate(reversed(sem_dv)))
    dv = 11 - total % 11
    dv = 1 if dv in (0, 10, 11) else dv
    codigo = sem_dv[:4] + str(dv) + sem_dv[4:]

    def mod10(numero):
        soma = 0
        for i, c in enumerate(reversed(numero)):
            v = int(c) * (2 if i % 2 == 0 else 1)
            soma += v // 10 + v % 10
        return (10 - soma % 10) % 10

    c1 = codigo[:4] + codigo[19:24]
    c2 = codigo[24:34]
    c3 = codigo[34:44]
    linha = c1 + str(mod10(c1)) + c2 + str(mod10(c2)) + c3 + str(mod10(c3)) + codigo[4] + codigo[5:19]
    return codigo, linha


def test_boleto_linha_e_codigo():
    codigo, linha = _boleto()
    assert len(linha) == 47 and validacao.validar_boleto(linha) and validacao.validar_boleto(codigo)
    errada = linha[:10] + str((int(linha[10]) + 1) % 10) + linha[11:]
    assert not validacao.validar_boleto(errada)
    assert not validacao.validar_boleto("123")
    dados = validacao.dados_boleto(linha, referencia=date(2001, 1, 1))
    assert dados["banco"] == "341" and dados["valor"] == 123.45 and dados["codigo_barras"] == codigo
    assert dados["vencimento"] == date(2001, 2, 22)  # 07/10/1997 + 1234 dias


def test_boleto_fator_do_novo_ciclo():
    _, linha = _boleto(fator="1000")
    assert validacao.dados_boleto(linha, referencia=date(2025, 3, 1))["vencimento"] == date(2025, 2, 22)


def test_url_uuid_pix_uf():
    assert validacao.validar_url("https://capivara.com/x?y=1")
    assert validacao.validar_url("http://localhost:8765")
    assert not validacao.validar_url("ftp://capivara.com") and not validacao.validar_url("capivara")
    assert not validacao.validar_url("http://capivara.com", exigir_https=True)
    assert validacao.validar_uuid("123e4567-e89b-12d3-a456-426614174000")
    assert not validacao.validar_uuid("123")
    assert validacao.tipo_chave_pix("fulano@capivara.com") == "email"
    assert validacao.tipo_chave_pix("+5511987654321") == "telefone"
    assert validacao.tipo_chave_pix("123e4567-e89b-12d3-a456-426614174000") == "aleatoria"
    assert validacao.tipo_chave_pix(validacao.gerar_cpf()) == "cpf"
    assert validacao.tipo_chave_pix(validacao.gerar_cnpj()) == "cnpj"
    assert validacao.tipo_chave_pix("nada") is None
    assert validacao.uf_por_codigo_ibge(3550308) == "SP" and validacao.uf_por_codigo_ibge("99") is None


# ----------------------------------------------------------------- navegador
class ElementoFalso:
    def __init__(self, texto="", attrs=None, tag="input", marcado=False, habilitado=True):
        self.text = texto
        self.attrs = attrs or {}
        self.tag_name = tag
        self.marcado = marcado
        self.habilitado = habilitado
        self.cliques = 0
        self.digitado = []

    def get_attribute(self, nome):
        return self.attrs.get(nome)

    def is_selected(self):
        return self.marcado

    def is_enabled(self):
        return self.habilitado

    def is_displayed(self):
        return True

    def click(self):
        self.cliques += 1
        self.marcado = not self.marcado

    def clear(self):
        self.digitado.clear()

    def send_keys(self, *teclas):
        self.digitado.extend(teclas)

    def value_of_css_property(self, nome):
        return {"display": "block"}.get(nome, "")


class DriverFalso:
    def __init__(self, elementos=None, retorno_js=None):
        self.scripts = []
        self.elementos = elementos or {}
        self.retorno_js = retorno_js or {}
        self.janela = None
        self.page_source = "<html>ok</html>"
        self.title = "Teste"

    def execute_script(self, script, *args):
        self.scripts.append((script, args))
        for trecho, valor in self.retorno_js.items():
            if trecho in script:
                return valor(len(self.scripts)) if callable(valor) else valor
        return None

    def find_element(self, by, valor):
        if valor not in self.elementos:
            from selenium.common.exceptions import NoSuchElementException

            raise NoSuchElementException(valor)
        item = self.elementos[valor]
        return item[0] if isinstance(item, list) else item

    def find_elements(self, by, valor):
        item = self.elementos.get(valor, [])
        return item if isinstance(item, list) else [item]

    def set_window_size(self, largura, altura):
        self.janela = (largura, altura)

    def forward(self):
        self.scripts.append(("forward", ()))

    def delete_all_cookies(self):
        self.scripts.append(("delete_all_cookies", ()))

    def print_page(self):
        import base64

        return base64.b64encode(b"%PDF-1.4 teste").decode()


@pytest.fixture
def navegador():
    pytest.importorskip("selenium")
    from core.rpa.browser import Navegador

    nav = Navegador(headless=True, tempo_espera=1, tempo_timeout=1)
    return nav


def _com_driver(nav, driver):
    nav._driver = driver
    return driver


def test_rolagens(navegador):
    driver = _com_driver(navegador, DriverFalso(retorno_js={"return {x:": {"x": 0, "y": 1400, "altura": 2000, "altura_janela": 600}}))
    navegador.rolar_para_topo()
    navegador.rolar_para_fim()
    navegador.rolar_para_baixo(300)
    navegador.rolar_para_cima(200)
    navegador.rolar_horizontal(-50)
    assert driver.scripts[0][0] == "window.scrollTo(0, 0)"
    assert "scrollHeight" in driver.scripts[1][0]
    assert [s[1] for s in driver.scripts[2:5]] == [(300,), (-200,), (-50,)]
    assert navegador.obter_posicao_rolagem() == {"x": 0, "y": 1400, "altura": 2000, "altura_janela": 600}
    assert navegador.chegou_ao_fim_da_pagina()


def test_rolar_ate_carregar_tudo_para_quando_altura_estabiliza(navegador, monkeypatch):
    alturas = iter([1000, 2000, 2000])
    driver = _com_driver(navegador, DriverFalso())
    driver.retorno_js = {"return {x:": lambda _n: {"x": 0, "y": 0, "altura": next(alturas), "altura_janela": 500}}
    monkeypatch.setattr("core.rpa.browser.time.sleep", lambda _s: None)
    assert navegador.rolar_ate_carregar_tudo(maximo_rolagens=10, pausa=0) == 3


def test_rolar_elemento_e_ate_texto(navegador):
    lista = ElementoFalso()
    driver = _com_driver(navegador, DriverFalso({"#lista": lista}))
    navegador.rolar_elemento("#lista", 100)
    navegador.rolar_elemento("#lista", para="fim")
    assert driver.scripts[0][1] == (lista, 100) and "scrollHeight" in driver.scripts[1][0]
    assert navegador.rolar_ate_texto("Total") is False


def test_janela_zoom_e_navegacao(navegador):
    driver = _com_driver(navegador, DriverFalso(retorno_js={"readyState": "complete"}))
    navegador.redimensionar_janela(390, 844)
    navegador.definir_zoom(80)
    navegador.avancar_pagina()
    navegador.limpar_cookies()
    navegador.atualizar_pagina(ignorar_cache=True)
    assert driver.janela == (390, 844)
    scripts = [s[0] for s in driver.scripts]
    assert "document.body.style.zoom = arguments[0]" in scripts and "forward" in scripts
    assert "delete_all_cookies" in scripts and "location.reload(true)" in scripts


def test_formulario_e_leituras(navegador):
    nome, aceite = ElementoFalso(tag="input"), ElementoFalso(tag="input", marcado=False)
    itens = [ElementoFalso("Um"), ElementoFalso(""), ElementoFalso("Dois")]
    links = [ElementoFalso("Site", {"href": "https://a.com"}), ElementoFalso("sem", {})]
    driver = _com_driver(navegador, DriverFalso({"#nome": nome, "#aceite": aceite, "li": itens, "a": links}))
    navegador.preencher_formulario({"#nome": "Ana", "#aceite": True})
    assert "Ana" in nome.digitado and aceite.marcado
    assert navegador.checkbox_marcado("#aceite")
    navegador.desmarcar_checkbox("#aceite")
    assert not aceite.marcado
    assert navegador.obter_textos("li") == ["Um", "Dois"]
    assert navegador.obter_links() == [{"texto": "Site", "url": "https://a.com"}]
    assert navegador.obter_atributos("a", "href") == ["https://a.com"]
    assert navegador.elemento_habilitado("#nome") and not navegador.elemento_habilitado("#nada")
    assert navegador.obter_estilo("#nome", "display") == "block"
    navegador.definir_valor_via_js("#nome", "123")
    assert driver.scripts[-1][1] == (nome, "123")
    assert navegador.remover_elemento("#nome") and not navegador.remover_elemento("#nada")


def test_storage_pdf_e_html(navegador, tmp_path, monkeypatch):
    monkeypatch.setattr("core.rpa.browser.PASTA_OUTPUT", tmp_path)
    driver = _com_driver(navegador, DriverFalso(retorno_js={"getItem": "valor"}))
    navegador.gravar_local_storage("filtro", {"uf": "SP"})
    assert driver.scripts[-1][1] == ("filtro", '{"uf": "SP"}')
    assert navegador.ler_local_storage("filtro") == "valor"
    pdf = navegador.salvar_pagina_pdf("relatorio")
    assert pdf.read_bytes().startswith(b"%PDF") and pdf.suffix == ".pdf"
    assert navegador.salvar_html("pagina").read_text(encoding="utf-8") == "<html>ok</html>"


def test_literal_xpath_com_aspas():
    pytest.importorskip("selenium")
    from core.rpa.browser import _literal_xpath

    assert _literal_xpath("Total") == "'Total'"
    assert _literal_xpath("D'Ávila") == '"D\'Ávila"'
    assert _literal_xpath("""a'b"c""") == "concat('a', \"'\", 'b\"c')"
