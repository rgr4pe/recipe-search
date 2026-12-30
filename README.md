# recipe-search

Free-text search over the recipes in [Mealie](https://mealie.io), as a phone page, a command and a tool for an
agent. It runs on a two-core Celeron without a GPU, a database server or an outside service.

<img src="docs/page.png" width="320" alt="The search page answering &quot;quick vegetarian dinner&quot; from the sample recipes">

Mealie's own search matches words. In a collection of hundreds, "something with coconut and chicken" returned nearly all
of them. Here the recipes with both come first.

## Try it

Needs [uv](https://docs.astral.sh/uv/) and [just](https://just.systems). Twelve sample recipes, no Mealie:

```
just demo        # http://127.0.0.1:9926
```

The first start downloads the language model (65 MB).

## Use it with your Mealie

```
cp .env.example .env     # fill in Mealie's address and an API token
just install             # puts find-recipes and find-recipes-web on the PATH
find-recipes "light fish dinner" --minutes 30
find-recipes --read baked-salmon-with-dill-potatoes
find-recipes-web         # the page, on http://127.0.0.1:9926
```

**Fill Mealie.** `import-recipes LINK ...` adds recipe pages from any site Mealie can read, with the tips, notes and FAQs
around the recipe. For a whole site, describe it in `sites/NAME.yaml`, which git ignores (`sites/site.yaml.example`):
`import-recipes` then adds what is new there, two seconds between pages. `import-recipes --notes` adds notes to recipes
that are in Mealie without any, and `export-recipes FOLDER` writes every recipe to a JSON file. Recipes you import belong
to whoever wrote them: keep them, and the export, to yourself.

Or as a container, with the same `.env`: `docker compose up -d`.

The page has no login. Keep it on a private network, or behind a proxy that has one.

**With an agent.** `just install-skill` gives [Claude Code](https://code.claude.com) the search as a skill. "What can I
cook tonight with chicken and coconut, in an hour, without nuts?" then becomes a few searches, a reading of the
candidates' whole ingredient lists, and an answer with links, in the language of the question. "Put it on the shopping
list, for four" adds what to buy to the list in Mealie (`shopping-list` in a terminal). An ingredient list does
not say what is in a stock cube: check labels for allergies.

## How it works

1. Every recipe's name, description, tags and ingredients become one vector, with
   [bge-small-en-v1.5](https://huggingface.co/BAAI/bge-small-en-v1.5) on the CPU. A few hundred recipes take minutes, once.
   After that a search embeds only what is new or edited in Mealie, and drops what is deleted.
2. A question is ranked twice: by its words (BM25) and by nearness of the vectors.
3. The two rankings are merged by reciprocal rank fusion. Time is a filter, not a matter of likeness.

The index is one file of 6 MB, compared by brute force. A vector database would add a service and save nothing at this
size.

## Does it need the vectors?

Barely, for questions that name food. Share of right recipes among the first five, over ten questions with answers
that can be checked from the ingredients:

| Ranking | English | Norwegian |
|---|---|---|
| Words | 0.86 | 0.02 |
| Vectors | 0.82 | 0.02 |
| Merged | 0.88 | 0.02 |

Ten questions cannot separate results this close, and labels made from ingredients favour words. The vectors are there
for wishes without a matching word: "breakfast after a late night" finds breakfasts with them and ramen without. The
model reads English only, hence the last column; an agent gets around it by translating.

`just compare` repeats the test on your own collection, and `just compare intfloat/multilingual-e5-small` tries another
model. The table is from one collection, whose recipes are not included here.

## Layout

| Path | What |
|---|---|
| `src/recipe_search/` | `mealie` reads the recipes, `ranking` scores them, `search` keeps the index, `cli` and `web` show the answer, `importer`, `sites`, `notes` and `export` fill Mealie and copy it out |
| `sites/` | What the importer knows about a site, private to you |
| `demo/` | Sample recipes and a stand-in for Mealie |
| `skills/recipes/` | The skill for Claude Code |
| `experiments/` | The comparison above |

`just` lists the commands; `just test` runs the tests.

## Licence

[MIT](LICENSE). Not affiliated with Mealie.
