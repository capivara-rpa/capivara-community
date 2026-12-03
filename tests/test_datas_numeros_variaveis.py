"""Testes dos módulos datas, numeros e variaveis (funções puras)."""

from datetime import date, datetime
from decimal import Decimal

import pytest

from core.rpa import datas, numeros, variaveis
from core.tratador import ErroRPA


# ------------------------------------------------------------------ datas
@pytest.mark.parametrize(
    "texto,esperado",
    [
        ("31/12/2026", date(2026, 12, 31)),
        ("2026-12-31", date(2026, 12, 31)),
        ("31-12-2026", date(2026, 12, 31)),
        ("31.12.2026", date(2026, 12, 31)),
        ("20261231", date(2026, 12, 31)),
        ("2026-12-31T14:30:00Z", date(2026, 12, 31)),
        ("31/12/2026 14:30", date(2026, 12, 31)),
    ],
)
def test_para_data_formatos(texto, esperado):
    assert datas.para_data(texto) == esperado


def test_para_data_invalida_e_formato_explicito():
    with pytest.raises(ErroRPA, match="Não reconheci"):
        datas.para_data("ontem")
    with pytest.raises(ErroRPA, match="formato"):
        datas.para_data("2026-12-31", "%d/%m/%Y")
    assert datas.para_datetime("03/12/2026 10:05", "%d/%m/%Y %H:%M") == datetime(2026, 12, 3, 10, 5)


def test_somar_meses_e_anos_no_fim_do_mes():
    assert datas.adicionar_meses("31/01/2026", 1) == date(2026, 2, 28)
    assert datas.adicionar_meses("31/01/2028", 1) == date(2028, 2, 29)
    assert datas.adicionar_meses("15/01/2026", -2) == date(2025, 11, 15)
    assert datas.adicionar_anos("29/02/2028", 1) == date(2029, 2, 28)
    assert datas.adicionar_dias("2026-12-31", 1) == date(2027, 1, 1)
    assert datas.adicionar_horas("2026-12-03 23:00", 2) == datetime(2026, 12, 4, 1, 0)


def test_diferencas_e_vencimento():
    assert datas.diferenca_em_dias("01/12/2026", "03/12/2026") == 2
    assert datas.diferenca_em_meses("31/01/2026", "28/02/2026") == 1
    assert datas.diferenca_em_meses("15/01/2026", "14/03/2026") == 1
    assert datas.diferenca_em_meses("15/03/2026", "15/01/2026") == -2
    assert datas.diferenca_em_horas("2026-12-03 08:00", "2026-12-03 09:30") == 1.5
    assert datas.venceu("01/12/2026", referencia="03/12/2026")
    assert datas.dias_para_vencer("10/12/2026", referencia="03/12/2026") == 7
    assert datas.esta_entre("03/12/2026", "01/12/2026", "31/12/2026")


def test_calendario_e_nomes():
    assert datas.primeiro_dia_do_mes("15/02/2028") == date(2028, 2, 1)
    assert datas.ultimo_dia_do_mes("15/02/2028") == date(2028, 2, 29)
    assert datas.inicio_da_semana("03/12/2026") == date(2026, 11, 30)
    assert datas.fim_da_semana("03/12/2026") == date(2026, 12, 6)
    assert datas.nome_dia_semana("03/12/2026") == "quinta-feira"
    assert datas.nome_mes(3) == "março" and datas.nome_mes("2026-12-03") == "dezembro"
    assert datas.data_por_extenso("2026-12-03") == "3 de dezembro de 2026"
    assert datas.data_por_extenso("2026-12-03", com_dia_semana=True).startswith("quinta-feira, 3 de")
    assert datas.competencia("2026-12-03") == "12/2026"
    assert datas.competencia_anterior("2027-01-03") == "12/2026"
    assert datas.trimestre("2026-12-03") == 4
    assert len(datas.intervalo_de_datas("01/12/2026", "07/12/2026")) == 7
    assert datas.e_bissexto(2028) and not datas.e_bissexto(2026)
    with pytest.raises(ErroRPA):
        datas.nome_mes(13)


def test_dias_uteis_com_feriados_nacionais():
    assert datas.e_feriado("25/12/2026") and datas.e_feriado("2026-02-17")  # Natal e Carnaval
    assert datas.e_feriado("05/06/2026") is False
    assert datas.e_feriado("20/01/2026", feriados_extras=["20/01/2026"])  # São Sebastião (RJ)
    assert not datas.e_dia_util("05/12/2026")  # sábado
    assert datas.somar_dias_uteis("24/12/2026", 1) == date(2026, 12, 28)
    assert datas.somar_dias_uteis("28/12/2026", -1) == date(2026, 12, 24)
    assert datas.proximo_dia_util("31/12/2026") == date(2027, 1, 4)
    assert datas.dia_util_anterior("04/01/2027") == date(2026, 12, 31)
    assert datas.primeiro_dia_util_do_mes(2027, 1) == date(2027, 1, 4)
    assert datas.ultimo_dia_util_do_mes(2026, 10) == date(2026, 10, 30)
    assert datas.enesimo_dia_util_do_mes(5, 2026, 12) == date(2026, 12, 7)
    assert datas.contar_dias_uteis("01/12/2026", "31/12/2026") == 22
    assert date(2026, 4, 3) in datas.feriados_do_ano(2026)  # Sexta-feira Santa


def test_duracao_e_cronometro():
    assert datas.duracao_legivel(3723) == "1h 02min 03s"
    assert datas.duracao_legivel(95) == "1min 35s"
    assert datas.duracao_legivel(0.4) == "0s"
    assert datas.duracao_legivel(90061) == "1d 1h 01min 01s"
    with datas.cronometro("teste") as tempo:
        pass
    assert tempo["segundos"] >= 0
    assert len(datas.carimbo_arquivo()) == 15
    assert datas.formatar_data("2026-12-03", "%d/%m") == "03/12"
    assert datas.data_iso("03/12/2026") == "2026-12-03"


# ---------------------------------------------------------------- numeros
@pytest.mark.parametrize(
    "texto,esperado",
    [
        ("R$ 1.234,56", 1234.56),
        ("1,234.56", 1234.56),
        ("12,5%", 12.5),
        ("(1.000,00)", -1000.0),
        ("1.234.567", 1234567.0),
        ("-3,2", -3.2),
        ("0.5", 0.5),
        (10, 10.0),
        (Decimal("2.5"), 2.5),
        ("1.234", 1234.0),
    ],
)
def test_converter_numero(texto, esperado):
    assert numeros.converter_numero(texto) == esperado


def test_converter_numero_invalido():
    with pytest.raises(ErroRPA):
        numeros.converter_numero("abc")
    assert numeros.converter_numero("abc", padrao=0) == 0
    assert numeros.converter_inteiro("1.234,99") == 1234
    assert not numeros.e_numero(True) and numeros.e_numero("R$ 5")
    assert numeros.converter_decimal("10,005") == Decimal("10.01")


def test_formatacoes():
    assert numeros.formatar_numero(1234.5) == "1.234,50"
    assert numeros.formatar_numero(1234.5, 0) == "1.235"
    assert numeros.formatar_moeda(-1234.5) == "-R$ 1.234,50"
    assert numeros.formatar_percentual(0.1234) == "12,34%"
    assert numeros.formatar_percentual(12.5, 1, ja_em_porcentagem=True) == "12,5%"
    assert numeros.formatar_bytes(1536) == "1,5 KB" and numeros.formatar_bytes(10) == "10 B"
    assert numeros.formatar_numero_compacto(1500) == "1,5 mil"
    assert numeros.formatar_numero_compacto(2_000_000) == "2 mi"
    assert numeros.preencher_zeros(42, 5) == "00042"


def test_arredondamentos():
    assert numeros.arredondar(2.345) == 2.35  # round() daria 2.35/2.34 conforme o float
    assert numeros.arredondar(2.345, modo="bancario") == 2.34
    assert numeros.truncar(2.349) == 2.34
    assert numeros.limitar(150, 0, 100) == 100
    with pytest.raises(ErroRPA):
        numeros.arredondar(1, modo="estranho")


def test_calculos():
    assert numeros.calcular_percentual(25, 200) == 12.5
    assert numeros.calcular_percentual(1, 0) == 0.0
    assert numeros.aplicar_percentual(100, 10) == 110.0
    assert numeros.aplicar_percentual(100, -15) == 85.0
    assert numeros.valor_do_percentual(250, 10) == 25.0
    assert numeros.variacao_percentual(100, 120) == 20.0
    assert numeros.juros_simples(1000, 1, 12) == 1120.0
    assert numeros.juros_compostos(1000, 1, 12) == 1126.83
    assert numeros.valor_parcela(1000, 0, 4) == 250.0
    assert numeros.valor_parcela(1000, 2, 12) == 94.56
    assert numeros.somar(["1.234,56", 10, None, "R$ 0,44"]) == 1245.0
    assert numeros.media([1, 2, "3"]) == 2.0 and numeros.mediana([1, 9, 3]) == 3.0
    assert numeros.maior_e_menor(["10", 3, "7,5"]) == (10.0, 3.0)


def test_ratear_nao_perde_centavos():
    assert numeros.ratear(100, 3) == [33.34, 33.33, 33.33]
    assert sum(numeros.ratear(100, 3)) == pytest.approx(100)
    partes = numeros.ratear(1000, [1, 2, 3])
    assert partes == [166.67, 333.33, 500.0] and sum(partes) == pytest.approx(1000)
    with pytest.raises(ErroRPA):
        numeros.ratear(10, [])


@pytest.mark.parametrize(
    "numero,extenso",
    [
        (0, "zero"),
        (1, "um"),
        (16, "dezesseis"),
        (21, "vinte e um"),
        (100, "cem"),
        (101, "cento e um"),
        (1000, "mil"),
        (1001, "mil e um"),
        (1100, "mil e cem"),
        (1234, "mil duzentos e trinta e quatro"),
        (2_000_000, "dois milhões"),
        (-5, "menos cinco"),
    ],
)
def test_numero_por_extenso(numero, extenso):
    assert numeros.numero_por_extenso(numero) == extenso


def test_valor_por_extenso():
    assert numeros.valor_por_extenso(1234.56) == (
        "mil duzentos e trinta e quatro reais e cinquenta e seis centavos"
    )
    assert numeros.valor_por_extenso(1) == "um real"
    assert numeros.valor_por_extenso(0.01) == "um centavo"
    assert numeros.valor_por_extenso(1_000_000) == "um milhão de reais"
    assert numeros.valor_por_extenso(0) == "zero reais"


# --------------------------------------------------------------- variaveis
def test_vazios_e_padroes():
    assert all(variaveis.esta_vazio(v) for v in (None, "", "  ", [], {}, float("nan")))
    assert not variaveis.esta_vazio(0) and not variaveis.esta_vazio(False)
    assert variaveis.valor_ou_padrao("  ", "N/D") == "N/D"
    assert variaveis.primeiro_preenchido(None, "", "x", "y") == "x"


def test_conversoes_seguras():
    assert variaveis.para_inteiro("1.234") == 1234 and variaveis.para_inteiro("abc", None) is None
    assert variaveis.para_decimal("R$ 1.234,567", casas=2) == 1234.57
    assert variaveis.para_booleano("Sim") and variaveis.para_booleano("x")
    assert variaveis.para_booleano("Não") is False and variaveis.para_booleano("talvez", None) is None
    assert variaveis.para_texto(10.0) == "10" and variaveis.para_texto(None, "-") == "-"
    assert variaveis.para_lista("a, b ,") == ["a", "b"]
    assert variaveis.para_lista('["x", 1]') == ["x", 1]
    assert variaveis.para_lista(None) == [] and variaveis.para_lista(5) == [5]
    assert variaveis.ler_json("{ruim", {}) == {}
    assert '"ação"' in variaveis.para_json({"ação": date(2026, 12, 3)})
    assert variaveis.tipo_da_variavel({}) == "dicionário"


def test_caminhos():
    dados = {"cliente": {"enderecos": [{"cep": "01310100"}]}}
    assert variaveis.obter_valor(dados, "cliente.enderecos[0].cep") == "01310100"
    assert variaveis.obter_valor(dados, "cliente.enderecos[5].cep", "-") == "-"
    assert variaveis.obter_valor(dados, "nada.aqui") is None
    assert variaveis.definir_valor({}, "a.b[0].c", 1) == {"a": {"b": [{"c": 1}]}}


def test_definir_valor_cria_niveis():
    dados: dict = {}
    variaveis.definir_valor(dados, "pedido.cliente.nome", "Ana")
    variaveis.definir_valor(dados, "pedido.itens", [])
    variaveis.definir_valor(dados, "pedido.itens[0]", "caneta")
    assert dados == {"pedido": {"cliente": {"nome": "Ana"}, "itens": ["caneta"]}}


def test_achatar_desachatar_mesclar():
    dados = {"a": {"b": 1, "c": {"d": 2}}, "l": [1, {"x": 3}]}
    plano = variaveis.achatar_dicionario(dados)
    assert plano == {"a.b": 1, "a.c.d": 2, "l[0]": 1, "l[1].x": 3}
    assert variaveis.desachatar_dicionario({"a.b": 1, "a.c.d": 2}) == {"a": {"b": 1, "c": {"d": 2}}}
    mesclado = variaveis.mesclar_dicionarios({"a": {"b": 1, "c": 2}}, {"a": {"c": 3}, "z": 0})
    assert mesclado == {"a": {"b": 1, "c": 3}, "z": 0}
    assert variaveis.mesclar_dicionarios({"a": {"b": 1}}, {"a": {"c": 2}}, profundo=False) == {"a": {"c": 2}}


def test_operacoes_de_dicionario():
    d = {"a": 1, "b": None, "c": {"d": ""}, "e": [None, 2]}
    assert variaveis.remover_vazios(d) == {"a": 1, "e": [2]}
    assert variaveis.filtrar_chaves({"a": 1, "b": 2}, ["b", "x"]) == {"b": 2}
    assert variaveis.remover_chaves({"a": 1, "b": 2}, ["a"]) == {"b": 2}
    assert variaveis.renomear_chaves({"a": 1}, {"a": "z"}) == {"z": 1}
    assert variaveis.inverter_dicionario({"a": 1}) == {1: "a"}
    diff = variaveis.comparar_dicionarios({"a": 1, "b": 2}, {"a": 1, "b": 3, "c": 4})
    assert diff == {"adicionados": {"c": 4}, "removidos": {}, "alterados": {"b": (2, 3)}}


def test_listas():
    pedidos = [
        {"id": 1, "uf": "SP", "valor": "10,50"},
        {"id": 2, "uf": "RJ", "valor": 5},
        {"id": 3, "uf": "SP", "valor": None},
    ]
    assert variaveis.dividir_em_lotes(range(10), 4) == [[0, 1, 2, 3], [4, 5, 6, 7], [8, 9]]
    with pytest.raises(ErroRPA):
        variaveis.dividir_em_lotes([1], 0)
    assert variaveis.remover_duplicados([3, 1, 3, 2, 1]) == [3, 1, 2]
    assert [p["id"] for p in variaveis.remover_duplicados(pedidos, "uf")] == [1, 2]
    assert variaveis.achatar_lista([1, [2, [3, 4]], 5]) == [1, 2, 3, 4, 5]
    assert list(variaveis.agrupar_por(pedidos, "uf")) == ["SP", "RJ"]
    assert [p["id"] for p in variaveis.ordenar_por(pedidos, "uf")] == [2, 1, 3]
    assert [p["id"] for p in variaveis.ordenar_por(pedidos, "valor", decrescente=True)] == [1, 2, 3]
    assert [p["id"] for p in variaveis.ordenar_por(pedidos, "valor")] == [2, 1, 3]
    assert [p["id"] for p in variaveis.filtrar_por(pedidos, uf="SP")] == [1, 3]
    assert variaveis.contar_ocorrencias(pedidos, "uf") == {"SP": 2, "RJ": 1}
    assert variaveis.somar_campo(pedidos, "valor") == 15.5
    assert variaveis.extrair_campo(pedidos, "valor", ignorar_vazios=True) == ["10,50", 5]
    assert variaveis.diferenca_listas([1, 2, 3], [2]) == [1, 3]
    assert variaveis.intersecao_listas([1, 2, 2, 3], [2, 3, 4]) == [2, 3]
    assert variaveis.primeiro(pedidos, uf="RJ")["id"] == 2 and variaveis.ultimo([]) is None
    assert variaveis.zipar_para_dicionarios(["nome", "uf"], [["Ana", "SP"]]) == [{"nome": "Ana", "uf": "SP"}]
