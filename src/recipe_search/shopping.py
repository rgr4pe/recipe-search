"""shopping-list: see Mealie's shopping list, or put things on it. Ticking off and deleting is done in Mealie."""

import httpx
import tyro

from recipe_search.config import SHOPPING_LIST, SITE
from recipe_search.mealie import connect

LISTS = "/households/shopping/lists"


def open_list(mealie: httpx.Client) -> dict:
    """The list called SHOPPING_LIST, made if there is none."""
    lists = mealie.get(LISTS, params={"perPage": -1}).raise_for_status().json()["items"]
    found = next((x for x in lists if x["name"] == SHOPPING_LIST), None)
    found = found or mealie.post(LISTS, json={"name": SHOPPING_LIST}).raise_for_status().json()
    return mealie.get(f"{LISTS}/{found['id']}").raise_for_status().json()


def to_buy(shopping: dict) -> list[str]:
    return [item["display"] for item in shopping["listItems"] if not item["checked"]]


def add(mealie: httpx.Client, shopping: dict, items: tuple[str, ...]) -> None:
    """Put on the list what is not on it already."""
    there = {text.casefold() for text in to_buy(shopping)}
    new = [item for item in dict.fromkeys(items) if item.casefold() not in there]
    if new:
        body = [{"shoppingListId": shopping["id"], "note": item, "quantity": 0} for item in new]
        mealie.post("/households/shopping/items/create-bulk", json=body).raise_for_status()


def main(items: tyro.conf.Positional[tuple[str, ...]] = ()) -> None:
    """Add ITEMS to the shopping list, such as "2 onions", and show what is left to buy."""
    with connect() as mealie:
        add(mealie, open_list(mealie), items)
        shopping = open_list(mealie)
    print(f"{shopping['name']}, {len(to_buy(shopping))} to buy: {SITE}/shopping-lists/{shopping['id']}")
    print("\n".join(f"- {text}" for text in to_buy(shopping)))


def run() -> None:
    tyro.cli(main)
