from pydantic import BaseModel, ConfigDict, Field


class BarbeiroBase(BaseModel):
    nome: str = Field(..., min_length=3)
    telefone: str = Field(..., pattern=r"^\d{10,15}$")


class BarbeiroCreate(BarbeiroBase):
    pass


class BarbeiroResponse(BarbeiroBase):
    id: int

    model_config = ConfigDict(from_attributes=True)
