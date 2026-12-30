import numpy as np

from recipe_search.ranking import merge, word_scores

NAMES = ["Fish pie", "Apple crumble", "Prawn curry"]
TEXTS = ["Cod, potatoes and fish stock", "Apples, sugar and butter", "Prawns, coconut and fish sauce"]


def test_words_rank_the_name_first_and_ignore_plurals():
    assert list(np.argsort(-word_scores("fishes", NAMES, TEXTS))[:2]) == [0, 2]
    assert np.argmax(word_scores("apple", NAMES, TEXTS)) == 1


def test_unknown_words_leave_the_order_to_the_vectors():
    by_words = word_scores("laks", NAMES, TEXTS)
    assert not by_words.any()
    assert list(np.argsort(-merge(np.array([0.1, 0.9, 0.5]), by_words))) == [1, 2, 0]
