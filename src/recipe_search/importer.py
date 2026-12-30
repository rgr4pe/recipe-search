"""import-recipes: fill Mealie from recipe pages, or from a whole site through its sitemap.

Pages are fetched here, slowly, and Mealie parses them. A page whose link is already in Mealie is skipped, so a second
run only adds what is new. A recipe deleted in Mealie stays deleted (IMPORTED remembers it) unless its link is given.
"""

import json
import re
import time

import httpx
import tyro
from tqdm import tqdm

from recipe_search.config import IMPORTED, MAX_FAILURES_IN_A_ROW, SITEMAP, SITEMAP_PREFIX
from recipe_search.mealie import all_recipes, connect


def site_urls(web: httpx.Client) -> list[str]:
    assert SITEMAP, "give links to import, or set IMPORT_SITEMAP (see .env.example)"
    xml = web.get(SITEMAP).raise_for_status().text
    urls = re.findall(rf"<loc>({re.escape(SITEMAP_PREFIX)}[^<]+)</loc>", xml)
    assert urls, f"no recipes in {SITEMAP}: has the site changed?"
    return urls


def imported_urls(mealie: httpx.Client) -> set[str]:
    return {r["orgURL"] for r in all_recipes(mealie) if r.get("orgURL")}


def find_recipe(html: str) -> dict | None:
    """The page's schema.org Recipe, if it has one."""
    for block in re.findall(r"<script[^>]*application/ld\+json[^>]*>(.*?)</script>", html, re.DOTALL | re.IGNORECASE):
        try:
            data = json.loads(block)
        except ValueError:
            continue
        for item in data if isinstance(data, list) else data.get("@graph", [data]):
            if isinstance(item, dict) and item.get("@type") == "Recipe":
                return item
    return None


def clean(recipe: dict) -> dict:
    """Drop what Mealie would import as clutter."""
    # A step title cut off with "…" repeats the step: Mealie makes it a step of its own.
    steps = list(recipe.get("recipeInstructions") or [])
    for step in steps:
        if isinstance(step, dict):
            steps += step.get("itemListElement") or []  # a section holds its own steps
            if str(step.get("name", "")).endswith("…"):
                del step["name"]
    # Keywords become tags: keep "Comfort Food", not "easy beef pie recipe" or the dish itself.
    if isinstance(recipe.get("keywords"), str):
        words = [k.strip() for k in recipe["keywords"].split(",") if k.strip()]
        tags = [k for k in words if k != recipe.get("name") and all(w[0].isupper() for w in k.split())]
        recipe["keywords"] = ", ".join(tags)
    return recipe


def import_page(web: httpx.Client, mealie: httpx.Client, url: str) -> None:
    html = web.get(url).raise_for_status().text
    recipe = find_recipe(html)
    body = {"data": json.dumps(clean(recipe)) if recipe else html, "url": url, "includeTags": True}
    mealie.post("/recipes/create/html-or-json", json=body, timeout=120).raise_for_status()


def import_new(web: httpx.Client, mealie: httpx.Client, urls: tuple[str, ...], limit: int | None, delay: float) -> None:
    wanted = list(dict.fromkeys(urls or site_urls(web)))
    have = imported_urls(mealie)
    seen = have | set(IMPORTED.read_text().split() if IMPORTED.exists() else [])
    missing = [u for u in wanted if u not in (have if urls else seen)]
    new = missing[:limit]
    print(f"[import] {len(wanted)} listed, {len(wanted) - len(missing)} already imported, importing {len(new)}")

    failed, in_a_row = [], 0
    for url in tqdm(new, disable=None):
        try:
            import_page(web, mealie, url)
            in_a_row = 0
        except httpx.HTTPError as error:
            failed.append(url)
            in_a_row += 1
            tqdm.write(f"[import] FAILED {url}: {error}")
            if in_a_row == MAX_FAILURES_IN_A_ROW:
                tqdm.write(f"[import] stopped: {in_a_row} failures in a row")
                break
        time.sleep(delay)

    have = imported_urls(mealie)
    IMPORTED.write_text("\n".join(sorted(seen | have)) + "\n")
    print(f"[import] {len(have)} in Mealie, {len(failed)} failed")


def main(urls: tyro.conf.Positional[tuple[str, ...]] = (), limit: int | None = None, delay: float = 2.0) -> None:
    """Import URLS, or the whole site in IMPORT_SITEMAP without any.

    Args:
        limit: stop after this many new recipes.
        delay: seconds between two pages.
    """
    with httpx.Client(timeout=30, follow_redirects=True) as web, connect() as mealie:
        import_new(web, mealie, urls, limit, delay)


def run() -> None:
    tyro.cli(main)
