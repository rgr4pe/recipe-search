"""The search page over the twelve recipes in recipes.json, with a stand-in for Mealie."""

import json
import os
import re
import threading
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).parent
PORT = 9927
os.environ |= {
    "MEALIE_URL": f"http://127.0.0.1:{PORT}",
    "MEALIE_SITE": f"http://127.0.0.1:{PORT}",
    "MEALIE_TOKEN": "demo",
    "DATA_DIR": str(HERE.parent / "outputs/demo"),
}


def as_mealie(r: dict) -> dict:
    return {
        "id": r["name"],
        "slug": re.sub(r"\W+", "-", r["name"].lower()),
        "name": r["name"],
        "description": r["description"],
        "image": None,
        "tags": [{"name": t} for t in r["tags"]],
        "totalTimeSeconds": r["minutes"] * 60,
        "recipeServings": r["servings"],
        "recipeYield": "",
        "recipeIngredient": [{"note": i} for i in r["ingredients"]],
        "recipeInstructions": [{"text": t} for t in r["steps"]],
        "updatedAt": json.dumps(r),
    }


RECIPES = {r["slug"]: r for r in map(as_mealie, json.loads((HERE / "recipes.json").read_text()))}


class StandIn(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        slug = self.path.split("?")[0].rstrip("/").split("/")[-1]
        if self.path.startswith("/api/"):
            kind, body = "application/json", json.dumps(RECIPES.get(slug, {"items": list(RECIPES.values())}))
        elif slug in RECIPES:
            r = RECIPES[slug]
            lines = [
                r["description"],
                *(f"- {i['note']}" for i in r["recipeIngredient"]),
                *(s["text"] for s in r["recipeInstructions"]),
            ]
            kind, body = (
                "text/html; charset=utf-8",
                f"<h1>{escape(r['name'])}</h1>" + "".join(f"<p>{escape(x)}</p>" for x in lines),
            )
        else:
            return self.send_error(404)
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.end_headers()
        self.wfile.write(body.encode())

    def log_message(self, *_: object) -> None:
        pass


if __name__ == "__main__":
    from recipe_search.web import run  # after the environment is set

    threading.Thread(target=ThreadingHTTPServer(("127.0.0.1", PORT), StandIn).serve_forever, daemon=True).start()
    run()
