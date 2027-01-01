<img src="https://raw.githubusercontent.com/bzcoperator/slab/main/custom_components/slab/brand/icon@2x.png" width="112" alt="Slab logo">

# Slab

Slab is a Home Assistant integration that takes a recipe from your phone and puts it on your Nest Hub, one step at a time.

For over four years, my Nest Hub showed me the time. That was it. Meanwhile I was standing right next to it, cooking from my phone or a tablet.

Now I find a recipe on a website, tap share and pick Home Assistant. A few seconds later it's on the Hub, and I can put the phone away.

![A recipe is shared from a phone to Home Assistant, opens on a Nest Hub in the kitchen, and is cooked step by step](images/demo.gif)

## What it does to a recipe

This is how recipes are usually written:

> Tip the potatoes into your largest roasting tray, drizzle over 2 tablespoons of the olive oil, then add the garlic and a teaspoon of the salt and give everything a really good toss (I use my hands for this!). Pop the tray in the oven for 25 minutes, and in the meantime you can get on with the chicken.

This is the same step in Slab:

![The same step on the display, with a timer button and the amounts](images/cooking.png)

It reads the recipe from the page, leaves out the chatter, and has the AI you set up in Home Assistant rewrite it as short steps. Cups and ounces become grams, unless you tell it not to.

## Things I wanted while cooking

| Everything out first | Timers that stay with you |
|:---:|:---:|
| ![Checklist of ingredients, with the amounts doubled](images/get-ready.png) | ![Step 3, with the timer of step 2 still counting](images/timer.png) |
| Tick things off as you find them. Cook half, double or triple, and the amounts follow. Oven times stay as they are. | Tap the time in a step and it starts. It keeps counting while you move on to the next step. |
| **The whole list, one tap away** | **No interruptions** |
| ![Ingredients in a panel next to the step](images/ingredients.png) | ![A bar offers the new recipe below the step](images/share.png) |
| Each step shows how much goes in, so you rarely need it. It's there when you do. | Share another recipe while you're cooking and it waits in a small bar until you want it. |
| **The last ten recipes** | **Recipes in your language** |
| ![List of recent and starred recipes](images/recipes.png) | ![A step of a tomato rice recipe in Portuguese](images/portuguese.png) |
| Star the good ones and they stay. A recipe you're halfway through is blue, and opens where you left it. | Recipes stay in the language they were written in, or get translated to yours. The buttons speak English, German, Spanish, French, Italian or Portuguese. |

Need a timer for something else, like pasta or tea? Tap **Timer** above your recipes and pick the minutes. It rings as long as Slab is on the display.

It's not a recipe manager. There's no library to look after and no other app to run.

## What you need

- Home Assistant 2026.10.4 or newer, with its app on your phone
- A Nest Hub. Other Google Cast displays should work, but I've only tried mine.
- An AI in Home Assistant that supports AI Tasks, such as Google Gemini, OpenAI or Ollama

<!-- ha-marketplace:exclude-start -->
## Install

[![Open your Home Assistant instance and open Slab in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=bzcoperator&repository=slab&category=integration)

1. Open Slab with the button above. Or go to **Settings > Marketplace**, select **Add from link**, and enter `bzcoperator/slab`. Home Assistant may ask you to connect GitHub first.
2. Select **Install**. The setup of Slab opens when it's done.

On Home Assistant 2026.10, use HACS: open the three-dot menu, select **Custom repositories**, add `https://github.com/bzcoperator/slab` as an **Integration**, download Slab and restart Home Assistant.

To install by hand, copy the folder `custom_components/slab` into the `custom_components` folder of your configuration and restart Home Assistant.
<!-- ha-marketplace:exclude-end -->

## Set up

[![Open your Home Assistant instance and start setting up Slab.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=slab)

Or go to **Settings > Devices & services > Add integration** and choose **Slab**. Then pick your display and your AI. Leave the AI empty to use Home Assistant's default.

Then open a recipe on your phone and share it to Home Assistant.

To open your recipes without the phone, use the action `slab.show_recipes` in an automation. Mine runs when I hold a Zigbee button.

## When it doesn't work

If a shared recipe doesn't make it to the display, the phone you shared it from gets a notification that says why. When everything works, it stays quiet. The Home Assistant app needs permission to send notifications, and you can turn them off under **Configure**.

**The site blocks Home Assistant.** Some do, and Slab doesn't try to sneak past them. Select the recipe text on the page and share that instead.

**The display stays blank.** It has to reach Home Assistant over your home network, not through a public address. Fill in the local address under **Configure**.

**A step has no timer button.** Slab finds times written in English, German, Spanish, French, Italian, Dutch and Portuguese. In other languages the recipe works, but most timers don't show up. Having recipes translated, under **Configure**, gets around it.

**The AI got something wrong.** It happens. Check any temperature or time that matters for food safety against the original.

**The translation sounds odd.** I speak English and Portuguese. If you know better in your language, tell me or send a fix.

Anything else, [open an issue](https://github.com/bzcoperator/slab/issues) and tell me which display and which AI you use.

<details>
<summary><b>All settings</b></summary>

Under **Settings > Devices & services > Slab > Configure**:

| Setting | Default |
|---|---|
| Units: metric, or as in the recipe | Metric |
| Translate recipes to another language | Off |
| Language on the display: English, German, Spanish, French, Italian or Portuguese | Your Home Assistant language, or English |
| Recipes to keep, on top of the starred ones | 10 |
| Go back to the clock after | 1 hour |
| Timer sound | 100% |
| Open recipes shared from phones, and from which phones | On, all phones |
| Notify the phone when something goes wrong | On |
| Home Assistant address, if the display stays blank | Found automatically |

To change the display or the AI, use **Reconfigure** in the three-dot menu.

</details>

<details>
<summary><b>Privacy, and how it works</b></summary>

Slab runs on your own Home Assistant, and your recipes are stored there. The recipe pages only open on your home network.

Three things use the internet: fetching the recipe page, your AI if it's a cloud one, and [DashCast](https://github.com/stestagg/dashcast), the small app the Hub loads to open the page. You don't have to install DashCast.

If you delete Slab from Home Assistant, your saved recipes go with it.

</details>

## Thanks

To the Open Edge theme, which inspired the look, and to [IBM Plex Mono](https://github.com/IBM/plex) for the font (SIL Open Font License).
