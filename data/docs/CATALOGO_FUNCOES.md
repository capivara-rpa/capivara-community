# Catálogo de Funções Low-Code

Todas as funções prontas do motor `core/`. Basta importar e usar — cada chamada
já registra log colorido automaticamente.

---

## 🧭 Navegador — `from core.rpa import Navegador`

Crie uma instância, inicie e use:

```python
navegador = Navegador()          # respeita AMBIENTE/HEADLESS do .env
navegador.iniciar()              # abre o Chrome
navegador.abrir_url("https://...")
# ... ações ...
navegador.capturar_tela("prova")
navegador.finalizar()
```

### Seletores alternativos (o robô se corrige sozinho)

Todo comando que recebe `seletor` aceita também **uma lista** (o 1º é o principal) ou um
**elemento da Capivara Captura**, que traz três seletores (relativo, custom e completo). Se o
principal não achar o elemento, o navegador usa o próximo que funcionar, segue o robô e registra
um aviso (WARNING) no log, no Monitor e no job da Lagoa dizendo qual seletor quebrou e qual
funcionou — uma vez por sessão.

```python
ENTRAR = ["#btn-entrar", "//button[text()='Entrar']"]      # principal + reserva
navegador.clicar_elemento(ENTRAR)

elementos = tracktab.carregar("captura.json")
navegador.escrever_texto(elementos["Campo e-mail"], "ana@exemplo.com")   # 3 seletores

navegador.seletores_corrigidos   # [{'principal': '#btn-entrar', 'usado': "//button[...]", 'posicao': 2}]
```

Nenhuma alternativa encontrada → `ErroRPA` listando todos os seletores tentados.

### Navegação

| Função | O que faz | Exemplo |
|---|---|---|
| `abrir_url(url)` | Navega até a URL | `navegador.abrir_url("https://exemplo.com")` |
| `abrir_site(url)` | Alias de `abrir_url` | — |
| `voltar_pagina()` | Volta uma página | — |
| `recarregar_pagina()` | Recarrega a página | — |
| `obter_url_atual()` | Retorna a URL atual | `url = navegador.obter_url_atual()` |
| `obter_titulo()` | Retorna o título da página | — |
| `aguardar_url_contem(fragmento)` | Espera a URL conter um texto | `navegador.aguardar_url_contem("/search")` |

### Elementos e ações

| Função | O que faz | Exemplo |
|---|---|---|
| `aguardar_elemento(seletor, descricao=)` | Espera o elemento aparecer | `navegador.aguardar_elemento("#login")` |
| `elemento_existe(seletor)` | True/False se existe | `if navegador.elemento_existe("#erro"):` |
| `elemento_visivel(seletor)` | True/False se visível | — |
| `clicar_elemento(seletor, descricao=)` | Clica | `navegador.clicar_elemento("//button")` |
| `clicar_por_texto(texto)` | Clica no texto | `navegador.clicar_por_texto("Enviar")` |
| `escrever_texto(seletor, texto, enter=)` | Digita no campo | `navegador.escrever_texto("#email", "a@b.com")` |
| `ler_texto(seletor)` | Lê o texto do elemento | `texto = navegador.ler_texto("#mensagem")` |
| `pegar_valor_campo(seletor)` | Valor do `value` | — |
| `pegar_atributo(seletor, atributo)` | Qualquer atributo | `navegador.pegar_atributo("img", "src")` |
| `pressionar_tecla("enter")` | Pressiona tecla | `navegador.pressionar_tecla("F5")` |
| `pressionar_enter()/tab()/escape()` | Atalhos de teclas | — |
| `pressionar_combinacao(*teclas)` | Atalho combinado | `navegador.pressionar_combinacao("CONTROL", "A")` |
| `selecionar_opcao(seletor, valor=)` | Select por valor/texto/índice | `navegador.selecionar_opcao("#uf", valor="SP")` |
| `marcar_checkbox(seletor, marcar=)` | Marca/desmarca | `navegador.marcar_checkbox("#termos")` |
| `fazer_upload(seletor, caminho)` | Anexa arquivo | `navegador.fazer_upload("input[type=file]", "doc.pdf")` |
| `arrastar_e_soltar(origem, destino)` | Drag and drop | — |

### Rolagem, tela e quadros

| Função | O que faz | Exemplo |
|---|---|---|
| `rolar_pagina(para='baixo')` | Rola a página | `navegador.rolar_pagina("fim")` |
| `rolar_ate_elemento(seletor)` | Rola até o elemento | — |
| `capturar_tela(nome)` | Salva print em `data/output/` | `navegador.capturar_tela("resultado")` |
| `entrar_iframe(seletor)` | Entra no iframe | — |
| `sair_iframe()` | Sai do iframe | — |
| `mudar_janela_por_titulo(titulo)` | Troca de aba/janela | — |
| `mudar_para_ultima_janela()` | Vai à aba mais recente | — |
| `fechar_janela_por_titulo(titulo)` | Fecha a aba | — |
| `aguardar_download(nome_parcial)` | Espera download terminar | — |
| `encontrar_ultimo_download()` | Último arquivo baixado | — |

### Rolagem, janela, mouse, formulários e página (comandos novos)

| Função | O que faz |
|---|---|
| `rolar_para_topo()` / `rolar_para_fim()` | Vai ao topo / ao fim da página |
| `rolar_para_baixo(pixels=600)` / `rolar_para_cima(pixels=600)` / `rolar_horizontal(pixels)` | Rola por pixels |
| `rolar_elemento(seletor, pixels, para='baixo'\|'cima'\|'topo'\|'fim')` | Rola tabelas/modais com barra própria |
| `rolar_ate_texto(texto)` | Rola até o texto aparecer na tela |
| `rolar_ate_carregar_tudo(maximo_rolagens=30, pausa=1)` | Rolagem infinita até a página parar de crescer |
| `obter_posicao_rolagem()` / `chegou_ao_fim_da_pagina()` | Onde está a rolagem |
| `atualizar_pagina(ignorar_cache=False)` / `avancar_pagina()` | F5 (opcionalmente sem cache) / avançar |
| `abrir_url_em_nova_aba(url)` / `quantidade_abas()` | Abas |
| `maximizar_janela()` / `minimizar_janela()` / `tela_cheia()` / `redimensionar_janela(l, a)` | Janela |
| `definir_zoom(percentual)` | Zoom da página |
| `duplo_clique(seletor)` / `clique_direito(seletor)` / `passar_mouse(seletor)` | Mouse |
| `clicar_via_js(seletor)` | Clique quando algo sobreposto bloqueia o normal |
| `aguardar_clicavel(seletor)` / `aguardar_e_clicar(seletor)` | Espera ficar clicável |
| `clicar_e_aguardar(seletor, seletor_esperado)` | Clica e espera o resultado aparecer |
| `clicar_em_todos(seletor)` | Clica em todos os elementos do seletor |
| `destacar_elemento(seletor)` | Contorna o elemento (depuração/vídeos) |
| `preencher_formulario({seletor: valor}, enviar=None)` | Vários campos de uma vez (bool = checkbox, select por texto) |
| `digitar_e_confirmar(seletor, texto)` | Digita e tecla Enter |
| `definir_valor_via_js(seletor, valor)` | Campos com máscara que rejeitam digitação |
| `desmarcar_checkbox(seletor)` / `checkbox_marcado(seletor)` / `elemento_habilitado(seletor)` | Estado de campos |
| `obter_textos(seletor)` / `obter_atributos(seletor, atributo)` / `obter_links()` | Ler vários elementos |
| `obter_estilo(seletor, propriedade)` / `remover_elemento(seletor)` | CSS / tirar banner ou pop-up |
| `salvar_pagina_pdf(nome)` / `salvar_html(nome)` | Página em PDF / HTML em `data/output/` |
| `limpar_cookies()` / `ler_local_storage(chave)` / `gravar_local_storage(chave, valor)` / `limpar_local_storage()` | Sessão e armazenamento |
| `aguardar_requisicoes()` | Espera a página e o jQuery (se houver) ficarem ociosos |

```python
navegador.rolar_ate_carregar_tudo()                  # feed com rolagem infinita
produtos = navegador.obter_textos(".produto .nome")
navegador.preencher_formulario({"#cpf": "123.456.789-09", "#aceite": True}, enviar="#enviar")
navegador.salvar_pagina_pdf("comprovante")
```

> **Sobre selectores**: você pode passar XPATH (`//div[@id='x']`), ID (`@nome`)
> ou CSS (`#id`, `.classe`). Tudo é convertido sozinho.

---

## 📊 Dados — `from core.rpa import dados`

| Função | O que faz |
|---|---|
| `dados.ler_csv(caminho, separador=',')` | Lê CSV → DataFrame |
| `dados.ler_excel(caminho, aba=0)` | Lê planilha → DataFrame |
| `dados.ler_json(caminho)` | Lê JSON → DataFrame |
| `dados.listar_abas_excel(caminho)` | Lista as abas de um xlsx |
| `dados.escrever_csv(df, caminho)` | Salva DataFrame em CSV (separador `;`, UTF-8) |
| `dados.escrever_excel(df, caminho, aba=)` | Salva DataFrame em xlsx |
| `dados.escrever_planilha({aba: df}, caminho)` | Salva várias abas num xlsx |
| `dados.mostrar_df(df, n_linhas=10)` | Exibe tabela colorida no terminal |
| `dados.resumo_df(df)` | Dimensões + tipos + primeiras linhas |
| `dados.listar_colunas(df)` | Lista as colunas |
| `dados.contar_linhas(df)` | Conta linhas |
| `dados.filtrar_linhas(df, "condicao")` | Filtro estilo query (`estado == 'SP'`) |
| `dados.unir_tabelas(df1, df2, chave)` | Join por chave |
| `dados.agrupar_somar(df, por, colunas)` | GroupBy + soma |
| `dados.converter_para_texto(df)` | DataFrame → texto (anexo de e-mail, etc.) |

```python
from core.rpa import dados

df = dados.ler_csv("data/input/clientes.csv")
dados.mostrar_df(df)
sp = dados.filtrar_linhas(df, "estado == 'SP'")
dados.escrever_planilha({"Todos": df, "SP": sp}, "data/output/relatorio.xlsx")
```

---

## 📦 Arquivos — `from core.rpa import arquivo`

| Função | O que faz |
|---|---|
| `arquivo.listar_arquivos(pasta, extensao=)` | Lista arquivos (opcional filtro) |
| `arquivo.listar_pastas(pasta)` | Lista subpastas |
| `arquivo.criar_pasta(caminho)` | Cria pasta se faltar |
| `arquivo.ler_arquivo_texto(caminho)` / `escrever_arquivo_texto(...)` | Texto puro |
| `arquivo.copiar_arquivo(origem, destino)` | Copia |
| `arquivo.mover_arquivo(origem, destino)` | Move |
| `arquivo.renomear_arquivo(origem, novo_nome)` | Renomeia |
| `arquivo.apagar_arquivo(caminho, confirmar=True)` | Apaga (protegido) |
| `arquivo.baixar_arquivo(url, destino)` | Download com barra de progresso |
| `arquivo.compactar_pasta(pasta, destino)` | Zip de pasta |
| `arquivo.extrair_zip(zip, pasta_destino)` | Descompacta |

---

## 🌐 API — `from core.rpa.api import ClienteAPI, api_get, api_post`

| Função | O que faz |
|---|---|
| `ClienteAPI(base_url, token=, headers=)` | Cliente reutilizável com retry |
| `cliente.api_get(caminho, params=)` | GET com retry e log |
| `cliente.api_post(caminho, json=)` | POST com retry e log |
| `cliente.api_put(...)` / `api_delete(...)` | PUT / DELETE |
| `api_get(caminho)` / `api_post(caminho)` | Versão "padrão" usando o `.env` |

```python
from core.rpa.api import ClienteAPI

api = ClienteAPI(base_url="https://api.exemplo.com", token="meu-token")
resposta = api.api_get("/usuarios")
if resposta.status_code == 200:
    usuarios = resposta.json()
```

---

## 🧾 SAP Document AI — `from core.rpa import sap`

Comandos em português para a **Document API** do SAP Document AI
(Document Information Extraction). Credenciais vêm do `.env` ou do service key
do SAP BTP — nunca hardcoded.

| Função | O que faz |
|---|---|
| `ClienteSAP.from_service_key(chave)` | Cria o cliente usando o service key do BTP |
| `cliente.token()` | Obtém/reutiliza o token OAuth (`client_credentials`) |
| `cliente.capacidades()` | Lista tipos/campos/enriquecimentos disponíveis |
| `cliente.listar_clientes(limite=100)` / `criar_cliente(id, nome)` / `remover_cliente(id)` | Gerencia clientes lógicos |
| `cliente.enviar_documento(arquivo, ...)` | Envia PDF/JPEG/PNG e retorna o `id` do job |
| `cliente.consultar_job(id)` | Consulta status/resultado (`extractedValues=true`) |
| `cliente.extrair_documento(arquivo, ...)` | Envia e espera até `DONE`/`FAILED` |
| `sap_salvar_resultado(dados, destino)` | Grava o JSON retornado |

```python
from core.rpa import sap

cliente = sap.ClienteSAP.from_service_key(service_key)
resultado = cliente.extrair_documento(
    "data/input/nota-fiscal.pdf",
    campos_cabecalho=["documentNumber", "grossAmount"],
    campos_linha=["description", "quantity"],
)
sap.sap_salvar_resultado(resultado, "data/output/nota-extraida.json")
```

Variáveis de ambiente: `SAP_DOCAI_API_URL`, `SAP_DOCAI_TOKEN_URL`,
`SAP_DOCAI_CLIENT_ID`, `SAP_DOCAI_CLIENT_SECRET`, `SAP_DOCAI_CLIENTE_ID`,
`SAP_DOCAI_TIPO_DOCUMENTO` e `SAP_DOCAI_SERVICE_KEY`.

---

## 🧱 SAP S/4HANA — Business Partner — `from core.rpa import sap_s4`

Fornecedores e clientes pelo serviço OData oficial `API_BUSINESS_PARTNER`
(`/sap/opu/odata/sap/API_BUSINESS_PARTNER`). Basic (usuário de comunicação) ou
Bearer; o token **CSRF** é buscado sozinho nas gravações e o mandante vai em
`sap-client`.

| Função | O que faz |
|---|---|
| `ClienteS4(url, usuario, senha \| token, mandante)` | Cria o cliente |
| `criar_fornecedor(nome, cnpj, endereco={...}, banco={...}, agrupamento, empresa, org_compras)` | BP + papéis `FLVN00/FLVN01` + CNPJ/CPF (`BR1`/`BR2`) + endereço (e-mail/telefone) + banco + extensão para empresa e compras, **numa chamada só** (tudo ou nada) |
| `criar_cliente(nome, cnpj \| cpf, ...)` | BP com papéis `FLCU00/FLCU01` |
| `buscar_parceiros(nome, cnpj, cpf, fornecedor=True)` / `obter_parceiro(bp, expandir)` | Consultas (`$filter`, `$expand`) |
| `editar_parceiro(bp, nome_busca=..., bloqueado=...)` / `adicionar_papel(bp, papel)` | Dados gerais e papéis |
| `bloquear_fornecedor(fornecedor, lancamentos, compras)` | Bloqueio de lançamentos/compras |
| `estender_fornecedor_empresa(...)` / `estender_fornecedor_compras(...)` | `A_SupplierCompany` / `A_SupplierPurchasingOrg` |
| `listar_enderecos` / `adicionar_endereco` / `editar_endereco` | Endereços |
| `listar_contas_bancarias` / `adicionar_conta_bancaria` / `editar_conta_bancaria` / `remover_conta_bancaria` | Bancos (id `0001`, `0002`… automático) |
| `adicionar_imposto(bp, 'BR1', cnpj)` / `adicionar_email(...)` | Números fiscais e e-mail |
| `listar(entidade, filtro)` / `requisitar(metodo, caminho, dados)` | Qualquer entidade do serviço |

No Brasil, `banco` é a **chave do banco** do S/4 (banco + agência, ex.: `34101234`).
Agrupamento, papéis obrigatórios, empresa e conta de conciliação dependem da
configuração de cada S/4 — valide em homologação (o sandbox público da SAP não
aceita criação). Variáveis: `SAP_S4_URL`, `SAP_S4_USUARIO`, `SAP_S4_SENHA`,
`SAP_S4_TOKEN`, `SAP_S4_MANDANTE`.

## 🖥️ SAP GUI Scripting — `from core.rpa import SapGui` (Windows)

Automação da tela do SAP GUI (precisa do SAP GUI com *scripting* habilitado e
`pip install "capivara-rpa[sapgui]"`). IDs dos campos: use o gravador de scripts do SAP GUI.

| Função | O que faz |
|---|---|
| `conectar(conexao=None, nova_sessao=False)` | Usa a conexão aberta ou abre pelo nome no SAP Logon |
| `login(mandante, usuario, senha, idioma)` / `logoff()` | Logon (trata o aviso de logon múltiplo) |
| `abrir_transacao("XK03")` / `transacao_atual()` | Transações (`/n` automático) |
| `preencher(id, valor)` / `preencher_varios({id: valor})` / `ler(id)` | Campos |
| `clicar(id)` / `marcar(id)` / `selecionar(id)` / `selecionar_combo(id, chave)` / `focar(id)` / `menu(id)` | Botões, checkbox, abas, rádio, combos e menus |
| `enter()` / `executar()` (F8) / `salvar()` (Ctrl+S) / `voltar()` (F3) / `tecla('shift+f4')` | Teclas |
| `ler_status()` / `verificar_status()` | Barra de status (sucesso/aviso/erro) — erro vira `ErroRPA` |
| `janela_aberta()` / `texto_popup()` / `fechar_popups()` | Pop-ups |
| `ler_grid(id)` / `ler_tabela(id)` / `selecionar_linha_grid` / `duplo_clique_grid` | ALV Grid e Table Control (rola para carregar tudo) |
| `capturar_tela(destino)` / `titulo()` / `maximizar()` / `fechar_sessao()` | Tela e sessão |

```python
from core.rpa import SapGui

sap = SapGui().conectar("PRD - Produção")
sap.login("100", "USUARIO", "SENHA")
sap.abrir_transacao("ME2N")
sap.preencher("wnd[0]/usr/ctxtEN_LIFNR-LOW", "100123")
sap.executar()
pedidos = sap.ler_grid("wnd[0]/usr/cntlGRID1/shellcont/shell")
```

Variáveis: `SAP_GUI_CONEXAO`, `SAP_GUI_MANDANTE`, `SAP_GUI_USUARIO`,
`SAP_GUI_SENHA`, `SAP_GUI_IDIOMA`.

---

## 🏛️ Oracle Fusion Cloud ERP — `from core.rpa import oracle`

Cadastro de **fornecedores** pela REST API do Oracle Fusion (`fscmRestApi`):
fornecedor, endereço, site, atribuição à BU, contato e conta bancária.
Autenticação Basic (usuário de integração) ou Bearer (token OAuth), vindas do
`.env` — nunca hardcoded. Parâmetros em português viram os campos da Oracle;
campos extras podem ir com o nome da Oracle (`PaymentTermsId=...`).

| Função | O que faz |
|---|---|
| `ClienteOracle(url, usuario, senha \| token)` | Cria o cliente (`/fscmRestApi/resources/11.13.18.05`) |
| `listar_fornecedores(nome, numero, cnpj, filtro)` / `buscar_fornecedor(...)` | Consulta (`nome` aceita `%`) |
| `obter_fornecedor(id, expandir="addresses,sites,contacts")` | Dados do fornecedor com os filhos |
| `criar_fornecedor(nome, numero, tipo, cnpj)` / `editar_fornecedor(id, ...)` / `inativar_fornecedor(id)` | Fornecedor |
| `criar_endereco(id, nome, logradouro, cidade, estado, cep, email)` / `editar_endereco` / `listar_enderecos` | Endereços |
| `criar_site(id, nome, unidade_negocio, endereco_id)` / `editar_site` / `listar_sites` | Sites (locais) |
| `atribuir_site(id, site_id, unidade_negocio)` | Libera o site para uma BU cliente |
| `criar_contato(id, nome, sobrenome, email)` / `editar_contato` / `listar_contatos` | Contatos |
| `criar_conta_bancaria(party_id, numero_conta, banco_id, agencia_id)` / `editar_conta_bancaria` | Conta bancária externa |
| `vincular_conta_fornecedor(party_id, conta_id, site_id=None)` | Atribui a conta ao beneficiário do fornecedor/site |
| `cadastrar_fornecedor_completo(fornecedor, endereco, site, atribuicao, contato, conta)` | Tudo na ordem certa |
| `requisitar(metodo, caminho, dados)` / `listar(caminho, filtro)` | Qualquer outro recurso REST |

```python
from core.rpa.oracle import ClienteOracle

oracle = ClienteOracle()
resultado = oracle.cadastrar_fornecedor_completo(
    fornecedor={"nome": "ACME Ltda", "cnpj": "12345678000190", "tipo": "SUPPLIER"},
    endereco={"nome": "MATRIZ", "logradouro": "Av. Paulista, 1000", "cidade": "São Paulo",
              "estado": "SP", "cep": "01310-100", "email": "fiscal@acme.com"},
    site={"nome": "MATRIZ-SP", "unidade_negocio": "BU Brasil"},
    atribuicao={},
    contato={"nome": "Maria", "sobrenome": "Silva", "email": "maria@acme.com"},
    conta={"numero_conta": "123456", "digito": "7", "banco_id": 1001, "agencia_id": 2002},
)
```

Variáveis de ambiente: `ORACLE_URL`, `ORACLE_USUARIO`, `ORACLE_SENHA`,
`ORACLE_TOKEN` e `ORACLE_VERSAO_API`. Os campos obrigatórios variam por release
e configuração do ambiente — teste num ambiente de homologação antes.

---

## 🟦 TOTVS Protheus / RM — `from core.rpa import totvs`

Cadastro de **fornecedores** pela API padrão Cliente/Fornecedor da TOTVS
(`/api/crm/v1/customerVendor`, contrato `CustomerVendor` v2): Protheus 12.1.21+
e RM 12.1.29+. Autenticação Basic (padrão) ou OAuth2 (`/api/oauth2/v1/token`);
`TOTVS_TENANT` (`"01,01"`) vai no cabeçalho `tenantId`. No Protheus a URL
costuma terminar em `/rest`.

| Função | O que faz |
|---|---|
| `ClienteTOTVS(url, usuario, senha, autenticacao="basic", tenant=None)` | Cria o cliente |
| `listar_fornecedores(pagina, por_pagina, ordem, filtro, todos)` | Lista (`filtro` só no RM) |
| `obter_fornecedor(codigo, loja)` / `buscar_fornecedor(codigo, loja)` | Dados do fornecedor (`buscar` devolve `None` se não existir) |
| `criar_fornecedor(codigo, loja, nome, cnpj=..., endereco={...}, contas=[...], contatos=[...])` | Inclui (POST, `type="2"`) |
| `editar_fornecedor(codigo, loja, ...)` / `inativar_fornecedor` / `ativar_fornecedor` / `excluir_fornecedor` | Altera (PUT), bloqueia, exclui |
| `atualizar_endereco(codigo, loja, logradouro, numero, bairro, cep, cidade_codigo, uf)` | Endereço principal |
| `adicionar_conta_bancaria(codigo, loja, banco, agencia, conta, digito_conta)` | Conta bancária (FIL no Protheus), sem duplicar |
| `adicionar_contato(codigo, loja, nome, email, telefone)` | Contato |
| `montar_fornecedor(...)` / `montar_endereco` / `montar_conta_bancaria` / `montar_contato` | Monta o JSON da TOTVS a partir de parâmetros em português |
| `requisitar(metodo, caminho, dados)` | Qualquer outra rota REST |

```python
from core.rpa.totvs import ClienteTOTVS

totvs = ClienteTOTVS()
totvs.criar_fornecedor(
    "F00001", "01", "ACME Ltda", nome_fantasia="ACME", cnpj="12.345.678/0001-90",
    endereco={"logradouro": "Av. Paulista", "numero": "1000", "bairro": "Bela Vista",
              "cep": "01310-100", "cidade_codigo": "50308", "cidade": "São Paulo", "uf": "SP"},
    email="fiscal@acme.com",
)
totvs.adicionar_conta_bancaria("F00001", "01", banco="341", agencia="1234", conta="56789", digito_conta="0")
```

Variáveis de ambiente: `TOTVS_URL`, `TOTVS_USUARIO`, `TOTVS_SENHA`,
`TOTVS_AUTENTICACAO` (`basic`/`oauth2`), `TOTVS_TENANT` e `TOTVS_SEPARADOR_ID`
(como código e loja formam o ID na URL; padrão `|`). Valide em homologação: o
Protheus pode exigir campos obrigatórios do dicionário (SX3) do cliente.

---

## 💸 PushinPay (PIX) — `from core.rpa import pushinpay`

Gateway PIX brasileiro (API REST com `Authorization: Bearer`). Os comandos recebem
valores em **reais** (`10`, `"R$ 25,90"`) e convertem para centavos, que é o que a API
espera (`valor_em_centavos=True` para mandar centavos direto). Fonte: repositório
oficial `Pushin-Pay/pushinpay-mcp-server` (OpenAPI) e https://app.theneo.io/pushinpay/pix.

| Função | O que faz |
|---|---|
| `ClientePushinPay(token, sandbox=False)` | Produção `api.pushinpay.com.br` ou sandbox `api-sandbox…` |
| `criar_cobranca_pix(valor, descricao, webhook_url, split=[{'conta', 'valor'}])` | Cobrança PIX: `id`, `qr_code` (copia-e-cola) e `qr_code_base64` (mín. R$ 0,50) |
| `salvar_qr_code(cobranca, "data/output/pix.png")` | Grava a imagem do QR Code |
| `consultar_transacao(id)` / `esta_pago(id)` | Status `created`, `paid` ou `canceled` — **espera sozinho** o limite de 1 consulta/min |
| `aguardar_pagamento(id, tempo_max=900)` | Consulta a cada 60s até pagar/cancelar (robôs sem servidor de webhook) |
| `reembolsar(id)` | Estorno (até 30 dias; não cancela assinatura) |
| `sacar_pix(valor, chave_pix, cpf_cnpj_recebedor)` | Saque D0 — só para chave do **próprio titular** (mín. R$ 1,00) |
| `consultar_saldo()` | Disponível e bloqueado (centavos e `*_reais`) |
| `criar_assinatura(valor, webhook_url, frequencia='mensal', valor_promocional, cliente, split)` / `listar_assinaturas()` / `cancelar_assinatura(id)` | PIX recorrente |
| `criar_boleto(dados)` / `consultar_boleto` / `boletos_por_periodo` / `dados_boleto` / `baixar_pdf_boleto` / `cancelar_boleto` | Boletos |
| `obter_conta(id)` / `infracao_da_transacao(id)` / `listar_infracoes()` | Conta destino de split e MED |
| `validar_webhook(cabecalhos, nome, valor)` / `ler_webhook(payload)` | Confere o cabeçalho do painel e normaliza o aviso (`pago`, `valor_reais`…) |
| `requisitar(metodo, caminho, dados)` | Qualquer outra rota |

```python
from core.rpa.pushinpay import ClientePushinPay

pix = ClientePushinPay()
cobranca = pix.criar_cobranca_pix(25.90, descricao="Pedido 123")
pix.salvar_qr_code(cobranca, "data/output/pix-pedido-123.png")
pago = pix.aguardar_pagamento(cobranca["id"], tempo_max=900)
```

Regras da PushinPay: não existe status `failed` (cobrança não paga fica `created`
até expirar); só preencha `webhook_url` se houver servidor para receber; o token
pode ser restrito por IP (`401 IP não configurado`). **Termos de Uso, item 4.10**:
informe nos canais de venda que a PushinPay atua exclusivamente como processadora
de pagamentos (texto em `pushinpay.AVISO_PROCESSADORA`). Variáveis de ambiente:
`PUSHINPAY_TOKEN`, `PUSHINPAY_SANDBOX`, `PUSHINPAY_URL`.

---

## ✉️ E-mail — `from core.rpa.email import enviar_email`

```python
enviar_email(
    destinatarios=["fulano@exemplo.com"],
    assunto="Relatório do robô",
    corpo="Segue em anexo.",
    anexos=["data/output/relatorio.xlsx"],
)
```

Usa SMTP do `.env` (`SMTP_SERVIDOR`, `SMTP_PORTA`, `SMTP_USUARIO`, `SMTP_SENHA`, `SMTP_ORIGEM`).

---

## 🧩 Complementos — `from core.rpa import interacao`

| Função | O que faz |
|---|---|
| `dormir(segundos, motivo=)` | Pausa com explicação no log |
| `aguardar(segundos)` | Alias de dormir |
| `digitar_pausadamente(navegador, seletor, texto)` | Digita caractere a caractere |
| `copiar_para_area_transferencia(texto)` | Copia texto para o sistema |
| `colar_para_area_transferencia(navegador, seletor)` | Cola num campo |

---

## 🛡️ Tratador — `from core.tratador import passo, tentar_novamente`

```python
from core.tratador import passo, tentar_novamente

@passo("Fazer login no sistema")
@tentar_novamente(vezes=3, espera=2)
def fazer_login(navegador):
    navegador.abrir_url(SITE)
    navegador.escrever_texto("#usuario", "admin")
    navegador.escrever_texto("#senha", "123")
    navegador.clicar_elemento("#entrar")
    return navegador.elemento_existe("#painel")
```

- `@passo("descrição")` → loga início, sucesso ou erro do passo.
- `@tentar_novamente(vezes=3, espera=2)` → repete em caso de exceção.
- `ErroRPA` → erro controlado (dentro do fluxo).
- `ErroCriticoRPA` → encerra o processo (levanta abort no `Robo`).

---

## 🤖 Orquestrador — `from core.robo import Robo`

```python
from core.logger import configurar_logger
from core.robo import Robo

configurar_logger(nome_processo="meu-robo")
robo = Robo(nome="meu-robo")

se_ok = robo.executar_fluxo("Buscar no Google", buscar_no_google)
if not se_ok:
    robo.finalizar()
    exit(1)

robo.finalizar()
```

- `robo.iniciar(url=)` → abre o navegador.
- `robo.executar_fluxo(nome, funcao)` → roda a função injetando `navegador`,
  retorna `True`/`False` e registra tudo no log.
- `robo.finalizar()` → fecha o navegador com segurança.
- Os fluxos também podem ser usados com `Navegador` em contexto:

```python
with Navegador() as navegador:
    buscar_no_google(navegador)
```

---

## 🔐 Cofre / Credenciais v2 — `from core.rpa import vault`

Segredos ficam centralizados e cifrados na Lagoa (vault Fernet). O fluxo
busca na hora de usar — nada de senha no código nem no `.env`.

```python
from core.rpa import vault

usuario = vault.obter("portal_usuario")        # valor simples
senha = vault.exigir("portal_senha")           # igual, mas falha (ErroRPA) se faltar

cred = vault.buscar_credencial("portal")       # {nome, usuario, senha, tipo, versao}
vault.rotacionar("portal", "nova-senha")       # troca o valor e incrementa a versão
vault.versoes("portal")                        # histórico (valores mascarados)

# Criar/atualizar com tipo e usuário:
vault.definir("portal", "s3nh4", usuario="joao", tipo="segredo")
vault.definir("regiao_padrao", "SP", tipo="texto")   # texto = não cifrado
```

Dentro de um fluxo executado por um **agente**, use o contexto da máquina:

```python
def meu_fluxo(agente):
    cred = agente.credencial("portal")             # auditado com o nome da máquina
    usuario, senha = cred["usuario"], cred["senha"]
    # ou só um valor: agente.asset("portal_usuario")
```

- **Rotação/versões**: cada valor novo vira uma linha em `asset_versoes`
  (`GET /api/orq/assets/<nome>/versoes`).
- **Permissões por processo**: `POST /api/orq/assets/<nome>/permissoes`. Sem
  permissões o asset é aberto; com permissões, só o processo autorizado lê
  (`GET /api/orq/credenciais/<nome>?processo_id=`).
- **Auditoria** (append-only): criação, leitura, rotação e permissão vão para a
  tabela `auditoria` (`GET /api/orq/auditoria?recurso=&ator=`), visível na aba
  **Assets** do painel. Segredos que escapem para o log são mascarados
  automaticamente (`core/logger.py`). O painel exporta CSV
  (`GET /api/orq/auditoria/exportar`) e expurga os antigos
  (`POST /api/orq/auditoria/expurgar`; retenção `RETENCAO_AUDITORIA_DIAS`).
- **Código 2FA (tipo `totp`)**: guarde o segredo do autenticador (base32 ou
  `otpauth://totp/...`). O robô chama `agente.totp("banco_2fa")` (ou `agente.asset`) e
  recebe só o código de 6 dígitos atual — o segredo não sai da Lagoa.
- **Cofre externo (tipo `externo`)**: o valor é uma referência buscada na hora, com cache
  de `COFRE_EXTERNO_CACHE_SEGUNDOS`: `azure://<key-vault>/<segredo>[/<versao>]`
  (`COFRE_AZURE_TENANT_ID`/`CLIENT_ID`/`CLIENT_SECRET`) ou
  `hashicorp://<caminho-da-api>#<campo>`, ex.: `secret/data/erp#senha`
  (`COFRE_HASHICORP_URL`/`TOKEN`/`NAMESPACE`). Falha do cofre responde 502 e fica na auditoria.

## 🔑 Código 2FA (TOTP) — `from core.rpa import gerar_codigo_totp` (`core/rpa/totp.py`)

| Função | O que faz |
|---|---|
| `gerar_codigo_totp(segredo, momento=None)` | Código atual do autenticador (RFC 6238; SHA1/256/512, 6–8 dígitos) |
| `segundos_para_trocar_totp(segredo, momento=None)` | Quantos segundos o código atual ainda vale |
| `ler_segredo_totp(segredo)` | Valida e interpreta base32 ou `otpauth://totp/...` (`ValueError` se inválido) |

```python
from core.rpa import gerar_codigo_totp, segundos_para_trocar_totp

if segundos_para_trocar_totp(SEGREDO) < 5:   # evita digitar um código quase vencido
    esperar(5)
preencher_campo("#codigo", gerar_codigo_totp(SEGREDO))
```

---

## 🛡️ Governança / identidade — `from core.control_room import servico`

Tudo local no SQLite (`data/orquestrador.db`), sem dependência externa.

- **Login / RBAC**: `LAGOA_AUTH=true` exige sessão no painel. Na primeira
  subida é criado o admin de `ADMIN_EMAIL`/`ADMIN_SENHA`. A sessão é um cookie
  `HttpOnly` válido por `SESSAO_HORAS`.

  ```python
  servico.garantir_admin_padrao()                 # cria admin + permissões padrão
  usuario = servico.autenticar("eu@empresa.com", "segredo")
  token = servico.criar_sessao(usuario)            # cookie
  sessao = servico.validar_sessao(token)           # {usuario, permissoes, ...}
  servico.apagar_sessao(token)
  ```

- **Usuários / papéis / permissões**: `criar_usuario`, `criar_papel`,
  `definir_permissoes_papel`, `atribuir_papel`, `criar_empresa` (multiempresa).
  Permissões padrão: `painel.ver`, `jobs.disparar`, `jobs.cancelar`,
  `processos.gerir`, `triggers.gerir`, `filas.gerir`, `assets.ler`,
  `assets.gerir`, `maquinas.gerir`, `usuarios.gerir`, `auditoria.ver`,
  `pacotes.instalar`.

- **Token por máquina**: `emitir_token_maquina(nome)` devolve o token (guardado
  só como hash) e `revogar_token_maquina(nome)` o invalida; o agente usa
  `--token`. O `LAGOA_TOKEN` global continua válido.

- **Cron**: `criar_trigger(processo_id, tipo="cron", expressao="*/15 9-18 * * seg-sex")`
  — 5 campos com `*`, `*/n`, `a-b`, listas e nomes de dia (`seg-sex`).

- **Agendamentos avançados**: `criar_trigger(..., dias_semana=[1,2,3,4,5],
  incluir_fins=False, incluir_feriados=False)` restringe os dias da semana
  (1=seg … 7=dom) e exclui fins de semana/feriados nacionais (cálculo próprio em
  `core/control_room/feriados.py`). `definir_trigger_ativo(id, ativo)` pausa/
  retoma e `disparar_trigger(id)` executa na hora. `apagar_processo(id)` remove
  o robô do catálogo e seus agendamentos.

- **Automações (pacotes)**: `pacote.instalar_zip(bytes|arquivo, senha=...)` extrai
  em `PASTA_ROBOS` e cadastra o processo; `pacote.remover(nome)` desinstala
  (arquivos + catálogo). Também dá para instalar de um **repositório Git público**:
  `pacote.instalar_git(url, ref=None)` clona (shallow) e instala igual ao `.zip`
  (cadastra a `origem`/`origem_ref` no processo), e `pacote.atualizar_git(url, ref=None)`
  clona de novo e **substitui** a versão instalada. Só aceita **HTTPS público**
  (e `http` em localhost/127.0.0.1, para dev/CI); exige o `git` no PATH. CLI:
  `python -m core.control_room.pacote empacotar|instalar|instalar-git <url> [--ref]`.
  `apagar_processo(id)` solta os vínculos (jobs, triggers, filas, permissões)
  antes de remover.

- **Ambiente isolado por robô**: se o robô tiver um `requirements.txt`,
  `ambiente.garantir_ambiente(nome)` cria/reutiliza um `.venv` na pasta do robô
  (atualiza o pip, instala as dependências) e devolve o interpretador; o agente
  então roda o robô via `executar_robo` (subprocess). Desligue com
  `RPA_INSTALAR_DEPENDENCIAS=false`. Modelo pronto em `TEMPLATE/`.

- **SLA**: `listar_alertas(limite_job)` lista jobs em execução acima de
  `LIMITE_JOB_SEGUNDOS`; `classificar_job(job)` devolve `ok/lento/excedido`.

- **Expurgo de auditoria**: `expurgar_auditoria(dias)` e
  `exportar_auditoria_csv(recurso, ator)`.

---

# 🧰 Utilidades novas (+50 funções)

Adicionadas na v1.1 do Capivara. Todas seguem o padrão do motor: nomes em
português, log automático e `ErroRPA` em caso de uso inválido.

## 📝 Texto — `from core.rpa import texto` (`core/rpa/texto.py`)

| Função | O que faz |
|---|---|
| `limpar_texto(texto, reduzir_espacos=True)` | Remove caracteres de controle e espaços sobrando |
| `remover_acentos(texto)` | Troca acentos pelas letras sem acento |
| `normalizar_espacos(texto)` | Junta tabs/quebras em um espaço |
| `slug(texto, separador="-")` | Gera identificador para URL/arquivo |
| `capitalizar_nome(nome)` | Capitaliza preservando `de/da/dos` |
| `extrair_numeros(texto)` | Lista grupos de dígitos |
| `extrair_emails(texto)` / `extrair_urls(texto)` | Listas únicas na ordem de aparição |
| `mascarar_email(email)` | `arthur@x.com` → `a****r@x.com` |
| `contar_palavras(texto)` | Conta palavras |
| `similaridade(a, b)` | Similaridade de 0.0 a 1.0 |
| `encontrar_padrao(texto, padrao, grupo=0)` | Todas as ocorrências de uma regex |
| `substituir_padrao(texto, padrao, substituto, contar=0)` | Substituição por regex |
| `truncar_texto(texto, limite=80, sufixo="...")` | Corta com sufixo |

```python
from core.rpa import texto

texto.slug("Relatório de Clientes 2026")        # 'relatorio-de-clientes-2026'
texto.extrair_emails("fale com a@b.com")        # ['a@b.com']
texto.capitalizar_nome("ana de souza")          # 'Ana de Souza'
```

### Texto — extração e formatos (comandos novos)

| Função | O que faz |
|---|---|
| `extrair_cpfs(texto)` / `extrair_cnpjs(texto)` / `extrair_ceps(texto)` / `extrair_telefones(texto)` | Documentos e contatos de um texto livre |
| `extrair_datas(texto)` / `extrair_valores_monetarios(texto)` | Datas e valores `R$` (como `float`) |
| `extrair_entre(texto, inicio, fim, todos=False)` / `extrair_apos(texto, rotulo)` | Trechos por marcadores (e-mails, PDFs) |
| `remover_html(texto)` / `remover_caracteres_especiais(texto)` / `apenas_letras(texto)` | Limpeza |
| `preencher_esquerda(valor, tamanho)` / `preencher_direita(...)` / `campo_posicional(valor, tamanho, numerico)` | Arquivos posicionais (CNAB) |
| `para_snake_case(texto)` / `para_camel_case(texto)` / `para_titulo(texto)` / `iniciais(nome)` | Conversões de formato |
| `contar_ocorrencias(texto, trecho)` / `contem_algum(texto, termos)` | Busca sem diferenciar maiúsculas/acentos |
| `quebrar_linhas(texto, largura)` | Quebra sem cortar palavras |
| `mascarar_texto(texto, visiveis=4)` / `mascarar_documento(cpf_ou_cnpj)` | Máscaras para logs (LGPD) |

## 🇧🇷 Validação / formatos BR — `from core.rpa import validacao` (`core/rpa/validacao.py`)

| Função | O que faz |
|---|---|
| `limpar_digitos(valor)` | Mantém só números |
| `validar_cpf(cpf)` / `formatar_cpf(cpf)` / `gerar_cpf(formatar=True)` | CPF completo |
| `validar_cnpj(cnpj)` / `formatar_cnpj(cnpj)` / `gerar_cnpj(formatar=True)` | CNPJ completo |
| `validar_cpf_ou_cnpj(documento)` | Detecta pelo tamanho |
| `formatar_documento(documento)` | Formata CPF ou CNPJ |
| `validar_cep(cep)` / `formatar_cep(cep)` | CEP |
| `validar_telefone_br(tel)` / `formatar_telefone_br(tel)` | Fixo/celular com DDD |
| `validar_email(email)` | Formato de e-mail |
| `validar_data(data, formato=)` | Data válida |
| `converter_data(data, de=, para=)` / `formatar_data_br(data)` | Conversão de datas |
| `adicionar_dias_uteis(data, dias, feriados=None)` | Soma/subtrai dias úteis |
| `dias_uteis_entre(inicio, fim, feriados=None)` | Conta dias úteis |
| `proximo_dia_util(data, feriados=None)` | Próximo dia útil |
| `idade(nascimento, referencia=None)` | Anos completos |
| `formatar_moeda_br(valor)` / `converter_moeda_br(texto)` | `R$ 1.234,56` ↔ `1234.56` |

```python
from core.rpa import validacao

validacao.validar_cpf("529.982.247-25")          # True
validacao.adicionar_dias_uteis("2026-01-02", 1)  # date(2026, 1, 5)
validacao.formatar_moeda_br(1234.56)             # 'R$ 1.234,56'
```

### Validação — outros documentos e códigos (comandos novos)

| Função | O que faz |
|---|---|
| `validar_pis(pis)` / `formatar_pis(pis)` | PIS/PASEP/NIT |
| `validar_placa(placa)` / `formatar_placa(placa)` / `placa_para_mercosul(placa)` | Placas antiga e Mercosul |
| `validar_renavam(renavam)` | RENAVAM |
| `validar_cartao_credito(numero)` / `bandeira_cartao(numero)` | Luhn + bandeira (visa, mastercard, amex, elo…) |
| `validar_chave_nfe(chave)` / `dados_chave_nfe(chave)` / `formatar_chave_nfe(chave)` | Chave de acesso NF-e/NFC-e/CT-e: UF, mês, CNPJ, modelo, série, número |
| `validar_boleto(linha)` / `dados_boleto(linha)` | Boleto bancário: banco, valor e vencimento (com o novo fator de 2025) |
| `validar_url(url)` / `validar_uuid(valor)` / `tipo_chave_pix(chave)` | URL, UUID e tipo da chave Pix |
| `uf_por_codigo_ibge(codigo)` | `35` / `3550308` → `'SP'` |

## 🧾 Fiscal — `from core.rpa import fiscal` (`core/rpa/fiscal.py`)

Consultas públicas e leitura de notas, **sem certificado digital**.

| Função | O que faz |
|---|---|
| `consultar_cnpj(cnpj, timeout=15)` | Receita Federal: razão social, fantasia, situação, abertura, CNAE principal e secundários, natureza, porte, capital, Simples/MEI, endereço, telefone, e-mail e sócios. BrasilAPI → reserva ReceitaWS |
| `consultar_cep(cep, timeout=15)` | Logradouro, complemento, bairro, cidade, UF, código IBGE e DDD. ViaCEP → reserva BrasilAPI |
| `ler_nfe(xml)` | NF-e (55) e NFC-e (65): chave, número, série, emissão, entrada/saída, emitente, destinatário, itens (NCM, CFOP, qtd., valores, ICMS/IPI/PIS/COFINS), totais, pagamentos (pix, cartão…), protocolo e `autorizada` |
| `ler_nfse(xml)` | NFS-e no **padrão nacional** e no **ABRASF** 1.0/2.x: número, código de verificação, competência, prestador, tomador, serviço e valores (ISS, retido, retenções, líquido) |
| `ler_nota(xml)` | Qualquer uma das anteriores — descobre o tipo pelo conteúdo |
| `notas_para_excel(pasta_ou_lista, destino)` | Lê vários XMLs (com subpastas) e gera planilha com abas **Notas**, **Itens** e **Erros**; ignora nota repetida. Requer `capivara-rpa[dados]` |

`xml` pode ser o caminho do arquivo, o texto XML ou bytes. CNPJ/CEP inválido, documento inexistente
ou XML que não é nota → `ErroRPA`. Se a primeira API estiver fora do ar ou no limite de uso, a
reserva é tentada sozinha (`empresa["fonte"]` diz qual respondeu). XML com `DOCTYPE`/`ENTITY` é
recusado (proteção contra arquivo malicioso).

```python
from core.rpa import consultar_cnpj, consultar_cep, ler_nota, notas_para_excel

empresa = consultar_cnpj("11.222.333/0001-81")
if empresa["situacao"] != "ATIVA":
    raise ErroRPA(f"Fornecedor {empresa['razao_social']} está {empresa['situacao']}")

endereco = consultar_cep("01310-100")          # {'logradouro': 'Avenida Paulista', ...}

nota = ler_nota("C:/notas/35261111222333000181550010000012341000012345.xml")
for item in nota["itens"]:
    print(item["descricao"], item["ncm"], item["valor_total"])

notas_para_excel("C:/notas/novembro", "C:/relatorios/novembro.xlsx")
```

## 🗄️ Banco SQLite — `from core.rpa import banco` (`core/rpa/banco.py`)

| Função | O que faz |
|---|---|
| `conectar(caminho=":memory:")` | Abre conexão (row factory por nome) |
| `executar(conexao, sql, parametros=())` | SQL livre com commit |
| `consultar(conexao, sql, parametros=())` | SELECT → lista de dicionários |
| `consultar_dataframe(conexao, sql, parametros=())` | SELECT → DataFrame |
| `inserir(conexao, tabela, dados)` | INSERT e devolve o id |
| `atualizar(conexao, tabela, dados, onde, parametros_onde=())` | UPDATE |
| `apagar(conexao, tabela, onde, parametros=())` | DELETE |
| `listar_tabelas(conexao)` / `tabela_existe(conexao, tabela)` | Metadados |
| `descrever_tabela(conexao, tabela)` | Colunas, tipos e PK |
| `contar_registros(conexao, tabela, onde=None, parametros=())` | COUNT |
| `criar_tabela(conexao, tabela, colunas, chave_primaria=None)` | CREATE TABLE |
| `importar_csv(conexao, tabela, caminho, separador=",")` | CSV → tabela |
| `exportar_csv(conexao, tabela, caminho, separador=";")` | Tabela → CSV |
| `fechar(conexao)` | Fecha a conexão |

```python
from core.rpa import banco

con = banco.conectar("data/input/dados.db")
banco.criar_tabela(con, "clientes", {"id": "INTEGER", "nome": "TEXT"}, "id")
banco.inserir(con, "clientes", {"nome": "Ana"})
banco.consultar(con, "SELECT * FROM clientes WHERE nome = ?", ("Ana",))
banco.fechar(con)
```

## 🔐 Segurança — `from core.rpa import seguranca` (`core/rpa/seguranca.py`)

| Função | O que faz |
|---|---|
| `gerar_senha(tamanho=16, simbolos=True)` | Senha forte aleatória |
| `gerar_token(tamanho=32)` | Token URL-safe |
| `hash_sha256(texto)` / `hash_arquivo(caminho, algoritmo="sha256")` | Hashes |
| `base64_codificar(texto)` / `base64_decodificar(texto)` | Base64 |
| `criptografar_texto(texto, chave=None)` / `descriptografar_texto(token, chave=None)` | Fernet (usa `VAULT_CHAVE` se omitida) |
| `mascarar_segredo(valor, manter=2)` | Mascara para log |
| `comparar_seguro(a, b)` | Comparação em tempo constante |
| `gerar_uuid()` | UUID v4 |

```python
from core.rpa import seguranca

token = seguranca.criptografar_texto("segredo", chave="minha-frase")
seguranca.descriptografar_texto(token, chave="minha-frase")
seguranca.mascarar_segredo("123456")   # '****56'
```

## 🖥️ Sistema — `from core.rpa import sistema` (`core/rpa/sistema.py`)

| Função | O que faz |
|---|---|
| `executar_comando(comando, pasta=None, tempo_max=60, verificar=False)` | Roda comando e devolve `{codigo, saida, erro}` |
| `abrir_programa(programa, argumentos=None)` | Abre executável/.app |
| `abrir_pasta(caminho)` / `abrir_arquivo(caminho)` | Abre no programa padrão |
| `obter_variavel_ambiente(nome, padrao=None)` / `definir_variavel_ambiente(nome, valor)` | Env vars |
| `obter_info_sistema()` | SO, Python, máquina, usuário, pasta |
| `pasta_temporaria()` | Pasta temp do SO |
| `esperar_arquivo(caminho, tempo_max=60)` / `esperar_pasta(...)` | Aguarda aparecer |
| `notificar_desktop(titulo, mensagem)` / `tocar_som()` | Aviso nativo |

## 📸 Tela — `from core.rpa import capturar_tela_inteira` (`core/rpa/tela.py`)

| Função | O que faz |
|---|---|
| `capturar_tela_inteira(destino=None, tempo_max=20)` | PNG da tela inteira (macOS `screencapture`, Windows PowerShell, Linux gnome-screenshot/import/scrot); `None` sem sessão gráfica |

Quando um fluxo falha, o `Robo` já tira um print sozinho (do navegador; da tela inteira
com `PRINT_TELA_INTEIRA_NO_ERRO=true`) e o agente anexa ao job na Lagoa
(`PRINT_NO_ERRO=false` desliga).

## 🔔 Notificações — `from core.rpa import notificacoes` (`core/rpa/notificacoes.py`)

| Função | O que faz |
|---|---|
| `enviar_webhook(url, payload, timeout=30)` | POST JSON genérico |
| `enviar_slack(webhook, mensagem, titulo=None)` | Incoming Webhook do Slack |
| `enviar_teams(webhook, mensagem, titulo=None)` | MessageCard do Teams |
| `enviar_discord(webhook, mensagem, usuario="Capivara")` | Webhook do Discord |
| `enviar_telegram(bot_token, chat_id, mensagem)` | Telegram Bot API |

```python
from core.rpa import notificacoes

notificacoes.enviar_slack(webhook, "Relatório gerado!", titulo="Robô de clientes")
notificacoes.enviar_telegram(BOT_TOKEN, CHAT_ID, "Job concluído ✅")
```

## 📅 Datas — `from core.rpa import datas` (`core/rpa/datas.py`)

Aceita `date`, `datetime` ou texto (`"31/12/2026"`, `"2026-12-31"`, `"20261231"`…).
Dias úteis já consideram os **feriados nacionais** (inclui Carnaval, Sexta-feira
Santa e Corpus Christi); feriados locais vão em `feriados_extras=[...]`.

| Função | O que faz |
|---|---|
| `para_data(valor, formato=None)` / `para_datetime(...)` | Converte (detecta o formato sozinho) |
| `hoje()` / `agora()` / `formatar_data(valor, formato)` / `formatar_data_hora()` / `data_iso(valor)` | Atual e formatação |
| `timestamp(valor)` / `carimbo_arquivo()` | `1796428800` / `'20261203_143005'` |
| `adicionar_dias/semanas/meses/anos/horas/minutos(valor, n)` | Soma (negativo subtrai); meses ajustam o fim do mês |
| `diferenca_em_dias/horas/minutos/meses(inicio, fim)` | Diferenças |
| `esta_entre(data, inicio, fim)` / `venceu(data)` / `dias_para_vencer(data)` | Prazos |
| `primeiro_dia_do_mes` / `ultimo_dia_do_mes` / `primeiro_dia_do_ano` / `ultimo_dia_do_ano` | Limites do período |
| `inicio_da_semana` / `fim_da_semana` / `semana_do_ano` / `trimestre` | Semana e trimestre |
| `nome_dia_semana(data)` / `nome_mes(mes)` / `data_por_extenso(data)` | `'quinta-feira'`, `'dezembro'`, `'3 de dezembro de 2026'` |
| `competencia(data)` / `competencia_anterior(data)` | `'12/2026'` (fechamentos, folha, impostos) |
| `intervalo_de_datas(inicio, fim)` / `dias_no_mes(ano, mes)` / `e_bissexto(ano)` | Calendário |
| `feriados_do_ano(ano)` / `e_feriado(data)` / `e_fim_de_semana(data)` / `e_dia_util(data)` | Feriados |
| `somar_dias_uteis(data, n)` / `contar_dias_uteis(inicio, fim)` | Dias úteis |
| `proximo_dia_util(data)` / `dia_util_anterior(data)` | Ajuste de vencimento |
| `primeiro_dia_util_do_mes` / `ultimo_dia_util_do_mes` / `enesimo_dia_util_do_mes(n)` | Ex.: 5º dia útil |
| `duracao_legivel(segundos)` / `with cronometro("etapa")` | `'1h 02min 03s'` e medição de tempo no log |

```python
from core.rpa import datas

datas.enesimo_dia_util_do_mes(5)          # 5º dia útil do mês atual
datas.adicionar_meses("31/01/2026", 1)    # date(2026, 2, 28)
with datas.cronometro("baixar notas"):
    ...
```

## 🔢 Números — `from core.rpa import numeros` (`core/rpa/numeros.py`)

| Função | O que faz |
|---|---|
| `converter_numero(valor, padrao=None)` | Lê `"R$ 1.234,56"`, `"1,234.56"`, `"12,5%"`, `"(1.000,00)"` |
| `converter_inteiro` / `converter_decimal(valor, casas=2)` / `e_numero(valor)` | Conversões (Decimal exato para dinheiro) |
| `formatar_numero(valor, casas=2)` / `formatar_moeda(valor)` / `formatar_percentual(0.1234)` | `'1.234,50'`, `'R$ 1.234,50'`, `'12,34%'` |
| `formatar_bytes(1536)` / `formatar_numero_compacto(1500)` / `preencher_zeros(42, 5)` | `'1,5 KB'`, `'1,5 mil'`, `'00042'` |
| `arredondar(valor, casas, modo='comercial'\|'bancario'\|'truncar')` / `truncar` / `limitar` | Arredondamento sem surpresas de `float` |
| `calcular_percentual(parte, total)` / `valor_do_percentual` / `aplicar_percentual` / `variacao_percentual` | Percentuais |
| `ratear(total, partes_ou_pesos)` | Divide sem perder centavos (a soma sempre bate) |
| `juros_simples` / `juros_compostos` / `valor_parcela(valor, taxa, parcelas)` | Financeiro (parcela pela Tabela Price) |
| `somar(valores)` / `media` / `mediana` / `maior_e_menor` | Estatística em listas com formatos misturados |
| `numero_por_extenso(1234)` / `valor_por_extenso(1234.56)` | Por extenso (recibos, contratos) |

```python
from core.rpa import numeros

numeros.ratear(100, 3)                 # [33.34, 33.33, 33.33]
numeros.valor_por_extenso(1234.56)     # 'mil duzentos e trinta e quatro reais e cinquenta e seis centavos'
```

## 🧮 Variáveis — `from core.rpa import variaveis` (`core/rpa/variaveis.py`)

| Função | O que faz |
|---|---|
| `esta_vazio(valor)` / `valor_ou_padrao(valor, padrao)` / `primeiro_preenchido(*valores)` | Vazios e padrões |
| `para_texto` / `para_inteiro` / `para_decimal` / `para_booleano` / `para_lista` | Conversões que não quebram (`"Sim"` → True, `"a, b"` → lista) |
| `ler_json(texto, padrao)` / `para_json(valor)` / `tipo_da_variavel(valor)` | JSON seguro e tipo amigável |
| `obter_valor(dados, "a.b[0].c", padrao)` / `definir_valor(dados, caminho, valor)` | Caminhos em respostas de API |
| `achatar_dicionario` / `desachatar_dicionario` / `mesclar_dicionarios` | Estruturas aninhadas (bom para planilhas) |
| `filtrar_chaves` / `remover_chaves` / `renomear_chaves` / `remover_vazios` / `inverter_dicionario` | Dicionários |
| `comparar_dicionarios(antes, depois)` | O que foi adicionado, removido e alterado |
| `dividir_em_lotes(itens, tamanho)` / `remover_duplicados(itens, campo)` / `achatar_lista` | Listas |
| `agrupar_por` / `ordenar_por` / `filtrar_por(**condicoes)` / `contar_ocorrencias` | Listas de dicts (registros) |
| `somar_campo` / `extrair_campo` / `primeiro(**condicoes)` / `ultimo` | Consultas rápidas |
| `diferenca_listas` / `intersecao_listas` / `zipar_para_dicionarios(cabecalho, linhas)` | Comparar e montar registros |

```python
from core.rpa import variaveis

preco = variaveis.obter_valor(resposta, "dados.itens[0].preco", 0)
for lote in variaveis.dividir_em_lotes(registros, 100):
    api_post("/importar", json=lote)
```

## ➕ Extensões nos módulos existentes

| Módulo / arquivo | Funções novas |
|---|---|
| `arquivo` (`core/rpa/arquivo.py`) | `ler_json`, `escrever_json`, `ler_ini`, `escrever_ini`, `calcular_hash`, `comparar_arquivos`, `ler_ultimas_linhas`, `contar_linhas_arquivo`, `substituir_no_arquivo`, `juntar_arquivos`, `dividir_arquivo`, `tamanho_arquivo` |
| `dados` (`core/rpa/dados.py`) | `renomear_colunas`, `remover_duplicados`, `preencher_vazios`, `substituir_valores`, `ordenar_df`, `selecionar_colunas`, `dividir_df`, `amostrar_df`, `resumo_estatistico`, `dataframe_para_markdown`, `tratar_datas`, `calcular_percentual`, `pivotar`, `derreter` |
| `api` (`core/rpa/api.py`) | `ClienteAPI.api_patch/api_head/api_upload/api_download` + `api_put`, `api_delete`, `api_patch`, `api_upload`, `api_download` |
| `email` (`core/rpa/email.py`) | `enviar_email(..., html=True, cc=, bcc=, responder_para=)`, `enviar_email_html`, `testar_smtp` |
| `tracktab` (`core/rpa/tracktab.py`) | `Elemento.alternativas`, `obter`, `buscar`, `listar_nomes`, `para_lista`, `exportar_csv`, `resumo`, `combinar`, `montar_robo`, `zip_do_robo`, `gerar_robo` |

### Robô a partir da Capivara Captura

`tracktab.gerar_robo("capivara-captura.json", "robos/", nome="emitir-nota")` cria a pasta
de um robô (`rpa.json`, `main.py`, `README.md`) com os seletores como constantes (lista com os
seletores capturados quando há mais de um, para o robô se corrigir sozinho) e um passo
por elemento, na ordem da captura: `input`/`textarea` → `escrever_texto` com o valor de
`entrada` (ou do item da fila); `select` → `selecionar_opcao`; o resto → `clicar_elemento`.
Campos de senha leem do cofre (`agente.asset("<robo>_senha")`). Na Lagoa: aba
**Automações → Gerar robô da captura** (prévia, baixar .zip ou instalar direto;
`POST /api/orq/captura/<gerar|zip|instalar>`, permissão `pacotes.instalar`).

### Navegador (novas ações em `core/rpa/browser.py`)

| Função | O que faz |
|---|---|
| `obter_texto_pagina()` / `obter_html()` | Texto visível / HTML completo |
| `contar_elementos(seletor)` | Quantos elementos casam |
| `aguardar_pagina_carregar()` | Espera `document.readyState` |
| `aguardar_texto_na_pagina(texto)` | Espera texto aparecer |
| `aguardar_elemento_sumir(seletor)` | Espera o elemento sumir |
| `clicar_se_existir(seletor)` | Clica só se existir |
| `limpar_campo(seletor)` / `focar_elemento(seletor)` | Limpa / foca |
| `executar_js(script, *args)` | Executa JavaScript |
| `obter_opcoes_select(seletor)` / `obter_valor_select(seletor)` | Opções / valor do select |
| `ler_tabela(seletor)` | Tabela HTML → lista de linhas |
| `capturar_elemento(seletor, nome)` | Print só do elemento |
| `obter_cookies()` / `adicionar_cookie(...)` | Cookies da sessão |
| `salvar_cookies(caminho)` / `carregar_cookies(caminho)` | Persistência de cookies |
| `abrir_nova_aba(url=None)` / `fechar_aba_atual()` / `mudar_para_aba(indice=-1)` | Abas |
| `aceitar_alerta()` / `recusar_alerta()` / `obter_texto_alerta()` | Alertas/diálogos |

> Resumo: **+50 funções novas** (texto, validação BR, banco, segurança, sistema,
> notificações) **+ extensões** em arquivos, dados, API, e-mail, navegador e
> TrackTab. Tudo coberto por pytest (`tests/test_texto.py`,
> `test_validacao.py`, `test_banco.py`, `test_rpa_seguranca.py` e
> `test_utilidades.py`).
