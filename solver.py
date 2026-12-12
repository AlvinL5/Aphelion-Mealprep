import logging

import pandas as pd
from ortools.linear_solver import pywraplp

from data.dataset import load_ingredients, load_prices
from data.ingredient_match import resolve_exclusions
from models.meal_plan_request import MealPlanRequest
from models.results import SolverFailure, SolverSuccess

STATUS_NAMES = {
    getattr(pywraplp.Solver, name): name
    for name in ("OPTIMAL", "FEASIBLE", "INFEASIBLE", "UNBOUNDED", "ABNORMAL", "NOT_SOLVED")
}

INFEASIBLE_MESSAGE = "Not possible with given constraints."


def _unpriced_note(names):
    if not names:
        return ""
    return f" Ingredients with no price on file, so not considered: {', '.join(names)}."


def solver_calc(request: MealPlanRequest, ingredients_df: pd.DataFrame = None, prices_df: pd.DataFrame = None):
    if ingredients_df is None:
        ingredients_df = load_ingredients()
    if prices_df is None:
        prices_df = load_prices()
    merged_df = pd.merge(ingredients_df, prices_df, on = 'name', how = 'inner')

    exclusion = resolve_exclusions(request.excluded_ingredients, ingredients_df)
    unpriced = sorted(n for n in set(ingredients_df['name']) - set(merged_df['name'])
                      if n not in exclusion.names)
    if unpriced:
        logging.warning(f'Ingredients dropped due to missing prices: {unpriced}')

    included_df = merged_df[~merged_df['name'].isin(exclusion.names)]
    if included_df.empty:
        return SolverFailure(
            message = "No ingredient is left to build a plan from: every ingredient was excluded or has no price on file.",
            unpriced_ingredients = unpriced,
        )

    solver = pywraplp.Solver.CreateSolver('GLOP')
    calories_eq = 0
    protein_eq = 0
    carbs_eq = 0
    fat_eq = 0
    price_eq = 0
    var_dict = {}
    nutrient_dict = {}

    for index, row in included_df.iterrows():
        ingredient = row['name']
        calories = row['calories_per_100g']
        protein = row['protein_g_per_100g']
        carbs = row['carbs_g_per_100g']
        fat = row['fat_g_per_100g']
        price_total = row['price_per_100g']

        x = solver.NumVar(0, solver.infinity(), f'{ingredient}')
        var_dict[ingredient] = x

        nutrient_dict[x] = {'calories': calories,
                            'protein': protein,
                            'carbs': carbs,
                            'fat':  fat,
                            'price': price_total}

        calories_eq += calories * x
        protein_eq += protein * x
        carbs_eq += carbs * x
        fat_eq += fat * x
        price_eq += price_total * x
    if request.calorie_percent_max is not None:
        for var, nutrients in nutrient_dict.items():
            solver.Add(var * nutrients['calories'] <= request.calorie_percent_max * calories_eq)

    boundaries = [
        (calories_eq, request.min_calories,request.max_calories),
        (protein_eq, request.min_protein, request.max_protein),
        (carbs_eq, request.min_carbs, request.max_carbs),
        (fat_eq, request.min_fat, request.max_fat)
    ]
    for nutr_sum, min_nutr, max_nutr in boundaries:
        solver.Add(nutr_sum >= min_nutr)
        if max_nutr is not None:
            solver.Add(nutr_sum <= max_nutr)

    if request.max_price is not None:
        solver.Add(price_eq <= request.max_price)
    
    solver.Minimize(price_eq)
    status = solver.Solve()
    if status == pywraplp.Solver.OPTIMAL:
        plan = {}
        calories_total = 0
        protein_total = 0
        carbs_total = 0 
        fat_total = 0
        price_total = 0
        for ingredient, var in var_dict.items():
            if var.solution_value() != 0:
                value = var.solution_value()
                plan[ingredient] = value * 100
                calories_total += value * nutrient_dict[var]['calories']
                protein_total += value * nutrient_dict[var]['protein']
                carbs_total += value * nutrient_dict[var]['carbs']
                fat_total += value * nutrient_dict[var]['fat']
                price_total += value * nutrient_dict[var]['price']

        return SolverSuccess(ingredients_grams = plan, calories_total = calories_total, protein_total = protein_total, carbs_total = carbs_total, fat_total = fat_total, price_total = price_total,
                             excluded_ingredients = list(exclusion.names), unmatched_exclusions = list(exclusion.unmatched),
                             unpriced_ingredients = unpriced)
    if status == pywraplp.Solver.INFEASIBLE:
        return SolverFailure(message = INFEASIBLE_MESSAGE + _unpriced_note(unpriced), unpriced_ingredients = unpriced)

    # A status of ABNORMAL, NOT_SOLVED or UNBOUNDED says the model did not finish,
    # which is not the same answer as "no combination of ingredients fits".
    return SolverFailure(
        message = f"Solver stopped with status {STATUS_NAMES.get(status, status)}; this is not a statement that the request is impossible.",
        unpriced_ingredients = unpriced,
    )

if __name__ == "__main__":
    test_request = MealPlanRequest(
        min_calories=2800, max_calories=3000,
        min_protein=140,
        min_carbs=150,
        max_price=10,
        max_fat = 70,
        calorie_percent_max = 0.3,
        excluded_ingredients = ['whey_protein_generic', 'lentils', 'chickpeas', 'bacon', 'black_beans', 'egg_whole_raw'],
    )
    print(solver_calc(test_request))
