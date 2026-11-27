"""Resultado do transporte; aceitação pela API não comprova entrega ou leitura."""
from dataclasses import dataclass
from enum import Enum


class EstadoEnvioWhatsApp(str, Enum):
    ACEITO = 'aceito_api'
    REJEITADO = 'rejeitado'
    NAO_ENVIADO = 'nao_enviado'
    INCERTO = 'incerto'


@dataclass(frozen=True)
class ResultadoEnvioWhatsApp:
    estado: EstadoEnvioWhatsApp
    codigo_erro: str | None = None
    status_http: int | None = None
    retentativa_segura: bool = False

    def __post_init__(self):
        if not isinstance(self.estado, EstadoEnvioWhatsApp):
            raise ValueError('Estado de transporte inválido.')
        if self.codigo_erro not in (None, 'conexao', 'connect_timeout', 'pool_timeout',
                                   'resposta_http', 'transporte_incerto', 'erro_inesperado'):
            raise ValueError('Use somente códigos genéricos de erro.')
        if self.retentativa_segura and self.estado is not EstadoEnvioWhatsApp.NAO_ENVIADO:
            raise ValueError('Somente falha anterior ao envio pode permitir retentativa.')
        if self.status_http is not None and (type(self.status_http) is not int
                                             or not 100 <= self.status_http <= 599):
            raise ValueError('Status HTTP inválido.')

    @property
    def aceito(self) -> bool:
        return self.estado is EstadoEnvioWhatsApp.ACEITO
