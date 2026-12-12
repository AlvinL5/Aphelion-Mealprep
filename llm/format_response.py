from data.dataset import load_ingredients
from models.results import SolverSuccess
import pandas as pd


def build_display_lookup(df: pd.DataFrame = None) -> dict[str, str]:
    if df is None:
        df = load_ingredients()
    return dict(zip(df["name"], df["display_name"]))

def format_response(mealplan: SolverSuccess, display_names: dict[str, str]) -> str:
    output = ''
    output += 'Your optimal mealplan is:\n'
    for ingredient, grams in mealplan.ingredients_grams.items():
        output += f'{grams:.0f}g of {display_names.get(ingredient, ingredient)}\n'
    output += f'Calorie Total: {mealplan.calories_total:.0f}\n'
    output += f'Protein Total: {mealplan.protein_total:.0f}g\n'
    output += f'Carbs Total: {mealplan.carbs_total:.0f}g\n'
    output += f'Fat Total: {mealplan.fat_total:.0f}g\n'
    output += f'Total Price: ${mealplan.price_total:.2f}\n'

    # Say what was left out, and never let a requested exclusion disappear silently.
    if mealplan.excluded_ingredients:
        left_out = ', '.join(display_names.get(name, name) for name in mealplan.excluded_ingredients)
        output += f'Left out as requested: {left_out}\n'
    if mealplan.unmatched_exclusions:
        missing = ', '.join(f"'{entry}'" for entry in mealplan.unmatched_exclusions)
        output += f'Warning: {missing} matched no ingredient in the dataset and was not applied.\n'
    if mealplan.unpriced_ingredients:
        unpriced = ', '.join(display_names.get(name, name) for name in mealplan.unpriced_ingredients)
        output += f'Note: no price on file, so not considered: {unpriced}\n'
    return output
