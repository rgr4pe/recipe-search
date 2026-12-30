import json

import httpx
import pytest

from recipe_search import export, importer

SITE = "https://cook.example/recipes/"


def page(name):
    recipe = {
        "@type": "Recipe",
        "name": name,
        "keywords": f"{name}, Comfort Food, easy dinner recipe",
        "recipeInstructions": [{"name": "Boil the…", "text": "Boil the potatoes."}],
    }
    return f'<script type="application/ld+json">{json.dumps(recipe)}</script>'


@pytest.fixture
def world(tmp_path, monkeypatch):
    """A site with three recipes and a Mealie that has the first."""
    monkeypatch.setattr(importer, "IMPORTED", tmp_path / "imported.txt")
    monkeypatch.setattr(importer, "SITEMAP", "https://cook.example/sitemap.xml")
    monkeypatch.setattr(importer, "SITEMAP_PREFIX", SITE)
    kept, sent = [{"slug": "a", "orgURL": SITE + "a"}], []

    def site(request):
        if request.url.path == "/sitemap.xml":
            urls = [SITE + "a", SITE + "b", SITE + "c", "https://cook.example/about"]
            return httpx.Response(200, text="".join(f"<loc>{u}</loc>" for u in urls))
        return httpx.Response(200, text=page(request.url.path.split("/")[-1].upper()))

    def mealie(request):
        if request.method == "POST":
            body = json.loads(request.content)
            sent.append(body)
            kept.append({"slug": body["url"].split("/")[-1], "orgURL": body["url"]})
            return httpx.Response(201, json="ok")
        slug = request.url.path.removeprefix("/api/recipes").strip("/")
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


def test_export_writes_a_file_for_each_recipe(world, tmp_path, monkeypatch):
    monkeypatch.setattr(export, "connect", lambda: world[1])
    export.main(tmp_path / "recipes")
    assert json.loads((tmp_path / "recipes/a.json").read_text())["orgURL"] == SITE + "a"
