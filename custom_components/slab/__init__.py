"""Slab: share a recipe from your phone and cook from it on a smart display."""

import probatio
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from .const import DOMAIN, EVENT_SHARE
from .kitchen import Kitchen, SlabEntry
from .recipes import Recipes
from .views import PageView, RecipesView

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up the pages and the action."""
    hass.http.register_view(PageView)
    hass.http.register_view(RecipesView)

    async def show_recipes(call: ServiceCall) -> None:
        entries = hass.config_entries.async_loaded_entries(DOMAIN)
        if not entries:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="not_set_up"
            )
        await entries[0].runtime_data.async_show(
            recipe_list=call.data["show"] == "list"
        )

    hass.services.async_register(
        DOMAIN,
        "show_recipes",
        show_recipes,
        probatio.Schema(
            {probatio.Optional("show", default="list"): probatio.In(["list", "newest"])}
        ),
    )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: SlabEntry) -> bool:
    """Set up one display."""
    kitchen = Kitchen(hass, entry)
    await kitchen.async_start()
    entry.runtime_data = kitchen
    entry.async_on_unload(hass.bus.async_listen(EVENT_SHARE, kitchen.handle_share))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: SlabEntry) -> bool:
    """Nothing to take down: shares stop with the entry, and the pages answer 404 without it."""
    return True


async def async_remove_entry(hass: HomeAssistant, entry: SlabEntry) -> None:
    """Delete the recipes along with the integration."""
    await Recipes(hass, 0).async_forget()
