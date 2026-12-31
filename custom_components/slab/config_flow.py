"""Setup and settings."""

import secrets
from typing import Any

import probatio
from homeassistant.components.ai_task.const import DATA_PREFERENCES
from homeassistant.config_entries import (
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import selector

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
    UNITS_METRIC,
    UNITS_ORIGINAL,
)
from .texts import LANGUAGES


def _number(
    low: int, high: int, unit: str | None = None, step: int = 1, slider: bool = False
) -> probatio.All:
    config = selector.NumberSelectorConfig(
        min=low,
        max=high,
        step=step,
        mode=selector.NumberSelectorMode.SLIDER
        if slider
        else selector.NumberSelectorMode.BOX,
    )
    if unit:
        config["unit_of_measurement"] = unit
    return probatio.All(selector.NumberSelector(config), probatio.Coerce(int))


SETUP = probatio.Schema(
    {
        probatio.Required(CONF_DISPLAY): selector.EntitySelector(
            selector.EntitySelectorConfig(
                filter={"integration": "cast", "domain": "media_player"}
            )
        ),
        probatio.Optional(CONF_AI_TASK): selector.EntitySelector(
            selector.EntitySelectorConfig(domain="ai_task")
        ),
    }
)

OPTIONS = probatio.Schema(
    {
        probatio.Required(CONF_UNITS): selector.SelectSelector(
            selector.SelectSelectorConfig(
                options=[UNITS_METRIC, UNITS_ORIGINAL], translation_key=CONF_UNITS
            )
        ),
        probatio.Optional(CONF_RECIPE_LANGUAGE): selector.LanguageSelector(),
        probatio.Required(CONF_LANGUAGE): selector.SelectSelector(
            selector.SelectSelectorConfig(
                options=[
                    selector.SelectOptionDict(value=k, label=v)
                    for k, v in LANGUAGES.items()
                ],
                mode=selector.SelectSelectorMode.DROPDOWN,
            )
        ),
        probatio.Required(CONF_KEEP): _number(1, 50),
        probatio.Required(CONF_IDLE_HOURS): _number(1, 12, "h"),
        probatio.Required(CONF_VOLUME): _number(0, 100, "%", 5, slider=True),
        probatio.Required(CONF_SHARES): selector.BooleanSelector(),
        probatio.Optional(CONF_PHONES): selector.DeviceSelector(
            selector.DeviceSelectorConfig(integration="mobile_app", multiple=True)
        ),
        probatio.Required(CONF_NOTIFY): selector.BooleanSelector(),
        probatio.Optional(CONF_URL): selector.TextSelector(
            selector.TextSelectorConfig(type=selector.TextSelectorType.URL)
        ),
    }
)


def _errors(hass: HomeAssistant, data: dict[str, Any]) -> dict[str, str]:
    if (
        not data.get(CONF_AI_TASK)
        and not hass.data[DATA_PREFERENCES].gen_data_entity_id
    ):
        return {CONF_AI_TASK: "no_default_ai"}
    return {}


class SlabConfigFlow(ConfigFlow, domain=DOMAIN):
    """Choose the display and the AI."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: Any) -> SlabOptionsFlow:
        """The settings."""
        return SlabOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """First setup."""
        errors = _errors(self.hass, user_input) if user_input else {}
        if user_input and not errors:
            language = self.hass.config.language.split("-")[0]
            return self.async_create_entry(
                title="Slab",
                data={**user_input, CONF_TOKEN: secrets.token_urlsafe(32)},
                options={
                    **DEFAULTS,
                    CONF_LANGUAGE: language
                    if language in LANGUAGES
                    else DEFAULTS[CONF_LANGUAGE],
                },
            )
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(SETUP, user_input),
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose another display or AI."""
        entry = self._get_reconfigure_entry()
        errors = _errors(self.hass, user_input) if user_input else {}
        if user_input and not errors:
            return self.async_update_reload_and_abort(
                entry, data={**user_input, CONF_TOKEN: entry.data[CONF_TOKEN]}
            )
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                SETUP, user_input or entry.data
            ),
            errors=errors,
        )


class SlabOptionsFlow(OptionsFlowWithReload):
    """Change the settings."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """One page with everything."""
        errors = {}
        if user_input is not None:
            if url := user_input.get(CONF_URL):
                try:
                    cv.url_no_path(url)
                except probatio.Invalid:
                    errors[CONF_URL] = "bad_address"
            if not errors:
                # A field that was emptied is missing, so it goes back to its default
                return self.async_create_entry(data={**DEFAULTS, **user_input})
        values = user_input or {**DEFAULTS, **self.config_entry.options}
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(OPTIONS, values),
            errors=errors,
        )
