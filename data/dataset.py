"""Bundled nutrition data, located independently of the working directory."""
from pathlib import Path

import pandas as pd

DATA_DIR = Path(__file__).resolve().parent


def load_ingredients(path: str | Path | None = None) -> pd.DataFrame:
    """Return the ingredient table with per-100g macronutrients."""
    return pd.read_csv(Path(path) if path is not None else DATA_DIR / "ingredients.csv")


def load_prices(path: str | Path | None = None) -> pd.DataFrame:
    """Return the price table with a cost per 100g for each ingredient."""
    return pd.read_csv(Path(path) if path is not None else DATA_DIR / "prices.csv")
