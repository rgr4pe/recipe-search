"""find-recipes-web: the search as one page for the phone, without a login of its own."""

from html import escape
from http.server import BaseHTTPRequestHandler, HTTPServer, ThreadingHTTPServer
from threading import Lock
from urllib.parse import parse_qs, urlsplit

import httpx
from fastembed import TextEmbedding

from recipe_search.config import SHOWN, WEB
from recipe_search.mealie import connect, link, minutes, photo, tags
from recipe_search.search import load_model, search

TIMES = {"": "any time", "30": "30 min", "60": "1 hour", "120": "2 hours"}

PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="apple-mobile-web-app-title" content="Find recipes">
<title>Find recipes</title>
<style>
:root {{ color-scheme: light dark; --line: #8884; --muted: #888; --accent: #c2541b; }}
body {{ font: 17px/1.5 system-ui, sans-serif; max-width: 40rem; margin: 0 auto; padding: 1rem; }}
form {{ display: flex; flex-wrap: wrap; gap: .5rem; margin-bottom: 1rem; }}
input, select, button {{ font: inherit; padding: .6rem .8rem; border: 1px solid var(--line); border-radius: .6rem; }}
input {{ flex: 1 1 100%; min-width: 0; box-sizing: border-box; }}
select {{ flex: 1; }}
button {{ background: var(--accent); color: #fff; border: 0; flex: 1; }}
a {{ display: flex; gap: .8rem; padding: .7rem 0; border-top: 1px solid var(--line); color: inherit; text-decoration: none; }}
img {{ width: 5.5rem; height: 5.5rem; object-fit: cover; border-radius: .6rem; background: var(--line); flex: none; }}
b {{ display: block; line-height: 1.3; }}
small, p {{ color: var(--muted); }}
</style></head><body>
<form><input type="search" name="q" value="{query}" placeholder="light fish dinner" aria-label="Search" enterkeyhint="search">
<select name="minutes" aria-label="Time">{times}</select><button>Search</button></form>
{results}
</body></html>"""

RESULT = """<a href="{link}">{photo}<span><b>{name}</b>{minutes} min<br><small>{tags}</small></span></a>"""


def results(recipes: list[dict]) -> str:
    return "\n".join(
        RESULT.format(
            link=escape(link(r)),
            photo=f'<img src="{escape(url)}" alt="" loading="lazy">' if (url := photo(r)) else "",
            name=escape(r["name"]),
            minutes=minutes(r) or "?",
            tags=escape(tags(r)),
        )
        for r in recipes
    )


def page(query: str, limit: str, body: str) -> str:
    times = "".join(f'<option value="{v}"{" selected" * (v == limit)}>{t}</option>' for v, t in TIMES.items())
    return PAGE.format(query=escape(query), times=times, results=body)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        url = urlsplit(self.path)
        if url.path != "/":
            return self.send_error(404)
        asked = parse_qs(url.query)
        query, limit = asked.get("q", [""])[0].strip()[:200], asked.get("minutes", [""])[0]
        limit = limit if limit in TIMES else ""
        body = "<p>A dish, an ingredient or an occasion, in English.</p>"
        if query:
            with self.server.searching:  # one at a time: a search may rewrite the index
                found = search(self.server.mealie, self.server.model, query, int(limit) if limit else None)
            body = results(found[:SHOWN]) or "<p>No recipes that quick.</p>"
        data = page(query, limit, body).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def serve(address: tuple[str, int], mealie: httpx.Client, model: TextEmbedding) -> HTTPServer:
    server = ThreadingHTTPServer(address, Handler)  # browsers hold spare connections open
    server.mealie, server.model, server.searching = mealie, model, Lock()
    return server


def run() -> None:
    server = serve(WEB, connect(), load_model())
    print(f"[recipes] on http://{WEB[0]}:{WEB[1]}", flush=True)
    server.serve_forever()
