from pydantic import BaseModel, ConfigDict, Field


class ArtworkDescriptionRequest(BaseModel):
    model_config = ConfigDict(
        strict=True,
        str_strip_whitespace=True,
        extra="forbid",
    )

    title: str = Field(min_length=1, max_length=120)
    medium: str = Field(min_length=1, max_length=120)
    category: str = Field(min_length=1, max_length=80)
    year: str = Field(default="", pattern=r"^(?:[0-9]{4})?$")
    notes: str = Field(min_length=1, max_length=2000)


class ArtworkDescriptionResponse(BaseModel):
    model_config = ConfigDict(
        strict=True,
        str_strip_whitespace=True,
        extra="forbid",
    )

    description: str = Field(min_length=1, max_length=1000)
