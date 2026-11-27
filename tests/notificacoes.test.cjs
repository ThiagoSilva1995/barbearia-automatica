const assert = require('node:assert/strict');
const { test } = require('node:test');
const { isDeepStrictEqual } = require('node:util');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

// Modelo mínimo de DOM, sem navegador ou rede. Qualquer parser HTML é proibido.
// Isso verifica que os dados da API nunca são encaminhados a um sink de HTML.
class Element {
    constructor(tagName) {
        this.tagName = tagName;
        this.children = [];
        this.className = '';
        this.dataset = {};
        this.style = {};
        this.listeners = {};
        this._text = '';
        this.classList = {
            remove: name => { this.className = this.className.split(' ').filter(c => c !== name).join(' '); },
            add: name => { if (!this.className.split(' ').includes(name)) this.className += ' ' + name; },
            toggle: (name, force) => { if (force) this.classList.add(name); else this.classList.remove(name); },
        };
    }
    set innerHTML(value) { throw new Error('Conteúdo encaminhado ao parser HTML'); }
    set textContent(value) { this._text = String(value); this.children = []; }
    get textContent() { return this._text + this.children.map(child => child.textContent).join(''); }
    append(...nodes) { nodes.forEach(node => { node.parent = this; this.children.push(node); }); }
    prepend(node) { node.parent = this; this.children.unshift(node); }
    setAttribute(name, value) { this[name] = String(value); }
    contains(node) { return this === node || this.children.some(child => child.contains(node)); }
    focus() { this.ownerDocument.activeElement = this; }
    isEqualNode(other) {
        return this.tagName === other?.tagName
            && this.className === other.className
            && this.type === other.type
            && this._text === other._text
            && isDeepStrictEqual(this.dataset, other.dataset)
            && isDeepStrictEqual(this.style, other.style)
            && this.children.length === other.children.length
            && this.children.every((child, index) => child.isEqualNode(other.children[index]));
    }
    remove() { if (this.parent) this.parent.children = this.parent.children.filter(node => node !== this); }
    setCustomValidity(message) { this.validationMessage = message; }
    matches(selector) {
        if (selector.startsWith('.')) return this.className.split(' ').includes(selector.slice(1));
        if (selector.startsWith('#')) return this.id === selector.slice(1);
        const match = selector.match(/^\[data-([a-z-]+)(?:="([^"]*)")?\]$/);
        if (!match) return false;
        const key = match[1].replace(/-([a-z])/g, (_, letter) => letter.toUpperCase());
        return key in this.dataset && (match[2] === undefined || this.dataset[key] === match[2]);
    }
    closest(selector) { return this.matches(selector) ? this : this.parent?.closest(selector); }
    querySelector(selector) { return this.querySelectorAll(selector)[0] || null; }
    appendChild(node) { this.children.push(node); return node; }
    replaceChildren(...nodes) { this.textContent = ''; this.append(...nodes); }
    addEventListener(event, callback) { this.listeners[event] = callback; }
    querySelectorAll(selector) {
        const result = [];
        for (const child of this.children) {
            if (child.matches(selector)) result.push(child);
            result.push(...child.querySelectorAll(selector));
        }
        return result;
    }
}

function setup(prefSom) {
    const dropdown = new Element('div');
    dropdown.style.display = 'none';
    const sino = new Element('button');
    sino.setAttribute('aria-expanded', 'false');
    const header = new Element('div');
    const botaoSom = new Element('button');
    const iconeSom = new Element('span');
    iconeSom.className = 'som-icone';
    const estadoSom = new Element('span');
    estadoSom.className = 'som-estado';
    botaoSom.append(iconeSom, estadoSom);
    const marcarTodas = new Element('button');
    header.append(botaoSom, marcarTodas);
    const body = new Element('div');
    body.className = 'dropdown-body';
    const footer = new Element('div');
    const verTodas = new Element('a');
    verTodas.href = '/notificacoes';
    footer.append(verTodas);
    dropdown.append(header, body, footer);
    const calls = [];
    const badge = new Element('span');
    badge.textContent = '2';
    badge.style.display = 'inline-block';
    const listeners = {};
    const storage = new Map([['notificacao_som_mutado', prefSom]]);
    const audio = { retomadas: 0 };
    const elementos = {
        'sino-notificacao': sino,
        'notificacoes-dropdown': dropdown,
        'notificacao-badge': badge,
        'btn-toggle-som': botaoSom,
        'notificacoes-marcar-todas': marcarTodas,
    };
    const context = {
        URL, console, Date,
        setInterval: () => 1,
        setTimeout: () => 1,
        localStorage: {
            getItem: chave => storage.get(chave),
            setItem: (chave, valor) => storage.set(chave, valor),
        },
        CustomEvent: class { constructor(type, options) { this.type = type; this.detail = options.detail; } },
        document: {
            activeElement: null,
            addEventListener(type, handler) { (listeners[type] ||= []).push(handler); },
            dispatchEvent(event) { (listeners[event.type] || []).forEach(handler => handler(event)); },
            createElement(tag) {
                const elemento = new Element(tag);
                elemento.ownerDocument = this;
                return elemento;
            },
            getElementById: id => elementos[id] || dropdown.querySelector(`#${id}`),
        },
        window: {
            confirm: () => true,
            location: { origin: 'http://localhost:8000', href: '/inicio', reload() { context.recarregou = true; } },
            AudioContext: class {
                state = 'suspended';
                async resume() {
                    this.state = 'running';
                    audio.retomadas++;
                }
            },
        },
        fetch: async (url, options) => {
            calls.push({ url, options });
            return context.resposta || { ok: true, json: async () => ({ sucesso: true, count: 0, notificacoes: [] }) };
        },
    };
    sino.ownerDocument = context.document;
    marcarTodas.ownerDocument = context.document;
    vm.createContext(context);
    const source = fs.readFileSync(path.join(__dirname, '../app/static/js/notificacoes.js'), 'utf8');
    vm.runInContext(source, context);
    const notice = {
        id: 12, lida: false, cor: 'green', icone: '✅',
        titulo: 'Novo agendamento: Cliente Fictício',
        criada_em: new Date().toISOString(),
        link: '/agendamentos?data=2030-01-02&destaque=12',
    };
    return { context, sino, dropdown, calls, notice, badge, botaoSom, marcarTodas, storage, listeners, audio };
}

test('títulos e ícones com HTML são exibidos literalmente', () => {
    const { context, dropdown, notice } = setup();
    notice.titulo = '<img src=x onerror="alert(1)"> Cliente & amigos';
    notice.icone = '<svg onload="alert(2)">';
    context.atualizarDropdown([notice]);
    assert.equal(dropdown.querySelectorAll('.notificacao-titulo')[0].textContent, notice.titulo);
    assert.equal(dropdown.querySelectorAll('.notificacao-icone')[0].textContent, notice.icone);
    assert.equal(dropdown.querySelectorAll('.notificacao-item').length, 1);
});

test('clique preserva leitura, ID, link interno e não usa handler inline', async () => {
    const { context, dropdown, calls, notice } = setup();
    notice.link = "/agendamentos?cliente=O'Brien&destaque=12";
    context.atualizarDropdown([notice]);
    const item = dropdown.querySelectorAll('.notificacao-item')[0];
    assert.equal(item.dataset.id, '12');
    assert.equal(new URL(item.dataset.link, context.window.location.origin).searchParams.get("cliente"), "O'Brien");
    assert.equal(item.onclick, undefined);
    await item.listeners.click();
    assert.equal(calls[0].url, '/notificacoes/api/notificacoes/12/ler');
    assert.equal(calls[0].options.method, 'POST');
    assert.equal(context.window.location.href, item.dataset.link);
});

test('links externos, javascript e URLs de outra origem não redirecionam', async () => {
    for (const link of ['javascript:alert(1)', 'data:text/html,teste',
                        'https://externo.invalid/', '//externo.invalid/', 'http://localhost:8000//externo.invalid/',
                        '/\\externo.invalid/']) {
        const { context, calls } = setup();
        await context.clicarNotificacao(12, link);
        assert.equal(context.window.location.href, '/inicio', link);
        assert.equal(calls[0].url, '/notificacoes/api/notificacoes/12/ler');
    }
});

test('link absoluto da mesma origem continua navegável', async () => {
    const { context } = setup();
    await context.clicarNotificacao(12, 'http://localhost:8000/agendamentos?destaque=12');
    assert.equal(context.window.location.href, '/agendamentos?destaque=12');
});

test('ID inválido não gera requisição ou item clicável', async () => {
    const { context, dropdown, calls, notice } = setup();
    notice.id = "12);alert(1)";
    context.atualizarDropdown([notice]);
    assert.equal(dropdown.querySelectorAll('.notificacao-item').length, 0);
    await context.clicarNotificacao(notice.id, '/agendamentos');
    assert.equal(calls.length, 0);
    assert.equal(context.window.location.href, '/inicio');
});

test('estado vazio continua mostrando a mensagem existente', () => {
    const { context, dropdown } = setup();
    context.atualizarDropdown([]);
    assert.match(dropdown.textContent, /Nenhuma notificação/);
    assert.equal(dropdown.querySelectorAll('.notificacao-item').length, 0);
});

test('marcar todas como lidas e link da lista continuam funcionando', async () => {
    const { context, dropdown, calls, notice, marcarTodas } = setup();
    context.configurarEventListeners();
    context.atualizarDropdown([notice]);
    assert.equal(marcarTodas.hidden, false);
    await marcarTodas.listeners.click();
    assert.equal(calls[0].url, '/notificacoes/api/notificacoes/ler-todas');
    assert.equal(calls[0].options.method, 'POST');
    assert.equal(dropdown.querySelectorAll('.nao-lida').length, 0);
    const footerLink = dropdown.children[2].children[0];
    assert.equal(footerLink.href, '/notificacoes');
});

test('botão de som preserva preferência, estado e elemento quando a lista muda', () => {
    const { context, dropdown, notice, botaoSom, marcarTodas, storage, listeners, audio } = setup('true');
    listeners.DOMContentLoaded[0]();
    assert.equal(botaoSom.textContent, '🔇Som desligado');
    assert.equal(botaoSom['aria-pressed'], 'false');

    context.atualizarDropdown([notice]);
    assert.ok(dropdown.children[0].children.includes(botaoSom));
    botaoSom.listeners.click();
    assert.equal(botaoSom.textContent, '🔊Som ligado');
    assert.equal(botaoSom['aria-pressed'], 'true');
    assert.equal(storage.get('notificacao_som_mutado'), 'false');
    assert.equal(audio.retomadas, 1);

    context.atualizarDropdown([]);
    assert.ok(dropdown.children[0].children.includes(botaoSom));
    assert.equal(marcarTodas.hidden, true);
    botaoSom.listeners.click();
    assert.equal(botaoSom.textContent, '🔇Som desligado');
    assert.equal(storage.get('notificacao_som_mutado'), 'true');
    assert.equal(audio.retomadas, 1);
});

test('abrir o sino retoma o áudio quando a preferência de som está ligada', () => {
    const { sino, dropdown, listeners, audio } = setup('false');
    listeners.DOMContentLoaded[0]();

    sino.listeners.click({ stopPropagation() {} });
    assert.equal(dropdown.style.display, 'block');
    assert.equal(audio.retomadas, 1);
});

test('avisos usam botões nativos e Esc fecha a lista com foco no sino', () => {
    const { context, sino, dropdown, listeners, notice } = setup();
    listeners.DOMContentLoaded[0]();
    context.atualizarDropdown([notice]);
    const aviso = dropdown.querySelector('.notificacao-item');
    assert.equal(aviso.tagName, 'button');
    assert.equal(aviso.type, 'button');

    sino.listeners.click();
    assert.equal(sino['aria-expanded'], 'true');
    aviso.focus();
    let fechouComEscape = false;
    context.document.dispatchEvent({
        type: 'keydown', key: 'Escape', target: aviso,
        preventDefault() { fechouComEscape = true; }
    });
    assert.equal(fechouComEscape, true);
    assert.equal(dropdown.style.display, 'none');
    assert.equal(sino['aria-expanded'], 'false');
    assert.equal(context.document.activeElement, sino);
});

test('atualização mantém foco no mesmo aviso e volta ao sino quando ele sai da lista', () => {
    const { context, sino, dropdown, notice } = setup();
    context.atualizarDropdown([notice]);
    const aviso = dropdown.querySelector('.notificacao-item');
    aviso.focus();
    context.atualizarDropdown([notice]);
    assert.equal(dropdown.querySelector('.notificacao-item'), aviso);
    assert.equal(context.document.activeElement, aviso);

    context.atualizarDropdown([{ ...notice, id: 99, titulo: 'Outro aviso' }, notice]);
    const avisoAtualizado = dropdown.querySelector('[data-id="12"]');
    assert.notEqual(avisoAtualizado, aviso);
    assert.equal(context.document.activeElement, avisoAtualizado);
    context.atualizarDropdown([]);
    assert.equal(context.document.activeElement, sino);
});

test('se a lista ficar vazia, o foco em marcar todas volta ao sino', () => {
    const { context, sino, notice, marcarTodas } = setup();
    context.atualizarDropdown([notice]);
    marcarTodas.focus();
    context.atualizarDropdown([]);
    assert.equal(marcarTodas.hidden, true);
    assert.equal(context.document.activeElement, sino);
});


test('falha HTTP ou sucesso falso não redireciona nem marca o aviso', async () => {
    for (const response of [{ ok: false, json: async () => ({ sucesso: false }) },
                            { ok: true, json: async () => ({ sucesso: false }) }]) {
        const { context, dropdown, notice } = setup();
        context.atualizarDropdown([notice]);
        context.resposta = response;
        assert.equal(await context.clicarNotificacao(12, '/agendamentos'), false);
        assert.equal(context.window.location.href, '/inicio');
        assert.equal(dropdown.querySelectorAll('.nao-lida').length, 1);
        assert.match(dropdown.textContent, /Não foi possível/);
    }
});

test('marcar todas com erro ou JSON inválido conserva badge e leitura', async () => {
    for (const response of [{ ok: false, json: async () => ({ sucesso: false }) },
                            { ok: true, json: async () => { throw new Error('JSON inválido fictício'); } }]) {
        const { context, dropdown, notice, badge } = setup();
        context.atualizarDropdown([notice]);
        context.resposta = response;
        assert.equal(await context.marcarTodasComoLidas(), false);
        assert.equal(badge.textContent, '2');
        assert.equal(badge.style.display, 'inline-block');
        assert.equal(dropdown.querySelectorAll('.nao-lida').length, 1);
    }
});

test('polling com falha conserva o contador anterior', async () => {
    const { context, badge } = setup();
    context.resposta = { ok: true, json: async () => ({ sucesso: false, count: 0 }) };
    await context.verificarNovasNotificacoes();
    assert.equal(badge.textContent, '2');
    assert.equal(badge.style.display, 'inline-block');
});

test('lista é atualizada mesmo sem ID novo e mantém acesso quando vazia', async () => {
    const { context, dropdown, notice } = setup();
    context.resposta = { ok: true, json: async () => ({ sucesso: true, notificacoes: [notice] }) };
    await context.buscarNotificacoesDetalhes();
    context.resposta = { ok: true, json: async () => ({ sucesso: true, notificacoes: [] }) };
    await context.buscarNotificacoesDetalhes();
    assert.equal(dropdown.querySelectorAll('.notificacao-item').length, 0);
    assert.equal(dropdown.children[2].children[0].href, '/notificacoes');
});

function setupPagina({ pagina, busca = '', estado = null } = {}) {
    const result = setup();
    const { context } = result;
    context.URLSearchParams = URLSearchParams;
    Object.assign(context.window.location, { search: busca, hash: '' });
    context.window.history = {
        state: estado,
        replaceState(proximoEstado, _titulo, endereco) {
            this.state = proximoEstado;
            context.enderecoNotificacoes = endereco;
        },
    };
    const nodes = {};
    for (const id of ['lista-notificacoes', 'filtro-notificacoes', 'notificacoes-contagem',
                      'notificacoes-vazio', 'notificacoes-feedback', 'notificacoes-ler-todas',
                      'notificacoes-limpar-antigas', 'notificacoes-dias']) {
        nodes[id] = new Element('div');
    }
    nodes['filtro-notificacoes'].value = 'todas';
    nodes['lista-notificacoes'].dataset.pagina = pagina;
    nodes['notificacoes-dias'].value = '30';
    for (let id = 1; id <= 2; id++) {
        const row = new Element('article');
        row.dataset = { notificacaoId: String(id), lida: id === 1 ? 'false' : 'true', notificacaoLink: '/agendamentos' };
        const state = new Element('span');
        state.dataset.notificacaoEstado = '';
        row.append(state);
        for (const action of ['abrir', 'ler', 'excluir']) {
            const button = new Element('button');
            button.dataset.notificacaoAcao = action;
            row.append(button);
        }
        nodes['lista-notificacoes'].append(row);
    }
    const originalGet = context.document.getElementById;
    context.document.getElementById = id => nodes[id] || originalGet(id);
    context.document.querySelectorAll = () => nodes['lista-notificacoes'].children;
    vm.runInContext(fs.readFileSync(path.join(__dirname, '../app/static/js/notificacoes_pagina.js'), 'utf8'), context);
    context.iniciarPaginaNotificacoes();
    return { ...result, nodes };
}

test('página filtra leitura e recebe leitura compartilhada do sino', async () => {
    const { context, nodes } = setupPagina();
    nodes['filtro-notificacoes'].value = 'nao-lidas';
    context.filtrarNotificacoesPagina();
    assert.equal(nodes['notificacoes-contagem'].textContent, '1 aviso');
    assert.equal(await context.marcarTodasComoLidas(), true);
    assert.equal(nodes['notificacoes-contagem'].textContent, '0 avisos');
    assert.equal(nodes['notificacoes-vazio'].hidden, false);
});

test('exclusão falha mantém o item e reabilita o botão', async () => {
    const { context, nodes } = setupPagina();
    context.resposta = { ok: false, json: async () => ({ sucesso: false }) };
    const button = nodes['lista-notificacoes'].children[0].querySelector('[data-notificacao-acao="excluir"]');
    assert.equal(await context.executarAcaoNotificacaoPagina(button), false);
    assert.equal(nodes['lista-notificacoes'].children.length, 2);
    assert.equal(button.disabled, false);
    assert.equal(context.recarregou, undefined);
    assert.match(nodes['notificacoes-feedback'].textContent, /Não foi possível/);
});

test('exclusão confirmada atualiza a página com o filtro atual', async () => {
    const { context, nodes, calls } = setupPagina();
    nodes['filtro-notificacoes'].value = 'nao-lidas';
    const button = nodes['lista-notificacoes'].children[0].querySelector('[data-notificacao-acao="excluir"]');
    assert.equal(await context.executarAcaoNotificacaoPagina(button), true);
    assert.equal(calls[0].url, '/notificacoes/api/notificacoes/1');
    assert.equal(calls[0].options.method, 'DELETE');
    assert.equal(calls.length, 1);
    assert.equal(context.recarregou, true);
    assert.equal(context.window.history.state.notificacoesAposAlteracao.filtro, 'nao-lidas');
    assert.match(context.window.history.state.notificacoesAposAlteracao.mensagem, /excluída/);
});

test('retorno após alteração restaura o filtro e atualiza a URL para a página efetiva', () => {
    const { context, nodes } = setupPagina({
        pagina: '2',
        busca: '?pagina=3',
        estado: { outrasPreferencias: true, notificacoesAposAlteracao: {
            filtro: 'lidas', mensagem: 'Notificação excluída.'
        } }
    });
    assert.equal(context.enderecoNotificacoes, '?pagina=2');
    assert.equal(nodes['filtro-notificacoes'].value, 'lidas');
    assert.equal(nodes['notificacoes-contagem'].textContent, '1 aviso');
    assert.equal(nodes['notificacoes-feedback'].textContent, 'Notificação excluída.');
    assert.equal(context.window.history.state.notificacoesAposAlteracao, undefined);
    assert.equal(context.window.history.state.outrasPreferencias, true);
});

test('leitura com erro não altera o estado do item da página', async () => {
    const { context, nodes } = setupPagina();
    context.resposta = { ok: true, json: async () => ({ sucesso: false }) };
    const row = nodes['lista-notificacoes'].children[0];
    assert.equal(await context.executarAcaoNotificacaoPagina(row.querySelector('[data-notificacao-acao="ler"]')), false);
    assert.equal(row.dataset.lida, 'false');
});

test('limpeza só recarrega após confirmação da API e valida os dias', async () => {
    const { context, nodes, calls } = setupPagina();
    nodes['notificacoes-dias'].value = '-1';
    assert.equal(await context.limparNotificacoesPagina(), false);
    assert.equal(calls.length, 0);
    nodes['notificacoes-dias'].value = '30';
    context.resposta = { ok: false, json: async () => ({ sucesso: false }) };
    assert.equal(await context.limparNotificacoesPagina(), false);
    assert.equal(context.recarregou, undefined);
    context.resposta = { ok: true, json: async () => ({ sucesso: true, quantidade: 1 }) };
    assert.equal(await context.limparNotificacoesPagina(), true);
    assert.equal(context.recarregou, true);
    assert.equal(calls.at(-1).url, '/notificacoes/api/notificacoes/limpar-antigas?dias=30');
    assert.match(context.window.history.state.notificacoesAposAlteracao.mensagem, /Limpeza/);
});

test('cancelar confirmação não envia exclusão ou limpeza', async () => {
    const { context, nodes, calls } = setupPagina();
    context.window.confirm = () => false;
    const button = nodes['lista-notificacoes'].children[0].querySelector('[data-notificacao-acao="excluir"]');
    await context.executarAcaoNotificacaoPagina(button);
    await context.limparNotificacoesPagina();
    assert.equal(calls.length, 0);
});

test('página oculta abertura de URL insegura', () => {
    const { context, nodes } = setupPagina();
    const row = nodes['lista-notificacoes'].children[0];
    row.dataset.notificacaoLink = 'javascript:alert(1)';
    context.iniciarPaginaNotificacoes();
    assert.equal(row.querySelector('[data-notificacao-acao="abrir"]').hidden, true);
});

function setupBloqueios() {
    const { context } = setup();
    const type = new Element('select');
    type.value = 'PERSONALIZADO';
    const fields = Object.fromEntries(['inicio_m', 'fim_m', 'inicio_t', 'fim_t'].map(name => {
        const element = new Element('input');
        element.value = '';
        return [name, element];
    }));
    const area = new Element('div');
    context.document.getElementById = id => id === 'tipo-bloqueio' ? type : area;
    context.document.querySelectorAll = () => Object.values(fields);
    context.document.querySelector = selector => fields[selector.match(/name="([^"]+)"/)[1]];
    const source = fs.readFileSync(path.join(__dirname, '../app/templates/admin/bloqueios.html'), 'utf8');
    vm.runInContext(source.match(/<script>([\s\S]*?)<\/script>/)[1], context);
    return { context, type, fields };
}

test('personalizado aceita apenas tarde, sem exigir manhã vazia', () => {
    const { context, fields } = setupBloqueios();
    fields.inicio_t.value = '13:00';
    fields.fim_t.value = '14:00';
    context.toggleHorarios();
    assert.equal(fields.inicio_m.required, false);
    assert.equal(fields.fim_m.required, false);
    assert.equal(fields.inicio_t.required, true);
    assert.equal(fields.fim_t.required, true);
    assert.equal(fields.inicio_m.validationMessage, '');
});

test('personalizado vazio ou turno incompleto exige correção', () => {
    const { context, fields } = setupBloqueios();
    context.toggleHorarios();
    assert.match(fields.inicio_m.validationMessage, /ao menos um turno/);
    fields.inicio_m.value = '09:00';
    context.toggleHorarios();
    assert.equal(fields.fim_m.required, true);
});

test('sair de personalizado limpa validação dos campos ocultos', () => {
    const { context, type, fields } = setupBloqueios();
    context.toggleHorarios();
    type.value = 'FECHADO';
    context.toggleHorarios();
    for (const field of Object.values(fields)) {
        assert.equal(field.required, false);
        assert.equal(field.validationMessage, '');
    }
});
