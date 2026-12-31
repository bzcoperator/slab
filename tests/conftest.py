"""Shared pieces for the tests."""

from unittest.mock import MagicMock, patch

import pytest
from homeassistant.helpers.entity_component import DATA_INSTANCES
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry

DISPLAY = "media_player.kitchen"
RECIPE = {
    "title": "Lemon potatoes",
    "servings": "4 servings",
    "time": "50 min",
    "ingredients": ["500 g potatoes", "2 tbsp olive oil"],
    "steps": [
        "Toss the potatoes in the oil. || 500 g potatoes; 2 tbsp olive oil",
        "Roast 40 min at 200 °C fan.",
    ],
}


@pytest.fixture(autouse=True)
def _custom(enable_custom_integrations):
    """Load this integration."""


@pytest.fixture
async def ready(hass):
    """Home Assistant with the parts we build on, without a real display."""
    for domain in ("homeassistant", "http", "media_player", "notify"):
        assert await async_setup_component(hass, domain, {})
    hass.config.components.add("cast")
    assert await async_setup_component(hass, "ai_task", {})
    hass.config.internal_url = "http://192.168.1.10:8123"
    cast = MagicMock()
    cast.log = []
    entity = MagicMock(_chromecast=cast)
    hass.states.async_set(DISPLAY, "off")
    with patch.object(
        hass.data[DATA_INSTANCES]["media_player"],
        "get_entity",
        lambda e: entity if e == DISPLAY else None,
    ):
        yield cast


@pytest.fixture
def opened():
    """What was sent to the display: (address, close first)."""
    calls = []
    with patch(
        "custom_components.slab.display._open",
        lambda cast, url, close: calls.append((url, close)),
    ):
        yield calls


@pytest.fixture
async def entry(hass, ready, opened):
    """Slab, set up."""
    entry = MockConfigEntry(
        domain="slab",
        title="Slab",
        data={"display": DISPLAY, "ai_task": "ai_task.test", "token": "secret"},
        options={},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


@pytest.fixture
def ai():
    """The AI, answering with RECIPE."""
    with patch("custom_components.slab.ai.ai_task.async_generate_data") as call:
        call.return_value = MagicMock(data=RECIPE)
        yield call


@pytest.fixture
async def phone(hass, ready):
    """A phone with the app. Its notifications end up in the returned list."""
    from homeassistant.helpers import device_registry as dr
    from pytest_homeassistant_custom_component.common import async_mock_service

    phone = MockConfigEntry(
        domain="mobile_app",
        title="Pixel",
        data={
            "device_id": "abc",
            "device_name": "Pixel",
            "webhook_id": "hook",
            "user_id": "me",
        },
    )
    phone.add_to_hass(hass)
    phone.device = dr.async_get(hass).async_get_or_create(
        config_entry_id=phone.entry_id, identifiers={("mobile_app", "abc")}
    )
    hass.data["mobile_app"] = {
        "notify": MagicMock(registered_targets={"mobile_app_pixel": "hook"})
    }
    phone.messages = async_mock_service(hass, "notify", "mobile_app_pixel")
    return phone
