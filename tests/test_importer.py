import json

import httpx
import pytest

from recipe_search import export, importer, sites
from recipe_search.notes import find_notes

SITE = "https://cook.example/recipes/"
NOTES = """
<section><h2>Directions</h2><p>Boil the potatoes.</p></section>
<section><h2><span>Tips</span></h2><div>
  <div><h3>Recipe notes</h3><p><strong>Storage</strong></p><p>Three days, or <a href="/freezing">freeze</a> it.</p></div>
  <div><h3>Ingredient notes</h3><ul><li><p>Old potatoes</p></li><li>Sea salt</li></ul></div>
</div></section>
<section><h2>FAQs</h2><details><summary>Peel them?</summary><div>No need.</div></details></section>
<section><h2>Recipes you may like</h2><p>Leek soup</p></section>
"""


def page(name):
    recipe = {
        "@type": "Recipe",
        "name": name,
        "keywords": f"{name}, Comfort Food, easy dinner recipe",
        "recipeInstructions": [{"name": "Boil the…", "text": "Boil the potatoes."}],
    }
    return f'<script type="application/ld+json">{json.dumps(recipe)}</script>{NOTES}'


@pytest.fixture
def world(tmp_path, monkeypatch):
    """A site with three recipes and a Mealie that has the first."""
    monkeypatch.setattr(importer, "IMPORTED", tmp_path / "imported.txt")
    monkeypatch.setattr(sites, "SITES", tmp_path)
    (tmp_path / "cook.yaml").write_text(
        f"recipes: {SITE}\nsitemap: https://cook.example/sitemap.xml\ntags: '[A-Z]\\S*( [A-Z]\\S*)*'\n"
    )
    kept, sent = [{"slug": "a", "orgURL": SITE + "a", "notes": []}], []

    def site(request):
        if request.url.path == "/sitemap.xml":
            urls = [SITE + "a", SITE + "b", SITE + "c", "https://cook.example/about"]
            return httpx.Response(200, text="".join(f"<loc>{u}</loc>" for u in urls))
        return httpx.Response(200, text=page(request.url.path.split("/")[-1].upper()))

    def mealie(request):
        if request.method == "POST":
            body = json.loads(request.content)
            sent.append(body)
            slug = body["url"].split("/")[-1]
            kept.append({"slug": slug, "orgURL": body["url"], "notes": []})
            return httpx.Response(201, json=slug)
        slug = request.url.path.removeprefix("/api/recipes").strip("/")
        if request.method == "PATCH":
            next(r for r in kept if r["slug"] == slug).update(json.loads(request.content))
        return httpx.Response(200, json=next(r for r in kept if r["slug"] == slug) if slug else {"items": kept})

    web = httpx.Client(transport=httpx.MockTransport(site))
    api = httpx.Client(transport=httpx.MockTransport(mealie), base_url="http://mealie/api")
    return web, api, kept, sent


def test_a_site_import_adds_only_what_is_new(world):
    web, api, _, sent = world
    importer.import_new(web, api, (), None, 0)
    assert [s["url"] for s in sent] == [SITE + "b", SITE + "c"]
    importer.import_new(web, api, (), None, 0)
    assert len(sent) == 2


def test_a_deleted_recipe_returns_only_when_asked_for(world):
    web, api, kept, sent = world
    importer.import_new(web, api, (), None, 0)
    kept.pop()
    importer.import_new(web, api, (), None, 0)
    assert len(sent) == 2
    importer.import_new(web, api, (SITE + "c",), None, 0)
    assert sent[-1]["url"] == SITE + "c" and len(sent) == 3


def test_clutter_is_dropped_before_mealie_sees_it(world):
    web, api, _, sent = world
    importer.import_new(web, api, (SITE + "b",), None, 0)
    recipe = json.loads(sent[0]["data"])
    assert recipe["keywords"] == "Comfort Food"
    assert recipe["recipeInstructions"] == [{"text": "Boil the potatoes."}]


def test_the_notes_below_a_recipe_come_along(world):
    web, api, kept, _ = world
    importer.import_new(web, api, (SITE + "b",), None, 0)
    assert kept[-1]["notes"] == [
        {"title": "Recipe notes", "text": "**Storage**\n\nThree days, or [freeze](https://cook.example/freezing) it."},
        {"title": "Ingredient notes", "text": "- Old potatoes\n\n- Sea salt"},
        {"title": "FAQs", "text": "**Peel them?**\n\nNo need."},
    ]


def test_notes_are_added_to_old_recipes_but_never_replaced(world):
    web, api, kept, sent = world
    mine = [{"title": "Mine", "text": "Less salt."}]
    kept.append({"slug": "b", "orgURL": SITE + "b", "notes": mine})
    importer.fill_notes(web, api, (), None, 0)
    assert [n["title"] for n in kept[0]["notes"]] == ["Recipe notes", "Ingredient notes", "FAQs"]
    assert kept[1]["notes"] == mine and not sent


def test_notes_are_found_in_other_layouts_and_languages():
    loose = "<div><div><h3>Recipe Notes:</h3></div><div><b>1. Cream</b> can be milk.<br>Or oats.</div></div><h3>Nutrition</h3><p>9 g</p>"
    assert find_notes(loose, SITE, ["notes"]) == [{"title": "Recipe Notes", "text": "**1. Cream** can be milk.\n\nOr oats."}]
    norwegian = "<h2>Oppbevaring</h2><p>Tre dager.</p><h2>Comments and tips</h2><p>Nice!</p>"
    assert find_notes(norwegian, SITE, ["oppbevaring", "tips"]) == [{"title": "Oppbevaring", "text": "Tre dager."}]


def test_a_link_from_a_site_without_a_file_keeps_its_tags(world):
    web, api, _, sent = world
    importer.import_new(web, api, ("https://other.example/soup",), None, 0)
    assert json.loads(sent[0]["data"])["keywords"] == "Comfort Food, easy dinner recipe"


def test_export_writes_a_file_for_each_recipe(world, tmp_path, monkeypatch):
    monkeypatch.setattr(export, "connect", lambda: world[1])
    export.main(tmp_path / "recipes")
    assert json.loads((tmp_path / "recipes/a.json").read_text())["orgURL"] == SITE + "a"
