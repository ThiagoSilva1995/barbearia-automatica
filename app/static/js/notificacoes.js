/**
 * Sistema de Notificações In-App - Barbearia do Thales
 * 
 * Funcionalidades:
 * - Polling a cada 10 segundos (com backoff em erro e pausa em aba oculta) para verificar novas notificações
 * - Badge vermelho com contador no sino 🔔
 * - Animação pulsante quando chega notificação nova
 * - Som de notificação (com opção de mutar)
 * - Dropdown com lista de notificações
 * - Redirecionamento inteligente ao clicar
 */

// Configurações
const CONFIG = {
    INTERVALO_POLLING: 10000, // 10 segundos (reduz carga no banco mantendo responsividade)
    INTERVALO_MAX_BACKOFF: 60000, // até 60s em caso de erro de rede
    MAX_NOTIFICACOES_DROPDOWN: 10,
    DURACAO_ANIMACAO: 2000, // 2 segundos
};

// Estado global
let ultimoIdNotificacao = 0;
let audioContext = null;
let somMutado = false;
let intervalId = null;
let verificandoNotificacoes = false;
let falhasConsecutivas = 0;
let pollingAtivo = false;

function lerUltimoIdSessao() {
    try {
        if (typeof sessionStorage === 'undefined') return 0;
        const salvo = Number(sessionStorage.getItem('notificacao_ultimo_id_visto') || '0');
        return Number.isSafeInteger(salvo) && salvo > 0 ? salvo : 0;
    } catch {
        return 0;
    }
}

function salvarUltimoIdSessao(id) {
    try {
        if (typeof sessionStorage === 'undefined') return;
        if (Number.isSafeInteger(id) && id > 0) {
            sessionStorage.setItem('notificacao_ultimo_id_visto', String(id));
        }
    } catch {
        // Ignora indisponibilidade do sessionStorage.
    }
}

// Inicialização
document.addEventListener('DOMContentLoaded', function() {
    console.log('🔔 Sistema de Notificações Inicializado');
    
    // Carregar preferência de som e último ID visto na sessão
    try {
        somMutado = localStorage.getItem('notificacao_som_mutado') === 'true';
    } catch {
        // A preferência padrão continua disponível se o navegador bloquear o armazenamento.
    }
    ultimoIdNotificacao = lerUltimoIdSessao();
    atualizarBotaoSom();
    
    // Inicializar Web Audio API
    try {
        audioContext = new (window.AudioContext || window.webkitAudioContext)();
    } catch (e) {
        console.warn('⚠️ Web Audio API não suportada');
    }
    
    // Iniciar polling
    iniciarPolling();
    
    // Configurar event listeners
    configurarEventListeners();
});

/**
 * Agenda próxima execução com backoff suave em caso de falhas
 */
function agendarProximoPolling() {
    if (!pollingAtivo) return;
    if (intervalId && typeof clearTimeout === 'function') {
        clearTimeout(intervalId);
        intervalId = null;
    }
    const atraso = Math.min(
        CONFIG.INTERVALO_POLLING * Math.pow(2, falhasConsecutivas),
        CONFIG.INTERVALO_MAX_BACKOFF
    );
    intervalId = setTimeout(async () => {
        if (!pollingAtivo) return;
        if (typeof document !== 'undefined' && document.visibilityState === 'hidden') {
            agendarProximoPolling();
            return;
        }
        await verificarNovasNotificacoes();
        agendarProximoPolling();
    }, atraso);
}

/**
 * Inicia o polling para verificar novas notificações
 */
function iniciarPolling() {
    pollingAtivo = true;
    verificarNovasNotificacoes().finally(() => {
        agendarProximoPolling();
    });
}

/**
 * Para o polling
 */
function pararPolling() {
    pollingAtivo = false;
    if (intervalId) {
        if (typeof clearTimeout === 'function') clearTimeout(intervalId);
        if (typeof clearInterval === 'function') clearInterval(intervalId);
        intervalId = null;
    }
}

/**
 * Verifica se há novas notificações não lidas
 */
async function solicitarAcaoNotificacao(url, options) {
    const response = await fetch(url, options);
    if (response.status === 401 || response.status === 403) {
        pararPolling();
        const err = new Error('Sessão expirada.');
        err.status = response.status;
        throw err;
    }
    let data;
    try {
        data = await response.json();
    } catch {
        throw new Error('Resposta inválida ao atualizar notificações.');
    }
    if (!response.ok || !data || data.sucesso !== true) {
        throw new Error('Não foi possível atualizar as notificações.');
    }
    return data;
}

function mostrarErroNotificacao() {
    let feedback = document.getElementById('notificacoes-feedback');
    if (!feedback) {
        const dropdown = document.getElementById('notificacoes-dropdown');
        if (!dropdown) return;
        feedback = document.createElement('p');
        feedback.id = 'notificacoes-feedback';
        dropdown.prepend(feedback);
    }
    feedback.className = 'rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800';
    feedback.setAttribute('role', 'alert');
    feedback.textContent = 'Não foi possível concluir. Atualize a página e tente novamente.';
    feedback.hidden = false;
}

function limparErroNotificacao() {
    const feedback = document.getElementById('notificacoes-feedback');
    if (feedback) {
        feedback.textContent = '';
        feedback.hidden = true;
    }
}

async function verificarNovasNotificacoes() {
    if (verificandoNotificacoes) return;
    verificandoNotificacoes = true;
    try {
        const data = await solicitarAcaoNotificacao('/notificacoes/api/notificacoes/nao-lidas');
        if (!Number.isInteger(data.count) || data.count < 0) throw new Error('Contador inválido.');
        falhasConsecutivas = 0;
        atualizarBadge(data.count);
        if (data.count > 0) await buscarNotificacoesDetalhes();
        else atualizarDropdown([]);
    } catch (error) {
        if (error && (error.status === 401 || error.status === 403)) {
            pararPolling();
        } else {
            falhasConsecutivas = Math.min(falhasConsecutivas + 1, 4);
        }
        console.error('❌ Erro ao verificar notificações:', error);
    } finally {
        verificandoNotificacoes = false;
    }
}

/**
 * Busca detalhes das notificações recentes
 */
async function buscarNotificacoesDetalhes() {
    try {
        const data = await solicitarAcaoNotificacao(`/notificacoes/api/notificacoes?limite=${CONFIG.MAX_NOTIFICACOES_DROPDOWN}&apenas_nao_lidas=true`);
        if (!Array.isArray(data.notificacoes)) throw new Error('Lista inválida.');
        const novas = data.notificacoes.filter(n => Number(n.id) > ultimoIdNotificacao);
        if (novas.length > 0) {
            ultimoIdNotificacao = Math.max(...novas.map(n => Number(n.id)));
            salvarUltimoIdSessao(ultimoIdNotificacao);
            tocarSom();
            animarSino();
        }
        atualizarDropdown(data.notificacoes);
    } catch (error) {
        console.error('❌ Erro ao buscar detalhes das notificações:', error);
    }
}

/**
 * Atualiza o badge do sino com o contador
 */
function atualizarBadge(count) {
    const badge = document.getElementById('notificacao-badge');
    if (!badge) return;
    
    if (count > 0) {
        badge.textContent = count > 99 ? '99+' : count;
        badge.style.display = 'inline-block';
        badge.classList.add('pulse');
    } else {
        badge.style.display = 'none';
        badge.classList.remove('pulse');
    }
}

/**
 * Toca o som de notificação usando Web Audio API
 */
function tocarSom() {
    if (somMutado || !audioContext) return;
    
    try {
        // Criar um som de "ding" (campainha) usando Web Audio API
        const oscillator = audioContext.createOscillator();
        const gainNode = audioContext.createGain();
        
        oscillator.connect(gainNode);
        gainNode.connect(audioContext.destination);
        
        // Configurar o som (frequência e duração)
        oscillator.frequency.value = 800; // Frequência da campainha
        oscillator.type = 'sine'; // Onda senoidal (som suave)
        
        // Envelope de volume (fade in/out)
        gainNode.gain.setValueAtTime(0, audioContext.currentTime);
        gainNode.gain.linearRampToValueAtTime(0.3, audioContext.currentTime + 0.01);
        gainNode.gain.linearRampToValueAtTime(0, audioContext.currentTime + 0.5);
        
        // Tocar o som
        oscillator.start(audioContext.currentTime);
        oscillator.stop(audioContext.currentTime + 0.5);
        
        console.log('🔊 Som de notificação tocado');
    } catch (error) {
        console.error('❌ Erro ao tocar som:', error);
    }
}

/**
 * Anima o sino (pulsar)
 */
function animarSino() {
    const sino = document.getElementById('sino-notificacao');
    if (!sino) return;
    
    sino.classList.add('shake');
    
    setTimeout(() => {
        sino.classList.remove('shake');
    }, CONFIG.DURACAO_ANIMACAO);
}

/**
 * Atualiza o dropdown com as notificações
 */
function atualizarDropdown(notificacoes) {
    const dropdown = document.getElementById('notificacoes-dropdown');
    if (!dropdown) return;
    const body = dropdown.querySelector('.dropdown-body');
    const marcarTodas = document.getElementById('notificacoes-marcar-todas');
    if (!body || !marcarTodas) return;
    dropdown.querySelector('#notificacoes-feedback')?.remove();

    const criarElemento = (tag, classe, texto) => {
        const elemento = document.createElement(tag);
        elemento.className = classe;
        if (texto !== undefined) elemento.textContent = texto;
        return elemento;
    };

    const validas = notificacoes.filter(n => Number.isSafeInteger(Number(n.id)) && Number(n.id) > 0);
    const marcarTodasComFoco = document.activeElement === marcarTodas;
    marcarTodas.hidden = validas.length === 0;

    const itens = validas.map(n => {
        const id = Number(n.id);
        const link = obterLinkSeguro(n.link);
        const item = criarElemento('button', 'notificacao-item' + (n.lida ? '' : ' nao-lida'));
        item.type = 'button';
        item.dataset.id = String(id);
        item.dataset.link = link;
        item.addEventListener('click', () => clicarNotificacao(id, link));

        const icone = criarElemento('span', 'notificacao-icone', n.icone ?? '');
        icone.setAttribute('aria-hidden', 'true');
        icone.style.backgroundColor = getCorHex(n.cor);
        const conteudo = criarElemento('span', 'notificacao-conteudo');
        conteudo.append(
            criarElemento('span', 'notificacao-titulo', n.titulo ?? ''),
            criarElemento('span', 'notificacao-tempo', calcularTempoRelativo(n.criada_em))
        );
        item.append(icone, conteudo);
        return item;
    });
    const novosItens = itens.length
        ? itens
        : [criarElemento('p', 'text-muted text-center py-3', 'Nenhuma notificação')];
    if (novosItens.length === body.children.length
        && novosItens.every((item, indice) => item.isEqualNode(body.children[indice]))) return;

    const itemComFoco = document.activeElement?.closest('.notificacao-item');
    body.replaceChildren(...novosItens);
    if (itemComFoco || (marcarTodasComFoco && marcarTodas.hidden)) {
        const mesmoAviso = itens.find(item => item.dataset.id === itemComFoco?.dataset.id);
        (mesmoAviso || document.getElementById('sino-notificacao'))?.focus({ preventScroll: true });
    }
}


/**
 * Calcula tempo relativo (ex: "há 5 minutos")
 */
function calcularTempoRelativo(dataISO) {
    if (!dataISO) return '';
    const data = new Date(dataISO);
    if (Number.isNaN(data.getTime())) return '';
    const agora = new Date();
    const diffSegundos = Math.max(0, Math.floor((agora - data) / 1000));

    if (diffSegundos < 60) return 'agora mesmo';
    if (diffSegundos < 3600) return `há ${Math.floor(diffSegundos / 60)} min`;
    if (diffSegundos < 86400) return `há ${Math.floor(diffSegundos / 3600)}h`;
    return `há ${Math.floor(diffSegundos / 86400)} dias`;
}

/**
 * Converte cor nome para hex
 */
function getCorHex(cor) {
    const cores = {
        'red': '#dc3545',
        'green': '#28a745',
        'blue': '#007bff',
        'orange': '#fd7e14',
        'purple': '#6f42c1',
        'gray': '#6c757d'
    };
    return cores[cor] || cores['gray'];
}

/**
 * Clique em uma notificação
 */
function obterLinkSeguro(link) {
    if (typeof link !== 'string' || !link || link === '#') return '#';
    try {
        const destino = new URL(link, window.location.origin);
        if (!['http:', 'https:'].includes(destino.protocol) ||
            destino.origin !== window.location.origin ||
            destino.pathname.startsWith('//')) return '#';
        return destino.pathname + destino.search + destino.hash;
    } catch {
        return '#';
    }
}


async function clicarNotificacao(id, link) {
    id = Number(id);
    if (!Number.isSafeInteger(id) || id <= 0) return false;
    const linkSeguro = obterLinkSeguro(link);
    try {
        await solicitarAcaoNotificacao(`/notificacoes/api/notificacoes/${id}/ler`, { method: 'POST' });
        limparErroNotificacao();
        document.dispatchEvent(new CustomEvent('notificacoes-lidas', { detail: { id } }));
        if (linkSeguro !== '#') window.location.href = linkSeguro;
        return true;
    } catch (error) {
        console.error('❌ Erro ao clicar na notificação:', error);
        mostrarErroNotificacao();
        return false;
    }
}

/**
 * Marca todas as notificações como lidas
 */
async function marcarTodasComoLidas() {
    try {
        await solicitarAcaoNotificacao('/notificacoes/api/notificacoes/ler-todas', { method: 'POST' });
        atualizarBadge(0);
        const dropdown = document.getElementById('notificacoes-dropdown');
        if (dropdown) dropdown.querySelectorAll('.notificacao-item').forEach(item => item.classList.remove('nao-lida'));
        limparErroNotificacao();
        document.dispatchEvent(new CustomEvent('notificacoes-lidas', { detail: { todas: true } }));
        return true;
    } catch (error) {
        console.error('❌ Erro ao marcar todas como lidas:', error);
        mostrarErroNotificacao();
        return false;
    }
}

/**
 * Alterna o som entre mutado/não mutado
 */
function toggleSom() {
    somMutado = !somMutado;
    try {
        localStorage.setItem('notificacao_som_mutado', String(somMutado));
    } catch {
        // Ainda é possível ligar ou desligar o som nesta página.
    }
    atualizarBotaoSom();
    liberarSom();
    
    console.log(somMutado ? '🔇 Som mutado' : '🔊 Som ativado');
}

/**
 * Atualiza o ícone do botão de som
 */
function atualizarBotaoSom() {
    const botao = document.getElementById('btn-toggle-som');
    if (!botao) return;

    botao.querySelector('.som-icone').textContent = somMutado ? '🔇' : '🔊';
    botao.querySelector('.som-estado').textContent = somMutado ? 'Som desligado' : 'Som ligado';
    botao.setAttribute('aria-pressed', String(!somMutado));
    botao.title = somMutado ? 'Ligar som' : 'Desligar som';
}

function liberarSom() {
    if (!somMutado && audioContext?.state === 'suspended') {
        audioContext.resume().catch(error => console.warn('Não foi possível ativar o áudio de notificações.', error));
    }
}

/**
 * Configura event listeners
 */
function configurarEventListeners() {
    document.getElementById('btn-toggle-som')?.addEventListener('click', toggleSom);
    document.getElementById('notificacoes-marcar-todas')?.addEventListener('click', marcarTodasComoLidas);

    const sino = document.getElementById('sino-notificacao');
    const dropdown = document.getElementById('notificacoes-dropdown');
    if (!sino || !dropdown) return;

    const estaDentro = alvo => sino.contains(alvo) || dropdown.contains(alvo);
    const mostrarDropdown = aberto => {
        dropdown.style.display = aberto ? 'block' : 'none';
        sino.setAttribute('aria-expanded', String(aberto));
    };

    sino.addEventListener('click', () => {
        liberarSom();
        mostrarDropdown(dropdown.style.display === 'none');
    });

    document.addEventListener('click', evento => {
        if (!estaDentro(evento.target)) mostrarDropdown(false);
    });

    document.addEventListener('visibilitychange', () => {
        if (pollingAtivo && document.visibilityState === 'visible') {
            verificarNovasNotificacoes();
        }
    });

    document.addEventListener('keydown', evento => {
        if (evento.key !== 'Escape' || dropdown.style.display === 'none' || !estaDentro(evento.target)) return;
        evento.preventDefault();
        mostrarDropdown(false);
        sino.focus();
    });
}
