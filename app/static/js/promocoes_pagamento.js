const numeroBR = new Intl.NumberFormat('pt-BR');

function centavos(valor) {
    if (typeof valor !== 'string' || !/^\d+\.\d{2}$/.test(valor)) throw new Error('Valor monetário inválido');
    return BigInt(valor.replace('.', ''));
}

function reais(valor) {
    return 'R$ ' + numeroBR.format(valor / 100n) + ',' + String(valor % 100n).padStart(2, '0');
}

function lerCotacao(dados, selecao, agendamentoId) {
    if (dados?.moeda !== 'BRL' || String(dados.agendamento_id) !== agendamentoId
        || dados.retirada_garantia !== selecao.retirar || typeof dados.caixa_cotacao !== 'string'
        || !dados.caixa_cotacao || !Array.isArray(dados.itens) || !Array.isArray(dados.aplicacoes)) {
        throw new Error('Cotação inválida');
    }

    const selecionados = new Map(selecao.servicos.map(id => ['SERVICO:' + id, 1]));
    Object.entries(selecao.produtos).forEach(([id, qtd]) => selecionados.set('PRODUTO:' + id, qtd));
    const grupos = { SERVICO: 0n, PRODUTO: 0n };
    for (const item of dados.itens) {
        const chave = item.tipo + ':' + item.id;
        if (!selecionados.has(chave) || selecionados.get(chave) !== item.quantidade) {
            throw new Error('Itens da cotação divergentes');
        }
        selecionados.delete(chave);
        grupos[item.tipo] += centavos(item.bruto);
    }

    const subtotal = centavos(dados.bruto);
    const desconto = centavos(dados.desconto);
    const total = centavos(dados.liquido);
    if (selecionados.size || grupos.SERVICO + grupos.PRODUTO !== subtotal || subtotal - desconto !== total) {
        throw new Error('Totais da cotação divergentes');
    }
    return {
        servicos: grupos.SERVICO, produtos: grupos.PRODUTO, subtotal, desconto, total,
        garantia: dados.garantia ? centavos(dados.garantia.liquido_reservado) : null,
        aplicada: dados.aplicacoes.some(oferta => oferta.origem === 'GARANTIDA'),
        retirada: dados.retirada_garantia, podeRetirar: dados.pode_retirar_garantia === true,
        token: dados.caixa_cotacao
    };
}

function lerDestino(valor) {
    if (typeof valor !== 'string' || !valor.startsWith('/') || valor.startsWith('//') || valor.includes('\\')) {
        throw new Error('Destino inválido');
    }
    const destino = new URL(valor, window.location.origin);
    if (destino.origin !== window.location.origin) throw new Error('Destino inválido');
    return destino.href;
}

function montarCaixa(painel) {
    const formulario = painel.closest('form');
    const agendamentoId = painel.dataset.promocoesPagamento;
    const localizar = nome => painel.querySelector('[data-pagamento-' + nome + ']');
    const status = localizar('status');
    const repetir = localizar('repetir');
    const entrar = localizar('entrar');
    const garantia = localizar('garantia');
    const retirada = localizar('retirada');
    const retirar = painel.querySelector('#pagamento-retirar-garantia');
    const motivo = painel.querySelector('#pagamento-motivo-retirada');
    const valores = localizar('valores');
    const aceitar = localizar('aceitar');
    const confirmar = painel.querySelector('button[type="submit"]');
    const idsProdutos = Array.from(formulario.querySelectorAll('[name="produto_id"]'), campo => campo.value);
    const quantidades = Array.from(formulario.querySelectorAll('.produto-qtd'));
    const camposValor = {
        servicos: painel.querySelector('#total-servicos'),
        produtos: painel.querySelector('#total-produtos'),
        subtotal: localizar('subtotal'),
        desconto: localizar('desconto'),
        total: painel.querySelector('#total-geral')
    };
    let consultaAtual;
    let timer;
    let chaveAtual;
    let cotacaoAtual;
    let aceite;
    let revalidar = false;
    let enviando = false;

    function selecaoAtual() {
        return {
            servicos: Array.from(formulario.querySelectorAll('.servico-check:checked'), campo => campo.value),
            produtos: Object.fromEntries(quantidades.map((campo, indice) => [idsProdutos[indice], campo.valueAsNumber])
                .filter(([, quantidade]) => quantidade > 0)),
            retirar: Boolean(retirar?.checked),
            motivo: retirar?.checked ? motivo.value.trim() : ''
        };
    }

    function validarMotivo(selecao) {
        let erro = '';
        if (selecao.retirar) {
            if (!selecao.motivo) erro = 'Informe o motivo da retirada.';
            else if (Array.from(selecao.motivo).length > 500) erro = 'O motivo deve ter até 500 caracteres.';
        }
        if (motivo) {
            localizar('motivo').hidden = !selecao.retirar;
            motivo.required = selecao.retirar;
            motivo.setCustomValidity(erro);
            motivo.setAttribute('aria-invalid', String(Boolean(erro)));
        }
        return erro;
    }

    function atualizarBotoes() {
        aceitar.hidden = enviando || !cotacaoAtual || Boolean(aceite);
        aceitar.textContent = revalidar ? 'Aceitar novos valores' : 'Aceitar valores';
        confirmar.disabled = enviando || !aceite;
    }

    function limparCotacao() {
        clearTimeout(timer);
        consultaAtual?.abort();
        revalidar ||= Boolean(aceite);
        cotacaoAtual = aceite = null;
        valores.setAttribute('aria-busy', 'false');
        repetir.hidden = garantia.hidden = entrar.hidden = true;
        for (const campo of Object.values(camposValor)) campo.textContent = '—';
        atualizarBotoes();
    }

    function mostrarCotacao(cotacao, chave) {
        cotacaoAtual = { chave, token: cotacao.token };
        for (const [nome, campo] of Object.entries(camposValor)) {
            const valor = cotacao[nome];
            campo.textContent = nome === 'desconto' && valor ? '− ' + reais(valor) : reais(valor);
        }

        const temGarantia = cotacao.garantia !== null;
        garantia.hidden = !temGarantia;
        if (retirada) retirada.hidden = !temGarantia || !cotacao.podeRetirar;
        if (temGarantia) {
            localizar('oferta').textContent = reais(cotacao.garantia) + ' na reserva';
            localizar('situacao-garantia').textContent = cotacao.retirada ? 'Garantia retirada neste cálculo.'
                : cotacao.aplicada ? 'Garantia aplicada neste cálculo.'
                    : 'Garantia preservada. O total considera as ofertas aplicáveis.';
        }
        status.textContent = revalidar ? 'Os valores foram atualizados. Confira e aceite novamente.'
            : 'Confira e aceite os valores para confirmar o pagamento.';
        atualizarBotoes();
    }

    function erroHttp(resposta, dados) {
        limparCotacao();
        if (resposta.status === 401) {
            entrar.hidden = false;
            status.textContent = 'Sua sessão expirou. Entre novamente para continuar.';
        } else if (resposta.status === 403) {
            if (retirar) {
                retirar.checked = false;
                motivo.value = '';
                retirada.hidden = true;
                validarMotivo(selecaoAtual());
            }
            status.textContent = dados?.codigo === 'retirada_garantia_negada'
                ? 'Seu perfil não pode retirar a garantia. Atualize os valores para continuar.'
                : 'Seu perfil não tem permissão para concluir esta operação.';
            repetir.hidden = false;
        } else {
            status.textContent = resposta.status === 422 && typeof dados?.detail === 'string'
                ? dados.detail : 'Não foi possível atualizar os valores. Tente novamente.';
            repetir.hidden = false;
        }
    }

    async function consultar(selecao, chave) {
        const consulta = new AbortController();
        consultaAtual = consulta;
        const aindaAtual = () => !consulta.signal.aborted && chave === JSON.stringify(selecaoAtual());
        const parametros = new URLSearchParams({
            servicos_explicitos: '1',
            produtos_qtd: JSON.stringify(selecao.produtos), retirada_garantia: selecao.retirar ? '1' : '0'
        });
        selecao.servicos.forEach(id => parametros.append('servico_ids', id));
        if (selecao.retirar) parametros.set('motivo_retirada', selecao.motivo);
        try {
            const resposta = await fetch('/api/agendamentos/' + agendamentoId + '/promocoes-caixa?' + parametros, {
                credentials: 'same-origin', cache: 'no-store', redirect: 'error', signal: consulta.signal
            });
            const dados = await resposta.json().catch(() => null);
            if (!aindaAtual()) return;
            if (!resposta.ok) {
                erroHttp(resposta, dados);
                return;
            }
            mostrarCotacao(lerCotacao(dados, selecao, agendamentoId), chave);
        } catch {
            if (!aindaAtual()) return;
            status.textContent = 'Não foi possível atualizar os valores. Tente novamente.';
            repetir.hidden = false;
        } finally {
            if (aindaAtual()) valores.setAttribute('aria-busy', 'false');
        }
    }

    function atualizarResumo({ forcar = false, atraso = 0 } = {}) {
        const selecao = selecaoAtual();
        const produtosValidos = quantidades.every(campo => campo.value !== '' && campo.validity.valid);
        const chave = JSON.stringify(selecao);
        const chaveComValidade = JSON.stringify([chave, produtosValidos]);
        if (!forcar && chaveComValidade === chaveAtual) return;
        chaveAtual = chaveComValidade;
        limparCotacao();

        const erroMotivo = validarMotivo(selecao);
        if (!produtosValidos || erroMotivo) {
            status.textContent = erroMotivo || 'Informe quantidades inteiras entre zero e o estoque disponível.';
            return;
        }
        valores.setAttribute('aria-busy', 'true');
        status.textContent = 'Atualizando os valores…';
        if (atraso) timer = setTimeout(() => consultar(selecao, chave), atraso);
        else consultar(selecao, chave);
    }

    formulario.addEventListener('change', evento => {
        if (evento.target === retirar || evento.target.matches('.servico-check, .produto-qtd')) atualizarResumo();
    });
    formulario.addEventListener('input', evento => {
        if (evento.target === motivo) atualizarResumo({ atraso: 350 });
        if (evento.target.matches('.produto-qtd')) atualizarResumo();
    });
    window.addEventListener('pageshow', evento => {
        if (evento.persisted) atualizarResumo({ forcar: true });
    });

    repetir.addEventListener('click', () => {
        status.focus();
        atualizarResumo({ forcar: true });
    });
    aceitar.addEventListener('click', () => {
        if (!cotacaoAtual || enviando) return;
        if (cotacaoAtual.chave !== JSON.stringify(selecaoAtual())) {
            atualizarResumo();
            return;
        }
        aceite = cotacaoAtual;
        revalidar = false;
        status.textContent = 'Valores aceitos. Confirme para registrar o pagamento.';
        atualizarBotoes();
        confirmar.focus();
    });

    formulario.addEventListener('submit', async evento => {
        evento.preventDefault();
        evento.stopPropagation();
        if (enviando) return;
        const selecao = selecaoAtual();
        const chave = JSON.stringify(selecao);
        if (aceite?.chave !== chave) {
            atualizarResumo();
            (aceitar.hidden ? status : aceitar).focus();
            return;
        }

        const corpo = new URLSearchParams(new FormData(formulario));
        corpo.set('caixa_cotacao', aceite.token);
        corpo.set('caixa_aceite', '1');
        corpo.set('retirada_garantia', selecao.retirar ? '1' : '0');
        if (selecao.retirar) corpo.set('motivo_retirada', selecao.motivo);
        enviando = true;
        let navegando = false;
        atualizarBotoes();
        status.textContent = 'Registrando o pagamento…';
        try {
            const resposta = await fetch(formulario.action, {
                method: 'POST', body: corpo, redirect: 'error', credentials: 'same-origin', mode: 'same-origin',
                cache: 'no-store', headers: { 'X-Promocoes-Resposta': 'destino-v1' }
            });
            const dados = await resposta.json().catch(() => null);
            if (resposta.status === 200 && dados?.codigo === 'navegar') {
                window.location.assign(lerDestino(dados.destino));
                navegando = true;
                return;
            }
            if (resposta.status === 401 || resposta.status === 403) {
                erroHttp(resposta, dados);
                status.focus();
                return;
            }
            if (chave !== JSON.stringify(selecaoAtual())) return;
            if (resposta.status === 409 && dados?.codigo === 'cotacao_caixa_desatualizada') {
                limparCotacao();
                revalidar = true;
                mostrarCotacao(lerCotacao(dados.cotacao, selecao, agendamentoId), chave);
                status.focus();
                return;
            }
            throw new Error('Retorno inesperado no caixa');
        } catch {
            if (chave !== JSON.stringify(selecaoAtual())) return;
            limparCotacao();
            status.textContent = 'Não foi possível confirmar o resultado. Confira a Agenda antes de tentar novamente.';
            repetir.hidden = false;
            status.focus();
        } finally {
            if (!navegando) {
                enviando = false;
                atualizarBotoes();
            }
        }
    });

    atualizarResumo();
}

const painel = document.querySelector('[data-promocoes-pagamento]');
if (painel) montarCaixa(painel);
