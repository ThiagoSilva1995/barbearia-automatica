(() => {
    const painel = document.querySelector('[data-grade-horarios]');
    if (!painel) return;

    const localizar = sufixo => document.getElementById(`${painel.dataset.gradeHorarios}-${sufixo}`);
    const { agendamentoId, horaAtual } = painel.dataset;
    const hora = localizar('hora');
    const formulario = hora.form;
    const data = localizar('data');
    const barbeiro = localizar('barbeiro');
    const opcoes = localizar('horarios-opcoes');
    const periodo = localizar('periodo');
    const grade = localizar('grade-horarios');
    const status = localizar('horarios-status');
    const repetir = localizar('horarios-repetir');
    const entrar = localizar('horarios-entrar');
    const selecao = localizar('hora-selecionada');
    const confirmar = formulario.querySelector('button[type="submit"]');
    const periodos = ['Madrugada', 'Manhã', 'Tarde', 'Noite'];
    let horarios = [];
    let consultaAtual;
    let horaPreferida = horaAtual || '';

    function indicePeriodo(vaga) {
        return Math.floor(Number(vaga.slice(0, 2)) / 6);
    }

    function definirHora(valor) {
        if (agendamentoId) horaPreferida = valor;
        hora.value = valor;
        hora.disabled = false;
        confirmar.disabled = false;
        selecao.textContent = `Horário selecionado: ${valor}`;
    }

    function selecionarHorario(botao) {
        const anterior = grade.querySelector('[aria-checked="true"]');
        if (anterior) anterior.setAttribute('aria-checked', 'false');
        (anterior || grade.firstElementChild).tabIndex = -1;
        botao.setAttribute('aria-checked', 'true');
        botao.tabIndex = 0;
        definirHora(botao.value);
    }

    function renderizarGrade() {
        const vagas = horarios[Number(periodo.value)];
        const temSelecionado = vagas.includes(hora.value);
        grade.replaceChildren(...vagas.map((vaga, indice) => {
            const botao = document.createElement('button');
            botao.type = 'button';
            botao.value = vaga;
            botao.textContent = vaga;
            botao.className = 'min-h-[44px] rounded-lg border border-slate-300 bg-slate-50 px-1 text-sm font-semibold tabular-nums text-slate-800 hover:border-blue-500 aria-checked:border-blue-700 aria-checked:bg-blue-700 aria-checked:text-white focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700';
            botao.setAttribute('role', 'radio');
            const selecionado = vaga === hora.value;
            botao.setAttribute('aria-checked', String(selecionado));
            botao.tabIndex = selecionado || (!temSelecionado && indice === 0) ? 0 : -1;
            return botao;
        }));
    }

    async function atualizarHorarios() {
        consultaAtual?.abort();
        hora.replaceChildren(new Option('Selecione um horário', ''));
        hora.disabled = true;
        confirmar.disabled = true;
        selecao.textContent = '';
        opcoes.hidden = true;
        repetir.hidden = true;
        entrar.hidden = true;

        const servicos = formulario.querySelectorAll('input[name="servico"]:checked');
        if (!data.value || !barbeiro.value || (!agendamentoId && servicos.length === 0)) {
            status.textContent = agendamentoId
                ? 'Escolha a data e o barbeiro para ver as vagas.'
                : 'Escolha a data, o barbeiro e pelo menos um serviço para ver as vagas.';
            return;
        }

        const consulta = new AbortController();
        consultaAtual = consulta;
        const parametros = new URLSearchParams({ data: data.value, barbeiro_id: barbeiro.value });
        if (agendamentoId) parametros.set('agendamento_id', agendamentoId);
        servicos.forEach(servico => parametros.append('servico_ids', servico.value));
        status.textContent = 'Consultando horários disponíveis…';

        try {
            const resposta = await fetch(`/api/agendamentos/horarios-disponiveis?${parametros}`, {
                signal: consulta.signal
            });
            if (consulta.signal.aborted) return;
            if (resposta.status === 401) {
                status.textContent = 'Sua sessão expirou. Entre novamente para consultar os horários.';
                entrar.hidden = false;
                return;
            }
            if (resposta.status === 404) {
                status.textContent = agendamentoId
                    ? 'Agendamento, barbeiro ou serviço não encontrado. Confira a seleção ou volte à agenda.'
                    : 'Confira a data, o barbeiro e os serviços selecionados.';
                return;
            }
            if (resposta.status === 409) {
                status.textContent = 'Este agendamento já está pago. Volte à agenda.';
                return;
            }
            if (resposta.status === 422) {
                status.textContent = 'Confira a data, o barbeiro e os serviços selecionados.';
                return;
            }
            if (!resposta.ok) throw new Error('Falha na consulta de horários');

            const resultado = await resposta.json();
            if (consulta.signal.aborted) return;
            const { horarios_disponiveis: vagas, duracao_minutos: duracao } = resultado;
            if (!Number.isInteger(duracao) || duracao <= 0 || !Array.isArray(vagas)
                || vagas.some(vaga => typeof vaga !== 'string' || !/^(?:[01]\d|2[0-3]):[0-5]\d$/.test(vaga))) {
                throw new Error('Lista de horários inválida');
            }

            const selecaoIndisponivel = Boolean(horaPreferida) && !vagas.includes(horaPreferida);
            if (selecaoIndisponivel) horaPreferida = '';
            if (vagas.length === 0) {
                status.textContent = 'Nenhum horário disponível. Tente outra data, barbeiro ou seleção de serviços.';
                return;
            }

            horarios = periodos.map(() => []);
            vagas.forEach(vaga => horarios[indicePeriodo(vaga)].push(vaga));
            hora.append(...vagas.map(vaga => new Option(vaga, vaga)));
            periodo.replaceChildren();
            periodos.forEach((nome, indice) => {
                const quantidade = horarios[indice].length;
                if (quantidade) periodo.append(new Option(`${nome} (${quantidade})`, String(indice)));
            });

            const periodoPadrao = horarios[1].length ? 1 : horarios.findIndex(vagas => vagas.length > 0);
            periodo.value = String(horaPreferida ? indicePeriodo(horaPreferida) : periodoPadrao);
            hora.value = horaPreferida;
            renderizarGrade();
            opcoes.hidden = false;
            if (horaPreferida) definirHora(horaPreferida);

            const instrucao = selecaoIndisponivel
                ? 'O horário selecionado ficou indisponível. Escolha outro horário.'
                : horaPreferida ? 'O horário selecionado continua disponível.' : 'Escolha um horário.';
            const rotuloDuracao = servicos.length ? 'Duração dos serviços' : 'Duração padrão';
            status.textContent = `${rotuloDuracao}: ${duracao} min. ${instrucao}`;
        } catch {
            if (consulta.signal.aborted) return;
            status.textContent = 'Não foi possível carregar os horários.';
            repetir.hidden = false;
        }
    }

    formulario.addEventListener('change', evento => {
        if (evento.target === data || evento.target === barbeiro || evento.target.name === 'servico') {
            atualizarHorarios();
        }
    });
    periodo.addEventListener('change', renderizarGrade);
    repetir.addEventListener('click', atualizarHorarios);
    grade.addEventListener('click', evento => {
        const botao = evento.target.closest('button');
        if (botao) selecionarHorario(botao);
    });
    grade.addEventListener('keydown', evento => {
        const direcao = { ArrowLeft: -1, ArrowUp: -1, ArrowRight: 1, ArrowDown: 1 }[evento.key];
        if (!direcao) return;
        evento.preventDefault();
        const botoes = Array.from(grade.children);
        const indice = botoes.indexOf(evento.target);
        const proximo = botoes[(indice + direcao + botoes.length) % botoes.length];
        selecionarHorario(proximo);
        proximo.focus();
    });
    formulario.addEventListener('submit', evento => {
        if (hora.disabled || !hora.value) evento.preventDefault();
    });
    window.addEventListener('pageshow', evento => {
        if (evento.persisted) atualizarHorarios();
    });
    atualizarHorarios();
})();
