"""export-recipes: a copy of every recipe in Mealie, one JSON file each, without photos."""

import json
from pathlib import Path

import tyro
from tqdm import tqdm

from recipe_search.mealie import all_recipes, connect, whole_recipe


def main(folder: tyro.conf.Positional[Path]) -> None:
    """Write every recipe to FOLDER/NAME.json. A recipe deleted in Mealie keeps its file."""
    folder.mkdir(parents=True, exist_ok=True)
    with connect() as mealie:
        slugs = [r["slug"] for r in all_recipes(mealie)]
        for slug in tqdm(slugs, disable=None):
            recipe = json.dumps(whole_recipe(mealie, slug), indent=1, ensure_ascii=False)
            (folder / f"{slug}.json").write_text(recipe + "\n")
    print(f"[export] {len(slugs)} recipes in {folder}")


def run() -> None:
    tyro.cli(main)
