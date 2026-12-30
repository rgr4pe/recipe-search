import json

import httpx

from recipe_search.shopping import add, open_list, to_buy


def test_items_are_added_once_and_ticked_ones_can_return():
    lists, items = [], []

    def mealie(request):
        path = request.url.path.removeprefix("/api/households/shopping/")
        if request.method == "POST" and path == "lists":
            lists.append({"id": "1", **json.loads(request.content)})
            return httpx.Response(201, json=lists[0])
        if request.method == "POST":
            items.extend({"display": i["note"], "checked": False} for i in json.loads(request.content))
            return httpx.Response(201, json={})
        return httpx.Response(200, json={"items": lists} if path == "lists" else {**lists[0], "listItems": items})

    api = httpx.Client(transport=httpx.MockTransport(mealie), base_url="http://mealie/api")
    add(api, open_list(api), ("2 onions", "Salmon"))
    add(api, open_list(api), ("salmon", "Cream"))
    assert to_buy(open_list(api)) == ["2 onions", "Salmon", "Cream"] and len(lists) == 1
    items[1]["checked"] = True
    add(api, open_list(api), ("salmon",))
    assert to_buy(open_list(api)) == ["2 onions", "Cream", "salmon"]
