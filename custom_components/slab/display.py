"""Opens a page on a Cast display.

This is the only file that knows about DashCast, a Cast app the display loads from the
internet by itself. A Cast app of our own could replace it here.
"""

import logging

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_component import DATA_INSTANCES
from pychromecast import Chromecast
from pychromecast.config import APP_DASHCAST
from pychromecast.controllers.dashcast import DashCastController
from pychromecast.error import PyChromecastError, UnsupportedNamespace
from pychromecast.response_handler import WaitResponse

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)
TIMEOUT = 20


def _open(chromecast: Chromecast, url: str, close_first: bool) -> None:
    if close_first:
        chromecast.quit_app()
    controller = DashCastController()
    chromecast.register_handler(controller)
    try:
        for retry in (True, False):
            started = WaitResponse(TIMEOUT, "open the page")
            controller.launch(callback_function=started.callback)
            started.wait_response()
            try:
                # force: the page replaces the app instead of sitting in a frame
                controller.send_message_nocheck(
                    {"url": url, "force": True, "reload": False, "reload_time": 0},
                    inc_session_id=True,
                )
                return
            except UnsupportedNamespace:
                # The page that is open does not listen. Close it and start again.
                if not retry:
                    raise
                chromecast.quit_app()
    finally:
        chromecast.unregister_handler(controller)


async def async_open(
    hass: HomeAssistant, entity_id: str, url: str, version: str
) -> None:
    """Open a page, in place of whatever the display shows."""
    component = hass.data.get(DATA_INSTANCES, {}).get("media_player")
    entity = component.get_entity(entity_id) if component else None
    # Home Assistant offers no public way to send a message to a Cast app
    chromecast = getattr(entity, "_chromecast", None)
    if chromecast is None:
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="display_unavailable",
            translation_placeholders={"display": entity_id},
        )
    state = hass.states.get(entity_id)
    attributes = state.attributes if state else {}
    # One of our pages takes over a new recipe by itself. A website or an outdated page can't.
    # The page shows its version in the address of the hidden picture that keeps the display awake.
    outdated = attributes.get("app_id") == APP_DASHCAST and version not in str(
        attributes.get("media_content_id")
    )
    try:
        await hass.async_add_executor_job(_open, chromecast, url, outdated)
    except PyChromecastError as err:
        _LOGGER.debug(
            "Could not open the page on %s", entity_id, exc_info=True
        )  # the address is a secret
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="display_failed",
            translation_placeholders={"display": entity_id},
        ) from err
