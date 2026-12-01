import uuid

from pydantic import BaseModel, ConfigDict, Field


class MakeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    name: str
    name_ru: str | None


class ModelOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    make_id: uuid.UUID
    name: str
    name_ru: str | None
    body_type: str | None


class GenerationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    model_id: uuid.UUID
    name: str
    code: str
    year_from: int
    year_to: int | None


class RegionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    code: str
    name: str
    federal_district: str


class CityOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    region_id: uuid.UUID
    name: str
    population: int
    lat: float
    lon: float


class NormalizeIn(BaseModel):
    text: str = Field(min_length=1, max_length=300, examples=["Тойота Камри 70 2019"])
    year: int | None = Field(default=None, ge=1950, le=2100)


class NormalizeOut(BaseModel):
    make: MakeOut | None
    model: ModelOut | None
    generation: GenerationOut | None
    year: int | None
    confidence: str
    notes: list[str]


class SuggestItem(BaseModel):
    label: str
    make_id: uuid.UUID
    model_id: uuid.UUID | None
