"""find-recipes: search from a terminal, or by an agent (skills/recipes)."""

from typing import Annotated

import tyro

from recipe_search.config import SHOWN
from recipe_search.mealie import connect, ingredients, link, minutes, nutrition, tags, whole_recipe
from recipe_search.search import load_model, search


def show(recipe: dict) -> None:
    print(f"{recipe['name']} [{recipe['slug']}], {minutes(recipe) or '?'} min\n    {tags(recipe)}\n    {link(recipe)}")


def show_whole(recipe: dict) -> None:
    print(f"# {recipe['name']}\n{link(recipe)}")
    print(f"Serves {recipe['recipeServings'] or recipe['recipeYield'] or '?'}, {minutes(recipe) or '?'} min")
    if nutrition(recipe):
        print(f"Per serving: {nutrition(recipe)}")
    print(f"{recipe['description']}\n")
    print("\n".join(f"- {i}" for i in ingredients(recipe)) + "\n")
    print("\n".join(f"{n}. {s['text']}" for n, s in enumerate(recipe["recipeInstructions"], 1)) + "\n")
    for note in recipe.get("notes") or []:
        print(f"## {note['title']}\n{note['text']}\n")


def main(
    query: tyro.conf.Positional[str] = "",
    n: Annotated[int, tyro.conf.arg(aliases=["-n"])] = SHOWN,
    limit: Annotated[int | None, tyro.conf.arg(name="minutes")] = None,
    slugs: Annotated[tuple[str, ...], tyro.conf.arg(name="read")] = (),
) -> None:
    """Search the recipes for QUERY, or print whole ones.

    Args:
        n: how many to show.
        limit: only recipes that take at most this long in all.
        slugs: recipes to print whole, by the name in brackets.
    """
    assert query or slugs, 'give a search, such as "quick curry", or --read NAME'
    with connect() as mealie:
        for slug in slugs:
            show_whole(whole_recipe(mealie, slug))
        if query:
            for recipe in search(mealie, load_model(), query, limit)[:n]:
                show(recipe)


def run() -> None:
    tyro.cli(main)
