"""Turns a recipe into a page for a smart display. Nothing in here needs Home Assistant.

A recipe is {"title", "servings", "time", "ingredients": [...], "steps": [...]}. A step is
"what to do || amount ingredient; amount ingredient".
"""

import base64
import hashlib
import html
import json
import re
import unicodedata
from pathlib import Path

from .texts import TEXTS

FRONTEND = Path(__file__).parent / "frontend"


# ---------- reading the AI's answer ----------


def tidy(value):
    """The items of a list or text, without bullets, numbering or HTML codes such as &amp;."""
    items = value if isinstance(value, list) else str(value or "").splitlines()
    out = [
        re.sub(r"^\s*(?:[-*•]\s+|\d+[.)]\s+)", "", html.unescape(str(i))).strip()
        for i in items
    ]
    return [i for i in out if i]


def lines(value):
    """The same, safe to put in a page."""
    return [html.escape(i) for i in tidy(value)]


def split_steps(steps):
    """Split at sentence ends when the AI returned everything as one block."""
    if len(steps) == 1 and len(steps[0]) > 200:
        steps = re.split(r"(?<=[.!?])\s+(?=[A-ZÀ-ÖØ-Þ0-9])", steps[0])
    return steps


NUM = r"\d+(?:[.,]\d+)?(?:\s?[¼½¾⅓⅔⅛]|\s\d/\d|/\d)?|[¼½¾⅓⅔⅛]"
# Words in English, Portuguese, Spanish, French, German, Italian and Dutch
UNIT = (
    r"(?:kg|g|ml|cl|dl|l|°\s?[CF]|cm|mm|inch(?:es)?|cups?|fl\.?\s?oz|oz|ounces?|lbs?|pounds?|tsp|tbsp|teaspoons?|tablespoons?|pinch(?:es)?"
    r"|c\.\s?(?:de\s)?(?:sopa|ch[áa])|colher(?:es)?(?:\sde\s(?:sopa|ch[áa]))?"
    r"|cucharad(?:it)?as?|cdas?|cdtas?|tazas?|pizcas?"
    r"|c\.\s?à\s?(?:s(?:oupe)?|c(?:afé)?)\b\.?|cuill[eè]res?\sà\s(?:soupe|café)|tasses?|pincées?"
    r"|EL|TL|Esslöffel|Teelöffel|Tassen?|Prisen?"
    r"|cucchia(?:io|i|ini|ino)|tazz[ae]|pizzic(?:o|hi)"
    r"|eetlepels?|theelepels?|kopjes?|snufjes?)"
)
HOUR, MIN, SEC = (
    r"(?:hours?|hrs?|horas?|heures?|Stunden?|Std|or[ae]|uur|uren|h)",
    r"(?:minutes?|mins?|minutos?|Minuten?|minut[io]|minuut)",
    r"(?:seconds?|secs?|segundos?|secondes?|Sekunden?|Sek|second[io]|seconden)",
)
OVERNIGHT = r"\b(?:overnight|days?|dias?|noite|d[ií]as?|noche|jours?|nuit|Tage?n?|Nacht|giorn[io]|notte|dag(?:en)?)\b"
AND = r"(?:and|e|y|et|und|en)"
HALF = r"(?:and a half|e meia|y media|et demie|e mezz[ao])"
HALF_HOUR = (
    r"(?:half an hour|meia hora|media hora|demi-heure|halbe Stunde"
    r"|mezz(?:'|’|&#x27;)?\s?ora|half\s?uur)"
)
HOUR_AND_HALF = r"(?:(?:andert|einein)halb(?:e|en)?\sStunden?|anderhalf\suur)"
TO = r"(?:-|–|to|or|a|ou|à|o|bis|oder|tot|of)"
N = rf"(?:{NUM})"
RANGE = rf"(?:\s?{TO}\s?{N})?"
MARK = re.compile(
    # 1h30, 1 heure 30, 1 h 30 min, 1 1/2 hours, 1 hora e meia, half an hour, 20-25 min
    rf"(?P<time>\b(?:(?P<hh>\d{{1,2}})\s?h(?:eures?)?\s?(?P<mm>[0-5]\d)(?:\s?{MIN})?(?!\w)(?!\s?{UNIT}(?!\w))"
    rf"|(?P<halfhour>{HALF_HOUR})\b|(?P<ninety>{HOUR_AND_HALF})\b"
    rf"|(?P<h>{N}){RANGE}\s?{HOUR}\b(?:(?:(?<=Std)\.|(?<=hr)\.|,)?\s?{AND}?\s?(?P<hm>\d+)\s?{MIN}\b|\s(?P<half>{HALF})\b)?"
    rf"|(?P<m>{N}){RANGE}\s?{MIN}\b|(?P<s>{N}){RANGE}\s?{SEC}\b))"
    rf"|(?P<qty>(?<![\w&#])(?:{NUM})(?:\s?[-–]\s?(?:{NUM}))?\s?{UNIT}(?!\w))",
    re.IGNORECASE,
)
STOP = set(
    """the and for with into from until large small medium fresh ground light dark brown lean hot cold
extra whole serve plus each other taste optional cut chopped sliced diced minced peeled
para com dos das uma uns umas grande grandes pequeno pequena fresco fresca picado picada quanto baste servir
tsp tbsp teaspoon tablespoon cup colher colheres sopa cha pinch
con los las del una unos unas fresca frescas grandes cucharada cucharadas cucharadita taza
avec les des aux une dans frais fraîche soupe café cuillère cuillères pincée
und der die das den dem mit ein eine einen etwas frisch frische große kleine esslöffel teelöffel prise tasse
della delle degli fresco fresche grandi cucchiaio cucchiai cucchiaino tazza
het een van met vers verse grote kleine eetlepel theelepel""".split()
)
FRACTION = {"¼": 0.25, "½": 0.5, "¾": 0.75, "⅓": 1 / 3, "⅔": 2 / 3, "⅛": 0.125}


def value(text):
    """Number for "700", "1.5", "2,5", "1/2", "1 1/4" or "1¼"."""
    total = 0.0
    for part in re.findall(r"\d+/\d+|\d+(?:[.,]\d+)?|[¼½¾⅓⅔⅛]", text):
        if part in FRACTION:
            total += FRACTION[part]
        elif "/" in part:
            top, bottom = part.split("/")
            total += int(top) / (int(bottom) or 1)
        else:
            total += float(part.replace(",", "."))
    return total


def fraction(number, fallback):
    """1.25 -> 1¼; anything without a neat fraction stays as written."""
    whole = int(number)
    for sign, part in FRACTION.items():
        if abs(number - whole - part) < 0.01:
            return f"{whole or ''}{sign}"
    return fallback


def scalable(text):
    """Wrap the first amount so the page can multiply it."""
    for m in re.finditer(
        rf"(?<![\w&#])({NUM})(?:(?:\s?[-–]\s?|\s(?:a|to|à|bis|tot)\s)({NUM}))?", text
    ):
        after = text[m.end() :]
        # "1,000 g" and "1.000 ml" are a thousand; "1,250 kg" is not
        big = re.match(r"\s?(?:g|ml)\b", after, re.IGNORECASE)
        parts = [
            value(re.sub(r"^([1-9]\d{0,2})[.,](\d{3})$", r"\1\2", n) if big else n)
            for n in m.groups()
            if n
        ]
        if not any(parts) or re.match(r"\s?%", after):  # "00 flour", "5% fat yoghurt"
            continue
        metric = re.match(r"\s?(?:k?g|[cdm]?l|cm|mm)\b", after, re.IGNORECASE)
        shown = (
            m[0]
            if metric
            else re.sub(r"\d+[.,]\d+", lambda d: fraction(value(d[0]), d[0]), m[0])
        )
        return (
            f'{text[: m.start()]}<i class=q data-v="{"-".join(f"{p:.6g}" for p in parts)}"'
            f"{' data-m=1' if metric else ''}>{shown}</i>{after}"
        )
    return text


def span(m):
    """Low and high seconds of a duration such as "20-25 min" or "1 h 30 min"."""
    if m["halfhour"]:
        return 1800, 1800
    if m["ninety"]:
        return 5400, 5400
    if m["hh"]:
        seconds = int(m["hh"]) * 3600 + int(m["mm"]) * 60
        return seconds, seconds
    unit = 3600 if m["h"] else 60 if m["m"] else 1
    first = value(m["h"] or m["m"] or m["s"])
    second = re.match(rf"{N}\s?{TO}\s?({N})", m["time"], re.IGNORECASE)
    last = max(first, value(second[1])) if second else first
    extra = int(m["hm"] or 0) * 60 + (1800 if m["half"] else 0)
    return int(first * unit) + extra, int(last * unit) + extra


def total(text):
    """Low and high seconds for "55 min + 1-2 h marinating", or None if any part has no number."""
    text = re.sub(r"\([^)]*\)", "", str(text or ""))
    if re.search(OVERNIGHT, text, re.IGNORECASE):
        return None
    found = [
        next((m for m in MARK.finditer(part) if m["time"]), None)
        for part in text.split("+")
    ]
    if not all(found):
        return None
    return tuple(sum(x) for x in zip(*map(span, found)))


def words(text):
    """The words that tell ingredients apart, in the singular."""
    found = re.findall(r"[^\W\d_]{3,}", html.unescape(text).lower())
    return {re.sub(r"(?<=\w{3})(?:(?<=o)es|s)$", "", w) for w in found if w not in STOP}


def used(step, ingredients):
    """Indexes of the ingredients a step mentions; the closest match wins."""
    in_step = words(step)
    names = [words(re.sub(r"^[^:]{1,30}:", "", i).split(", ")[0]) for i in ingredients]
    amount = [
        (re.search(rf"(?:{NUM})\s?{UNIT}?", html.unescape(i), re.IGNORECASE) or [""])[
            0
        ].strip()
        for i in ingredients
    ]
    plain = html.unescape(step)
    score = [
        len(n & in_step)
        + (0.5 if a and re.search(rf"(?<![\d.,/]){re.escape(a)}(?!\w)", plain) else 0)
        if n & in_step
        else 0
        for n, a in zip(names, amount)
    ]
    hits = set()
    for word in in_step:
        rivals = [i for i, n in enumerate(names) if word in n]
        if rivals:
            best = max(score[i] for i in rivals)
            top = [i for i in rivals if score[i] == best]
            if (
                len(top) == 1 or best > 1
            ):  # a bare "oil" that fits two oils marks neither
                hits.update(top)
    return sorted(hits)


def gather(ingredients):
    """Checklist for the get-ready screen; "To serve: 4 bay leaves" goes under a "To serve" heading."""
    out, last = [], None
    for i, item in enumerate(ingredients):
        m = re.match(r"([^:\d]{2,30}):\s+(.+)", item)
        group, text = (m[1], m[2]) if m else (None, item)
        if group and group != last:
            out.append(f"<li class=group>{group}</li>")
        last = group
        out.append(f'<li data-i="{i}"><span>{scalable(text)}</span></li>')
    return "".join(out)


# ---------- the page ----------


def mark(step):
    """Step text as HTML with its amounts and times in bold, plus its timers."""
    timers = []

    def bold(m):
        if m["time"]:
            low, high = span(m)
            if low:
                timers.append((m[0], low, high))
            return f"<b>{m[0]}</b>"
        fixed = re.search(r"(?:°\s?[CF]|cm|mm|inch(?:es)?)$", m[0], re.IGNORECASE)
        return f"<b>{m[0] if fixed else scalable(m[0])}</b>"

    return MARK.sub(bold, step), timers


def chip(item):
    """An amount such as "350 g lean lamb" as a chip, with the number in bold."""
    m = re.match(
        rf"((?:{NUM})(?:\s?[-–]\s?(?:{NUM}))?(?:\s?{UNIT}(?!\w))?)\s*(.+)",
        item,
        re.IGNORECASE,
    )
    if not m:
        return f"<span class=chip>{scalable(html.escape(item))}</span>"
    name = re.sub(r"^(?:(?:of|de|di)\s+|d['’])", "", m[2])
    return f"<span class=chip><b>{scalable(html.escape(m[1]))}</b>{html.escape(name)}</span>"


def icon(path):
    """One line icon."""
    return f'<svg viewBox="0 0 24 24"><path d="{path}"/></svg>'


CLOCK = icon("M4 13a8 8 0 1 0 16 0a8 8 0 1 0-16 0M12 9v4l3 2M9 2h6")
CROSS, NEXT = icon("M6 6l12 12M18 6L6 18"), icon("M5 12h14M13 6l6 6-6 6")
BACK, MENU, CLOSE = (
    icon("M19 12H5M11 6l-6 6 6 6"),
    icon("M4 6h16M4 12h16M4 18h10"),
    icon("M15 6l-6 6 6 6"),
)


def step_html(raw, ingredients, number, text):
    """One step as a card, and its plain text for the list of steps."""
    what, _, tail = raw.partition("||")
    items = [i.strip() for i in html.unescape(tail).split(";") if i.strip()]
    # The AI sometimes lists what it just made ("cake batter"): no amount and not an ingredient, so skip it
    items = [
        i for i in items if re.search(rf"{NUM}", i) or used(html.escape(i), ingredients)
    ]
    body, timers = mark(what.strip())
    buttons = "".join(
        f'<button class="t main" data-s="{low}" data-h="{high}" data-l="{label}">{CLOCK}<span>{label}</span></button>'
        for label, low, high in timers
    )
    use = ",".join(
        map(str, used(html.escape("; ".join(items)) if items else what, ingredients))
    )
    card = (
        f'<li data-use="{use}"><div class=top><span>{text["step"]} {number}</span><span class=badge></span><span class=gap></span>'
        f"<span class=eta></span><span class=clock></span></div><p>{body}</p>"
    )
    if buttons:
        card += f"<div class=chips>{buttons}</div>"
    if items:
        card += f'<div class="chips{" lots" if len(items) > 6 else ""}">{"".join(map(chip, items))}</div>'
    return card + "</li>", re.sub(r"<[^>]+>", "", body)


def slug(title):
    """The id of a recipe: its title in plain letters."""
    plain = (
        unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode().lower()
    )
    name = re.sub(r"[^a-z0-9]+", "-", plain).strip("-")[:60].strip("-")
    return name or hashlib.sha1(title.encode()).hexdigest()[:12]


# Minutes offered on the home screen. +1 on a running timer covers the rest.
QUICK = (1, 3, 5, 10, 15, 20, 30, 45, 60)


class PageBuilder:
    """Builds pages with one set of settings. Reads its files once, so create it outside the event loop."""

    def __init__(self, base, language="en", idle_hours=1, volume=1.0):
        self.language, self.text = language, TEXTS[language]
        self.css, self.js = (
            (FRONTEND / name).read_text("utf-8") for name in ("page.css", "page.js")
        )
        fonts = []
        for family, name, extra in (
            ("Plex", "plex", ""),
            (
                "Frac",
                "fractions",
                "size-adjust:130%;unicode-range:U+BC-BE;",
            ),  # fractions, larger, to read from afar
        ):
            for weight in (400, 700):
                data = base64.b64encode(
                    (FRONTEND / f"{name}-{weight}.woff2").read_bytes()
                ).decode()
                fonts.append(
                    f"@font-face{{font-family:{family};font-weight:{weight};{extra}"
                    f"src:url(data:font/woff2;base64,{data}) format('woff2')}}"
                )
        self.fonts = "".join(fonts)
        settings = {
            "base": base,
            "lang": language,
            "idle": idle_hours,
            "volume": volume,
            "text": self.text,
        }
        source = (
            self.css
            + self.js
            + Path(__file__).read_text("utf-8")
            + json.dumps(settings, sort_keys=True)
        )
        # Changes with every update and every setting, so an outdated page on the display can be recognised
        self.version = hashlib.sha1(source.encode()).hexdigest()[:8]
        self.settings = html.escape(
            json.dumps({**settings, "version": self.version}, ensure_ascii=False)
        )

    def empty(self):
        """The list lives inside a recipe page, so there is one even before the first recipe."""
        return self.build(
            "none",
            {"title": self.text["recipes"], "ingredients": ["-"], "steps": ["-"]},
        )

    def build(self, rid, data):
        """The whole page for one recipe."""
        text = self.text
        ingredients = lines(data.get("ingredients"))
        steps = split_steps(lines(data.get("steps")))
        title = html.escape(str(data.get("title") or text["notice"]))
        time_text, servings = (
            html.escape(str(data.get(k) or "")) for k in ("time", "servings")
        )
        meta = "".join(
            f"<span>{part}</span>" for part in (time_text, scalable(servings)) if part
        )
        cards, plain = zip(
            *(step_html(s, ingredients, n, text) for n, s in enumerate(steps, 1))
        )
        seconds = ",".join(map(str, total(data.get("time")) or ()))
        scale = (
            "<div class=scale>"
            + "".join(
                f'<button data-x="{x}">{label}&times;</button>'
                for x, label in ((0.5, "½"), (1, 1), (2, 2), (3, 3))
            )
            + "</div>"
        )
        return f"""<!doctype html>
<html lang="{self.language}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title><style>{self.fonts}{self.css}</style></head>
<body class="ready shut" data-page="{self.settings}">
<div id=left data-id="{rid}" data-total="{seconds}">
<button id=rail>{MENU}<span class=gauge>{"<i></i>" * 34}</span><b id=pos></b></button>
<div id=info><button id=shut>{CLOSE}</button><h1 class=cut2>{title}</h1><div class=meta>{meta}</div>
<div id=tabs><button class=on>{text["ingredients"]}</button><button>{text["steps"]}</button></div>
<div class=pane>{scale}<div class=note>{text["not_scaled_long"]}</div>
<ul id=ing>{"".join(f"<li><span>{scalable(i)}</span></li>" for i in ingredients)}</ul></div>
<div class="pane hide"><ul id=list>{"".join(f"<li><span class=cut>{t}</span></li>" for t in plain)}</ul>
<button id=reset>{text["again"]}</button></div>
<button id=more>{text["all_recipes"]}</button></div></div>
<div id=right>
<div id=home><div class=top><h2>{text["recipes"]}</h2><button id=timer>{CLOCK}{text["timer"]}</button><button id=edit></button><span class=clock></span></div>
<div id=quick>{"".join(f"<button data-m={m}>{m}<small>min</small></button>" for m in QUICK)}</div><ul id=tiles></ul></div>
<div id=ready><div id=head><div><h1 class=cut>{title}</h1>
<div class=meta>{meta}<span class=note>{text["not_scaled"]}</span><span class=clock></span></div></div>{scale}</div>
<div id=pick><ul id=gather>{gather(ingredients)}</ul></div></div>
<ol id=steps>{"".join(cards)}<div id=end><div class=top><span class=gap></span><span class=clock></span></div>
<h2>{text["all_done"]}</h2><p>{title}</p></div></ol>
<div id=news><span class=cut><i>{text["new"]}</i><b></b></span><button class=main>{text["open"]}</button><button class=no>{CROSS}</button></div>
<div id=peek><i>{text["next"]}</i><span class=cut></span></div>
<footer><button id=leave><span class=cut></span></button><button id=all>{text["all_recipes"]}</button><button id=back>{BACK}</button>
<button id=again>{text["again"]}</button><div id=timers></div>
<button id=next class=main><span id=label></span>{NEXT}<span class=eta></span></button></footer></div>
<script>{self.js}</script></body></html>
"""
