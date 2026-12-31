"""The recipes that are kept. Starred ones stay; of the rest, the newest few."""

import time
from collections.abc import Callable
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import DOMAIN
from .page import slug

type Recipe = dict[str, Any]


class Recipes:
    """Stored as {"id", "at", "star", "data"}, newest first."""

    def __init__(self, hass: HomeAssistant, keep: int) -> None:
        """Set up the store."""
        self._store: Store[dict[str, list[Recipe]]] = Store(
            hass, 1, f"{DOMAIN}.recipes"
        )
        self._keep = keep
        self.all: list[Recipe] = []

    async def async_load(self) -> None:
        """Read the recipes from disk."""
        self.all = (await self._store.async_load() or {}).get("recipes", [])

    async def async_forget(self) -> None:
        """Delete the file."""
        await self._store.async_remove()

    def get(self, rid: str) -> Recipe | None:
        """One recipe."""
        return next((e for e in self.all if e["id"] == rid), None)

    async def async_add(self, data: dict[str, Any]) -> str:
        """Add a recipe, or replace the one with the same title."""
        rid = slug(str(data["title"]))
        old = self.get(rid)
        new = {
            "id": rid,
            "at": time.time(),
            "star": bool(old and old["star"]),
            "data": data,
        }
        await self._async_change(
            lambda recipes: [new, *(e for e in recipes if e["id"] != rid)]
        )
        return rid

    async def async_star(self, rid: str, star: bool) -> None:
        """Keep a recipe, or let it drop off the list again."""
        await self._async_change(
            lambda recipes: [
                {**e, "star": star} if e["id"] == rid else e for e in recipes
            ]
        )

    async def async_remove(self, rid: str) -> None:
        """Remove a recipe."""
        await self._async_change(lambda recipes: [e for e in recipes if e["id"] != rid])

    async def _async_change(
        self, change: Callable[[list[Recipe]], list[Recipe]]
    ) -> None:
        recipes = sorted(change(self.all), key=lambda e: -e["at"])
        newest = [e["id"] for e in recipes if not e["star"]][: self._keep]
        self.all = [e for e in recipes if e["star"] or e["id"] in newest]
        await self._store.async_save({"recipes": self.all})
