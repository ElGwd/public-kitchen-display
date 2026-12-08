---
name: recipe-card
description: Make a new recipe card for the kitchen display in the house card style, save it to recipes/, check the screen reads it, run the tests, and push it. Use whenever the user wants to add a recipe, dish or meal to "our recipes" or the kitchen screen, whether they give only a dish name ("make a card for lamb kofta", "add butter chicken"), a photo of a cookbook page or handwritten recipe, or pasted recipe text. Also use when they ask to turn a recipe into a card or redo an existing card in the current style.
---

# New recipe card

Each card is one self-contained HTML file in `recipes/`. The kitchen app (`app/app.py`, `parse_card`) reads it with regexes to build recipe mode: ingredients, one step at a time, and timer buttons. A card that looks right but breaks the markup just opens as a plain page, so match the markup exactly. Copy the look from the template rather than writing your own CSS. That way every card looks the same in light and dark mode.

## 1. Get the recipe

- **Dish name only:** write the recipe yourself. Cook it the way a good home cook would, not the most elaborate version. Aim for a weeknight dinner of about 30-45 min unless the dish needs longer (stews, marinades).
- **Photo:** read the image and copy the recipe faithfully. Convert it to the house style below, but keep the cook's quantities and method. If part of it is unreadable, make a sensible guess and tell the user which lines you guessed.
- **Pasted text:** as for a photo.

Before writing, check that `recipes/` has no card for the same dish. If one exists, ask whether to replace it or add a variant.

## 2. House style

These cards are cooked from a screen in the middle of cooking, so they're short and exact.

- **Serves 2.** Scale the source recipe to serve 2.
- **Metric first (g, kg, ml, L), then an Australian household measure in `<span class="vol">`:** `<li>40ml soy sauce <span class="vol">(2 tbsp)</span></li>`, `<li>15g garlic, minced <span class="vol">(3 cloves)</span></li>`. Australian spoons and cups are tsp 5ml, tbsp 20ml, cup 250ml, so 15ml is "3 tsp" and 45ml is "2 tbsp + 1 tsp", never "1 tbsp" or "3 tbsp". Use kg from 1000g ("1.2kg"). Oven temperatures in °C only, and say "fan-forced" when it matters. No cups-only, ounces, pounds, inches or °F. Leave things like "Black pepper" or "Sesame seeds" without an amount.
- **Australian spelling and names:** coriander, capsicum, spring onion, chilli, caramelise, cornflour, beef mince, prawns, plain flour, thickened cream, frying pan.
- **Method is one paragraph per part.** The screen makes each sentence a step, so:
  - Write one action per sentence, starting with a capital letter. Each step shows on its own, so don't use "Then" to lean on the step before.
  - Write times as numbers and units: `6-8 min`, `2 min`, `1 hr`, `20 minutes`. The screen offers a timer for the larger number. Use one time per sentence, because only the first time gets a timer. Don't write "a few minutes".
  - Only give a minute count when a timer helps: simmering, frying, resting, marinating. A 1 min timer for a quick job like frying garlic or mixing mince just adds a pointless button. Write "30 seconds" or "until fragrant" instead (seconds get no timer).
  - Put a warning in the step where it matters, such as "Stir in the sour cream off the heat, without letting it boil or it splits." The screen shows one step at a time, and tips sit beside the ingredients, so a warning that only appears in a tip is missed at the moment it counts. A tip can repeat it.
  - Don't use abbreviations with full stops (approx., tbsp.) inside the method. A full stop followed by a capital starts a new step.
- **Give a doneness cue for meat, not only a time:** "cooked through with no pink" for chicken and pork, and "until golden" or "until tender" where it helps.
- **One to three tips**, each with a short label (Tip, Ahead, Swap, Order, Scale). Each tip should actually help, for example how to get a crisp crust or what can be done ahead.
- **Parts:** most dishes are one part, labelled `Dinner`. Use more parts only when a dish really has separate parts made separately, such as a marinade, a sauce, a pickle or assembly. Each part gets its own `<article class="day-card">`. Use the plain `meal-label` for the main part and `meal-label amber` for side parts. Keep labels to one or two short words of 14 characters or fewer ("Marinade", "Dressing", "The bowl"), because longer labels wrap onto two lines on a phone. The time badge on a one-part card is the total time (the recipes list shows it). On a multi-part card, give each part its own time, such as "5 min" or "marinate 1 hr".
- **Linked cards:** a sauce, dressing or base that other dishes could use gets its own card instead of a part (`recipes/nuoc-cham.html` is one). Write it as a normal one-part card with `<meta name="meat" content="Sauces">`, carb `Other` and the eyebrow `Sauce · serves 2`. In the dish's card, put this where the part would go, and copy the two `.day-card.sub` lines from the template's `<style>` if the card lacks them:

  ```html
  <a class="day-card sub" href="nuoc-cham.html">
    <span class="meal-label amber">Dressing</span>
    <span class="dish-name">Nuoc cham</span>
    <span class="time-badge">5 min ›</span>
  </a>
  ```

  Recipe mode puts the linked card's ingredients and steps in that spot, so the dish's method can just say "pour over the nuoc cham". Links are followed one level only, and the amounts are not scaled, so write the dish for one batch of the sauce. Check `recipes/` for an existing sauce card before writing a new one.

## 3. Write the file

Start from `app/templates/card.html`. The app uses this same template to build cards saved from the kitchen connector, so it is the one copy of the house style. Copy everything above `<div class="page">` exactly as it is, including the long first line and the whole `<style>` block, and replace `{{ meat }}`, `{{ carb }}` and `{{ title }}`. Below that, write out the markup that the template's `{% for %}` loops produce: one `<article class="day-card">` per part, an `<li>` per ingredient on a single line, and a `.tip` per tip. Leave out the `{# #}` comment. Fill in:

| Place | What goes there |
|---|---|
| `<meta name="meat">` | One of: Chicken, Beef, Pork, Lamb, Fish, Salmon, Prawn, Tofu, or Other |
| `<meta name="carb">` | One of: Rice, Pasta, Noodles, Potato, Bread, or Other |
| `<title>` and `<h1>` | The dish name, the same in both. Escape `&` as `&amp;` |
| `.eyebrow` | `Dinner · serves 2` (the parser needs "serves N") |
| `.subtitle` | Optional one-line description. Delete the line if you don't need it |
| `.dish-name` | What's on the plate, e.g. "Chicken teriyaki, rice &amp; steamed broccoli" |
| `<ul class="ingredients">` | Add the `single` class when the lines are long or there are 4 or fewer |

The recipes list groups cards by meat, then carb. Pick the closest existing group so the list stays tidy. A vegetarian dish with no tofu goes under Other.

File name: the dish name in lowercase ASCII with hyphens, e.g. `lamb-kofta.html` or `bun-ga-nuong.html` (drop accents). Save it as UTF-8.

`recipes/chicken-teriyaki.html` (one part) and `recipes/bun-ga-nuong.html` (four parts, tips with bold lead-ins) are good examples of finished cards.

## 4. Check it

Run these from the repo root:

```
python .claude/skills/recipe-card/scripts/check_card.py recipes/<name>.html
PYTHONUTF8=1 python app/test_app.py
```

The tests need Python 3.9 or newer, and UTF-8 mode, because Windows otherwise reads the accented card names wrong. On Windows, if `python --version` is older than 3.9, run `py -3.12` instead (`py -0` lists the installed versions).

The checker prints what the screen will show: each step and whether it gets a timer. Read the steps as a cook would. If a step merged with the next one, or a timer is missing or wrong, change the wording in the method and run the checker again. Fix everything listed under PROBLEMS. Fix WARNINGS too, unless you have a reason to keep one (for example a 1 min step that really needs timing). The test run must finish without an assertion error.

Then look at the card:

```
python .claude/skills/recipe-card/scripts/screenshot.py recipes/<name>.html
```

This saves light and dark screenshots at phone width and prints their paths. They go to the system temp folder, or to a folder you name as a second argument. The card is the left 390px of each image. The grey strip on the right is padding the browser needs, not part of the card. Open both with the Read tool and check them as someone cooking from a phone would: nothing cut off or overlapping, labels on one line, ingredient lines readable, and text visible in dark mode. Fix anything wrong and take the screenshots again. If no Chrome, Chromium or Edge is installed, tell the user the card wasn't looked at.

## 5. Commit and push

The user wants new cards pushed so the Pi picks them up:

```
git add recipes/<name>.html
git commit -m "Add <dish> recipe card"
git push origin main
```

End the commit message with the attribution lines your instructions give for commits. Then tell the user the card is pushed and appears on the screen after **Update kitchen** on the phone page, or after running `kitchen update` on the Pi. Mention any parts of a photo you had to guess.
