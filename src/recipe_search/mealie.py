"""The recipes, read from Mealie's API."""

import httpx

from recipe_search.config import GROUP, MEALIE, SITE, token


def connect() -> httpx.Client:
    auth = {"Authorization": f"Bearer {token()}"}
    return httpx.Client(base_url=f"{MEALIE}/api", headers=auth, timeout=60)


def all_recipes(mealie: httpx.Client) -> list[dict]:
    """Every recipe, without ingredients and steps."""
    return mealie.get("/recipes", params={"perPage": -1}).raise_for_status().json()["items"]


def whole_recipe(mealie: httpx.Client, slug: str) -> dict:
    return mealie.get(f"/recipes/{slug}").raise_for_status().json()


def minutes(recipe: dict) -> int | None:
    return round(recipe["totalTimeSeconds"] / 60) if recipe.get("totalTimeSeconds") else None


def ingredients(recipe: dict) -> list[str]:
    return [i.get("display") or i["note"] for i in recipe["recipeIngredient"]]


def tags(recipe: dict) -> str:
    return ", ".join(t["name"] for t in recipe["tags"])


NUTRITION = [("calories", "kcal", ""), ("proteinContent", "g", "protein"), ("carbohydrateContent", "g", "carbohydrate")]
NUTRITION += [("sugarContent", "g", "sugar"), ("fatContent", "g", "fat"), ("saturatedFatContent", "g", "saturated fat")]
NUTRITION += [("fiberContent", "g", "fibre"), ("sodiumContent", "mg", "sodium")]


def nutrition(recipe: dict) -> str:
    """Per serving, as far as the page gave it."""
    values = recipe.get("nutrition") or {}
    return ", ".join(f"{values[key]} {unit} {name}".strip() for key, unit, name in NUTRITION if values.get(key))


def link(recipe: dict) -> str:
    return f"{SITE}/g/{GROUP}/r/{recipe['slug']}"


def photo(recipe: dict) -> str | None:
    return f"{SITE}/api/media/recipes/{recipe['id']}/images/tiny-original.webp" if recipe.get("image") else None
