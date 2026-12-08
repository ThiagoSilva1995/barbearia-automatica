from pydantic import BaseModel, ConfigDict, Field
from decimal import Decimal


class ServicoBase(BaseModel):
    nome: str
    preco: Decimal


class ServicoCreate(ServicoBase):
    pass


class ServicoResponse(ServicoBase):
    id: int

    model_config = ConfigDict(from_attributes=True)
