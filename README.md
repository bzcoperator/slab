<img src="images/logo.svg" width="112" alt="Slab logo">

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

## Install

1. In HACS, add this repository as a custom repository of type *Integration* and download Slab. Or copy `custom_components/slab` to the `custom_components` folder of your configuration.
2. Restart Home Assistant.
3. Go to **Settings > Devices & services > Add integration**, choose **Slab**, and pick your display and AI.

## Use

- **From your phone:** share a recipe page to Home Assistant.
- **When a site blocks Home Assistant:** your phone tells you. Select the recipe text and share that instead. Slab does not work around blocks.
- **From a button, or by voice:** use the action `slab.show_recipes` in an automation. It opens your list of recipes, or the newest one with `show: newest`.

On the integration's page, **Configure** has the units, translation, language of the display (English or Portuguese), number of recipes to keep, timer sound and which phones count.

## Good to know

- The recipe text goes to the AI you choose. Nothing else is sent anywhere.
- The display can't log in, so its pages have a long random address. Anyone with that address can see, star and remove recipes, and nothing else.
- The page is opened with [DashCast](https://github.com/stestagg/dashcast), a Cast app that the display loads from the internet by itself. You don't have to install it.
- The AI can make mistakes. Check temperatures and times that matter for food safety.

## Credits

The look is inspired by the Open Edge theme. The font is [IBM Plex Mono](https://github.com/IBM/plex), under the SIL Open Font License.
