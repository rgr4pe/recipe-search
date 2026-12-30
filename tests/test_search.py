import httpx
import numpy as np
import pytest

from recipe_search import search as s


class Model:
    """Counts what it embeds; the vector is the text's length and a constant."""

    def __init__(self):
        self.embedded = []

    def embed(self, texts, batch_size=1):
        self.embedded += texts
        return [np.array([len(t), 1.0]) for t in texts]


def recipe(slug, updated="1", seconds=1800):
    common = {"tags": [], "description": "", "recipeIngredient": [{"note": slug}]}
    return {"slug": slug, "name": slug, "updatedAt": updated, "totalTimeSeconds": seconds, **common}


@pytest.fixture
def mealie(tmp_path, monkeypatch):
    monkeypatch.setattr(s, "INDEX", tmp_path / "index.npz")
    recipes = {}

    def answer(request):
        slug = request.url.path.removeprefix("/api/recipes").strip("/")
        return httpx.Response(200, json=recipes[slug] if slug else {"items": list(recipes.values())})

    client = httpx.Client(base_url="http://mealie/api", transport=httpx.MockTransport(answer))
    client.recipes = recipes
    return client


def test_only_new_and_changed_recipes_are_embedded(mealie):
    mealie.recipes |= {"soup": recipe("soup"), "pie": recipe("pie")}
    s.search(mealie, Model(), "soup")
    changed = recipe("pie", updated="2") | {"description": "With leek."}
    mealie.recipes |= {"soup": recipe("soup", updated="2"), "pie": changed, "stew": recipe("stew")}
    model = Model()
    s.search(mealie, model, "soup")
    assert len(model.embedded) == 3  # pie, stew and the question; soup was edited, but not in what is searched


def test_a_deleted_recipe_is_gone(mealie):
    mealie.recipes |= {"soup": recipe("soup"), "pie": recipe("pie")}
    s.search(mealie, Model(), "soup")
    del mealie.recipes["soup"]
    assert [r["slug"] for r in s.search(mealie, Model(), "soup")] == ["pie"]
    assert list(s.load_index()) == ["pie"]


def test_the_time_limit_drops_slow_and_unknown_times(mealie):
    mealie.recipes |= {
        "quick": recipe("quick"),
        "slow": recipe("slow", seconds=7200),
        "unknown": recipe("unknown", seconds=None),
    }
    assert [r["slug"] for r in s.search(mealie, Model(), "dinner", limit=30)] == ["quick"]
