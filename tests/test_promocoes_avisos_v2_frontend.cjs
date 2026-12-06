const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '..');
const HORARIOS_JS = fs.readFileSync(path.join(ROOT, 'app', 'static', 'js', 'promocoes_horarios_avisos.js'), 'utf8');
const STATUS_JS = fs.readFileSync(path.join(ROOT, 'app', 'static', 'js', 'promocoes_avisos_status.js'), 'utf8');

function criarElemento(tag, opts = {}) {
    return {
        tagName: tag.toUpperCase(),
        dataset: { ...(opts.dataset || {}) },
        dateTime: opts.dateTime || '',
        textContent: opts.textContent || '',
        hidden: Boolean(opts.hidden),
        children: [],
        replaceChildren(...nos) {
            this.children = nos;
            this.textContent = nos.map(n => (typeof n === 'string' ? n : n.textContent || '')).join('');
        },
    };
}

test('promocoes_horarios_avisos.js converte UTC para America/Sao_Paulo e ignora instantes invalidos', () => {
    const segunda08h = criarElemento('time', {
        dateTime: '2030-01-07T11:00:00+00:00',
        dataset: { avisoFuso: 'America/Sao_Paulo' },
        textContent: '07/01/2030 às 11:00 UTC',
    });
    const relampago1559 = criarElemento('time', {
        dateTime: '2030-01-08T18:59:00+00:00',
        dataset: { avisoFuso: 'America/Sao_Paulo' },
        textContent: '08/01/2030 às 18:59 UTC',
    });
    const semFuso = criarElemento('time', {
        dateTime: '2030-01-07T11:00:00',
        dataset: { avisoFuso: 'America/Sao_Paulo' },
        textContent: 'inalterado-sem-fuso',
    });
    const fusoInvalido = criarElemento('time', {
        dateTime: '2030-01-07T11:00:00Z',
        dataset: { avisoFuso: 'Fuso/Inexistente' },
        textContent: 'inalterado-fuso-invalido',
    });

    const elementos = [segunda08h, relampago1559, semFuso, fusoInvalido];
    const ctx = {
        Intl,
        Date,
        Number,
        RangeError,
        document: {
            querySelectorAll(sel) {
                assert.equal(sel, 'time[data-aviso-fuso]');
                return elementos;
            },
        },
    };
    vm.runInNewContext(HORARIOS_JS, ctx);

    assert.match(segunda08h.textContent, /07\/01\/2030.*08:00/);
    assert.match(relampago1559.textContent, /08\/01\/2030.*15:59/);
    assert.equal(semFuso.textContent, 'inalterado-sem-fuso');
    assert.equal(fusoInvalido.textContent, 'inalterado-fuso-invalido');
});

async function rodarPollingStatus(respostas, campanhaId = '11111111-2222-3333-4444-555555555555') {
    const andamento = criarElemento('p', { textContent: 'Em fila' });
    const erro = criarElemento('p', { hidden: true });
    const proximo = criarElemento('dd', { textContent: '07/01/2030 às 11:00 UTC' });
    const camposQuant = ['planejados', 'pendentes', 'reservados', 'enviando', 'aceitos_api', 'rejeitados', 'incertos', 'cancelados']
        .map(k => criarElemento('dd', { dataset: { alertaQuantidade: k }, textContent: '0' }));
    const painel = {
        dataset: {
            alertaCampanha: campanhaId,
            alertaStatusUrl: `/admin/promocoes/avisos/${campanhaId}/status`,
            alertaEstadoProgramacao: 'em_fila',
        },
        querySelector(sel) {
            if (sel === '[data-alerta-andamento]') return andamento;
            if (sel === '[data-alerta-status-erro]') return erro;
            if (sel === '[data-alerta-proximo-aviso]') return proximo;
            return null;
        },
        querySelectorAll(sel) {
            if (sel === '[data-alerta-quantidade]') return camposQuant;
            return [];
        },
    };

    const filaTimers = [];
    let fetchChamadas = 0;
    let observerCb;

    const ctx = {
        Map,
        Array,
        String,
        Number,
        Date,
        Intl,
        RangeError,
        Error,
        AbortController,
        setTimeout(fn) {
            const id = filaTimers.length + 1;
            filaTimers.push({ id, fn, ativo: true });
            return id;
        },
        clearTimeout(id) {
            const item = filaTimers.find(t => t.id === id);
            if (item) item.ativo = false;
        },
        IntersectionObserver: class {
            constructor(cb) { observerCb = cb; }
            observe() {}
        },
        window: { addEventListener() {} },
        document: {
            visibilityState: 'visible',
            addEventListener() {},
            createElement(tag) { return criarElemento(tag); },
            querySelector(sel) {
                return sel === '[data-alerta-status-url]' ? painel : null;
            },
        },
        async fetch(url, opts) {
            assert.equal(url, `/admin/promocoes/avisos/${campanhaId}/status`);
            assert.equal(opts.cache, 'no-store');
            assert.equal(opts.headers.Accept, 'application/json');
            const item = respostas[fetchChamadas++];
            return {
                ok: item.ok !== false,
                async json() { return item.body; },
            };
        },
    };

    vm.runInNewContext(STATUS_JS, ctx);
    observerCb([{ isIntersecting: true }]);

    while (true) {
        const proximoTimer = filaTimers.find(t => t.ativo);
        if (!proximoTimer) break;
        proximoTimer.ativo = false;
        await proximoTimer.fn();
    }

    return {
        painel,
        andamento,
        erro,
        proximo,
        quantidades: Object.fromEntries(camposQuant.map(c => [c.dataset.alertaQuantidade, c.textContent])),
        fetchChamadas,
    };
}

const Q_ZERO = { planejados: 0, pendentes: 0, reservados: 0, enviando: 0, aceitos_api: 0, rejeitados: 0, incertos: 0, cancelados: 0 };

test('promocoes_avisos_status.js V2 diferencia agendado_para_depois, pausada, sem_aviso e concluida', async () => {
    const cid = '11111111-2222-3333-4444-555555555555';

    // 1. Concluída na segunda -> próximo aviso atualizado com segurança via <time>
    const resConcluida = await rodarPollingStatus([{
        body: {
            campanha_id: cid,
            politica_versao: 2,
            estado: 'concluida',
            estado_programacao: 'concluida',
            estado_agenda: 'ativa',
            proximo_aviso_em: '2030-01-14T11:00:00+00:00',
            avisos_agenda: { fuso: 'America/Sao_Paulo' },
            quantidades: { ...Q_ZERO, planejados: 1, aceitos_api: 1 },
        },
    }], cid);
    assert.equal(resConcluida.andamento.textContent, 'Concluída');
    assert.equal(resConcluida.quantidades.aceitos_api, '1');
    assert.equal(resConcluida.painel.dataset.alertaEstadoProgramacao, 'concluida');
    assert.equal(resConcluida.proximo.children.length, 1);
    assert.equal(resConcluida.proximo.children[0].tagName, 'TIME');
    assert.match(resConcluida.proximo.textContent, /14\/01\/2030.*08:00/);
    assert.equal(resConcluida.erro.hidden, true);

    // 2. Agendado para depois != Ativado sem aviso
    const resAgendado = await rodarPollingStatus([{
        body: {
            campanha_id: cid,
            politica_versao: 2,
            estado: 'sem_aviso',
            estado_programacao: 'agendado_para_depois',
            estado_agenda: 'ativa',
            proximo_aviso_em: '2030-01-07T11:00:00+00:00',
            avisos_agenda: { fuso: 'America/Sao_Paulo' },
            quantidades: Q_ZERO,
        },
    }], cid);
    assert.equal(resAgendado.andamento.textContent, 'Aviso agendado para depois');
    assert.equal(resAgendado.painel.dataset.alertaEstadoProgramacao, 'agendado_para_depois');
    assert.match(resAgendado.proximo.textContent, /07\/01\/2030.*08:00/);

    // 3. Ativado sem aviso (desativada)
    const resDesativada = await rodarPollingStatus([{
        body: {
            campanha_id: cid,
            politica_versao: 2,
            estado: 'sem_aviso',
            estado_programacao: 'desativada',
            estado_agenda: 'desativada',
            proximo_aviso_em: null,
            avisos_agenda: { fuso: 'America/Sao_Paulo' },
            quantidades: Q_ZERO,
        },
    }], cid);
    assert.equal(resDesativada.andamento.textContent, 'Ativado sem aviso');
    assert.equal(resDesativada.proximo.textContent, 'Avisos desativados.');

    // 4. Pausada (mesmo com cancelados no histórico)
    const resPausada = await rodarPollingStatus([{
        body: {
            campanha_id: cid,
            politica_versao: 2,
            estado: 'concluida_com_ocorrencias',
            estado_programacao: 'pausada',
            estado_agenda: 'pausada',
            proximo_aviso_em: null,
            avisos_agenda: { fuso: 'America/Sao_Paulo' },
            quantidades: { ...Q_ZERO, planejados: 1, cancelados: 1 },
        },
    }], cid);
    assert.equal(resPausada.andamento.textContent, 'Programação pausada');
    assert.equal(resPausada.proximo.textContent, 'Programação pausada.');
    assert.equal(resPausada.quantidades.cancelados, '1');
});

test('promocoes_avisos_status.js preserva V1 e rejeita respostas invalidas', async () => {
    const cid = '11111111-2222-3333-4444-555555555555';

    const resV1 = await rodarPollingStatus([{
        body: {
            campanha_id: cid,
            estado: 'sem_aviso',
            quantidades: Q_ZERO,
        },
    }], cid);
    assert.equal(resV1.andamento.textContent, 'Sem aviso');
    assert.equal(resV1.erro.hidden, true);

    const resInvalido = await rodarPollingStatus([{
        body: {
            campanha_id: cid,
            politica_versao: 2,
            estado: 'concluida',
            quantidades: { ...Q_ZERO, aceitos_api: -1 },
        },
    }], cid);
    assert.equal(resInvalido.erro.hidden, false);
});
