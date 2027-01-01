"""Constants for Slab."""

from typing import Final

DOMAIN: Final = "slab"
VERSION: Final = "0.3.0"

EVENT_SHARE: Final = "mobile_app.share"

CONF_DISPLAY: Final = "display"
CONF_AI_TASK: Final = "ai_task"
CONF_TOKEN: Final = "token"
CONF_UNITS: Final = "units"
CONF_RECIPE_LANGUAGE: Final = "recipe_language"
CONF_LANGUAGE: Final = "language"
CONF_KEEP: Final = "keep"
CONF_IDLE_HOURS: Final = "idle_hours"
CONF_VOLUME: Final = "volume"
CONF_SHARES: Final = "shares"
CONF_PHONES: Final = "phones"
CONF_NOTIFY: Final = "notify"
CONF_URL: Final = "url"

UNITS_METRIC: Final = "metric"
UNITS_ORIGINAL: Final = "original"

DEFAULTS: Final = {
    CONF_UNITS: UNITS_METRIC,
    CONF_RECIPE_LANGUAGE: "",
    CONF_LANGUAGE: "en",
    CONF_KEEP: 10,
    CONF_IDLE_HOURS: 1,
    CONF_VOLUME: 100,
    CONF_SHARES: True,
    CONF_PHONES: [],
    CONF_NOTIFY: True,
    CONF_URL: "",
}

# Text shared from a browser that is longer than this is a recipe, not a caption
MIN_TEXT: Final = 300
# Without a link, a shorter selection is a recipe too
MIN_TEXT_ALONE: Final = 80
MAX_TEXT: Final = 60_000
MAX_PAGE_BYTES: Final = 5_000_000
