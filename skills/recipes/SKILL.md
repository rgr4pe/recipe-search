---
name: recipes
description: Find and read recipes in the user's own collection (Mealie) - what to cook with given ingredients, in a given time, for an occasion, or a question about a recipe - and put ingredients on the shopping list. Use when the user asks what to cook or eat, looks for a recipe, asks about one they have, or wants to shop for one.
allowed-tools: Bash(find-recipes *), Bash(shopping-list), Bash(shopping-list *)
---

# Recipes

The user's recipes are in Mealie. Two commands:

```
find-recipes "coconut chicken curry" -n 15 --minutes 45
find-recipes --read SLUG SLUG
```

The first searches by meaning and prints name, `[slug]`, total time, tags and
link. The second prints whole recipes, with their notes and the estimated
nutrition per serving.

1. **Search in English**, whatever language the user writes: the recipes are in
   English. Name the food, not the wish: for "something cosy", search for stew,
   soup or braise. Run two or three different searches when the first is thin.
2. **Read before recommending.** The search only ranks by likeness: it does not
   exclude. Check ingredients, allergies ("no nuts") and time against the whole
   recipe, sauces and stocks included.
3. **Answer** in the user's language with one to three suggestions: name, link,
   time, why it fits, and what to swap or buy. Nothing that is not in the
   collection unless the user asks; say so when nothing fits.
4. **Shopping, only when asked.** `shopping-list` shows what is left to buy,
   `shopping-list "2 onions" "400 g salmon"` adds to it. Read the recipe, scale
   it to the people eating, write what to buy in the user's language and in
   amounts a shop sells, and add up what several dishes share. Leave out water,
   salt, pepper and oil, and say that you did. It cannot remove anything: that
   is done in Mealie.

