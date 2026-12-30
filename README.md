<img src="https://raw.githubusercontent.com/bzcoperator/slab/main/custom_components/slab/brand/icon@2x.png" width="112" alt="Slab logo">

# Slab: recipes on your smart display

Share a recipe from your phone and cook from it on your Nest Hub, one step at a time.

![Cooking](images/cooking.png)

Open a recipe on your phone, share it to the Home Assistant app, and Slab:

1. reads the recipe from the page,
2. has your own Home Assistant AI rewrite it into short steps, in metric if you like,
3. opens it on your display, with the amounts for each step, timers, scaling and a list of recent recipes.

| Get ready | Your recipes |
|---|---|
| ![Get ready](images/get-ready.png) | ![Recipes](images/recipes.png) |

## You need

- Home Assistant 2026.10.4 or newer
- A Google Cast display that Home Assistant already knows. Tested on a Nest Hub.
- An AI in Home Assistant that supports AI Tasks, such as Google Gemini, OpenAI or Ollama
- The Home Assistant app on your phone

The display opens Home Assistant directly, so it has to be on the same network.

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

## Use

- **From your phone:** share a recipe page to Home Assistant.
- **When a site blocks Home Assistant:** your phone tells you. Select the recipe text and share that instead. Slab does not work around blocks.
- **From a button, or by voice:** use the action `slab.show_recipes` in an automation. It opens your list of recipes, or the newest one with `show: newest`.

## Settings

Go to **Settings > Devices & services > Slab** and choose **Configure**.

| Setting | Default |
|---|---|
| Units: metric, or as in the recipe | Metric |
| Translate recipes to another language | Off |
| Language on the display: English or Portuguese | Your Home Assistant language, or English |
| Recipes to keep, on top of the starred ones | 10 |
| Go back to the clock after | 1 hour |
| Timer sound | 100% |
| Open recipes shared from phones, and from which phones | On, all phones |
| Notify the phone when something goes wrong | On |
| Home Assistant address, if the display stays blank | Found automatically |

To choose another display or AI, open the three-dot menu there and choose **Reconfigure**.

## Good to know

- The recipe text goes to the AI you choose. Nothing else is sent anywhere.
- The display can't log in, so its pages have a long random address. Anyone with that address can see, star and remove recipes, and nothing else.
- The page is opened with [DashCast](https://github.com/stestagg/dashcast), a Cast app that the display loads from the internet by itself. You don't have to install it.
- The AI can make mistakes. Check temperatures and times that matter for food safety.

## Problems

Report them on the [issues page](https://github.com/bzcoperator/slab/issues), with your display, your AI and anything about Slab in your Home Assistant log.

To remove Slab, delete it under **Settings > Devices & services**. This also deletes your saved recipes. Then uninstall it in the Marketplace.

## Credits

The look is inspired by the Open Edge theme. The font is [IBM Plex Mono](https://github.com/IBM/plex), under the SIL Open Font License.
