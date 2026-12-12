from pydantic import BaseModel, Field

class SolverFailure(BaseModel):
    message: str
    unpriced_ingredients: list[str] = Field(default_factory=list)

class SolverSuccess(BaseModel):
    ingredients_grams: dict[str, float]
    calories_total: float
    protein_total: float
    carbs_total: float
    fat_total: float
    price_total: float
    excluded_ingredients: list[str] = Field(default_factory=list)
    unmatched_exclusions: list[str] = Field(default_factory=list)
    unpriced_ingredients: list[str] = Field(default_factory=list)

class ParsingError(BaseModel):
    message: str
