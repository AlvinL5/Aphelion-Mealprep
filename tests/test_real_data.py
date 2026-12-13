import pandas as pd
from pathlib import Path

root = Path(__file__).parent.parent
ingredients_df = pd.read_csv(root/'data/ingredients.csv')
prices_df = pd.read_csv(root/'data/prices.csv')

# every every ingredient maps to a price and vice versa
def test_names_match():
    assert set(ingredients_df['name']) - set(prices_df['name']) == set()
    assert set(prices_df['name']) - set(ingredients_df['name']) == set()

# no ingredient double listed
def test_duplicates():
    assert not ingredients_df['name'].duplicated().any()
    assert not prices_df['name'].duplicated().any()

# no missing values in csv's
def test_missing_values():
    assert not ingredients_df.isna().any().any()
    assert not prices_df.isna().any().any()

 # all values within reasonable min bound
def test_min_bound():
    assert not (ingredients_df['calories_per_100g'] <= 0).any()
    assert not (ingredients_df['protein_g_per_100g'] < 0).any()
    assert not (ingredients_df['carbs_g_per_100g'] < 0).any()
    assert not (ingredients_df['fat_g_per_100g'] < 0).any()
    assert not (prices_df['price_per_100g'] <= 0).any()
