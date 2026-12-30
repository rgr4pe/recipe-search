"""Every constant. The ones that differ between homes come from the environment or ./.env (see .env.example)."""

import os
from pathlib import Path

from dotenv import load_dotenv

REPO = Path(__file__).resolve().parents[2]
load_dotenv(REPO / ".env")

MEALIE = os.environ.get("MEALIE_URL", "http://127.0.0.1:9925").rstrip("/")
SITE = os.environ.get("MEALIE_SITE", MEALIE).rstrip("/")  # Mealie as the reader's browser reaches it
GROUP = os.environ.get("MEALIE_GROUP", "home")  # in Mealie's links: /g/<group>/r/<recipe>
SHOPPING_LIST = os.environ.get("MEALIE_SHOPPING_LIST", "Shopping")
WEB = (os.environ.get("HOST", "127.0.0.1"), int(os.environ.get("PORT", "9926")))

OUTPUTS = Path(os.environ.get("DATA_DIR", REPO / "outputs"))
OUTPUTS.mkdir(parents=True, exist_ok=True)
INDEX = OUTPUTS / "index.npz"
MODELS = REPO / "outputs/models"

SITES = REPO / "sites"  # what import-recipes knows about each site
IMPORTED = OUTPUTS / "imported.txt"  # every link ever imported
MAX_FAILURES_IN_A_ROW = 5
# headings of the parts of a page that are kept as notes, unless its site has its own
NOTE_HEADINGS = ["note", "notes", "tips", "faq", "faqs", "frequently asked questions", "storage", "how to store"]
NOTE_HEADINGS += ["substitutions", "variations"]

MODEL = "BAAI/bge-small-en-v1.5"
SHOWN = 10


def token() -> str:
    """An API token, made in Mealie under the user profile."""
    if "MEALIE_TOKEN_FILE" in os.environ:
        return Path(os.environ["MEALIE_TOKEN_FILE"]).expanduser().read_text().strip()
    assert "MEALIE_TOKEN" in os.environ, "set MEALIE_TOKEN (see .env.example)"
    return os.environ["MEALIE_TOKEN"]
