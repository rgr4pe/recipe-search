"""The notes a recipe page shows around the recipe but leaves out of its schema.org data.

Sites differ in their markup, so this goes by headings alone: the text from a heading such as Tips, Notes or FAQs to the
next heading of its rank.
"""

import copy
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup, Tag

HEADINGS = ["h1", "h2", "h3", "h4", "h5", "h6"]
BLOCKS = ["p", "div", "ul", "ol", "li", "details", "summary", "table", "tr", "br", *HEADINGS]
NOT_TEXT = ["script", "style", "noscript", "svg", "form", "button", "iframe"]
BREAK, TITLE = "\0", "\1"  # between paragraphs, and before one that names a note


def clean_text(element: Tag) -> str:
    return " ".join(element.get_text().split()).rstrip(":")


def below(heading: Tag) -> list[Tag]:
    """What follows the heading, up to the next one of its rank. Looks outside a box that holds only the heading."""
    rank = HEADINGS[: HEADINGS.index(heading.name) + 1]
    start = heading
    while start.parent and not any(s.get_text(strip=True) for s in start.find_next_siblings()):
        start = start.parent
        if start.name in ("section", "article", "main", "body"):
            return []
    found = []
    for sibling in start.find_next_siblings():
        if sibling.name in rank or sibling.find(rank):
            break
        found.append(sibling)
    return found


def paragraphs(element: Tag, title_rank: str, url: str) -> list[str]:
    """The element's text as Markdown paragraphs."""
    root = copy.copy(BeautifulSoup("<div></div>", "html.parser").div)
    root.append(copy.copy(element))
    for junk in root.find_all(NOT_TEXT):
        junk.decompose()
    for link in root.find_all("a", href=True):
        link.replace_with(f"[{clean_text(link)}]({urljoin(url, link['href'])})" if clean_text(link) else "")
    for bold in root.find_all(["strong", "b"]):
        text = " ".join(bold.get_text().split())
        bold.replace_with(f"**{text}**" if text else "")
    for item in root.find_all("li"):
        for inner in item.find_all("p"):
            inner.unwrap()
        item.insert(0, "- ")
    for heading in root.find_all([*HEADINGS, "summary"]):
        text = clean_text(heading).replace("**", "")
        heading.string = f"{TITLE}{text}" if heading.name == title_rank else f"**{text}**"
    for block in root.find_all(BLOCKS):
        block.insert_before(BREAK)
        block.insert_after(BREAK)
    return [text for part in root.get_text().split(BREAK) if (text := " ".join(part.split())) and text != "-"]


def find_notes(html: str, url: str, headings: list[str]) -> list[dict]:
    """The notes as Mealie keeps them: a title and a Markdown text each. Comments are other people's."""
    wanted = re.compile(rf"^(?!.*\bcomments?\b).*\b({'|'.join(map(re.escape, headings))})\b", re.IGNORECASE)
    notes, used = [], set()
    for heading in BeautifulSoup(html, "html.parser").find_all(["h2", "h3", "h4"]):
        inside = [heading, *heading.parents]
        if not wanted.search(clean_text(heading)) or any(id(p) in used for p in inside):
            continue
        if any(p.name in ("nav", "aside", "footer") for p in inside):
            continue
        notes.append({"title": clean_text(heading), "text": []})
        for element in below(heading):
            used.add(id(element))
            for text in paragraphs(element, f"h{int(heading.name[1]) + 1}", url):
                if text.startswith(TITLE):
                    notes.append({"title": text[1:], "text": []})
                else:
                    notes[-1]["text"].append(text)
    return [{"title": n["title"], "text": "\n\n".join(n["text"])} for n in notes if n["text"]]
