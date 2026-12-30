"""How many of the top five are right, by words, by vectors and merged.

    just compare                                  the model in use
    just compare intfloat/multilingual-e5-small   another one (slow: embeds every recipe)

Ten questions, each in English and Norwegian. A recipe is right when its
ingredients, tags or time say so (the patterns below), so the labels favour
word matching, and ten questions cannot separate results a few points apart.
"""

import re
import sys

import numpy as np
from fastembed import TextEmbedding
from fastembed.common.model_description import ModelSource, PoolingType

from recipe_search import search
from recipe_search.config import MODEL, MODELS, OUTPUTS
from recipe_search.mealie import all_recipes, connect, ingredients, minutes, tags, whole_recipe
from recipe_search.ranking import merge, word_scores

PREFIXES = {  # what a model wants before a question and before a recipe
    "intfloat/multilingual-e5-small": ("query: ", "passage: "),
    "google/embeddinggemma-300m": ("task: search result | query: ", "title: none | text: "),
}
FISH = r"fish(?! sauce)|salmon|cod\b|snapper|tuna|trout|sole\b|barramundi|halibut|mackerel"
CHICKEN = "chicken(?! stock| powder| broth| bouillon)"


def questions(recipes: list[dict]) -> list[tuple[str, str, np.ndarray]]:
    food = [f"{' '.join(ingredients(r))} {r['name']}".lower() for r in recipes]
    tagged = [tags(r).lower() for r in recipes]

    def has(*patterns: str) -> np.ndarray:
        return np.array([all(re.search(p, f) for p in patterns) for f in food])

    def tag(pattern: str) -> np.ndarray:
        return np.array([bool(re.search(pattern, t)) for t in tagged])

    slow = np.array([(minutes(r) or 0) >= 120 for r in recipes])
    soup = np.array(["soup" in r["name"].lower() for r in recipes])
    return [
        ("something with coconut and chicken", "noe med kokos og kylling", has("coconut", CHICKEN)),
        ("use up old bananas", "bruke opp gamle bananer", has("banana(?! leaf| leaves)")),
        ("fish with lemon", "fisk med sitron", has(FISH, "lemon(?!grass)")),
        ("chocolate dessert", "sjokoladedessert", has("chocolate|cocoa") & tag("dessert|sweet")),
        ("slow cooked lamb", "langtidsstekt lam", has("lamb") & slow),
        ("something with salmon", "noe med laks", has("salmon")),
        ("chicken curry", "kylling i karri", has(CHICKEN) & (has("curry") | tag("curry"))),
        ("soup for a cold day", "suppe til en kald dag", tag("soup") | soup),
        ("prawns with garlic", "reker med hvitløk", has("prawn|shrimp(?! paste)", "garlic")),
        (
            "vegetarian dinner with chickpeas",
            "vegetarmiddag med kikerter",
            has("chickpea") & ~has("chicken|beef|lamb|pork|bacon|fish|prawn"),
        ),
    ]


def vectors(name: str, model: TextEmbedding, texts: list[str]) -> np.ndarray:
    cache = OUTPUTS / f"compare-{name.split('/')[-1]}.npy"
    if cache.exists() and len(np.load(cache)) == len(texts):
        return np.load(cache)
    v = search.embed(model, texts)
    np.save(cache, v)
    return v


def main(name: str) -> None:
    with connect() as mealie:
        recipes = [whole_recipe(mealie, r["slug"]) for r in all_recipes(mealie)]
    names, texts = [r["name"] for r in recipes], [search.as_text(r) for r in recipes]
    asked = questions(recipes)
    print(f"[compare] {len(recipes)} recipes, right answers per question: {[int(right.sum()) for *_, right in asked]}")

    if name == "intfloat/multilingual-e5-small":
        source = ModelSource(hf=name)
        TextEmbedding.add_custom_model(name, PoolingType.MEAN, True, source, dim=384, model_file="onnx/model.onnx")
    model = TextEmbedding(name, cache_dir=str(MODELS))
    ask, tell = PREFIXES.get(name, ("", ""))
    v = vectors(name, model, [tell + t for t in texts])

    def by_words(q: str) -> np.ndarray:
        return word_scores(q, names, texts)

    def by_meaning(q: str) -> np.ndarray:
        return v @ search.embed(model, [ask + q])[0]

    arms = {"words": by_words, name: by_meaning, "merged": lambda q: merge(by_meaning(q), by_words(q))}
    for arm, score in arms.items():
        right = np.array([[r[np.argsort(-score(q))[:5]].sum() for q in (en, no)] for en, no, r in asked])
        print(f"[compare] {arm:34s} English {right[:, 0].mean() / 5:.2f}  Norwegian {right[:, 1].mean() / 5:.2f}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else MODEL)
