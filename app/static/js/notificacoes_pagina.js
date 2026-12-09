function linhasNotificacoesPagina() {
    return Array.from(document.querySelectorAll('#lista-notificacoes [data-notificacao-id]'));
}

function filtrarNotificacoesPagina() {
    const filtro = document.getElementById('filtro-notificacoes').value;
    let visiveis = 0;
    linhasNotificacoesPagina().forEach(linha => {
        const lida = linha.dataset.lida === 'true';
        linha.hidden = (filtro === 'lidas' && !lida) || (filtro === 'nao-lidas' && lida);
        if (!linha.hidden) visiveis++;
        linha.querySelector('[data-notificacao-estado]').textContent = lida ? 'Lida' : 'Não lida';
        const botao = linha.querySelector('[data-notificacao-acao="ler"]');
        if (botao) botao.hidden = lida;
    });
    document.getElementById('notificacoes-contagem').textContent = `${visiveis} ${visiveis === 1 ? 'aviso' : 'avisos'}`;
    document.getElementById('notificacoes-vazio').hidden = visiveis > 0;
}

function mensagemNotificacoesPagina(texto) {
    const feedback = document.getElementById('notificacoes-feedback');
    feedback.className = 'rounded-lg border border-green-200 bg-green-50 p-3 text-sm text-green-800';
    feedback.setAttribute('role', 'status');
    feedback.textContent = texto;
    feedback.hidden = false;
}

function atualizarHistoricoNotificacoes(estado, endereco = window.location.href) {
    try {
        window.history.replaceState(estado, '', endereco);
    } catch {
        // A listagem e o recarregamento continuam disponíveis sem acesso ao histórico.
    }
}

function recarregarNotificacoesPagina(mensagem) {
    const filtro = document.getElementById('filtro-notificacoes').value;
    atualizarHistoricoNotificacoes({
        ...window.history.state,
        notificacoesAposAlteracao: { filtro, mensagem }
    });
    window.location.reload();
}

async function executarAcaoNotificacaoPagina(botao) {
    const linha = botao.closest('[data-notificacao-id]');
    if (!linha || botao.disabled) return false;
    const id = Number(linha.dataset.notificacaoId);
    const acao = botao.dataset.notificacaoAcao;
    if (!Number.isSafeInteger(id) || id <= 0 || !['abrir', 'ler', 'excluir'].includes(acao)) return false;
    if (acao === 'excluir' && !window.confirm('Excluir esta notificação para toda a equipe?')) return false;
    botao.disabled = true;
    try {
        if (acao === 'excluir') {
            await solicitarAcaoNotificacao(`/notificacoes/api/notificacoes/${id}`, { method: 'DELETE' });
            recarregarNotificacoesPagina('Notificação excluída.');
            return true;
        }
        const sucesso = await clicarNotificacao(id, acao === 'abrir' ? linha.dataset.notificacaoLink : '#');
        if (!sucesso) return false;
        linha.dataset.lida = 'true';
        if (acao === 'abrir') return true;
        mensagemNotificacoesPagina('Notificação marcada como lida.');
        filtrarNotificacoesPagina();
        await verificarNovasNotificacoes();
        return true;
    } catch (error) {
        console.error('Erro ao atualizar notificação:', error);
        mostrarErroNotificacao();
        return false;
    } finally {
        botao.disabled = false;
    }
}

async function limparNotificacoesPagina() {
    const botao = document.getElementById('notificacoes-limpar-antigas');
    const dias = Number(document.getElementById('notificacoes-dias').value);
    if (!Number.isInteger(dias) || dias < 1 || dias > 3650) {
        mostrarErroNotificacao();
        return false;
    }
    if (botao.disabled || !window.confirm(`Excluir os avisos com mais de ${dias} dias para toda a equipe?`)) return false;
    botao.disabled = true;
    try {
        await solicitarAcaoNotificacao(`/notificacoes/api/notificacoes/limpar-antigas?dias=${dias}`, { method: 'POST' });
        recarregarNotificacoesPagina('Limpeza de avisos concluída.');
        return true;
    } catch (error) {
        console.error('Erro ao limpar notificações:', error);
        mostrarErroNotificacao();
        return false;
    } finally {
        botao.disabled = false;
    }
}

function restaurarPaginaNotificacoes(pagina, filtro) {
    const { notificacoesAposAlteracao, ...estado } = window.history.state || {};
    const parametros = new URLSearchParams(window.location.search);
    const ajustarPagina = pagina && parametros.has('pagina') && parametros.get('pagina') !== pagina;
    if (ajustarPagina) parametros.set('pagina', pagina);
    if (notificacoesAposAlteracao || ajustarPagina) {
        const endereco = ajustarPagina ? `?${parametros}${window.location.hash}` : window.location.href;
        atualizarHistoricoNotificacoes(estado, endereco);
    }
    if (notificacoesAposAlteracao) {
        filtro.value = notificacoesAposAlteracao.filtro;
        mensagemNotificacoesPagina(notificacoesAposAlteracao.mensagem);
    }
}

function iniciarPaginaNotificacoes() {
    const lista = document.getElementById('lista-notificacoes');
    if (!lista) return;
    const filtro = document.getElementById('filtro-notificacoes');
    restaurarPaginaNotificacoes(lista.dataset.pagina, filtro);
    linhasNotificacoesPagina().forEach(linha => {
        const abrir = linha.querySelector('[data-notificacao-acao="abrir"]');
        if (abrir && obterLinkSeguro(linha.dataset.notificacaoLink) === '#') abrir.hidden = true;
    });
    filtrarNotificacoesPagina();
    filtro.addEventListener('change', filtrarNotificacoesPagina);
    lista.addEventListener('click', event => {
        const botao = event.target.closest('[data-notificacao-acao]');
        if (botao) executarAcaoNotificacaoPagina(botao);
    });
    document.addEventListener('notificacoes-lidas', event => {
        linhasNotificacoesPagina().forEach(linha => {
            if (event.detail.todas || Number(linha.dataset.notificacaoId) === event.detail.id) linha.dataset.lida = 'true';
        });
        filtrarNotificacoesPagina();
    });
    const todas = document.getElementById('notificacoes-ler-todas');
    todas.addEventListener('click', async () => {
        todas.disabled = true;
        try {
            if (await marcarTodasComoLidas()) mensagemNotificacoesPagina('Todas as notificações foram marcadas como lidas.');
        } finally {
            todas.disabled = false;
        }
    });
    document.getElementById('notificacoes-limpar-antigas').addEventListener('click', limparNotificacoesPagina);
}

document.addEventListener('DOMContentLoaded', iniciarPaginaNotificacoes);
