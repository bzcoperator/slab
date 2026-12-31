"""From a share to the display, and everything that can go wrong on the way."""

import asyncio
import html
import json
import re
from pathlib import Path
from unittest.mock import MagicMock, PropertyMock, patch

import pytest
from aiohttp import web
from homeassistant import config_entries
from homeassistant.core import Context
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import translation
from pychromecast.error import RequestFailed, UnsupportedNamespace

from custom_components.slab import ai as ai_module
from custom_components.slab import const, display, page, reader
from custom_components.slab.kitchen import shared_recipe
from custom_components.slab.texts import LANGUAGES, TEXTS
from custom_components.slab.views import from_home

from .conftest import DISPLAY, RECIPE

LINK = "https://food.example/potatoes"
TEXT = "Toss the potatoes in the oil and roast them. " * 20
LD = {
    "@graph": [
        {"@type": "WebPage"},
        {
            "@type": ["Recipe"],
            "name": "Lemon &amp; potatoes",
            "recipeYield": ["4", "4 servings"],
            "totalTime": "PT1H20M",
            "recipeIngredient": ["1 lb potatoes", "2 tbsp oil"],
            "recipeInstructions": [
                {
                    "@type": "HowToSection",
                    "itemListElement": [
                        {"@type": "HowToStep", "text": "<p>Toss.</p>"},
                        {"@type": "HowToStep", "name": "Roast."},
                    ],
                }
            ],
        },
    ]
}
PAGE = f'<html><script type="application/ld+json">{json.dumps(LD)}</script><p>Story</p></html>'


async def share(hass, **data):
    hass.bus.async_fire(
        "mobile_app.share", {"device_id": "abc", **data}, context=Context(user_id="me")
    )
    await hass.async_block_till_done(wait_background_tasks=True)


# ---------- setup and settings ----------


async def test_setup(hass, ready, opened):
    flow = await hass.config_entries.flow.async_init(
        "slab", context={"source": config_entries.SOURCE_USER}
    )
    assert flow["type"] is FlowResultType.FORM
    flow = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"display": DISPLAY}
    )
    assert flow["errors"] == {"ai_task": "no_default_ai"}
    done = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"display": DISPLAY, "ai_task": "ai_task.x"}
    )
    assert done["type"] is FlowResultType.CREATE_ENTRY
    assert len(done["data"]["token"]) > 40
    assert done["options"]["language"] == "en"
    again = await hass.config_entries.flow.async_init(
        "slab", context={"source": config_entries.SOURCE_USER}
    )
    assert again["reason"] == "single_instance_allowed"


async def test_settings(hass, entry, opened):
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    base = {
        "units": "original",
        "language": "pt",
        "keep": 5,
        "idle_hours": 2,
        "volume": 0,
        "shares": True,
        "notify": False,
    }
    flow = await hass.config_entries.options.async_configure(
        flow["flow_id"], {**base, "url": "http://x:1/path"}
    )
    assert flow["errors"] == {"url": "bad_address"}
    old = entry.runtime_data
    done = await hass.config_entries.options.async_configure(
        flow["flow_id"], {**base, "url": "http://10.0.0.2:8123"}
    )
    assert done["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    new = entry.runtime_data
    assert (
        new is not old and new._pages.version != old._pages.version
    )  # outdated pages are recognised
    assert "Próximo passo" in await new.async_page(None)
    assert new.address() == "http://10.0.0.2:8123"


async def test_reconfigure_keeps_the_address(hass, entry):
    flow = await entry.start_reconfigure_flow(hass)
    done = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"display": DISPLAY, "ai_task": "ai_task.other"}
    )
    assert done["reason"] == "reconfigure_successful"
    assert (entry.data["token"], entry.data["ai_task"]) == ("secret", "ai_task.other")


async def test_settings_in_every_language(hass, entry):
    """Home Assistant finds our texts, and shows them in the language of the person."""
    seen = set()
    for language in LANGUAGES:
        texts = await translation.async_get_translations(
            hass, language, "options", ["slab"]
        )
        seen.add(texts["component.slab.options.step.init.data.keep"])
    assert len(seen) == len(LANGUAGES)


def test_translations_match():
    import custom_components.slab as c

    def leaves(x, path=""):
        if isinstance(x, dict):
            return {
                k: v
                for key, value in x.items()
                for k, v in leaves(value, f"{path}.{key}").items()
            }
        return {path: x}

    folder = Path(c.__file__).parent / "translations"
    settings = {
        p.stem: leaves(json.loads(p.read_text("utf-8"))) for p in folder.glob("*.json")
    }
    assert (
        settings.keys() == LANGUAGES.keys()
    )  # what the display speaks, the settings speak
    for texts in settings.values():
        assert texts.keys() == settings["en"].keys()
        for key, english in settings["en"].items():
            assert texts[key].strip() and re.findall(
                r"{\w+}|http\S+\d", texts[key]
            ) == re.findall(r"{\w+}|http\S+\d", english)
    assert TEXTS.keys() == LANGUAGES.keys()
    for texts in TEXTS.values():
        assert texts.keys() == TEXTS["en"].keys() and all(texts.values())


# ---------- shares ----------


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        ({"url": LINK}, ("", LINK)),
        ({"text": f"Look at this: {LINK}."}, ("", LINK)),
        ({"entered": "", "text": "Potatoes", "url": LINK}, ("", LINK)),  # iPhone
        ({"text": TEXT, "url": LINK}, (TEXT.strip(), LINK)),
        ({"text": "Milk, eggs"}, ("", "")),
        ({"text": "Whisk 3 eggs. " * 8}, (("Whisk 3 eggs. " * 8).strip(), "")),
        ({"url": "file:///etc/passwd"}, ("", "")),
        ({"text": None, "url": None}, ("", "")),
    ],
)
def test_what_was_shared(data, expected):
    assert shared_recipe(data) == expected


async def test_link(hass, entry, opened, ai, phone, aioclient_mock):
    aioclient_mock.get(LINK, text=PAGE, headers={"Content-Type": "text/html"})
    await share(hass, url=LINK)
    assert opened == [
        ("http://192.168.1.10:8123/api/slab/secret/page?recipe=lemon-potatoes", False)
    ]
    assert (
        "1 lb potatoes" in ai.call_args.kwargs["instructions"]
        and "Story" not in ai.call_args.kwargs["instructions"]
    )
    assert "Metric only" in ai.call_args.kwargs["instructions"]
    assert "HomeAssistant" in aioclient_mock.mock_calls[0][3]["User-Agent"]
    assert not phone.messages


async def test_text(hass, entry, opened, ai, phone):
    await share(hass, text=TEXT, url=LINK)
    assert len(opened) == 1 and TEXT.strip() in ai.call_args.kwargs["instructions"]


@pytest.mark.parametrize(
    ("status", "body", "kind", "message"),
    [
        (403, "no", "text/html", "blocked"),
        (404, PAGE, "text/html", "unreadable"),
        (200, "short", "text/html", "unreadable"),
        (200, "%PDF", "application/pdf", "unreadable"),
    ],
)
async def test_page_not_readable(
    hass, entry, opened, ai, phone, aioclient_mock, status, body, kind, message
):
    aioclient_mock.get(LINK, status=status, text=body, headers={"Content-Type": kind})
    await share(hass, url=LINK)
    assert not opened and not ai.called
    assert [m.data["message"] for m in phone.messages] == [TEXTS["en"][message]]
    assert phone.messages[0].data["data"]["clickAction"] == LINK


async def test_no_recipe(hass, entry, opened, ai, phone):
    ai.return_value.data = {"title": "News", "ingredients": [], "steps": []}
    await share(hass, text=TEXT)
    assert not opened and phone.messages[0].data["message"] == TEXTS["en"]["no_recipe"]


async def test_ai_down(hass, entry, opened, ai, phone, aioclient_mock):
    ai.side_effect = HomeAssistantError("quota")
    aioclient_mock.get(LINK, text=PAGE, headers={"Content-Type": "text/html"})
    await share(hass, url=LINK)  # the site's own recipe is still good to cook from
    data = entry.runtime_data.recipes.all[0]["data"]
    assert data == {
        "title": "Lemon & potatoes",
        "servings": "4 servings",
        "time": "1 h 20 min",
        "ingredients": ["1 lb potatoes", "2 tbsp oil"],
        "steps": ["Toss.", "Roast."],
    }
    assert (
        len(opened) == 1
        and phone.messages[0].data["message"] == TEXTS["en"]["as_on_site"]
    )
    await share(hass, text=TEXT)
    assert (
        len(opened) == 1
        and phone.messages[1].data["message"] == TEXTS["en"]["ai_failed"]
    )


async def test_display_off_the_network(hass, entry, ai, phone):
    with patch("custom_components.slab.display._open", side_effect=RequestFailed("x")):
        await share(hass, text=TEXT)
    assert phone.messages[0].data["message"] == TEXTS["en"]["no_display"]
    assert len(entry.runtime_data.recipes.all) == 1


async def test_unexpected_error_still_tells_the_phone(hass, entry, ai, phone):
    ai.side_effect = RuntimeError("bug")
    await share(hass, text=TEXT)
    assert len(phone.messages) == 1 and not entry.runtime_data._busy


async def test_shared_twice(hass, entry, opened, ai, phone):
    gate = asyncio.Event()

    async def slow(*a, **k):
        await gate.wait()
        return MagicMock(data=RECIPE)

    ai.side_effect = slow
    for _ in range(3):
        hass.bus.async_fire("mobile_app.share", {"text": TEXT})
    await asyncio.sleep(0)
    gate.set()
    await hass.async_block_till_done(wait_background_tasks=True)
    assert ai.call_count == 1 and len(opened) == 1


@pytest.mark.parametrize("options", [{"shares": False}, {"phones": ["another"]}])
async def test_share_not_wanted(hass, entry, opened, ai, phone, options):
    hass.config_entries.async_update_entry(entry, options=options)
    await hass.config_entries.async_reload(entry.entry_id)
    await share(hass, text=TEXT)
    assert not ai.called and not phone.messages


async def test_chosen_phone(hass, entry, opened, ai, phone):
    hass.config_entries.async_update_entry(
        entry, options={"phones": [phone.device.id], "notify": False}
    )
    await hass.config_entries.async_reload(entry.entry_id)
    await share(hass, text=TEXT)
    ai.side_effect = HomeAssistantError("x")
    await share(hass, text=TEXT + "2")
    assert len(opened) == 1 and not phone.messages


async def test_iphone(hass, entry, ai, phone):
    ai.side_effect = HomeAssistantError("x")
    for ids in (
        {"sourceDevicePermanentID": "abc"},
        {"sourceDeviceID": "pixel"},
    ):  # second one: found by its user
        hass.bus.async_fire(
            "mobile_app.share", {**ids, "text": TEXT}, context=Context(user_id="me")
        )
        await hass.async_block_till_done(wait_background_tasks=True)
    assert len(phone.messages) == 2


async def test_unloaded(hass, entry, opened, ai, phone, hass_client_no_auth):
    await hass.config_entries.async_unload(entry.entry_id)
    await share(hass, text=TEXT)
    assert not ai.called
    client = await hass_client_no_auth()
    assert (await client.get("/api/slab/secret/page")).status == 404


# ---------- AI ----------


async def test_ai_request(hass, ready):
    with patch.object(
        ai_module.ai_task, "async_generate_data", return_value=MagicMock(data=RECIPE)
    ) as call:
        await ai_module.async_simplify(hass, "x", None, "original", "pt")
    text = call.call_args.kwargs["instructions"]
    assert "Metric only" not in text and '"pt"' in text and "{" not in text
    assert set(map(str, call.call_args.kwargs["structure"].schema)) == {
        "title",
        "servings",
        "time",
        "ingredients",
        "steps",
    }


# ---------- pages ----------


async def test_pages(hass, entry, hass_client_no_auth):
    client = await hass_client_no_auth()
    base = "/api/slab/secret"
    assert "Recipes" in await (await client.get(f"{base}/page")).text()
    assert await (await client.get(f"{base}/recipes")).json() == []
    assert (await client.get(f"{base}/page?recipe=")).status == 200
    await entry.runtime_data.recipes.async_add(RECIPE)
    page = await client.get(f"{base}/page?recipe=lemon-potatoes")
    assert (
        page.headers["Cache-Control"] == "no-store"
        and "Lemon potatoes" in await page.text()
    )
    assert (await client.get(f"{base}/page?recipe=gone")).status == 404
    assert (await client.get(f"{base}/page?recipe=")).status == 200
    for path in (
        "/api/slab/wrong/page",
        "/api/slab/wrong/recipes",
        "/api/slab/%C3%A9/page",
    ):
        assert (await client.get(path)).status == 404
    assert (
        await client.post(
            "/api/slab/wrong/recipes", json={"id": "lemon-potatoes", "remove": True}
        )
    ).status == 404
    for bad in ({}, [], {"id": "x"}, {"id": ["lemon-potatoes"]}):
        assert (await client.post(f"{base}/recipes", json=bad)).status == 400
    assert (await client.post(f"{base}/recipes", data=b"{")).status == 400
    assert (
        await client.post(
            f"{base}/recipes", json={"id": "lemon-potatoes", "star": True}
        )
    ).status == 200
    assert (await (await client.get(f"{base}/recipes")).json())[0]["star"] is True
    await client.post(f"{base}/recipes", json={"id": "lemon-potatoes", "remove": True})
    assert await (await client.get(f"{base}/recipes")).json() == []


@pytest.mark.parametrize(
    ("remote", "allowed"),
    [
        ("192.168.1.30", True),
        ("10.0.0.5", True),
        ("127.0.0.1", True),
        ("fd00::5", True),
        ("8.8.8.8", False),
        ("2606:4700::1", False),
        ("", False),
        (None, False),
        ("nonsense", False),
    ],
)
def test_only_from_home(hass, remote, allowed):
    assert from_home(hass, remote) is allowed


async def test_outside_is_refused(hass, entry, hass_client_no_auth, caplog):
    await entry.runtime_data.recipes.async_add(RECIPE)
    client = await hass_client_no_auth()
    base = "/api/slab/secret"

    async def statuses():
        return [
            (await client.get(f"{base}/page")).status,
            (await client.get(f"{base}/recipes")).status,
            (
                await client.post(
                    f"{base}/recipes", json={"id": "lemon-potatoes", "remove": True}
                )
            ).status,
        ]

    with patch.object(
        web.BaseRequest, "remote", new_callable=PropertyMock, return_value="8.8.8.8"
    ):
        assert await statuses() == [404, 404, 404]
    assert (
        "8.8.8.8" in caplog.text
        and "secret" not in caplog.text.split("Refused")[1].splitlines()[0]
    )
    with patch(
        "custom_components.slab.views.is_cloud_connection", return_value=True
    ):  # through Nabu Casa
        assert await statuses() == [404, 404, 404]
    assert len(entry.runtime_data.recipes.all) == 1
    assert await statuses() == [200, 200, 200]


async def test_apostrophes_and_ampersands(hass, entry, opened, ai, phone):
    ai.return_value = MagicMock(
        data={
            "title": "Mac & cheese",
            "ingredients": ["200 g baker's flour", "1 tsp salt &amp; pepper"],
            "steps": ["Don't stir. || 200 g baker's flour", "Serve."],
        }
    )
    await share(hass, text=TEXT)
    recipes = entry.runtime_data.recipes
    assert recipes.all[0]["data"]["ingredients"] == [
        "200 g baker's flour",
        "1 tsp salt & pepper",
    ]

    def shown(page):
        return html.unescape(
            re.sub(
                r"<style>.*?</style>|<script>.*?</script>|<[^>]+>",
                "",
                page,
                flags=re.DOTALL,
            )
        )

    text = shown(await entry.runtime_data.async_page("mac-cheese"))
    assert "Don't stir." in text and "baker's flour" in text and "salt & pepper" in text
    # Recipes that an earlier version stored with the codes in them
    recipes.all[0]["data"]["steps"] = ["Don&#x27;t stir. || 200 g baker&#x27;s flour"]
    assert "&" not in shown(await entry.runtime_data.async_page("mac-cheese")).replace(
        "Mac & cheese", ""
    ).replace("salt & pepper", "")


def test_units_of_the_recipe():
    page_text, _ = page.mark("Add 1 cup water, 2 lb beef and bake at 350 °F")
    assert (
        page_text.count("class=q") == 2 and "<b>350 °F</b>" in page_text
    )  # an oven is not scaled


@pytest.mark.parametrize(
    ("text", "low", "high"),
    [
        ("1 1/2 hours", 90, 90),
        ("1/2 hour", 30, 30),
        ("1½ hours", 90, 90),
        ("1.5 h", 90, 90),
        ("2½ min", 2.5, 2.5),
        ("1h30", 90, 90),
        ("1h30min", 90, 90),
        ("1 h 30 min", 90, 90),
        ("1 hour, 20 minutes", 80, 80),
        ("1 hora e meia", 90, 90),
        ("meia hora", 30, 30),
        ("half an hour", 30, 30),
        ("1 hour and a half", 90, 90),
        ("20 to 25 minutes", 20, 25),
        ("2-2 1/2 hours", 120, 150),
        ("5 or 6 min", 5, 6),
        ("30 seconds", 0.5, 0.5),
    ],
)
def test_timers(text, low, high):
    _, timers = page.mark(f"Bake {text}, then rest.")
    assert timers == [(text, low * 60, high * 60)]
    assert page.total(text) == (low * 60, high * 60)


@pytest.mark.parametrize(
    ("text", "low", "high"),
    [
        ("20 minutos", 20, 20),
        ("2 horas y media", 150, 150),
        ("media hora", 30, 30),
        ("10 o 12 minutos", 10, 12),
        ("20 minutes", 20, 20),
        ("2 heures", 120, 120),
        ("1 heure 30", 90, 90),
        ("1 heure et demie", 90, 90),
        ("demi-heure", 30, 30),
        ("1 heure et 15 minutes", 75, 75),
        ("20 à 25 minutes", 20, 25),
        ("30 secondes", 0.5, 0.5),
        ("20 Minuten", 20, 20),
        ("20 bis 25 Minuten", 20, 25),
        ("1 Stunde und 10 Minuten", 70, 70),
        ("2 Stunden", 120, 120),
        ("1 1/2 Stunden", 90, 90),
        ("anderthalb Stunden", 90, 90),
        ("halbe Stunde", 30, 30),
        ("1 Std. 15 Min", 75, 75),
        ("1 hr. 15 min", 75, 75),
        ("30 Sekunden", 0.5, 0.5),
        ("20 minuti", 20, 20),
        ("1 minuto", 1, 1),
        ("1 ora", 60, 60),
        ("2 ore", 120, 120),
        ("1 ora e mezza", 90, 90),
        ("mezz'ora", 30, 30),
        ("20 minuten", 20, 20),
        ("1 uur", 60, 60),
        ("anderhalf uur", 90, 90),
        ("half uur", 30, 30),
        ("10 tot 15 minuten", 10, 15),
    ],
)
def test_timers_in_other_languages(text, low, high):
    _, timers = page.mark(html.escape(f"X {text}, y."))
    assert [t[1:] for t in timers] == [(low * 60, high * 60)]


@pytest.mark.parametrize(
    "text",
    [
        "2 EL Öl",
        "1 Prise Salz",
        "2 cucchiai d'olio",
        "2 cuillères à soupe d'huile",
        "1 c. à café de sel",
        "3 cucharadas de aceite",
        "2 eetlepels olie",
    ],
)
def test_spoons_in_other_languages(text):
    """The unit is part of the amount, in bold, and the name follows without its article."""
    chip = html.unescape(page.chip(text))
    amount, name = re.fullmatch(
        r"<span class=chip><b><i [^>]+>\d</i> (.+?)</b>(.+)</span>", chip
    ).groups()
    assert (
        f"{amount} {name}".split()[-1]
        in ("Öl", "Salz", "olio", "huile", "sel", "aceite", "olie")
        and " " not in name
    )


def test_words_that_are_not_times():
    assert [t[0] for t in page.mark("Rest 2 hours. 15 minutes later, serve.")[1]] == [
        "2 hours",
        "15 minutes",
    ]
    for text in (
        "Add 2 oranges",
        "2 minced onions",
        "3 Secchi",
        "4 hearts of romaine",
        "2 Orecchiette",
        "Teilen in 2 Teile",
        "3 Elstar",
    ):
        assert not page.mark(text)[1] and "<b>" not in page.mark(text)[0], text


def test_time_followed_by_an_amount():
    _, timers = page.mark("Rest 1 h 30 g sugar")
    assert [t[0] for t in timers] == ["1 h"]


@pytest.mark.parametrize(
    ("text", "amounts"),
    [
        ("1,000 g beef", "1000"),
        ("1.000 ml de leite", "1000"),
        ("1,250 kg batatas", "1.25"),
        ("0,125 g saffron", "0.125"),
        ("Tipo 00 flour, 500 g", "500"),
        ("5% fat yoghurt, 200 g", "200"),
        ("1 (400 g) tin", "1"),
        ("1-2 eggs", "1-2"),
        ("1 1/2 cups milk", "1.5"),
        ("12,500 g flour", "12500"),
    ],
)
def test_amounts(text, amounts):
    assert re.findall(r'data-v="([^"]+)"', page.scalable(text)) == [amounts]


async def test_same_name_other_recipe(hass, entry):
    recipes = entry.runtime_data.recipes
    pancakes = {**RECIPE, "title": "Pancakes"}
    assert (
        await recipes.async_add(pancakes, "https://a.example/p?utm_source=x#top")
        == "pancakes"
    )
    await recipes.async_star("pancakes", True)
    assert await recipes.async_add(pancakes, "https://b.example/p") == "pancakes-2"
    assert (
        await recipes.async_add(
            {**pancakes, "title": "Pancakes, easy"}, "https://a.example/p?fbclid=1"
        )
        == "pancakes"
    )
    assert {(e["id"], e["star"]) for e in recipes.all} == {
        ("pancakes", True),
        ("pancakes-2", False),
    }
    # Shared as text: the same ingredients are the same recipe, others are not
    other = {**RECIPE, "title": "Pancakes", "ingredients": ["3 bananas", "1 cup oats"]}
    assert await recipes.async_add(other) == "pancakes-3"
    assert await recipes.async_add(other) == "pancakes-3"
    # Titles in another alphabet leave little for an id
    assert await recipes.async_add(
        {**RECIPE, "title": "Борщ 1"}
    ) != await recipes.async_add({**RECIPE, "title": "Суп 1"})


async def test_old_encoding(hass, entry, opened, ai, phone, aioclient_mock):
    body = (
        '<meta http-equiv="Content-Type" content="text/html; charset=iso-8859-1"><p>'
        + "Açúcar e pão. " * 30
    )
    aioclient_mock.get(
        LINK, content=body.encode("latin-1"), headers={"Content-Type": "text/html"}
    )
    await share(hass, url=LINK)
    assert "Açúcar e pão." in ai.call_args.kwargs["instructions"]


def test_related_recipes_and_forms():
    full = {
        "@type": "http://schema.org/Recipe",
        "name": "Real",
        "recipeInstructions": "Fry.",
    }
    data, _ = reader.parse(
        f'<script type="application/ld+json">{json.dumps([{"@type": "Recipe", "name": "Teaser"}, full])}</script>'
    )
    assert data["name"] == "Real"
    assert "story" in reader.parse("<form><p>" + "story " * 80 + "</form>")[1]


async def test_what_is_kept(hass, entry, hass_storage):
    recipes = entry.runtime_data.recipes
    await recipes.async_add({**RECIPE, "title": "Old favourite"})
    await recipes.async_star("old-favourite", True)
    for n in range(12):
        await recipes.async_add({**RECIPE, "title": f"Recipe {n}"})
    assert len(recipes.all) == 11 and recipes.all[-1]["id"] == "old-favourite"
    await recipes.async_add(
        {**RECIPE, "title": "Old favourite"}
    )  # shared again: on top, still starred
    assert recipes.all[0]["star"] and len(recipes.all) == 11
    assert len(hass_storage["slab.recipes"]["data"]["recipes"]) == 11
    await hass.config_entries.async_remove(entry.entry_id)
    assert "slab.recipes" not in hass_storage


async def test_nothing_from_a_site_becomes_code(hass, entry):
    evil = '</script><script>alert(1)</script>"><img src=x onerror=alert(1)>'
    rid = await entry.runtime_data.recipes.async_add(
        {
            "title": evil,
            "servings": evil,
            "time": evil,
            "ingredients": [f"1 {evil}"],
            "steps": [f"Mix {evil} || 1 {evil}"],
        }
    )
    page = await entry.runtime_data.async_page(rid)
    assert (
        "<img src=x" not in page
        and "<script>alert" not in page
        and page.count("<script") == 1
    )


# ---------- display ----------


async def test_action(hass, entry, opened):
    await hass.services.async_call("slab", "show_recipes", {}, blocking=True)
    await hass.services.async_call(
        "slab", "show_recipes", {"show": "newest"}, blocking=True
    )
    assert [u.rpartition("/")[2] for u, _ in opened] == ["page#home", "page"]


async def test_outdated_page_is_closed_first(hass, entry, opened):
    version = entry.runtime_data._pages.version
    for shown in (f"/x.png?slab={version}", "/x.png?slab=old", None):
        hass.states.async_set(
            DISPLAY, "idle", {"app_id": "84912283", "media_content_id": shown}
        )
        await entry.runtime_data.async_show()
    hass.states.async_set(DISPLAY, "playing", {"app_id": "CC1AD845"})
    await entry.runtime_data.async_show()
    assert [close for _, close in opened] == [False, True, True, False]


async def test_no_display(hass, entry, opened):
    hass.config_entries.async_update_entry(
        entry, data={**entry.data, "display": "media_player.gone"}
    )
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call("slab", "show_recipes", {}, blocking=True)


async def test_local_name_is_replaced(hass, entry):
    hass.config.internal_url = "http://homeassistant.local:8123"
    hass.config.api = MagicMock(local_ip="192.168.1.20", use_ssl=False)
    assert entry.runtime_data.address() == "http://192.168.1.20:8123"


class FakeCast:
    """A display, down to the messages."""

    def __init__(self, listens):
        self.listens, self.log = listens, []

    def register_handler(self, controller):
        self.controller = controller
        controller.launch = self._launch
        controller.send_message_nocheck = self._send

    def unregister_handler(self, controller):
        self.log.append("unregister")

    def quit_app(self):
        self.log.append("quit")

    def _launch(self, callback_function):
        self.log.append("launch")
        callback_function(True, {})

    def _send(self, data, inc_session_id):
        self.log.append(data["url"])
        if not self.listens.pop(0):
            raise UnsupportedNamespace("x")


def test_page_that_does_not_listen_is_replaced():
    cast = FakeCast([False, True])
    display._open(cast, "u", False)
    assert cast.log == ["launch", "u", "quit", "launch", "u", "unregister"]
    cast = FakeCast([False, False])
    with pytest.raises(UnsupportedNamespace):
        display._open(cast, "u", True)
    assert cast.log[0] == "quit" and cast.log[-1] == "unregister"


# ---------- reading ----------


@pytest.mark.parametrize(
    ("iso", "text"),
    [("PT45M", "45 min"), ("P1DT2H", "26 h"), ("PT0M", ""), ("soon", ""), (None, "")],
)
def test_duration(iso, text):
    assert reader._duration(iso) == text


def test_deeply_nested_data_is_survived():
    with pytest.raises(reader.ReadError):
        reader.parse('<script type="application/ld+json">' + "[" * 200000 + "</script>")


def test_version():
    """The manifest, the code and the changelog agree on the version."""
    root = Path(__file__).parent.parent
    version = json.loads(
        (root / "custom_components/slab/manifest.json").read_text("utf-8")
    )["version"]
    assert version == const.VERSION
    assert f"\n## {version}\n" in (root / "CHANGELOG.md").read_text("utf-8")
