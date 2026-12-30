"""Two rankings, by words and by vectors, and their merge."""

import re
from collections import Counter

import numpy as np


def words(text: str) -> list[str]:
    return [re.sub(r"(es|s)$", "", w) for w in re.findall(r"\w+", text.lower())]


def word_scores(query: str, names: list[str], texts: list[str]) -> np.ndarray:
    """BM25 (k1 1.2, b 0.75), with a word in the name counting four times."""
    docs = [Counter(words(name) * 3 + words(text)) for name, text in zip(names, texts, strict=True)]
    lengths = np.array([d.total() for d in docs])
    scores = np.zeros(len(docs))
    for word in set(words(query)):
        count = np.array([d[word] for d in docs])
        found = np.count_nonzero(count)
        rarity = np.log(1 + (len(docs) - found + 0.5) / (found + 0.5))
        scores += rarity * count * 2.2 / (count + 1.2 * (0.25 + 0.75 * lengths / lengths.mean()))
    return scores


def merge(by_meaning: np.ndarray, by_words: np.ndarray) -> np.ndarray:
    """Reciprocal rank fusion; a recipe with none of the words gets no word rank."""

    def rank(scores: np.ndarray) -> np.ndarray:
        return np.argsort(np.argsort(-scores))

    return 1 / (60 + rank(by_meaning)) + np.where(by_words > 0, 1 / (60 + rank(by_words)), 0)
