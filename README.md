# Kitchen Display (Raspberry Pi 4)

Send recipes, YouTube videos or any link from any phone to a screen in the kitchen,
and mirror iPhones with AirPlay.

The Pi runs the kitchen app and the screen. Everything else is optional and can run on the Pi or another computer:

| Add-on | What it adds | Setup |
|---|---|---|
| Home Assistant | household calendar, phone reminders, NFC tags, Share to screen, Waze drive times, voice list | [Home Assistant](#home-assistant-optional) |
| Grocy | shared shopping list with shops and sections, products, recipes with ingredient lists | [Grocy](#grocy-optional) |
| Another computer's speakers | the screen's sound over the network | [Sound](#sound-on-another-computer-optional) |

**Just want to use it?** [KITCHEN-101.md](app/KITCHEN-101.md) is the everyday guide to the screen and the phone page.
This file covers setup and how each part is wired.

## 1. Prepare the Pi
1. In **Raspberry Pi Imager**, choose *Raspberry Pi OS (64-bit)* (the desktop version).
   Under settings, set the hostname to `kitchen`, your Wi-Fi, and a username/password.
2. Boot the Pi with the screen connected and finish any first-boot prompts.
3. On the Pi, clone this repo (or your own fork of it) into `~/kitchen-display`, then install:
   ```
   git clone https://github.com/ElGwd/public-kitchen-display.git ~/kitchen-display
   cd ~/kitchen-display
   bash install.sh
   sudo reboot
   ```
4. The screen shows **Set up this kitchen**. Scan its QR code with a phone (or open `http://kitchen.local/`),
   tap the gear button → **Settings** and set your home (suburb or town), people, pets and their daily jobs,
   babies and kids, news source, bins and note stickers. Tap **Save**; the screen catches up within a minute.
   Nothing about any one household is in the code: a new kitchen starts empty and shows only what you set.

The dashboard then shows: time, weather (tap for the next hours), drive times on weekday mornings (tap for hold-ups),
tiles for jobs waiting (pet jobs, bin night, notes, birthdays), **Our recipes**, the shopping list (the star swaps it for
the wish list), quick timers, a QR code for the phone page (it steps aside when the left column is full), and news headlines along the bottom (tap for the live channel, if it has one).
**⚙ Settings** on the screen switches English / Spanish and the light / dark colours.

> Made in Australia: recipe cards use Australian measures and names, the place search defaults to Australia, and
> some public holidays get their own art. Weather, holidays and news work in other countries too.

> Uses the labwc desktop (the default on current Raspberry Pi OS). On an older image,
> switch with `sudo raspi-config` → Advanced Options → Wayland → labwc.

### Home Assistant (optional)
**On the Pi:** `bash install-ha.sh` runs Home Assistant in Docker next to the kitchen display. Open
`http://kitchen.local:8123/` to set it up. Re-run the script to upgrade.

**On another computer** (keeps the Pi for the screen only). Any Home Assistant install works, such as Home Assistant OS
or its Docker container. To move from the Pi:
1. On the Pi's HA: *Settings → System → Backups*, make a backup, download it and keep its encryption key.
2. Stop the Pi's HA, so two copies never run at once:
   `sudo docker update --restart=no homeassistant && sudo docker stop homeassistant`
3. On the new HA choose *Restore from backup*. Give that computer a fixed address (a reservation in your router),
   and allow TCP 8123 from your home network in its firewall.
4. In HA's `secrets.yaml` add `kitchen_key: "KEY"`, where KEY is the Pi's
   `~/.local/share/kitchen-display/master_key`. Copy `ha/kitchen.yaml` into HA's `packages/` folder (replacing the old
   one), make sure `configuration.yaml` includes packages, and restart HA.
5. On the Pi, set `HA_URL=http://<HA's LAN address>:8123` in `/etc/kitchen-display.conf` and restart
   `kitchen-display`. Use the home network address: HA's webhooks only accept local callers.
6. Point the HA phone apps at the new computer (internal and external URL).

`ha/kitchen.yaml` calls the kitchen at `http://kitchen.local` and proves it is HA with that key, so calendar and drive
times work from either machine. After the move, don't run `install-ha.sh` on the Pi (it starts a second HA), and
set up HA's own automatic backups: `kitchen-backup` no longer covers the live HA.

**Household calendar in HA:** each person gets a *Local Calendar* (*Settings → Devices & services → Add
integration → Local Calendar*, named after them). `ha/kitchen.yaml` sends every HA calendar's next two months to the
kitchen every 5 minutes, at HA start and when someone taps the clock. Only people with an HA login can add events;
the kitchen only shows them. Kids' birthdays and a due date from the kitchen's Settings are added on the kitchen side.
The kitchen also sends phone reminders through HA (webhook `kitchen-notify`): 7pm the evening before and an hour before
a timed event, to the HA person named like the calendar (Birthdays: everyone). Change the times in `REMIND_EVENING` /
`REMIND_BEFORE` in `app/app.py`.

**Drive times from Waze in HA:** add *Settings → Devices & services → Add integration → Waze Travel Time* once per
person, named "<person> drive" (e.g. "Sam drive"), origin the home's `lat,lon`, destination theirs, region
Australia, and *Avoid toll roads* in its options. `ha/kitchen.yaml` sends them to the kitchen every 5 minutes: the
tiles show Waze's minutes; the map, usual time and hold-ups stay TomTom's. Without them, TomTom's minutes show.

**Job and note tags in HA:** `ha/kitchen.yaml` (copied in by `install-ha.sh`) sends any scanned tag whose ID
starts with `job-` or `note-` to the kitchen, logged as the HA person who scanned it, and sends the kitchen's reply
("already fed at 7:10am by …") to that phone. The kitchen's Settings page shows each pet job's and note sticker's
tag ID. In HA: *Settings → People* (one person per login, named as in the kitchen's Settings), then
*Settings → Tags → Add tag* with that ID and *Write* it from the phone app. Older tags `cat-<job>` still work.
After changing `ha/kitchen.yaml`, copy it into HA's `packages/` folder and restart HA (in Docker:
`~/homeassistant/packages/`, then `sudo docker restart homeassistant`).

### Grocy (optional)
[Grocy](https://grocy.info) adds shops, product groups, barcodes, stock and its own recipe pages. In Docker:
```
sudo docker run -d --name grocy --restart=unless-stopped -p 9283:80 -e PUID="$(id -u)" -e PGID="$(id -g)" \
  -e TZ="$(timedatectl show -p Timezone --value)" -v "$HOME/grocy:/config" lscr.io/linuxserver/grocy:latest
```
Change the default `admin` password straight away. Docker's published ports bypass `ufw`, so everyone on your network
can reach the page; don't forward the port in your router.

**Connect the kitchen:**
1. In Grocy make an API key (*Manage API keys*). On the Pi, save it without it showing or landing in shell history:
   `read -rsp "Grocy API key: " k && (umask 077; printf '%s' "$k" > ~/.local/share/kitchen-display/grocy_key); unset k`
2. Add `GROCY_URL=http://<Grocy's address>:9283` to `/etc/kitchen-display.conf`, and
   `GROCY_SHOP=<your main store>` if it isn't Aldi.
3. `sudo systemctl restart kitchen-display`. Errors show in `journalctl -u kitchen-display` as `Grocy sync: ...`.

#### Shopping list
- The kitchen's list and Grocy's default shopping list stay the same, checked every 30 s and whenever the kitchen's
  list changes. If both sides change an item at once, the kitchen wins. With Grocy off, the kitchen list carries on and
  catches up later.
- The first sync combines both lists. After that, removing an item on one side removes it from the other. Stop the
  kitchen app before restoring an old Grocy backup, or items missing from it are removed from the kitchen's list.
- Items match by name, ignoring emoji: the kitchen keeps `Bananas 🍌`, Grocy gets `Bananas`. Adding the same thing
  with and without an emoji keeps one item. Plurals and other wording don't match here. An item named like a Grocy
  product is linked to it; others are notes. Amounts over one show beside the name.

#### Shops, sections and products
- An item named like a product takes its **product group** as its section (one moved by hand on the kitchen's list stays
  put) and its **default store** as its shop. A group named like a built-in section joins it. Grocy has one default
  store per product.
- Shop buttons appear above the list once an item has a shop. Items with no shop show under every shop.
  *Clear ticked items* clears every shop's ticked items, including ones the filter hides.
- The phone page's add box suggests matching products. Something typed there that matches none becomes a new product:
  group and location (Fridge, Freezer or Pantry) from its section, store `GROCY_SHOP`, unit Piece. Check your typing:
  pressing *Add* on half a word makes a product of it. Recipe buttons, often-bought buttons and HA never create products.

#### Recipes
- Our recipe cards are copied to Grocy's recipes, within about 30 s of a new or changed card. The cards are the
  originals: edit the card, not Grocy's copy. Grocy's own recipes aren't touched, and no recipe is ever deleted.
- Each card line that names Grocy products gets a row in the recipe's ingredient list (plurals and a few other names
  match, see `ALSO_CALLED` in `app/app.py`). The card's amount shows as written (`500g`), and the full line is the row's
  note. Grocy only checks that you have *some* of each, so with no stock recorded its *add missing to shopping list*
  adds nearly everything.
- Lines naming no product are listed in *Preparation* under **Also needed**. Add the product and it links by itself.
  A name can match too loosely (a "coconut milk" line finds a *Milk* product if there's no *Coconut Milk*), so check a
  new recipe once. New cards never create products.
- A card in sections becomes a main recipe that **includes** a recipe for each section but the last, named
  "Card: Section". A section with the same ingredients as another card includes that card instead. A renamed or removed
  section is unlinked, but its old Grocy recipe stays until you delete it. Rows and inclusions added by hand stay.

#### Backing up Grocy
Grocy's data is its `/config` folder (`~/grocy` above), which `kitchen-backup` doesn't cover. Copy it every day: take
the database with SQLite's backup call rather than copying the live file, and keep a copy on a second disk.

### Sound on another computer (optional)
For listening while you cook: sound over the network arrives after the picture, so lips don't match. The phone page's
gear menu has a **Sound** row while a "Mac speakers" output exists on the Pi. Volume buttons follow whichever is picked; timer alarms always play on the screen's HDMI speakers (the Pi
plays them with `pw-play`, and the screen's page beeps instead if that can't be done). Give both computers fixed addresses.

On the computer with the speakers (Linux with PipeWire, logged in to its desktop):
1. Create `~/.config/pipewire/pipewire-pulse.conf.d/50-pi-audio.conf` with:
   `pulse.cmd = [ { cmd = "load-module" args = "module-native-protocol-tcp port=4713 auth-ip-acl=PI_ADDRESS" } ]`
2. Allow only the Pi through its firewall (`sudo ufw allow from PI_ADDRESS to any port 4713 proto tcp`).
3. `systemctl --user restart pipewire-pulse`

On the Pi, copy `mac-sound` to `~/.local/bin/` (`chmod +x`), save this as
`~/.config/systemd/user/mac-sound-link.service` with the other computer's address, then run
`systemctl --user daemon-reload && systemctl --user enable --now mac-sound-link`:
```
[Unit]
Description=Sound link to the other computer's speakers
After=pipewire.service wireplumber.service

[Service]
ExecStart=%h/.local/bin/mac-sound OTHER_ADDRESS
Restart=always
RestartSec=10

[Install]
WantedBy=default.target
```
The link reconnects by itself when either side restarts. It holds a 600 ms buffer to ride out Wi-Fi stalls; a network
cable is better than Wi-Fi.

### Nightly backups
`kitchen-backup` copies HA's config, the kitchen data (recipes, lists, notes, cats) and `/etc/kitchen-display.conf`
into `~/kitchen-backups` and pushes it at 3am. Make an empty **private** GitHub repo of your own, clone it to
`~/kitchen-backups` with its own key, `~/.ssh/kitchen-backup`, added to that repo as a deploy key with write access.
Install it with:
```
sudo install -m 755 kitchen-backup /usr/local/bin/kitchen-backup
echo '0 3 * * * root /usr/local/bin/kitchen-backup kitchen' | sudo tee /etc/cron.d/kitchen-backup
```
Log: `journalctl -t kitchen-backup`. To restore, clone the repo and copy the folders back (see the top of the script).
The backup includes the kitchen's keys (`master_key`, `grocy_key`, and any in the conf file), so keep that repo private.
Without a `~/homeassistant` folder (no HA on the Pi) it backs up the kitchen only.

**Second copy on another computer:** it can pull the kitchen data on a timer with `rsync` over SSH. Give it its own
key, limited in the Pi's `authorized_keys` to read that one folder:
`command="/usr/bin/rrsync -ro /home/kitchen/.local/share/kitchen-display",restrict ssh-ed25519 ...`

## 2. Sending from a phone
**Any phone:** open `http://kitchen.local/` (or scan the QR code on the screen),
paste a link on the **Today** tab and tap *Show*. Add it to your home screen for one-tap access.
If `kitchen.local` doesn't load, use the IP address shown on the dashboard.
The page has four tabs: **List** (shopping list and wish list), **Today** (send a link, notes, pet jobs), **Recipes**
(search, cook a card, photo of a recipe, edit) and **Timers** (+1 min on a running timer). A bar at the top shows what the
screen is showing, with the video buttons and a way back to the dashboard. The gear button holds language, sound output,
How to, Settings and Update kitchen.

**Notes:** on the Today tab, type a job ("Hang the clothes") and tap *Add*. It shows as a tile on the kitchen screen
until someone taps it (or *Done* on the phone), and turns overdue after the day it was added.

**iPhone – Share sheet:** in the Shortcuts app, create a shortcut:
1. Turn on *Show in Share Sheet*, accepting *URLs* and *Text*.
2. Add **Get Contents of URL**: `http://kitchen.local/api/send`, Method *POST*,
   Request Body *JSON*, field `url` = *Shortcut Input*.
3. Name it "Send to Kitchen". Now Share → Send to Kitchen from Safari, YouTube, etc.

**Android – Share menu:** install the free **HTTP Shortcuts** app. Create a shortcut
that POSTs to `http://kitchen.local/api/send` with a form parameter `text`, set to a
variable that receives *shared text*. It then appears in the Share menu.

## 3. NFC tap-to-send
Buy NTAG213/215 NFC stickers and stick one near the screen.

- **Write the sticker:** with the free *NFC Tools* app, write a URL record
  `http://kitchen.local/`. Tapping any phone (iPhone XS or newer, most Androids)
  opens the send page.
- **iPhone, fully automatic:** Shortcuts → Automation → *NFC* → scan the sticker →
  action: **Get Clipboard**, then **Get Contents of URL** as above with `url` = *Clipboard*.
  Turn off *Ask Before Running*. Now: copy a link, tap the sticker, done.
- **Android:** tapping opens the send page; long-press the box to paste.
- **Android app (no new tab per tap):** `android/` is a tiny Kitchen app that shows `http://kitchen.local/`
  in one screen. Every `kitchen.local` sticker tap opens in that same screen instead of a new browser tab.
  It also adds **Share → Kitchen** to the Share menu. The phone page (in the app or a browser) has
  **Quieter / Play / pause / Louder** for a video on the screen, and master phones get **Update kitchen**.
  Away from home it switches on the phone's Tailscale app and connects to the Pi as `http://kitchen/`
  (needs Tailscale on the Pi and phone, same account, with MagicDNS). If the Pi has a different Tailscale
  name, change `AWAY` in `MainActivity.java`. If a banking app won't open while Tailscale is on, exclude it in the
  Tailscale app (avatar → *App-based split tunneling*). iPhones have no per-app setting: in Shortcuts → Automation
  (each *Run Immediately*), connect Tailscale when the Home Assistant app opens, disconnect when it closes, and
  disconnect when the banking app opens; never pick an exit node. To be a master phone away from home, also open
  `http://kitchen/master?key=KEY` once in the app (the home and Tailscale addresses keep separate cookies).
  Build: `cd android && ./gradlew assembleDebug` (needs Android Studio installed), then copy
  `app/build/outputs/apk/debug/app-debug.apk` to the phone and open it (allow "install unknown apps").

**Job stickers:** each pet job in the kitchen's Settings page shows its sticker address, `http://kitchen.local/tap/<id>`.
Write it as a URL record on a sticker by the pet food, lead or litter tray. Tapping a phone marks the job done,
logged under that phone's person: the page turns green, or red with "already fed at 7:10am by …" so it isn't done twice.

**Note stickers:** add them in Settings → *Note stickers* (e.g. "Empty the dishwasher", tapped when it goes on).
Each shows its sticker address. Tapping again while the note is up doesn't add it twice.

## 4. Recipe mode, timers and shopping list
- **Recipe mode:** send a recipe link and the screen shows a clean view: ingredients
  (tap to tick off) and numbered steps. Tap a step or use the big Back/Next buttons.
  Steps that mention a time get a "Start 10 min timer" button. *Save as card* keeps it in Our recipes. A USB/Bluetooth
  page-turner pedal or remote also moves between steps. *Original page* opens the site.
  Sites without recipe data just open normally.
- **Video while cooking:** send a YouTube link while a recipe or the dashboard is up and it plays in the
  bottom-left corner. It stays there, carrying on where it was, when you go between the recipe, the dashboard and
  Our recipes. *Full screen* swaps to YouTube itself (also for videos that won't play in the corner).
- **Timers:** start from the dashboard buttons, a recipe step, or your phone. Several
  can run at once. When one finishes the screen beeps and flashes; if it was showing
  a video, it jumps to the alarm and offers *Back to youtube.com*.
- **Shopping list:** add from the phone page (`milk, eggs, bread` adds three), tick
  items on the screen or phone, then *Clear ticked items*. **✕** takes one item off (a typo, say).
  **↕** moves an item to another section of the shop, and it goes there from then on. In recipe mode,
  **+** next to an ingredient or **+ All to list** adds it without the amount ("40ml soy sauce" → Soy Sauce). Things you've ticked and cleared before come back
  as **+ Milk** buttons behind **Buy again** on the phone page (the 12 you buy most, minus what's already on the list).
  The funnel button (screen and phone) opens the shop and section filters.
- **Same list in Home Assistant:** the kitchen list and HA's *Shopping list* are kept the same, both ways, so the
  list is in the HA phone app (To-do lists) and HA voice ("add eggs to my shopping list") adds to it. One-time setup:
  install `ha/kitchen.yaml` and set `HA_URL` (see [Home Assistant](#home-assistant-optional); with HA on the Pi,
  `bash install-ha.sh` does both), then in HA *Settings → Devices & services → Add integration → Shopping list*. Items are matched by name; if both sides change the same item at once,
  the kitchen's version wins. To turn it off, empty `HA_URL=` in `/etc/kitchen-display.conf` and restart.
- **Wish list:** for things to buy later. On the phone's List tab tap **Wish list** (on the screen, the star):
  add a name, up to two links, a price and a priority (High / Medium / Low). **Save it to the wish list instead** under
  the Today tab's send box makes a wish from a link, taking the name and price from the shop page; a wish the page gave
  no name or price for shows **⚑ check** until it is edited. Wishes are grouped by priority, can be moved to a section,
  edited (✎) or removed (✕), and live in `wishes.json` in the data folder.
- **iPhone – "Hey Siri, add to the kitchen list":** Shortcut with **Ask for Input**, then
  **Get Contents of URL** `http://kitchen.local/api/list`, POST, JSON field `item` =
  *Provided Input*. Name it "Kitchen list".
- **Grocy:** the same list can also stay in step with Grocy, with shop buttons and product suggestions
  (see [Grocy](#grocy-optional)).

## 5. Our recipe cards
Your recipe cards are built in. Tap **Our recipes** on the dashboard (or *Cook* next to a card on the phone
page) and the card opens in recipe mode: ingredients grouped by part, one step at a time, timer buttons,
and the card's tips under the ingredients. Opening a card page itself shows **Cook step by step**.

**Add a new card:** ask Claude Code in this folder, e.g. *"make a card for lamb kofta"* or *"add this recipe"*
with a photo. The `recipe-card` skill writes it in the house style, checks it and pushes it; tap
**Update kitchen** to get it on the screen. Or copy a `.html` file into `recipes/` here and push it, or straight
into `~/.local/share/kitchen-display/recipes/` on the Pi (it appears straight away). Cards made in the same layout
as the current ones (ingredients list, method paragraph, tips) open in recipe mode; any other page just opens as it is.
Updating never overwrites a card already on the Pi, so edits made there are kept.
From Claude Desktop with the kitchen connector (`mcp/`), say *"save this as a recipe card"*: the Pi builds
the card in the house style and it appears straight away. Those cards live on the Pi only, not in this repo.

**From a photo:** on a master phone, *Recipes* → **Photo** → take or pick up to 4 photos of one recipe
(a cookbook page, a handwritten card). Gemini reads them, the Pi saves the card in the house style (serves 2,
metric) and shows it in recipe mode about a minute later. These cards also live on the Pi only. One-time setup on
the Pi: put a free key from aistudio.google.com/api-keys in `/etc/kitchen-display.conf` as `GEMINI_API_KEY=`, then `sudo systemctl restart kitchen-display`.

**Edit a card on the phone:** on a master phone, *Recipes* → **Edit** next to a card (or *Check and edit the card*
right after a photo). Fix the title, ingredients (one per line), steps (one per line) and tips, then **Save**.
The card keeps its file name, so dishes that link to a sauce still find it.

**Sauces as their own cards:** a sauce or base other dishes can use is its own card (`recipes/nuoc-cham.html`,
group *Sauces*), and a dish links to it instead of repeating it. Recipe mode puts the sauce's ingredients and steps
in the dish, where the link is. Amounts aren't scaled between cards.

**Groups:** recipes are listed by meat, then carb (Chicken → Rice, Pasta…). Tag a card by adding
`<meta name="meat" content="Chicken"><meta name="carb" content="Rice">` right after its `<meta charset=utf8>`.
Untagged cards are grouped by words in their name ("Lamb Pasta Bake"), otherwise under *Other*.

## 6. Home Assistant app (phone link)
With the HA phone app signed in (Android or iPhone), **Share → Home Assistant** from Chrome, YouTube or a recipe
app sends the link to the kitchen screen (recipes in recipe mode), just like the send page. The phone gets the
screen's reply as a notification ("Recipe sent ✓"). `ha/kitchen.yaml` does this; it finds the phone through the HA
person who shared, so each person needs their phone set as a tracker in *Settings → People*.

Play / pause, volume, timers and **Update kitchen** (master phones) are on the phone page.

On the Pi, the `kitchen` command does the same from a terminal: `kitchen send URL`, `kitchen home`,
`kitchen timer 10 Rice`, `kitchen update`.
Away from home, the HA app needs its external URL to reach whichever computer runs HA (with Tailscale, that computer's
name).

## 7. AI assistant (MCP)
The `mcp` folder has a small connector that lets an AI app on your computer (e.g. Claude Desktop)
show recipes, start timers and edit the shopping list. Setup: `mcp/README.md`.

## 8. iPhone screen mirroring
Control Centre → Screen Mirroring → **Kitchen**. Works for most apps and YouTube.
Netflix and other paid services show a black screen (their copy protection blocks it).
Send the Netflix link instead: it opens on the screen itself. Sign the screen in once with
`bash ~/kitchen-display/google-login.sh https://netflix.com` on the Pi (keyboard and mouse, or VNC).
Other sites on the screen get a **⌂ Home** button in the top-left corner (also in full screen) to get back to the dashboard.

## Updating
Quickest: tap **Update kitchen** on the phone page (master phones), or run `kitchen update` on the Pi.
It pulls the latest code, restarts the app and reloads the screen (log: `journalctl -t kitchen-update`).
It pulls from the repo you cloned in step 3: clone a fork to choose when you take new changes. A private repo needs
the Pi to have read access to it (a deploy key). A copy made without git can't update this way.

Full reinstall (also updates system packages): `cd ~/kitchen-display && git pull && bash install.sh`.
Your settings in `/etc/kitchen-display.conf` and your recipe cards are kept either way. Reboot if `kiosk.sh` changed.

## Settings
The household (home, people, pets, kids, news, bins, note stickers) is set on the phone page: **gear button → Settings**,
and kept in `~/.local/share/kitchen-display/household.json`. Keys and screen options (zoom, AirPlay name, TomTom,
PTV, DeepL, Gemini), `HA_URL`, `GROCY_URL` and `GROCY_SHOP` are in `/etc/kitchen-display.conf`: edit, then reboot. The Grocy
API key is the file `grocy_key` in the data folder.

## Master phones
Off for now: every phone on the home network can do everything (photo recipes, editing cards, clearing the list,
Update kitchen). To lock those to chosen phones again, add `MASTERS_ONLY=1` to `/etc/kitchen-display.conf` and restart.
Then only master phones (and the kitchen screen) can save or replace recipe cards and clear the shopping list.
To make a phone a master, open `http://kitchen.local/master?key=KEY` on it once, with the key from
`cat ~/.local/share/kitchen-display/master_key` on the Pi. Clearing the phone's browser data undoes it.

## How the code is laid out
- `app/app.py`: the Flask app: every page and `/api/...` call, the lists, timers, calendar, Grocy and HA sync.
- `app/recipe_text.py`: pulls a recipe out of a web page (ingredients, steps, step times). No Flask, no state.
- `app/au_measures.py`: turns US cups, ounces and names into Australian ones for recipe cards. No Flask, no state.
- `app/templates/`: `home.html` is the kitchen screen, `send.html` the phone page, `recipe.html` recipe mode.
  `_list.html`, `_wishes.html`, `_timers.html` and `_video.html` are shared by the screen and the phone.
- `app/static/`: `theme.css` / `theme.js` (the "warm glass" light and dark colours), `lang.js` (Spanish).
- `app/KITCHEN-101.md`: the everyday guide, also shown on the phone under **How to**.
- `recipes/`: the recipe cards. `.claude/skills/recipe-card/` is the Claude Code skill that makes new ones.
- `mcp/`, `android/`, `ha/`: the AI connector, the Android app and the Home Assistant package.

`app.py` imports what it uses from the two smaller modules, so older code and tests that call `app.clean`
or `app.au_measure` still work.

## Tests
`python3 app/test_app.py` (Python 3.9 or newer; on Windows `python -X utf8 app/test_app.py`) and
`node app/test_lang.js`. They pass in any time zone. On the Pi the tests reach the real sound system and can switch the output: put a `wpctl`
that exits 1 first on `PATH` for the run.

## Troubleshooting
- Link receiver logs: `journalctl -u kitchen-display -f`
- "Screen isn't ready": the browser is still starting; wait a minute after boot.
- Anyone on your Wi-Fi can send links. Fine at home; don't put it on a public network.
