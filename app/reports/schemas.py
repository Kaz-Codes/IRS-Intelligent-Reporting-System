from typing import Optional

from pydantic import BaseModel, Field


class SavedReportSchema(BaseModel):
    name: str
    types: list[str] = Field(default_factory=list)
    columns: list[str] = Field(default_factory=list)
    filters: dict = Field(default_factory=dict)
