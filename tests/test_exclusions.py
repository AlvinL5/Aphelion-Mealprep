import pytest

from data.dataset import load_ingredients, load_prices
from llm.format_response import build_display_lookup, format_response
from models.meal_plan_request import MealPlanRequest
from models.results import SolverFailure, SolverSuccess
from solver import solver_calc
from tests.test_data import ingredients_df as tiny_ingredients
from tests.test_data import prices_df as tiny_prices

# A request phrased by a person, and the identifiers it must exclude.
PHRASINGS = {
    'eggs': {'egg_whole_raw'},
    'chicken breast': {'chicken_breast_skin_on', 'chicken_breast_skin_off'},
    'white rice': {'white_rice_enriched'},
    'greek yogurt': {'greek_yogurt_nonfat'},
    'ground beef': {'ground_beef_80_20'},
    'salmon': {'salmon_atlantic_farmed'},
    'whey protein': {'whey_protein_generic'},
    'whole milk': {'whole_milk_vitamin_d'},
    'Chicken Breast (Skin-On)': {'chicken_breast_skin_on'},
    'bacon': {'bacon'},
}


@pytest.fixture(scope='module')
def ingredients():
    return load_ingredients()


@pytest.fixture(scope='module')
def prices():
    return load_prices()


def test_phrasings_a_user_types_resolve_to_identifiers(ingredients):
    from data.ingredient_match import resolve_exclusions
    for phrasing, expected in PHRASINGS.items():
        resolution = resolve_exclusions([phrasing], ingredients)
        assert set(resolution.names) == expected, phrasing
        assert resolution.unmatched == (), phrasing


def test_matching_is_case_and_punctuation_insensitive(ingredients):
    from data.ingredient_match import resolve_exclusions
    for phrasing in ['EGGS', '  Eggs  ', 'egg', 'EGGS!!!']:
        assert set(resolve_exclusions([phrasing], ingredients).names) == {'egg_whole_raw'}, phrasing


def test_an_entry_with_words_the_table_does_not_use_is_reported_not_applied(ingredients):
    from data.ingredient_match import resolve_exclusions
    resolution = resolve_exclusions(['free-range eggs'], ingredients)
    assert resolution.names == ()
    assert resolution.unmatched == ('free-range eggs',)


def test_a_word_matches_every_ingredient_that_contains_it(ingredients):
    from data.ingredient_match import resolve_exclusions
    resolution = resolve_exclusions(['rice'], ingredients)
    assert set(resolution.names) == {'white_rice_enriched', 'brown_rice'}


def test_entries_that_match_nothing_are_reported(ingredients):
    from data.ingredient_match import resolve_exclusions
    resolution = resolve_exclusions(['gluten-free sourdough', 'eggs', 'pumpkin seeds'], ingredients)
    assert set(resolution.names) == {'egg_whole_raw'}
    assert resolution.unmatched == ('gluten-free sourdough', 'pumpkin seeds')


def test_blank_and_repeated_entries_are_ignored(ingredients):
    from data.ingredient_match import resolve_exclusions
    resolution = resolve_exclusions(['', '   ', 'eggs', ' Eggs ', 'eggs'], ingredients)
    assert resolution.names == ('egg_whole_raw',)
    assert resolution.unmatched == ()


def test_punctuation_only_entry_never_matches_everything(ingredients):
    from data.ingredient_match import resolve_exclusions
    resolution = resolve_exclusions(['---'], ingredients)
    assert resolution.names == ()
    assert resolution.unmatched == ('---',)


def test_excluded_ingredient_never_reaches_the_plan(ingredients, prices):
    request = MealPlanRequest(min_calories=2000, max_calories=2500,
                              excluded_ingredients=['eggs', 'white rice', 'chicken breast'])
    result = solver_calc(request, ingredients, prices)
    assert isinstance(result, SolverSuccess)
    assert not {'egg_whole_raw', 'white_rice_enriched', 'chicken_breast_skin_on',
                'chicken_breast_skin_off'} & set(result.ingredients_grams)
    assert 'egg_whole_raw' in result.excluded_ingredients


def test_rendered_plan_states_what_was_left_out_and_what_matched_nothing(ingredients, prices):
    request = MealPlanRequest(min_calories=2000, max_calories=2500,
                              excluded_ingredients=['eggs', 'gluten-free sourdough'])
    result = solver_calc(request, ingredients, prices)
    assert isinstance(result, SolverSuccess)
    text = format_response(result, build_display_lookup(ingredients))
    assert 'Left out as requested: Whole Egg' in text
    assert "'gluten-free sourdough' matched no ingredient" in text


def test_every_ingredient_excluded_names_the_reason(ingredients, prices):
    request = MealPlanRequest(min_calories=2000, max_calories=2500,
                              excluded_ingredients=sorted(ingredients['name']))
    result = solver_calc(request, ingredients, prices)
    assert isinstance(result, SolverFailure)
    assert 'No ingredient is left' in result.message


def test_a_calorie_floor_without_a_ceiling_is_solved(ingredients, prices):
    request = MealPlanRequest(min_calories=2500)
    assert request.max_calories is None
    result = solver_calc(request, ingredients, prices)
    assert isinstance(result, SolverSuccess)
    assert result.calories_total == pytest.approx(2500, abs=1)


def test_infeasible_reply_names_the_unpriced_ingredients(ingredients, prices):
    request = MealPlanRequest(min_calories=2500, max_calories=2500, max_price=0.01)
    result = solver_calc(request, ingredients, prices)
    assert isinstance(result, SolverFailure)
    assert result.message.startswith('Not possible with given constraints.')
    assert 'no price on file' in result.message
    assert set(result.unpriced_ingredients) == {'chicken_breast_skin_on', 'tempeh'}


def test_a_solver_that_did_not_finish_is_not_reported_as_impossible(ingredients, prices, monkeypatch):
    from ortools.linear_solver import pywraplp
    monkeypatch.setattr(pywraplp.Solver, 'Solve', lambda self: pywraplp.Solver.ABNORMAL)
    result = solver_calc(MealPlanRequest(min_calories=2000, max_calories=2500), ingredients, prices)
    assert isinstance(result, SolverFailure)
    assert 'ABNORMAL' in result.message
    assert 'not a statement that the request is impossible' in result.message


def test_data_is_loaded_without_the_working_directory(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    result = solver_calc(MealPlanRequest(min_calories=2000, max_calories=2500))
    assert isinstance(result, SolverSuccess)
    assert result.ingredients_grams


def test_unknown_ingredient_still_renders():
    plan = SolverSuccess(ingredients_grams={'not_in_lookup': 150}, calories_total=100,
                         protein_total=1, carbs_total=1, fat_total=1, price_total=0.5)
    assert '150g of not_in_lookup' in format_response(plan, {})


def test_tiny_ingredient_table_is_matched_too():
    from data.ingredient_match import resolve_exclusions
    resolution = resolve_exclusions(['pure protein', 'Pure Carbs'], tiny_ingredients)
    assert set(resolution.names) == {'pure_protein', 'pure_carbs'}
    assert resolution.unmatched == ()
