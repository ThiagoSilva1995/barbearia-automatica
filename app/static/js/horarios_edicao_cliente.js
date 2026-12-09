(() => {
    const formulario = document.getElementById('form-edicao-agendamento');
    const data = document.getElementById('edicao-data');
    const barbeiro = document.getElementById('edicao-barbeiro');
    const grade = document.getElementById('edicao-grade-horarios');
    const opcaoHorario = document.getElementById('edicao-opcao-horario');
    const status = document.getElementById('edicao-horarios-status');
    const repetir = document.getElementById('edicao-horarios-repetir');
    const confirmar = formulario.querySelector('button[type="submit"]');
    const mensagensErro = {
        401: 'Sua sessão expirou. Volte à área do cliente para entrar novamente.',
        404: 'Agendamento, profissional ou serviço indisponível. Confira a seleção ou volte a Meus agendamentos.',
        409: 'Este agendamento não pode mais ser alterado. Volte a Meus agendamentos.',
        422: 'Confira a data, o profissional e os serviços selecionados.'
    };
    let consultaAtual;
    let parametrosValidados = null;
    let horaPreferida = formulario.dataset.horaAtual;

    function parametrosConsulta() {
        const parametros = new URLSearchParams({ data: data.value, barbeiro: barbeiro.value });
        formulario.querySelectorAll('input[name="servico"]:checked').forEach(servico => {
            parametros.append('servico', servico.value);
        });
        return parametros.toString();
    }

    function atualizarConfirmacao() {
        confirmar.disabled = parametrosValidados !== parametrosConsulta()
            || !grade.querySelector('input[name="hora"]:checked');
    }

    function criarOpcao(horario) {
        const opcao = opcaoHorario.content.firstElementChild.cloneNode(true);
        const radio = opcao.querySelector('input');
        radio.value = horario;
        radio.checked = horario === horaPreferida;
        opcao.querySelector('span').textContent = horario;
        return opcao;
    }

    async function atualizarHorarios() {
        consultaAtual?.abort();
        parametrosValidados = null;
        confirmar.disabled = true;
        grade.replaceChildren();
        repetir.hidden = true;

        if (!data.validity.valid || !barbeiro.validity.valid) {
            status.textContent = 'Escolha uma data válida e um profissional para consultar as vagas.';
            return;
        }

        const consulta = new AbortController();
        consultaAtual = consulta;
        const parametros = parametrosConsulta();
        status.textContent = 'Consultando horários disponíveis…';

        try {
            const resposta = await fetch(`${formulario.action}/horarios-disponiveis?${parametros}`, {
                signal: consulta.signal
            });
            if (consulta.signal.aborted) return;
            if (!resposta.ok) {
                const mensagem = mensagensErro[resposta.status];
                if (!mensagem) throw new Error('Falha na consulta de horários');
                status.textContent = mensagem;
                return;
            }

            const { horarios_disponiveis: horarios, duracao_minutos: duracao } = await resposta.json();
            if (consulta.signal.aborted) return;
            if (!Number.isInteger(duracao) || !Array.isArray(horarios)
                || horarios.some(horario => typeof horario !== 'string' || !/^(?:[01]\d|2[0-3]):[0-5]\d$/.test(horario))) {
                throw new Error('Resposta de horários inválida');
            }

            const horarioIndisponivel = Boolean(horaPreferida) && !horarios.includes(horaPreferida);
            if (horarioIndisponivel) horaPreferida = '';
            if (horarios.length === 0) {
                status.textContent = 'Nenhum horário disponível. Tente outra data, outro profissional ou mude os serviços.';
                return;
            }

            grade.replaceChildren(...horarios.map(criarOpcao));
            parametrosValidados = parametros;
            status.textContent = horarioIndisponivel
                ? `Duração de ${duracao} min. O horário anterior ficou indisponível. Escolha outro.`
                : `Duração de ${duracao} min.`;
            atualizarConfirmacao();
        } catch {
            if (consulta.signal.aborted) return;
            status.textContent = 'Não foi possível consultar os horários.';
            repetir.hidden = false;
        }
    }

    formulario.addEventListener('change', evento => {
        const campo = evento.target;
        if (campo === data || campo === barbeiro) horaPreferida = '';
        if (campo === data || campo === barbeiro || campo.name === 'servico') {
            atualizarHorarios();
        }
        if (campo.name === 'hora') {
            horaPreferida = campo.value;
            atualizarConfirmacao();
        }
    });
    repetir.addEventListener('click', () => {
        atualizarHorarios();
        status.focus();
    });
    formulario.addEventListener('submit', evento => {
        atualizarConfirmacao();
        if (confirmar.disabled) evento.preventDefault();
    });
    window.addEventListener('pageshow', evento => {
        if (evento.persisted) atualizarHorarios();
    });

    atualizarHorarios();
})();
