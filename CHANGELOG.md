# Changelog

Slab uses [semantic versioning](https://semver.org): the last number goes up for fixes, the middle one for new features, and the first one when an update needs something from you.

## 0.3.0

Timers without a recipe.

### New

- The recipe list has a **Timer** button. Pick 1 to 60 minutes and it starts. You can run several, add a minute to any of them, and they stay on screen while you cook.

## 0.2.0

Four new languages, and important fixes for timers and amounts. If you cook from recipes that say "1 1/2 hours", please update.

### New

- Slab now also speaks German, Spanish, French and Italian, on the display and in its settings. Choose the language of the display under **Configure**.
- Timers and spoon measures are recognised in recipes in Spanish, French, German, Italian and Dutch.

### Fixes

- "1/2 hour" and "1 1/2 hours" no longer start a 2-hour timer. "1½ hours", "1h30", "1 hora e meia" and "half an hour" now get a timer too.
- Doubling "1,000 g" gives 2000 g instead of 2 g, and "00 flour" stays 00.
- A timer nobody turns off stops ringing after 10 minutes, and the display goes back to the clock later.
- Two recipes with the same name from different sites are both kept. Before, the second replaced the first, even with a star.
- Sites with an older text encoding no longer lose their accents.
- More sites are read correctly: those that also list related recipes, and those built inside one large form.
- Sharing a short piece of recipe text works. Before, nothing happened.

## 0.1.0

The first release. Share a recipe from the Home Assistant app on your phone and cook from it on your Nest Hub, one step at a time.

### What you get

- Recipes from a link, or from text you select and share when a site blocks Home Assistant
- Short steps, rewritten by the AI you set up in Home Assistant, in metric or in the recipe's own units
- The amounts for each step, timers, and scaling from half to triple
- Your last ten recipes, plus the ones you star
- English and Portuguese on the display
- The `slab.show_recipes` action, to open your recipes from a button or an automation

### Good to know

- Tested on a Nest Hub with an Android phone. Sharing from an iPhone should work, but hasn't been tried on a real one yet.
- Recipe pages only open on your home network.
