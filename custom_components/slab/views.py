"""The pages the display loads.

A display can't log in, so the address holds a long random token instead. It gives access
to the recipes only, and only from the home network.
"""

import logging
from http import HTTPStatus
from ipaddress import ip_address
from typing import TYPE_CHECKING

from aiohttp import web
from homeassistant.core import HomeAssistant
from homeassistant.helpers.http import KEY_HASS, HomeAssistantView
from homeassistant.helpers.network import is_cloud_connection
from homeassistant.util.network import is_local

from .const import DOMAIN

if TYPE_CHECKING:
    from .kitchen import Kitchen

_LOGGER = logging.getLogger(__name__)
BASE = f"/api/{DOMAIN}/{{token}}"
HEADERS = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"}


def from_home(hass: HomeAssistant, remote: str | None) -> bool:
    """Whether a request comes from the home network. The same rule as for local webhooks."""
    if is_cloud_connection(hass):
        return False
    try:
        return is_local(ip_address(remote or ""))
    except ValueError:
        return False


def _kitchen(request: web.Request, token: str) -> Kitchen:
    hass: HomeAssistant = request.app[KEY_HASS]
    for entry in hass.config_entries.async_loaded_entries(DOMAIN):
        if entry.runtime_data.allows(token):
            if from_home(hass, request.remote):
                return entry.runtime_data
            _LOGGER.warning(
                "Refused to open a recipe page from outside the home network (%s)",
                request.remote,
            )
    raise web.HTTPNotFound


class PageView(HomeAssistantView):
    """One recipe as a page: ?recipe=<id>, or the newest."""

    url = f"{BASE}/page"
    name = f"api:{DOMAIN}:page"
    requires_auth = False

    async def get(self, request: web.Request, token: str) -> web.Response:
        """Build the page."""
        kitchen = _kitchen(request, token)
        page = await kitchen.async_page(request.query.get("recipe"))
        if page is None:
            raise web.HTTPNotFound
        return web.Response(text=page, content_type="text/html", headers=HEADERS)


class RecipesView(HomeAssistantView):
    """The list of recipes, and the star and remove buttons."""

    url = f"{BASE}/recipes"
    name = f"api:{DOMAIN}:recipes"
    requires_auth = False

    async def get(self, request: web.Request, token: str) -> web.Response:
        """List the recipes."""
        recipes = _kitchen(request, token).recipes.all
        return self.json(
            [
                {
                    "id": e["id"],
                    "title": e["data"]["title"],
                    "time": e["data"].get("time") or "",
                    "at": e["at"],
                    "star": e["star"],
                }
                for e in recipes
            ],
            headers=HEADERS,
        )

    async def post(self, request: web.Request, token: str) -> web.Response:
        """Keep, release or remove one."""
        recipes = _kitchen(request, token).recipes
        try:
            change = await request.json()
        except ValueError:
            change = None
        if not isinstance(change, dict) or not recipes.get(rid := change.get("id")):
            return self.json_message("Unknown recipe", HTTPStatus.BAD_REQUEST)
        if change.get("remove") is True:
            await recipes.async_remove(rid)
        else:
            await recipes.async_star(rid, change.get("star") is True)
        return self.json({"ok": True})
