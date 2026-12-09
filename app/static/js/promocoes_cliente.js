const numeroBR = new Intl.NumberFormat('pt-BR');

function formatarCentavos(centavos) {
    const valor = BigInt(centavos);
    return `R$ ${numeroBR.format(valor / 100n)},${String(valor % 100n).padStart(2, '0')}`;
}

function lerCentavos(valor) {
    if (typeof valor !== 'string' || !/^\d+\.\d{2}$/.test(valor)) {
        throw new Error('Valor monetário inválido');
    }
    return BigInt(valor.replace('.', ''));
}

function chaveSelecao({ data, cliente, barbeiro, hora, servicos, filaId }) {
    if (filaId) return filaId;
    return JSON.stringify([data, String(cliente ?? ''), String(barbeiro), hora?.slice(0, 5) || '',
        servicos.map(String).sort()]);
}

function lerDestino(valor) {
    if (typeof valor !== 'string' || !valor.startsWith('/') || valor.startsWith('//') || valor.includes('\\')) {
        throw new Error('Destino inválido');
    }
    const destino = new URL(valor, window.location.origin);
    if (destino.origin !== window.location.origin) throw new Error('Destino inválido');
    return destino.href;
}

function lerCotacao(cotacao, selecao, agendamentoId) {
    const selecaoConfere = selecao.filaId
        ? String(cotacao.fila_id) === selecao.filaId && cotacao.agendamento_id > 0 && cotacao.estimativa === false
        : cotacao.fila_id === null && String(cotacao.agendamento_id ?? '') === agendamentoId
            && cotacao.estimativa === !selecao.hora
            && chaveSelecao({ ...cotacao.selecao, cliente: selecao.cliente === undefined ? undefined : cotacao.selecao.cliente,
                servicos: cotacao.selecao.servico }) === chaveSelecao(selecao);
    if (cotacao.moeda !== 'BRL' || !selecaoConfere || !Array.isArray(cotacao.aplicacoes)) {
        throw new Error('Cotação incompatível com a seleção');
    }
    const normal = lerCentavos(cotacao.bruto);
    const total = lerCentavos(cotacao.liquido);
    const economia = lerCentavos(cotacao.desconto);
    const token = cotacao.cotacao_token;
    if (normal - total !== economia
        || (!cotacao.estimativa && (typeof token !== 'string' || !token))
        || (cotacao.estimativa && token !== null)) {
        throw new Error('Cotação incompleta');
    }
    return { normal, total, economia, token, estimativa: cotacao.estimativa, garantiaPreservada: cotacao.garantia_preservada,
        ofertas: cotacao.aplicacoes };
}

function iniciarPromocoes(painel) {
    const formulario = painel.closest('form');
    const grade = formulario.querySelector('[data-grade-horarios], #container-horarios, #edicao-grade-horarios');
    const admin = painel.dataset.contexto === 'admin';
    const aceiteNaConfirmacao = painel.dataset.contexto === 'cliente';
    const filaId = painel.dataset.filaId;
    const agendamentoId = painel.dataset.agendamentoId || '';
    const seletorHorarios = 'input[type="radio"][name="hora"]:checked';
    const seletorServicos = 'input[name="servico"]';
    const campos = formulario.elements;
    const valorInicial = campo => Array.from(campo.options).find(opcao => opcao.defaultSelected)?.value;
    let origem = agendamentoId ? chaveSelecao({
        data: campos.data.defaultValue,
        cliente: admin ? valorInicial(campos.cliente) : undefined,
        barbeiro: valorInicial(campos.barbeiro),
        hora: admin ? grade.dataset.horaAtual : formulario.dataset.horaAtual,
        servicos: Array.from(formulario.querySelectorAll(seletorServicos))
            .filter(campo => campo.defaultChecked).map(campo => campo.value)
    }) : null;
    const elemento = nome => painel.querySelector(`[data-promocoes-${nome}]`);
    const status = elemento('status');
    const valores = elemento('valores');
    const vitrine = elemento('vitrine');
    const ofertas = elemento('ofertas');
    const aceitar = elemento('aceitar');
    const repetir = elemento('repetir');
    const entrar = elemento('entrar');
    let chaveAtual;
    let consultaAtual;
    let cotacaoAtual;
    let aceite;
    let exigeNovoAceite = false;
    let enviando = false;

    function mostrarSessaoExpirada() {
        status.textContent = 'Sua sessão expirou. Entre novamente para continuar.';
        entrar.hidden = false;
    }

    function selecaoAtual() {
        if (filaId) return { filaId };
        let hora;
        if (admin) {
            const manual = campos.hora_manual;
            hora = !agendamentoId && manual && !manual.disabled && manual.value
                || (!campos.hora.disabled ? campos.hora.value : '');
        } else {
            hora = grade.querySelector(seletorHorarios)?.value || '';
        }
        return {
            data: campos.data.value,
            cliente: admin ? campos.cliente.value : undefined,
            barbeiro: campos.barbeiro.value,
            hora,
            servicos: Array.from(formulario.querySelectorAll(`${seletorServicos}:checked`), campo => campo.value)
        };
    }

    function mostrarCotacao(cotacao, selecao) {
        const { normal, total, economia, estimativa, garantiaPreservada } = cotacao;
        const mesmaReserva = origem === chaveSelecao(selecao);
        elemento('normal').textContent = formatarCentavos(normal);
        elemento('rotulo-total').textContent = garantiaPreservada ? 'Preço garantido'
            : economia ? 'Preço promocional' : 'Total dos serviços';
        elemento('total').textContent = formatarCentavos(total);
        elemento('economia').textContent = formatarCentavos(economia);
        ofertas.replaceChildren(...cotacao.ofertas.map(oferta => {
            const item = document.createElement('li');
            item.textContent = oferta.tipo_alvo === 'COMBO' ? `Combo: ${oferta.titulo}` : oferta.titulo;
            return item;
        }));
        vitrine.hidden = cotacao.ofertas.length === 0;
        valores.hidden = false;
        if (aceitar) {
            aceitar.hidden = !cotacao.token || mesmaReserva;
            aceitar.textContent = exigeNovoAceite ? 'Aceitar o novo valor' : 'Aceitar este valor';
        }
        if (garantiaPreservada && !filaId) {
            status.textContent = 'Preço confirmado na reserva atual. A mesma seleção mantém a garantia.';
        } else if (mesmaReserva) {
            status.textContent = 'Estimativa para a seleção atual. A reserva pode ser mantida sem novo aceite.';
        } else if (estimativa) {
            status.textContent = aceiteNaConfirmacao
                ? 'Estimativa de preço. Escolha um horário para consultar o valor final.'
                : 'Estimativa de preço. Escolha um horário válido para aceitar o valor.';
        } else if (aceiteNaConfirmacao) {
            status.textContent = exigeNovoAceite
                ? 'A cotação mudou. Confira o valor atualizado e clique novamente no botão final para confirmar.'
                : 'Confira o valor. Ao confirmar, você aceita o preço exibido.';
        } else {
            status.textContent = exigeNovoAceite
                ? 'A cotação anterior perdeu a validade. Confira e aceite o novo valor.'
                : 'Cotação disponível. Confira e aceite o valor para esta seleção.';
        }
    }

    async function atualizarCotacao(forcar = false) {
        const selecao = selecaoAtual();
        const chave = chaveSelecao(selecao);
        if (!forcar && chave === chaveAtual) return;
        chaveAtual = chave;
        consultaAtual?.abort();
        exigeNovoAceite ||= Boolean(aceite);
        cotacaoAtual = null;
        aceite = null;
        valores.hidden = true;
        valores.setAttribute('aria-busy', 'false');
        if (aceitar) aceitar.hidden = true;
        repetir.hidden = entrar.hidden = true;

        if (!filaId && (!campos.data.validity.valid || !selecao.data || !selecao.barbeiro
            || !selecao.servicos.length || (admin && !selecao.cliente))) {
            status.textContent = admin
                ? 'Escolha o cliente, a data, o profissional e os serviços para consultar os preços.'
                : 'Escolha a data, o profissional e os serviços para consultar os preços.';
            return;
        }

        const consulta = new AbortController();
        consultaAtual = consulta;
        const respostaAtual = () => !consulta.signal.aborted && chave === chaveSelecao(selecaoAtual());
        valores.setAttribute('aria-busy', 'true');
        status.textContent = 'Consultando preços…';
        try {
            const endpoint = admin ? '/api/agendamentos/promocoes/cotacao' : '/cliente/promocoes-aplicaveis';
            const parametros = new URLSearchParams();
            if (filaId) {
                parametros.set('fila_id', filaId);
            } else {
                parametros.set('data', selecao.data);
                parametros.set('barbeiro', selecao.barbeiro);
                selecao.servicos.forEach(id => parametros.append('servico', id));
                if (admin) parametros.set('cliente', selecao.cliente);
                if (selecao.hora) parametros.set('hora', selecao.hora);
                if (agendamentoId) parametros.set('agendamento_id', agendamentoId);
            }
            const resposta = await fetch(`${endpoint}?${parametros}`, {
                credentials: 'same-origin', cache: 'no-store', signal: consulta.signal
            });
            if (!resposta.ok) throw { status: resposta.status };
            const dados = await resposta.json();
            if (!respostaAtual()) return;
            const cotacao = lerCotacao(dados, selecao, agendamentoId);
            cotacaoAtual = cotacao;
            mostrarCotacao(cotacao, selecao);
        } catch (erro) {
            if (!respostaAtual()) return;
            if (erro?.status === 401) {
                mostrarSessaoExpirada();
            } else if (filaId && erro?.status === 409) {
                status.textContent = 'Esta oferta já foi respondida ou expirou.';
            } else {
                status.textContent = erro?.status === 404
                    ? 'Preço indisponível para esta seleção. Confira os serviços ou tente novamente.'
                    : 'Não foi possível consultar os preços. Tente novamente.';
                repetir.hidden = false;
            }
        } finally {
            if (respostaAtual()) valores.setAttribute('aria-busy', 'false');
        }
    }

    function mudouCampo(evento) {
        if (evento.target.matches('[name="data"], [name="cliente"], [name="barbeiro"], [name="hora"], [name="hora_manual"], [name="servico"]')) {
            atualizarCotacao();
        }
    }

    if (grade) {
        formulario.addEventListener('input', mudouCampo);
        formulario.addEventListener('change', mudouCampo);
        new MutationObserver(() => atualizarCotacao()).observe(grade, {
            childList: true, subtree: true, attributeFilter: ['aria-checked', 'disabled']
        });
    }
    window.addEventListener('pageshow', evento => {
        if (evento.persisted) atualizarCotacao(true);
    });

    repetir.addEventListener('click', () => {
        status.focus();
        atualizarCotacao(true);
    });
    aceitar?.addEventListener('click', () => {
        const selecao = selecaoAtual();
        if (chaveAtual !== chaveSelecao(selecao)) {
            atualizarCotacao();
            return;
        }
        if (aceitar.hidden || !cotacaoAtual?.token) return;
        aceite = cotacaoAtual.token;
        exigeNovoAceite = false;
        status.textContent = filaId
            ? 'Valor aceito. Confirme o horário para concluir a remarcação.'
            : 'Valor aceito nesta seleção. Confirme o agendamento para salvar.';
        status.focus();
        aceitar.hidden = true;
    });

    formulario.addEventListener('submit', async evento => {
        if (evento.defaultPrevented) return;
        const selecao = selecaoAtual();
        const chave = chaveSelecao(selecao);
        evento.preventDefault();
        evento.stopPropagation();
        if (enviando) return;
        const mesmaReserva = origem === chave;
        const token = chaveAtual === chave ? (aceiteNaConfirmacao ? cotacaoAtual?.token : aceite) : null;
        if (!mesmaReserva && !token) {
            if (chaveAtual !== chave) atualizarCotacao();
            if (aceitar && !aceitar.hidden) aceitar.focus();
            else status.focus();
            return;
        }

        const dados = new URLSearchParams(new FormData(formulario));
        if (!mesmaReserva) {
            dados.set('promocoes_cotacao', token);
            dados.set('promocoes_aceite', '1');
        }
        enviando = true;
        let navegando = false;
        formulario.setAttribute('aria-busy', 'true');
        status.textContent = 'Confirmando agendamento…';
        try {
            const resposta = await fetch(formulario.action, {
                method: 'POST', body: dados, mode: 'same-origin', credentials: 'same-origin', cache: 'no-store',
                redirect: 'error', headers: { 'X-Promocoes-Resposta': 'destino-v1' }
            });
            if (resposta.status === 200) {
                const { codigo, destino } = await resposta.json();
                if (codigo !== 'navegar') throw new Error('Resposta de confirmação inesperada');
                window.location.assign(lerDestino(destino));
                navegando = true;
                return;
            }
            if (resposta.status === 401) {
                consultaAtual?.abort();
                valores.setAttribute('aria-busy', 'false');
                cotacaoAtual = aceite = null;
                if (aceitar) aceitar.hidden = true;
                valores.hidden = repetir.hidden = true;
                mostrarSessaoExpirada();
                status.focus();
                return;
            }
            if (resposta.status === 409) {
                const erro = await resposta.json();
                if (erro.codigo === 'cotacao_desatualizada') {
                    if (chaveSelecao(selecaoAtual()) !== chave) return;
                    consultaAtual?.abort();
                    valores.setAttribute('aria-busy', 'false');
                    exigeNovoAceite = true;
                    aceite = null;
                    cotacaoAtual = lerCotacao(erro.cotacao, selecao, agendamentoId);
                    if (mesmaReserva) origem = null;
                    mostrarCotacao(cotacaoAtual, selecao);
                    status.focus();
                    return;
                }
                if (filaId && erro.detail === 'Oferta expirada.') {
                    aceite = null;
                    cotacaoAtual = null;
                    valores.hidden = aceitar.hidden = true;
                    status.textContent = 'Esta oferta expirou. Confira seus agendamentos.';
                    status.focus();
                    return;
                }
            }
            throw new Error('Falha na confirmação');
        } catch {
            if (chaveSelecao(selecaoAtual()) !== chave) return;
            aceite = null;
            cotacaoAtual = null;
            if (aceitar) aceitar.hidden = true;
            valores.hidden = true;
            repetir.hidden = false;
            status.textContent = admin
                ? 'Não foi possível confirmar o resultado. Confira a Agenda antes de tentar novamente.'
                : 'Não foi possível confirmar o resultado. Confira em Meus agendamentos antes de tentar novamente.';
            status.focus();
        } finally {
            if (!navegando) {
                enviando = false;
                formulario.removeAttribute('aria-busy');
            }
        }
    });

    atualizarCotacao();
}

document.addEventListener('DOMContentLoaded', () => {
    const painel = document.querySelector('[data-promocoes-cliente]');
    if (painel) iniciarPromocoes(painel);
}, { once: true });
