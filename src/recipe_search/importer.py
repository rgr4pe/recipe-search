"""import-recipes: fill Mealie from recipe pages, or from a whole site through its sitemap.

Pages are fetched here, slowly, and Mealie parses them. A page whose link is already in Mealie is skipped, so a second
run only adds what is new. A recipe deleted in Mealie stays deleted (IMPORTED remembers it) unless its link is given.
"""

import json
import re
import time
from collections.abc import Callable

import httpx
import tyro
from tqdm import tqdm

from recipe_search.config import IMPORTED, MAX_FAILURES_IN_A_ROW
from recipe_search.mealie import all_recipes, connect, whole_recipe
from recipe_search.notes import find_notes
from recipe_search.sites import Site, all_sites, site_of


def site_urls(web: httpx.Client, site: Site) -> list[str]:
    xml = web.get(site.sitemap).raise_for_status().text
    urls = re.findall(rf"<loc>({re.escape(site.recipes)}[^<]+)</loc>", xml)
    assert urls, f"no recipes in {site.sitemap}: has the site changed?"
    return urls


def listed_urls(web: httpx.Client) -> list[str]:
    sites = [site for site in all_sites() if site.sitemap]
    assert sites, "give links to import, or describe a site in sites/ (see site.yaml.example)"
    return [url for site in sites for url in site_urls(web, site)]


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


def clean(recipe: dict, tag_pattern: str) -> dict:
    """Drop what Mealie would import as clutter."""
    # A step title cut off with "…" repeats the step: Mealie makes it a step of its own.
    steps = list(recipe.get("recipeInstructions") or [])
    for step in steps:
        if isinstance(step, dict):
            steps += step.get("itemListElement") or []  # a section holds its own steps
            if str(step.get("name", "")).endswith("…"):
                del step["name"]
    # Keywords become tags, but not the dish itself.
    if isinstance(recipe.get("keywords"), str):
        words = [k.strip() for k in recipe["keywords"].split(",") if k.strip()]
        tags = [k for k in words if k != recipe.get("name") and re.fullmatch(tag_pattern or ".*", k)]
        recipe["keywords"] = ", ".join(tags)
    return recipe


def add_notes(mealie: httpx.Client, slug: str, html: str, url: str) -> None:
    if notes := find_notes(html, url, site_of(url).notes):
        mealie.patch(f"/recipes/{slug}", json={"notes": notes}).raise_for_status()


def import_page(web: httpx.Client, mealie: httpx.Client, url: str) -> None:
    html = web.get(url).raise_for_status().text
    recipe = find_recipe(html)
    body = {"data": json.dumps(clean(recipe, site_of(url).tags)) if recipe else html, "url": url, "includeTags": True}
    slug = mealie.post("/recipes/create/html-or-json", json=body, timeout=120).raise_for_status().json()
    add_notes(mealie, slug, html, url)


def each_page(urls: list[str], delay: float, handle: Callable[[str], None]) -> list[str]:
    """Handle the pages one by one, slowly, and return the ones that failed."""
    failed, in_a_row = [], 0
    for url in tqdm(urls, disable=None):
        try:
            handle(url)
            in_a_row = 0
        except httpx.HTTPError as error:
            failed.append(url)
            in_a_row += 1
            tqdm.write(f"[import] FAILED {url}: {error}")
            if in_a_row == MAX_FAILURES_IN_A_ROW:
                tqdm.write(f"[import] stopped: {in_a_row} failures in a row")
                break
        time.sleep(delay)
    return failed


def import_new(web: httpx.Client, mealie: httpx.Client, urls: tuple[str, ...], limit: int | None, delay: float) -> None:
    wanted = list(dict.fromkeys(urls or listed_urls(web)))
    have = imported_urls(mealie)
    seen = have | set(IMPORTED.read_text().split() if IMPORTED.exists() else [])
    missing = [u for u in wanted if u not in (have if urls else seen)]
    new = missing[:limit]
    print(f"[import] {len(wanted)} listed, {len(wanted) - len(missing)} already imported, importing {len(new)}")

    failed = each_page(new, delay, lambda url: import_page(web, mealie, url))

    have = imported_urls(mealie)
    IMPORTED.write_text("\n".join(sorted(seen | have)) + "\n")
    print(f"[import] {len(have)} in Mealie, {len(failed)} failed")


def fill_notes(web: httpx.Client, mealie: httpx.Client, urls: tuple[str, ...], limit: int | None, delay: float) -> None:
    """Fetch the notes of recipes that are in Mealie without any. Notes already there are never touched."""
    slugs = {r["orgURL"]: r["slug"] for r in all_recipes(mealie) if r.get("orgURL")}
    without = [u for u in (urls or slugs) if u in slugs and not whole_recipe(mealie, slugs[u])["notes"]][:limit]
    print(f"[import] {len(without)} recipes without notes, looking at their pages")

    def fill(url: str) -> None:
        add_notes(mealie, slugs[url], web.get(url).raise_for_status().text, url)

    failed = each_page(without, delay, fill)
    found = sum(bool(whole_recipe(mealie, slugs[u])["notes"]) for u in without)
    print(f"[import] {found} got notes, {len(without) - found - len(failed)} have none on their page, {len(failed)} failed")


def main(
    urls: tyro.conf.Positional[tuple[str, ...]] = (), limit: int | None = None, delay: float = 2.0, notes: bool = False
) -> None:
    """Import URLS, or every site in sites/ that has a sitemap without any.

    Args:
        limit: stop after this many recipes.
        delay: seconds between two pages.
        notes: import nothing new, but fetch the notes of recipes that are in Mealie without any.
    """
    with httpx.Client(timeout=30, follow_redirects=True) as web, connect() as mealie:
        (fill_notes if notes else import_new)(web, mealie, urls, limit, delay)


def run() -> None:
    tyro.cli(main)
