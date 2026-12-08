"""Data and parameter contracts for the standalone baseline."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

DataType = Literal["Raster", "Vector", "Table"]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True, allow_inf_nan=False)


class RasterMetadata(Contract):
    bands: list[str] = Field(min_length=1)
    crs: str | None = None
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    transform: list[float] = Field(min_length=6, max_length=6)


class VectorMetadata(Contract):
    crs: str | None = None
    geometry_types: list[str]
    fields: list[str]


class Resource(Contract):
    id: str = Field(min_length=1)
    type: Literal["Raster", "Vector"]
    revision: str = Field(min_length=1)
    path: str = Field(min_length=1)
    title: str = ""
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    raster: RasterMetadata | None = None
    vector: VectorMetadata | None = None


class CatalogDocument(Contract):
    schema_version: Literal["geosdk.catalog/1"] = "geosdk.catalog/1"
    resources: list[Resource]
