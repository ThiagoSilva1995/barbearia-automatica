(() => {
    const painel = document.querySelector('[data-alerta-status-url]');
    if (!painel) return;

    const campanha = painel.dataset.alertaCampanha;
    const url = painel.dataset.alertaStatusUrl;
    if (!/^[\da-f]{8}-(?:[\da-f]{4}-){3}[\da-f]{12}$/i.test(campanha)
        || url !== `/admin/promocoes/avisos/${campanha}/status`) return;

    const andamento = painel.querySelector('[data-alerta-andamento]');
    const erro = painel.querySelector('[data-alerta-status-erro]');
    const contadores = Array.from(painel.querySelectorAll('[data-alerta-quantidade]'));
    const estados = new Map([
        ['em_fila', 'Em fila'], ['sem_aviso', 'Sem aviso'], ['concluida', 'Concluída'],
        ['concluida_com_ocorrencias', 'Concluída com ocorrências'],
    ]);
    const estadosV2 = new Map([
        ['agendado_para_depois', 'Aviso agendado para depois'],
        ['pausada', 'Programação pausada'],
        ['desativada', 'Ativado sem aviso'],
        ['encerrada', 'Programação encerrada'],
        ['sem_aviso', 'Ativado sem aviso'],
        ['em_fila', 'Em fila'],
        ['concluida', 'Concluída'],
        ['concluida_com_ocorrencias', 'Concluída com ocorrências'],
    ]);
    const textosAusenciaV2 = {
        pausada: 'Programação pausada.',
        desativada: 'Avisos desativados.',
        encerrada: 'Programação encerrada.',
    };
    let acompanhando = true;
    let visivel = false;
    let temporizador;
    let consulta;

    function criarTimeSeguro(instante, fuso) {
        if (typeof instante !== 'string' || !/(?:Z|[+-]\d{2}:\d{2})$/.test(instante)) return null;
        const data = new Date(instante);
        if (Number.isNaN(data.getTime())) return null;
        const elemento = document.createElement('time');
        elemento.dateTime = instante;
        const fusoValido = typeof fuso === 'string' && fuso ? fuso : 'America/Sao_Paulo';
        elemento.dataset.avisoFuso = fusoValido;
        try {
            elemento.textContent = new Intl.DateTimeFormat('pt-BR', {
                dateStyle: 'short', timeStyle: 'short', timeZone: fusoValido,
            }).format(data);
        } catch (erroFuso) {
            if (!(erroFuso instanceof RangeError)) throw erroFuso;
            elemento.textContent = instante;
        }
        return elemento;
    }

    function agendar() {
        clearTimeout(temporizador);
        if (acompanhando && visivel && !consulta && document.visibilityState === 'visible') {
            temporizador = setTimeout(atualizar, 5000);
        }
    }

    function interromper() {
        clearTimeout(temporizador);
        consulta?.abort();
        consulta = null;
    }

    async function atualizar() {
        if (!visivel || document.visibilityState !== 'visible') return;
        const atual = new AbortController();
        consulta = atual;

        try {
            const resposta = await fetch(url, {
                headers: { Accept: 'application/json' }, signal: atual.signal,
                cache: 'no-store', mode: 'same-origin', redirect: 'error',
            });
            if (!resposta.ok) throw new Error('Status indisponível');
            const dados = await resposta.json();
            if (consulta !== atual) return;

            const quantidades = contadores.map(campo => dados.quantidades?.[campo.dataset.alertaQuantidade]);
            if (dados.campanha_id !== campanha || !estados.has(dados.estado)
                || quantidades.some(valor => !Number.isSafeInteger(valor) || valor < 0)) {
                throw new Error('Status inválido');
            }

            contadores.forEach((campo, indice) => {
                const valor = String(quantidades[indice]);
                if (campo.textContent !== valor) campo.textContent = valor;
            });
            const rotulo = dados.politica_versao === 2 && estadosV2.has(dados.estado_programacao)
                ? estadosV2.get(dados.estado_programacao)
                : estados.get(dados.estado);
            if (andamento && andamento.textContent !== rotulo) andamento.textContent = rotulo;
            if (dados.politica_versao === 2 && typeof dados.estado_programacao === 'string') {
                painel.dataset.alertaEstadoProgramacao = dados.estado_programacao;
            }
            const proximoCampo = painel.querySelector('[data-alerta-proximo-aviso]');
            if (dados.politica_versao === 2 && proximoCampo) {
                if (typeof dados.proximo_aviso_em === 'string' && dados.proximo_aviso_em) {
                    const timeEl = criarTimeSeguro(dados.proximo_aviso_em, dados.avisos_agenda?.fuso);
                    if (timeEl) proximoCampo.replaceChildren(timeEl);
                } else {
                    proximoCampo.textContent = textosAusenciaV2[dados.estado_agenda] || 'Sem próximo aviso programado.';
                }
            }
            acompanhando = dados.estado === 'em_fila';
        } catch {
            if (consulta !== atual) return;
            erro.hidden = false;
            acompanhando = false;
        } finally {
            if (consulta === atual) {
                consulta = null;
                agendar();
            }
        }
    }

    function atualizarVisibilidade() {
        if (visivel && document.visibilityState === 'visible') agendar();
        else interromper();
    }

    new IntersectionObserver(([entrada]) => {
        visivel = entrada.isIntersecting;
        atualizarVisibilidade();
    }).observe(painel);
    document.addEventListener('visibilitychange', atualizarVisibilidade);
    window.addEventListener('pagehide', interromper);
    window.addEventListener('pageshow', atualizarVisibilidade);
})();
