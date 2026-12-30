"""The search: an index of vectors that follows Mealie, and the ranked answer."""

import httpx
import numpy as np
from fastembed import TextEmbedding

from recipe_search.config import INDEX, MODEL, MODELS
from recipe_search.mealie import all_recipes, ingredients, minutes, tags, whole_recipe
from recipe_search.ranking import merge, word_scores


def load_model() -> TextEmbedding:
    return TextEmbedding(MODEL, cache_dir=str(MODELS))


def embed(model: TextEmbedding, texts: list[str]) -> np.ndarray:
    v = np.array(list(model.embed(texts, batch_size=8)), dtype=np.float32)
    return v / np.linalg.norm(v, axis=1, keepdims=True)


def as_text(recipe: dict) -> str:
    return f"{recipe['name']}. {recipe['description']} {tags(recipe)}. Ingredients: {'; '.join(ingredients(recipe))}"


def load_index() -> dict[str, tuple[str, str, np.ndarray]]:
    """slug -> (when it was last changed, text, vector)"""
    if not INDEX.exists():
        return {}
    saved = np.load(INDEX)
    if str(saved["model"]) != MODEL:
        return {}
    rows = zip(saved["updated"].tolist(), saved["texts"].tolist(), saved["vectors"], strict=True)
    return dict(zip(saved["slugs"].tolist(), rows, strict=True))


def refresh(mealie: httpx.Client, model: TextEmbedding, recipes: list[dict]) -> tuple[list[str], np.ndarray]:
    """The recipes' texts and vectors, in their order; embeds only what changed since the last search."""
    index = load_index()
    stale = [r for r in recipes if r["slug"] not in index or index[r["slug"]][0] != r["updatedAt"]]
    if stale:
        print(f"[recipes] indexing {len(stale)} new or changed", flush=True)
        texts = [as_text(whole_recipe(mealie, r["slug"])) for r in stale]
        index |= {r["slug"]: (r["updatedAt"], t, v) for r, t, v in zip(stale, texts, embed(model, texts), strict=True)}
    slugs = [r["slug"] for r in recipes]
    updated, texts, vectors = zip(*(index[s] for s in slugs), strict=True)
    if stale or len(index) != len(recipes):
        part = INDEX.with_name("index.part.npz")
        np.savez(part, model=MODEL, slugs=slugs, updated=updated, texts=texts, vectors=np.array(vectors))
        part.replace(INDEX)
    return list(texts), np.array(vectors)


def search(mealie: httpx.Client, model: TextEmbedding, query: str, limit: int | None = None) -> list[dict]:
    """All recipes that take at most LIMIT minutes, best match first."""
    recipes = all_recipes(mealie)
    assert recipes, "Mealie has no recipes"
    texts, vectors = refresh(mealie, model, recipes)
    by_words = word_scores(query, [r["name"] for r in recipes], texts)
    scores = merge(vectors @ embed(model, [query])[0], by_words)
    ranked = [recipes[i] for i in np.argsort(-scores)]
    return [r for r in ranked if limit is None or (minutes(r) or limit + 1) <= limit]
