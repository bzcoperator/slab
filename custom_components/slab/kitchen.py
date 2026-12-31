"""Takes a recipe from a phone to the display."""

import asyncio
import hmac
import logging
import re
from collections.abc import Mapping
from contextlib import suppress
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.network import NoURLAvailableError, get_url
from yarl import URL

from .ai import async_simplify
from .const import (
    CONF_AI_TASK,
    CONF_DISPLAY,
    CONF_IDLE_HOURS,
    CONF_KEEP,
    CONF_LANGUAGE,
    CONF_NOTIFY,
    CONF_PHONES,
    CONF_RECIPE_LANGUAGE,
    CONF_SHARES,
    CONF_TOKEN,
    CONF_UNITS,
    CONF_URL,
    CONF_VOLUME,
    DEFAULTS,
    DOMAIN,
    MAX_TEXT,
    MIN_TEXT,
    MIN_TEXT_ALONE,
)
from .display import async_open
from .page import PageBuilder
from .reader import ReadError, as_on_site, async_read
from .recipes import Recipes
from .texts import LANGUAGES, TEXTS

_LOGGER = logging.getLogger(__name__)
MOBILE_APP = "mobile_app"

type SlabEntry = ConfigEntry[Kitchen]


def shared_recipe(data: Mapping[str, Any]) -> tuple[str, str]:
    """The text and the link in a share. A long text is a recipe by itself, a short one may hold a link."""
    text = str(data.get("text") or data.get("entered") or "").strip()
    link = str(data.get("url") or "").strip()
    if (
        not link
        and len(text) <= MIN_TEXT
        and (found := re.search(r"https?://\S+", text))
    ):
        link = found[0].rstrip(".,;)\"'")
    if not link.startswith(("http://", "https://")):
        link = ""
    enough = MIN_TEXT if link else MIN_TEXT_ALONE
    return text[:MAX_TEXT] if len(text) > enough else "", link


class Kitchen:
    """Everything that belongs to one display."""

    def __init__(self, hass: HomeAssistant, entry: SlabEntry) -> None:
        """Read the settings."""
        self.hass = hass
        self.entry = entry
        self.options = {**DEFAULTS, **entry.options}
        if self.options[CONF_LANGUAGE] not in LANGUAGES:
            self.options[CONF_LANGUAGE] = DEFAULTS[CONF_LANGUAGE]
        self.text = TEXTS[self.options[CONF_LANGUAGE]]
        self.recipes = Recipes(hass, int(self.options[CONF_KEEP]))
        self.base = f"/api/{DOMAIN}/{entry.data[CONF_TOKEN]}"
        self._pages: PageBuilder
        self._busy: set[str] = set()
        self._one_at_a_time = asyncio.Lock()

    async def async_start(self) -> None:
        """Load the recipes and start listening for shares."""
        await self.recipes.async_load()
        self._pages = await self.hass.async_add_executor_job(
            PageBuilder,
            self.base,
            self.options[CONF_LANGUAGE],
            self.options[CONF_IDLE_HOURS],
            self.options[CONF_VOLUME] / 100,
        )

    # ---------- pages ----------

    def allows(self, token: str) -> bool:
        """Whether this is the token of this display."""
        return hmac.compare_digest(token.encode(), self.entry.data[CONF_TOKEN].encode())

    async def async_page(self, rid: str | None) -> str | None:
        """The page of one recipe, or of the newest. None if it is gone."""
        if not rid and not self.recipes.all:
            return self._pages.empty()
        recipe = self.recipes.get(rid) if rid else self.recipes.all[0]
        if recipe is None:
            return None
        return await self.hass.async_add_executor_job(
            self._pages.build, recipe["id"], recipe["data"]
        )

    def address(self) -> str:
        """Where the display finds Home Assistant."""
        if self.options[CONF_URL]:
            return self.options[CONF_URL].rstrip("/")
        try:
            url = URL(get_url(self.hass, allow_cloud=False))
        except NoURLAvailableError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="no_address"
            ) from err
        # Google displays look names up on the internet, where homeassistant.local does not exist
        api = self.hass.config.api
        if url.scheme == "http" and api and (url.host or "").endswith(".local"):
            url = url.with_host(api.local_ip)
        return str(url).rstrip("/")

    async def async_show(
        self, rid: str | None = None, *, recipe_list: bool = False
    ) -> None:
        """Show a recipe, the newest recipe or the list."""
        url = f"{self.address()}{self.base}/page"
        if rid:
            url += f"?recipe={rid}"
        if recipe_list:
            url += "#home"
        await async_open(
            self.hass, self.entry.data[CONF_DISPLAY], url, self._pages.version
        )

    # ---------- shares ----------

    @callback
    def handle_share(self, event: Event) -> None:
        """Something was shared from a phone."""
        text, link = shared_recipe(event.data)
        phone = self._phone(event)
        if (
            not self.options[CONF_SHARES]
            or not (text or link)
            or not self._wanted(phone)
        ):
            return
        if (key := text or link) in self._busy:  # shared twice because it took a moment
            return
        self._busy.add(key)
        self.entry.async_create_background_task(
            self.hass, self._async_share(key, text, link, phone), f"{DOMAIN} share"
        )

    async def _async_share(
        self, key: str, text: str, link: str, phone: ConfigEntry | None
    ) -> None:
        try:
            async with self._one_at_a_time:
                problem = await self._async_take(text, link)
        except Exception:
            _LOGGER.exception("Could not take in a shared recipe")
            problem = "ai_failed" if text else "unreadable"
        finally:
            self._busy.discard(key)
        if problem and self.options[CONF_NOTIFY]:
            await self._async_notify(phone, problem, link)

    async def _async_take(self, text: str, link: str) -> str | None:
        """Read, simplify, keep and show a recipe. Returns what went wrong, as a key in texts.py."""
        site: dict[str, Any] | None = None
        if not text:
            try:
                site, text = await async_read(self.hass, link)
            except ReadError as err:
                _LOGGER.debug("Could not read %s: %s", link, err)
                return str(err)
        problem = None
        try:
            recipe = await async_simplify(
                self.hass,
                text,
                self.entry.data.get(CONF_AI_TASK),
                self.options[CONF_UNITS],
                self.options[CONF_RECIPE_LANGUAGE] or "",
            )
        except HomeAssistantError as err:
            _LOGGER.warning("The AI could not simplify a recipe: %s", err)
            recipe, problem = as_on_site(site) if site else None, "as_on_site"
            if recipe is None:
                return "ai_failed"
        if recipe is None:
            return "no_recipe"
        rid = await self.recipes.async_add(recipe, link)
        try:
            await self.async_show(rid)
        except HomeAssistantError as err:
            _LOGGER.warning("The recipe is saved, but could not be shown: %s", err)
            return "no_display"
        return problem

    def _phone(self, event: Event) -> ConfigEntry | None:
        """The phone a share came from. Android and iPhone name it differently."""
        phones = self.hass.config_entries.async_entries(MOBILE_APP)
        ids = {
            event.data.get(k)
            for k in ("device_id", "sourceDevicePermanentID", "sourceDeviceID")
        } - {None}
        for phone in phones:
            if phone.data.get("device_id") in ids:
                return phone
        user = event.context.user_id
        mine = [p for p in phones if user and p.data.get("user_id") == user]
        return mine[0] if len(mine) == 1 else None

    def _wanted(self, phone: ConfigEntry | None) -> bool:
        if not (wanted := self.options[CONF_PHONES]):
            return True
        if phone is None:
            return False
        devices = dr.async_entries_for_config_entry(
            dr.async_get(self.hass), phone.entry_id
        )
        return any(device.id in wanted for device in devices)

    async def _async_notify(
        self, phone: ConfigEntry | None, problem: str, link: str
    ) -> None:
        service = None
        if phone:
            # Only here: without phones, its requirements may not be installed
            from homeassistant.components.mobile_app.util import get_notify_service  # noqa: PLC0415

            with suppress(KeyError):  # the app has no permission to notify
                service = get_notify_service(self.hass, phone.data["webhook_id"])
        if not service:
            _LOGGER.warning("%s (%s)", self.text[problem], link or "shared text")
            return
        data = {"tag": DOMAIN} | ({"clickAction": link, "url": link} if link else {})
        try:
            await self.hass.services.async_call(
                "notify",
                service,
                {
                    "title": self.text["notice"],
                    "message": self.text[problem],
                    "data": data,
                },
                blocking=True,
            )
        except HomeAssistantError as err:
            _LOGGER.warning("Could not notify the phone: %s", err)
