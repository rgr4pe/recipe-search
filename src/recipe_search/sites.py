"""What import-recipes needs to know about a site: one YAML file each in sites/, never committed (see site.yaml.example)."""

from dataclasses import dataclass, field

import yaml

from recipe_search.config import NOTE_HEADINGS, SITES


@dataclass(frozen=True)
class Site:
    recipes: str = ""  # what the links to its recipes start with
    sitemap: str = ""
    notes: list[str] = field(default_factory=lambda: NOTE_HEADINGS)
    tags: str = ""  # a pattern; keywords that do not match it whole are dropped


def all_sites() -> list[Site]:
    sites = [Site(**yaml.safe_load(path.read_text())) for path in sorted(SITES.glob("*.yaml"))]
    assert all(site.recipes for site in sites), f"a file in {SITES} has no `recipes`"
    return sites


def site_of(url: str) -> Site:
    """The site a link belongs to; one without a file gets the defaults."""
    return next((site for site in all_sites() if url.startswith(site.recipes)), Site())
