"""Metadados de navegação da Agenda; não alteram os dados da reserva."""
from collections.abc import Mapping
from datetime import date
import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit


def ler_retorno_agenda(query: Mapping, form: Mapping | None = None) -> dict[str, str]:
    retorno = {}
    def valor(campo):
        return form.get(campo) if form is not None and campo in form else query.get(campo)
    dia = valor("retorno_data")
    if isinstance(dia, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", dia):
        try:
            retorno["retorno_data"] = date.fromisoformat(dia).isoformat()
        except ValueError:
            pass
    profissional = valor("retorno_barbeiro")
    if (isinstance(profissional, str) and 1 <= len(profissional) <= 10
            and profissional.isascii() and profissional.isdigit()
            and 0 < int(profissional) <= 2147483647):
        retorno["retorno_barbeiro"] = str(int(profissional))
    return retorno


def url_com_retorno_agenda(destino: str, retorno: Mapping, *, para_agenda: bool = False) -> str:
    partes = urlsplit(destino)
    permitido = (partes.path in ("/agendamentos", "/marcar-horario")
                 or re.fullmatch(r"/(?:editar-agendamento|confirmar-pagamento)/-?[0-9]+", partes.path))
    if partes.scheme or partes.netloc or not permitido:
        raise ValueError("Destino de navegação não permitido.")
    retorno = ler_retorno_agenda(retorno)
    if not retorno:
        # Preservar exatamente o contrato anterior para acessos sem contexto.
        return destino
    campos = ({"data": retorno.get("retorno_data"), "barbeiro": retorno.get("retorno_barbeiro")}
              if para_agenda else retorno)
    existentes = [(chave, valor) for chave, valor in parse_qsl(partes.query, keep_blank_values=True)
                  if chave not in campos]
    parametros = existentes + [(chave, valor) for chave, valor in campos.items() if valor is not None]
    return urlunsplit(("", "", partes.path, urlencode(parametros), partes.fragment))


def contexto_retorno_agenda(retorno: Mapping) -> dict:
    retorno = ler_retorno_agenda(retorno)
    profissional = retorno.get("retorno_barbeiro")
    return {"retorno_data": retorno.get("retorno_data"),
            "retorno_barbeiro": int(profissional) if profissional is not None else None,
            "query_retorno": urlencode(retorno),
            "url_retorno": url_com_retorno_agenda("/agendamentos", retorno, para_agenda=True)}
