from recipe_search.mealie import nutrition


def test_nutrition_shows_only_what_is_known():
    values = {"calories": "502", "proteinContent": "15", "fatContent": None, "sodiumContent": "350"}
    assert nutrition({"nutrition": values}) == "502 kcal, 15 g protein, 350 mg sodium"
    assert nutrition({"nutrition": None}) == ""
