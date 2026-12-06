(() => {
    document.querySelectorAll('time[data-aviso-fuso]').forEach(elemento => {
        const instante = elemento.dateTime;
        if (!/(?:Z|[+-]\d{2}:\d{2})$/.test(instante)) return;

        const data = new Date(instante);
        if (Number.isNaN(data.getTime())) return;

        try {
            elemento.textContent = new Intl.DateTimeFormat('pt-BR', {
                dateStyle: 'short', timeStyle: 'short', timeZone: elemento.dataset.avisoFuso,
            }).format(data);
        } catch (erro) {
            if (!(erro instanceof RangeError)) throw erro;
        }
    });
})();
