import socket
import threading

import httpx

from recipe_search.web import page, results, serve


def test_the_page_escapes_what_comes_from_outside():
    recipe = {
        "slug": "x",
        "id": "1",
        "name": "<script>a</script>",
        "tags": [{"name": '"<b>'}],
        "totalTimeSeconds": 600,
        "image": None,
    }
    html = page('"><script>', "30", results([recipe]))
    assert "<script>" not in html
    assert "<b>&lt;script&gt;" in html
    assert '<option value="30" selected>' in html


def test_an_idle_connection_does_not_block_the_page():
    """Browsers open spare connections ahead of need."""
    server = serve(("127.0.0.1", 0), mealie=None, model=None)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    with socket.create_connection(server.server_address):
        answer = httpx.get(f"http://127.0.0.1:{server.server_port}/", timeout=3)
    server.shutdown()
    assert answer.status_code == 200
