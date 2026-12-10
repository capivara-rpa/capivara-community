"use strict";

// ============================================================
//  Lagoa · orquestrador de robôs
// ============================================================
const INTERVALO_MS = 2000;

const estado = {
    aba: "jobs",
    filtro: "todos",
    jobInfo: {},
    maquinaInfo: {},
    itemInfo: {},
    processos: [],
    maquinas: [],
    jobs: [],
    triggers: [],
    congelamentos: [],
    filas: [],
    itensPorFila: {},
    filaSelecionada: null,
    assets: [],
    auditoria: [],
    usuarios: [],
    papeis: [],
    permissoes: [],
    alertas: [],
    sla: {},
    sessao: null,
    auth: false,
    tokenNovo: null,
    instaladorMaquina: null,
    filtroItem: "todos",
    auditoriaPagina: 1,
    auditoriaLimite: 30,
    auditoriaAtor: "",
    auditoriaAcao: "",
    auditoriaCarregada: false,
    jobAberto: null,
    visaoAgenda: "lista",
    calendario: { ano: new Date().getFullYear(), mes: new Date().getMonth() + 1, eventos: [] },
    processoVariaveis: null,
    fluxos: [],
    fluxoEditando: null,
    fluxoRascunho: [],
    pddAtual: null,
    acessoEditando: null,
    papelEditando: null,
    licenca: null,
    integracoes: null,
    aprovacoes: null,
    roi: null,
    roiDias: 30,
    aprovacoesPendentes: 0,
};

const el = {
    resumo: document.getElementById("resumo"),
    painelDesempenho: document.getElementById("painel-desempenho"),
    taxaAnel: document.getElementById("taxa-anel"),
    taxaValor: document.getElementById("taxa-valor"),
    taxaDetalhe: document.getElementById("taxa-detalhe"),
    grafico: document.getElementById("grafico-execucoes"),
    graficoLegenda: document.getElementById("grafico-legenda"),
    graficoTotal: document.getElementById("grafico-total"),
    btnAgendaLista: document.getElementById("btn-agenda-lista"),
    btnAgendaCalendario: document.getElementById("btn-agenda-calendario"),
    calendario: document.getElementById("calendario"),
    tabelaTriggers: document.getElementById("tabela-triggers"),
    calendarioTitulo: document.getElementById("calendario-titulo"),
    calendarioLegenda: document.getElementById("calendario-legenda"),
    calendarioGrade: document.getElementById("calendario-grade"),
    calPrev: document.getElementById("cal-prev"),
    calNext: document.getElementById("cal-next"),
    calHoje: document.getElementById("cal-hoje"),
    dialogVariaveis: document.getElementById("dialog-variaveis"),
    formVariaveis: document.getElementById("form-variaveis"),
    variaveisProcesso: document.getElementById("variaveis-processo"),
    variaveisTexto: document.getElementById("variaveis-texto"),
    variaveisErro: document.getElementById("variaveis-erro"),
    variaveisCancelar: document.getElementById("variaveis-cancelar"),
    jobs: document.getElementById("corpo-jobs"),
    triggers: document.getElementById("corpo-triggers"),
    filas: document.getElementById("corpo-filas"),
    itens: document.getElementById("corpo-itens"),
    detalheFila: document.getElementById("detalhe-fila"),
    detalheFilaTitulo: document.getElementById("detalhe-fila-titulo"),
    detalheFilaFechar: document.getElementById("detalhe-fila-fechar"),
    assets: document.getElementById("corpo-assets"),
    filtros: document.getElementById("filtros"),
    conexao: document.getElementById("conexao"),
    conexaoTexto: document.getElementById("conexao-texto"),
    modal: document.getElementById("modal"),
    form: document.getElementById("form-job"),
    campoProcesso: document.getElementById("campo-processo"),
    campoMaquina: document.getElementById("campo-maquina"),
    campoTag: document.getElementById("campo-tag"),
    campoObs: document.getElementById("campo-obs"),
    btnNovo: document.getElementById("btn-novo"),
    btnCancelarModal: document.getElementById("btn-cancelar-modal"),
    formTrigger: document.getElementById("form-trigger"),
    btnNovoTrigger: document.getElementById("btn-novo-trigger"),
    trCancelar: document.getElementById("tr-cancelar"),
    trProcesso: document.getElementById("tr-processo"),
    trMaquina: document.getElementById("tr-maquina"),
    trTipo: document.getElementById("tr-tipo"),
    trIntervalo: document.getElementById("tr-intervalo"),
    trHora: document.getElementById("tr-hora"),
    trCron: document.getElementById("tr-cron"),
    trTag: document.getElementById("tr-tag"),
    campoHora: document.getElementById("campo-hora"),
    campoCron: document.getElementById("campo-cron"),
    trDias: document.getElementById("tr-dias"),
    trFins: document.getElementById("tr-fins"),
    trFeriados: document.getElementById("tr-feriados"),
    formCongelamento: document.getElementById("form-congelamento"),
    btnNovoCongelamento: document.getElementById("btn-novo-congelamento"),
    cgCancelar: document.getElementById("cg-cancelar"),
    cgNome: document.getElementById("cg-nome"),
    cgTipo: document.getElementById("cg-tipo"),
    cgDia: document.getElementById("cg-dia"),
    cgData: document.getElementById("cg-data"),
    cgInicio: document.getElementById("cg-inicio"),
    cgFim: document.getElementById("cg-fim"),
    campoCgDia: document.getElementById("campo-cg-dia"),
    campoCgData: document.getElementById("campo-cg-data"),
    congelamentos: document.getElementById("corpo-congelamentos"),
    automacoes: document.getElementById("corpo-automacoes"),
    formPacote: document.getElementById("form-pacote"),
    pacoteArquivo: document.getElementById("au-arquivo"),
    pacoteSenha: document.getElementById("tr-senha-pacote"),
    pacoteResultado: document.getElementById("pacote-resultado"),
    formPacoteGit: document.getElementById("form-pacote-git"),
    pacoteGitUrl: document.getElementById("au-git-url"),
    pacoteGitRef: document.getElementById("au-git-ref"),
    formAsset: document.getElementById("form-asset"),
    asNome: document.getElementById("as-nome"),
    asUsuario: document.getElementById("as-usuario"),
    asValor: document.getElementById("as-valor"),
    asTipo: document.getElementById("as-tipo"),
    asDesc: document.getElementById("as-desc"),
    corpoAuditoria: document.getElementById("corpo-auditoria"),
    auditLimite: document.getElementById("audit-limite"),
    auditAnterior: document.getElementById("audit-anterior"),
    auditProximo: document.getElementById("audit-proximo"),
    auditInfo: document.getElementById("audit-info"),
    auditFiltroAtor: document.getElementById("audit-filtro-ator"),
    auditFiltroAcao: document.getElementById("audit-filtro-acao"),
    auditLimpar: document.getElementById("audit-limpar"),
    formFila: document.getElementById("form-fila"),
    fiNome: document.getElementById("fi-nome"),
    fiProcesso: document.getElementById("fi-processo"),
    fiDesc: document.getElementById("fi-desc"),
    formItens: document.getElementById("form-itens"),
    fiItensJson: document.getElementById("fi-itens-json"),
    fiRefCampo: document.getElementById("fi-ref-campo"),
    fiPrioridade: document.getElementById("fi-prioridade"),
    usuarios: document.getElementById("corpo-usuarios"),
    papeis: document.getElementById("corpo-papeis"),
    formUsuario: document.getElementById("form-usuario"),
    usNome: document.getElementById("us-nome"),
    usEmail: document.getElementById("us-email"),
    usSenha: document.getElementById("us-senha"),
    usPapeis: document.getElementById("us-papeis-lista"),
    usAdmin: document.getElementById("us-admin"),
    dialogUsuario: document.getElementById("dialog-usuario"),
    usuarioTitulo: document.getElementById("usuario-titulo"),
    btnNovoUsuario: document.getElementById("btn-novo-usuario"),
    formAcesso: document.getElementById("form-acesso"),
    dialogAcesso: document.getElementById("dialog-acesso"),
    acessoTitulo: document.getElementById("acesso-titulo"),
    acessoEmail: document.getElementById("acesso-email"),
    acessoPapeis: document.getElementById("acesso-papeis"),
    acessoAdmin: document.getElementById("acesso-admin"),
    acessoAtivo: document.getElementById("acesso-ativo"),
    formPapel: document.getElementById("form-papel"),
    papelTitulo: document.getElementById("papel-titulo"),
    dialogPapel: document.getElementById("dialog-papel"),
    btnNovoPapel: document.getElementById("btn-novo-papel"),
    paNome: document.getElementById("pa-nome"),
    paPerfil: document.getElementById("pa-perfil"),
    paPermissoes: document.getElementById("pa-permissoes"),
    usuarioArea: document.getElementById("usuario-area"),
    usuarioNome: document.getElementById("usuario-nome"),
    usuarioNomeSidebar: document.getElementById("sidebar-usuario-nome"),
    usuarioIniciais: document.getElementById("sidebar-usuario-iniciais"),
    btnSair: document.getElementById("btn-sair"),
    btnSairTopo: document.getElementById("btn-sair-topo"),
    dialogLogin: document.getElementById("dialog-login"),
    formLogin: document.getElementById("form-login"),
    loginEmail: document.getElementById("login-email"),
    loginSenha: document.getElementById("login-senha"),
    loginErro: document.getElementById("login-erro"),
    listaSla: document.getElementById("lista-sla"),
    slaTotal: document.getElementById("sla-total"),
    linkCsv: document.getElementById("link-csv"),
    formMaquina: document.getElementById("form-maquina"),
    mqNome: document.getElementById("mq-nome"),
    mqTags: document.getElementById("mq-tags"),
    mqInfo: document.getElementById("mq-info"),
    dispositivos: document.getElementById("corpo-dispositivos"),
    tokenNovo: document.getElementById("token-novo"),
    dialogInstalador: document.getElementById("dialog-instalador"),
    instaladorMaquina: document.getElementById("instalador-maquina"),
    instaladorBaixar: document.getElementById("instalador-baixar-de-novo"),
    topoTitulo: document.getElementById("topo-titulo"),
    topoSubtitulo: document.getElementById("topo-subtitulo"),
    formFilaProcessos: document.getElementById("form-fila-processos"),
    fiProcessos: document.getElementById("fi-processos"),
    filtrosItens: document.getElementById("filtros-itens"),
    dialogJob: document.getElementById("dialog-job"),
    jobTitulo: document.getElementById("job-titulo"),
    jobResumo: document.getElementById("job-resumo"),
    jobAcoes: document.getElementById("job-acoes"),
    jobTrace: document.getElementById("job-trace"),
    jobFechar: document.getElementById("job-fechar"),
    btnNovoFluxo: document.getElementById("btn-novo-fluxo"),
    formFluxo: document.getElementById("form-fluxo"),
    pdNome: document.getElementById("pd-nome"),
    pdExecucoes: document.getElementById("pd-execucoes"),
    pdTipo: document.getElementById("pd-tipo"),
    pdPessoas: document.getElementById("pd-pessoas"),
    pdTempo: document.getElementById("pd-tempo"),
    pdDescricao: document.getElementById("pd-descricao"),
    pdPassosTexto: document.getElementById("pd-passos-texto"),
    pdGerarTexto: document.getElementById("pd-gerar-texto"),
    pdPassos: document.getElementById("pd-passos"),
    pdCanvas: document.getElementById("pd-canvas"),
    pdCancelar: document.getElementById("pd-cancelar"),
    pdErro: document.getElementById("pd-erro"),
    fluxos: document.getElementById("corpo-fluxos"),
    dialogPdd: document.getElementById("dialog-pdd"),
    pddTitulo: document.getElementById("pdd-titulo"),
    pddTexto: document.getElementById("pdd-texto"),
    pddFechar: document.getElementById("pdd-fechar"),
    pddImprimir: document.getElementById("pdd-imprimir"),
    pddBaixar: document.getElementById("pdd-baixar"),
    licencaInfo: document.getElementById("licenca-info"),
    formLicenca: document.getElementById("form-licenca"),
    licencaChave: document.getElementById("licenca-chave"),
    licencaErro: document.getElementById("licenca-erro"),
    licencaInstalacao: document.getElementById("licenca-instalacao"),
    btnLicencaVerificar: document.getElementById("btn-licenca-verificar"),
    licencaRemover: document.getElementById("licenca-remover"),
};

// ---------- utilitários ----------
function escapar(texto) {
    return String(texto ?? "").replace(/[&<>"']/g, (c) => ({
        "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    }[c]));
}
function slugNome(texto) {
    return String(texto || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase()
        .replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "") || "maquina";
}
function ativoBool(valor) {
    return valor === true || Number(valor) === 1 || String(valor).toLowerCase() === "true";
}
function hora(iso) { return iso ? iso.slice(11, 19) : "—"; }
function haQuanto(iso) {
    if (!iso) return "";
    const seg = (Date.now() - new Date(iso.replace(" ", "T"))) / 1000;
    if (seg < 60) return `há ${Math.max(1, Math.round(seg))}s`;
    if (seg < 3600) return `há ${Math.round(seg / 60)}min`;
    return `há ${Math.round(seg / 3600)}h`;
}
function duracao(inicio, fim) {
    if (!inicio) return "—";
    const a = new Date(inicio.replace(" ", "T"));
    const b = fim ? new Date(fim.replace(" ", "T")) : new Date();
    const s = Math.max(0, (b - a) / 1000);
    if (s < 60) return `${s.toFixed(0)}s`;
    return `${Math.floor(s / 60)}m ${Math.round(s % 60)}s`;
}
function duracaoSegundos(valor) {
    const s = Math.max(0, Number(valor) || 0);
    if (s < 60) return `${Math.round(s)}s`;
    return `${Math.floor(s / 60)}m ${Math.round(s % 60)}s`;
}
function corJob(status) { return estado.jobInfo[status]?.cor || "#8A8378"; }
function rotuloJob(status) { return estado.jobInfo[status]?.rotulo || status; }
function corItem(status) { return estado.itemInfo[status]?.cor || "#8A8378"; }
function rotuloItem(status) { return estado.itemInfo[status]?.rotulo || status; }

async function buscarJSON(url, opcoes) {
    const resp = await fetch(url, { cache: "no-store", ...opcoes });
    if (!resp.ok) {
        const dados = await resp.json().catch(() => ({}));
        const detalhe = dados.detalhe ? ` ${dados.detalhe}` : "";
        throw new Error(dados.erro ? `${dados.erro}${detalhe}` : `HTTP ${resp.status}`);
    }
    return resp.json();
}

async function enviarJSON(url, corpo) {
    return buscarJSON(url, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(corpo || {}),
    });
}

// ---------- carga ----------
async function carregar() {
    try {
        const dados = await buscarJSON("/api/orq/painel");
        Object.assign(estado, {
            jobInfo: dados.job_info,
            maquinaInfo: dados.maquina_info,
            itemInfo: dados.item_info || {},
            processos: dados.processos,
            maquinas: dados.maquinas,
            jobs: dados.jobs,
            triggers: dados.triggers || [],
            congelamentos: dados.congelamentos || [],
            filas: dados.filas || [],
            itensPorFila: dados.itens_por_fila || {},
            assets: dados.assets || [],
            // depois que a aba Auditoria busca a própria lista (com filtros), o painel não a troca
            auditoria: estado.auditoriaCarregada ? estado.auditoria : (dados.auditoria || []),
            usuarios: dados.usuarios || [],
            papeis: dados.papeis || [],
            permissoes: dados.permissoes || [],
            alertas: dados.alertas || [],
            aprovacoesPendentes: dados.aprovacoes_pendentes || 0,
            publicacao: dados.publicacao || { processos: {}, versao_lagoa: null },
            fluxos: dados.fluxos || [],
            sla: dados.sla || {},
            licenca: dados.licenca || null,
            plano: dados.plano || null,
            auth: !!dados.auth,
            sessao: dados.sessao || null,
        });
        marcarConexao(true);
        renderAuth();
        renderResumo(dados.resumo);
        renderDesempenho(dados.resumo);
        renderDispositivos();
        renderFiltros();
        renderJobs();
        renderTriggers();
        renderCongelamentos();
        renderAutomacoes();
        renderFilas();
        renderItens();
        renderAssets();
        renderAuditoria();
        if (estado.auditoriaCarregada
            && Date.now() - (estado.auditoriaCarregadaEm || 0) > 10000
            && !document.getElementById("aba-auditoria")?.classList.contains("oculto")) {
            carregarAuditoria();
        }
        renderUsuarios();
        renderPapeis();
        renderSeletorPermissoes();
        renderCheckboxesPerfis(el.usPapeis, perfisMarcados(el.usPapeis));
        renderCheckboxesPerfis(el.acessoPapeis, perfisMarcados(el.acessoPapeis));
        renderFluxos();
        renderSla();
        renderLicenca();
        travarRecursos();
        renderContadorAprovacoes();
        if (estado.aba === "aprovacoes") carregarAprovacoes();
        preencherProcessosSelects();
        if (estado.visaoAgenda === "calendario") {
            carregarCalendario().catch(() => { /* mantém o último render */ });
        }
        if (estado.jobAberto && el.dialogJob.open) {
            atualizarJob(estado.jobAberto).catch(() => { /* ignora */ });
        }
    } catch (erro) {
        if (String(erro.message).includes("401")) abrirLogin();
        marcarConexao(false, erro.message);
    }
}

// ---------- autenticação ----------
function abrirLogin() {
    if (el.dialogLogin && !el.dialogLogin.open) el.dialogLogin.showModal();
}

function fecharLogin() {
    if (el.dialogLogin && el.dialogLogin.open) el.dialogLogin.close();
}

function obterIniciais(nome) {
    if (!nome) return "C";
    const partes = nome.trim().split(/\s+/);
    if (partes.length === 1) {
        const p = partes[0];
        return (p[0] + (p[1] || "")).toUpperCase();
    }
    return (partes[0][0] + partes[partes.length - 1][0]).toUpperCase();
}

function renderAuth() {
    const logado = !!estado.sessao;
    const usuario = estado.sessao?.usuario || estado.sessao || {};
    const nome = usuario.nome || usuario.email || "Capivara";
    if (el.usuarioArea) el.usuarioArea.hidden = !logado;
    if (logado && el.usuarioNome) el.usuarioNome.textContent = nome;
    if (el.usuarioNomeSidebar) el.usuarioNomeSidebar.textContent = nome;
    if (el.usuarioIniciais) el.usuarioIniciais.textContent = obterIniciais(usuario.nome || nome);
    if (estado.auth && !logado) abrirLogin();
}

async function entrar(evento) {
    evento.preventDefault();
    el.loginErro.textContent = "";
    try {
        const dados = await enviarJSON("/api/orq/login", {
            email: el.loginEmail.value.trim(),
            senha: el.loginSenha.value,
        });
        if (!dados.ok) throw new Error(dados.erro || "credenciais inválidas");
        el.loginSenha.value = "";
        fecharLogin();
        carregar();
    } catch (erro) {
        el.loginErro.textContent = erro.message;
    }
}

async function sair() {
    try { await enviarJSON("/api/orq/logout", {}); } catch { /* ignore */ }
    estado.sessao = null;
    carregar();
}

function marcarConexao(ok, detalhe = "") {
    el.conexao.classList.toggle("ok", ok);
    el.conexao.classList.toggle("erro", !ok);
    el.conexaoTexto.textContent = ok ? "conectado" : `offline${detalhe ? " · " + detalhe : ""}`;
}

// ---------- resumo ----------
function renderResumo(r) {
    const cartoes = [
        { v: r.maquinas_online, rot: "Máquinas online", cor: "#1FA463", icone: "🖥" },
        { v: r.maquinas_offline, rot: "Máquinas offline", cor: "#8A8378", icone: "☁" },
        { v: r.pendentes, rot: "Pendentes", cor: "#E0A400", icone: "◷" },
        { v: r.em_execucao, rot: "Em execução", cor: "#1F5FD1", icone: "▶" },
        { v: r.concluidos, rot: "Concluídos", cor: "#1FA463", icone: "✓" },
        { v: r.falhas, rot: "Falhas", cor: "#C0392B", icone: "✕" },
    ];
    el.resumo.innerHTML = cartoes.map((c) => `
        <div class="cartao" style="--cor:${c.cor}">
            <span class="cartao-icone" aria-hidden="true">${c.icone}</span>
            <div class="valor" style="color:${c.cor}">${c.v ?? 0}</div>
            <div class="rotulo">${c.rot}</div>
        </div>`).join("");
}

// ---------- desempenho ----------
function renderDesempenho(r) {
    if (!el.painelDesempenho) return;
    const taxa = Math.max(0, Math.min(100, Number(r?.taxa_sucesso || 0)));
    const finalizados = Number(r?.finalizados || 0);
    const historico = Array.isArray(r?.historico) ? r.historico : [];
    const total7d = Number(r?.execucoes_7d || 0);

    if (el.taxaAnel) el.taxaAnel.style.setProperty("--pct", taxa);
    if (el.taxaValor) el.taxaValor.textContent = `${taxa.toLocaleString("pt-BR", { maximumFractionDigits: 1 })}%`;
    if (el.taxaDetalhe) {
        el.taxaDetalhe.textContent = finalizados
            ? `${Number(r?.concluidos || 0)} concluído(s) de ${finalizados} finalizado(s).`
            : "Nenhuma execução finalizada ainda.";
    }
    if (el.graficoTotal) {
        el.graficoTotal.textContent = `${total7d} execu\u00e7\u00e3o(\u00f5es) nos \u00faltimos 7 dias`;
    }

    const statuses = [
        { chave: "concluido", rotulo: "Concluídos", cor: "#1FA463" },
        { chave: "falhou", rotulo: "Falhas", cor: "#C0392B" },
        { chave: "cancelado", rotulo: "Cancelados", cor: "#8A8378" },
        { chave: "em_execucao", rotulo: "Em execução", cor: "#1F5FD1" },
        { chave: "pendente", rotulo: "Pendentes", cor: "#E0A400" },
    ];
    if (el.graficoLegenda) {
        const totais = {};
        historico.forEach((dia) => {
            statuses.forEach((s) => { totais[s.chave] = (totais[s.chave] || 0) + Number(dia[s.chave] || 0); });
        });
        el.graficoLegenda.innerHTML = statuses.map((s) => `
            <span><i style="--cor:${s.cor}"></i>${s.rotulo} (${totais[s.chave] || 0})</span>`).join("");
    }
    if (!el.grafico) return;
    if (!historico.length) {
        el.grafico.innerHTML = `<p class="grafico-vazio">Sem execuções no período.</p>`;
        return;
    }
    const maximo = Math.max(1, ...historico.map((dia) => Number(dia.total || 0)));
    el.grafico.innerHTML = historico.map((dia) => {
        const total = Number(dia.total || 0);
        const segmentos = statuses.map((s) => {
            const quantidade = Number(dia[s.chave] || 0);
            if (!quantidade) return "";
            const altura = Math.max(2, Math.round((quantidade / maximo) * 100));
            return `<div class="grafico-seg" style="--cor:${s.cor};height:${altura}%" title="${s.rotulo}: ${quantidade}"></div>`;
        }).join("");
        return `
            <div class="grafico-dia" title="${escapar(dia.data)}: ${total} execução(ões)">
                <div class="grafico-barras">${segmentos}</div>
                <span class="grafico-rotulo">${escapar(dia.rotulo || "")}</span>
            </div>`;
    }).join("");
}

// ---------- dispositivos (gestão de máquinas) ----------
function renderDispositivos() {
    if (!el.dispositivos) return;
    if (!estado.maquinas.length) {
        el.dispositivos.innerHTML =
            `<tr><td colspan="6"><p class="vazio">Nenhuma máquina cadastrada. Cadastre acima ou suba um agente.</p></td></tr>`;
        return;
    }
    el.dispositivos.innerHTML = estado.maquinas.map((m) => {
        const info = estado.maquinaInfo[m.estado] || {};
        const nome = escapar(m.nome);
        const token = m.tem_token
            ? `<span class="badge" style="--cor:#1FA463"><span class="ponto"></span>emitido</span>`
            : `<span class="badge" style="--cor:#8A8378"><span class="ponto"></span>sem token</span>`;
        const acaoToken = m.tem_token
            ? `<button class="acao" data-maq="revogar" data-nome="${nome}">Revogar token</button>`
            : `<button class="acao" data-maq="token" data-nome="${nome}">Gerar token</button>`;
        const versaoLagoa = estado.publicacao?.versao_lagoa;
        const desatualizado = m.versao_agente && versaoLagoa && !String(m.versao_agente).endsWith("+binario")
            && m.versao_agente !== versaoLagoa;
        const versao = m.versao_agente
            ? `<div class="obs">agente ${escapar(m.versao_agente)}${desatualizado ? ' <span class="tag atencao">desatualizado</span>' : ""}</div>`
            : "";
        return `
            <tr>
                <td>${nome}${m.info ? `<div class="obs">${escapar(m.info)}</div>` : ""}${versao}</td>
                <td><span class="badge" style="--cor:${m.cor}"><span class="ponto"></span>
                    ${escapar(info.rotulo || m.estado)}</span></td>
                <td>${m.tags ? escapar(m.tags) : "—"}</td>
                <td class="num">${m.ultima_atividade ? haQuanto(m.ultima_atividade) : "nunca"}</td>
                <td>${token}</td>
                <td>
                    <button class="acao" data-maq="comandos" data-nome="${nome}">Tela e agente</button>
                    <button class="acao" data-maq="editar" data-nome="${nome}">Editar</button>
                    <button class="acao" data-maq="instalador" data-nome="${nome}">Baixar instalador</button>
                    ${acaoToken}
                    <button class="acao" data-maq="remover" data-nome="${nome}">Remover</button>
                </td>
            </tr>`;
    }).join("");
}

async function criarMaquina(evento) {
    evento.preventDefault();
    const nome = el.mqNome.value.trim();
    const tags = el.mqTags.value.trim();
    try {
        await enviarJSON("/api/orq/maquinas", {
            nome,
            tags: tags || null,
            info: el.mqInfo.value.trim() || null,
            ator: "painel",
        });
        el.formMaquina.reset();
        await baixarInstalador(nome, tags);
    } catch (erro) {
        avisar("Não foi possível cadastrar a máquina: " + erro.message);
    }
}

async function baixarInstalador(nome, tags, confirmar = false) {
    const maquina = estado.maquinas.find((m) => m.nome === nome);
    if (confirmar && maquina?.tem_token && !confirm(
        `O instalador leva um token novo para "${nome}". O agente que já roda nessa máquina `
        + "desconecta até ser reinstalado com este pacote (ou receber o token novo). Continuar?")) return;
    try {
        const resposta = await fetch(`/api/orq/maquinas/${encodeURIComponent(nome)}/instalador`, {
            method: "POST",
            cache: "no-store",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ ator: "painel", tags: tags || null }),
        });
        if (!resposta.ok) {
            const dados = await resposta.json().catch(() => ({}));
            const detalhe = dados.detalhe ? ` ${dados.detalhe}` : "";
            throw new Error(dados.erro ? `${dados.erro}${detalhe}` : `HTTP ${resposta.status}`);
        }
        const disposicao = resposta.headers.get("Content-Disposition") || "";
        const encontrado = /filename="([^"]+)"/.exec(disposicao);
        const arquivo = encontrado?.[1] || `capivara-agente-${slugNome(nome)}.zip`;
        const url = URL.createObjectURL(await resposta.blob());
        const link = document.createElement("a");
        link.href = url;
        link.download = arquivo;
        document.body.appendChild(link);
        link.click();
        link.remove();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
        estado.instaladorMaquina = nome;
        if (el.instaladorMaquina) el.instaladorMaquina.textContent = nome;
        if (el.dialogInstalador && !el.dialogInstalador.open) el.dialogInstalador.showModal();
        carregar();
    } catch (erro) {
        avisar("Não foi possível gerar o instalador: " + erro.message);
    }
}

async function editarMaquina(nome) {
    const maquina = estado.maquinas.find((m) => m.nome === nome) || {};
    const tags = prompt(`Tags de "${nome}" (separadas por vírgula):`, maquina.tags || "");
    if (tags === null) return;
    const info = prompt(`Observação de "${nome}":`, maquina.info || "");
    if (info === null) return;
    try {
        await enviarJSON(`/api/orq/maquinas/${encodeURIComponent(nome)}/editar`, {
            tags, info, ator: "painel",
        });
        carregar();
    } catch (erro) {
        avisar("Falha ao editar a máquina: " + erro.message);
    }
}

async function removerMaquina(nome) {
    if (!confirm(`Remover a máquina "${nome}"? Robôs que a usam perderão o vínculo.`)) return;
    try {
        await enviarJSON(`/api/orq/maquinas/${encodeURIComponent(nome)}/remover`, { ator: "painel" });
        if (estado.tokenNovo && estado.tokenNovo.nome === nome) estado.tokenNovo = null;
        carregar();
    } catch (erro) {
        avisar("Falha ao remover a máquina: " + erro.message);
    }
}

async function emitirToken(nome) {
    try {
        const dados = await enviarJSON(`/api/orq/maquinas/${encodeURIComponent(nome)}/token`, {});
        estado.tokenNovo = { nome, token: dados.token };
        renderTokenNovo();
        carregar();
    } catch (erro) {
        avisar("Falha ao gerar o token: " + erro.message);
    }
}

async function revogarToken(nome) {
    if (!confirm(`Revogar o token de "${nome}"? O agente perderá o acesso até gerar outro.`)) return;
    try {
        await enviarJSON(`/api/orq/maquinas/${encodeURIComponent(nome)}/token/revogar`, {});
        if (estado.tokenNovo && estado.tokenNovo.nome === nome) estado.tokenNovo = null;
        carregar();
    } catch (erro) {
        avisar("Falha ao revogar o token: " + erro.message);
    }
}

function renderTokenNovo() {
    if (!el.tokenNovo) return;
    if (!estado.tokenNovo) {
        el.tokenNovo.classList.add("oculto");
        el.tokenNovo.innerHTML = "";
        return;
    }
    el.tokenNovo.classList.remove("oculto");
    el.tokenNovo.innerHTML =
        `Token de <strong>${escapar(estado.tokenNovo.nome)}</strong>` +
        ` — copie agora, não será exibido novamente:<br>` +
        `<code>${escapar(estado.tokenNovo.token)}</code>`;
}

// ---------- jobs ----------
const ORDEM_FILTROS = ["pendente", "em_execucao", "concluido", "falhou", "cancelado"];

function renderFiltros() {
    const opcoes = [{ chave: "todos", rotulo: "Todos" }]
        .concat(ORDEM_FILTROS.map((s) => ({ chave: s, rotulo: rotuloJob(s) })));
    el.filtros.innerHTML = opcoes.map((o) => `
        <button class="chip ${estado.filtro === o.chave ? "ativo" : ""}"
                onclick="filtrar('${o.chave}')">${escapar(o.rotulo)}</button>`).join("");
}

function filtrar(chave) {
    estado.filtro = chave;
    renderFiltros();
    renderJobs();
}

function renderJobs() {
    const jobs = estado.jobs.filter((j) => estado.filtro === "todos" || j.status === estado.filtro);
    if (!jobs.length) {
        el.jobs.innerHTML = `<tr><td colspan="8"><p class="vazio">Nenhum job neste filtro.</p></td></tr>`;
        return;
    }
    el.jobs.innerHTML = jobs.map((j) => {
        const cor = corJob(j.status);
        const trace = j.execucao_id
            ? `<button class="acionar" type="button" onclick="abrirJob(${j.id})">#${j.execucao_id}</button>`
            : "—";
        const cancelar = (j.status === "pendente" || j.status === "em_execucao")
            ? `<button class="acao" onclick="cancelarJob(${j.id})">Cancelar</button>`
            : "";
        const tag = j.requisito_tag ? ` <span class="tag">${escapar(j.requisito_tag)}</span>` : "";
        return `
            <tr>
                <td class="num">${j.id}</td>
                <td>
                    ${escapar(j.processo_nome || "(removido)")}${tag}
                    ${j.mensagem ? `<div class="obs">${escapar(j.mensagem)}</div>` : ""}
                </td>
                <td>${escapar(j.maquina_nome || "qualquer")}</td>
                <td><span class="badge ${j.status}" style="--cor:${cor}"><span class="ponto"></span>
                    ${escapar(rotuloJob(j.status))}</span></td>
                <td class="num">${hora(j.iniciado_em || j.criado_em)}</td>
                <td class="num">${duracao(j.iniciado_em, j.finalizado_em)}</td>
                <td>${trace}</td>
                <td class="acoes">
                    <button class="acao" onclick="abrirJob(${j.id})">Detalhes</button>
                    ${cancelar}
                </td>
            </tr>`;
    }).join("");
}

async function abrirJob(id) {
    estado.jobAberto = id;
    if (!el.dialogJob.open) el.dialogJob.showModal();
    el.jobTitulo.textContent = `Job #${id}`;
    el.jobResumo.innerHTML = `<p class="vazio">Carregando…</p>`;
    el.jobAcoes.innerHTML = "";
    el.jobTrace.innerHTML = `<p class="vazio">Carregando…</p>`;
    await atualizarJob(id);
}

async function atualizarJob(id) {
    const dados = await buscarJSON(`/api/orq/jobs/${id}`);
    const j = dados.job || {};
    const cor = corJob(j.status);
    el.jobTitulo.textContent = `Job #${j.id} · ${j.processo_nome || "(removido)"}`;
    el.jobResumo.innerHTML = `
        <div class="cartao"><span class="rotulo">Status</span>
            <span class="badge ${j.status}" style="--cor:${cor}"><span class="ponto"></span>
            ${escapar(rotuloJob(j.status))}</span></div>
        <div class="cartao"><span class="rotulo">Máquina</span>${escapar(j.maquina_nome || "qualquer")}</div>
        <div class="cartao"><span class="rotulo">Criado</span>${hora(j.criado_em)}</div>
        <div class="cartao"><span class="rotulo">Início</span>${j.iniciado_em ? hora(j.iniciado_em) : "—"}</div>
        <div class="cartao"><span class="rotulo">Fim</span>${hora(j.finalizado_em)}</div>
        <div class="cartao"><span class="rotulo">Duração</span>${duracao(j.iniciado_em, j.finalizado_em)}</div>
        ${j.origem ? `<div class="cartao"><span class="rotulo">Origem</span>${escapar(j.origem)}</div>` : ""}
        ${j.mensagem ? `<div class="job-msg">${escapar(j.mensagem)}</div>` : ""}
        ${j.entrada ? `<details class="job-entrada"><summary>Entrada do job</summary><pre>${escapar(formatarEntrada(j.entrada))}</pre></details>` : ""}
        ${(dados.anexos || []).length ? `<div class="job-anexos"><span class="rotulo">Print do erro</span>${dados.anexos.map((a) =>
            `<a href="/api/orq/anexos/${Number(a.id)}" target="_blank" rel="noopener" title="${escapar(a.nome)}">
                <img src="/api/orq/anexos/${Number(a.id)}" alt="Print do erro do job" loading="lazy"></a>`).join("")}</div>` : ""}`;
    const cancelar = (j.status === "pendente" || j.status === "em_execucao")
        ? `<button class="botao-secundario" onclick="cancelarJob(${j.id})">Cancelar job</button>`
        : "";
    const monitor = j.execucao_id
        ? `<button type="button" class="botao-secundario" onclick="abrirJob(${Number(j.id)})">Ver trace</button>`
        : "";
    el.jobAcoes.innerHTML = `${cancelar}${monitor}`;

    if (!j.execucao_id) {
        el.jobTrace.innerHTML = `<p class="vazio">Sem trace (job ainda não executou).</p>`;
        return;
    }
    const trace = await buscarJSON(`/api/execucoes/${j.execucao_id}`);
    renderTrace(trace.passos || []);
}

function renderTrace(passos) {
    if (!passos.length) {
        el.jobTrace.innerHTML = `<p class="vazio">Nenhum passo registrado.</p>`;
        return;
    }
    el.jobTrace.innerHTML = passos.map((p) => {
        const nivel = (p.nivel || "INFO").toUpperCase();
        return `<div class="trace-linha nivel-${nivel}">
            <span class="trace-hora">${hora(p.criado_em)}</span>
            <span class="trace-texto">${escapar(p.descricao || "")}${
                p.detalhe ? `<div class="detalhe">${escapar(p.detalhe)}</div>` : ""}</span>
        </div>`;
    }).join("");
}

function formatarEntrada(bruto) {
    try { return JSON.stringify(JSON.parse(bruto), null, 2); } catch { return String(bruto); }
}

// ---------- integrações: avisos, gatilhos por evento e chaves de API ----------
const NOMES_EVENTO = {
    job_falhou: "Job falhou",
    job_sla: "Passou do SLA",
    job_concluido: "Job concluído",
    aprovacao_pendente: "Aprovação pendente",
};
const NOMES_CANAL = { email: "E-mail", teams: "Teams", slack: "Slack", webhook: "Webhook" };
const NOMES_GATILHO = { webhook: "Webhook", pasta: "Pasta", email: "E-mail" };

async function carregarIntegracoes() {
    try {
        estado.integracoes = await buscarJSON("/api/orq/integracoes");
        renderIntegracoes();
    } catch (erro) {
        avisar(erro.message);
    }
}

function opcoesProcessos(vazio) {
    const opcoes = estado.processos.map((p) => `<option value="${p.id}">${escapar(p.nome)}</option>`).join("");
    return (vazio ? `<option value="">${escapar(vazio)}</option>` : "") + opcoes;
}

function renderIntegracoes() {
    const dados = estado.integracoes;
    if (!dados) return;
    const avProcesso = document.getElementById("av-processo");
    const valorAv = avProcesso.value;
    avProcesso.innerHTML = opcoesProcessos("todas as automações");
    avProcesso.value = valorAv;
    const gtProcesso = document.getElementById("gt-processo");
    const valorGt = gtProcesso.value;
    gtProcesso.innerHTML = opcoesProcessos("escolha a automação");
    gtProcesso.value = valorGt;
    const eventos = document.getElementById("av-eventos");
    if (!eventos.children.length) {
        eventos.innerHTML = Object.entries(NOMES_EVENTO).map(([chave, rotulo]) =>
            `<label><input type="checkbox" value="${chave}" ${chave === "job_falhou" ? "checked" : ""}> ${rotulo}</label>`).join("");
    }
    document.getElementById("av-smtp-aviso").classList.toggle("oculto", dados.smtp_configurado);

    const avisos = document.getElementById("corpo-avisos");
    avisos.innerHTML = dados.avisos.length ? dados.avisos.map((a) => `
        <tr>
            <td>${escapar(a.nome)}<div class="obs">${escapar(a.destino)}</div></td>
            <td>${escapar(NOMES_CANAL[a.canal] || a.canal)}${a.tem_segredo ? ' <span class="obs">· assinado</span>' : ""}</td>
            <td>${a.eventos.map((e) => `<span class="tag">${escapar(NOMES_EVENTO[e] || e)}</span>`).join(" ")}</td>
            <td class="num">${a.ultimo_envio ? haQuanto(a.ultimo_envio) : "nunca"}
                ${a.ultimo_erro ? `<div class="erro-linha">${escapar(a.ultimo_erro)}</div>` : ""}</td>
            <td>
                <button class="acao" data-integ="aviso-testar" data-id="${a.id}">Testar</button>
                <button class="acao" data-integ="aviso-ativo" data-id="${a.id}" data-ativo="${a.ativo ? 0 : 1}">${a.ativo ? "Pausar" : "Ativar"}</button>
                <button class="acao" data-integ="aviso-remover" data-id="${a.id}">Remover</button>
            </td>
        </tr>`).join("") : `<tr><td colspan="5"><p class="vazio">Nenhum aviso. Crie um acima para saber na hora quando um robô falhar.</p></td></tr>`;

    const gatilhos = document.getElementById("corpo-gatilhos-evento");
    gatilhos.innerHTML = dados.gatilhos_evento.length ? dados.gatilhos_evento.map((g) => {
        let detalhe = "";
        if (g.tipo === "pasta") detalhe = `${g.config.pasta || ""} ${g.config.padrao ? `(${g.config.padrao})` : ""}`;
        if (g.tipo === "email") detalhe = `${g.config.usuario || ""} @ ${g.config.servidor || ""}`;
        if (g.tipo === "webhook") detalhe = "POST /api/orq/webhooks/•••• (URL mostrada ao criar)";
        const status = g.ultimo_erro
            ? `<div class="erro-linha">${escapar(g.ultimo_erro)}</div>`
            : (g.ultima_verificacao ? `verificado ${haQuanto(g.ultima_verificacao)}` : "");
        return `
        <tr>
            <td>${escapar(g.nome)}<div class="obs">${escapar(detalhe)}</div></td>
            <td>${escapar(NOMES_GATILHO[g.tipo] || g.tipo)}</td>
            <td>${escapar(g.processo_nome || "—")}</td>
            <td class="num">${g.disparos}</td>
            <td><span class="badge" style="--cor:${g.ativo ? "#1FA463" : "#8A8378"}"><span class="ponto"></span>${g.ativo ? "ativo" : "pausado"}</span>${status ? `<div class="obs">${status}</div>` : ""}</td>
            <td>
                ${g.tipo !== "webhook" ? `<button class="acao" data-integ="gatilho-verificar" data-id="${g.id}">Verificar agora</button>` : ""}
                <button class="acao" data-integ="gatilho-ativo" data-id="${g.id}" data-ativo="${g.ativo ? 0 : 1}">${g.ativo ? "Pausar" : "Ativar"}</button>
                <button class="acao" data-integ="gatilho-remover" data-id="${g.id}">Remover</button>
            </td>
        </tr>`;
    }).join("") : `<tr><td colspan="6"><p class="vazio">Nenhum gatilho por evento.</p></td></tr>`;

    const chaves = document.getElementById("corpo-chaves");
    chaves.innerHTML = dados.tokens_api.length ? dados.tokens_api.map((t) => `
        <tr>
            <td>${escapar(t.nome)}</td>
            <td>${t.permissoes.map((p) => `<span class="tag">${escapar(p)}</span>`).join(" ")}</td>
            <td class="num">${t.ultimo_uso ? haQuanto(t.ultimo_uso) : "nunca"}</td>
            <td class="num">${haQuanto(t.criado_em)}</td>
            <td><button class="acao" data-integ="chave-remover" data-id="${t.id}">Revogar</button></td>
        </tr>`).join("") : `<tr><td colspan="5"><p class="vazio">Nenhuma chave de API.</p></td></tr>`;
}

function atualizarCamposAviso() {
    const canal = document.getElementById("av-canal").value;
    const destino = document.getElementById("av-destino");
    destino.placeholder = canal === "email" ? "e-mails, separados por vírgula" : "URL do webhook (https://...)";
    document.getElementById("av-segredo").classList.toggle("oculto", canal !== "webhook");
}

function atualizarCamposGatilho() {
    const tipo = document.getElementById("gt-tipo").value;
    document.querySelectorAll(".gt-campos").forEach((c) => c.classList.toggle("oculto", c.dataset.tipo !== tipo));
}

function mostrarSegredoUmaVez(alvo, titulo, valor, dica) {
    const caixa = document.getElementById(alvo);
    caixa.innerHTML = `<strong>${escapar(titulo)}</strong>
        <p class="dica">${escapar(dica)}</p>
        <code class="token-valor">${escapar(valor)}</code>
        <button type="button" class="acao" onclick="navigator.clipboard.writeText(${escapar(JSON.stringify(valor))}); avisar('Copiado.', 'ok')">Copiar</button>
        <button type="button" class="acao" onclick="this.parentElement.classList.add('oculto')">Fechar</button>`;
    caixa.classList.remove("oculto");
}

async function criarAviso(evento) {
    evento.preventDefault();
    const eventos = [...document.querySelectorAll("#av-eventos input:checked")].map((i) => i.value);
    const processo = document.getElementById("av-processo").value;
    try {
        await enviarJSON("/api/orq/avisos", {
            nome: document.getElementById("av-nome").value,
            canal: document.getElementById("av-canal").value,
            destino: document.getElementById("av-destino").value,
            segredo: document.getElementById("av-segredo").value || null,
            processo_id: processo ? Number(processo) : null,
            eventos,
        });
        evento.target.reset();
        atualizarCamposAviso();
        avisar("Aviso criado. Use Testar para conferir a entrega.", "ok");
        await carregarIntegracoes();
    } catch (erro) {
        avisar(erro.message);
    }
}

async function criarGatilhoEvento(evento) {
    evento.preventDefault();
    const tipo = document.getElementById("gt-tipo").value;
    const config = {};
    if (tipo === "pasta") {
        config.pasta = document.getElementById("gt-pasta").value;
        config.padrao = document.getElementById("gt-padrao").value || "*";
    }
    if (tipo === "email") {
        config.servidor = document.getElementById("gt-servidor").value;
        config.usuario = document.getElementById("gt-usuario").value;
        config.senha = document.getElementById("gt-senha").value;
        config.filtro_assunto = document.getElementById("gt-filtro").value;
    }
    try {
        const dados = await enviarJSON("/api/orq/gatilhos", {
            nome: document.getElementById("gt-nome").value,
            tipo,
            processo_id: Number(document.getElementById("gt-processo").value) || null,
            requisito_tag: document.getElementById("gt-tag").value || null,
            config,
        });
        evento.target.reset();
        atualizarCamposGatilho();
        if (dados.gatilho?.token) {
            mostrarSegredoUmaVez("gatilho-novo", "URL do webhook (aparece só agora)",
                `${location.origin}/api/orq/webhooks/${dados.gatilho.token}`,
                "Quem tiver esta URL consegue disparar a automação. Faça um POST com JSON: os dados chegam ao robô em entrada.");
        } else {
            avisar("Gatilho criado. O que já existe na pasta ou na caixa não dispara.", "ok");
        }
        await carregarIntegracoes();
    } catch (erro) {
        avisar(erro.message);
    }
}

async function criarChaveApi(evento) {
    evento.preventDefault();
    try {
        const dados = await enviarJSON("/api/orq/tokens-api", { nome: document.getElementById("ch-nome").value });
        evento.target.reset();
        mostrarSegredoUmaVez("chave-nova", "Chave de API (aparece só agora)", dados.token_api.token,
            "Guarde num lugar seguro. Ela dispara e consulta jobs; para revogar, use a tabela abaixo.");
        await carregarIntegracoes();
    } catch (erro) {
        avisar(erro.message);
    }
}

async function acaoIntegracao(botao) {
    const { integ: acao, id, ativo } = botao.dataset;
    const rotas = {
        "aviso-testar": [`/api/orq/avisos/${id}/testar`],
        "aviso-ativo": [`/api/orq/avisos/${id}/ativo`, { ativo: ativo === "1" }],
        "aviso-remover": [`/api/orq/avisos/${id}/remover`],
        "gatilho-verificar": [`/api/orq/gatilhos/${id}/verificar`],
        "gatilho-ativo": [`/api/orq/gatilhos/${id}/ativo`, { ativo: ativo === "1" }],
        "gatilho-remover": [`/api/orq/gatilhos/${id}/remover`],
        "chave-remover": [`/api/orq/tokens-api/${id}/remover`],
    };
    if (acao.endsWith("remover") && !confirm(acao === "chave-remover"
        ? "Revogar esta chave? Os sistemas que a usam param de funcionar."
        : "Remover? Esta ação não pode ser desfeita.")) return;
    try {
        const [rota, corpo] = rotas[acao];
        const resposta = await enviarJSON(rota, corpo || {});
        if (acao === "aviso-testar") {
            avisar(resposta.ok ? "Mensagem de teste enviada." : `Falhou: ${resposta.erro}`, resposta.ok ? "ok" : "erro");
        } else if (acao === "gatilho-verificar") {
            avisar(`Verificado: ${resposta.disparos} disparo(s)${resposta.erros ? `, ${resposta.erros} erro(s)` : ""}.`, resposta.erros ? "erro" : "ok");
        }
        await carregarIntegracoes();
    } catch (erro) {
        avisar(erro.message);
    }
}

document.getElementById("form-aviso")?.addEventListener("submit", criarAviso);
document.getElementById("form-gatilho")?.addEventListener("submit", criarGatilhoEvento);
document.getElementById("form-chave")?.addEventListener("submit", criarChaveApi);
document.getElementById("av-canal")?.addEventListener("change", atualizarCamposAviso);
document.getElementById("gt-tipo")?.addEventListener("change", atualizarCamposGatilho);
document.getElementById("aba-integracoes")?.addEventListener("click", (evento) => {
    const botao = evento.target.closest("[data-integ]");
    if (botao) acaoIntegracao(botao);
});
atualizarCamposGatilho();

// ---------- aprovações ----------
const ROTULO_APROVACAO = {
    aprovado: ["Aprovado", "#1FA463"],
    rejeitado: ["Rejeitado", "#C0392B"],
    expirado: ["Expirado", "#8A8378"],
};

function dataHoraCurta(iso) {
    if (!iso) return "—";
    const d = new Date(String(iso).replace(" ", "T"));
    return Number.isNaN(d.getTime()) ? String(iso)
        : d.toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" });
}

function renderContadorAprovacoes() {
    const contador = document.getElementById("contador-aprovacoes");
    if (!contador) return;
    const total = Number(estado.aprovacoesPendentes || 0);
    contador.textContent = total > 99 ? "99+" : String(total);
    contador.classList.toggle("oculto", total === 0);
}

async function carregarAprovacoes() {
    try {
        estado.aprovacoes = await buscarJSON("/api/orq/aprovacoes");
        estado.aprovacoesPendentes = estado.aprovacoes.pendentes.length;
        renderContadorAprovacoes();
        renderAprovacoes();
    } catch (erro) {
        if (!String(erro.message).includes("401")) avisar(erro.message);
    }
}

function renderAprovacoes() {
    const dados = estado.aprovacoes;
    if (!dados) return;
    const lista = document.getElementById("lista-aprovacoes");
    // não redesenha enquanto alguém digita o comentário
    if (lista.contains(document.activeElement) && document.activeElement.tagName === "TEXTAREA") return;
    lista.innerHTML = dados.pendentes.length ? dados.pendentes.map((a) => `
        <article class="cartao-aprovacao" data-id="${a.id}">
            <header>
                <strong>${escapar(a.titulo)}</strong>
                <span class="obs">#${a.id} · ${escapar(a.processo_nome || "sem automação")}${a.job_id ? ` · job #${a.job_id}` : ""} · ${escapar(a.maquina || "-")} · ${haQuanto(a.criado_em)}</span>
            </header>
            ${a.detalhe ? `<p class="detalhe">${escapar(a.detalhe)}</p>` : ""}
            <textarea rows="2" placeholder="comentário (opcional)"></textarea>
            <footer>
                <span class="obs">vale até ${escapar(dataHoraCurta(a.expira_em))}</span>
                <button type="button" class="acao perigo" data-decidir="nao">Rejeitar</button>
                <button type="button" class="botao-primario" data-decidir="sim">Aprovar</button>
            </footer>
        </article>`).join("")
        : `<p class="vazio">Nenhum robô esperando decisão agora.</p>`;
    document.getElementById("corpo-aprovacoes").innerHTML = dados.historico.length ? dados.historico.map((a) => {
        const [rotulo, cor] = ROTULO_APROVACAO[a.status] || [a.status, "#8A8378"];
        return `<tr>
            <td><strong>${escapar(a.titulo)}</strong>${a.comentario ? `<div class="obs">“${escapar(a.comentario)}”</div>` : ""}</td>
            <td>${escapar(a.processo_nome || "—")}${a.job_id ? `<div class="obs">job #${a.job_id}</div>` : ""}</td>
            <td><span class="badge" style="--cor:${cor}"><span class="ponto"></span>${rotulo}</span></td>
            <td>${escapar(a.decidido_por || "—")}</td>
            <td>${escapar(dataHoraCurta(a.decidido_em))}</td>
        </tr>`;
    }).join("") : `<tr><td colspan="5" class="vazio">Nenhuma decisão ainda.</td></tr>`;
}

document.getElementById("lista-aprovacoes")?.addEventListener("click", async (evento) => {
    const botao = evento.target.closest("[data-decidir]");
    if (!botao) return;
    const cartao = botao.closest(".cartao-aprovacao");
    const aprovado = botao.dataset.decidir === "sim";
    const comentario = cartao.querySelector("textarea")?.value.trim();
    if (!aprovado && !confirm("Rejeitar este pedido? O robô seguirá pelo caminho do \"não\".")) return;
    cartao.querySelectorAll("button").forEach((b) => { b.disabled = true; });
    try {
        await enviarJSON(`/api/orq/aprovacoes/${cartao.dataset.id}/decidir`, { aprovado, comentario });
        avisar(aprovado ? "Aprovado. O robô continua." : "Rejeitado.", "ok");
    } catch (erro) {
        avisar(erro.message);
    }
    document.activeElement?.blur();
    await carregarAprovacoes();
});

// ---------- resultados (ROI) ----------
const fmtNumero = (valor, casas = 0) => Number(valor || 0).toLocaleString("pt-BR",
    { minimumFractionDigits: casas, maximumFractionDigits: casas });
const fmtReais = (valor) => Number(valor || 0).toLocaleString("pt-BR", { style: "currency", currency: "BRL",
    maximumFractionDigits: Math.abs(valor) >= 1000 ? 0 : 2 });
const fmtHoras = (horas) => (horas >= 10 ? fmtNumero(horas) : fmtNumero(horas, 1)) + " h";

async function carregarRoi() {
    try {
        estado.roi = await buscarJSON(`/api/orq/roi?dias=${estado.roiDias}`);
        renderRoi();
    } catch (erro) {
        if (!String(erro.message).includes("401")) avisar(erro.message);
    }
}

function renderRoi() {
    const dados = estado.roi;
    if (!dados) return;
    const t = dados.totais;
    const custo = document.getElementById("roi-custo-hora");
    if (document.activeElement !== custo) custo.value = dados.custo_hora ? fmtNumero(dados.custo_hora, 2) : "";
    document.getElementById("roi-cartoes").innerHTML = `
        <div class="roi-cartao destaque">
            <span class="rotulo">Horas economizadas</span>
            <strong class="valor">${fmtHoras(t.horas_economizadas)}</strong>
            <span class="obs">≈ ${fmtNumero(t.horas_economizadas / 8, 1)} dias de trabalho de uma pessoa</span>
        </div>
        <div class="roi-cartao">
            <span class="rotulo">Valor economizado</span>
            <strong class="valor">${dados.custo_hora ? fmtReais(t.valor_economizado) : "—"}</strong>
            <span class="obs">${dados.custo_hora ? `a ${fmtReais(dados.custo_hora)} por hora` : "informe o custo da hora acima"}</span>
        </div>
        <div class="roi-cartao">
            <span class="rotulo">Execuções</span>
            <strong class="valor">${fmtNumero(t.execucoes)}</strong>
            <span class="obs">${t.taxa_sucesso == null ? "sem execuções finalizadas" : `${fmtNumero(t.taxa_sucesso, 1)}% com sucesso`}</span>
        </div>
        <div class="roi-cartao">
            <span class="rotulo">Trabalho feito</span>
            <strong class="valor">${fmtNumero(t.unidades)}</strong>
            <span class="obs">unidades em ${fmtHoras(t.horas_robo)} de robô</span>
        </div>`;
    const semMinutos = document.getElementById("roi-sem-minutos");
    semMinutos.classList.toggle("oculto", !dados.sem_minutos.length);
    semMinutos.textContent = dados.sem_minutos.length
        ? `Sem minutos por unidade (não entram na conta): ${dados.sem_minutos.join(", ")}.` : "";
    renderSerieRoi(dados.serie);

    const porId = Object.fromEntries(dados.processos.map((p) => [p.processo_id, p]));
    const maximo = Math.max(1, ...dados.processos.map((p) => p.horas_economizadas));
    const linhas = estado.processos.map((p) => porId[p.id] || {
        processo_id: p.id, nome: p.nome, minutos_manual: Number(p.minutos_manual || 0),
        execucoes: 0, sucessos: 0, falhas: 0, unidades: 0, horas_economizadas: 0, valor_economizado: 0, taxa_sucesso: null,
    }).sort((a, b) => b.horas_economizadas - a.horas_economizadas || a.nome.localeCompare(b.nome));
    const corpo = document.getElementById("corpo-roi");
    if (corpo.contains(document.activeElement)) return; // não apaga o que está sendo digitado
    corpo.innerHTML = linhas.length ? linhas.map((p) => `
        <tr>
            <td><strong>${escapar(p.nome)}</strong></td>
            <td><input type="text" inputmode="decimal" class="roi-minutos" data-processo="${p.processo_id}"
                value="${p.minutos_manual ? fmtNumero(p.minutos_manual, p.minutos_manual % 1 ? 1 : 0) : ""}" placeholder="—" aria-label="Minutos por unidade de ${escapar(p.nome)}"></td>
            <td class="num">${fmtNumero(p.execucoes)}</td>
            <td class="num">${p.taxa_sucesso == null ? "—" : `${fmtNumero(p.taxa_sucesso, 0)}%`}</td>
            <td class="num">${fmtNumero(p.unidades)}</td>
            <td><div class="roi-barra-h" title="${escapar(p.nome)}: ${fmtHoras(p.horas_economizadas)}">
                <span style="width:${(100 * p.horas_economizadas / maximo).toFixed(1)}%"></span>
                <em>${fmtHoras(p.horas_economizadas)}</em></div></td>
            <td class="num">${dados.custo_hora ? fmtReais(p.valor_economizado) : "—"}</td>
        </tr>`).join("") : `<tr><td colspan="7" class="vazio">Nenhuma automação cadastrada.</td></tr>`;
}

function renderSerieRoi(serie) {
    const area = document.getElementById("roi-serie");
    const total = serie.reduce((soma, p) => soma + p.horas, 0);
    if (!total) {
        area.innerHTML = `<p class="vazio">Sem horas economizadas no período ainda.</p>`;
        return;
    }
    const largura = 900, altura = 180, base = 156, topo = 12, esquerda = 40;
    const maximo = Math.max(...serie.map((p) => p.horas));
    const passo = maximo <= 4 ? 1 : Math.ceil(maximo / 4 / 5) * 5 || 1;
    const teto = Math.ceil(maximo / passo) * passo;
    const y = (v) => base - (v / teto) * (base - topo);
    const faixa = (largura - esquerda) / serie.length;
    const espessura = Math.max(2, Math.min(24, faixa - 2));
    const grades = [];
    for (let v = 0; v <= teto; v += passo) {
        grades.push(`<line x1="${esquerda}" x2="${largura}" y1="${y(v)}" y2="${y(v)}" class="grade"/>
            <text x="${esquerda - 6}" y="${y(v) + 4}" text-anchor="end" class="eixo">${fmtNumero(v)}</text>`);
    }
    const dia = (iso) => iso.slice(8, 10) + "/" + iso.slice(5, 7);
    const rotulos = [0, Math.floor(serie.length / 2), serie.length - 1]
        .map((i) => `<text x="${esquerda + faixa * i + faixa / 2}" y="${altura - 4}" text-anchor="middle" class="eixo">${dia(serie[i].dia)}</text>`);
    const colunas = serie.map((p, i) => {
        const x = esquerda + faixa * i + (faixa - espessura) / 2;
        const h = Math.max(0, base - y(p.horas));
        const raio = Math.min(4, espessura / 2, h);
        const forma = h ? `<path d="M${x},${base} V${base - h + raio} q0,-${raio} ${raio},-${raio} H${x + espessura - raio} q${raio},0 ${raio},${raio} V${base} Z" class="coluna"/>` : "";
        return `<g class="alvo"><title>${dia(p.dia)}: ${fmtHoras(p.horas)}</title>
            <rect x="${esquerda + faixa * i}" y="${topo}" width="${faixa}" height="${base - topo}" fill="transparent"/>${forma}</g>`;
    });
    area.innerHTML = `<svg viewBox="0 0 ${largura} ${altura}" role="img" aria-label="Horas economizadas por dia: ${fmtHoras(total)} no período">
        ${grades.join("")}${colunas.join("")}${rotulos.join("")}</svg>`;
}

// ---------- relatório de resultados (PDF pela impressão do navegador, sem dependência nova) ----------
const ROTULO_PERIODO = { 7: "últimos 7 dias", 30: "últimos 30 dias", 90: "últimos 90 dias", 365: "últimos 12 meses" };

function htmlRelatorioRoi(dados) {
    const t = dados.totais;
    const dataBr = (iso) => `${iso.slice(8, 10)}/${iso.slice(5, 7)}/${iso.slice(0, 4)}`;
    const comCusto = Boolean(dados.custo_hora);
    const linhas = [...dados.processos].sort((a, b) => b.horas_economizadas - a.horas_economizadas || a.nome.localeCompare(b.nome));
    const maximo = Math.max(1, ...linhas.map((p) => p.horas_economizadas));
    const grafico = document.querySelector("#roi-serie svg")?.outerHTML || "<p class=\"vazio\">Sem horas economizadas no período.</p>";
    const destaques = linhas.filter((p) => p.horas_economizadas > 0).slice(0, 3)
        .map((p) => `<li><strong>${escapar(p.nome)}</strong>: ${fmtHoras(p.horas_economizadas)}${comCusto ? ` · ${fmtReais(p.valor_economizado)}` : ""}</li>`).join("");
    const gerado = new Date().toLocaleString("pt-BR", { dateStyle: "long", timeStyle: "short" });
    return `<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8">
<title>Relatório de resultados · Capivara · ${dataBr(dados.fim)}</title>
<style>
@page { size: A4; margin: 16mm 14mm; }
* { box-sizing: border-box; margin: 0; padding: 0; }
body { font: 12px/1.5 Inter, "Segoe UI", Arial, sans-serif; color: #1D2B24; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
h1, h2, strong.v { font-family: "Plus Jakarta Sans", Inter, Arial, sans-serif; }
.topo { display: flex; justify-content: space-between; align-items: center; padding-bottom: 14px; border-bottom: 3px solid #1FA463; }
.marca { display: flex; align-items: center; gap: 10px; }
.marca img { width: 40px; height: 40px; }
.marca b { display: block; font: 800 18px/1.1 "Plus Jakarta Sans", Arial, sans-serif; }
.marca span, .meta { color: #61736A; font-size: 11px; }
.meta { text-align: right; }
h1 { font-size: 22px; margin: 20px 0 2px; }
.sub { color: #61736A; margin-bottom: 18px; }
.cartoes { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; margin-bottom: 22px; }
.cartao { border: 1px solid #DCE6E0; border-radius: 10px; padding: 12px; }
.cartao.destaque { background: #1FA463; border-color: #1FA463; color: #fff; }
.cartao span { display: block; font-size: 10px; text-transform: uppercase; letter-spacing: .06em; opacity: .8; }
.cartao strong.v { display: block; font-size: 22px; margin: 4px 0 2px; font-variant-numeric: tabular-nums; }
.cartao em { font-style: normal; font-size: 10.5px; opacity: .85; }
h2 { font-size: 14px; margin: 18px 0 8px; }
.grafico svg { width: 100%; height: auto; }
.grafico .grade { stroke: #E5ECE8; stroke-width: 1; }
.grafico .eixo { fill: #61736A; font-size: 11px; }
.grafico .coluna { fill: #1FA463; }
ul.destaques { margin: 0 0 6px 18px; }
table { width: 100%; border-collapse: collapse; font-size: 11px; }
th { text-align: left; background: #F0F5F2; color: #3C4C44; font-weight: 600; padding: 7px 8px; border-bottom: 1px solid #DCE6E0; }
td { padding: 7px 8px; border-bottom: 1px solid #EEF2EF; vertical-align: middle; }
td.n, th.n { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
tr { page-break-inside: avoid; }
.barra { height: 6px; border-radius: 3px; background: #E5ECE8; min-width: 70px; }
.barra i { display: block; height: 100%; border-radius: 3px; background: #1FA463; }
tfoot td { font-weight: 700; border-top: 2px solid #1D2B24; border-bottom: 0; }
.nota { margin-top: 18px; padding: 10px 12px; background: #F6F8F7; border-radius: 8px; color: #3C4C44; font-size: 10.5px; }
.rodape { margin-top: 16px; color: #8A9A91; font-size: 10px; text-align: center; }
.vazio { color: #8A9A91; }
</style></head><body>
<header class="topo">
    <div class="marca"><img src="${location.origin}/img/logo-capivara.svg" alt=""><div><b>Capivara</b><span>Lagoa · relatório de resultados</span></div></div>
    <div class="meta">Período: ${dataBr(dados.inicio)} a ${dataBr(dados.fim)}<br>Gerado em ${escapar(gerado)}</div>
</header>
<h1>Quanto a automação economizou</h1>
<p class="sub">${escapar(ROTULO_PERIODO[dados.dias] || `últimos ${dados.dias} dias`)} · ${fmtNumero(linhas.length)} automações acompanhadas${comCusto ? ` · custo da hora de uma pessoa: ${fmtReais(dados.custo_hora)}` : ""}</p>
<section class="cartoes">
    <div class="cartao destaque"><span>Horas economizadas</span><strong class="v">${fmtHoras(t.horas_economizadas)}</strong><em>≈ ${fmtNumero(t.horas_economizadas / 8, 1)} dias de trabalho de uma pessoa</em></div>
    <div class="cartao"><span>Valor economizado</span><strong class="v">${comCusto ? fmtReais(t.valor_economizado) : "—"}</strong><em>${comCusto ? "savings no período" : "custo da hora não informado"}</em></div>
    <div class="cartao"><span>Execuções</span><strong class="v">${fmtNumero(t.execucoes)}</strong><em>${t.taxa_sucesso == null ? "sem execuções finalizadas" : `${fmtNumero(t.taxa_sucesso, 1)}% com sucesso`}</em></div>
    <div class="cartao"><span>Trabalho feito</span><strong class="v">${fmtNumero(t.unidades)}</strong><em>unidades em ${fmtHoras(t.horas_robo)} de robô</em></div>
</section>
${destaques ? `<h2>Destaques</h2><ul class="destaques">${destaques}</ul>` : ""}
<h2>Horas economizadas por dia</h2>
<div class="grafico">${grafico}</div>
<h2>Por automação</h2>
<table>
    <thead><tr><th>Automação</th><th class="n">Min. por unidade</th><th class="n">Execuções</th><th class="n">Sucesso</th><th class="n">Unidades</th><th class="n">Horas economizadas</th><th></th><th class="n">Valor</th></tr></thead>
    <tbody>${linhas.length ? linhas.map((p) => `<tr>
        <td><strong>${escapar(p.nome)}</strong></td>
        <td class="n">${p.minutos_manual ? fmtNumero(p.minutos_manual, p.minutos_manual % 1 ? 1 : 0) : "—"}</td>
        <td class="n">${fmtNumero(p.execucoes)}</td>
        <td class="n">${p.taxa_sucesso == null ? "—" : `${fmtNumero(p.taxa_sucesso, 0)}%`}</td>
        <td class="n">${fmtNumero(p.unidades)}</td>
        <td class="n">${fmtHoras(p.horas_economizadas)}</td>
        <td><div class="barra"><i style="width:${(100 * p.horas_economizadas / maximo).toFixed(1)}%"></i></div></td>
        <td class="n">${comCusto ? fmtReais(p.valor_economizado) : "—"}</td></tr>`).join("")
        : `<tr><td colspan="8" class="vazio">Nenhuma automação no período.</td></tr>`}</tbody>
    <tfoot><tr><td>Total</td><td></td><td class="n">${fmtNumero(t.execucoes)}</td><td class="n">${t.taxa_sucesso == null ? "—" : `${fmtNumero(t.taxa_sucesso, 0)}%`}</td><td class="n">${fmtNumero(t.unidades)}</td><td class="n">${fmtHoras(t.horas_economizadas)}</td><td></td><td class="n">${comCusto ? fmtReais(t.valor_economizado) : "—"}</td></tr></tfoot>
</table>
<p class="nota"><strong>Como calculamos:</strong> horas economizadas = unidades concluídas com sucesso (itens de fila ou execuções) × minutos que uma pessoa leva para fazer uma unidade. Valor = horas economizadas × custo da hora informado.${dados.sem_minutos.length ? ` Sem minutos por unidade (fora da conta): ${escapar(dados.sem_minutos.join(", "))}.` : ""}</p>
<p class="rodape">Capivara · RPA em Python, em português</p>
</body></html>`;
}

function exportarRelatorioRoi() {
    if (!estado.roi) { avisar("Os resultados ainda estão carregando. Tente de novo em instantes."); return; }
    document.getElementById("roi-impressao")?.remove();
    const quadro = document.createElement("iframe");
    quadro.id = "roi-impressao";
    quadro.setAttribute("aria-hidden", "true");
    quadro.style.cssText = "position:fixed;right:0;bottom:0;width:0;height:0;border:0;visibility:hidden";
    quadro.addEventListener("load", () => {
        const janela = quadro.contentWindow;
        const imprimir = () => { janela.focus(); janela.print(); };
        const logo = janela.document.querySelector("img");
        if (logo && !logo.complete) { logo.addEventListener("load", imprimir); logo.addEventListener("error", imprimir); }
        else imprimir();
    }, { once: true });
    quadro.srcdoc = htmlRelatorioRoi(estado.roi);
    document.body.appendChild(quadro);
    avisar("Na janela de impressão, escolha \"Salvar como PDF\".", "ok");
}

document.getElementById("roi-exportar-pdf")?.addEventListener("click", exportarRelatorioRoi);

document.getElementById("roi-periodo")?.addEventListener("click", (evento) => {
    const botao = evento.target.closest("[data-dias]");
    if (!botao) return;
    estado.roiDias = Number(botao.dataset.dias);
    document.querySelectorAll("#roi-periodo [data-dias]").forEach((b) => b.classList.toggle("ativo", b === botao));
    carregarRoi();
});

async function salvarRoi(corpo, mensagem) {
    try {
        await enviarJSON("/api/orq/roi/config", corpo);
        avisar(mensagem, "ok");
        document.activeElement?.blur();
        await carregar();
        await carregarRoi();
    } catch (erro) {
        avisar(erro.message);
    }
}

document.getElementById("form-roi-custo")?.addEventListener("submit", (evento) => {
    evento.preventDefault();
    salvarRoi({ custo_hora: document.getElementById("roi-custo-hora").value.replace(/\./g, "").replace(",", ".") },
        "Custo da hora salvo.");
});

document.getElementById("roi-salvar-minutos")?.addEventListener("click", () => {
    const minutos = {};
    document.querySelectorAll(".roi-minutos").forEach((campo) => {
        minutos[campo.dataset.processo] = campo.value.trim() ? campo.value.trim().replace(",", ".") : 0;
    });
    salvarRoi({ minutos }, "Minutos por unidade salvos.");
});

// ---------- robô a partir da Capivara Captura ----------
const captura = { dados: null, nome: null };

function corpoCaptura() {
    return { captura: captura.dados, nome: document.getElementById("cap-nome").value.trim() || null };
}

document.getElementById("form-captura")?.addEventListener("submit", async (evento) => {
    evento.preventDefault();
    const arquivo = document.getElementById("cap-arquivo").files[0];
    if (!arquivo) { avisar("Escolha o JSON exportado pela Capivara Captura."); return; }
    try {
        captura.dados = JSON.parse(await arquivo.text());
    } catch {
        avisar("Arquivo não é um JSON válido.");
        return;
    }
    try {
        const resposta = await enviarJSON("/api/orq/captura/gerar", corpoCaptura());
        const passos = (resposta.arquivos["main.py"].match(/^    navegador\.(?!abrir_url)/gm) || []).length;
        captura.nome = resposta.nome;
        document.getElementById("cap-titulo").textContent = resposta.nome;
        document.getElementById("cap-resumo").textContent = `${passos} passo(s) · revise antes de instalar`;
        document.getElementById("cap-codigo").textContent = resposta.arquivos["main.py"];
        document.getElementById("captura-previa").classList.remove("oculto");
    } catch (erro) {
        avisar(erro.message);
    }
});

document.getElementById("cap-baixar")?.addEventListener("click", async () => {
    try {
        const resposta = await fetch("/api/orq/captura/zip", {
            method: "POST", cache: "no-store",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(corpoCaptura()),
        });
        if (!resposta.ok) throw new Error((await resposta.json().catch(() => ({}))).erro || `HTTP ${resposta.status}`);
        const url = URL.createObjectURL(await resposta.blob());
        const link = document.createElement("a");
        link.href = url;
        link.download = `${captura.nome || "robo"}.zip`;
        document.body.appendChild(link);
        link.click();
        link.remove();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (erro) {
        avisar(erro.message);
    }
});

document.getElementById("cap-instalar")?.addEventListener("click", async () => {
    try {
        await enviarJSON("/api/orq/captura/instalar", corpoCaptura());
        avisar(`Robô "${captura.nome}" instalado. Lembre: cada máquina precisa ter o robô para rodá-lo.`, "ok");
        document.getElementById("captura-previa").classList.add("oculto");
        document.getElementById("form-captura").reset();
        carregar();
    } catch (erro) {
        avisar(erro.message);
    }
});

document.getElementById("cap-fechar")?.addEventListener("click", () =>
    document.getElementById("captura-previa").classList.add("oculto"));

// ---------- versões publicadas (rollback) ----------
async function abrirVersoes(processoId) {
    estado.processoVersoes = processoId;
    const dialogo = document.getElementById("dialog-versoes");
    try {
        const dados = await buscarJSON(`/api/orq/processos/${processoId}/versoes`);
        document.getElementById("versoes-processo").textContent = dados.nome;
        document.getElementById("corpo-versoes").innerHTML = dados.versoes.map((v) => `
            <tr>
                <td><strong>v${escapar(v.versao)}</strong>${v.versao === dados.versao_publicada ? ' <span class="tag ok">publicada</span>' : ""}</td>
                <td class="obs" title="${escapar(v.sha256)}">#${escapar(v.sha256.slice(0, 10))}</td>
                <td>${escapar(dataHoraCurta(v.criado_em))}</td>
                <td>${v.versao === dados.versao_publicada ? "" : `<button class="acao" data-publicar="${escapar(v.versao)}">Publicar esta</button>`}</td>
            </tr>`).join("");
        document.getElementById("corpo-versoes-maquinas").innerHTML = dados.maquinas.length ? dados.maquinas.map((m) => `
            <tr>
                <td>${escapar(m.maquina)}</td>
                <td>v${escapar(m.versao || "—")}</td>
                <td><span class="badge" style="--cor:${m.em_dia ? "#1FA463" : "#E0A400"}"><span class="ponto"></span>${m.em_dia ? "em dia" : "atualiza no próximo job"}</span></td>
                <td>${escapar(haQuanto(m.atualizado_em))}</td>
            </tr>`).join("")
            : `<tr><td colspan="4" class="vazio">Nenhuma máquina rodou este robô ainda.</td></tr>`;
        if (!dialogo.open) dialogo.showModal();
    } catch (erro) {
        avisar(erro.message);
    }
}

document.getElementById("corpo-versoes")?.addEventListener("click", async (evento) => {
    const botao = evento.target.closest("[data-publicar]");
    if (!botao) return;
    const versao = botao.dataset.publicar;
    if (!confirm(`Publicar a versão ${versao}? As máquinas passam a usá-la no próximo job.`)) return;
    try {
        await enviarJSON(`/api/orq/processos/${estado.processoVersoes}/versoes/${encodeURIComponent(versao)}/publicar`, {});
        avisar(`Versão ${versao} publicada.`, "ok");
        await carregar();
        await abrirVersoes(estado.processoVersoes);
    } catch (erro) {
        avisar(erro.message);
    }
});

// ---------- tela e agente da máquina ----------
const SITUACAO_COMANDO = {
    pendente: ["aguardando o agente", "#8A8378"], enviado: ["em execução", "#E0A400"],
    concluido: ["concluído", "#1FA463"], falhou: ["falhou", "#C0392B"], expirado: ["expirou", "#8A8378"],
};

async function carregarComandos() {
    const nome = estado.maquinaAberta;
    if (!nome) return;
    const dados = await buscarJSON(`/api/orq/maquinas/${encodeURIComponent(nome)}/comandos`);
    const maquina = estado.maquinas.find((m) => m.nome === nome) || {};
    document.getElementById("maquina-versao").textContent = maquina.versao_agente
        ? `Agente ${maquina.versao_agente} · Lagoa ${dados.versao_lagoa}`
        : `Lagoa ${dados.versao_lagoa} · o agente informa a versão ao reconectar.`;
    const aviso = document.getElementById("maquina-aviso");
    const desconectada = maquina.estado === "offline";
    aviso.classList.toggle("oculto", !desconectada);
    if (desconectada) {
        aviso.innerHTML = `<strong>O agente desta máquina está desconectado</strong> (último contato: `
            + `${maquina.ultima_atividade ? escapar(haQuanto(maquina.ultima_atividade)) : "nunca"}). `
            + "Os comandos ficam aguardando até ele voltar. Se o token foi revogado ou o instalador "
            + "baixado de novo, atualize o <code>LAGOA_TOKEN</code> na máquina e reinicie o agente.";
    }
    const ultimoPrint = dados.comandos.find((c) => c.tipo === "print_tela" && c.tem_imagem);
    const tela = document.getElementById("maquina-tela");
    const fonte = ultimoPrint ? `/api/orq/comandos/${ultimoPrint.id}/imagem` : "";
    if (tela.dataset.fonte !== fonte) {
        tela.dataset.fonte = fonte;
        tela.innerHTML = fonte ? `<a href="${fonte}" target="_blank" rel="noopener"><img src="${fonte}" alt="Tela da máquina ${escapar(nome)}"></a>
            <span class="obs">capturada ${escapar(haQuanto(ultimoPrint.concluido_em))}</span>` : "";
    }
    document.getElementById("corpo-comandos").innerHTML = dados.comandos.length ? dados.comandos.map((c) => {
        const [rotulo, cor] = SITUACAO_COMANDO[c.status] || [c.status, "#8A8378"];
        return `<tr>
            <td>${escapar(c.rotulo)}</td>
            <td><span class="badge" style="--cor:${cor}"><span class="ponto"></span>${rotulo}</span></td>
            <td class="obs">${escapar(c.resultado?.mensagem || "—")}</td>
            <td>${escapar(haQuanto(c.criado_em))}</td>
        </tr>`;
    }).join("") : `<tr><td colspan="4" class="vazio">Nenhum comando enviado ainda.</td></tr>`;
}

async function abrirMaquina(nome) {
    estado.maquinaAberta = nome;
    document.getElementById("maquina-nome").textContent = nome;
    document.getElementById("maquina-tela").innerHTML = "";
    document.getElementById("maquina-tela").dataset.fonte = "";
    const dialogo = document.getElementById("dialog-maquina");
    try {
        await carregarComandos();
        if (!dialogo.open) dialogo.showModal();
    } catch (erro) {
        avisar(erro.message);
        return;
    }
    clearInterval(estado.timerComandos);
    estado.timerComandos = setInterval(() => {
        if (!dialogo.open) { clearInterval(estado.timerComandos); estado.maquinaAberta = null; return; }
        carregarComandos().catch(() => { /* tenta de novo no próximo ciclo */ });
    }, 2000);
}

document.getElementById("dialog-maquina")?.addEventListener("click", async (evento) => {
    const botao = evento.target.closest("[data-comando]");
    if (!botao || !estado.maquinaAberta) return;
    const tipo = botao.dataset.comando;
    if (tipo !== "print_tela" && !confirm(`${botao.textContent} em ${estado.maquinaAberta}? Se houver um job rodando, o agente espera ele terminar.`)) return;
    try {
        await enviarJSON(`/api/orq/maquinas/${encodeURIComponent(estado.maquinaAberta)}/comandos`, { tipo });
        avisar("Comando enviado. O agente executa na próxima consulta (entre um job e outro).", "ok");
        await carregarComandos();
    } catch (erro) {
        avisar(erro.message);
    }
});

// ---------- licença ----------
function dataCurta(iso) {
    if (!iso) return "—";
    const d = new Date(String(iso).replace(" ", "T"));
    return Number.isNaN(d.getTime()) ? String(iso) : d.toLocaleDateString("pt-BR");
}

function renderLicenca() {
    if (!el.licencaInfo) return;
    const l = estado.licenca || {};
    const limite = l.limite_maquinas == null
        ? "ilimitado"
        : `${Number(l.maquinas_usadas || 0)} / ${l.limite_maquinas}`;
    const validade = l.expira_em
        ? dataCurta(l.expira_em)
        : (l.em_grace ? `tolerância até ${dataCurta(l.grace_ate)}` : "sem validade");
    const verificacao = l.verificada_em ? haQuanto(l.verificada_em) : "—";
    const situacao = l.ultimo_erro
        ? l.ultimo_erro
        : (l.pode_cadastrar ? "pode cadastrar máquinas" : "limite atingido");
    el.licencaInfo.innerHTML = `
        <div class="licenca-item"><span class="rotulo">Plano</span>
            <span class="valor">${escapar(l.plano_rotulo || l.plano || "Free")}</span>
            <span class="dica">${escapar(l.tenant || "uso local")}</span></div>
        <div class="licenca-item"><span class="rotulo">Máquinas</span>
            <span class="valor">${escapar(limite)}</span>
            <span class="dica">${escapar(situacao)}</span></div>
        <div class="licenca-item"><span class="rotulo">Validade</span>
            <span class="valor">${escapar(validade)}</span>
            <span class="dica">${l.em_grace ? "em tolerância (servidor fora)" : ""}</span></div>
        <div class="licenca-item"><span class="rotulo">Verificação</span>
            <span class="valor">${l.modo === "online" ? "Servidor" : "Local"}</span>
            <span class="dica">${escapar(l.modo === "online" ? verificacao : "sem servidor configurado")}</span></div>`;
    if (el.licencaInstalacao) el.licencaInstalacao.textContent = l.instalacao_id || "—";
    renderPlano();
}

// ---------- plano: limites, recursos pagos e cadeados ----------
const ROTULOS_PLANO = { free: "Free", starter: "Starter", pro: "Pro", business: "Business" };
const LINHAS_LIMITE = [
    ["maquinas", "Máquinas"],
    ["usuarios", "Usuários"],
    ["automacoes", "Automações ativas"],
    ["filas", "Filas"],
    ["historico_dias", "Histórico (dias)"],
];

function recursoLiberado(nome) {
    const recurso = estado.plano?.recursos?.[nome];
    return !recurso || recurso.liberado;
}

function mensagemRecurso(nome) {
    const recurso = estado.plano?.recursos?.[nome] || {};
    const atual = ROTULOS_PLANO[estado.plano?.plano] || "Free";
    return `${recurso.descricao || "Este recurso"}: disponível a partir do plano `
        + `${recurso.plano_minimo_rotulo || "pago"}. Seu plano atual é o ${atual}.`;
}

// Elementos com data-recurso ganham cadeado quando o plano não libera (não somem da tela).
function travarRecursos() {
    document.querySelectorAll("[data-recurso]").forEach((alvo) => {
        if (alvo.dataset.tituloOriginal === undefined) alvo.dataset.tituloOriginal = alvo.title || "";
        const travado = !recursoLiberado(alvo.dataset.recurso);
        alvo.classList.toggle("trava-plano", travado);
        alvo.title = travado ? mensagemRecurso(alvo.dataset.recurso) : alvo.dataset.tituloOriginal;
        if (alvo.tagName === "OPTION") {
            if (alvo.dataset.textoOriginal === undefined) alvo.dataset.textoOriginal = alvo.textContent;
            alvo.textContent = travado ? `${alvo.dataset.textoOriginal} 🔒` : alvo.dataset.textoOriginal;
        }
    });
}

document.addEventListener("click", (evento) => {
    const alvo = evento.target.closest?.("[data-recurso].trava-plano");
    if (!alvo || alvo.tagName === "OPTION") return;
    evento.preventDefault();
    evento.stopImmediatePropagation();
    avisar(mensagemRecurso(alvo.dataset.recurso), "aviso");
}, true);

document.addEventListener("submit", (evento) => {
    const botao = evento.target.querySelector?.("button[data-recurso].trava-plano");
    if (!botao) return;
    evento.preventDefault();
    evento.stopImmediatePropagation();
    avisar(mensagemRecurso(botao.dataset.recurso), "aviso");
}, true);

function valorLimite(valor) {
    return valor == null ? "ilimitado" : String(valor);
}

function renderPlano() {
    const area = document.getElementById("plano-detalhe");
    const p = estado.plano;
    if (!area || !p) return;
    const uso = p.uso || {};
    const cartoes = LINHAS_LIMITE.map(([chave, rotulo]) => {
        const limite = p.limites?.[chave];
        const usado = uso[chave];
        const cheio = limite != null && usado != null && usado >= limite;
        const valor = chave === "historico_dias"
            ? valorLimite(limite)
            : `${usado ?? 0} / ${valorLimite(limite)}`;
        return `<div class="licenca-item${cheio ? " no-limite" : ""}"><span class="rotulo">${rotulo}</span>
            <span class="valor">${escapar(valor)}</span>
            <span class="dica">${cheio ? "limite do plano atingido" : ""}</span></div>`;
    }).join("");
    const recursos = Object.values(p.recursos || {}).map((r) => `
        <li class="${r.liberado ? "liberado" : "travado"}">
            <span>${r.liberado ? "✓" : "🔒"}</span> ${escapar(r.descricao)}
            ${r.liberado ? "" : `<span class="tag">${escapar(r.plano_minimo_rotulo)}</span>`}
        </li>`).join("");
    const nomes = Object.keys(p.tabela || {});
    const celula = (nome, conteudo) =>
        `<td${nome === p.plano ? ' class="plano-atual"' : ""}>${conteudo}</td>`;
    const cabecalho = nomes.map((nome) =>
        `<th${nome === p.plano ? ' class="plano-atual"' : ""}>${ROTULOS_PLANO[nome] || nome}</th>`).join("");
    const linhas = LINHAS_LIMITE.map(([chave, rotulo]) => `<tr><td>${rotulo}</td>${
        nomes.map((nome) => celula(nome, escapar(valorLimite(p.tabela[nome][chave])))).join("")}</tr>`).join("");
    const linhasRecursos = Object.values(p.recursos || {}).map((r) => `<tr><td>${escapar(r.descricao)}</td>${
        nomes.map((nome) => celula(nome, nomes.indexOf(nome) >= nomes.indexOf(r.plano_minimo) ? "✓" : "—")).join("")
    }</tr>`).join("");
    area.innerHTML = `
        <h4 class="subtitulo">Uso do plano</h4>
        <div class="licenca-grade">${cartoes}</div>
        <h4 class="subtitulo">Recursos</h4>
        <ul class="lista-recursos">${recursos}</ul>
        <h4 class="subtitulo">Comparar planos</h4>
        <div class="tabela-envolucro"><table class="tabela tabela-planos">
            <thead><tr><th>Item</th>${cabecalho}</tr></thead>
            <tbody>${linhas}${linhasRecursos}</tbody>
        </table></div>
        <p class="dica">Nada que já está rodando é desligado ao passar do limite: a automação nova
            fica pausada até liberar uma vaga ou mudar de plano.</p>`;
}

async function ativarLicenca(ev) {
    ev.preventDefault();
    const chave = (el.licencaChave.value || "").trim();
    if (!chave) {
        el.licencaErro.textContent = "Cole a chave de licença.";
        return;
    }
    el.licencaErro.textContent = "";
    try {
        const dados = await enviarJSON("/api/orq/licenca", { chave });
        estado.licenca = dados.licenca || estado.licenca;
        el.licencaChave.value = "";
        renderLicenca();
        if (estado.licenca && estado.licenca.ultimo_erro) {
            el.licencaErro.textContent = estado.licenca.ultimo_erro;
        }
    } catch (erro) {
        el.licencaErro.textContent = erro.message;
    }
}

async function verificarLicenca() {
    el.licencaErro.textContent = "";
    try {
        const dados = await enviarJSON("/api/orq/licenca/verificar", {});
        estado.licenca = dados.licenca || estado.licenca;
        renderLicenca();
    } catch (erro) {
        el.licencaErro.textContent = erro.message;
    }
}

async function removerLicenca() {
    if (!confirm("Remover a licença e voltar ao plano Free?")) return;
    el.licencaErro.textContent = "";
    try {
        const dados = await enviarJSON("/api/orq/licenca", { chave: "" });
        estado.licenca = dados.licenca || estado.licenca;
        renderLicenca();
    } catch (erro) {
        el.licencaErro.textContent = erro.message;
    }
}

// ---------- abas ----------
const TITULOS = {
    jobs: ["Lagoa", "Onde a mágica das capivaras acontece"],
    dispositivos: ["Dispositivos", "Máquinas registradas · estado, tags e tokens"],
    agendamentos: ["Agendamentos", "Disparos automáticos por intervalo, horário ou cron"],
    automacoes: ["Automações", "Publique e gerencie robôs (.zip com rpa.json)"],
    documentos: ["Documentos", "Descreva, desenhe e documente seus processos"],
    filas: ["Filas", "Filas de trabalho e seus itens"],
    assets: ["Credenciais", "Segredos e credenciais usadas pelos robôs"],
    auditoria: ["Auditoria", "Histórico de ações da Lagoa"],
    usuarios: ["Usuários", "Pessoas, papéis e permissões de acesso"],
    licenca: ["Licença", "Plano da instalação, máquinas e validade"],
    integracoes: ["Integrações", "Avisos, gatilhos por evento e chaves de API"],
    aprovacoes: ["Aprovações", "Decisões que os robôs aguardam para continuar"],
    resultados: ["Resultados", "Tempo e dinheiro que as automações devolveram ao time"],
};

// ---------- avisos (no lugar do alert(), que trava a tela) ----------
function avisar(mensagem, tipo = "erro") {
    let area = document.getElementById("avisos");
    if (!area) {
        area = document.createElement("div");
        area.id = "avisos";
        area.className = "avisos";
        area.setAttribute("role", "status");
        area.setAttribute("aria-live", "polite");
        document.body.appendChild(area);
    }
    const item = document.createElement("div");
    item.className = `aviso-toast ${tipo}`;
    item.textContent = String(mensagem ?? "");
    item.title = "Clique para fechar";
    item.addEventListener("click", () => item.remove());
    area.appendChild(item);
    const tempo = tipo === "erro" ? 7000 : 4000;
    setTimeout(() => {
        item.classList.add("saindo");
        setTimeout(() => item.remove(), 300);
    }, tempo);
}

function trocarAba(aba) {
    estado.aba = aba;
    document.querySelectorAll(".aba").forEach((b) => b.classList.toggle("ativo", b.dataset.aba === aba));
    document.querySelectorAll(".painel-aba").forEach((p) => p.classList.toggle("oculto", p.id !== `aba-${aba}`));
    el.filtros.classList.toggle("oculto", aba !== "jobs");
    // o cabeçalho do card só tem os filtros de jobs: fora dessa aba ficaria uma faixa vazia
    el.filtros.closest(".card-cabecalho")?.classList.toggle("oculto", aba !== "jobs");
    // resumo de máquinas/jobs só na tela principal; nas outras abas só empurrava o conteúdo
    document.getElementById("resumo")?.classList.toggle("oculto", aba !== "jobs");
    if (el.painelDesempenho) el.painelDesempenho.classList.toggle("oculto", aba !== "jobs");
    if (aba === "agendamentos") aplicarVisaoAgenda();
    if (aba === "integracoes") carregarIntegracoes();
    if (aba === "aprovacoes") carregarAprovacoes();
    if (aba === "resultados") carregarRoi();
    if (aba === "auditoria") carregarAuditoria();
    document.querySelectorAll(".sidebar-nav .nav-item[data-secao]").forEach((i) =>
        i.classList.toggle("ativo", i.dataset.secao === aba));
    const titulo = TITULOS[aba];
    if (titulo && el.topoTitulo) {
        el.topoTitulo.textContent = titulo[0];
        if (el.topoSubtitulo) el.topoSubtitulo.textContent = titulo[1];
    }
}

// ---------- agendamentos ----------
function aplicarVisaoAgenda() {
    const calendario = estado.visaoAgenda === "calendario";
    if (el.calendario) el.calendario.classList.toggle("oculto", !calendario);
    if (el.tabelaTriggers) el.tabelaTriggers.classList.toggle("oculto", calendario);
    if (el.btnAgendaLista) el.btnAgendaLista.classList.toggle("ativo", !calendario);
    if (el.btnAgendaCalendario) el.btnAgendaCalendario.classList.toggle("ativo", calendario);
    if (calendario) carregarCalendario().catch(() => { /* mantém o último render */ });
}

function mudarVisaoAgenda(visao) {
    estado.visaoAgenda = visao === "calendario" ? "calendario" : "lista";
    aplicarVisaoAgenda();
}

async function carregarCalendario() {
    const { ano, mes } = estado.calendario;
    const dados = await buscarJSON(`/api/orq/calendario?ano=${ano}&mes=${mes}`);
    estado.calendario = {
        ano: dados.ano || ano,
        mes: dados.mes || mes,
        eventos: Array.isArray(dados.eventos) ? dados.eventos : [],
    };
    renderCalendario();
}

function mudarMes(delta) {
    let { ano, mes } = estado.calendario;
    mes += delta;
    if (mes < 1) { mes = 12; ano -= 1; }
    if (mes > 12) { mes = 1; ano += 1; }
    estado.calendario.ano = ano;
    estado.calendario.mes = mes;
    carregarCalendario().catch((erro) => {
        if (el.calendarioGrade) {
            el.calendarioGrade.innerHTML = `<p class="vazio">Falha ao carregar: ${escapar(erro.message)}</p>`;
        }
    });
}

function irParaHoje() {
    const agora = new Date();
    estado.calendario.ano = agora.getFullYear();
    estado.calendario.mes = agora.getMonth() + 1;
    carregarCalendario().catch(() => { /* ignora */ });
}

function minutosDoDiaLagoa(hhmm) {
    const partes = String(hhmm || "00:00").split(":");
    return Number(partes[0] || 0) * 60 + Number(partes[1] || 0);
}

function congelamentosNoDiaLagoa(chave) {
    if (!chave) return [];
    const [ano, mes, dia] = chave.split("-").map((valor) => Number(valor));
    if (!ano || !mes || !dia) return [];
    const data = new Date(ano, mes - 1, dia);
    const diaSemana = ((data.getDay() + 6) % 7) + 1;
    return (estado.congelamentos || []).filter((item) => {
        if (!Number(item.ativo)) return false;
        if (item.tipo === "data") return String(item.data || "") === chave;
        if (item.tipo === "semanal") return Number(item.dia_semana) === diaSemana;
        return false;
    });
}

function estadoCongelamentoDiaLagoa(chave) {
    const itens = congelamentosNoDiaLagoa(chave);
    if (!itens.length) return { congelado: false, parcial: false };
    const fimDoDia = 24 * 60;
    let coberto = 0;
    itens.forEach((item) => {
        const inicio = minutosDoDiaLagoa(item.hora_inicio);
        const fim = minutosDoDiaLagoa(item.hora_fim);
        if (fim <= inicio) {
            coberto += fimDoDia - inicio;
        } else {
            coberto += Math.max(0, Math.min(fimDoDia, fim) - inicio);
        }
    });
    const congelado = coberto >= fimDoDia;
    return { congelado, parcial: !congelado };
}

function renderCalendario() {
    if (!el.calendarioGrade) return;
    const { ano, mes, eventos } = estado.calendario;
    const nomesMeses = new Date(ano, mes - 1, 1)
        .toLocaleDateString("pt-BR", { month: "long", year: "numeric" });
    const tituloMes = nomesMeses.charAt(0).toUpperCase() + nomesMeses.slice(1);
    if (el.calendarioTitulo) el.calendarioTitulo.textContent = tituloMes;

    const statusOrdem = ["concluido", "falhou", "cancelado", "em_execucao", "pendente"];
    if (el.calendarioLegenda) {
        el.calendarioLegenda.innerHTML = statusOrdem.map((status) => `
            <span><i style="--cor:${corJob(status)}"></i>${rotuloJob(status)}</span>`).join("");
    }

    const porData = {};
    eventos.forEach((evento) => {
        const chave = evento.data || (evento.iniciado_em || evento.criado_em || "").slice(0, 10);
        if (!chave) return;
        (porData[chave] ||= []).push(evento);
    });

    const primeiro = new Date(ano, mes - 1, 1);
    const deslocamento = (primeiro.getDay() + 6) % 7; // segunda-feira como primeiro dia
    const totalDias = new Date(ano, mes, 0).getDate();
    const hoje = new Date().toISOString().slice(0, 10);
    const partes = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]
        .map((dia) => `<div class="cal-dia-semana">${dia}</div>`);

    for (let i = 0; i < deslocamento; i += 1) {
        partes.push('<div class="cal-dia fora" aria-hidden="true"></div>');
    }
    for (let dia = 1; dia <= totalDias; dia += 1) {
        const chave = `${ano}-${String(mes).padStart(2, "0")}-${String(dia).padStart(2, "0")}`;
        const doDia = porData[chave] || [];
        const estadoCong = estadoCongelamentoDiaLagoa(chave);
        const visiveis = doDia.slice(0, 3);
        const botoes = visiveis.map((evento) => {
            const cor = corJob(evento.status);
            const titulo = `#${evento.id} ${evento.processo_nome || "sem processo"} · ${rotuloJob(evento.status)} · ${hora(evento.iniciado_em || evento.criado_em)}`;
            return `<button type="button" class="cal-evento" style="--cor:${cor}"
                onclick="abrirJob(${Number(evento.id)})" title="${escapar(titulo)}">
                #${evento.id} ${escapar(evento.processo_nome || "sem processo")}</button>`;
        }).join("");
        const extra = doDia.length > visiveis.length
            ? `<span class="cal-mais">+${doDia.length - visiveis.length} mais</span>`
            : "";
        const gelo = estadoCong.parcial ? '<span class="cal-gelo" title="Janela de congelamento neste dia (horário parcial)">🧊</span>' : "";
        const classes = ["cal-dia"];
        if (chave === hoje) classes.push("hoje");
        if (estadoCong.congelado) classes.push("congelado-dia");
        if (estadoCong.parcial) classes.push("congelado-parcial");
        partes.push(`
            <div class="${classes.join(" ")}">
                <span class="cal-numero">${dia}</span>${gelo}
                ${botoes}${extra}
            </div>`);
    }
    const restantes = (7 - ((deslocamento + totalDias) % 7)) % 7;
    for (let i = 0; i < restantes; i += 1) {
        partes.push('<div class="cal-dia fora" aria-hidden="true"></div>');
    }
    el.calendarioGrade.innerHTML = partes.join("");
}

function descricaoDias(t) {
    const dias = (t.dias_semana ? String(t.dias_semana).split(",") : [])
        .map((n) => Number(n)).filter((n) => n >= 1 && n <= 7).sort();
    const rot = (n) => ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"][n - 1];
    let texto;
    if (!dias || dias.length === 0 || dias.length === 7) texto = "todos os dias";
    else if (dias.join(",") === "1,2,3,4,5") texto = "seg a sex";
    else if (dias.join(",") === "6,7") texto = "sáb e dom";
    else texto = dias.map(rot).join(", ");
    const extras = [];
    if (!Number(t.incluir_fins ?? 1)) extras.push("sem fim de semana");
    if (!Number(t.incluir_feriados ?? 1)) extras.push("sem feriados");
    return extras.length ? `${texto} · ${extras.join(" · ")}` : texto;
}

function renderTriggers() {
    if (!estado.triggers.length) {
        el.triggers.innerHTML = `<tr><td colspan="8"><p class="vazio">Nenhum agendamento.</p></td></tr>`;
        return;
    }
    el.triggers.innerHTML = estado.triggers.map((t) => {
        const quando = t.tipo === "diario"
            ? `diário às ${escapar(t.hora || "00:00")}`
            : (t.tipo === "cron"
                ? `cron · ${escapar(t.expressao || "")}`
                : `a cada ${t.intervalo_min || 1} min`);
        const ativo = Number(t.ativo ?? 1);
        return `
            <tr>
                <td class="num">${t.id}</td>
                <td>${escapar(t.processo_nome || "(removido)")}</td>
                <td>${escapar(t.maquina_nome || "qualquer máquina")}${t.requisito_tag ? ` <span class="tag">${escapar(t.requisito_tag)}</span>` : ""}</td>
                <td>${quando}</td>
                <td class="obs">${escapar(descricaoDias(t))}</td>
                <td class="num">${hora(t.proxima_execucao)}</td>
                <td>${ativo ? `<span class="tag ativo">ativo</span>` : `<span class="tag pausado">pausado</span>`}</td>
                <td class="acoes">
                    <button class="acao" onclick="executarTrigger(${t.id})">Executar</button>
                    <button class="acao" onclick="alternarTrigger(${t.id}, ${ativo ? 0 : 1})">${ativo ? "Pausar" : "Ativar"}</button>
                    <button class="acao perigo" onclick="removerTrigger(${t.id})">Remover</button>
                </td>
            </tr>`;
    }).join("");
}

async function removerTrigger(id) {
    if (!confirm("Remover este agendamento? Os disparos automáticos dele param.")) return;
    try {
        await enviarJSON(`/api/orq/triggers/${id}/remover`, {});
        carregar();
    } catch (erro) {
        avisar("Falha ao remover agendamento: " + erro.message);
    }
}

async function alternarTrigger(id, ativo) {
    try {
        await enviarJSON(`/api/orq/triggers/${id}/ativo`, { ativo: !!ativo });
        carregar();
    } catch (erro) {
        avisar("Falha ao atualizar agendamento: " + erro.message);
    }
}

async function executarTrigger(id) {
    try {
        await enviarJSON(`/api/orq/triggers/${id}/executar`, {});
        carregar();
    } catch (erro) {
        avisar("Falha ao executar agendamento: " + erro.message);
    }
}

function diasSelecionados() {
    return Array.from(el.trDias.querySelectorAll("input[type=checkbox]:checked")).map((c) => Number(c.value));
}

async function criarTrigger(evento) {
    evento.preventDefault();
    const tipo = el.trTipo.value;
    const dias = diasSelecionados();
    if (!dias.length) {
        avisar("Selecione ao menos um dia da semana.");
        return;
    }
    const corpo = {
        processo_id: Number(el.trProcesso.value),
        tipo,
        intervalo_min: tipo === "intervalo" ? Number(el.trIntervalo.value) : null,
        hora: tipo === "diario" ? el.trHora.value : null,
        expressao: tipo === "cron" ? el.trCron.value.trim() : null,
        maquina_id: el.trMaquina.value ? Number(el.trMaquina.value) : null,
        requisito_tag: el.trTag.value.trim() || null,
        dias_semana: dias,
        incluir_fins: el.trFins.checked,
        incluir_feriados: el.trFeriados.checked,
    };
    try {
        const dados = await enviarJSON("/api/orq/triggers", corpo);
        if (dados.aviso) avisar(dados.aviso, "aviso");
        el.trTag.value = "";
        el.trCron.value = "";
        el.formTrigger.classList.add("oculto");
        carregar();
    } catch (erro) {
        avisar("Falha ao agendar: " + erro.message);
    }
}

function atualizarTipoTrigger() {
    const tipo = el.trTipo.value;
    el.campoHora.classList.toggle("oculto", tipo !== "diario");
    el.campoCron.classList.toggle("oculto", tipo !== "cron");
    el.trIntervalo.parentElement.classList.toggle("oculto", tipo !== "intervalo");
}

// ---------- congelamento produtivo ----------
const DIAS_CONGELAMENTO = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"];

function descricaoCongelamento(c) {
    const quando = c.tipo === "data"
        ? `${c.data}`
        : `${DIAS_CONGELAMENTO[Number(c.dia_semana) - 1] || "?"}s`;
    return `${quando} · ${escapar(c.hora_inicio)}–${escapar(c.hora_fim)}`;
}

function renderCongelamentos() {
    if (!estado.congelamentos.length) {
        el.congelamentos.innerHTML = `<tr><td colspan="6"><p class="vazio">Nenhuma janela de congelamento.</p></td></tr>`;
        return;
    }
    el.congelamentos.innerHTML = estado.congelamentos.map((c) => {
        const ativo = Number(c.ativo ?? 1);
        return `
            <tr>
                <td class="num">${c.id}</td>
                <td>${escapar(c.nome)}</td>
                <td>${c.tipo === "data" ? "Data única" : "Semanal"}</td>
                <td>${descricaoCongelamento(c)}</td>
                <td>${ativo ? `<span class="tag ativo">ativo</span>` : `<span class="tag pausado">pausado</span>`}</td>
                <td class="acoes">
                    <button class="acao" onclick="alternarCongelamento(${c.id}, ${ativo ? 0 : 1})">${ativo ? "Pausar" : "Ativar"}</button>
                    <button class="acao perigo" onclick="removerCongelamento(${c.id})">Remover</button>
                </td>
            </tr>`;
    }).join("");
}

function atualizarTipoCongelamento() {
    const tipo = el.cgTipo.value;
    el.campoCgDia.classList.toggle("oculto", tipo !== "semanal");
    el.campoCgData.classList.toggle("oculto", tipo !== "data");
}

function novoCongelamento() {
    if (!el.cgData.value) el.cgData.value = new Date().toISOString().slice(0, 10);
    el.formCongelamento.classList.remove("oculto");
    atualizarTipoCongelamento();
    el.cgNome.focus();
}

async function criarCongelamento(evento) {
    evento.preventDefault();
    const tipo = el.cgTipo.value;
    const corpo = {
        nome: el.cgNome.value.trim(),
        tipo,
        hora_inicio: el.cgInicio.value,
        hora_fim: el.cgFim.value,
        data: tipo === "data" ? el.cgData.value : null,
        dia_semana: tipo === "semanal" ? Number(el.cgDia.value) : null,
    };
    if (!corpo.nome) {
        avisar("Informe um nome para a janela de congelamento.");
        return;
    }
    try {
        await enviarJSON("/api/orq/congelamentos", corpo);
        el.cgNome.value = "";
        el.formCongelamento.classList.add("oculto");
        carregar();
    } catch (erro) {
        avisar("Falha ao criar congelamento: " + erro.message);
    }
}

async function alternarCongelamento(id, ativo) {
    try {
        await enviarJSON(`/api/orq/congelamentos/${id}/ativo`, { ativo: !!ativo });
        carregar();
    } catch (erro) {
        avisar("Falha ao atualizar congelamento: " + erro.message);
    }
}

async function removerCongelamento(id) {
    if (!confirm("Remover esta janela de congelamento?")) return;
    try {
        await enviarJSON(`/api/orq/congelamentos/${id}/remover`, {});
        carregar();
    } catch (erro) {
        avisar("Falha ao remover congelamento: " + erro.message);
    }
}

// ---------- automações (pacotes de robô) ----------
function ehPacote(processo) {
    return String(processo.fluxo || "").startsWith("app.robos.");
}

function renderAutomacoes() {
    const itens = estado.processos.filter(ehPacote);
    if (!itens.length) {
        el.automacoes.innerHTML = `<tr><td colspan="7"><p class="vazio">Nenhuma automação publicada ainda. Envie um .zip ou instale de um repositório Git acima.</p></td></tr>`;
        return;
    }
    el.automacoes.innerHTML = itens.map((p) => {
        const doGit = Boolean(String(p.origem || "").trim());
        const shaCurto = String(p.commit_sha || "").slice(0, 8);
        const auto = Boolean(p.auto_atualizar);
        const origemTxt = doGit
            ? `<span class="tag git">git</span> <span class="obs">${escapar(p.origem_ref || "padrão")}</span>`
                + (shaCurto ? `<br><span class="obs" title="${escapar(p.commit_sha)}">#${shaCurto}</span>` : "")
                + `<br><button class="acao" onclick="alternarAutoAtualizar(${Number(p.id)}, ${auto ? "false" : "true"})">Auto: ${auto ? "sim" : "não"}</button>`
            : '<span class="tag pacote">pacote</span>';
        const btnAtualizar = doGit
            ? `<button class="acao" onclick="atualizarAutomacaoGit('${escapar(p.origem)}','${escapar(p.origem_ref || "")}')">Atualizar</button>`
            : "";
        const qtdVars = Object.keys(p.variaveis || {}).length;
        const btnVariaveis = `<button class="acao" onclick="abrirVariaveis(${Number(p.id)})">Variáveis${qtdVars ? ` (${qtdVars})` : ""}</button>`;
        const pub = (estado.publicacao?.processos || {})[p.id];
        const versao = pub
            ? `<div class="obs">v${escapar(pub.versao || "—")}${pub.maquinas ? ` · ${pub.em_dia}/${pub.maquinas} máquina(s) em dia` : " · nenhuma máquina rodou ainda"}</div>`
            : "";
        const btnVersoes = pub ? `<button class="acao" onclick="abrirVersoes(${Number(p.id)})">Versões</button>` : "";
        return `
        <tr>
            <td>${escapar(p.nome)}${versao}</td>
            <td>${escapar(p.descricao || "—")}</td>
            <td class="obs">${escapar(p.fluxo || "")}</td>
            <td>${Number(p.usa_navegador) ? "sim" : "não"}</td>
            <td>${origemTxt}</td>
            <td>${btnVariaveis}</td>
            <td>${btnVersoes}${btnAtualizar}<button class="acao perigo" onclick="removerAutomacao('${escapar(p.nome)}')">Remover</button></td>
        </tr>`;
    }).join("");
}

function abrirVariaveis(processoId) {
    const processo = estado.processos.find((p) => Number(p.id) === Number(processoId));
    if (!processo || !el.dialogVariaveis) return;
    estado.processoVariaveis = processo.id;
    if (el.variaveisProcesso) el.variaveisProcesso.textContent = processo.nome;
    if (el.variaveisTexto) {
        const variaveis = processo.variaveis || {};
        el.variaveisTexto.value = Object.entries(variaveis)
            .map(([chave, valor]) => `${chave}=${valor}`)
            .join("\n");
    }
    if (el.variaveisErro) el.variaveisErro.textContent = "";
    el.dialogVariaveis.showModal();
}

async function salvarVariaveis(evento) {
    evento.preventDefault();
    if (!estado.processoVariaveis) return;
    if (el.variaveisErro) el.variaveisErro.textContent = "";
    try {
        const dados = await enviarJSON(
            `/api/orq/processos/${estado.processoVariaveis}/variaveis`,
            { texto: el.variaveisTexto.value },
        );
        const processo = estado.processos.find((p) => Number(p.id) === Number(estado.processoVariaveis));
        if (processo) processo.variaveis = dados.variaveis || {};
        el.dialogVariaveis.close();
        carregar();
    } catch (erro) {
        if (el.variaveisErro) el.variaveisErro.textContent = erro.message;
    }
}

async function enviarPacote(evento) {
    evento.preventDefault();
    const arquivo = el.pacoteArquivo.files[0];
    if (!arquivo) return;
    const senha = (el.pacoteSenha.value || "").trim();
    const url = "/api/orq/pacotes" + (senha ? `?senha=${encodeURIComponent(senha)}` : "");
    el.pacoteResultado.classList.remove("oculto");
    el.pacoteResultado.textContent = "Enviando…";
    try {
        const resposta = await fetch(url, {
            method: "POST",
            headers: { "Content-Type": "application/zip" },
            body: arquivo,
        });
        const dados = await resposta.json().catch(() => ({}));
        if (!resposta.ok) throw new Error(dados.erro || `HTTP ${resposta.status}`);
        el.pacoteResultado.textContent = `Robô "${dados.nome}" instalado (v${dados.versao}).`;
        el.formPacote.reset();
        carregar();
    } catch (erro) {
        el.pacoteResultado.textContent = "Falha: " + erro.message;
    }
}

async function instalarPacoteGit(evento) {
    evento.preventDefault();
    const url = (el.pacoteGitUrl.value || "").trim();
    if (!url) return;
    const ref = (el.pacoteGitRef.value || "").trim();
    el.pacoteResultado.classList.remove("oculto");
    el.pacoteResultado.textContent = "Clonando repositório…";
    try {
        const dados = await enviarJSON("/api/orq/automacoes/git", { url, ref });
        el.pacoteResultado.textContent = `Robô "${dados.nome}" instalado do Git (v${dados.versao}).`;
        el.formPacoteGit.reset();
        carregar();
    } catch (erro) {
        el.pacoteResultado.textContent = "Falha: " + erro.message;
    }
}

async function atualizarAutomacaoGit(url, ref) {
    if (!confirm(`Atualizar o robô a partir de ${url}${ref ? " (" + ref + ")" : ""}?\nA versão atual será substituída.`)) return;
    el.pacoteResultado.classList.remove("oculto");
    el.pacoteResultado.textContent = "Atualizando do repositório…";
    try {
        const dados = await enviarJSON("/api/orq/automacoes/git/atualizar", { url, ref });
        el.pacoteResultado.textContent = `Robô "${dados.nome}" atualizado (v${dados.versao}).`;
        carregar();
    } catch (erro) {
        el.pacoteResultado.textContent = "Falha: " + erro.message;
    }
}

async function alternarAutoAtualizar(processoId, ativo) {
    try {
        await enviarJSON(`/api/orq/processos/${Number(processoId)}/auto-atualizar`, { ativo });
        carregar();
    } catch (erro) {
        avisar("Falha ao alterar auto-atualização: " + erro.message);
    }
}

async function verificarAtualizacoes() {
    el.pacoteResultado.classList.remove("oculto");
    el.pacoteResultado.textContent = "Verificando repositórios…";
    try {
        const r = await enviarJSON("/api/orq/automacoes/verificar", {});
        el.pacoteResultado.textContent =
            `Verificados: ${r.verificados} · Atualizados: ${r.atualizados} · ` +
            `Sem mudança: ${r.ignorados} · Erros: ${r.erros}`;
        carregar();
    } catch (erro) {
        el.pacoteResultado.textContent = "Falha: " + erro.message;
    }
}

async function removerAutomacao(nome) {
    if (!confirm(`Remover a automação "${nome}" (arquivos + catálogo)?`)) return;
    try {
        await enviarJSON(`/api/orq/automacoes/${encodeURIComponent(nome)}/remover`, {});
        carregar();
    } catch (erro) {
        avisar("Falha ao remover automação: " + erro.message);
    }
}

// ---------- assets ----------
function renderAssets() {
    if (!estado.assets.length) {
        el.assets.innerHTML = `<tr><td colspan="7"><p class="vazio">Nenhum asset.</p></td></tr>`;
        return;
    }
    el.assets.innerHTML = estado.assets.map((a) => `
        <tr>
            <td>${escapar(a.nome)}</td>
            <td>${escapar(a.usuario || "—")}</td>
            <td class="num">${escapar(a.valor ?? "")}</td>
            <td>${escapar(ROTULO_TIPO_ASSET[a.tipo] || a.tipo || "segredo")}</td>
            <td class="num">${a.versao ?? 1}</td>
            <td>${escapar(a.descricao || "—")}</td>
            <td>
                <button class="acao" onclick="rotacionarAsset('${escapar(a.nome)}')">Rotacionar</button>
                <button class="acao" onclick="removerAsset(${a.id})">Remover</button>
            </td>
        </tr>`).join("");
}

function filtrosAuditoria() {
    const params = new URLSearchParams();
    if (estado.auditoriaAtor) params.set("ator", estado.auditoriaAtor);
    if (estado.auditoriaAcao) params.set("acao", estado.auditoriaAcao);
    return params;
}

function preencherFiltroAuditoria(select, valores, atual, rotuloTodos) {
    if (!select) return;
    const lista = [...new Set([...(valores || []), ...(atual ? [atual] : [])])];
    const assinatura = lista.join("\u001f");
    // a Lagoa recarrega a cada poucos segundos: refazer as opções fecharia o menu aberto
    if (select.dataset.opcoes === assinatura) return;
    select.dataset.opcoes = assinatura;
    select.innerHTML = `<option value="">${rotuloTodos}</option>` + lista
        .map((v) => `<option value="${escapar(v)}">${escapar(v)}</option>`).join("");
    select.value = atual || "";
}

async function carregarAuditoria() {
    const params = filtrosAuditoria();
    if (el.linkCsv) {
        const qs = params.toString();
        el.linkCsv.href = "/api/orq/auditoria/exportar" + (qs ? `?${qs}` : "");
    }
    if (el.auditLimpar) el.auditLimpar.classList.toggle("oculto", !filtroAuditoriaAtivo());
    params.set("limite", "1000");
    try {
        const dados = await buscarJSON(`/api/orq/auditoria?${params}`);
        estado.auditoria = dados.auditoria || [];
        estado.auditoriaCarregada = true;
        estado.auditoriaCarregadaEm = Date.now();
        const opcoes = dados.opcoes || {};
        preencherFiltroAuditoria(el.auditFiltroAtor, opcoes.atores, estado.auditoriaAtor, "Todos");
        preencherFiltroAuditoria(el.auditFiltroAcao, opcoes.acoes, estado.auditoriaAcao, "Todas");
        renderAuditoria();
    } catch (erro) {
        avisar(`Não consegui carregar a auditoria: ${erro.message}`, "erro");
    }
}

function filtroAuditoriaAtivo() {
    return Boolean(estado.auditoriaAtor || estado.auditoriaAcao);
}

function aplicarFiltroAuditoria() {
    estado.auditoriaAtor = el.auditFiltroAtor?.value || "";
    estado.auditoriaAcao = el.auditFiltroAcao?.value || "";
    estado.auditoriaPagina = 1;
    carregarAuditoria();
}

function renderAuditoria() {
    if (!el.corpoAuditoria) return;
    const total = estado.auditoria.length;
    const limite = Number(estado.auditoriaLimite) || 30;
    const paginas = Math.max(1, Math.ceil(total / limite));
    estado.auditoriaPagina = Math.min(Math.max(1, estado.auditoriaPagina), paginas);
    const inicio = (estado.auditoriaPagina - 1) * limite;
    const visiveis = estado.auditoria.slice(inicio, inicio + limite);
    if (!visiveis.length) {
        const msg = filtroAuditoriaAtivo() ? "Nenhum evento com esses filtros." : "Sem eventos.";
        el.corpoAuditoria.innerHTML = `<tr><td colspan="6"><p class="vazio">${msg}</p></td></tr>`;
    } else {
        el.corpoAuditoria.innerHTML = visiveis.map((ev) => `
            <tr>
                <td>${dataCurta(ev.quando)}</td>
                <td>${hora(ev.quando)}</td>
                <td>${escapar(ev.ator || "—")}</td>
                <td>${escapar(ev.acao)}</td>
                <td>${escapar(ev.recurso || "—")}</td>
                <td>${escapar(ev.resultado || "—")}</td>
            </tr>`).join("");
    }
    if (el.auditInfo) {
        el.auditInfo.textContent = total
            ? `${inicio + 1}–${Math.min(inicio + limite, total)} de ${total}`
            : "0 de 0";
    }
    if (el.auditAnterior) el.auditAnterior.disabled = estado.auditoriaPagina <= 1;
    if (el.auditProximo) el.auditProximo.disabled = estado.auditoriaPagina >= paginas;
}

// ---------- usuários & papéis ----------
const ROTULO_PERMISSOES = {
    "painel.ver": "Ver painel",
    "jobs.ver": "Ver jobs",
    "jobs.disparar": "Disparar jobs",
    "jobs.cancelar": "Cancelar jobs",
    "jobs.retry": "Retentar jobs",
    "processos.ver": "Ver automações",
    "processos.gerir": "Gerenciar automações",
    "triggers.gerir": "Gerenciar agendamentos",
    "pdd.gerir": "Gerenciar documentos/PDD",
    "assets.gerir": "Gerenciar credenciais",
    "assets.ler": "Ler credenciais",
    "assets.rotacionar": "Rotacionar segredos",
    "credenciais.ler": "Ler credenciais v2",
    "credenciais.rotacionar": "Rotacionar credenciais",
    "filas.gerir": "Gerenciar filas",
    "filas.itens_gerir": "Gerenciar itens das filas",
    "usuarios.gerir": "Gerenciar usuários",
    "auditoria.ver": "Ver auditoria",
    "auditoria.exportar": "Exportar auditoria",
    "maquinas.gerir": "Gerenciar dispositivos",
    "pacotes.instalar": "Instalar automações",
    "relatorios.ver": "Ver relatórios",
    "sistema.configurar": "Configurar sistema",
    "integracoes.gerir": "Gerenciar integrações",
    "aprovacoes.decidir": "Aprovar ou rejeitar pedidos dos robôs",
};
const PERFIS_ACESSO = {
    Administrador: Object.keys(ROTULO_PERMISSOES),
    Operador: ["painel.ver", "jobs.ver", "jobs.disparar"],
    Supervisor: ["painel.ver", "jobs.ver", "jobs.cancelar", "jobs.retry", "relatorios.ver",
        "aprovacoes.decidir"],
    Agendador: ["painel.ver", "processos.ver", "triggers.gerir"],
    "Gestor de filas": ["painel.ver", "jobs.ver", "filas.gerir", "filas.itens_gerir"],
    "Gestor de credenciais": ["painel.ver", "assets.ler", "assets.gerir", "assets.rotacionar",
        "credenciais.ler", "credenciais.rotacionar", "auditoria.ver"],
    Auditor: ["painel.ver", "jobs.ver", "auditoria.ver", "auditoria.exportar", "relatorios.ver"],
    "Gestor de dispositivos": ["painel.ver", "jobs.ver", "jobs.cancelar", "maquinas.gerir"],
    Desenvolvedor: ["painel.ver", "processos.ver", "processos.gerir", "pdd.gerir", "pacotes.instalar",
        "integracoes.gerir"],
    "Somente leitura": ["painel.ver", "jobs.ver", "processos.ver", "relatorios.ver"],
};

function rotuloPermissao(chave) {
    return ROTULO_PERMISSOES[chave] || chave;
}

// Áreas para mostrar as permissões agrupadas (tabela de perfis e editor).
const GRUPOS_PERMISSAO = [
    ["Painel e jobs", ["painel.ver", "jobs.ver", "jobs.disparar", "jobs.cancelar", "jobs.retry"]],
    ["Automações", ["processos.ver", "processos.gerir", "pacotes.instalar", "pdd.gerir", "triggers.gerir"]],
    ["Credenciais", ["assets.ler", "assets.gerir", "assets.rotacionar", "credenciais.ler", "credenciais.rotacionar"]],
    ["Filas", ["filas.gerir", "filas.itens_gerir"]],
    ["Dispositivos e aprovações", ["maquinas.gerir", "aprovacoes.decidir"]],
    ["Relatórios e auditoria", ["relatorios.ver", "auditoria.ver", "auditoria.exportar"]],
    ["Administração", ["usuarios.gerir", "integracoes.gerir", "sistema.configurar"]],
];

function agruparPermissoes(chaves) {
    const conhecidas = new Set(GRUPOS_PERMISSAO.flatMap(([, itens]) => itens));
    const grupos = GRUPOS_PERMISSAO
        .map(([area, itens]) => [area, itens.filter((c) => chaves.includes(c))])
        .filter(([, itens]) => itens.length);
    const outras = chaves.filter((c) => !conhecidas.has(c)).sort();
    if (outras.length) grupos.push(["Outras", outras]);
    return grupos;
}

function renderSeletorPermissoes() {
    if (!el.paPermissoes) return;
    const chaves = Array.from(new Set((estado.permissoes || [])
        .map((p) => (typeof p === "string" ? p : p?.nome || p?.chave || ""))
        .filter(Boolean))).sort();
    const assinatura = chaves.join("|");
    if (el.paPermissoes.dataset.chaves !== assinatura) {
        el.paPermissoes.dataset.chaves = assinatura;
        el.paPermissoes.innerHTML = agruparPermissoes(chaves).map(([area, itens]) => `
            <div class="perm-bloco">
                <span class="perm-area">${escapar(area)}</span>
                ${itens.map((chave) => `
                <label title="${escapar(chave)}">
                    <input type="checkbox" value="${escapar(chave)}">
                    ${escapar(rotuloPermissao(chave))}
                </label>`).join("")}
            </div>`).join("");
    }
    if (el.paPerfil) {
        el.paPerfil.innerHTML = `<option value="">Personalizado</option>` +
            Object.keys(PERFIS_ACESSO).map((nome) => `<option value="${escapar(nome)}">${escapar(nome)}</option>`).join("");
    }
}

function perfisDisponiveis() {
    return Array.from(new Set((estado.papeis || [])
        .map((p) => p?.nome || p)
        .filter((nome) => nome && String(nome).toLowerCase() !== "admin")))
        .sort((a, b) => String(a).localeCompare(String(b), "pt-BR"));
}

function renderCheckboxesPerfis(container, selecionadas = []) {
    if (!container) return;
    const nomes = perfisDisponiveis();
    const assinatura = nomes.join("|");
    if (container.dataset.perfis === assinatura) return;
    container.dataset.perfis = assinatura;
    container.innerHTML = nomes.map((nome) => `
        <label title="Perfil ${escapar(nome)}">
            <input type="checkbox" value="${escapar(nome)}" ${selecionadas.includes(nome) ? "checked" : ""}>
            ${escapar(nome)}
        </label>`).join("");
    if (!nomes.length) container.innerHTML = `<p class="vazio">Nenhum perfil cadastrado.</p>`;
}

function perfisMarcados(container) {
    if (!container) return [];
    return Array.from(container.querySelectorAll("input[type=checkbox]:checked")).map((box) => box.value);
}

function marcarPerfis(container, selecionadas = []) {
    if (!container) return;
    container.querySelectorAll("input[type=checkbox]").forEach((box) => {
        box.checked = selecionadas.includes(box.value);
    });
}

function aplicarPerfilPapel() {
    const nome = el.paPerfil?.value || "";
    const selecionadas = PERFIS_ACESSO[nome] || [];
    if (!el.paPermissoes) return;
    el.paPermissoes.querySelectorAll("input[type=checkbox]").forEach((box) => {
        box.checked = selecionadas.includes(box.value);
    });
    if (nome && el.paNome && !el.paNome.value.trim()) el.paNome.value = nome;
}

function permissoesMarcadas() {
    if (!el.paPermissoes) return [];
    return Array.from(el.paPermissoes.querySelectorAll("input[type=checkbox]:checked")).map((box) => box.value);
}

function renderUsuarios() {
    if (!el.usuarios) return;
    if (!estado.usuarios.length) {
        el.usuarios.innerHTML = `<tr><td colspan="5"><p class="vazio">Nenhum usuário.</p></td></tr>`;
        return;
    }
    el.usuarios.innerHTML = estado.usuarios.map((u) => {
        const perfis = (u.papeis || []).filter((p) => String(p).toLowerCase() !== "admin");
        const perfisHtml = perfis.map((p) => `<span class="tag">${escapar(p)}</span>`).join(" ") || "—";
        const acesso = u.admin
            ? `<span class="tag acesso-total">Administrador</span>`
            : `<span class="tag">${perfis.length ? "Por perfil" : "Sem perfil"}</span>`;
        const ativo = ativoBool(u.ativo);
        const status = `<span class="tag ${ativo ? "ativo" : "pausado"}">${ativo ? "Ativo" : "Inativo"}</span>`;
        return `
            <tr>
                <td><strong>${escapar(u.nome || "—")}</strong><span class="obs">${escapar(u.email)}</span></td>
                <td>${perfisHtml}</td>
                <td>${acesso}</td>
                <td>${status}</td>
                <td class="acoes">
                    <button class="acao" onclick="abrirAcesso(${Number(u.id)})">Editar acesso</button>
                    <button class="acao" onclick="alternarAtivo(${Number(u.id)}, ${ativo ? 0 : 1})">${ativo ? "Desativar" : "Ativar"}</button>
                    <button class="acao perigo" onclick="removerUsuario(${Number(u.id)})">Remover</button>
                </td>
            </tr>`;
    }).join("");
}

function resumoPermissoes(chaves) {
    if (!chaves.length) return `<span class="obs">Nenhuma permissão</span>`;
    const todas = Object.keys(ROTULO_PERMISSOES);
    if (todas.every((c) => chaves.includes(c))) {
        return `<span class="tag acesso-total">Acesso total</span> <span class="obs">todas as ${chaves.length} permissões</span>`;
    }
    return `<div class="perm-resumo">${agruparPermissoes(chaves).map(([area, itens]) => `
        <div class="perm-linha"><span class="perm-area">${escapar(area)}</span>
            <span class="perm-itens">${itens.map((c) => `<span class="perm-chip" title="${escapar(c)}">${escapar(rotuloPermissao(c))}</span>`).join("")}</span></div>`).join("")}</div>`;
}

function renderPapeis() {
    if (!el.papeis) return;
    if (!estado.papeis.length) {
        el.papeis.innerHTML = `<tr><td colspan="3"><p class="vazio">Nenhum perfil.</p></td></tr>`;
        return;
    }
    el.papeis.innerHTML = estado.papeis.map((p) => `
        <tr>
            <td><strong>${escapar(p.nome)}</strong><span class="obs">${(p.permissoes || []).length} permissão(ões)</span></td>
            <td>${resumoPermissoes(p.permissoes || [])}</td>
            <td class="acoes"><button class="acao" onclick="editarPapel('${escapar(p.nome)}')">Editar permissões</button></td>
        </tr>`).join("");
}

function renderSla() {
    if (!el.listaSla) return;
    const alertas = estado.alertas || [];
    if (el.slaTotal) {
        el.slaTotal.textContent = `${alertas.length} job(s)`;
    }
    if (!alertas.length) {
        el.listaSla.classList.remove("tem-mais");
        el.listaSla.innerHTML = `<p class="sla-vazio">Nenhum job acima do tempo limite.</p>`;
        return;
    }
    const rotulos = estado.sla?.rotulos || {};
    const cores = estado.sla?.cores || {};
    el.listaSla.classList.toggle("tem-mais", alertas.length > 4);
    el.listaSla.innerHTML = alertas.map((a) => {
        const rotulo = rotulos[a.alerta] || "Atenção";
        const cor = cores[a.alerta] || "#C0392B";
        const nome = a.processo_nome || "Sem processo";
        return `
            <button type="button" class="sla-item" style="--cor:${cor}"
                    onclick="abrirJob(${Number(a.id)})"
                    title="${escapar(rotulo)} · ${escapar(nome)}">
                <span class="sla-id">#${Number(a.id)}</span>
                <span class="sla-nome">${escapar(nome)}</span>
                <span class="sla-tempo">${escapar(duracaoSegundos(a.duracao_seg))}</span>
            </button>`;
    }).join("");
}

function abrirNovoUsuario() {
    el.formUsuario.reset();
    if (el.usuarioTitulo) el.usuarioTitulo.textContent = "Novo usuário";
    renderCheckboxesPerfis(el.usPapeis, []);
    marcarPerfis(el.usPapeis, []);
    el.dialogUsuario?.showModal();
}

async function criarUsuario(evento) {
    evento.preventDefault();
    const corpo = {
        nome: el.usNome.value.trim(),
        email: el.usEmail.value.trim(),
        senha: el.usSenha.value,
        papeis: perfisMarcados(el.usPapeis),
        admin: el.usAdmin.checked,
        ator: "painel",
    };
    try {
        await enviarJSON("/api/orq/usuarios", corpo);
        el.dialogUsuario?.close();
        carregar();
    } catch (erro) {
        avisar("Falha ao criar usuário: " + erro.message);
    }
}

function abrirAcesso(id) {
    const usuario = (estado.usuarios || []).find((u) => Number(u.id) === Number(id));
    if (!usuario) return;
    estado.acessoEditando = Number(id);
    if (el.acessoTitulo) el.acessoTitulo.textContent = `Editar acesso de ${usuario.nome || usuario.email}`;
    if (el.acessoEmail) el.acessoEmail.textContent = usuario.email;
    if (el.acessoAdmin) el.acessoAdmin.checked = !!usuario.admin;
    if (el.acessoAtivo) el.acessoAtivo.checked = ativoBool(usuario.ativo);
    renderCheckboxesPerfis(el.acessoPapeis, usuario.papeis || []);
    marcarPerfis(el.acessoPapeis, usuario.papeis || []);
    el.dialogAcesso?.showModal();
}

async function salvarAcesso(evento) {
    evento.preventDefault();
    if (!estado.acessoEditando) return;
    const corpo = {
        acao: "acesso",
        papeis: perfisMarcados(el.acessoPapeis),
        admin: !!el.acessoAdmin?.checked,
        ativo: el.acessoAtivo?.checked !== false,
        ator: "painel",
    };
    try {
        await enviarJSON(`/api/orq/usuarios/${estado.acessoEditando}/acao`, corpo);
        el.dialogAcesso?.close();
        carregar();
    } catch (erro) {
        avisar("Falha ao salvar acesso: " + erro.message);
    }
}

async function removerUsuario(id) {
    if (!confirm("Remover este usuário?")) return;
    try {
        await enviarJSON(`/api/orq/usuarios/${id}/acao`, { acao: "remover", ator: "painel" });
        carregar();
    } catch (erro) {
        avisar("Falha ao remover: " + erro.message);
    }
}

async function alternarAtivo(id, ativo) {
    try {
        await enviarJSON(`/api/orq/usuarios/${id}/acao`, { acao: "ativo", ativo: !!ativo, ator: "painel" });
        carregar();
    } catch (erro) {
        avisar("Falha ao alterar: " + erro.message);
    }
}

function abrirNovoPapel() {
    estado.papelEditando = null;
    el.formPapel.reset();
    if (el.papelTitulo) el.papelTitulo.textContent = "Novo perfil";
    if (el.paNome) el.paNome.readOnly = false;
    renderSeletorPermissoes();
    el.paPermissoes?.querySelectorAll("input[type=checkbox]").forEach((box) => { box.checked = false; });
    el.dialogPapel?.showModal();
}

function editarPapel(nome) {
    const papel = (estado.papeis || []).find((p) => p.nome === nome);
    if (!papel) return;
    estado.papelEditando = nome;
    if (el.papelTitulo) el.papelTitulo.textContent = `Editar perfil ${nome}`;
    if (el.paNome) {
        el.paNome.value = nome;
        el.paNome.readOnly = true;
    }
    if (el.paPerfil) el.paPerfil.value = "";
    renderSeletorPermissoes();
    el.paPermissoes?.querySelectorAll("input[type=checkbox]").forEach((box) => {
        box.checked = (papel.permissoes || []).includes(box.value);
    });
    el.dialogPapel?.showModal();
}

async function salvarPapel(evento) {
    evento.preventDefault();
    const permissoes = permissoesMarcadas();
    try {
        if (estado.papelEditando) {
            await enviarJSON(
                `/api/orq/papeis/${encodeURIComponent(estado.papelEditando)}/permissoes`,
                { permissoes, ator: "painel" }
            );
        } else {
            await enviarJSON("/api/orq/papeis", {
                nome: el.paNome.value.trim(),
                permissoes,
                ator: "painel",
            });
        }
        el.dialogPapel?.close();
        carregar();
    } catch (erro) {
        avisar("Falha ao salvar perfil: " + erro.message);
    }
}

async function alternarFila(id, ativo) {
    try {
        await enviarJSON(`/api/orq/filas/${id}/acao`, { acao: "ativo", ativo: !!ativo, ator: "painel" });
        carregar();
    } catch (erro) {
        avisar("Falha ao alterar fila: " + erro.message);
    }
}

async function removerAsset(id) {
    try {
        await enviarJSON(`/api/orq/assets/${id}/remover`, { ator: "painel" });
        carregar();
    } catch (erro) {
        avisar("Falha ao remover asset: " + erro.message);
    }
}

async function rotacionarAsset(nome) {
    const novo = prompt(`Novo valor para '${nome}':`);
    if (novo === null) return;
    try {
        await enviarJSON(`/api/orq/assets/${encodeURIComponent(nome)}/rotacionar`, {
            valor: novo,
            ator: "painel",
        });
        carregar();
    } catch (erro) {
        avisar("Falha ao rotacionar: " + erro.message);
    }
}

const ROTULO_TIPO_ASSET = { segredo: "segredo", texto: "texto", totp: "código 2FA", externo: "cofre externo" };
const DICA_TIPO_ASSET = {
    totp: ["segredo base32 ou otpauth://…", "Cole o segredo que o site mostra ao configurar o 2FA (o texto por trás do QR Code). O robô usa agente.totp(\"nome\") e recebe só o código de 6 dígitos — o segredo não sai da Lagoa."],
    externo: ["azure://cofre/segredo ou hashicorp://caminho#campo", "O valor fica no cofre da empresa e é buscado na hora (Azure Key Vault ou HashiCorp Vault). Configure o acesso no .env da Lagoa (COFRE_AZURE_* ou COFRE_HASHICORP_*)."],
};

function atualizarDicaAsset() {
    const dica = DICA_TIPO_ASSET[el.asTipo.value];
    el.asValor.placeholder = dica ? dica[0] : "valor/senha";
    el.asValor.style.width = dica ? "300px" : "150px";
    const texto = document.getElementById("as-dica");
    texto.textContent = dica ? dica[1] : "";
    texto.classList.toggle("oculto", !dica);
}
el.asTipo?.addEventListener("change", atualizarDicaAsset);

async function criarAsset(evento) {
    evento.preventDefault();
    const corpo = {
        nome: el.asNome.value.trim(),
        usuario: el.asUsuario.value.trim() || null,
        valor: el.asValor.value,
        tipo: el.asTipo.value,
        descricao: el.asDesc.value.trim() || null,
        ator: "painel",
    };
    try {
        await enviarJSON("/api/orq/assets", corpo);
        el.formAsset.reset();
        atualizarDicaAsset();
        carregar();
    } catch (erro) {
        avisar("Falha ao salvar asset: " + erro.message);
    }
}

// ---------- filas (datapool) ----------
function renderFilas() {
    if (!estado.filas.length) {
        el.filas.innerHTML = `<tr><td colspan="6"><p class="vazio">Nenhuma fila criada.</p></td></tr>`;
        return;
    }
    el.filas.innerHTML = estado.filas.map((f) => {
        const itens = estado.itensPorFila[f.nome] || [];
        const contagens = itens.reduce((acc, i) => {
            acc[i.status] = (acc[i.status] || 0) + 1;
            return acc;
        }, {});
        const progresso = ["novo", "em_processamento", "concluido", "falhou", "abandonado"]
            .filter((s) => contagens[s])
            .map((s) => `<span class="badge ${s}" style="--cor:${corItem(s)}"><span class="ponto"></span>
                ${escapar(rotuloItem(s))} ${contagens[s]}</span>`).join(" ") || "—";
        const executores = (f.processos || []).map((p) => `<span class="tag">${escapar(p.nome || "?")}</span>`);
        const executor = executores.length
            ? `${executores.join("")}${executores.length > 1 ? ` <span class="tag">round-robin ×${executores.length}</span>` : ""}`
            : (f.processo_id ? `#${f.processo_id}` : "(sem executor)");
        const ativa = f.ativo === undefined || f.ativo === null || Number(f.ativo) !== 0;
        return `
            <tr>
                <td class="num">${f.id}</td>
                <td>${escapar(f.nome)} ${ativa ? `<span class="tag">ativa</span>` : `<span class="tag pausada">pausada</span>`}</td>
                <td>${executor}<div class="obs">${escapar(f.descricao || "")}</div></td>
                <td class="num">${itens.length}</td>
                <td class="fila-progresso">${progresso}</td>
                <td class="acoes">
                    <button class="acao" onclick="abrirFila(${f.id})">Itens</button>
                    <button class="acao" onclick="alternarFila(${f.id}, ${ativa ? 0 : 1})">
                        ${ativa ? "Pausar" : "Ativar"}</button>
                    <button class="acao" onclick="removerFila(${f.id})">Remover</button>
                </td>
            </tr>`;
    }).join("");
}

function renderItens() {
    const fila = estado.filas.find((f) => f.id === estado.filaSelecionada);
    el.detalheFila.classList.toggle("oculto", !fila);
    if (!fila) return;
    el.detalheFilaTitulo.textContent = `Itens da fila: ${fila.nome}`;
    sincronizarProcessosFila(fila);

    const itens = estado.itensPorFila[fila.nome] || [];
    renderFiltrosItens(itens);
    const visiveis = itens.filter((i) => estado.filtroItem === "todos" || i.status === estado.filtroItem);
    if (!visiveis.length) {
        el.itens.innerHTML = `<tr><td colspan="5"><p class="vazio">Nenhum item neste filtro.</p></td></tr>`;
        return;
    }
    el.itens.innerHTML = visiveis.map((i) => {
        const prioridade = i.prioridade ?? 0;
        return `
            <tr>
                <td class="num">${i.id}</td>
                <td>${escapar(i.referencia || "—")}</td>
                <td><span class="badge ${i.status}" style="--cor:${corItem(i.status)}"><span class="ponto"></span>
                    ${escapar(rotuloItem(i.status))}</span></td>
                <td class="num">
                    <input type="number" class="item-prioridade" value="${prioridade}" style="width:70px"
                        onchange="definirPrioridadeItem(${i.id}, this.value)">
                </td>
                <td>${i.dados ? `<span class="obs">${escapar(JSON.stringify(i.dados))}</span>` : ""}${
                    i.mensagem ? `<div class="obs">${escapar(i.mensagem)}</div>` : ""}</td>
            </tr>`;
    }).join("");
}

function renderFiltrosItens(itens) {
    const contagens = itens.reduce((acc, i) => {
        acc[i.status] = (acc[i.status] || 0) + 1;
        return acc;
    }, {});
    const status = ["novo", "em_processamento", "concluido", "falhou", "abandonado"];
    const opcoes = [["todos", "Todos", itens.length]];
    status.forEach((s) => opcoes.push([s, rotuloItem(s), contagens[s] || 0]));
    el.filtrosItens.innerHTML = opcoes
        .filter(([, , n]) => n > 0 || itens.length === 0)
        .map(([chave, rotulo, n]) => `
            <button type="button" class="chip ${estado.filtroItem === chave ? "ativo" : ""}"
                onclick="estado.filtroItem='${chave}'; renderItens();">
                ${escapar(rotulo)} <b>${n}</b>
            </button>`).join("");
}

function sincronizarProcessosFila(fila) {
    const atuais = (fila.processos || []).map((p) => String(p.id));
    const opcoes = estado.processos.map((p) =>
        `<option value="${p.id}" ${atuais.includes(String(p.id)) ? "selected" : ""}>${escapar(p.nome)}</option>`);
    el.fiProcessos.innerHTML = opcoes.join("");
}

async function salvarProcessosFila(evento) {
    evento.preventDefault();
    if (!estado.filaSelecionada) return;
    const processos = Array.from(el.fiProcessos.selectedOptions).map((o) => Number(o.value));
    try {
        await enviarJSON(`/api/orq/filas/${estado.filaSelecionada}/processos`, { processos });
        carregar();
    } catch (erro) {
        avisar("Falha ao salvar executores: " + erro.message);
    }
}

async function definirPrioridadeItem(itemId, valor) {
    try {
        await enviarJSON(`/api/orq/itens/${itemId}/prioridade`, { prioridade: Number(valor) || 0 });
        carregar();
    } catch (erro) {
        avisar("Falha ao definir prioridade: " + erro.message);
    }
}

async function criarFila(evento) {
    evento.preventDefault();
    const corpo = {
        nome: el.fiNome.value.trim(),
        processo_id: el.fiProcesso.value ? Number(el.fiProcesso.value) : null,
        descricao: el.fiDesc.value.trim() || null,
    };
    try {
        await enviarJSON("/api/orq/filas", corpo);
        el.formFila.reset();
        el.fiProcesso.value = "";
        carregar();
    } catch (erro) {
        avisar("Falha ao criar fila: " + erro.message);
    }
}

async function adicionarItens(evento) {
    evento.preventDefault();
    const texto = el.fiItensJson.value.trim();
    let itens;
    try {
        itens = JSON.parse(texto);
    } catch (e) {
        avisar("JSON inválido no campo de itens.");
        return;
    }
    if (!Array.isArray(itens)) itens = [itens];
    const corpo = {
        itens,
        referencia_campo: el.fiRefCampo.value.trim() || null,
        prioridade: Number(el.fiPrioridade.value) || 0,
    };
    try {
        await enviarJSON(`/api/orq/filas/${estado.filaSelecionada}/itens`, corpo);
        el.fiItensJson.value = "";
        carregar();
    } catch (erro) {
        avisar("Falha ao adicionar itens: " + erro.message);
    }
}

async function removerFila(id) {
    if (!confirm("Apagar a fila e todos os itens?")) return;
    try {
        await enviarJSON(`/api/orq/filas/${id}/remover`, {});
        estado.filaSelecionada = null;
        carregar();
    } catch (erro) {
        avisar("Falha ao remover fila: " + erro.message);
    }
}

function abrirFila(id) {
    estado.filaSelecionada = estado.filaSelecionada === id ? null : id;
    carregar();
}

// ---------- fluxos e PDD ----------
const PD_TIPOS = {
    inicio: { rotulo: "Início", cor: "#1FA463", icone: "●" },
    acao: { rotulo: "Ação", cor: "#1F5FD1", icone: "▶" },
    decisao: { rotulo: "Decisão", cor: "#E0A400", icone: "◆" },
    excecao: { rotulo: "Exceção", cor: "#C0392B", icone: "!" },
    fim: { rotulo: "Fim", cor: "#8A8378", icone: "■" },
};
const PD_REGRAS_TEXTO = [
    { padrao: /^(se|caso)\s+/i, tipo: "decisao", ramo: "sim" },
    { padrao: /^(senão|senao|else|caso contrário|caso contrario)\s+/i, tipo: "decisao", ramo: "nao" },
    { padrao: /^(erro|exceção|excecao|falha)\s+/i, tipo: "excecao", ramo: "" },
    { padrao: /^fim\b/i, tipo: "fim", ramo: "" },
    { padrao: /^(início|inicio)\b/i, tipo: "inicio", ramo: "" },
];

function passosDoTexto(texto) {
    return String(texto || "").split(/\r?\n/).map((linha) => linha.trim()).filter(Boolean).map((nome) => {
        let tipo = "acao";
        let sim = "";
        let nao = "";
        for (const regra of PD_REGRAS_TEXTO) {
            if (regra.padrao.test(nome)) {
                tipo = regra.tipo;
                if (regra.ramo === "sim") sim = "Sim";
                if (regra.ramo === "nao") nao = "Não";
                break;
            }
        }
        return { nome, tipo, detalhe: "", sim, nao };
    });
}

function coletarPassos() {
    if (!el.pdPassos) return estado.fluxoRascunho.map((p) => ({ ...p }));
    return Array.from(el.pdPassos.querySelectorAll(".pd-passo")).map((linha, i) => {
        const tipo = linha.querySelector(".pd-tipo").value;
        return {
            nome: linha.querySelector(".pd-nome").value.trim(),
            tipo,
            detalhe: linha.querySelector(".pd-detalhe").value.trim(),
            sim: tipo === "decisao" ? (linha.querySelector(".pd-sim")?.value || "").trim() : "",
            nao: tipo === "decisao" ? (linha.querySelector(".pd-nao")?.value || "").trim() : "",
            x: Number(estado.fluxoRascunho[i]?.x ?? 60),
            y: Number(estado.fluxoRascunho[i]?.y ?? 60 + i * 104),
        };
    });
}

function nosDoDiagrama() {
    const passos = estado.fluxoRascunho || [];
    const primeiro = passos[0] || { x: 60 };
    const ultimo = passos[passos.length - 1] || { x: 60, y: 10 };
    const temInicio = passos.some((p) => p.tipo === "inicio");
    const temFim = passos.some((p) => p.tipo === "fim");
    return [
        ...(temInicio ? [] : [{ nome: "Início", tipo: "inicio", x: primeiro.x ?? 60, y: 12 }]),
        ...passos.map((p, i) => ({ ...p, indice: i })),
        ...(temFim ? [] : [{ nome: "Fim", tipo: "fim", x: ultimo.x ?? 60, y: (ultimo.y ?? 10) + 104 }]),
    ];
}

function desenharLinhas() {
    const svg = el.pdCanvas?.querySelector("svg.pd-linhas");
    if (!svg) return;
    const nos = nosDoDiagrama();
    let tracos = `<defs><marker id="pd-seta" viewBox="0 0 10 10" refX="9" refY="5"
        markerWidth="6" markerHeight="6" orient="auto-start-reverse">
        <path d="M 0 0 L 10 5 L 0 10 z" fill="var(--text-secondary)"></path></marker></defs>`;
    for (let i = 0; i < nos.length - 1; i += 1) {
       const atual = nos[i];
        const proximo = nos[i + 1];
        const x1 = (atual.x ?? 60) + (atual.tipo === "decisao" ? 75 : 95);
        const y1 = (atual.y ?? 60) + (atual.tipo === "decisao" ? 75 : 58);
        const x2 = (proximo.x ?? 60) + (proximo.tipo === "decisao" ? 75 : 95);
        const y2 = proximo.y ?? 60;
        const meio = (y1 + y2) / 2;
        tracos += `<path d="M ${x1} ${y1} C ${x1} ${meio}, ${x2} ${meio}, ${x2} ${y2}" marker-end="url(#pd-seta)"></path>`;
        if (atual.tipo === "decisao") {
            tracos += `<text x="${x1 + 9}" y="${meio - 4}">sim</text>`;
            if (atual.nao) {
                tracos += `<text class="pd-ramo-nao" x="${x1 - 34}" y="${meio - 4}">não: ${escapar(String(atual.nao).slice(0, 18))}</text>`;
            }
        }
    }
    svg.innerHTML = tracos;
}

function renderCanvas() {
    if (!el.pdCanvas) return;
    const nos = nosDoDiagrama();
    const altura = Math.max(300, ...nos.map((n) => (n.y ?? 0) + (n.tipo === "decisao" ? 160 : 96)));
    const largura = Math.max(560, ...nos.map((n) => (n.x ?? 0) + 240));
    el.pdCanvas.style.height = `${altura}px`;
    el.pdCanvas.innerHTML = `<svg class="pd-linhas" width="${largura}" height="${altura}"></svg>` +
        nos.map((n) => {
            const info = PD_TIPOS[n.tipo] || PD_TIPOS.acao;
            const arrastavel = Number.isInteger(n.indice) ? ` data-pd-indice="${n.indice}"` : "";
            const ramo = n.tipo === "decisao" && n.nao ? `<small>não: ${escapar(n.nao)}</small>` : "";
            return `<div class="pd-no tipo-${n.tipo}"${arrastavel}
                style="left:${n.x}px;top:${n.y}px;--cor:${info.cor}">
                <span class="pd-no-icone">${info.icone}</span>
                <span class="pd-no-corpo"><strong>${escapar(n.nome)}</strong>
                <small>${info.rotulo}</small>${ramo}</span></div>`;
        }).join("");
    desenharLinhas();
}

function renderPassosEditaveis(passos) {
    estado.fluxoRascunho = (passos || []).map((p, i) => ({
        nome: p.nome || "Nova etapa",
        tipo: PD_TIPOS[p.tipo] ? p.tipo : "acao",
        detalhe: p.detalhe || "",
        sim: p.sim || "",
        nao: p.nao || "",
        x: Number.isFinite(Number(p.x)) ? Number(p.x) : 60,
        y: Number.isFinite(Number(p.y)) ? Number(p.y) : 60 + i * 104,
    }));
    if (!el.pdPassos) return;
    el.pdPassos.innerHTML = estado.fluxoRascunho.map((p, i) => `
        <div class="pd-passo" data-i="${i}">
            <select class="pd-tipo" aria-label="Tipo do passo">
                ${Object.entries(PD_TIPOS).map(([valor, info]) =>
                    `<option value="${valor}"${valor === p.tipo ? " selected" : ""}>${info.rotulo}</option>`).join("")}
            </select>
            <input class="pd-nome" value="${escapar(p.nome)}" placeholder="descrição do passo">
            <input class="pd-detalhe" value="${escapar(p.detalhe)}" placeholder="detalhe (opcional)">
            ${p.tipo === "decisao" ? `
            <input class="pd-sim" value="${escapar(p.sim)}" placeholder="sim →">
            <input class="pd-nao" value="${escapar(p.nao)}" placeholder="não →">` : ""}
            <button type="button" class="acao" data-pd-acao="subir" title="Subir"${i === 0 ? " disabled" : ""}>↑</button>
            <button type="button" class="acao" data-pd-acao="descer" title="Descer"${i === estado.fluxoRascunho.length - 1 ? " disabled" : ""}>↓</button>
            <button type="button" class="acao perigo" data-pd-acao="remover" title="Remover">×</button>
        </div>`).join("");
    renderCanvas();
}

function iniciarArraste(evento) {
    const no = evento.target.closest(".pd-no[data-pd-indice]");
    if (!no || !el.pdCanvas) return;
    const indice = Number(no.dataset.pdIndice);
    const passo = estado.fluxoRascunho[indice];
    if (!passo) return;
    evento.preventDefault();
    const caixa = el.pdCanvas.getBoundingClientRect();
    const deslocamentoX = evento.clientX - caixa.left - parseFloat(no.style.left || "0");
    const deslocamentoY = evento.clientY - caixa.top - parseFloat(no.style.top || "0");
    no.setPointerCapture(evento.pointerId);
    const mover = (e) => {
        passo.x = Math.max(4, Math.round(e.clientX - caixa.left - deslocamentoX));
        passo.y = Math.max(4, Math.round(e.clientY - caixa.top - deslocamentoY));
        no.style.left = `${passo.x}px`;
        no.style.top = `${passo.y}px`;
        desenharLinhas();
    };
    const parar = () => {
        no.removeEventListener("pointermove", mover);
        no.removeEventListener("pointerup", parar);
    };
    no.addEventListener("pointermove", mover);
    no.addEventListener("pointerup", parar);
}

function novoFluxo() {
    estado.fluxoEditando = "novo";
    el.formFluxo.classList.remove("oculto");
    el.pdNome.value = "";
    el.pdExecucoes.value = "1";
    if (el.pdTipo) el.pdTipo.value = "";
    if (el.pdPessoas) el.pdPessoas.value = "";
    if (el.pdTempo) el.pdTempo.value = "";
    el.pdDescricao.value = "";
    el.pdPassosTexto.value = "";
    el.pdErro.textContent = "";
    renderPassosEditaveis([
        { nome: "Início", tipo: "inicio", detalhe: "" },
        { nome: "Abrir o sistema", tipo: "acao", detalhe: "" },
        { nome: "Fim", tipo: "fim", detalhe: "" },
    ]);
    el.pdNome.focus();
}

function editarFluxo(id) {
    const fluxo = estado.fluxos.find((f) => String(f.id) === String(id));
    if (!fluxo) return;
    estado.fluxoEditando = fluxo.id;
    el.formFluxo.classList.remove("oculto");
    el.pdNome.value = fluxo.nome || "";
    el.pdExecucoes.value = fluxo.execucoes_por_dia || 1;
    if (el.pdTipo) el.pdTipo.value = fluxo.tipo || "";
    if (el.pdPessoas) el.pdPessoas.value = fluxo.pessoas ?? "";
    if (el.pdTempo) el.pdTempo.value = fluxo.tempo || "";
    el.pdDescricao.value = fluxo.descricao || "";
    el.pdPassosTexto.value = "";
    el.pdErro.textContent = "";
    renderPassosEditaveis(fluxo.passos || []);
}

function cancelarFluxo() {
    estado.fluxoEditando = null;
    estado.fluxoRascunho = [];
    el.formFluxo.classList.add("oculto");
    el.pdErro.textContent = "";
}

async function salvarFluxo(evento) {
    evento.preventDefault();
    const passos = coletarPassos().filter((p) => p.nome);
    if (!passos.length) {
        el.pdErro.textContent = "Descreva ao menos um passo do processo.";
        return;
    }
    const corpo = {
        nome: el.pdNome.value.trim(),
        execucoes_por_dia: Number(el.pdExecucoes.value),
        tipo: el.pdTipo ? el.pdTipo.value.trim() : "",
        pessoas: el.pdPessoas && el.pdPessoas.value !== "" ? Number(el.pdPessoas.value) : 0,
        tempo: el.pdTempo ? el.pdTempo.value.trim() : "",
        descricao: el.pdDescricao.value.trim(),
        passos,
    };
    const editando = estado.fluxoEditando !== "novo" ? estado.fluxoEditando : null;
    try {
        await enviarJSON(editando ? `/api/orq/fluxos/${editando}` : "/api/orq/fluxos", corpo);
        cancelarFluxo();
        carregar();
    } catch (erro) {
        el.pdErro.textContent = "Falha ao salvar: " + erro.message;
    }
}

function renderFluxos() {
    if (!el.fluxos) return;
    el.fluxos.innerHTML = estado.fluxos.map((f) => `
        <tr>
            <td><strong>${escapar(f.nome)}</strong></td>
            <td>${escapar(f.tipo || "—")}</td>
            <td>${Number(f.execucoes_por_dia) || 1}</td>
            <td>${Number(f.qtd_passos) || 0}</td>
            <td>v${Number(f.versao) || 1}</td>
            <td>${haQuanto(f.atualizado_em || f.criado_em)}</td>
            <td><div class="acoes">
                <button type="button" class="acao" data-fluxo-acao="editar" data-id="${f.id}">Editar</button>
                <button type="button" class="acao" data-fluxo-acao="pdd" data-id="${f.id}">Ver PDD</button>
                <button type="button" class="acao perigo" data-fluxo-acao="remover" data-id="${f.id}">Remover</button>
            </div></td>
        </tr>`).join("") || `<tr><td colspan="7" class="vazio">Nenhum fluxo cadastrado. Clique em “+ Novo fluxo”.</td></tr>`;
}

async function abrirPdd(id) {
    try {
        const dados = await buscarJSON(`/api/orq/fluxos/${id}`);
        estado.pddAtual = dados.fluxo.id;
        el.pddTitulo.textContent = `PDD · ${dados.fluxo.nome} (v${dados.fluxo.versao})`;
        el.pddTexto.textContent = dados.markdown || "";
        el.dialogPdd.showModal();
    } catch (erro) {
        avisar("Não foi possível abrir o PDD: " + erro.message);
    }
}

async function removerFluxo(id) {
    if (!window.confirm("Remover este fluxo e seu PDD?")) return;
    try {
        await enviarJSON(`/api/orq/fluxos/${id}/remover`, {});
        if (String(estado.fluxoEditando) === String(id)) cancelarFluxo();
        carregar();
    } catch (erro) {
        avisar("Falha ao remover: " + erro.message);
    }
}

// ---------- modal ----------
function preencherProcessosSelects() {
    const opcoes = estado.processos.map((p) => `<option value="${p.id}">${escapar(p.nome)}</option>`).join("");

    // Preserva a seleção do modal entre os refreshes automáticos (senão o
    // <select> voltaria sempre para o primeiro processo do catálogo).
    const selecionado = el.campoProcesso.value;
    el.campoProcesso.innerHTML = opcoes;
    if (selecionado && estado.processos.some((p) => String(p.id) === String(selecionado))) {
        el.campoProcesso.value = selecionado;
    }

    if (!el.trProcesso.dataset.pronto) {
        el.trProcesso.innerHTML = opcoes;
        el.trProcesso.dataset.pronto = "1";
    }
    if (!el.fiProcesso.dataset.pronto) {
        el.fiProcesso.innerHTML = `<option value="">sem executor</option>` + opcoes;
        el.fiProcesso.dataset.pronto = "1";
    }
    if (el.trMaquina) {
        const maquinaSel = el.trMaquina.value;
        el.trMaquina.innerHTML = `<option value="">Qualquer máquina</option>` + estado.maquinas
            .map((m) => `<option value="${m.id}">${escapar(m.nome)}</option>`).join("");
        if (maquinaSel && estado.maquinas.some((m) => String(m.id) === String(maquinaSel))) {
            el.trMaquina.value = maquinaSel;
        }
    }
}

function abrirModal(processoId = null) {
    preencherProcessosSelects();
    el.campoMaquina.innerHTML = `<option value="">Qualquer máquina disponível</option>` +
        estado.maquinas.map((m) => `<option value="${m.id}">${escapar(m.nome)}</option>`).join("");
    if (processoId != null) el.campoProcesso.value = String(processoId);
    el.campoTag.value = "";
    el.campoObs.value = "";
    el.modal.showModal();
}

async function dispararJob(evento) {
    evento.preventDefault();
    const corpo = {
        processo_id: Number(el.campoProcesso.value),
        maquina_id: el.campoMaquina.value ? Number(el.campoMaquina.value) : null,
        requisito_tag: el.campoTag.value.trim() || null,
        mensagem: el.campoObs.value.trim() || null,
    };
    try {
        await enviarJSON("/api/orq/jobs", corpo);
        el.modal.close();
        carregar();
    } catch (erro) {
        avisar("Não foi possível disparar o job: " + erro.message);
    }
}

async function cancelarJob(id) {
    try {
        await enviarJSON(`/api/orq/jobs/${id}/cancelar`, {});
        carregar();
    } catch (erro) {
        avisar("Falha ao cancelar: " + erro.message);
    }
}

el.btnNovo.addEventListener("click", () => abrirModal());
el.btnCancelarModal.addEventListener("click", () => el.modal.close());
el.form.addEventListener("submit", dispararJob);
el.formTrigger.addEventListener("submit", criarTrigger);
el.btnNovoTrigger.addEventListener("click", () => {
    el.formTrigger.classList.remove("oculto");
    el.trProcesso.focus();
});
el.trCancelar.addEventListener("click", () => el.formTrigger.classList.add("oculto"));
el.trTipo.addEventListener("change", atualizarTipoTrigger);
el.btnNovoCongelamento.addEventListener("click", novoCongelamento);
el.cgCancelar.addEventListener("click", () => el.formCongelamento.classList.add("oculto"));
el.cgTipo.addEventListener("change", atualizarTipoCongelamento);
el.formCongelamento.addEventListener("submit", criarCongelamento);
el.formPacote.addEventListener("submit", enviarPacote);
el.formPacoteGit.addEventListener("submit", instalarPacoteGit);
el.formAsset.addEventListener("submit", criarAsset);
el.formFila.addEventListener("submit", criarFila);
el.formFilaProcessos.addEventListener("submit", salvarProcessosFila);
el.formItens.addEventListener("submit", adicionarItens);
el.formUsuario?.addEventListener("submit", criarUsuario);
el.formAcesso?.addEventListener("submit", salvarAcesso);
el.formPapel?.addEventListener("submit", salvarPapel);
if (el.paPerfil) el.paPerfil.addEventListener("change", aplicarPerfilPapel);
if (el.btnNovoUsuario) el.btnNovoUsuario.addEventListener("click", abrirNovoUsuario);
if (el.btnNovoPapel) el.btnNovoPapel.addEventListener("click", abrirNovoPapel);
document.querySelectorAll("[data-fechar]").forEach((botao) => {
    botao.addEventListener("click", () => document.getElementById(botao.dataset.fechar)?.close());
});
el.formMaquina.addEventListener("submit", criarMaquina);
if (el.instaladorBaixar) {
    el.instaladorBaixar.addEventListener("click", () => {
        if (estado.instaladorMaquina) baixarInstalador(estado.instaladorMaquina);
    });
}
if (el.dispositivos) {
    el.dispositivos.addEventListener("click", (ev) => {
        const botao = ev.target.closest("button[data-maq]");
        if (!botao) return;
        const acoes = {
            token: emitirToken,
            revogar: revogarToken,
            editar: editarMaquina,
            instalador: (nome) => baixarInstalador(nome, undefined, true),
            remover: removerMaquina,
            comandos: abrirMaquina,
        };
        const acao = acoes[botao.dataset.maq];
        if (acao) acao(botao.dataset.nome);
    });
}
document.querySelectorAll(".sidebar-nav .nav-link[data-secao]").forEach((b) =>
    b.addEventListener("click", () => trocarAba(b.dataset.secao)));
window.addEventListener("hashchange", () => {
    const aba = (location.hash || "").replace("#", "");
    if (TITULOS[aba]) trocarAba(aba);
});
const abaInicial = (location.hash || "").replace("#", "");
trocarAba(TITULOS[abaInicial] ? abaInicial : "jobs");
el.formLogin.addEventListener("submit", entrar);
if (el.btnSair) el.btnSair.addEventListener("click", sair);
if (el.btnSairTopo) el.btnSairTopo.addEventListener("click", sair);
if (el.jobFechar) el.jobFechar.addEventListener("click", () => {
    estado.jobAberto = null;
    el.dialogJob.close();
});
el.detalheFilaFechar.addEventListener("click", () => {
    estado.filaSelecionada = null;
    carregar();
});
document.querySelectorAll(".aba").forEach((b) =>
    b.addEventListener("click", () => trocarAba(b.dataset.aba)));
if (el.btnAgendaLista) el.btnAgendaLista.addEventListener("click", () => mudarVisaoAgenda("lista"));
if (el.btnAgendaCalendario) el.btnAgendaCalendario.addEventListener("click", () => mudarVisaoAgenda("calendario"));
if (el.calPrev) el.calPrev.addEventListener("click", () => mudarMes(-1));
if (el.calNext) el.calNext.addEventListener("click", () => mudarMes(1));
if (el.calHoje) el.calHoje.addEventListener("click", irParaHoje);
if (el.formVariaveis) el.formVariaveis.addEventListener("submit", salvarVariaveis);
if (el.formLicenca) el.formLicenca.addEventListener("submit", ativarLicenca);
if (el.btnLicencaVerificar) el.btnLicencaVerificar.addEventListener("click", verificarLicenca);
if (el.licencaRemover) el.licencaRemover.addEventListener("click", removerLicenca);
if (el.variaveisCancelar) el.variaveisCancelar.addEventListener("click", () => el.dialogVariaveis.close());
if (el.btnNovoFluxo) el.btnNovoFluxo.addEventListener("click", novoFluxo);
if (el.formFluxo) el.formFluxo.addEventListener("submit", salvarFluxo);
if (el.pdCancelar) el.pdCancelar.addEventListener("click", cancelarFluxo);
if (el.pdGerarTexto) {
    el.pdGerarTexto.addEventListener("click", () => {
        const passos = passosDoTexto(el.pdPassosTexto.value);
        if (!passos.length) {
            el.pdErro.textContent = "Escreva uma etapa por linha antes de gerar.";
            return;
        }
        el.pdErro.textContent = "";
        renderPassosEditaveis(passos);
    });
}
document.querySelectorAll("button[data-pd-tipo]").forEach((botao) =>
    botao.addEventListener("click", () => {
        const passos = coletarPassos();
        const tipo = botao.dataset.pdTipo;
        passos.push({ nome: "Nova etapa", tipo, detalhe: "", sim: tipo === "decisao" ? "Sim" : "", nao: tipo === "decisao" ? "Não" : "" });
        renderPassosEditaveis(passos);
    }));
if (el.pdPassos) {
    el.pdPassos.addEventListener("click", (ev) => {
        const botao = ev.target.closest("button[data-pd-acao]");
        if (!botao) return;
        const i = Number(botao.closest(".pd-passo").dataset.i);
        const passos = coletarPassos();
        if (botao.dataset.pdAcao === "remover") passos.splice(i, 1);
        if (botao.dataset.pdAcao === "subir" && i > 0) [passos[i - 1], passos[i]] = [passos[i], passos[i - 1]];
        if (botao.dataset.pdAcao === "descer" && i < passos.length - 1) [passos[i + 1], passos[i]] = [passos[i], passos[i + 1]];
        renderPassosEditaveis(passos);
    });
    el.pdPassos.addEventListener("change", (ev) => {
        if (!ev.target.matches(".pd-tipo")) return;
        const i = Number(ev.target.closest(".pd-passo").dataset.i);
        const passos = coletarPassos();
        if (passos[i].tipo === "decisao") {
            passos[i].sim = passos[i].sim || "Sim";
            passos[i].nao = passos[i].nao || "Não";
        }
        renderPassosEditaveis(passos);
    });
    el.pdPassos.addEventListener("input", (ev) => {
        if (!ev.target.matches(".pd-nome, .pd-detalhe, .pd-sim, .pd-nao")) return;
        const i = Number(ev.target.closest(".pd-passo").dataset.i);
        const campo = ev.target.classList[0].replace("pd-", "");
        const valor = ev.target.value;
        if (estado.fluxoRascunho[i]) estado.fluxoRascunho[i][campo] = valor;
        renderCanvas();
    });
}
if (el.pdCanvas) el.pdCanvas.addEventListener("pointerdown", iniciarArraste);
if (el.fluxos) {
    el.fluxos.addEventListener("click", (ev) => {
        const botao = ev.target.closest("button[data-fluxo-acao]");
        if (!botao) return;
        const acoes = { editar: editarFluxo, pdd: abrirPdd, remover: removerFluxo };
        const acao = acoes[botao.dataset.fluxoAcao];
        if (acao) acao(botao.dataset.id);
    });
}
if (el.pddFechar) el.pddFechar.addEventListener("click", () => el.dialogPdd.close());
if (el.pddImprimir) el.pddImprimir.addEventListener("click", () => {
    if (estado.pddAtual) window.open(`/api/orq/fluxos/${estado.pddAtual}/pdd?formato=html`, "_blank");
});
if (el.pddBaixar) el.pddBaixar.addEventListener("click", () => {
    if (!estado.pddAtual) return;
    const link = document.createElement("a");
    link.href = `/api/orq/fluxos/${estado.pddAtual}/pdd?formato=md`;
    link.download = `PDD-${estado.pddAtual}.md`;
    link.click();
});
if (el.auditLimite) el.auditLimite.addEventListener("change", () => {
    estado.auditoriaLimite = Number(el.auditLimite.value) || 30;
    estado.auditoriaPagina = 1;
    renderAuditoria();
});
if (el.auditFiltroAtor) el.auditFiltroAtor.addEventListener("change", aplicarFiltroAuditoria);
if (el.auditFiltroAcao) el.auditFiltroAcao.addEventListener("change", aplicarFiltroAuditoria);
if (el.auditLimpar) el.auditLimpar.addEventListener("click", () => {
    if (el.auditFiltroAtor) el.auditFiltroAtor.value = "";
    if (el.auditFiltroAcao) el.auditFiltroAcao.value = "";
    aplicarFiltroAuditoria();
});
if (el.auditAnterior) el.auditAnterior.addEventListener("click", () => {
    estado.auditoriaPagina = Math.max(1, estado.auditoriaPagina - 1);
    renderAuditoria();
});
if (el.auditProximo) el.auditProximo.addEventListener("click", () => {
    estado.auditoriaPagina += 1;
    renderAuditoria();
});
atualizarTipoTrigger();

// ---------- tema claro/escuro ----------
const btnTema = document.getElementById("btn-tema");
const temaIcone = document.getElementById("tema-icone");
const temaTexto = document.getElementById("tema-texto");

function aplicarTema(tema) {
    document.documentElement.setAttribute("data-theme", tema);
    try { localStorage.setItem("rpa-tema", tema); } catch { /* ignora */ }
    if (temaIcone) temaIcone.textContent = tema === "dark" ? "☾" : "☀";
    if (temaTexto) temaTexto.textContent = tema === "dark" ? "Modo claro" : "Modo escuro";
}

function alternarTema() {
    const atual = document.documentElement.getAttribute("data-theme");
    aplicarTema(atual === "dark" ? "light" : "dark");
}

function temaInicial() {
    let tema = "light";
    const url = new URLSearchParams(location.search).get("tema"); // ?tema=dark · uso em testes/links
    try { tema = url || localStorage.getItem("rpa-tema") || tema; } catch { tema = url || tema; }
    if (tema !== "dark" && tema !== "light") tema = "light";
    aplicarTema(tema);
}

if (btnTema) btnTema.addEventListener("click", alternarTema);
temaInicial();

// Push em tempo real (SSE): recarrega assim que algo muda. O polling abaixo
// continua como rede de segurança (mantém o painel vivo se o SSE cair).
function iniciarEventos() {
    if (!("EventSource" in window)) return;
    if (new URLSearchParams(location.search).has("sem-sse")) return; // uso em testes
    const fonte = new EventSource("/api/orq/eventos");
    let rev = null;
    fonte.onmessage = (ev) => {
        let dados;
        try { dados = JSON.parse(ev.data); } catch { return; }
        if (dados.rev && dados.rev !== rev) { rev = dados.rev; carregar(); }
    };
    fonte.onerror = () => { /* o polling cobre eventuais quedas */ };
}

carregar();
iniciarEventos();
setInterval(() => { if (!document.hidden) carregar(); }, INTERVALO_MS);
