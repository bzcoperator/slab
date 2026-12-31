"""Reads a recipe from a web page."""

import json
import re
from html import unescape
from html.parser import HTMLParser
from typing import Any

import aiohttp
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import MAX_PAGE_BYTES, MAX_TEXT, MIN_TEXT, VERSION

# Says honestly who is asking. Sites that refuse this are not worked around.
HEADERS = {
    "User-Agent": f"HomeAssistant-Slab/{VERSION} (personal use)",
    "Accept": "text/html",
}
REFUSED = (401, 402, 403, 429, 451, 503)
KEEP = (
    "name",
    "recipeYield",
    "prepTime",
    "cookTime",
    "totalTime",
    "recipeIngredient",
    "ingredients",
    "recipeInstructions",
)


class ReadError(Exception):
    """The page could not be read. The message is a key in texts.py."""


class _Page(HTMLParser):
    """Collects the visible text and the structured data."""

    SKIP = {
        "script",
        "style",
        "noscript",
        "svg",
        "nav",
        "footer",
        "header",
        "iframe",
    }

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.depth = 0
        self.in_ld = False
        self.ld: list[str] = []
        self.text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "script" and "ld+json" in (dict(attrs).get("type") or "").lower():
            self.in_ld = True
            self.ld.append("")
        if tag in self.SKIP:
            self.depth += 1

    def handle_endtag(self, tag: str) -> None:
        if tag == "script":
            self.in_ld = False
        if tag in self.SKIP and self.depth:
            self.depth -= 1

    def handle_data(self, data: str) -> None:
        if self.in_ld:
            self.ld[-1] += data
        elif not self.depth and data.strip():
            self.text.append(" ".join(data.split()))


def _find_recipe(node: Any) -> dict[str, Any] | None:
    if isinstance(node, list):
        for item in node:
            if found := _find_recipe(item):
                return found
    elif isinstance(node, dict):
        kind = node.get("@type")
        kinds = kind if isinstance(kind, list) else [kind]
        # Pages also list related recipes, without their steps
        if node.get("recipeInstructions") and any(
            str(k).rpartition("/")[2] == "Recipe" for k in kinds
        ):
            return node
        for value in node.values():
            if isinstance(value, (dict, list)) and (found := _find_recipe(value)):
                return found
    return None


def parse(source: str) -> tuple[dict[str, Any] | None, str]:
    """The recipe data in the page, if any, and the text for the AI."""
    page = _Page()
    page.feed(source)
    for block in page.ld:
        try:
            recipe = _find_recipe(json.loads(block, strict=False))
        except ValueError, RecursionError:
            continue
        if recipe:
            data = {k: recipe[k] for k in KEEP if recipe.get(k)}
            return data, json.dumps(data, ensure_ascii=False)[:MAX_TEXT]
    text = "\n".join(page.text)[:MAX_TEXT]
    if len(text) < MIN_TEXT:
        raise ReadError("unreadable")
    return None, text


def _charset(raw: bytes) -> str:
    """Return the encoding the page itself names, as older sites do."""
    found = re.search(
        rb"<meta[^>]+charset=[\"']?\s*([\w-]+)", raw[:4096], re.IGNORECASE
    )
    return found[1].decode() if found else "utf-8"


async def async_read(
    hass: HomeAssistant, url: str
) -> tuple[dict[str, Any] | None, str]:
    """Fetch a page and find the recipe in it."""
    try:
        async with async_get_clientsession(hass).get(
            url, headers=HEADERS, timeout=aiohttp.ClientTimeout(total=30)
        ) as resp:
            if resp.status in REFUSED:
                raise ReadError("blocked")
            if resp.status >= 400 or "html" not in resp.content_type:
                raise ReadError("unreadable")
            raw = bytearray()
            async for chunk in resp.content.iter_chunked(65536):
                raw += chunk
                if len(raw) > MAX_PAGE_BYTES:
                    break
            charset = resp.charset
    except (aiohttp.ClientError, TimeoutError, ValueError) as err:
        raise ReadError("unreadable") from err
    try:
        source = raw.decode(charset or _charset(raw), "replace")
    except LookupError:
        source = raw.decode("utf-8", "replace")
    return await hass.async_add_executor_job(parse, source)


def _clean(value: Any) -> str:
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", str(value or ""))).split())


def _steps(node: Any) -> list[str]:
    if isinstance(node, list):
        return [step for item in node for step in _steps(item)]
    if isinstance(node, dict):
        if inner := node.get("itemListElement"):
            return _steps(inner)
        node = node.get("text") or node.get("name")
    return [text] if (text := _clean(node)) else []


def _duration(value: Any) -> str:
    match = re.fullmatch(
        r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:[\d.]+S)?)?",
        str(value or "").strip(),
    )
    if not match:
        return ""
    days, hours, minutes = (int(x or 0) for x in match.groups())
    hours, minutes = divmod(days * 1440 + hours * 60 + minutes, 60)
    return " ".join(
        p
        for p in (f"{hours} h" if hours else "", f"{minutes} min" if minutes else "")
        if p
    )


def as_on_site(data: dict[str, Any]) -> dict[str, Any] | None:
    """The recipe exactly as the site describes it, for when the AI is not available."""
    ingredients = data.get("recipeIngredient") or data.get("ingredients") or []
    servings = data.get("recipeYield")
    if isinstance(servings, list):
        servings = max(map(str, servings), key=len, default="")
    recipe = {
        "title": _clean(data.get("name")),
        "servings": _clean(servings),
        "time": _duration(data.get("totalTime")),
        "ingredients": [
            x
            for i in (ingredients if isinstance(ingredients, list) else [ingredients])
            if (x := _clean(i))
        ],
        "steps": _steps(data.get("recipeInstructions")),
    }
    return (
        recipe
        if recipe["title"] and recipe["ingredients"] and recipe["steps"]
        else None
    )
