"""Fiscal: consultas de CNPJ/CEP (APIs falsas em 127.0.0.1) e leitura de NF-e/NFS-e."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from core.rpa import fiscal
from core.tratador import ErroRPA

# ----------------------------------------------------------------------
# XMLs de exemplo (estrutura real, dados fictícios)
# ----------------------------------------------------------------------
CHAVE = "35261111222333000181550010000012341000012345"

NFE = f"""<?xml version="1.0" encoding="UTF-8"?>
<nfeProc xmlns="http://www.portalfiscal.inf.br/nfe" versao="4.00">
 <NFe><infNFe Id="NFe{CHAVE}" versao="4.00">
  <ide><cUF>35</cUF><natOp>Venda de mercadoria</natOp><mod>55</mod><serie>1</serie>
   <nNF>1234</nNF><dhEmi>2026-11-03T10:15:00-03:00</dhEmi><tpNF>1</tpNF><tpAmb>1</tpAmb></ide>
  <emit><CNPJ>11222333000181</CNPJ><xNome>Capivara Comércio Ltda</xNome><xFant>Capi</xFant>
   <enderEmit><xLgr>Rua das Capivaras</xLgr><nro>100</nro><xBairro>Centro</xBairro>
    <xMun>São Paulo</xMun><UF>SP</UF><CEP>01310100</CEP></enderEmit><IE>123456789</IE><CRT>1</CRT></emit>
  <dest><CPF>52998224725</CPF><xNome>Ana Souza</xNome><email>ana@exemplo.com</email>
   <enderDest><xLgr>Av. Brasil</xLgr><nro>5</nro><xBairro>Jardim</xBairro><xMun>Campinas</xMun>
    <UF>SP</UF><CEP>13010000</CEP></enderDest></dest>
  <det nItem="1"><prod><cProd>P1</cProd><cEAN>7891234567895</cEAN><xProd>Caneca Capivara</xProd>
    <NCM>69120000</NCM><CFOP>5102</CFOP><uCom>UN</uCom><qCom>2.0000</qCom><vUnCom>25.0000000000</vUnCom>
    <vProd>50.00</vProd></prod>
   <imposto><ICMS><ICMSSN102><orig>0</orig><CSOSN>102</CSOSN></ICMSSN102></ICMS>
    <PIS><PISOutr><CST>49</CST><vPIS>0.33</vPIS></PISOutr></PIS>
    <COFINS><COFINSOutr><CST>49</CST><vCOFINS>1.52</vCOFINS></COFINSOutr></COFINS></imposto></det>
  <det nItem="2"><prod><cProd>P2</cProd><cEAN>SEM GTIN</cEAN><xProd>Camiseta</xProd><NCM>61091000</NCM>
    <CFOP>5102</CFOP><uCom>UN</uCom><qCom>1.0000</qCom><vUnCom>80.00</vUnCom><vProd>80.00</vProd>
    <vDesc>10.00</vDesc></prod>
   <imposto><ICMS><ICMS00><orig>0</orig><CST>00</CST><vBC>70.00</vBC><pICMS>18.00</pICMS>
     <vICMS>12.60</vICMS></ICMS00></ICMS>
    <IPI><cEnq>999</cEnq><IPITrib><CST>50</CST><vIPI>3.50</vIPI></IPITrib></IPI></imposto>
   <infAdProd>Tamanho M</infAdProd></det>
  <total><ICMSTot><vBC>70.00</vBC><vICMS>12.60</vICMS><vBCST>0.00</vBCST><vST>0.00</vST>
   <vProd>130.00</vProd><vFrete>15.00</vFrete><vDesc>10.00</vDesc><vIPI>3.50</vIPI>
   <vPIS>0.33</vPIS><vCOFINS>1.52</vCOFINS><vNF>138.50</vNF></ICMSTot></total>
  <pag><detPag><tPag>17</tPag><vPag>138.50</vPag></detPag></pag>
  <infAdic><infCpl>Obrigado pela compra</infCpl></infAdic>
 </infNFe></NFe>
 <protNFe versao="4.00"><infProt><chNFe>{CHAVE}</chNFe><dhRecbto>2026-11-03T10:15:30-03:00</dhRecbto>
  <nProt>135260000000001</nProt><cStat>100</cStat><xMotivo>Autorizado o uso da NF-e</xMotivo></infProt>
 </protNFe>
</nfeProc>"""

NFCE_SEM_PROTOCOLO = """<NFe xmlns="http://www.portalfiscal.inf.br/nfe"><infNFe Id="NFe35261111222333000181650010000000071000000070">
 <ide><mod>65</mod><serie>1</serie><nNF>7</nNF><dhEmi>2026-11-04T08:00:00-03:00</dhEmi><tpNF>1</tpNF></ide>
 <emit><CNPJ>11222333000181</CNPJ><xNome>Capivara Comércio Ltda</xNome></emit>
 <det nItem="1"><prod><cProd>C</cProd><xProd>Café</xProd><qCom>1</qCom><vUnCom>6.5</vUnCom><vProd>6.50</vProd></prod>
  <imposto/></det>
 <total><ICMSTot><vProd>6.50</vProd><vNF>6.50</vNF></ICMSTot></total>
 <pag><detPag><tPag>01</tPag><vPag>6.50</vPag></detPag></pag>
</infNFe></NFe>"""

NFSE_NACIONAL = """<NFSe xmlns="http://www.sped.fazenda.gov.br/nfse" versao="1.00">
 <infNFSe Id="NFS35503082211222333000181000000000004226110000000001">
  <xLocEmi>São Paulo</xLocEmi><xLocPrestacao>São Paulo</xLocPrestacao><nNFSe>42</nNFSe>
  <dhProc>2026-11-05T14:00:00-03:00</dhProc>
  <emit><CNPJ>11222333000181</CNPJ><IM>998877</IM><xNome>Capivara Serviços Ltda</xNome>
   <email>fiscal@capivara.example</email></emit>
  <valores><vBC>1000.00</vBC><pAliqAplic>5.00</pAliqAplic><vISSQN>50.00</vISSQN>
   <vTotalRet>0.00</vTotalRet><vLiq>1000.00</vLiq></valores>
  <DPS versao="1.00"><infDPS Id="DPS1">
   <dhEmi>2026-11-05T13:59:00-03:00</dhEmi><dCompet>2026-11-05</dCompet>
   <prest><CNPJ>11222333000181</CNPJ></prest>
   <toma><CNPJ>00000000000191</CNPJ><xNome>Banco Cliente S.A.</xNome><email>nf@cliente.example</email></toma>
   <serv><cServ><cTribNac>010101</cTribNac><cTribMun>001</cTribMun>
    <xDescServ>Desenvolvimento de robô RPA</xDescServ></cServ></serv>
   <valores><vServPrest><vServ>1000.00</vServ></vServPrest>
    <trib><tribMun><tribISSQN>1</tribISSQN><tpRetISSQN>1</tpRetISSQN></tribMun></trib></valores>
  </infDPS></DPS>
 </infNFSe>
</NFSe>"""

NFSE_ABRASF_2 = """<CompNfse xmlns="http://www.abrasf.org.br/nfse.xsd"><Nfse versao="2.04"><InfNfse Id="n1">
 <Numero>2026000015</Numero><CodigoVerificacao>AB12-CD34</CodigoVerificacao>
 <DataEmissao>2026-11-06T09:30:00</DataEmissao>
 <ValoresNfse><BaseCalculo>500.00</BaseCalculo><Aliquota>2.00</Aliquota><ValorIss>10.00</ValorIss>
  <ValorLiquidoNfse>490.00</ValorLiquidoNfse></ValoresNfse>
 <PrestadorServico><IdentificacaoPrestador><CpfCnpj><Cnpj>11222333000181</Cnpj></CpfCnpj>
   <InscricaoMunicipal>12345</InscricaoMunicipal></IdentificacaoPrestador>
  <RazaoSocial>Capivara Serviços Ltda</RazaoSocial>
  <Endereco><Endereco>Rua A</Endereco><Numero>1</Numero></Endereco></PrestadorServico>
 <OrgaoGerador><CodigoMunicipio>3550308</CodigoMunicipio><Uf>SP</Uf></OrgaoGerador>
 <DeclaracaoPrestacaoServico><InfDeclaracaoPrestacaoServico>
  <Competencia>2026-11-01</Competencia>
  <Servico><Valores><ValorServicos>500.00</ValorServicos><ValorDeducoes>0.00</ValorDeducoes>
    <ValorIr>10.00</ValorIr><ValorIss>10.00</ValorIss><Aliquota>2.00</Aliquota></Valores>
   <IssRetido>1</IssRetido><ItemListaServico>01.07</ItemListaServico>
   <CodigoTributacaoMunicipio>010700</CodigoTributacaoMunicipio>
   <Discriminacao>Suporte mensal</Discriminacao><CodigoMunicipio>3550308</CodigoMunicipio></Servico>
  <Prestador><CpfCnpj><Cnpj>11222333000181</Cnpj></CpfCnpj></Prestador>
  <TomadorServico><IdentificacaoTomador><CpfCnpj><Cpf>52998224725</Cpf></CpfCnpj></IdentificacaoTomador>
   <RazaoSocial>Ana Souza</RazaoSocial><Contato><Email>ana@exemplo.com</Email></Contato></TomadorServico>
 </InfDeclaracaoPrestacaoServico></DeclaracaoPrestacaoServico>
</InfNfse></Nfse></CompNfse>"""

NFSE_ABRASF_1 = """<CompNfse><Nfse><InfNfse>
 <Numero>88</Numero><CodigoVerificacao>XYZ</CodigoVerificacao><DataEmissao>2026-10-01T10:00:00</DataEmissao>
 <Servico><Valores><ValorServicos>200.00</ValorServicos><IssRetido>2</IssRetido><ValorIss>4.00</ValorIss>
   <Aliquota>0.02</Aliquota><ValorLiquidoNfse>200.00</ValorLiquidoNfse></Valores>
  <ItemListaServico>1.05</ItemListaServico><Discriminacao>Licença</Discriminacao></Servico>
 <PrestadorServico><IdentificacaoPrestador><Cnpj>11222333000181</Cnpj></IdentificacaoPrestador>
  <RazaoSocial>Capivara Serviços Ltda</RazaoSocial></PrestadorServico>
 <TomadorServico><IdentificacaoTomador><CpfCnpj><Cnpj>00000000000191</Cnpj></CpfCnpj></IdentificacaoTomador>
  <RazaoSocial>Banco Cliente S.A.</RazaoSocial></TomadorServico>
</InfNfse></Nfse></CompNfse>"""


# ----------------------------------------------------------------------
# NF-e / NFC-e
# ----------------------------------------------------------------------
def test_ler_nfe_autorizada_completa():
    nota = fiscal.ler_nfe(NFE)
    assert nota["tipo"] == "NF-e" and nota["chave"] == CHAVE
    assert (nota["numero"], nota["serie"], nota["operacao"]) == ("1234", "1", "saida")
    assert nota["emitente"]["documento"] == "11222333000181"
    assert nota["emitente"]["endereco"]["cidade"] == "São Paulo"
    assert nota["destinatario"] == {
        "documento": "52998224725",
        "nome": "Ana Souza",
        "ie": "",
        "email": "ana@exemplo.com",
        "endereco": {
            "logradouro": "Av. Brasil",
            "numero": "5",
            "complemento": "",
            "bairro": "Jardim",
            "cidade": "Campinas",
            "uf": "SP",
            "cep": "13010000",
        },
    }
    caneca, camiseta = nota["itens"]
    assert caneca["quantidade"] == 2 and caneca["valor_unitario"] == 25
    assert caneca["cst_icms"] == "102" and caneca["pis"] == 0.33 and caneca["cofins"] == 1.52
    assert camiseta["icms"] == 12.6 and camiseta["aliquota_icms"] == 18
    assert camiseta["ipi"] == 3.5 and camiseta["desconto"] == 10
    assert camiseta["informacoes"] == "Tamanho M"
    assert nota["totais"]["valor_nota"] == 138.5 and nota["totais"]["frete"] == 15
    assert nota["pagamentos"] == [{"forma": "pix", "valor": 138.5}]
    assert nota["autorizada"] is True and nota["protocolo"]["numero"] == "135260000000001"


def test_ler_nfce_sem_protocolo_e_arquivo(tmp_path):
    caminho = tmp_path / "cupom.xml"
    caminho.write_text(NFCE_SEM_PROTOCOLO, encoding="utf-8")
    nota = fiscal.ler_nota(caminho)
    assert nota["tipo"] == "NFC-e" and nota["arquivo"] == "cupom.xml"
    assert nota["autorizada"] is False and nota["destinatario"]["nome"] == ""
    assert nota["itens"][0]["icms"] is None
    assert nota["pagamentos"] == [{"forma": "dinheiro", "valor": 6.5}]


# ----------------------------------------------------------------------
# NFS-e
# ----------------------------------------------------------------------
def test_ler_nfse_padrao_nacional():
    nota = fiscal.ler_nfse(NFSE_NACIONAL)
    assert nota["padrao"] == "nacional" and nota["numero"] == "42"
    assert nota["prestador"]["documento"] == "11222333000181"
    assert nota["prestador"]["inscricao_municipal"] == "998877"
    assert nota["tomador"]["nome"] == "Banco Cliente S.A."
    assert nota["servico"]["descricao"] == "Desenvolvimento de robô RPA"
    assert nota["competencia"] == "2026-11-05"
    valores = nota["valores"]
    assert (valores["servicos"], valores["iss"], valores["aliquota"]) == (1000, 50, 5)
    assert valores["iss_retido"] is False and valores["liquido"] == 1000


def test_ler_nfse_abrasf_2():
    nota = fiscal.ler_nota(NFSE_ABRASF_2)
    assert nota["tipo"] == "NFS-e" and nota["padrao"] == "abrasf"
    assert nota["numero"] == "2026000015" and nota["codigo_verificacao"] == "AB12-CD34"
    assert nota["prestador"]["documento"] == "11222333000181"
    assert nota["prestador"]["inscricao_municipal"] == "12345"
    assert nota["tomador"] == {
        "documento": "52998224725",
        "nome": "Ana Souza",
        "inscricao_municipal": "",
        "email": "ana@exemplo.com",
    }
    assert nota["servico"]["codigo"] == "01.07" and nota["municipio"] == "3550308"
    assert nota["valores"]["iss_retido"] is True and nota["valores"]["liquido"] == 490
    assert nota["valores"]["ir"] == 10


def test_ler_nfse_abrasf_1():
    nota = fiscal.ler_nfse(NFSE_ABRASF_1)
    assert nota["numero"] == "88" and nota["prestador"]["documento"] == "11222333000181"
    assert nota["tomador"]["documento"] == "00000000000191"
    assert nota["valores"]["servicos"] == 200 and nota["valores"]["iss_retido"] is False


@pytest.mark.parametrize(
    ("conteudo", "trecho"),
    [
        ("<raiz><outra/></raiz>", "Não é um XML de NFS-e"),
        ("<nfe", "XML inválido"),
        ('<!DOCTYPE x [<!ENTITY a "b">]><x>&a;</x>', "DOCTYPE"),
    ],
)
def test_xml_invalido_ou_perigoso(conteudo, trecho):
    with pytest.raises(ErroRPA, match=trecho):
        fiscal.ler_nota(conteudo)


def test_arquivo_inexistente(tmp_path):
    with pytest.raises(ErroRPA, match="não encontrado"):
        fiscal.ler_nfe(tmp_path / "nao-existe.xml")


# ----------------------------------------------------------------------
# Planilha
# ----------------------------------------------------------------------
def test_notas_para_excel(tmp_path):
    from openpyxl import load_workbook

    pasta = tmp_path / "xml"
    (pasta / "sub").mkdir(parents=True)
    (pasta / "nfe.xml").write_text(NFE, encoding="utf-8")
    (pasta / "sub" / "nfe-copia.XML").write_text(NFE, encoding="utf-8")  # duplicada
    (pasta / "nfse.xml").write_text(NFSE_NACIONAL, encoding="utf-8")
    (pasta / "abrasf.xml").write_text(NFSE_ABRASF_2, encoding="utf-8")
    (pasta / "quebrado.xml").write_text("<nfe", encoding="utf-8")
    (pasta / "leia-me.txt").write_text("ignorar", encoding="utf-8")

    resultado = fiscal.notas_para_excel(pasta, tmp_path / "saida" / "notas.xlsx")
    assert (resultado["notas"], resultado["itens"]) == (3, 2)
    assert [e["arquivo"].rsplit("/", 1)[-1] for e in resultado["erros"]] == ["quebrado.xml"]

    planilha = load_workbook(resultado["arquivo"])
    assert planilha.sheetnames == ["Notas", "Itens", "Erros"]
    notas = planilha["Notas"]
    cabecalho = [c.value for c in notas[1]]
    linhas = [
        dict(zip(cabecalho, [c.value for c in linha], strict=True))
        for linha in notas.iter_rows(min_row=2)
    ]
    por_tipo = {linha["Tipo"]: linha for linha in linhas}
    assert por_tipo["NF-e"]["Valor total"] == 138.5
    assert por_tipo["NF-e"]["Situação"] == "autorizada"
    assert por_tipo["NF-e"]["Emissão"].year == 2026
    assert notas["J2"].number_format == "#,##0.00"
    assert {linha["ISS"] for linha in linhas if linha["Tipo"] == "NFS-e"} == {50, 10}
    itens = planilha["Itens"]
    assert [c.value for c in itens["E"][1:]] == ["Caneca Capivara", "Camiseta"]
    assert notas.freeze_panes == "A2"


def test_notas_para_excel_sem_xml(tmp_path):
    with pytest.raises(ErroRPA, match="Nenhum XML"):
        fiscal.notas_para_excel(tmp_path, tmp_path / "x.xlsx")


# ----------------------------------------------------------------------
# Consultas (APIs falsas)
# ----------------------------------------------------------------------
class _APIs:
    def __init__(self) -> None:
        self.respostas: dict[str, tuple[int, object]] = {}
        self.chamadas: list[str] = []
        apis = self

        class Manipulador(BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802
                apis.chamadas.append(self.path)
                status, corpo = apis.respostas.get(self.path, (404, {"message": "não achei"}))
                dados = json.dumps(corpo).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(dados)))
                self.end_headers()
                self.wfile.write(dados)

            def log_message(self, *_):
                pass

        self.http = ThreadingHTTPServer(("127.0.0.1", 0), Manipulador)
        threading.Thread(target=self.http.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.http.server_address[1]}"


@pytest.fixture
def apis(monkeypatch):
    falsas = _APIs()
    for nome, caminho in {
        "URL_BRASILAPI_CNPJ": "/brasilapi/cnpj/{cnpj}",
        "URL_RECEITAWS_CNPJ": "/receitaws/{cnpj}",
        "URL_VIACEP": "/viacep/{cep}",
        "URL_BRASILAPI_CEP": "/brasilapi/cep/{cep}",
    }.items():
        monkeypatch.setattr(fiscal, nome, falsas.base + caminho)
    yield falsas
    falsas.http.shutdown()
    falsas.http.server_close()


BRASILAPI_CNPJ = {
    "cnpj": "11222333000181",
    "razao_social": "CAPIVARA COMERCIO LTDA",
    "nome_fantasia": "CAPI",
    "descricao_situacao_cadastral": "ATIVA",
    "data_inicio_atividade": "2020-05-12",
    "cnae_fiscal": 6201501,
    "cnae_fiscal_descricao": "Desenvolvimento de programas de computador sob encomenda",
    "cnaes_secundarios": [
        {"codigo": 6204000, "descricao": "Consultoria em TI"},
        {"codigo": 0, "descricao": ""},
    ],
    "natureza_juridica": "Sociedade Empresária Limitada",
    "porte": "MICRO EMPRESA",
    "capital_social": 50000,
    "opcao_pelo_simples": True,
    "opcao_pelo_mei": False,
    "descricao_tipo_de_logradouro": "RUA",
    "logradouro": "DAS CAPIVARAS",
    "numero": "100",
    "complemento": "",
    "bairro": "CENTRO",
    "municipio": "SAO PAULO",
    "uf": "SP",
    "cep": "01310100",
    "ddd_telefone_1": "1133334444",
    "email": "CONTATO@CAPIVARA.EXAMPLE",
    "qsa": [{"nome_socio": "ANA SOUZA", "qualificacao_socio": "Sócio-Administrador"}],
}


def test_consultar_cnpj_brasilapi(apis):
    apis.respostas["/brasilapi/cnpj/11222333000181"] = (200, BRASILAPI_CNPJ)
    empresa = fiscal.consultar_cnpj("11.222.333/0001-81")
    assert empresa["fonte"] == "BrasilAPI"
    assert empresa["cnpj"] == "11.222.333/0001-81" and empresa["situacao"] == "ATIVA"
    assert empresa["cnae_principal"]["codigo"] == "6201501"
    assert [c["codigo"] for c in empresa["cnaes_secundarios"]] == ["6204000"]
    assert empresa["simples"] is True and empresa["mei"] is False
    assert empresa["endereco"]["logradouro"] == "RUA DAS CAPIVARAS"
    assert empresa["endereco"]["cep"] == "01310-100"
    assert empresa["email"] == "contato@capivara.example"
    assert empresa["socios"] == [{"nome": "ANA SOUZA", "qualificacao": "Sócio-Administrador"}]


def test_consultar_cnpj_cai_para_receitaws_no_limite(apis):
    apis.respostas["/brasilapi/cnpj/11222333000181"] = (429, {"message": "too many"})
    apis.respostas["/receitaws/11222333000181"] = (
        200,
        {
            "status": "OK",
            "cnpj": "11.222.333/0001-81",
            "nome": "CAPIVARA COMERCIO LTDA",
            "fantasia": "",
            "situacao": "ATIVA",
            "abertura": "12/05/2020",
            "atividade_principal": [{"code": "62.01-5-01", "text": "Desenvolvimento"}],
            "atividades_secundarias": [{"code": "00.00-0-00", "text": "Não informada"}],
            "logradouro": "RUA DAS CAPIVARAS",
            "municipio": "SAO PAULO",
            "uf": "SP",
            "cep": "01.310-100",
            "capital_social": "50000.00",
            "simples": {"optante": False},
            "qsa": [{"nome": "ANA SOUZA", "qual": "49-Sócio-Administrador"}],
        },
    )
    empresa = fiscal.consultar_cnpj("11222333000181")
    assert empresa["fonte"] == "ReceitaWS"
    assert empresa["abertura"] == "2020-05-12" and empresa["cnae_principal"]["codigo"] == "6201501"
    assert empresa["cnaes_secundarios"] == [] and empresa["simples"] is False
    assert empresa["mei"] is None and empresa["capital_social"] == 50000
    assert empresa["endereco"]["cep"] == "01310-100"


def test_consultar_cnpj_inexistente_nao_tenta_outra_fonte(apis):
    with pytest.raises(ErroRPA, match="não encontrado"):
        fiscal.consultar_cnpj("11222333000181")
    assert apis.chamadas == ["/brasilapi/cnpj/11222333000181"]


def test_consultar_cnpj_todas_as_fontes_falham(apis):
    apis.respostas["/brasilapi/cnpj/11222333000181"] = (500, {})
    apis.respostas["/receitaws/11222333000181"] = (429, {})
    with pytest.raises(ErroRPA, match="Não foi possível consultar"):
        fiscal.consultar_cnpj("11222333000181")


def test_cnpj_e_cep_invalidos_nem_consultam(apis):
    with pytest.raises(ErroRPA, match="CNPJ inválido"):
        fiscal.consultar_cnpj("11.222.333/0001-00")
    with pytest.raises(ErroRPA, match="CEP inválido"):
        fiscal.consultar_cep("123")
    assert apis.chamadas == []


def test_consultar_cep_viacep_e_reserva(apis):
    apis.respostas["/viacep/01310100"] = (
        200,
        {
            "cep": "01310-100",
            "logradouro": "Avenida Paulista",
            "complemento": "de 612 a 1510 - lado par",
            "bairro": "Bela Vista",
            "localidade": "São Paulo",
            "uf": "SP",
            "ibge": "3550308",
            "ddd": "11",
        },
    )
    endereco = fiscal.consultar_cep(1310100)
    assert endereco["fonte"] == "ViaCEP" and endereco["cep"] == "01310-100"
    assert (endereco["cidade"], endereco["uf"], endereco["ibge"]) == ("São Paulo", "SP", "3550308")

    apis.respostas["/viacep/13010000"] = (503, {})
    apis.respostas["/brasilapi/cep/13010000"] = (
        200,
        {
            "cep": "13010000",
            "state": "SP",
            "city": "Campinas",
            "neighborhood": "Centro",
            "street": "Rua X",
        },
    )
    reserva = fiscal.consultar_cep("13010-000")
    assert reserva["fonte"] == "BrasilAPI" and reserva["cidade"] == "Campinas"


def test_consultar_cep_inexistente(apis):
    apis.respostas["/viacep/99999999"] = (200, {"erro": True})
    with pytest.raises(ErroRPA, match="não encontrado"):
        fiscal.consultar_cep("99999-999")


def test_exportado_na_biblioteca_publica():
    import capivara_rpa
    from core import rpa

    for nome in fiscal.__all__:
        assert nome in rpa.__all__ and getattr(capivara_rpa, nome) is getattr(fiscal, nome)
    assert "fiscal" in rpa.__all__


def test_cep_brasilapi_com_servicos_fora_nao_vira_inexistente(apis):
    apis.respostas["/viacep/01310100"] = (502, {})
    apis.respostas["/brasilapi/cep/01310100"] = (
        404,
        {"message": "Todos os serviços de CEP retornaram erro.", "type": "service_error"},
    )
    with pytest.raises(ErroRPA, match="Não foi possível consultar"):
        fiscal.consultar_cep("01310-100")
