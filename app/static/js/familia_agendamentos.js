(() => {
    'use strict';

    function sessaoExpiradaResposta(res) {
        if (!res) return false;
        if (res.status === 401) return true;
        if (res.redirected && typeof res.url === 'string' && /\/(login|cliente)(?:[/?#]|$)/.test(res.url)) {
            return true;
        }
        return false;
    }

    function el(tag, className, text) {
        const node = document.createElement(tag);
        if (className) node.className = className;
        if (text !== undefined && text !== null) node.textContent = String(text);
        return node;
    }

    function formatarMoeda(valor) {
        const num = Number(valor || 0);
        return 'R$ ' + num.toFixed(2).replace('.', ',');
    }

    function somarMinutosHora(horaStr, minutos) {
        const partes = String(horaStr || '09:00').split(':');
        const h = parseInt(partes[0], 10);
        const m = parseInt(partes[1], 10);
        if (Number.isNaN(h) || Number.isNaN(m)) return null;
        const total = h * 60 + m + minutos;
        if (total < 0 || total >= 24 * 60) return null;
        const hh = String(Math.floor(total / 60)).padStart(2, '0');
        const mm = String(total % 60).padStart(2, '0');
        return `${hh}:${mm}`;
    }

    function lerDadosJson(id) {
        const script = document.getElementById(id);
        if (!script) return null;
        try {
            return JSON.parse(script.textContent || '{}');
        } catch (_err) {
            return null;
        }
    }

    function mostrarBanner(node, mensagem) {
        if (!node) return;
        if (!mensagem) {
            node.textContent = '';
            node.classList.add('hidden');
            return;
        }
        node.textContent = mensagem;
        node.classList.remove('hidden');
        node.focus();
    }

    function atualizarEstadoAlternador(btnAtivo, btnInativo, temaEscuro = false) {
        const usarTemaEscuro = temaEscuro
            || btnAtivo?.id === 'btn-modo-individual'
            || btnAtivo?.id === 'btn-modo-familia'
            || btnInativo?.id === 'btn-modo-individual'
            || btnInativo?.id === 'btn-modo-familia';
        const ativoClasses = usarTemaEscuro
            ? ['border-amber-500', 'bg-amber-500', 'font-bold', 'text-zinc-950', 'shadow-sm']
            : ['bg-blue-700', 'text-white', 'border-blue-700', 'shadow-sm'];
        const inativoClasses = usarTemaEscuro
            ? ['border-zinc-800', 'bg-zinc-900', 'font-semibold', 'text-zinc-300', 'hover:bg-zinc-800']
            : ['bg-white', 'text-slate-700', 'border-slate-300', 'hover:bg-slate-50'];
        if (btnAtivo) {
            btnAtivo.setAttribute('aria-pressed', 'true');
            btnAtivo.classList.remove(...inativoClasses);
            btnAtivo.classList.add(...ativoClasses);
        }
        if (btnInativo) {
            btnInativo.setAttribute('aria-pressed', 'false');
            btnInativo.classList.remove(...ativoClasses);
            btnInativo.classList.add(...inativoClasses);
        }
    }

    function criarCotacaoFamilia(painel, botao) {
        const resumo = painel.querySelector('[data-familia-cotacao]');
        if (!resumo) return null;
        const titulo = resumo.querySelector('h3');
        const aviso = resumo.querySelector('[data-familia-cotacao-aviso]');
        const itens = resumo.querySelector('[data-familia-cotacao-itens]');
        const total = resumo.querySelector('[data-familia-cotacao-total]');
        const rotulo = botao.querySelector('[data-familia-confirmar-rotulo]');
        let chave = null;

        return {
            revisao: 0,
            token: null,
            sincronizar(selecao, modo) {
                const atual = selecao ? JSON.stringify([modo, selecao]) : null;
                if (atual === chave) return;
                chave = atual;
                this.revisao += 1;
                this.token = null;
                resumo.hidden = true;
            },
            atualizarBotao(enviando) {
                if (enviando) {
                    rotulo.textContent = this.token ? 'Confirmando agendamento…' : 'Consultando preço…';
                } else {
                    rotulo.textContent = this.token ? 'Confirmar agendamento e preço' : 'Conferir preço da família';
                }
                botao.setAttribute('aria-busy', String(enviando));
            },
            exibir(preco, quantidade, mensagem) {
                const valorValido = (valor) => typeof valor === 'string' && /^\d+\.\d{2}$/.test(valor);
                if (!preco || preco.grupo !== true || !preco.cotacao_token ||
                    !Array.isArray(preco.itens) || preco.itens.length !== quantidade ||
                    !valorValido(preco.liquido) || !preco.itens.every((item) => valorValido(item?.liquido))) {
                    this.token = null;
                    resumo.hidden = true;
                    throw new Error('Não foi possível conferir o preço da família. Consulte novamente.');
                }

                titulo.textContent = mensagem ? 'Preço atualizado por atendimento' : 'Preço por atendimento';
                aviso.textContent = mensagem || 'Confira os valores antes de confirmar o agendamento.';
                itens.replaceChildren(...preco.itens.map((item) => {
                    const linha = el('li', 'flex flex-wrap items-baseline justify-between gap-x-3 py-2');
                    const hora = item.selecao?.hora?.slice(0, 5);
                    const nome = item.nome_atendido;
                    linha.append(
                        el('span', 'min-w-0 break-words', hora ? `${nome} · ${hora}` : nome),
                        el('strong', 'tabular-nums', formatarMoeda(item.liquido)),
                    );
                    return linha;
                }));
                total.textContent = formatarMoeda(preco.liquido);
                this.token = preco.cotacao_token;
                resumo.hidden = false;
                titulo.focus();
            },
        };
    }

    async function enviarGrupo(dados, cotacao, rotaConsulta, rotaConfirmacao, erroSessao, erroConfirmacao) {
        const revisao = cotacao?.revisao;
        const token = cotacao?.token;
        const consultar = cotacao && !token;
        const corpo = token ? { ...dados, promocoes_cotacao: token, promocoes_aceite: '1' } : dados;
        const res = await fetch(consultar ? rotaConsulta : rotaConfirmacao, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
            body: JSON.stringify(corpo),
        }).catch((erro) => {
            if (consultar && revisao !== cotacao.revisao) return null;
            throw erro;
        });
        if (!res) return null;
        const resposta = await res.json().catch(() => null);
        if (consultar && revisao !== cotacao.revisao) return null;
        if (sessaoExpiradaResposta(res)) throw new Error(erroSessao);

        if (consultar && res.ok) {
            cotacao.exibir(resposta, dados.participantes.length);
            return null;
        }
        if (cotacao && res.status === 409 && resposta?.codigo === 'cotacao_desatualizada') {
            if (revisao === cotacao.revisao) {
                cotacao.exibir(
                    resposta.cotacao,
                    dados.participantes.length,
                    resposta.mensagem || 'Confira o preço atualizado e confirme novamente.',
                );
            }
            return null;
        }

        const mensagem = resposta?.erro || resposta?.mensagem || resposta?.detail;
        if (consultar) throw new Error(typeof mensagem === 'string' ? mensagem : 'Não foi possível consultar o preço da família.');
        if (!res.ok || resposta?.ok !== true || !resposta.redirect_url) {
            throw new Error(typeof mensagem === 'string' ? mensagem : erroConfirmacao);
        }
        return resposta.redirect_url;
    }

    // =========================================================================
    // 1. ÁREA DO CLIENTE (/cliente/agendar)
    // =========================================================================
    function initFamiliaCliente() {
        const painel = document.getElementById('familia-cliente-painel');
        const formIndividual = document.getElementById('form-agendamento');
        const btnIndividual = document.getElementById('btn-modo-individual');
        const btnFamilia = document.getElementById('btn-modo-familia');
        const dados = lerDadosJson('familia-cliente-dados');
        if (!painel || !formIndividual || !dados) return;

        const erroBox = document.getElementById('familia-erro');
        const statusLive = document.getElementById('familia-status');
        const listaPessoasEl = document.getElementById('familia-lista-pessoas');
        const btnAbrirNovoDep = document.getElementById('btn-abrir-novo-dependente');
        const boxNovoDep = document.getElementById('form-novo-dependente');
        const inputDepNome = document.getElementById('novo-dep-nome');
        const inputDepParentesco = document.getElementById('novo-dep-parentesco');
        const btnSalvarDep = document.getElementById('btn-salvar-dependente');
        const btnCancelarDep = document.getElementById('btn-cancelar-dependente');
        const radioSeq = document.getElementById('modo-familia-sequencia');
        const radioDif = document.getElementById('modo-familia-diferentes');
        const inputData = document.getElementById('familia-data');
        const boxBarbeiroUnico = document.getElementById('familia-barbeiro-unico-wrap');
        const selectBarbeiroUnico = document.getElementById('familia-barbeiro-unico');
        const participantesConfigEl = document.getElementById('familia-participantes-config');
        const cardHorariosSeq = document.getElementById('familia-horarios-seq-card');
        const containerHorariosSeq = document.getElementById('familia-horarios-sequencia');
        const btnConfirmar = document.getElementById('btn-confirmar-familia');
        const cotacao = criarCotacaoFamilia(painel, btnConfirmar);

        const servicoPadraoId = dados.servicos.length ? Number(dados.servicos[0].id) : null;
        const barbeiroPadraoId = dados.barbeiros.length ? Number(dados.barbeiros[0].id) : null;

        const state = {
            dependentes: Array.isArray(dados.dependentes) ? dados.dependentes.slice() : [],
            selecionados: new Set(['titular']),
            modo: 'mesmo_barbeiro',
            // Mapa chave -> { servicos: Set<number>, barbeiro_id: number|null, hora: string|null, horariosDisponiveis: string[], carregando: boolean, erro: string|null }
            configPorPessoa: new Map(),
            slotSequencia: null, // { hora_inicio, horarios, duracao_total }
            reqSeqId: 0,
            reqIndIds: new Map(),
            enviando: false,
        };

        function garantirConfig(chave, indice) {
            if (!state.configPorPessoa.has(chave)) {
                const barbIdx = dados.barbeiros.length
                    ? Number(dados.barbeiros[indice % dados.barbeiros.length].id)
                    : barbeiroPadraoId;
                state.configPorPessoa.set(chave, {
                    servicos: new Set(servicoPadraoId ? [servicoPadraoId] : []),
                    barbeiro_id: barbIdx,
                    hora: null,
                    horariosDisponiveis: [],
                    carregando: false,
                    erro: null,
                });
            }
            return state.configPorPessoa.get(chave);
        }

        function obterPessoasDisponiveis() {
            const lista = [
                {
                    chave: 'titular',
                    dependente_id: null,
                    nome: dados.cliente.nome,
                    rotulo: `Eu (${dados.cliente.nome})`,
                    ehTitular: true,
                },
            ];
            state.dependentes.forEach((dep) => {
                const rotulo = dep.parentesco ? `${dep.nome} (${dep.parentesco})` : dep.nome;
                lista.push({
                    chave: `dep_${dep.id}`,
                    dependente_id: Number(dep.id),
                    nome: dep.nome,
                    parentesco: dep.parentesco || null,
                    rotulo,
                    ehTitular: false,
                });
            });
            return lista;
        }

        function obterPessoasSelecionadas() {
            return obterPessoasDisponiveis().filter((p) => state.selecionados.has(p.chave));
        }

        function atualizarBotaoConfirmar() {
            const selecionadas = obterPessoasSelecionadas();
            let pronto = selecionadas.length > 0 && Boolean(inputData.value);

            if (pronto) {
                for (let i = 0; i < selecionadas.length; i += 1) {
                    const cfg = garantirConfig(selecionadas[i].chave, i);
                    if (cfg.servicos.size === 0) {
                        pronto = false;
                        break;
                    }
                }
            }

            if (pronto && state.modo === 'mesmo_barbeiro') {
                pronto = Boolean(
                    selectBarbeiroUnico.value &&
                    state.slotSequencia &&
                    Array.isArray(state.slotSequencia.horarios) &&
                    state.slotSequencia.horarios.length === selecionadas.length
                );
            } else if (pronto && state.modo === 'individual') {
                for (let i = 0; i < selecionadas.length; i += 1) {
                    const cfg = garantirConfig(selecionadas[i].chave, i);
                    if (!cfg.barbeiro_id || !cfg.hora) {
                        pronto = false;
                        break;
                    }
                }
            }

            cotacao?.sincronizar(pronto ? montarSelecao(selecionadas) : null, state.modo);
            cotacao?.atualizarBotao(state.enviando);
            btnConfirmar.disabled = !pronto || state.enviando;
        }

        function renderListaPessoas() {
            listaPessoasEl.replaceChildren();
            const pessoas = obterPessoasDisponiveis();
            pessoas.forEach((pessoa, idx) => {
                const row = el(
                    'div',
                    'flex min-w-0 items-center justify-between gap-2 rounded-xl border border-zinc-800 bg-zinc-950 px-3 py-2'
                );
                const label = el('label', 'flex min-h-[44px] min-w-0 flex-1 cursor-pointer items-center gap-3');
                const cb = document.createElement('input');
                cb.type = 'checkbox';
                cb.className = 'h-5 w-5 shrink-0 cursor-pointer accent-blue-700';
                cb.value = pessoa.chave;
                cb.checked = state.selecionados.has(pessoa.chave);
                cb.setAttribute('data-familia-pessoa-cb', pessoa.chave);
                cb.addEventListener('change', () => {
                    mostrarBanner(erroBox, '');
                    if (cb.checked) {
                        if (state.selecionados.size >= 6) {
                            cb.checked = false;
                            mostrarBanner(erroBox, 'Máximo de 6 pessoas por agendamento em família.');
                            return;
                        }
                        state.selecionados.add(pessoa.chave);
                        garantirConfig(pessoa.chave, idx);
                    } else {
                        state.selecionados.delete(pessoa.chave);
                    }
                    state.slotSequencia = null;
                    renderConfigParticipantes();
                    carregarHorariosAtuais();
                    atualizarBotaoConfirmar();
                });

                const textoSpan = el('span', 'min-w-0 break-words text-sm font-medium text-zinc-100', pessoa.rotulo);
                label.append(cb, textoSpan);
                row.appendChild(label);

                if (!pessoa.ehTitular) {
                    const btnRem = el(
                        'button',
                        'inline-flex min-h-[44px] shrink-0 items-center rounded-lg px-2.5 text-xs font-medium text-red-400 hover:bg-red-950/50',
                        'Remover'
                    );
                    btnRem.type = 'button';
                    btnRem.setAttribute('data-remover-dependente', String(pessoa.dependente_id));
                    btnRem.addEventListener('click', () => removerDependente(pessoa));
                    row.appendChild(btnRem);
                }

                listaPessoasEl.appendChild(row);
            });
        }

        async function removerDependente(pessoa) {
            if (!window.confirm(`Remover ${pessoa.nome} da lista de dependentes?`)) return;
            mostrarBanner(erroBox, '');
            try {
                const res = await fetch(`/cliente/dependentes/${pessoa.dependente_id}/remover`, {
                    method: 'POST',
                    headers: { Accept: 'application/json' },
                });
                if (sessaoExpiradaResposta(res)) {
                    throw new Error('Sua sessão expirou. Recarregue a página e acesse novamente.');
                }
                const payload = await res.json().catch(() => null);
                if (!res.ok || !payload || payload.ok !== true) {
                    throw new Error((payload && (payload.erro || payload.detail)) || 'Não foi possível remover.');
                }
                state.dependentes = state.dependentes.filter((d) => Number(d.id) !== pessoa.dependente_id);
                state.selecionados.delete(pessoa.chave);
                state.configPorPessoa.delete(pessoa.chave);
                state.slotSequencia = null;
                renderListaPessoas();
                renderConfigParticipantes();
                carregarHorariosAtuais();
                atualizarBotaoConfirmar();
            } catch (err) {
                mostrarBanner(erroBox, err.message || 'Erro ao remover dependente.');
            }
        }

        async function salvarNovoDependente() {
            const nome = (inputDepNome.value || '').trim();
            const parentesco = (inputDepParentesco.value || '').trim();
            if (!nome) {
                mostrarBanner(erroBox, 'Informe o nome da pessoa.');
                inputDepNome.focus();
                return;
            }
            mostrarBanner(erroBox, '');
            btnSalvarDep.disabled = true;
            try {
                const res = await fetch('/cliente/dependentes', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        Accept: 'application/json',
                    },
                    body: JSON.stringify({
                        nome,
                        parentesco: parentesco || null,
                    }),
                });
                if (sessaoExpiradaResposta(res)) {
                    throw new Error('Sua sessão expirou. Recarregue a página e faça login novamente.');
                }
                const payload = await res.json().catch(() => null);
                if (!res.ok || !payload || payload.ok !== true || !payload.dependente) {
                    throw new Error((payload && (payload.erro || payload.detail)) || 'Não foi possível cadastrar.');
                }
                const dep = payload.dependente;
                state.dependentes.push(dep);
                const chave = `dep_${dep.id}`;
                if (state.selecionados.size < 6) {
                    state.selecionados.add(chave);
                    garantirConfig(chave, state.selecionados.size - 1);
                }
                inputDepNome.value = '';
                inputDepParentesco.value = '';
                boxNovoDep.classList.add('hidden');
                state.slotSequencia = null;
                renderListaPessoas();
                renderConfigParticipantes();
                carregarHorariosAtuais();
                atualizarBotaoConfirmar();
                if (statusLive) statusLive.textContent = `${dep.nome} adicionado e selecionado.`;
            } catch (err) {
                mostrarBanner(erroBox, err.message || 'Erro ao cadastrar dependente.');
            } finally {
                btnSalvarDep.disabled = false;
            }
        }

        function renderSlotsIndividuais(pessoa, cfg, containerSlots) {
            containerSlots.replaceChildren();
            if (!inputData.value || !cfg.barbeiro_id || cfg.servicos.size === 0) {
                containerSlots.appendChild(
                    el('p', 'rounded-lg border border-amber-500/30 bg-amber-500/10 p-3 text-xs text-amber-300', 'Escolha data, profissional e pelo menos um serviço.')
                );
                return;
            }
            if (cfg.carregando) {
                containerSlots.appendChild(el('p', 'p-2 text-xs text-zinc-400', 'Buscando horários...'));
                return;
            }
            if (cfg.erro) {
                containerSlots.appendChild(el('p', 'rounded-lg border border-red-500/30 bg-red-950/50 p-3 text-xs text-red-200', cfg.erro));
                return;
            }
            if (!cfg.horariosDisponiveis.length) {
                containerSlots.appendChild(
                    el('p', 'rounded-lg border border-amber-500/30 bg-amber-500/10 p-3 text-xs text-amber-300', 'Nenhum horário disponível para este profissional nesta data.')
                );
                return;
            }

            const grid = el('div', 'grid grid-cols-3 gap-1.5 sm:grid-cols-4');
            cfg.horariosDisponiveis.forEach((hora) => {
                const selecionado = cfg.hora === hora;
                const btn = el(
                    'button',
                    selecionado
                        ? 'min-h-[44px] rounded-lg border border-amber-500 bg-amber-500 px-2 text-xs font-bold tabular-nums text-zinc-950'
                        : 'min-h-[44px] rounded-lg border border-zinc-700 bg-zinc-950 px-2 text-xs font-semibold tabular-nums text-zinc-200 hover:border-amber-500',
                    hora
                );
                btn.type = 'button';
                btn.setAttribute('data-familia-slot-ind', hora);
                btn.setAttribute('data-familia-pessoa-slot', pessoa.chave);
                btn.setAttribute('aria-pressed', selecionado ? 'true' : 'false');
                btn.addEventListener('click', () => {
                    cfg.hora = hora;
                    renderSlotsIndividuais(pessoa, cfg, containerSlots);
                    atualizarBotaoConfirmar();
                });
                grid.appendChild(btn);
            });
            containerSlots.appendChild(grid);
        }

        async function carregarHorariosIndividuaisPessoa(pessoa, cfg, containerSlots) {
            const reqId = (state.reqIndIds.get(pessoa.chave) || 0) + 1;
            state.reqIndIds.set(pessoa.chave, reqId);
            cfg.erro = null;

            if (!inputData.value || !cfg.barbeiro_id || cfg.servicos.size === 0) {
                cfg.horariosDisponiveis = [];
                cfg.hora = null;
                cfg.carregando = false;
                renderSlotsIndividuais(pessoa, cfg, containerSlots);
                atualizarBotaoConfirmar();
                return;
            }

            cfg.carregando = true;
            renderSlotsIndividuais(pessoa, cfg, containerSlots);
            try {
                const params = new URLSearchParams();
                params.set('data', inputData.value);
                params.set('barbeiro_id', String(cfg.barbeiro_id));
                params.set('modo', 'individual');
                params.append('servico_ids', Array.from(cfg.servicos).join(','));

                const res = await fetch(`/cliente/agendar/horarios-grupo?${params.toString()}`, {
                    headers: { Accept: 'application/json' },
                });
                if (state.reqIndIds.get(pessoa.chave) !== reqId) return;
                if (sessaoExpiradaResposta(res)) {
                    throw new Error('Sua sessão expirou. Recarregue a página e acesse novamente.');
                }
                const payload = await res.json().catch(() => null);
                if (!res.ok || !payload || !Array.isArray(payload.horarios)) {
                    throw new Error((payload && payload.detail) || 'Não foi possível carregar horários.');
                }
                cfg.horariosDisponiveis = payload.horarios;
                if (cfg.hora && !cfg.horariosDisponiveis.includes(cfg.hora)) {
                    cfg.hora = null;
                }
            } catch (err) {
                if (state.reqIndIds.get(pessoa.chave) !== reqId) return;
                cfg.horariosDisponiveis = [];
                cfg.hora = null;
                cfg.erro = err.message || 'Erro ao consultar horários.';
            } finally {
                if (state.reqIndIds.get(pessoa.chave) === reqId) {
                    cfg.carregando = false;
                    renderSlotsIndividuais(pessoa, cfg, containerSlots);
                    atualizarBotaoConfirmar();
                }
            }
        }

        function renderConfigParticipantes() {
            participantesConfigEl.replaceChildren();
            const selecionadas = obterPessoasSelecionadas();
            if (!selecionadas.length) {
                participantesConfigEl.appendChild(
                    el('p', 'rounded-xl border border-amber-500/30 bg-amber-500/10 p-3 text-sm text-amber-300', 'Selecione pelo menos uma pessoa acima.')
                );
                return;
            }

            selecionadas.forEach((pessoa, idx) => {
                const cfg = garantirConfig(pessoa.chave, idx);
                const card = el('div', 'rounded-xl border border-zinc-800 bg-zinc-950/70 p-3 space-y-3');
                card.setAttribute('data-familia-participante-card', pessoa.chave);

                const header = el('div', 'flex flex-wrap items-center justify-between gap-2');
                header.appendChild(el('h4', 'text-sm font-bold text-zinc-100', `${idx + 1}. ${pessoa.rotulo}`));
                card.appendChild(header);

                let slotsWrap = null;

                if (state.modo === 'individual') {
                    const barbWrap = el('div', 'min-w-0');
                    const barbLabel = el('label', 'mb-1 block text-xs font-semibold text-zinc-300', 'Profissional');
                    const selectBarb = document.createElement('select');
                    selectBarb.className = 'min-h-[44px] w-full rounded-lg border border-zinc-700 bg-zinc-950 px-3 py-2 text-sm text-zinc-100 focus:border-amber-500 focus:outline-none';
                    selectBarb.setAttribute('data-familia-barbeiro-pessoa', pessoa.chave);
                    dados.barbeiros.forEach((b) => {
                        const opt = document.createElement('option');
                        opt.value = String(b.id);
                        opt.textContent = b.nome;
                        if (Number(b.id) === Number(cfg.barbeiro_id)) opt.selected = true;
                        selectBarb.appendChild(opt);
                    });
                    selectBarb.addEventListener('change', () => {
                        cfg.barbeiro_id = Number(selectBarb.value) || null;
                        cfg.hora = null;
                        atualizarBotaoConfirmar();
                        if (slotsWrap) carregarHorariosIndividuaisPessoa(pessoa, cfg, slotsWrap);
                    });
                    barbLabel.appendChild(selectBarb);
                    barbWrap.appendChild(barbLabel);
                    card.appendChild(barbWrap);
                }

                const servWrap = el('div', 'space-y-1.5');
                servWrap.appendChild(el('p', 'text-xs font-semibold text-zinc-300', 'Serviços'));
                const servGrid = el('div', 'grid grid-cols-1 gap-2');
                dados.servicos.forEach((serv) => {
                    const servLabel = el(
                        'label',
                        'flex min-h-[44px] min-w-0 cursor-pointer items-center justify-between gap-2 rounded-lg border border-zinc-800 bg-zinc-900 px-2.5 py-1.5 text-xs hover:border-amber-500/60'
                    );
                    const left = el('span', 'flex min-w-0 items-center gap-2');
                    const cb = document.createElement('input');
                    cb.type = 'checkbox';
                    cb.className = 'h-4 w-4 shrink-0 accent-blue-700';
                    cb.value = String(serv.id);
                    cb.checked = cfg.servicos.has(Number(serv.id));
                    cb.setAttribute('data-familia-servico-pessoa', pessoa.chave);
                    cb.addEventListener('change', () => {
                        if (cb.checked) cfg.servicos.add(Number(serv.id));
                        else cfg.servicos.delete(Number(serv.id));
                        if (state.modo === 'mesmo_barbeiro') {
                            state.slotSequencia = null;
                            carregarHorariosSequencia();
                        } else if (slotsWrap) {
                            cfg.hora = null;
                            carregarHorariosIndividuaisPessoa(pessoa, cfg, slotsWrap);
                        }
                        atualizarBotaoConfirmar();
                    });
                    left.append(cb, el('span', 'min-w-0 break-words font-medium text-zinc-100', serv.nome));
                    const right = el(
                        'span',
                        'shrink-0 whitespace-nowrap font-semibold tabular-nums text-amber-400',
                        `${formatarMoeda(serv.preco)} · ${serv.duracao_minutos}m`
                    );
                    servLabel.append(left, right);
                    servGrid.appendChild(servLabel);
                });
                servWrap.appendChild(servGrid);
                card.appendChild(servWrap);

                if (state.modo === 'individual') {
                    const horariosTitulo = el('p', 'text-xs font-semibold text-zinc-300', 'Horário');
                    slotsWrap = el('div', '');
                    slotsWrap.setAttribute('data-familia-slots-pessoa', pessoa.chave);
                    card.append(horariosTitulo, slotsWrap);
                    renderSlotsIndividuais(pessoa, cfg, slotsWrap);
                }

                participantesConfigEl.appendChild(card);
            });
        }

        function renderHorariosSequencia(horarios, mensagem) {
            containerHorariosSeq.replaceChildren();
            if (mensagem) {
                containerHorariosSeq.appendChild(
                    el('p', 'rounded-xl border border-amber-500/30 bg-amber-500/10 px-3 py-4 text-center text-sm text-amber-300', mensagem)
                );
                return;
            }
            if (!horarios || !horarios.length) {
                containerHorariosSeq.appendChild(
                    el('p', 'rounded-xl border border-amber-500/30 bg-amber-500/10 px-3 py-4 text-center text-sm text-amber-300', 'Nenhum horário livre em sequência para todo o grupo nesta data. Tente outra data ou escolha "Barbeiros diferentes".')
                );
                return;
            }

            const grid = el('div', 'grid grid-cols-1 gap-2 sm:grid-cols-2');
            horarios.forEach((slot) => {
                const selecionado = state.slotSequencia && state.slotSequencia.hora_inicio === slot.hora_inicio;
                const btn = el(
                    'button',
                    selecionado
                        ? 'flex min-h-[52px] flex-col items-start justify-center rounded-xl border border-amber-500 bg-amber-500 px-3 py-2 text-left text-zinc-950 shadow-sm'
                        : 'flex min-h-[52px] flex-col items-start justify-center rounded-xl border border-zinc-700 bg-zinc-950 px-3 py-2 text-left text-zinc-100 hover:border-amber-500'
                );
                btn.type = 'button';
                btn.setAttribute('data-familia-slot-seq', slot.hora_inicio);
                btn.setAttribute('aria-pressed', selecionado ? 'true' : 'false');

                btn.appendChild(el('span', 'text-sm font-bold tabular-nums', `Início às ${slot.hora_inicio}`));
                const detalhe = Array.isArray(slot.horarios) ? slot.horarios.join(' → ') : slot.hora_inicio;
                btn.appendChild(
                    el('span', selecionado ? 'text-xs tabular-nums text-zinc-900' : 'text-xs tabular-nums text-zinc-400', detalhe)
                );

                btn.addEventListener('click', () => {
                    state.slotSequencia = slot;
                    renderHorariosSequencia(horarios, null);
                    atualizarBotaoConfirmar();
                });
                grid.appendChild(btn);
            });
            containerHorariosSeq.appendChild(grid);
        }

        async function carregarHorariosSequencia() {
            const reqId = ++state.reqSeqId;
            const selecionadas = obterPessoasSelecionadas();
            if (!inputData.value || !selectBarbeiroUnico.value || !selecionadas.length) {
                state.slotSequencia = null;
                renderHorariosSequencia([], 'Escolha a data, o profissional e pelo menos uma pessoa.');
                atualizarBotaoConfirmar();
                return;
            }

            const params = new URLSearchParams();
            params.set('data', inputData.value);
            params.set('barbeiro_id', selectBarbeiroUnico.value);
            params.set('modo', 'mesmo_barbeiro');
            for (let i = 0; i < selecionadas.length; i += 1) {
                const cfg = garantirConfig(selecionadas[i].chave, i);
                if (cfg.servicos.size === 0) {
                    state.slotSequencia = null;
                    renderHorariosSequencia([], 'Selecione ao menos um serviço para cada pessoa.');
                    atualizarBotaoConfirmar();
                    return;
                }
                params.append('servico_ids', Array.from(cfg.servicos).join(','));
            }

            renderHorariosSequencia([], 'Buscando horários em sequência...');
            try {
                const res = await fetch(`/cliente/agendar/horarios-grupo?${params.toString()}`, {
                    headers: { Accept: 'application/json' },
                });
                if (reqId !== state.reqSeqId) return;
                if (sessaoExpiradaResposta(res)) {
                    throw new Error('Sua sessão expirou. Recarregue a página e acesse novamente.');
                }
                const payload = await res.json().catch(() => null);
                if (!res.ok || !payload || !Array.isArray(payload.horarios)) {
                    throw new Error((payload && payload.detail) || 'Não foi possível consultar horários.');
                }
                if (state.slotSequencia) {
                    const aindaExiste = payload.horarios.find((h) => h.hora_inicio === state.slotSequencia.hora_inicio);
                    state.slotSequencia = aindaExiste || null;
                }
                renderHorariosSequencia(payload.horarios, null);
                if (statusLive) {
                    statusLive.textContent = payload.horarios.length
                        ? `${payload.horarios.length} horários iniciais disponíveis em sequência.`
                        : 'Nenhum horário disponível em sequência.';
                }
            } catch (err) {
                if (reqId !== state.reqSeqId) return;
                state.slotSequencia = null;
                renderHorariosSequencia([], err.message || 'Erro ao consultar horários em sequência.');
            } finally {
                atualizarBotaoConfirmar();
            }
        }

        function carregarHorariosAtuais() {
            if (state.modo === 'mesmo_barbeiro') {
                boxBarbeiroUnico.classList.remove('hidden');
                cardHorariosSeq.classList.remove('hidden');
                carregarHorariosSequencia();
            } else {
                boxBarbeiroUnico.classList.add('hidden');
                cardHorariosSeq.classList.add('hidden');
                const selecionadas = obterPessoasSelecionadas();
                selecionadas.forEach((pessoa, idx) => {
                    const cfg = garantirConfig(pessoa.chave, idx);
                    const slotsWrap = participantesConfigEl.querySelector(
                        `[data-familia-slots-pessoa="${pessoa.chave}"]`
                    );
                    if (slotsWrap) carregarHorariosIndividuaisPessoa(pessoa, cfg, slotsWrap);
                });
            }
        }

        function montarSelecao(selecionadas) {
            const participantes = [];
            for (let i = 0; i < selecionadas.length; i += 1) {
                const pessoa = selecionadas[i];
                const cfg = garantirConfig(pessoa.chave, i);
                const hora = state.modo === 'mesmo_barbeiro'
                    ? (state.slotSequencia && state.slotSequencia.horarios[i])
                    : cfg.hora;
                const barbeiroId = state.modo === 'mesmo_barbeiro'
                    ? Number(selectBarbeiroUnico.value)
                    : Number(cfg.barbeiro_id);
                participantes.push({
                    dependente_id: pessoa.dependente_id,
                    nome_avulso: null,
                    barbeiro_id: barbeiroId,
                    data: inputData.value,
                    hora,
                    servico_ids: Array.from(cfg.servicos),
                });
            }
            return { participantes };
        }

        async function confirmarFamiliaCliente() {
            if (btnConfirmar.disabled) return;
            mostrarBanner(erroBox, '');
            const selecao = montarSelecao(obterPessoasSelecionadas());
            state.enviando = true;
            atualizarBotaoConfirmar();
            let navegando = false;
            try {
                const destino = await enviarGrupo(
                    selecao, cotacao, '/cliente/agendar/grupo/cotacao', '/cliente/agendar/grupo/confirmar',
                    'Sua sessão expirou. Recarregue a página e acesse novamente.',
                    'Não foi possível confirmar o agendamento.',
                );
                if (destino) {
                    navegando = true;
                    window.location.assign(destino);
                }
            } catch (err) {
                mostrarBanner(erroBox, err.message || 'Erro ao confirmar agendamento da família.');
            } finally {
                if (!navegando) {
                    state.enviando = false;
                    atualizarBotaoConfirmar();
                }
            }
        }

        btnIndividual.addEventListener('click', () => {
            cotacao?.sincronizar(null);
            atualizarEstadoAlternador(btnIndividual, btnFamilia, true);
            formIndividual.classList.remove('hidden');
            formIndividual.hidden = false;
            painel.classList.add('hidden');
            painel.hidden = true;
        });

        btnFamilia.addEventListener('click', () => {
            atualizarEstadoAlternador(btnFamilia, btnIndividual, true);
            formIndividual.classList.add('hidden');
            formIndividual.hidden = true;
            painel.classList.remove('hidden');
            painel.hidden = false;
            renderListaPessoas();
            renderConfigParticipantes();
            carregarHorariosAtuais();
            atualizarBotaoConfirmar();
        });

        btnAbrirNovoDep.addEventListener('click', () => {
            boxNovoDep.classList.toggle('hidden');
            if (!boxNovoDep.classList.contains('hidden')) inputDepNome.focus();
        });
        btnCancelarDep.addEventListener('click', () => {
            boxNovoDep.classList.add('hidden');
        });
        btnSalvarDep.addEventListener('click', salvarNovoDependente);
        window.addEventListener('pageshow', () => {
            if (state.enviando) {
                state.enviando = false;
                cotacao?.sincronizar(null);
                atualizarBotaoConfirmar();
            }
        });

        [radioSeq, radioDif].forEach((r) => {
            r.addEventListener('change', () => {
                state.modo = radioDif.checked ? 'individual' : 'mesmo_barbeiro';
                state.slotSequencia = null;
                mostrarBanner(erroBox, '');
                renderConfigParticipantes();
                carregarHorariosAtuais();
                atualizarBotaoConfirmar();
            });
        });

        inputData.addEventListener('change', () => {
            state.slotSequencia = null;
            state.configPorPessoa.forEach((cfg) => { cfg.hora = null; });
            carregarHorariosAtuais();
            atualizarBotaoConfirmar();
        });

        selectBarbeiroUnico.addEventListener('change', () => {
            state.slotSequencia = null;
            atualizarBotaoConfirmar();
            if (state.modo === 'mesmo_barbeiro') carregarHorariosSequencia();
        });

        btnConfirmar.addEventListener('click', confirmarFamiliaCliente);
    }

    // =========================================================================
    // 2. ÁREA ADMINISTRATIVA (/marcar-horario)
    // =========================================================================
    function initFamiliaAdmin() {
        const painel = document.getElementById('familia-admin-painel');
        const formIndividual = document.querySelector('form[action="/marcar-horario"]');
        const btnIndividual = document.getElementById('btn-admin-modo-individual');
        const btnFamilia = document.getElementById('btn-admin-modo-familia');
        const dados = lerDadosJson('familia-admin-dados');
        if (!painel || !formIndividual || !dados) return;

        const erroBox = document.getElementById('admin-familia-erro');
        const selectCliente = document.getElementById('admin-familia-cliente');
        const selectClienteIndiv = document.getElementById('marcacao-cliente');
        const inputData = document.getElementById('admin-familia-data');
        const radioSeq = document.getElementById('admin-modo-seq');
        const radioLivre = document.getElementById('admin-modo-livre');
        const boxSeq = document.getElementById('admin-familia-seq-wrap');
        const selectBarbeiroSeq = document.getElementById('admin-familia-barbeiro-seq');
        const inputHoraSeq = document.getElementById('admin-familia-hora-seq');
        const listaPessoasEl = document.getElementById('admin-familia-pessoas');
        const btnAbrirNovoDep = document.getElementById('btn-admin-abrir-dep');
        const boxNovoDep = document.getElementById('admin-form-novo-dep');
        const inputDepNome = document.getElementById('admin-novo-dep-nome');
        const inputDepParentesco = document.getElementById('admin-novo-dep-parentesco');
        const btnSalvarDep = document.getElementById('btn-admin-salvar-dep');
        const btnCancelarDep = document.getElementById('btn-admin-cancelar-dep');
        const configEl = document.getElementById('admin-familia-participantes-config');
        const btnConfirmar = document.getElementById('btn-admin-confirmar-familia');
        const cotacao = criarCotacaoFamilia(painel, btnConfirmar);

        const servicoPadraoId = dados.servicos.length ? Number(dados.servicos[0].id) : null;
        const barbeiroPadraoId = dados.barbeiros.length ? Number(dados.barbeiros[0].id) : null;
        const mapaDuracaoServico = new Map(
            dados.servicos.map((s) => [Number(s.id), Number(s.duracao_minutos || 30)])
        );

        const state = {
            clienteId: null,
            clienteNome: '',
            dependentes: [],
            selecionados: new Set(['titular']),
            modo: 'sequencia',
            configPorPessoa: new Map(),
            enviando: false,
            reqDepsId: 0,
            carregandoDependentes: false,
        };

        function garantirConfig(chave, idx) {
            if (!state.configPorPessoa.has(chave)) {
                const barbId = dados.barbeiros.length
                    ? Number(dados.barbeiros[idx % dados.barbeiros.length].id)
                    : barbeiroPadraoId;
                state.configPorPessoa.set(chave, {
                    servicos: new Set(servicoPadraoId ? [servicoPadraoId] : []),
                    barbeiro_id: barbId,
                    hora: inputHoraSeq.value || '09:00',
                });
            }
            return state.configPorPessoa.get(chave);
        }

        function obterPessoas() {
            if (!state.clienteId) return [];
            const lista = [
                {
                    chave: 'titular',
                    dependente_id: null,
                    rotulo: `${state.clienteNome} (Titular)`,
                },
            ];
            state.dependentes.forEach((d) => {
                lista.push({
                    chave: `dep_${d.id}`,
                    dependente_id: Number(d.id),
                    rotulo: d.parentesco ? `${d.nome} (${d.parentesco})` : d.nome,
                });
            });
            return lista;
        }

        function obterSelecionadas() {
            return obterPessoas().filter((p) => state.selecionados.has(p.chave));
        }

        function calcularDuracaoPessoa(cfg) {
            let total = 0;
            cfg.servicos.forEach((sid) => {
                total += mapaDuracaoServico.get(sid) || 30;
            });
            return total || 30;
        }

        function atualizarBotao() {
            const selecionadas = obterSelecionadas();
            let ok = !state.carregandoDependentes && Boolean(state.clienteId) && Boolean(inputData.value) && selecionadas.length > 0;
            if (ok && state.modo === 'sequencia') {
                ok = Boolean(selectBarbeiroSeq.value && inputHoraSeq.value);
            }
            if (ok) {
                for (let i = 0; i < selecionadas.length; i += 1) {
                    const cfg = garantirConfig(selecionadas[i].chave, i);
                    if (cfg.servicos.size === 0) { ok = false; break; }
                    if (state.modo === 'livre' && (!cfg.barbeiro_id || !cfg.hora)) { ok = false; break; }
                }
            }
            cotacao?.sincronizar(ok ? montarSelecao(selecionadas) : null, state.modo);
            cotacao?.atualizarBotao(state.enviando);
            btnConfirmar.disabled = !ok || state.enviando;
        }

        function renderPessoas() {
            listaPessoasEl.replaceChildren();
            if (!state.clienteId) {
                listaPessoasEl.appendChild(
                    el('p', 'text-sm text-slate-600', 'Selecione um cliente titular acima para ver e selecionar os dependentes.')
                );
                btnAbrirNovoDep.disabled = true;
                return;
            }
            btnAbrirNovoDep.disabled = false;
            obterPessoas().forEach((pessoa, idx) => {
                const label = el(
                    'label',
                    'flex min-h-[44px] cursor-pointer items-center gap-3 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2'
                );
                const cb = document.createElement('input');
                cb.type = 'checkbox';
                cb.className = 'h-5 w-5 shrink-0 accent-blue-700';
                cb.checked = state.selecionados.has(pessoa.chave);
                cb.setAttribute('data-admin-familia-pessoa', pessoa.chave);
                cb.addEventListener('change', () => {
                    if (cb.checked) {
                        if (state.selecionados.size >= 6) {
                            cb.checked = false;
                            mostrarBanner(erroBox, 'Máximo de 6 pessoas por grupo.');
                            return;
                        }
                        state.selecionados.add(pessoa.chave);
                        garantirConfig(pessoa.chave, idx);
                    } else {
                        state.selecionados.delete(pessoa.chave);
                    }
                    renderConfig();
                    atualizarBotao();
                });
                label.append(cb, el('span', 'min-w-0 break-words text-sm font-medium text-slate-900', pessoa.rotulo));
                listaPessoasEl.appendChild(label);
            });
        }

        function renderConfig() {
            configEl.replaceChildren();
            const selecionadas = obterSelecionadas();
            if (!state.clienteId || !selecionadas.length) return;

            let offsetMin = 0;
            selecionadas.forEach((pessoa, idx) => {
                const cfg = garantirConfig(pessoa.chave, idx);
                const card = el('div', 'rounded-xl border border-zinc-800 bg-zinc-950/70 p-3 space-y-3');
                const horaPrevista = state.modo === 'sequencia'
                    ? somarMinutosHora(inputHoraSeq.value || '09:00', offsetMin)
                    : cfg.hora;
                offsetMin += calcularDuracaoPessoa(cfg);

                const tituloTxt = state.modo === 'sequencia' && horaPrevista
                    ? `${idx + 1}. ${pessoa.rotulo} — previsto às ${horaPrevista}`
                    : `${idx + 1}. ${pessoa.rotulo}`;
                card.appendChild(el('h3', 'text-sm font-bold text-slate-900', tituloTxt));

                if (state.modo === 'livre') {
                    const gridTopo = el('div', 'grid gap-3 sm:grid-cols-2');
                    const barbLbl = el('label', 'block text-xs font-semibold text-slate-700', 'Barbeiro');
                    const selB = document.createElement('select');
                    selB.className = 'mt-1 min-h-[44px] w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-800';
                    dados.barbeiros.forEach((b) => {
                        const opt = document.createElement('option');
                        opt.value = String(b.id);
                        opt.textContent = b.nome;
                        if (Number(b.id) === Number(cfg.barbeiro_id)) opt.selected = true;
                        selB.appendChild(opt);
                    });
                    selB.addEventListener('change', () => {
                        cfg.barbeiro_id = Number(selB.value) || null;
                        atualizarBotao();
                    });
                    barbLbl.appendChild(selB);

                    const horaLbl = el('label', 'block text-xs font-semibold text-slate-700', 'Horário');
                    const inpH = document.createElement('input');
                    inpH.type = 'time';
                    inpH.value = cfg.hora || '09:00';
                    inpH.className = 'mt-1 min-h-[44px] w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-800';
                    inpH.addEventListener('change', () => {
                        cfg.hora = inpH.value;
                        atualizarBotao();
                    });
                    horaLbl.appendChild(inpH);

                    gridTopo.append(barbLbl, horaLbl);
                    card.appendChild(gridTopo);
                }

                const servGrid = el('div', 'grid grid-cols-1 gap-2');
                dados.servicos.forEach((serv) => {
                    const sLbl = el(
                        'label',
                        'flex min-h-[44px] min-w-0 cursor-pointer items-center justify-between gap-2 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs'
                    );
                    const left = el('span', 'flex min-w-0 items-center gap-2');
                    const cb = document.createElement('input');
                    cb.type = 'checkbox';
                    cb.className = 'h-4 w-4 shrink-0 accent-blue-700';
                    cb.checked = cfg.servicos.has(Number(serv.id));
                    cb.addEventListener('change', () => {
                        if (cb.checked) cfg.servicos.add(Number(serv.id));
                        else cfg.servicos.delete(Number(serv.id));
                        if (state.modo === 'sequencia') renderConfig();
                        atualizarBotao();
                    });
                    left.append(cb, el('span', 'min-w-0 break-words font-medium text-slate-800', serv.nome));
                    sLbl.append(left, el('span', 'shrink-0 tabular-nums text-slate-700', `${serv.duracao_minutos}m`));
                    servGrid.appendChild(sLbl);
                });
                card.appendChild(servGrid);
                configEl.appendChild(card);
            });
        }

        async function carregarDependentesCliente(clienteId) {
            const reqId = ++state.reqDepsId;
            state.clienteId = clienteId ? Number(clienteId) : null;
            state.carregandoDependentes = Boolean(state.clienteId);
            state.dependentes = [];
            state.selecionados = new Set(['titular']);
            state.configPorPessoa.clear();
            mostrarBanner(erroBox, '');
            cotacao?.sincronizar(null);
            btnConfirmar.disabled = true;

            if (!state.clienteId) {
                state.clienteNome = '';
                renderPessoas();
                renderConfig();
                atualizarBotao();
                return;
            }

            listaPessoasEl.replaceChildren(el('p', 'text-sm text-slate-500', 'Carregando dependentes...'));
            try {
                const res = await fetch(`/admin/clientes/${state.clienteId}/dependentes`, {
                    headers: { Accept: 'application/json' },
                });
                if (reqId !== state.reqDepsId) return;
                if (sessaoExpiradaResposta(res)) {
                    throw new Error('Sua sessão expirou. Recarregue a página e faça login novamente.');
                }
                const payload = await res.json().catch(() => null);
                if (!res.ok || !payload || !Array.isArray(payload.dependentes)) {
                    throw new Error((payload && payload.detail) || 'Não foi possível carregar os dependentes.');
                }
                state.clienteNome = payload.cliente_nome || '';
                state.dependentes = payload.dependentes;
                garantirConfig('titular', 0);
                renderPessoas();
                renderConfig();
            } catch (err) {
                if (reqId !== state.reqDepsId) return;
                state.clienteId = null;
                state.clienteNome = '';
                mostrarBanner(erroBox, err.message || 'Erro ao carregar dependentes.');
                renderPessoas();
                renderConfig();
            } finally {
                if (reqId === state.reqDepsId) {
                    state.carregandoDependentes = false;
                    atualizarBotao();
                }
            }
        }

        async function salvarDependenteAdmin() {
            if (!state.clienteId) return;
            const nome = (inputDepNome.value || '').trim();
            const parentesco = (inputDepParentesco.value || '').trim();
            if (!nome) {
                mostrarBanner(erroBox, 'Informe o nome do dependente.');
                inputDepNome.focus();
                return;
            }
            mostrarBanner(erroBox, '');
            btnSalvarDep.disabled = true;
            try {
                const res = await fetch(`/admin/clientes/${state.clienteId}/dependentes`, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        Accept: 'application/json',
                    },
                    body: JSON.stringify({ nome, parentesco: parentesco || null }),
                });
                if (sessaoExpiradaResposta(res)) {
                    throw new Error('Sua sessão expirou. Recarregue a página e faça login novamente.');
                }
                const payload = await res.json().catch(() => null);
                if (!res.ok || !payload || payload.ok !== true || !payload.dependente) {
                    throw new Error((payload && (payload.erro || payload.detail)) || 'Não foi possível cadastrar.');
                }
                const dep = payload.dependente;
                state.dependentes.push(dep);
                const chave = `dep_${dep.id}`;
                if (state.selecionados.size < 6) {
                    state.selecionados.add(chave);
                    garantirConfig(chave, state.selecionados.size - 1);
                }
                inputDepNome.value = '';
                inputDepParentesco.value = '';
                boxNovoDep.classList.add('hidden');
                renderPessoas();
                renderConfig();
                atualizarBotao();
            } catch (err) {
                mostrarBanner(erroBox, err.message || 'Erro ao cadastrar dependente.');
            } finally {
                btnSalvarDep.disabled = false;
            }
        }

        function montarSelecao(selecionadas) {
            const participantes = [];
            let offsetMin = 0;
            for (let i = 0; i < selecionadas.length; i += 1) {
                const pessoa = selecionadas[i];
                const cfg = garantirConfig(pessoa.chave, i);
                let hora = cfg.hora;
                let barbeiroId = Number(cfg.barbeiro_id);
                if (state.modo === 'sequencia') {
                    hora = somarMinutosHora(inputHoraSeq.value || '09:00', offsetMin);
                    offsetMin += calcularDuracaoPessoa(cfg);
                    barbeiroId = Number(selectBarbeiroSeq.value);
                }
                if (!hora) return null;
                participantes.push({
                    dependente_id: pessoa.dependente_id,
                    nome_avulso: null,
                    barbeiro_id: barbeiroId,
                    data: inputData.value,
                    hora,
                    servico_ids: Array.from(cfg.servicos),
                });
            }
            return { cliente_id: state.clienteId, participantes };
        }

        async function confirmarAdminGrupo() {
            if (btnConfirmar.disabled) return;
            mostrarBanner(erroBox, '');
            const selecao = montarSelecao(obterSelecionadas());
            if (!selecao) {
                mostrarBanner(erroBox, 'A sequência ultrapassou o fim do dia. Escolha um horário inicial mais cedo.');
                return;
            }
            state.enviando = true;
            atualizarBotao();
            let navegando = false;
            try {
                const destino = await enviarGrupo(
                    selecao, cotacao, '/marcar-horario-grupo/cotacao', '/marcar-horario-grupo',
                    'Sua sessão expirou. Recarregue a página e faça login novamente.',
                    'Não foi possível criar o agendamento em família.',
                );
                if (destino) {
                    navegando = true;
                    window.location.assign(destino);
                }
            } catch (err) {
                mostrarBanner(erroBox, err.message || 'Erro ao salvar agendamento em família.');
            } finally {
                if (!navegando) {
                    state.enviando = false;
                    atualizarBotao();
                }
            }
        }

        btnIndividual.addEventListener('click', () => {
            cotacao?.sincronizar(null);
            atualizarEstadoAlternador(btnIndividual, btnFamilia, true);
            formIndividual.classList.remove('hidden');
            formIndividual.hidden = false;
            painel.classList.add('hidden');
            painel.hidden = true;
        });

        btnFamilia.addEventListener('click', () => {
            atualizarEstadoAlternador(btnFamilia, btnIndividual, true);
            formIndividual.classList.add('hidden');
            formIndividual.hidden = true;
            painel.classList.remove('hidden');
            painel.hidden = false;
            if (!selectCliente.value && selectClienteIndiv && selectClienteIndiv.value) {
                selectCliente.value = selectClienteIndiv.value;
            }
            carregarDependentesCliente(selectCliente.value);
        });

        selectCliente.addEventListener('change', () => {
            carregarDependentesCliente(selectCliente.value);
        });

        [radioSeq, radioLivre].forEach((r) => {
            r.addEventListener('change', () => {
                state.modo = radioLivre.checked ? 'livre' : 'sequencia';
                boxSeq.classList.toggle('hidden', state.modo !== 'sequencia');
                renderConfig();
                atualizarBotao();
            });
        });

        inputHoraSeq.addEventListener('change', () => {
            if (state.modo === 'sequencia') renderConfig();
            atualizarBotao();
        });
        inputData.addEventListener('change', atualizarBotao);
        selectBarbeiroSeq.addEventListener('change', atualizarBotao);

        btnAbrirNovoDep.addEventListener('click', () => {
            boxNovoDep.classList.toggle('hidden');
            if (!boxNovoDep.classList.contains('hidden')) inputDepNome.focus();
        });
        btnCancelarDep.addEventListener('click', () => boxNovoDep.classList.add('hidden'));
        btnSalvarDep.addEventListener('click', salvarDependenteAdmin);
        btnConfirmar.addEventListener('click', confirmarAdminGrupo);
        window.addEventListener('pageshow', () => {
            if (state.enviando) {
                state.enviando = false;
                cotacao?.sincronizar(null);
                atualizarBotao();
            }
        });
    }

    document.addEventListener('DOMContentLoaded', () => {
        initFamiliaCliente();
        initFamiliaAdmin();
    });
})();
