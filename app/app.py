#!/usr/bin/env python3
"""Kitchen display: receives links from phones and shows them on the Pi's kiosk browser.

Phones open http://kitchen.local/ (or tap the NFC sticker) to send links, start timers
and edit the shopping list. The Pi's Chromium runs with --remote-debugging-port=9222
(localhost only), and this app tells it which page to show.
"""
import base64
import difflib
import hashlib
import hmac
import html
import io
import ipaddress
import json
import math
import os
import re
import secrets
import socket
import subprocess
import threading
import time
import unicodedata
import urllib.parse
import urllib.request
import wave
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta
from pathlib import Path

import qrcode
import qrcode.image.svg
from flask import Flask, Response, jsonify, redirect, render_template, request

from au_measures import au_ingredient, au_measure, aussie  # noqa: F401  au_measure: tests import it from here
from recipe_text import (NUM, clean, duration, find_recipe, first, flatten_steps, grab, grab_raw, method_steps,
                         step_minutes, wprm_list)

PORT = int(os.environ.get("KITCHEN_PORT", "80"))
CDP = "http://127.0.0.1:9222"
DATA = Path(os.environ.get("KITCHEN_DATA", Path.home() / ".local/share/kitchen-display"))
DATA.mkdir(parents=True, exist_ok=True)
HISTORY_MAX = 20
LOCAL = "http://localhost" + ("" if PORT == 80 else f":{PORT}")   # no ":80": Chromium drops it from the URLs it reports
HOME_URL = LOCAL + "/home"
RECIPES = DATA / "recipes"          # our own recipe cards (HTML files)
RECIPES.mkdir(exist_ok=True)
CARDS_URL = LOCAL + "/recipes/"
MASTER_KEY_FILE = DATA / "master_key"   # made on first run; the /master link puts it on the phones allowed to change things
if not MASTER_KEY_FILE.exists():
    MASTER_KEY_FILE.touch(mode=0o600)
    MASTER_KEY_FILE.write_text(secrets.token_urlsafe(16))
MASTER_KEY = MASTER_KEY_FILE.read_text().strip()
URL_RE = re.compile(r"https?://[^\s<>\"']+", re.IGNORECASE)
UA = "Mozilla/5.0 (X11; Linux aarch64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"

app = Flask(__name__)
app.jinja_env.tests["card"] = lambda url: is_card(url)
screen_lock = threading.Lock()
data_lock = threading.Lock()

# ponytail: timers live in memory, so a restart of the app clears them. Save to disk if that ever matters.
timers = {}          # id -> {"id", "name", "end", "alerted"}
return_url = None    # page the screen was on when a timer alarm took over


# ---------- small helpers ----------

def port_suffix():
    return "" if PORT == 80 else f":{PORT}"


def local_ip():
    """Best guess at the Pi's LAN address (fallback for phones that can't resolve .local)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def send_addresses():
    return {"name": f"http://{socket.gethostname()}.local{port_suffix()}/",
            "ip": f"http://{local_ip()}{port_suffix()}/"}


def load(name, default):
    try:
        return json.loads((DATA / name).read_text())
    except (OSError, ValueError):
        return default


def save(name, value):
    tmp = DATA / (name + ".tmp")   # write then swap, so a power cut never leaves a half-written file
    tmp.write_text(json.dumps(value, indent=1))
    os.replace(tmp, DATA / name)


def is_card(url):
    """One of our recipe cards, whether the link says localhost or localhost:80."""
    u = urllib.parse.urlparse(url)
    return u.hostname == "localhost" and u.path.startswith("/recipes/")


def site_of(url):
    if is_card(url):
        return "Our recipes"
    return urllib.parse.urlparse(url).netloc.removeprefix("www.")


def add_history(url, title=None):
    with data_lock:
        items = [h for h in load("history.json", []) if h["url"] != url]
        items.insert(0, {"url": url, "site": title or site_of(url), "time": int(time.time())})
        save("history.json", items[:HISTORY_MAX])


def extract_url(text):
    """Shared text is often 'Try this recipe! https://...' — pull out the first link."""
    if not text:
        return None
    m = URL_RE.search(text.strip())
    return m.group(0).rstrip(".,);]") if m else None


def private_link(url):
    """A link to the Pi itself or another device at home, e.g. the screen browser's control port or the router.
    Our recipe cards are fine, under any of the Pi's names (a card's "Cook step by step" sends its own address)."""
    u = urllib.parse.urlparse(url)
    if u.path.startswith("/recipes/") and (u.port or 80) == PORT and u.hostname in (
            "localhost", f"{socket.gethostname()}.local".lower(), local_ip()):
        return False
    try:
        addrs = {a[4][0].split("%")[0] for a in socket.getaddrinfo(u.hostname, None)}
    except (OSError, UnicodeError, ValueError):
        return False   # a name that doesn't resolve can't reach anything here
    return any(not ipaddress.ip_address(a).is_global for a in addrs)


class NoPrivateRedirects(urllib.request.HTTPRedirectHandler):
    """A site we fetch can't bounce the Pi to itself or a device in the house: every redirect hop is checked."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if private_link(newurl):
            raise urllib.error.HTTPError(newurl, code, "redirect to a private address", headers, fp)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


web = urllib.request.build_opener(NoPrivateRedirects)   # for links people send; our own API calls keep urlopen
# shortcut: the address is checked, then fetched by name, so a DNS name that changes in between gets through;
# pin the checked IP for the connection if that ever matters


def wants_json():
    return request.is_json or "application/json" in request.headers.get("Accept", "")


def field(name):
    data = request.get_json(silent=True) or {}
    return data.get(name) if name in data else request.values.get(name)


SMALL_WORDS = {"a", "an", "and", "at", "by", "for", "in", "of", "on", "or", "the", "to", "with"}


def title(text):
    """Capital first letter on each word but small ones ("hang the clothes" -> "Hang the Clothes"), the rest as typed."""
    return " ".join(w if i and w.lower() in SMALL_WORDS else w[:1].upper() + w[1:] for i, w in enumerate(text.split(" ")))


def reply(ok, message, status=200, anchor=""):
    if wants_json():
        return jsonify(ok=ok, message=message), status
    return redirect("/?" + urllib.parse.urlencode({"msg": message, "ok": int(ok)}) + (f"#{anchor}" if anchor else ""))


def is_screen():
    return (request.remote_addr or "").startswith("127.")


def has_key():
    """A phone that opened the /master link, or the MCP connector sending the key."""
    sent = request.cookies.get("master") or request.headers.get("X-Kitchen-Key") or ""
    return hmac.compare_digest(sent, MASTER_KEY)


def is_ha():
    """Home Assistant: on this Pi, or on another machine sending the key (ha/kitchen.yaml)."""
    return is_screen() or has_key()


MASTERS_ONLY = os.environ.get("MASTERS_ONLY") == "1"   # off for now: any phone on the home network can do everything


def is_master():
    return not MASTERS_ONLY or is_screen() or has_key()


def masters_only(view):
    def guarded(*args, **kwargs):
        # a page from another site, e.g. one shown on the screen, can't act as the screen
        origin = request.headers.get("Origin")
        if not is_master() or (origin and urllib.parse.urlparse(origin).netloc != request.host):
            return reply(False, "Only a master phone can do that.", 403)
        return view(*args, **kwargs)
    guarded.__name__ = view.__name__
    return guarded


@app.get("/master")
def master_link():
    """Opened once on each master phone: remembers the key in a cookie for 10 years."""
    if not hmac.compare_digest(request.args.get("key", ""), MASTER_KEY):
        return "Wrong key", 403
    resp = redirect("/?" + urllib.parse.urlencode({"msg": "This phone can now change recipes and clear the list.", "ok": 1}))
    resp.set_cookie("master", MASTER_KEY, max_age=10 * 365 * 86400, httponly=True, samesite="Lax")
    return resp


# ---------- controlling the screen's browser ----------

def cdp(path, method="GET"):
    req = urllib.request.Request(CDP + path, method=method)
    with urllib.request.urlopen(req, timeout=5) as r:
        body = r.read().decode()
    try:
        return json.loads(body)
    except ValueError:
        return body


def current_page():
    pages = [t for t in cdp("/json/list") if t.get("type") == "page"]
    return pages[0]["url"] if pages else None


def show_on_screen(url):
    """Open url in a fresh tab on the kiosk browser and close the old ones."""
    global video
    if not url.startswith(LOCAL + "/"):
        video = None   # the corner video only follows the screen's own pages
    with screen_lock:
        old = [t["id"] for t in cdp("/json/list") if t.get("type") == "page"]
        new = cdp("/json/new?" + urllib.parse.quote(url, safe=""), "PUT")
        cdp(f"/json/activate/{new['id']}")
        for tid in old:
            try:
                cdp(f"/json/close/{tid}")
            except Exception:
                pass


# ---------- recipe extraction (the text parsing: recipe_text.py) ----------
# Most recipe sites embed the recipe as schema.org JSON-LD for Google; we read that.


def parse_recipe(page_html, url):
    for block in re.findall(r"<script[^>]*application/ld\+json[^>]*>(.*?)</script>", page_html, re.S | re.I):
        try:
            r = find_recipe(json.loads(block.strip()))
        except ValueError:
            continue
        if not r:
            continue
        steps = flatten_steps(r.get("recipeInstructions") or [], [])
        ingredients = [clean(i) for i in r.get("recipeIngredient") or [] if clean(i)]
        if not steps and not ingredients:
            continue
        return {"url": url, "site": site_of(url), "title": clean(r.get("name") or "Recipe"),
                "image": first(r.get("image")), "serves": clean(first(r.get("recipeYield")) or ""),
                "time": duration(r.get("totalTime")) or duration(r.get("cookTime")),
                "ingredients": ingredients, "steps": steps}
    if "wprm-recipe-name" in page_html:
        return parse_wprm(page_html, url)
    if 'class="method"' in page_html:
        return parse_card(page_html, url)
    return None


def parse_wprm(page_html, url):
    """WP Recipe Maker's print pages (/wprm_print/...) have no JSON-LD, but the same markup on every site."""
    # shortcut: tied to WP Recipe Maker's class names; other print-page plugins still open as a page
    ingredients = wprm_list("ingredient", page_html)
    steps = [s if isinstance(s, dict) else {"text": s, "minutes": step_minutes(s)} for s in wprm_list("instruction", page_html)]
    if not ingredients and not steps:
        return None
    h = re.search(r'wprm-recipe-total_time-hours">(\d+)', page_html)
    m = re.search(r'wprm-recipe-total_time-minutes">(\d+)', page_html)
    image = re.search(r'class="wprm-recipe-image[^"]*"[^>]*>\s*<img[^>]*?\ssrc="([^"]+)"', page_html)
    serves = re.search(r'class="wprm-recipe-servings\s[^"]*"[^>]*>\s*(\d+)', page_html)
    return {"url": url, "site": site_of(url), "title": grab(r'class="wprm-recipe-name[^"]*"[^>]*>(.*?)</', page_html) or "Recipe",
            # the print page links a 150px thumbnail; WordPress keeps the full-size upload without the -WxH suffix
            "image": re.sub(r"-\d+x\d+(?=\.\w+$)", "", html.unescape(image.group(1))) if image else None,
            "serves": serves.group(1) if serves else "",
            "time": duration(f"PT{h.group(1) if h else 0}H{m.group(1) if m else 0}M"),
            "ingredients": ingredients, "steps": steps}


def card_sections(page_html, links="inline"):
    """A card's parts in order. A link to another card (<a class="day-card sub" href="x.html">) gives that card's parts in its
    spot ("inline"), is left out ("skip"), or stays a link, {"use": "x", ...}, for the editor ("keep")."""
    sections = []
    pieces = re.split(r'<a class="day-card sub" href="([^"]+)"|<div class="meal">', page_html)
    for link, chunk in zip(pieces[1::2], pieces[2::2]):
        if link:   # shortcut: one level deep (a linked card's own links are skipped, as is a missing card); recurse with a seen-set if sauces start needing sauces
            path = card_path(urllib.parse.unquote(link)) if links == "inline" else None
            sections += card_sections(path.read_text(errors="replace"), "skip") if path else []
            if links == "keep":
                sections.append({"use": link[:-len(".html")], "label": grab(r'class="meal-label[^"]*">(.*?)</span>', chunk),
                                 "name": grab(r'class="dish-name">(.*?)</span>', chunk)})
            continue
        sections.append({
            "label": grab(r'class="meal-label[^"]*">(.*?)</span>', chunk),
            "name": grab(r'class="dish-name">(.*?)</h2>', chunk),
            "time": grab(r'class="time-badge">(.*?)</span>', chunk),
            "ingredients": [clean(i) for i in re.findall(r"<li>(.*?)</li>",
                                                         grab_raw(r'<ul class="ingredients[^"]*">(.*?)</ul>', chunk))],
            "method": grab(r'<p class="method">(.*?)</p>', chunk),
        })
    return sections


def parse_card(page_html, url):
    """Our recipe cards: h1, .eyebrow ("... · serves 2"), one .meal block per part, .tip boxes."""
    # shortcut: regexes tied to the card layout; cards in a different layout just open as a page
    sections = card_sections(page_html)
    if not sections:
        return None
    many = len(sections) > 1
    ingredients, steps = [], []
    for sec in sections:
        if many:
            ingredients.append({"heading": sec["name"]})
            steps.append({"heading": sec["name"]})
        ingredients += sec["ingredients"]
        steps += method_steps(sec["method"])
    serves = re.search(r"serves (\d+)", grab(r'class="eyebrow">(.*?)</p>', page_html), re.I)
    tips = [{"label": clean(m), "text": clean(t)} for m, t in
            re.findall(r'<span class="mark">(.*?)</span>\s*<span>(.*?)</span>', page_html, re.S)]
    return {"url": url, "site": site_of(url), "title": grab(r"<h1[^>]*>(.*?)</h1>", page_html) or "Recipe",
            "image": None, "serves": serves.group(1) if serves else "",
            "time": None if many else sections[0]["time"],
            "ingredients": ingredients, "steps": steps, "tips": tips}


def card_path(name):
    """The card file for a /recipes/<name> URL, or None. Never leaves the recipes folder."""
    path = (RECIPES / name).resolve()
    return path if path.parent == RECIPES.resolve() and path.suffix == ".html" and path.is_file() else None


MEATS = ["Chicken", "Beef", "Pork", "Lamb", "Fish", "Salmon", "Prawn", "Tofu"]
CARBS = {"Rice": ["rice", "bibimbap", "risotto"], "Pasta": ["pasta", "spaghetti", "penne", "lasagna", "gnocchi"],
         "Noodles": ["noodle", "ramen", "udon", "pho", "pad thai"], "Potato": ["potato", "mash", "chips"],
         "Bread": ["bread", "burger", "sandwich", "wrap", "taco"]}


def card_group(page_html, title):
    """(meat, carb): the card's <meta name="meat"> / <meta name="carb"> tags, else words in its title, else "Other"."""
    words = title.lower()
    meat = grab(r'<meta name="meat" content="([^"]*)"', page_html) or next((m for m in MEATS if m.lower() in words), "Other")
    carb = (grab(r'<meta name="carb" content="([^"]*)"', page_html)
            or next((c for c, keys in CARBS.items() if any(k in words for k in keys)), "Other"))
    return meat, carb


def list_cards():
    cards = []
    for path in sorted(RECIPES.glob("*.html")):
        page = path.read_text(errors="replace")
        r = parse_card(page, CARDS_URL + path.name)
        title = r["title"] if r else path.stem.replace("-", " ").title()
        meat, carb = card_group(page, title)
        cards.append({"url": CARDS_URL + path.name, "title": title, "meat": meat, "carb": carb,
                      "time": r and (r["time"] or ""), "serves": r and r["serves"]})
    return cards


def group_cards(cards):
    """[(meat, [(carb, [card, ...]), ...]), ...] in A-Z order, with "Other" last at both levels."""
    order = lambda name: (name == "Other", name)
    groups = {}
    for c in cards:
        groups.setdefault(c["meat"], {}).setdefault(c["carb"], []).append(c)
    return [(meat, [(carb, groups[meat][carb]) for carb in sorted(groups[meat], key=order)])
            for meat in sorted(groups, key=order)]


def fetch_recipe(url):
    if "youtu" in site_of(url):
        return None
    if url.startswith(CARDS_URL):
        path = card_path(urllib.parse.unquote(url[len(CARDS_URL):]))
        return parse_card(path.read_text(errors="replace"), url) if path else None
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en-AU,en;q=0.8"})
    with web.open(req, timeout=10) as r:
        page = r.read(5_000_000).decode(r.headers.get_content_charset() or "utf-8", "replace")
    return parse_recipe(page, url)


# ---------- sending links ----------

@app.get("/")
def phone_page():
    return render_template("send.html", history=load("history.json", []), groups=group_cards(list_cards()), pets=pet_status(),
                           master=is_master(), cards_url=CARDS_URL, notes=load("notes.json", []), today=time.strftime("%Y-%m-%d"),
                           msg=request.args.get("msg"), ok=request.args.get("ok") == "1",
                           mac_sound=mac_sound() if is_master() else None)


video = None   # YouTube video id playing in the corner of the screen's pages
VIDEO_PAGES = (HOME_URL, LOCAL + "/recipe", LOCAL + "/recipes")   # the pages that include _video.html


def youtube_id(url):
    m = "youtu" in site_of(url) and re.search(r"(?:youtu\.be/|[?&]v=|/(?:shorts|live|embed)/)([\w-]{11})", url)
    return m.group(1) if m else None


@app.post("/api/send")   # not GET: any web page a phone opens could otherwise push links to the screen
def api_send():
    global video
    url = extract_url(field("url") or field("text"))
    if not url:
        return reply(False, "No link found — copy a link starting with http and try again.", 400)
    if private_link(url):
        return reply(False, "That link goes to a device in the house, so it can't be shown.", 400)
    vid = youtube_id(url)
    if vid and field("original") != "1":
        try:
            ours = current_page().split("?")[0].split("#")[0] in VIDEO_PAGES
        except Exception:
            ours = False
        if ours:   # keep the recipe or dashboard up while cooking along to the video
            video = vid
            add_history(url)
            return reply(True, "Playing in the corner of the screen ✓")
    recipe = None
    if field("original") != "1":
        try:
            recipe = fetch_recipe(url)
        except Exception:
            pass  # site blocked us or timed out: just show the page itself
    try:
        if recipe:
            save("recipe.json", recipe)
            show_on_screen(LOCAL + "/recipe")
        else:
            show_on_screen(url)
    except Exception:
        return reply(False, "The screen isn't ready yet. Give it a minute after switching on.", 503)
    add_history(url, recipe and recipe["title"])
    return reply(True, "Recipe sent — showing the clean view ✓" if recipe else "Sent to the kitchen screen ✓")


@app.post("/api/home")
def api_home():
    try:
        show_on_screen(HOME_URL)
    except Exception:
        return reply(False, "The screen isn't ready yet.", 503)
    return reply(True, "Screen is back on the dashboard.")


# the screen's Chromium is an MPRIS player, so playerctl can pause it
MEDIA = {"play-pause": (["playerctl", "play-pause"], "Play / pause ✓"),
         "quieter": (["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", "10%-"], "Quieter ✓"),
         "louder": (["wpctl", "set-volume", "-l", "1", "@DEFAULT_AUDIO_SINK@", "10%+"], "Louder ✓")}


@app.post("/api/media/<action>")
def api_media(action):
    if action not in MEDIA:
        return reply(False, "Unknown media button.", 404, "media")
    cmd, done = MEDIA[action]
    try:
        subprocess.run(cmd, env=desktop_env(), capture_output=True, timeout=5, check=True)
    except Exception:
        return reply(False, "Nothing is playing on the screen.", 503, "media")   # playerctl fails when no video is open
    return reply(True, done, anchor="media")


def sound_outputs():
    """The speakers PipeWire can play to, from wpctl: [{"id", "name", "default"}], or None if it can't be asked.
    HDMI is the screen's sound; "Mac speakers" is the network link to the Mac; any other output that isn't the Pi's own jack
    is a Bluetooth speaker (only listed when connected)."""
    try:
        text = subprocess.run(["wpctl", "status"], env=desktop_env(), capture_output=True, text=True, timeout=5,
                              check=True).stdout
    except Exception:
        return None
    outs = []
    for line in text.split("Sinks:")[1].split("Sources:")[0].splitlines():
        m = re.search(r"(\*?)\s*(\d+)\. (.+?)\s+\[vol:", line)
        if m:
            outs.append({"id": m[2], "name": m[3].strip(), "default": m[1] == "*"})
    return outs


def sound_kind(o):
    if o["name"] == "Mac speakers":
        return "mac"
    return "hdmi" if "(HDMI)" in o["name"] else "bluetooth" if not o["name"].startswith("Built-in") else "jack"


def sound_state():
    """{"output": "hdmi" or "bluetooth", "bluetooth": whether a Bluetooth speaker is connected}, or None without PipeWire."""
    outs = sound_outputs()
    if outs is None:
        return None
    default = next((o for o in outs if o["default"]), None)
    return {"output": "bluetooth" if default and sound_kind(default) == "bluetooth" else "hdmi",
            "bluetooth": any(sound_kind(o) == "bluetooth" for o in outs)}


@app.post("/api/sound/toggle")
@masters_only
def api_sound_toggle():
    """The dashboard's button: moves the kitchen's sound between the screen (HDMI) and a connected Bluetooth speaker."""
    outs = sound_outputs()
    if outs is None:
        return reply(False, "Couldn't reach the speakers.", 503)
    hdmi = next((o for o in outs if sound_kind(o) == "hdmi"), None)
    bt = next((o for o in outs if sound_kind(o) == "bluetooth"), None)
    if not bt or not hdmi:
        return reply(False, "The Bluetooth speaker isn't connected.", 409)
    default = next((o for o in outs if o["default"]), None)
    target = hdmi if default and sound_kind(default) == "bluetooth" else bt
    if not use_output(target):
        return reply(False, "Couldn't reach the speakers.", 503)
    return reply(True, "Sound on the Bluetooth speaker." if target is bt else "Sound on the screen.")


def use_output(o):
    try:
        for cmd in (["wpctl", "set-default", o["id"]], ["wpctl", "set-mute", o["id"], "0"]):
            subprocess.run(cmd, env=desktop_env(), capture_output=True, timeout=5, check=True)
    except Exception:
        return False
    return True


@app.post("/api/sound/<any(screen, mac):where>")
@masters_only
def api_sound_output(where):
    """The phone page's buttons: the screen (lips in time) or the Mac's speakers (for listening while cooking)."""
    outs = sound_outputs()
    if outs is None:
        return reply(False, "Couldn't reach the speakers.", 503, "media")
    target = next((o for o in outs if sound_kind(o) == ("hdmi" if where == "screen" else "mac")), None)
    if not target:
        return reply(False, "The Mac speakers aren't connected." if where == "mac" else "Couldn't reach the speakers.", 409, "media")
    if not use_output(target):
        return reply(False, "Couldn't reach the speakers.", 503, "media")
    return reply(True, "Sound on the Mac speakers." if where == "mac" else "Sound on the screen.", anchor="media")


def mac_sound():
    """For the phone page: "mac" or "screen" (where the sound is now), or None when there's no link to the Mac."""
    outs = sound_outputs() or []
    if not any(sound_kind(o) == "mac" for o in outs):
        return None
    return "mac" if any(o["default"] and sound_kind(o) == "mac" for o in outs) else "screen"


@app.post("/api/update")
@masters_only
def api_update():
    # its own user unit, not a child of this service: the update restarts this service, which would kill it
    try:
        subprocess.run(["systemd-run", "--user", "--collect", "/usr/local/bin/kitchen", "update"],
                       env=desktop_env(), capture_output=True, timeout=10, check=True)
    except Exception:
        return reply(False, "Couldn't start the update. Run kitchen update on the Pi.", 503, "update")
    return reply(True, "Updating — the screen reloads in about a minute.", anchor="update")


# ---------- timers ----------

@app.get("/api/timers")
def api_timers():
    now = time.time()
    items = sorted(timers.values(), key=lambda t: t["end"])
    return jsonify(return_url=return_url, video=video, pi_alarm=pi_alarm,
                   timers=[{"id": t["id"], "name": t["name"], "remaining": max(0, t["end"] - now)} for t in items])


@app.post("/api/timers")
def api_timer_add():
    try:
        minutes = float(field("minutes"))
    except (TypeError, ValueError):
        return reply(False, "How many minutes?", 400)
    if not 0 < minutes <= 720:
        return reply(False, "Timers can be up to 12 hours.", 400)
    name = clean(field("name") or "")[:40] or f"{minutes:g} min timer"
    tid = int(time.time() * 1000)
    timers[tid] = {"id": tid, "name": name, "end": time.time() + minutes * 60, "alerted": False}
    return reply(True, f"Timer started: {name}")


@app.post("/api/video/close")
def api_video_close():
    global video
    video = None
    return reply(True, "Video closed.")


@app.post("/api/timers/<int:tid>/cancel")
def api_timer_cancel(tid):
    timers.pop(tid, None)
    return reply(True, "Timer cancelled.")


@app.post("/api/timers/<int:tid>/add")
def api_timer_more(tid):
    """+1 min on the phone: a running timer gets another minute, up to the 12 hour limit."""
    t = timers.get(tid)
    if not t or t["end"] <= time.time():
        return reply(False, "That timer has finished.", 404)
    t["end"] = min(t["end"] + 60, time.time() + 720 * 60)
    return reply(True, f"{t['name']}: one more minute")


@app.get("/api/screen")
def api_screen():
    """What the kitchen screen shows, for the phone page's bar: kind is dashboard, video, recipe or page."""
    try:
        page = (current_page() or "").split("#")[0]
    except Exception:
        return jsonify(kind="off", title="")
    if video:   # the corner video plays over the dashboard or a recipe
        h = next((h for h in load("history.json", []) if youtube_id(h["url"]) == video), None)
        return jsonify(kind="video", title=h["site"] if h else "YouTube video")
    if page.startswith(LOCAL + "/recipe") and not page.startswith(LOCAL + "/recipes"):
        return jsonify(kind="recipe", title=(load("recipe.json", {}) or {}).get("title") or "Recipe")
    if page.startswith(LOCAL + "/recipes"):
        return jsonify(kind="page", title="Our recipes")
    if not page or page.startswith(LOCAL):
        return jsonify(kind="dashboard", title="")
    return jsonify(kind="page", title=site_of(page))   # only the site's name, not the address


@app.post("/api/timers/dismiss")
def api_timer_dismiss():
    """Clear finished timers. With back=1, also return the screen to what it was showing."""
    global return_url
    now = time.time()
    for tid in [t["id"] for t in timers.values() if t["end"] <= now]:
        timers.pop(tid, None)
    back, return_url = return_url, None
    if field("back") == "1" and back:
        try:
            show_on_screen(back)
        except Exception:
            pass
    return reply(True, "Alarm dismissed.")


def watch_timers():
    """When a timer finishes while the screen shows another site, bring the dashboard up so the alarm is seen."""
    global return_url
    while True:
        time.sleep(1)
        due = [t for t in list(timers.values()) if t["end"] <= time.time() and not t["alerted"]]
        if not due:
            continue
        for t in due:
            t["alerted"] = True
        try:
            showing = current_page()
            if showing and not showing.startswith(LOCAL):
                return_url = showing
                show_on_screen(HOME_URL)
        except Exception:
            pass


# the alarm plays on the screen's own (HDMI) speakers, whatever output is picked for other sound
ALARM_WAV = DATA / "alarm.wav"
pi_alarm = False                  # True while the Pi sounds alarms itself; otherwise the screen's page beeps
alarm_node, alarm_checked = None, 0.0


def alarm_wav():
    """One beep and a gap, made once: 880 Hz for 0.35 s in 0.9 s, so playing it over and over beeps."""
    if not ALARM_WAV.exists():
        rate = 48000
        beep = b"".join(round(13000 * math.sin(2 * math.pi * 880 * n / rate)).to_bytes(2, "little", signed=True)
                        for n in range(int(rate * .35)))
        with wave.open(str(ALARM_WAV), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(rate)
            w.writeframes(beep + bytes(2 * int(rate * .55)))
    return ALARM_WAV


def hdmi_node():
    """(wpctl id, PipeWire name) of the screen's speakers, or None."""
    hdmi = next((o for o in sound_outputs() or [] if sound_kind(o) == "hdmi"), None)
    if not hdmi:
        return None
    try:
        text = subprocess.run(["wpctl", "inspect", hdmi["id"]], env=desktop_env(), capture_output=True, text=True,
                              timeout=5, check=True).stdout
    except Exception:
        return None
    m = re.search(r'node\.name = "([^"]+)"', text)
    return (hdmi["id"], m[1]) if m else None


def alarm_step():
    """One round: while a finished timer waits, one beep on the HDMI speakers. Returns True while one is ringing."""
    global pi_alarm, alarm_node, alarm_checked
    if not timers:
        return False
    ringing = any(t["end"] <= time.time() for t in list(timers.values()))
    if time.time() - alarm_checked > 5:   # found ahead of time, so the screen knows not to beep as well
        alarm_node, alarm_checked = hdmi_node(), time.time()
    if not alarm_node:
        pi_alarm = False
    elif not ringing:
        pi_alarm = True
    else:
        try:
            for cmd in (["wpctl", "set-mute", alarm_node[0], "0"], ["pw-play", "--target", alarm_node[1], str(alarm_wav())]):
                subprocess.run(cmd, env=desktop_env(), capture_output=True, timeout=5, check=True)
            pi_alarm = True
        except Exception:   # the screen's page takes over, so an alarm is never silent
            pi_alarm, alarm_node = False, None
    return ringing


def watch_alarm():
    while True:
        try:
            ringing = alarm_step()
        except Exception:
            ringing = False
        time.sleep(.2 if ringing else 1)


def desktop_env():
    """The desktop session's D-Bus and runtime dir, for tools that talk to the browser or the speakers."""
    run = f"/run/user/{os.getuid()}"
    return {**os.environ, "DBUS_SESSION_BUS_ADDRESS": f"unix:path={run}/bus", "XDG_RUNTIME_DIR": run}


# ---------- shopping list ----------

# Supermarket sections in the order you walk the shop, and the words that put an item in each.
# shortcut: a fixed word list; anything it doesn't know goes under "Other", add words here when that happens
AISLES = {
    "Fruit & veg": "apple, banana, lemon, lime, orange, mango, pear, peach, kiwi, berries, strawberr, blueberr, grape, "
                   "avocado, tomato, potato, "
                   "sweet potato, onion, spring onion, garlic, ginger, carrot, broccoli, lettuce, spinach, cabbage, "
                   "capsicum, cucumber, zucchini, mushroom, celery, herbs, coriander, basil, parsley, mint, bok choy, "
                   "corn, pumpkin, kale, eggplant, fruit, veg, salad, chilli",
    "Bakery": "bread, roll, bun, wrap, tortilla, bagel, croissant, muffin",
    "Meat & fish": "chicken, beef, pork, lamb, mince, sausage, bacon, ham, steak, fish, salmon, prawn, tuna, turkey",
    "Dairy & eggs": "milk, cheese, butter, yoghurt, yogurt, cream, egg, parmesan, feta, mozzarella, tofu",
    "Pantry": "rice, pasta, spaghetti, penne, noodle, flour, cookies, crackers, sugar, salt, oil, vinegar, soy sauce, fish sauce, sauce, stock, chicken stock, "
              "spice, pepper, honey, coffee, tea, cereal, oats, beans, lentil, jam, peanut butter, mirin, sesame, cornflour, "
              "cornstarch, chocolate, biscuit, chips, nuts, coconut milk, vegemite",
    "Frozen": "frozen, ice cream",
    "Drinks": "juice, soft drink, soda, water, beer, wine, kombucha",
    "Household": "paper towel, toilet paper, toilet roll, tissue, detergent, dishwash, soap, sponge, bin bag, garbage bag, foil, "
                 "cling wrap, baking paper, cleaner, bleach, shampoo, toothpaste, laundry, batteries, light bulb",
    "Pets": "cat food, cat litter, litter, pet food",
}
# longest first, so "peanut butter" beats "butter" and "ice cream" beats "cream"
AISLE_WORDS = sorted(((w, aisle) for aisle, words in AISLES.items() for w in words.split(", ")), key=lambda x: -len(x[0]))
AISLE_ORDER = list(AISLES) + ["Other"]
USUALS_SHOWN = 12


def aisle_of(item):
    text = item.lower()
    for word, aisle in AISLE_WORDS:
        if re.search(rf"\b{re.escape(word)}", text):
            return aisle
    for word in re.findall(r"[a-z]{5,}", text):  # typos like "vinager" or "brocoli": same first letter, nearly the same spelling
        score, aisle = max(((similar(word, w), a) for w, a in AISLE_WORDS if " " not in w and w[0] == word[0]),
                           default=(0, "Other"))
        if score >= 0.7:
            return aisle
    return "Other"


def similar(a, b):
    return max(difflib.SequenceMatcher(None, a, b).ratio(), difflib.SequenceMatcher(None, b, a).ratio())


@app.get("/api/list")
def api_list():
    # title() here too, so items added before new ones were title-cased match
    moved = load("aisles.json", {})   # sections picked by hand on the list; they beat the word list
    items = [{**i, "item": title(i["item"]),
              "aisle": moved.get(i["item"].lower()) or i.get("group") or aisle_of(i["item"])}
             for i in load("shopping.json", [])]
    # usuals: what we buy most often and isn't on the list now, as one-tap buttons on the phone page
    on = {i["item"].lower() for i in items if not i["done"]}
    bought = load("usuals.json", {})
    usuals = [title(u) for u in sorted(bought, key=lambda u: -bought[u]) if u not in on][:USUALS_SHOWN]
    aisles = aisle_order(items)
    return jsonify(items=sorted(items, key=lambda i: aisles.index(i["aisle"])), usuals=usuals, aisles=aisles,
                   shops=sorted({i["shop"] for i in items if i.get("shop")}, key=str.lower))


def aisle_order(items):
    """The built-in sections, then any others from Grocy's product groups, with "Other" last."""
    extra = {i.get("aisle") or i.get("group") for i in items} - set(AISLE_ORDER) - {None}
    return AISLE_ORDER[:-1] + sorted(extra, key=str.lower) + AISLE_ORDER[-1:]


UNITS = (r"kg|g|ml|l|tsp|tbsp|teaspoons?|tablespoons?|cups?|oz|lbs?|cm|cans?|tins?|jars?|packets?|bunch(?:es)?|"
         r"pinch(?:es)?|cloves?|slices?|pieces?|sprigs?|handfuls?|small|medium|large")
# a leading amount: "40ml", "1 1/2 cups", "2-3 tbsp", "2 x 400g cans". Units only count after a number, so "Cloves" stays.
AMOUNT_RE = re.compile(rf"^(?:(?:\d+/\d+|{NUM})\s*(?:(?:-|–|to|x)\s*)?(?:(?:{UNITS})\b\.?\s*)*)+(?:of\s+)?", re.I)


def shop_name(ingredient):
    """What to buy from a recipe line: "15g garlic, minced (3 cloves)" -> "garlic"."""
    text = clean(re.sub(r"\([^)]*\)", "", clean(ingredient)).split(",")[0])
    return AMOUNT_RE.sub("", text).strip() or text


@app.get("/api/products")
def api_products():
    """Grocy's product names, as of the last sync, for the add box's suggestions."""
    return jsonify(products=load("grocy_products.json", []))


@app.post("/api/list")
def api_list_add():
    recipe_lines = field("ingredients")   # a list, from a recipe's + buttons: amounts and prep come off
    if isinstance(recipe_lines, list):
        texts = [shop_name(str(x)) for x in recipe_lines[:100]]
    else:
        texts = re.split(r"[,\n]", field("item") or "")   # "milk, eggs, bread" adds three items
    new = [title(clean(x)[:80]) for x in texts if clean(x)]
    typed = field("new_product") is True   # typed in the phone page's box: Grocy gets a product if it has none
    if not new:
        return reply(False, "Type something to add.", 400, "list")
    with data_lock:
        items = load("shopping.json", [])
        have = {grocy_key(i["item"]): i for i in items if not i["done"]}   # "Apple 🍎" and "Apple" are one item
        for n, item in enumerate(new):
            old = have.get(grocy_key(item))
            if old is None:
                have[grocy_key(item)] = i = {"id": int(time.time() * 1000) + n, "item": item, "done": False}
                items.append(i)
            elif no_icons(item) != item and no_icons(old["item"]) == old["item"]:
                old["item"] = item   # typed with an icon this time: the item gets it
            if typed:
                have[grocy_key(item)]["new_product"] = True
        save("shopping.json", items)
    list_changed()
    return reply(True, "Added to the list.", anchor="list")


@app.post("/api/list/<int:iid>/toggle")
def api_list_toggle(iid):
    with data_lock:
        items = load("shopping.json", [])
        for i in items:
            if i["id"] == iid:
                i["done"] = not i["done"]
        save("shopping.json", items)
    list_changed()
    return reply(True, "Updated.", anchor="list")


@app.post("/api/list/<int:iid>/aisle")
def api_list_aisle(iid):
    aisle = field("aisle")
    if aisle not in aisle_order(load("shopping.json", [])):
        return reply(False, "Pick a section.", 400, "list")
    with data_lock:
        name = next((i["item"].lower() for i in load("shopping.json", []) if i["id"] == iid), None)
        if name:   # remembered by name, so the item lands there next time too
            save("aisles.json", {**load("aisles.json", {}), name: aisle})
    return reply(True, "Moved.", anchor="list")


@app.post("/api/list/<int:iid>/remove")
@masters_only
def api_list_remove(iid):
    with data_lock:
        save("shopping.json", [i for i in load("shopping.json", []) if i["id"] != iid])
    list_changed()
    return reply(True, "Removed.", anchor="list")


@app.post("/api/list/clear")
@masters_only
def api_list_clear():
    with data_lock:
        items = load("shopping.json", [])
        count_bought(i["item"].lower() for i in items if i["done"])
        save("shopping.json", [i for i in items if not i["done"]])
    list_changed()
    return reply(True, "Ticked items cleared.", anchor="list")


def count_bought(names):
    """How many times each item was ticked and cleared, for the usuals buttons. Call with data_lock held."""
    bought = load("usuals.json", {})
    for name in names:
        bought[name] = bought.get(name, 0) + 1
    save("usuals.json", bought)


# ---------- wish list ----------
# Kept on the Pi like the shopping list, so the screen and every phone show the same one. Sorted by priority.
PRIORITIES = ["High", "Medium", "Low"]


def web_link(text):
    """A wish's link as a web address, or None. "amazon.com/x" gets https://; anything else (javascript:...) is refused."""
    if text and not re.match(r"https?://", text, re.I) and "." in text and " " not in text:
        text = "https://" + text
    if not re.fullmatch(r"https?://[^\s<>\"']{1,2000}", text or "", re.I):
        return None
    return trim_link(text)


TRACKING_TAG = re.compile(r"(utm_|ot_|gad_|mc_|_ga$|fbclid$|gclid$|msclkid$|srsltid$|igshid$|dclid$|yclid$|ref$|ref_$)", re.I)   # shortcut: a list of known ad tags; add new prefixes when a shop's link grows a new tail


def trim_link(url):
    """The link without tracking tags (utm_source, fbclid...), so the same product link stays and the tail goes."""
    base, _, query = url.partition("?")
    keep = [q for q in query.split("&") if q and not TRACKING_TAG.match(q.split("=")[0])]
    return base + ("?" + "&".join(keep) if keep else "")


# Sections, like the shopping list's aisles: a word list guesses one from the name, and a wish can be moved by hand.
WISH_SECTIONS = {   # shortcut: a fixed word list; anything it doesn't know goes under "Other", add words here when that happens
    "Baby": "pram, stroller, cot, high chair, bottle, breast pump, pump, nappy, car seat, baby, carrier, bassinet, swaddle",
    "Kitchen": "pan, knife, mixer, kettle, blender, bowl, toaster, cook, oven, coffee machine, plate, cup",
    "Home": "lamp, chair, sofa, couch, rug, bed, pillow, towel, shelf, desk, vacuum, mattress, curtain",
    "Clothes": "shirt, jacket, shoe, boot, dress, pants, jeans, hat, socks, coat",
    "Toys": "toy, lego, puzzle, game, doll, book",
    "Tech": "phone, laptop, tablet, camera, headphone, speaker, tv, television, watch",
    "Outdoors": "tent, bike, bicycle, camping, bbq, barbecue, pram cover, esky",
}
WISH_SECTION_ORDER = list(WISH_SECTIONS) + ["Other"]


def section_of(name):
    text = name.lower()
    for section, words in WISH_SECTIONS.items():
        if any(re.search(rf"\b{re.escape(w)}", text) for w in words.split(", ")):
            return section
    return "Other"


@app.get("/api/wishes")
def api_wishes():
    wishes = load("wishes.json", [])
    for w in wishes:
        w.setdefault("section", section_of(w["name"]))   # wishes saved before sections existed
    wishes = sorted(wishes, key=lambda w: PRIORITIES.index(w["priority"]))   # stable: then in the order added
    return jsonify(wishes=wishes, priorities=PRIORITIES, sections=WISH_SECTION_ORDER)


@app.post("/api/wishes/<int:wid>/section")
def api_wish_section(wid):
    section = field("section")
    if section not in WISH_SECTION_ORDER:
        return reply(False, "Pick a section.", 400, "wishes")
    with data_lock:
        wishes = load("wishes.json", [])
        for w in wishes:
            if w["id"] == wid:
                w["section"] = section
        save("wishes.json", wishes)
    return reply(True, "Moved.", anchor="wishes")


@app.post("/api/wishes")
def api_wish_add():
    name = title(clean(field("name") or "")[:80])
    typed = [clean(field(k) or "") for k in ("link", "link2")]
    links = [web_link(t) for t in typed if t]
    if not name and not links:
        return reply(False, "Type what you wish for, or add a link.", 400, "wishes")
    if None in links:
        return reply(False, "A link must be a web address, like https://...", 400, "wishes")
    priority = field("priority") if field("priority") in PRIORITIES else "Medium"
    price = clean(field("price") or "")[:20]
    page = ""
    if links and (not name or not price) and not private_link(links[0]):
        page = fetch_page(links[0])   # nothing typed for the name or price: read them from the shop page
    page_name = title(grab(r"<title[^>]*>(.*?)</title>", page)[:80])
    price = price or page_price(page)
    check = bool(links) and (not (name or page_name) or not price)   # the shop page wouldn't give it: flag it for later
    name = name or page_name or site_of(links[0])
    add_wish(name, links, price, priority, check)
    return reply(True, "Added to the wish list.", anchor="wishes")


def fetch_page(url):
    """The shop page's HTML, or "" when it can't be read (blocked, or too slow)."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en-AU,en;q=0.8"})
        with web.open(req, timeout=10) as r:
            return r.read(1_000_000).decode(r.headers.get_content_charset() or "utf-8", "replace")
    except Exception:
        return ""


def add_wish(name, links, price, priority, check=False):
    with data_lock:
        wishes = load("wishes.json", [])
        new_id = max([int(time.time() * 1000)] + [w["id"] + 1 for w in wishes])   # two wishes in one millisecond still differ
        wishes.append({"id": new_id, "name": name, "links": links, "price": price, "priority": priority,
                       "section": section_of(name), "check": check})
        save("wishes.json", wishes)


PRICE_TAGS = [   # where a shop page says what it costs: a price meta tag, or the product data search engines read
    r'<meta[^>]+(?:product:price:amount|og:price:amount)[^>]+content=["\'](\d+(?:[.,]\d+)*)',
    r'<meta[^>]+content=["\'](\d+(?:[.,]\d+)*)[^>]+(?:product:price:amount|og:price:amount)',
    r'"price"\s*:\s*"?(\d+(?:[.,]\d+)*)',   # shortcut: the first price in the page's data, so a "related items" price could be picked up
]


def page_price(page):
    """The price a shop page lists, as "$12.50", or "" when it lists none."""
    for pattern in PRICE_TAGS:
        m = re.search(pattern, page, re.I)
        if m:
            return "$" + m[1]
    return ""


@app.post("/api/wishes/link")
def api_wish_link():
    """A link from the phone's send box: the page's title is the wish's name and its listed price goes in too.
    It goes in as Medium; change it on the list."""
    url = extract_url(field("url") or field("text"))
    if not url:
        return reply(False, "No link found — copy a link starting with http and try again.", 400, "list")
    if private_link(url):
        return reply(False, "That link goes to a device in the house, so it can't be added.", 400, "list")
    page = fetch_page(url)   # blocked or too slow: "" and the wish is named after its site, with no price
    name = title(grab(r"<title[^>]*>(.*?)</title>", page)[:80])
    price = page_price(page)
    add_wish(name or site_of(url), [trim_link(url)], price, "Medium", check=not (name and price))   # flagged when the page gave no name or price
    return reply(True, "Added to the wish list ✓", anchor="list")


@app.post("/api/wishes/<int:wid>/priority")
def api_wish_priority(wid):
    priority = field("priority")
    if priority not in PRIORITIES:
        return reply(False, "Pick a priority.", 400, "wishes")
    with data_lock:
        wishes = load("wishes.json", [])
        for w in wishes:
            if w["id"] == wid:
                w["priority"] = priority
        save("wishes.json", wishes)
    return reply(True, "Moved.", anchor="wishes")


@app.post("/api/wishes/<int:wid>/edit")
def api_wish_edit(wid):
    """The edit form: name, links and price. Priority has its own dropdown."""
    name = title(clean(field("name") or "")[:80])
    typed = [clean(field(k) or "") for k in ("link", "link2")]
    links = [web_link(t) for t in typed if t]
    if not name:
        return reply(False, "Type what you wish for.", 400, "wishes")
    if None in links:
        return reply(False, "A link must be a web address, like https://...", 400, "wishes")
    with data_lock:
        wishes = load("wishes.json", [])
        for w in wishes:
            if w["id"] == wid:
                price = clean(field("price") or "")[:20]
                w.update(name=name, links=links, price=price, check=bool(links) and not price)   # a price saved clears the flag
        save("wishes.json", wishes)
    return reply(True, "Saved.", anchor="wishes")


@app.post("/api/wishes/<int:wid>/remove")
@masters_only
def api_wish_remove(wid):
    with data_lock:
        save("wishes.json", [w for w in load("wishes.json", []) if w["id"] != wid])
    return reply(True, "Removed.", anchor="wishes")


# ---------- shopping list <-> Home Assistant ----------
# Both keep their own list. After a change on either side HA sends its whole list to /api/list/ha (ha/kitchen.yaml);
# the kitchen takes what changed in HA and answers with what HA must change. Set HA_URL in the conf to turn it on.
HA_URL = os.environ.get("HA_URL", "").rstrip("/")


def poke_ha(hook="kitchen-shopping-list"):
    """Tell HA something on the kitchen side changed (or is wanted), so it starts a sync: the list, or the calendar."""
    def send():
        try:
            urllib.request.urlopen(urllib.request.Request(f"{HA_URL}/api/webhook/{hook}", b"{}",
                                                          {"Content-Type": "application/json"}), timeout=5).close()
        except OSError:
            pass   # HA is down: the next change on either side, or HA starting, syncs it
    if HA_URL:
        threading.Thread(target=send, daemon=True).start()


def merge_list(theirs, their_names, seen, key_of=str.lower):
    """Three-way merge of another list (name -> ticked) into ours, by item name. seen is what both agreed on last
    time: a side that differs from it has changed, and when both have, the kitchen wins. Saves our list. Returns
    what the other side must change, [(name, "add" | "remove" | "tick", ticked, name to show)], and what both then
    agree on. Call with data_lock held."""
    items = load("shopping.json", [])
    mine, names = {}, {}
    for i in items:
        key = key_of(i["item"])
        mine[key] = mine.get(key, True) and i["done"]
        names[key] = i["item"]
    changes, agreed, bought = [], {}, []
    for key in sorted(theirs.keys() | mine.keys()):
        t, k, s = theirs.get(key), mine.get(key), seen.get(key)
        if t != k and k != s:     # changed in the kitchen: the other side is told
            changes.append((key, "remove" if k is None else "add" if t is None else "tick", k, names.get(key)))
        elif t != k:              # changed on the other side only: the kitchen follows
            if t is None:
                bought += [names.get(key, key).lower()] if k else []   # ticked, then cleared over there
                items = [i for i in items if key_of(i["item"]) != key]
            elif k is None:
                items.append({"id": int(time.time() * 1000) + len(items), "item": title(their_names[key]), "done": t})
            else:
                for i in items:
                    if key_of(i["item"]) == key:
                        i["done"] = t
            k = t
        if k is not None:
            agreed[key] = k
    count_bought(bought)
    save("shopping.json", items)
    return changes, agreed


def sync_with_ha(ha_items):
    """Merge HA's list ([{summary, status, uid}]) with ours. Returns HA's to-do actions."""
    ha, uids, ha_names = {}, {}, {}     # name -> ticked (only when every copy is), its uids in HA, as written in HA
    for i in ha_items:
        key = clean(i.get("summary") or "").lower()
        if key:
            ha[key] = ha.get(key, True) and i.get("status") == "completed"
            uids.setdefault(key, []).append(i.get("uid") or i["summary"])
            ha_names[key] = clean(i["summary"])[:80]
    with data_lock:
        before = load("shopping.json", [])
        changes, agreed = merge_list(ha, ha_names, load("ha_list.json", {}))
        save("ha_list.json", agreed)
        if load("shopping.json", []) != before:
            grocy_wake.set()   # pass HA's change on to Grocy
    todo = []
    for key, what, done, name in changes:
        if what == "remove":
            todo += [{"service": "remove_item", "data": {"item": u}} for u in uids[key]]
        elif what == "add":
            todo.append({"service": "add_item", "data": {"item": name}})
            if done:
                todo.append({"service": "update_item", "data": {"item": name, "status": "completed"}})
        else:
            todo += [{"service": "update_item", "data": {"item": u, "status": "completed" if done else "needs_action"}}
                     for u in uids[key]]
    return todo


# ---------- shopping list <-> Grocy ----------
# Grocy can't call the kitchen, so the kitchen asks it every 30 s, and straight away when its own list changes.
# Set GROCY_URL in the conf and put an API key (Grocy: Manage API keys) in the data folder's grocy_key file.
GROCY_URL = os.environ.get("GROCY_URL", "").rstrip("/")
GROCY_LIST = 1   # Grocy's default shopping list
grocy_wake = threading.Event()


def list_changed():
    """The kitchen's list changed: HA and Grocy are brought up to date."""
    poke_ha()
    grocy_wake.set()


def no_icons(name):
    """A name without its emoji: "Bananas 🍌" -> "Bananas". Grocy gets this; the kitchen's list keeps the icon."""
    kept = "".join(c for c in name if not (c in "\u200d\ufe0f\u20e3" or "\U0001f3fb" <= c <= "\U0001f3ff"
                                           or "\U000e0020" <= c <= "\U000e007f"
                                           or (c >= "\u2190" and unicodedata.category(c) == "So")))
    return clean(kept) or name   # nothing but an icon: it stays


def grocy_key(name):
    return no_icons(name).lower()


def grocy_api(method, path, body=None):
    req = urllib.request.Request(f"{GROCY_URL}/api/{path}", None if body is None else json.dumps(body).encode(),
                                 {"GROCY-API-KEY": (DATA / "grocy_key").read_text().strip(),
                                  "Content-Type": "application/json", "Accept": "application/json"}, method=method)
    with urllib.request.urlopen(req, timeout=10) as r:
        text = r.read()
    return json.loads(text) if text else None


GROCY_SHOP = os.environ.get("GROCY_SHOP", "Aldi")   # a new product's default store
KEPT_IN = {"Meat & fish": "fridge", "Dairy & eggs": "fridge", "Fruit & veg": "fridge", "Frozen": "freezer"}


def add_new_products(by_name):
    """Typed items Grocy has no product for become products, filed by the kitchen's section. Adds them to by_name."""
    want = {}
    for i in load("shopping.json", []):
        key = grocy_key(i["item"])
        if i.get("new_product") and key not in by_name and any(c.isalnum() for c in key):
            want[key] = i["item"]
    if not want:
        return
    groups, shops, places, units = ({clean(x["name"]).lower(): x["id"] for x in grocy_api("GET", f"objects/{t}")}
                                    for t in ("product_groups", "shopping_locations", "locations", "quantity_units"))
    moved = load("aisles.json", {})
    for key, item in want.items():
        aisle = moved.get(item.lower()) or aisle_of(item)
        unit = units.get("piece") or next(iter(units.values()), None)
        body = {"name": title(no_icons(item)),
                "location_id": places.get(KEPT_IN.get(aisle, "pantry")) or next(iter(places.values()), None),
                "qu_id_stock": unit, "qu_id_purchase": unit}
        if aisle.lower() in groups:
            body["product_group_id"] = groups[aisle.lower()]
        if GROCY_SHOP.lower() in shops:
            body["shopping_location_id"] = shops[GROCY_SHOP.lower()]
        try:
            made = grocy_api("POST", "objects/products", body)
        except (OSError, ValueError) as e:   # tried again next round; the list still syncs
            print(f"Grocy: couldn't add the product {body['name']}: {e}", flush=True)
            continue
        by_name[key] = {**body, "id": made["created_object_id"]}


def sync_with_grocy():
    """One round with Grocy's shopping list. A row is named by its product, or else by its note."""
    products = {str(p["id"]): p for p in grocy_api("GET", "objects/products")}
    by_name = {grocy_key(clean(p["name"])): p for p in products.values()}
    groups, shops = ({str(x["id"]): clean(x["name"])[:40] for x in grocy_api("GET", f"objects/{t}")}
                     for t in ("product_groups", "shopping_locations"))
    sections = {a.lower(): a for a in AISLE_ORDER}   # a group named like a built-in section joins it
    add_new_products(by_name)
    products.update({str(p["id"]): p for p in by_name.values()})
    names = sorted((clean(p["name"]) for p in products.values()), key=str.lower)
    if names != load("grocy_products.json", []):
        save("grocy_products.json", names)
    theirs, their_names, rows, amounts = {}, {}, {}, {}
    for r in grocy_api("GET", "objects/shopping_list"):
        if str(r.get("shopping_list_id")) != str(GROCY_LIST):
            continue
        product = products.get(str(r.get("product_id")))
        name = clean(product["name"] if product else (r.get("note") or "").split("\n")[0])[:80]
        if name:
            if not product and no_icons(name) != name:   # a note with an icon: taken off, and linked if it's a product
                name = no_icons(name)
                p = by_name.get(name.lower())
                grocy_api("PUT", f"objects/shopping_list/{r['id']}",
                          {"product_id": p["id"], "qu_id": p.get("qu_id_purchase"), "note": ""} if p else {"note": name})
            note = r.get("note") or ""
            if product and no_icons(note) != note and grocy_key(note) == grocy_key(name):
                grocy_api("PUT", f"objects/shopping_list/{r['id']}", {"note": ""})   # only the name again, with an icon
            name = no_icons(name)
            key, done = name.lower(), str(r.get("done")) == "1"
            theirs[key] = theirs.get(key, True) and done
            their_names[key] = name
            rows.setdefault(key, []).append(r["id"])
            amounts[key] = amounts.get(key, 0) + float(r.get("amount") or 0)
    with data_lock:
        seen = {grocy_key(k): v for k, v in load("grocy_list.json", {}).items()}
        before = load("shopping.json", [])
        changes, agreed = merge_list(theirs, their_names, seen, grocy_key)
        items = load("shopping.json", [])
        # kept on the item, so they're still there while Grocy is off
        for i in items:   # from Grocy: the amount (shown when more than one), the section and the shop
            n = amounts.get(grocy_key(i["item"]), 0)
            p = by_name.get(grocy_key(i["item"])) or {}
            if p:
                i.pop("new_product", None)
            for field_, value in (("group", groups.get(str(p.get("product_group_id")))),
                                  ("shop", shops.get(str(p.get("shopping_location_id"))))):
                i.pop(field_, None)
                if value:
                    i[field_] = sections.get(value.lower(), value) if field_ == "group" else value
            i.pop("qty", None)
            if n > 1:
                i["qty"] = int(n) if n == int(n) else n
        save("shopping.json", items)
        changed_here = items != before
    if changed_here:
        poke_ha()
    failed = None
    for key, what, done, name in changes:
        try:
            if what == "add":
                p = by_name.get(key)
                grocy_api("POST", "objects/shopping_list",
                          {"shopping_list_id": GROCY_LIST, "amount": 1, "done": int(done),
                           **({"product_id": p["id"], "qu_id": p.get("qu_id_purchase")} if p else {"note": no_icons(name)})})
            else:
                for rid in rows[key]:
                    grocy_api("DELETE" if what == "remove" else "PUT", f"objects/shopping_list/{rid}",
                              None if what == "remove" else {"done": int(done)})
        except (OSError, ValueError) as e:
            failed = e
            # not agreed after all: or next time a missing row would look like Grocy removed it, and ours would go too
            if key in seen:
                agreed[key] = seen[key]
            else:
                agreed.pop(key, None)
    save("grocy_list.json", agreed)
    if failed:
        raise failed


def unlisted(lines, products):
    """The ingredient lines naming no product, each still under its section heading."""
    out, heading = [], None
    for line in lines:
        if isinstance(line, dict):
            heading = line
        elif not products_in(line, products):
            out += ([heading] if heading else []) + [line]
            heading = None
    return out


def grocy_recipe(card, products=()):
    """A card as a Grocy recipe. Lines naming a product are in Grocy's ingredient list (grocy_ingredients), here or
    in an included recipe; the text has only the other lines, so nothing is lost or shown twice, and the method."""
    esc = html.escape
    out, in_list = [], False
    also = unlisted(card.get("linked", card)["ingredients"], products)
    for tag, heading, rows in (("ul", "Also needed", also), ("ol", "Method", card["steps"])):
        if not rows:
            continue
        out.append(f"<h3>{heading}</h3>")
        for row in rows:
            part = row.get("heading") if isinstance(row, dict) else None
            if part:
                out += [f"</{tag}>"] * in_list + [f"<h4>{esc(part)}</h4>"]
                in_list = False
            else:
                out += [f"<{tag}>"] * (not in_list) + [f"<li>{esc(row['text'] if isinstance(row, dict) else row)}</li>"]
                in_list = True
        out += [f"</{tag}>"] * in_list
        in_list = False
    out += [f"<p><b>{esc(t['label'])}</b> {esc(t['text'])}</p>" for t in card.get("tips") or []]
    out.append("<p><i>Copied from the kitchen screen's card. Changes made here are replaced when the card changes.</i></p>")
    serves = re.search(r"\d+", str(card.get("serves") or ""))
    n = int(serves[0]) if serves and int(serves[0]) > 0 else 1
    return {"name": card["title"], "description": "".join(out), "base_servings": n, "desired_servings": n, "type": "normal"}


# words a recipe uses for a product with another name
ALSO_CALLED = {"vegetable oil": "neutral oil", "pepper": "black pepper", "mayo": "japanese mayo", "cream corn": "creamed corn",
               "cooked rice": "jasmine rice", "peas": "frozen peas", "edamame": "frozen edamame", "yoghurt": "plain yoghurt",
               "chashu": "chashu pork", "vermicelli": "vermicelli noodles", "breadcrumbs": "panko breadcrumbs", "sake": "cooking sake"}


def match_words(text):
    """Lower-case words with plurals taken off, so "Carrots" and "carrot" are the same. Brackets are left out."""
    out = []
    for w in re.findall(r"[^\W\d_]+", re.sub(r"\([^)]*\)", " ", text.lower())):
        if len(w) > 3 and w.endswith("ies"):
            w = w[:-3] + "y"
        elif w.endswith("oes"):
            w = w[:-2]
        elif len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
            w = w[:-1]
        out.append(w)
    return out


def products_in(line, products):
    """The Grocy products a recipe line names ("Olive oil, salt & pepper" names three). Longer names win, so
    "chicken stock" is never also "chicken", and a word is only used once."""
    named = {tuple(match_words(no_icons(p["name"]))): p for p in products}
    for said, means in ALSO_CALLED.items():
        p = named.get(tuple(match_words(means)))
        if p:
            named.setdefault(tuple(match_words(said)), p)
    words, used, found = match_words(line), set(), []
    for name in sorted((n for n in named if n), key=lambda n: (-len(n), -len(" ".join(n)))):
        for at in range(len(words) - len(name) + 1):
            span = range(at, at + len(name))
            if tuple(words[at:at + len(name)]) == name and not used.intersection(span):
                used.update(span)
                if named[name] not in [p for _, p in found]:
                    found.append((at, named[name]))
    return [p for _, p in sorted(found, key=lambda f: f[0])]


def grocy_ingredients(card, products):
    """The card's lines as Grocy ingredient rows, for those that name a product. The card's amount is shown as
    written ("500g"), since cups and spoons don't convert to Grocy's units; Grocy only checks there is some."""
    rows, part = [], ""
    for line in card["ingredients"]:
        if isinstance(line, dict):
            part = line.get("heading") or ""
            continue
        found = products_in(line, products)
        amount = AMOUNT_RE.match(clean(line))
        for p in found:
            rows.append({"product_id": p["id"], "qu_id": p.get("qu_id_stock"), "amount": 1,
                         "variable_amount": (len(found) == 1 and amount and amount[0].strip()) or "as needed",
                         "only_check_single_unit_in_stock": 1, "ingredient_group": part, "note": clean(line)})
    return rows


def card_parts(card):
    """The card's ingredients by section: [(heading, [lines])]. Lines before any heading have an empty one."""
    parts = [("", [])]
    for line in card["ingredients"]:
        if isinstance(line, dict):
            parts.append((line.get("heading") or "", []))
        else:
            parts[-1][1].append(line)
    return [p for p in parts if p[1]]


def same_ingredients(lines):
    return sorted(" ".join(match_words(x)) for x in lines)


def part_card(card, heading, lines):
    """One section as a card of its own, with the method under the heading of the same name."""
    steps, inside = [], False
    for s in card["steps"]:
        if s.get("heading"):
            inside = s["heading"].strip().lower() == heading.strip().lower()
        elif inside:
            steps.append(s)
    return {"title": f"{card['title']}: {heading}"[:120], "serves": card.get("serves"), "ingredients": lines,
            "steps": steps, "tips": []}


def copy_cards_to_grocy():
    """Our cards are the originals: new and changed ones go to Grocy. A card in sections becomes a main recipe that
    includes one recipe for each section but the last (the putting-together, which stays in the main one). A section
    with the same ingredients as another card includes that card's recipe instead. Grocy's own recipes are never
    touched and no recipe is deleted there. grocy_recipes.json holds which Grocy recipe is whose, what was last sent
    and the ingredient rows and inclusions we made: only those are replaced, so ones added by hand stay."""
    sent = load("grocy_recipes.json", {})
    there = {str(r["id"]): r for r in grocy_api("GET", "objects/recipes")}
    names = {clean(r.get("name") or "").lower() for r in there.values()}
    products = grocy_api("GET", "objects/products")
    existing = {}   # table -> the ids Grocy has now, read once and only when something is to be replaced

    def keep(): save("grocy_recipes.json", sent)   # after each step, so a failure part way doesn't make copies twice

    def replace(entry, field_, table, new_rows):
        if table not in existing:
            existing[table] = grocy_api("GET", f"objects/{table}")
        entry.setdefault(field_, [])
        for old_id in list(entry[field_]):
            if any(str(r["id"]) == str(old_id) for r in existing[table]):
                grocy_api("DELETE", f"objects/{table}/{old_id}")
            entry[field_].remove(old_id)
            keep()
        for row in new_rows:
            entry.setdefault(field_, []).append(grocy_api("POST", f"objects/{table}", row)["created_object_id"])
            keep()

    def send(key, card):
        """Makes or updates one recipe. Its Grocy id, or None when one by this name was made in Grocy."""
        body, rows = grocy_recipe(card, products), grocy_ingredients(card.get("linked", card), products)
        # a new product that matches a line changes the digest too, so it gets linked
        digest = hashlib.sha256(json.dumps([body, rows], sort_keys=True).encode()).hexdigest()
        old = sent.get(key)
        if old and str(old["id"]) in there:
            if old["hash"] == digest:
                return old["id"]
            grocy_api("PUT", f"objects/recipes/{old['id']}", body)
            entry = old
        elif body["name"].lower() in names:
            return None   # leave it alone
        else:
            entry = {"id": grocy_api("POST", "objects/recipes", body)["created_object_id"]}
            names.add(body["name"].lower())
        sent[key] = entry
        entry["hash"] = ""   # no hash until the rows are in too
        keep()
        replace(entry, "rows", "recipes_pos", [{**r, "recipe_id": entry["id"]} for r in rows])
        entry["hash"] = digest
        keep()
        return entry["id"]

    cards = {}
    for path in sorted(RECIPES.glob("*.html")):
        card = parse_card(path.read_text(encoding="utf-8", errors="replace"), CARDS_URL + path.name)
        if card:
            cards[path.name] = card
    parts = {name: card_parts(c) for name, c in cards.items()}
    whole = {name: send(name, c) for name, c in cards.items() if len(parts[name]) < 2}   # first: others include these
    for name, card in cards.items():
        if len(parts[name]) < 2:
            continue
        includes, own = [], []   # (recipe id, servings), and the sections the main recipe lists itself
        for n, (heading, lines) in enumerate(parts[name]):
            rid = None
            if n < len(parts[name]) - 1 and heading:
                other = next((o for o in whole if whole[o] and same_ingredients(lines)
                              == same_ingredients(x for _, ls in parts[o] for x in ls)), None)
                if other:
                    rid, serves = whole[other], grocy_recipe(cards[other])["base_servings"]
                else:
                    piece = part_card(card, heading, lines)
                    rid, serves = send(f"{name}#{heading}", piece), grocy_recipe(piece)["base_servings"]
            if rid is None:
                own += ([{"heading": heading}] if heading else []) + lines
            elif rid not in [i for i, _ in includes]:
                includes.append((rid, serves))
        # the main recipe's text keeps everything; its ingredient rows are only what no included recipe brings
        main = send(name, {**card, "linked": {"ingredients": own}})
        if main is None:
            continue
        entry = sent[name]
        wanted = json.dumps([[str(i), n] for i, n in includes])
        if "recipes_nestings" not in existing:
            existing["recipes_nestings"] = grocy_api("GET", "objects/recipes_nestings")
        have = {str(r["id"]) for r in existing["recipes_nestings"]}
        if entry.get("nested") == wanted and all(str(i) in have for i in entry.get("nests", [])):
            continue
        by_hand = {str(r["includes_recipe_id"]) for r in existing["recipes_nestings"]
                   if str(r["recipe_id"]) == str(main) and str(r["id"]) not in {str(i) for i in entry.get("nests", [])}}
        entry["nested"] = ""
        replace(entry, "nests", "recipes_nestings", [{"recipe_id": main, "includes_recipe_id": i, "servings": n}
                                                     for i, n in includes if str(i) not in by_hand])
        entry["nested"] = wanted
        keep()


def watch_grocy():
    last = None
    while True:
        grocy_wake.clear()
        try:
            sync_with_grocy()
            copy_cards_to_grocy()
            error = None
        except Exception as e:   # Grocy off or a bad key: the kitchen list carries on, and the next round catches up
            error = f"{type(e).__name__}: {e}"
        if error != last:
            print(f"Grocy sync: {error or 'working again'}", flush=True)
            last = error
        grocy_wake.wait(30)


# ---------- the household calendar, from Home Assistant ----------
# Each person keeps a Local Calendar in HA; HA sends all of them here every 5 minutes (ha/kitchen.yaml). The kitchen
# only shows them: events are added and changed in the HA app, so only people with an HA login can.

def when_in(value, what):
    """An HA event time: "YYYY-MM-DD" for all-day events, else a date and time with its UTC offset."""
    s = str(value or "")
    try:
        return date.fromisoformat(s).isoformat() if len(s) == 10 else datetime.fromisoformat(s).isoformat()
    except ValueError:
        raise Bad(f"{what} has a time that isn't a date.")


def calendars_in(d):
    """What HA sent: {"calendars": [{"id": "calendar.sam", "name", "events": [{"summary", "start", "end", ...}]}]}."""
    out = []
    for cal in ((d or {}).get("calendars") if isinstance((d or {}).get("calendars"), list) else [])[:20]:
        cid = str(cal.get("id") or "")
        if not re.fullmatch(r"calendar\.[a-z0-9_]{1,60}", cid):
            raise Bad("A calendar has an id that isn't calendar.something.")
        name = text_in(cal.get("name"), 40, "A calendar") or cid.split(".", 1)[1].replace("_", " ").title()
        events = []
        for e in (cal.get("events") if isinstance(cal.get("events"), list) else [])[:500]:
            title_ = text_in(e.get("summary"), 120, "An event") or "(no title)"
            start, end = when_in(e.get("start"), title_), when_in(e.get("end") or e.get("start"), title_)
            events.append({k: v for k, v in {"summary": title_, "start": start, "end": end, "all_day": len(start) == 10,
                           "location": text_in(e.get("location"), 120, title_)}.items() if v != ""})
        out.append({"id": cid, "name": name, "events": sorted(events, key=lambda e: e["start"])})
    return out


@app.post("/api/calendar/ha")
def api_calendar_ha():
    if not is_ha():   # nothing else may change the kitchen's copy
        return reply(False, "Only Home Assistant can send the calendar.", 403)
    try:
        cals = calendars_in(request.get_json(silent=True))
    except Bad as e:
        return reply(False, str(e), 400)
    with data_lock:
        save("calendar.json", {"at": int(time.time()), "calendars": cals})
    return reply(True, f"Got {sum(len(c['events']) for c in cals)} events from {len(cals)} calendars.")


def household_dates(today=None, days=62):
    """Birthdays and a baby's due date from Settings, as an extra calendar, so nobody types them into HA too."""
    today, events = today or date.today(), []
    for k in kids_and_birthdays():
        try:
            if k.get("born"):
                born = date.fromisoformat(k["born"])
                for year in (today.year, today.year + 1):
                    try:
                        d = born.replace(year=year)
                    except ValueError:   # born on 29 February: 28 February in other years
                        d = date(year, 2, 28)
                    if today <= d < today + timedelta(days=days):
                        age = year - born.year
                        events.append({"summary": f"{k['name']} turns {age}" if k.get("name") else f"Turning {age}",
                                       "start": d.isoformat(), "end": (d + timedelta(days=1)).isoformat(), "all_day": True})
            elif k.get("due") and today <= date.fromisoformat(k["due"]) < today + timedelta(days=days):
                d = date.fromisoformat(k["due"])
                events.append({"summary": f"{k['name']} due" if k.get("name") else "Baby due",
                               "start": d.isoformat(), "end": (d + timedelta(days=1)).isoformat(), "all_day": True})
        except ValueError:
            continue   # a date Settings would have refused; skip it rather than break the calendar
    return {"id": "kitchen.birthdays", "name": "Birthdays", "events": events} if events else None


def all_calendars(today=None):
    """HA's calendars as last sent, plus the birthdays from Settings."""
    extra = household_dates(today)
    return load("calendar.json", {}).get("calendars", []) + ([extra] if extra else [])


def on_day(e, d):
    """Whether event e is on date d (local time). All-day events end the day before their "end", as HA sends them."""
    if e["all_day"]:
        start, end = date.fromisoformat(e["start"]), date.fromisoformat(e["end"])
        return start <= d < max(end, start + timedelta(days=1))
    start, end = datetime.fromisoformat(e["start"]).astimezone(), datetime.fromisoformat(e["end"]).astimezone()
    day_start = datetime.combine(d, datetime.min.time()).astimezone()
    return start < day_start + timedelta(days=1) and (end > day_start or start >= day_start)


def calendar_soon(today=None):
    """Today's and tomorrow's events from every calendar, for the line under the clock."""
    today, out = today or date.today(), []
    for cal in all_calendars(today):
        for e in cal["events"]:
            for n, when in enumerate(("today", "tomorrow")):
                if on_day(e, today + timedelta(days=n)):
                    out.append({"when": when, "cal": cal["id"], "who": cal["name"], **e})
    return sorted(out, key=lambda e: (e["when"] != "today", not e["all_day"], e["start"]))


# Phone reminders: the kitchen has every event, so it decides when one is due and HA sends it (webhook kitchen-notify
# in ha/kitchen.yaml) to the phone of the person the calendar is named after; Birthdays go to everyone.
REMIND_EVENING = 19      # 7pm the evening before an event...
REMIND_BEFORE = 60       # ...and this many minutes before one that has a time


def due_reminders(now):
    """[(key, people, title, message)] for reminders whose time has come and that haven't gone stale."""
    out = []
    for cal in all_calendars(now.date()):
        people = [] if cal["id"] == "kitchen.birthdays" else [cal["name"]]   # [] means everyone
        for e in cal["events"]:
            start = (datetime.combine(date.fromisoformat(e["start"]), datetime.min.time()).astimezone() if e["all_day"]
                     else datetime.fromisoformat(e["start"]).astimezone())
            at = "" if e["all_day"] else start.strftime("%I:%M%p").lstrip("0").lower()
            evening = datetime.combine(start.date() - timedelta(days=1), datetime.min.time()).astimezone() + timedelta(hours=REMIND_EVENING)
            key = f"{cal['id']}|{e['start']}|{e['summary']}"
            if evening <= now < min(start, evening + timedelta(hours=3)):   # not hours late: a reminder at 2am helps nobody
                out.append((key + "|evening", people, "Tomorrow", f"{e['summary']}" + (f" at {at}" if at else "")))
            if not e["all_day"] and start - timedelta(minutes=REMIND_BEFORE) <= now < start:
                out.append((key + "|soon", people, f"At {at}", e["summary"]))
    return out


def send_reminders(now=None):
    """Called every 30 seconds: each reminder goes once (reminders.json remembers), and only with Home Assistant."""
    if not HA_URL:
        return
    now = now or datetime.now().astimezone()
    with data_lock:
        sent = {k: v for k, v in load("reminders.json", {}).items() if v > (now - timedelta(days=2)).isoformat()}
        new = [r for r in due_reminders(now) if r[0] not in sent]
        for key, *_ in new:
            sent[key] = now.isoformat()
        save("reminders.json", sent)
    for key, people, title_, message in new:
        try:
            urllib.request.urlopen(urllib.request.Request(f"{HA_URL}/api/webhook/kitchen-notify",
                json.dumps({"people": people, "title": title_, "message": message}).encode(),
                {"Content-Type": "application/json"}), timeout=5).close()
        except OSError:
            pass   # HA is down: this reminder is missed rather than sent late


@app.get("/api/calendar")
def api_calendar():
    """The last copy HA sent (kept, so the screen still shows it while HA restarts). ?fresh=1 also asks HA for a new one."""
    if request.args.get("fresh"):
        poke_ha("kitchen-calendar")
    return jsonify({"at": None, **load("calendar.json", {}), "calendars": all_calendars(), "ha": bool(HA_URL)})


@app.post("/api/list/ha")
@masters_only
def api_list_ha():
    items = (request.get_json(silent=True) or {}).get("items")
    if not isinstance(items, list) or not all(isinstance(i, dict) for i in items):
        return reply(False, "Send HA's to-do items.", 400)
    return jsonify(ok=True, todo=sync_with_ha(items))


# ---------- the household: who lives here, their pets and kids ----------

def household():
    """household.json: {"people": [{"name", "device", "born", "place": {"lat", "lon"}}],
    "pets": [{"name", "pic", "jobs": [{"id", "name", "hour", "verb"}]}], "kids": [{"name", "due" or "born"}],
    "home": {"name", "lat", "lon", "holidays": country-state like "AU-VIC"},
    "news": {"name", "feed": RSS address, "live": a YouTube channel's /live page, "channel": its id},
    "bins": {"night": weekday with Sunday 0, "from_hour", "names": [bins taking turns by week], "start": a night names[0] went out},
    "ptv": {"stop": PTV stop number, "route": PTV mode: 0 train, 1 tram, 2 bus, 3 V/Line, 4 night bus},
    "sticker_notes": [{"id", "text"}]: notes an NFC sticker or tag puts on the screen, e.g. tapped when the dishwasher goes on}.
    No file, or a part left out, is an empty household: nothing about any one home is written in this code."""
    return load("household.json", {})


def pet_jobs():
    """Job id -> (name, hour it's due, what doing it is called), for every pet. Each can be done once a day."""
    return {j["id"]: (j["name"], j["hour"], j["verb"]) for p in household().get("pets", []) for j in p.get("jobs", [])}


def people():
    """[(name, part of their device's name), ...]."""
    return [(p["name"], p["device"]) for p in household().get("people", []) if p.get("device")]


def destinations():
    """[(name, lat, lon), ...] for the drive times: each person's place."""
    return [(p["name"], p["place"]["lat"], p["place"]["lon"]) for p in household().get("people", []) if p.get("place")]


def kids_and_birthdays():
    """The kids, then each person with a birthday as {"name", "born"}: the screen's birthday tile and the calendar."""
    h = household()
    return h.get("kids", []) + [{"name": p["name"], "born": p["born"]} for p in h.get("people", []) if p.get("born")]


def sticker_notes():
    """Sticker id -> the note it puts on the screen."""
    return {n["id"]: n["text"] for n in household().get("sticker_notes", [])}


def home_place():
    """{"lat", "lon", "holidays"}: None, None and "" until the Settings page sets the home."""
    h = household().get("home") or {}
    return {"lat": h.get("lat"), "lon": h.get("lon"), "holidays": h.get("holidays") or ""}


# ---------- the Settings page: the household, as typed on a phone ----------

AU_STATES = {"Victoria": "VIC", "New South Wales": "NSW", "Queensland": "QLD", "South Australia": "SA",
             "Western Australia": "WA", "Tasmania": "TAS", "Australian Capital Territory": "ACT", "Northern Territory": "NT"}
NEWS_PRESETS = [   # checked 2026-11-16; "other" on the page takes any RSS address
    {"name": "ABC News", "feed": "https://www.abc.net.au/news/feed/10719986/rss.xml",
     "live": "https://www.youtube.com/@abcnewsaustralia/live", "channel": "UCVgO39Bk5sMo66-6o6Spn6Q"},
    {"name": "SBS News", "feed": "https://www.sbs.com.au/news/topic/latest/feed"},
    {"name": "Guardian Australia", "feed": "https://www.theguardian.com/australia-news/rss"},
]


class Bad(ValueError):
    """A setting that can't be saved; the message goes to the phone."""


def text_in(value, longest, what, needed=False):
    s = clean(value or "")[:longest]
    if needed and not s:
        raise Bad(f"{what} needs a name.")
    return s


def number_in(value, low, high, what):
    try:
        n = float(value)
    except (TypeError, ValueError):
        raise Bad(f"{what} isn't a number.")
    if not low <= n <= high:
        raise Bad(f"{what} must be from {low} to {high}.")
    return n


def date_in(value, what):
    try:
        return date.fromisoformat(str(value)).isoformat()
    except ValueError:
        raise Bad(f"{what} isn't a date.")


def place_in(p, what):
    """{"name", "lat", "lon"} from the place search, or None when left empty."""
    if not p or p.get("lat") in (None, ""):
        return None
    return {"name": text_in(p.get("name"), 80, what), "lat": number_in(p["lat"], -90, 90, what + " latitude"),
            "lon": number_in(p["lon"], -180, 180, what + " longitude")}


def web_address(value, what):
    """An http(s) address on the internet, or "". Never one at home: the Pi fetches it."""
    url = str(value or "").strip()[:300]
    if url and (urllib.parse.urlparse(url).scheme not in ("http", "https") or private_link(url)):
        raise Bad(f"{what} must be a web address starting with https://.")
    return url


def household_in(d):
    """What the Settings page sent, checked and tidied, ready for household.json. Raises Bad."""
    d = d if isinstance(d, dict) else {}
    lists = {k: d.get(k) if isinstance(d.get(k), list) else [] for k in ("people", "pets", "kids")}
    out = {"people": [], "pets": [], "kids": []}
    for p in lists["people"][:10]:
        name = text_in(p.get("name"), 40, "Each person", needed=True)
        person = {"name": name, "device": text_in(p.get("device"), 40, name),
                  "born": p.get("born") and date_in(p["born"], f"{name}'s birthday")}
        place = place_in(p.get("place"), f"{name}'s drive")
        out["people"].append({k: v for k, v in {**person, "place": place}.items() if v})
    used = set()
    for pet in lists["pets"][:6]:
        name = text_in(pet.get("name"), 40, "Each pet", needed=True)
        jobs = []
        for j in (pet.get("jobs") if isinstance(pet.get("jobs"), list) else [])[:8]:
            job = text_in(j.get("name"), 40, f"Each of {name}'s jobs", needed=True)
            jid = str(j.get("id") or "")   # kept, so its record, NFC stickers and HA tags keep working
            if not re.fullmatch(r"[a-z0-9-]{1,30}", jid) or jid in used:
                base = re.sub(r"[^a-z0-9]+", "-", f"{name} {job}".lower()).strip("-")[:26] or "job"
                jid = next(f"{base}-{n}" if n else base for n in range(100) if (f"{base}-{n}" if n else base) not in used)
            used.add(jid)
            jobs.append({"id": jid, "name": job, "hour": int(number_in(j.get("hour"), 0, 23, f"{job}'s hour")),
                         "verb": text_in(j.get("verb"), 20, job).lower() or "done"})
        out["pets"].append({"name": name, "pic": text_in(pet.get("pic"), 8, name), "jobs": jobs})
    for k in lists["kids"][:8]:
        name = text_in(k.get("name"), 40, "Each kid")
        when = "due" if k.get("due") else "born"
        out["kids"].append({"name": name, when: date_in(k.get(when), f"{name or 'The baby'}'s {'due date' if when == 'due' else 'birthday'}")})
    out["sticker_notes"] = []
    for n in (d.get("sticker_notes") if isinstance(d.get("sticker_notes"), list) else [])[:10]:
        text = text_in(n.get("text"), 140, "Each note sticker", needed=True)
        nid = str(n.get("id") or "")   # kept, so a sticker already written keeps working
        if not re.fullmatch(r"[a-z0-9-]{1,30}", nid) or nid in used:
            base = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:26] or "note"
            nid = next(f"{base}-{n}" if n else base for n in range(100) if (f"{base}-{n}" if n else base) not in used)
        used.add(nid)
        out["sticker_notes"].append({"id": nid, "text": text})
    ptv = d.get("ptv") if isinstance(d.get("ptv"), dict) else {}
    if ptv.get("stop") not in (None, ""):
        out["ptv"] = {"stop": int(number_in(ptv["stop"], 1, 999999, "The PTV stop number")),
                      "route": int(number_in(ptv.get("route", 0), 0, 4, "The PTV mode"))}
    home = place_in(d.get("home"), "Home")
    if home:
        region = str((d.get("home") or {}).get("holidays") or "").upper().strip()
        if region and not re.fullmatch(r"[A-Z]{2}(-[A-Z0-9]{1,3})?", region):
            raise Bad("Public holidays need a code like AU-VIC.")
        out["home"] = {**home, "holidays": region}
    news = d.get("news") if isinstance(d.get("news"), dict) else {}
    if news.get("feed") or news.get("live"):
        channel = str(news.get("channel") or "").strip()
        if channel and not re.fullmatch(r"UC[\w-]{22}", channel):
            raise Bad("The YouTube channel id starts with UC and is 24 letters long.")
        live = web_address(news.get("live"), "The live news page")
        if live and urllib.parse.urlparse(live).hostname not in ("www.youtube.com", "youtube.com"):
            raise Bad("The live news page must be on youtube.com.")
        out["news"] = {k: v for k, v in {"name": text_in(news.get("name"), 40, "News") or "News",
                       "feed": web_address(news.get("feed"), "The news feed"), "live": live, "channel": channel}.items() if v}
    bins = d.get("bins") if isinstance(d.get("bins"), dict) else {}
    names = [text_in(n, 20, "A bin") for n in (bins.get("names") or [])[:4] if text_in(n, 20, "A bin")]
    if names:
        out["bins"] = {"night": int(number_in(bins.get("night"), 0, 6, "Bin night")),
                       "from_hour": int(number_in(bins.get("from_hour", 15), 0, 23, "The bin tile's hour")), "names": names}
        if len(names) > 1:
            out["bins"]["start"] = date_in(bins.get("start"), f"The night the {names[0]} bin went out")
    return out


@app.get("/settings")
@masters_only
def settings_page():
    return render_template("settings.html", house=household(), presets=NEWS_PRESETS)


@app.post("/api/household")
@masters_only
def api_household():
    try:
        house = household_in(request.get_json(silent=True))
    except Bad as e:
        return reply(False, str(e), 400)
    with data_lock:
        save("household.json", house)
    for name in ("weather", "news", "live", "holidays", "traffic", "ptv"):   # the screen catches up within 30 seconds
        _info_cache.pop(name, None)
    return reply(True, "Settings saved.")


@app.get("/api/places")
@masters_only
def api_places():
    """Places matching a suburb or town name, from Open-Meteo's free place search, for the Settings page."""
    q, country = clean(request.args.get("q", ""))[:60], re.sub(r"[^A-Z]", "", request.args.get("country", "AU").upper())[:2]
    if len(q) < 2:
        return jsonify(places=[])
    try:
        found = get_json("https://geocoding-api.open-meteo.com/v1/search?" + urllib.parse.urlencode(
            {"name": q, "count": 8, "language": "en", "format": "json", **({"countryCode": country} if country else {})}))
    except Exception:
        return jsonify(places=[], message="Couldn't search for places. Check the internet and try again.")
    return jsonify(places=[{"name": ", ".join(filter(None, [r["name"], r.get("admin1")])), "lat": r["latitude"],
                            "lon": r["longitude"], "holidays": r.get("country_code", "")
                            + (f"-{AU_STATES[r['admin1']]}" if r.get("country_code") == "AU" and r.get("admin1") in AU_STATES else "")}
                           for r in found.get("results", [])])


# ---------- pet jobs (feeding, litter). The addresses and cats.json say "cats" from when the jobs were only ours. ----------


def clock(ts):
    t = time.localtime(ts)
    return f"{t.tm_hour % 12 or 12}:{t.tm_min:02d}{'am' if t.tm_hour < 12 else 'pm'}"


def cat_log_today():
    """{"fed": {job id: unix time}, "by": {job id: who}} for today; yesterday's record counts as nothing."""
    log = load("cats.json", {})  # "fed" is the file's original key, kept so an existing record still loads
    return log if log.get("date") == time.strftime("%Y-%m-%d") else {"fed": {}, "by": {}}


def done_at(log, job):
    who = log.get("by", {}).get(job)
    return clock(log["fed"][job]) + (f" by {who}" if who else "")


def who_pressed():
    """The person (people()) whose device sent this request, else the device's network name, else its kind."""
    ip = request.remote_addr or ""
    if ip.startswith("127."):
        return "kitchen screen"
    try:
        host = socket.gethostbyaddr(ip)[0].split(".")[0]   # router or Tailscale name, e.g. Sams-Pixel-8
    except OSError:
        host = ""                                           # iPhones usually have none
    ua = request.headers.get("User-Agent", "")
    kind = next((k for k in ("iPhone", "iPad", "Android", "Mac", "Windows") if k in ua), "")
    return next((name for name, part in people() if part.lower() in f"{host} {kind}".lower()), host or kind or ip)


def cat_status():
    """Each job, with "since": days since it was last done (None if never recorded)."""
    log, last = cat_log_today(), load("cats.json", {}).get("last", {})
    return [{"id": k, "name": name, "due_hour": hour, "verb": verb, "done": done_at(log, k) if k in log["fed"] else None,
             "since": (date.today() - date.fromisoformat(last[k])).days if k in last else None}
            for k, (name, hour, verb) in pet_jobs().items()]


def pet_status():
    """Each pet with its jobs as cat_status() gives them, for the pages: [{"name", "pic", "jobs": [...]}, ...]."""
    jobs = {j["id"]: j for j in cat_status()}
    return [{"name": p.get("name", ""), "pic": p.get("pic", ""), "jobs": [jobs[j["id"]] for j in p.get("jobs", [])]}
            for p in household().get("pets", [])]


@app.post("/api/cats/<job>/done")
def api_cat_done(job):
    jobs = pet_jobs()
    if job not in jobs:
        return reply(False, "Unknown job.", 404, "cats")
    name, _, verb = jobs[job]
    # Home Assistant (ha/kitchen.yaml) says which person scanned its NFC tag; trusted only from HA
    who = is_ha() and (request.get_json(silent=True) or {}).get("by") or who_pressed()   # before the lock: name lookup can take seconds
    with data_lock:
        log = cat_log_today()
        if job in log["fed"]:
            warn = " Don't feed again." if verb == "fed" else ""
            return reply(False, f"{name} was already {verb} at {done_at(log, job)}.{warn}", 409, "cats")
        log["fed"][job] = int(time.time())
        log.setdefault("by", {})[job] = who
        today = time.strftime("%Y-%m-%d")
        last = {**load("cats.json", {}).get("last", {}), job: today}   # kept across days, unlike "fed"
        save("cats.json", {"date": today, "fed": log["fed"], "by": log["by"], "last": last})
    return reply(True, f"{name} marked as {verb}.", anchor="cats")


TAP_PAGE = """<!doctype html><meta charset=utf8><meta name=viewport content="width=device-width,initial-scale=1">
<title>{name}</title><body style="margin:0;display:grid;place-items:center;min-height:100vh;text-align:center;
font:600 28px system-ui;background:#555;color:#fff"><div id=m style="padding:24px">{name}…</div>
<script>fetch('{url}',{{method:'POST',headers:{{'Content-Type':'application/json','Accept':'application/json'}},body:{body}}})
.then(r=>r.json()).then(j=>{{m.textContent=j.message;document.body.style.background=j.ok?'#2b8a3e':'#c92a2a'}})
.catch(()=>{{m.textContent='Could not reach the kitchen. Try again.'}})</script></body>"""


def js_text(value):
    """value as JSON, inside a JavaScript string that is safe in a <script>: names on stickers are typed in Settings."""
    return json.dumps(json.dumps(value)).replace("<", "\\u003c")


@app.get("/tap/<job>")
def tap_job(job):
    """For an NFC sticker: tapping opens this, and the page marks the pet job done or adds the note from the phone,
    so it's logged as its owner. The page posts with JavaScript so a link preview or prefetch of the URL does nothing."""
    jobs = pet_jobs()
    if job in jobs:
        return TAP_PAGE.format(name=html.escape(jobs[job][0]), url=f"/api/cats/{job}/done", body=js_text({}))
    notes = sticker_notes()
    if job in notes:
        return TAP_PAGE.format(name=html.escape(notes[job]), url="/api/notes", body=js_text({"text": notes[job]}))
    return "Unknown sticker.", 404


@app.post("/api/tag")
def api_tag():
    """A Home Assistant tag scan (ha/kitchen.yaml): {"tag": "job-<id>" (or the older "cat-<id>") or "note-<id>", "by": who}.
    The kitchen looks the tag up, so HA needs no list of jobs or notes."""
    kind, _, tid = str(field("tag") or "").partition("-")
    if kind in ("job", "cat") and tid in pet_jobs():
        return api_cat_done(tid)
    if kind == "note" and tid in sticker_notes():
        return add_note(sticker_notes()[tid])
    return reply(False, "This tag isn't set up in the kitchen's Settings.", 404)


# ---------- notes (due by the end of the day they're added, overdue after; on the home screen until done) ----------

@app.post("/api/notes")
def api_note_add():
    return add_note(field("text") or "")


def add_note(text):
    text = title(clean(text)[:140])
    if not text:
        return reply(False, "Write a note first.", 400, "note")
    # Home Assistant says who scanned the tag
    who = is_ha() and field("by") or who_pressed()   # before the lock: its name lookup can take seconds
    with data_lock:
        notes = load("notes.json", [])
        if any(n["text"] == text for n in notes):   # e.g. the dishwasher sticker tapped twice
            return reply(False, f"{text} is already on the kitchen screen.", 409, "note")
        notes.append({"id": int(time.time() * 1000), "text": text, "by": who, "at": clock(time.time()),
                      "date": time.strftime("%Y-%m-%d")})
        save("notes.json", notes)
    return reply(True, "Note added to the kitchen screen.", anchor="note")


@app.post("/api/notes/<int:nid>/done")
def api_note_done(nid):
    with data_lock:
        save("notes.json", [n for n in load("notes.json", []) if n["id"] != nid])
    return reply(True, "Note cleared.", anchor="note")


# ---------- Spanish for free text the pages can't know ahead (notes, news, recipes) ----------

DEEPL_API_KEY = os.environ.get("DEEPL_API_KEY", "")
TRANSLATIONS_KEPT = 3000
_translated = load("translations.json", {})   # kept on disk, so each recipe goes to DeepL once, not after every restart


def deepl_translate(texts, html=False):
    """English to Spanish with DeepL, in one request. Free keys end in ":fx" and use DeepL's free server.
    With html, the texts are HTML: tags are kept, and DeepL leaves anything marked translate="no" alone."""
    host = "api-free.deepl.com" if DEEPL_API_KEY.endswith(":fx") else "api.deepl.com"
    req = urllib.request.Request(f"https://{host}/v2/translate",
                                 data=json.dumps({"text": texts, "source_lang": "EN", "target_lang": "ES",
                                                  **({"tag_handling": "html"} if html else {})}).encode(),
                                 headers={"Authorization": "DeepL-Auth-Key " + DEEPL_API_KEY,
                                          "Content-Type": "application/json", "User-Agent": UA})
    with urllib.request.urlopen(req, timeout=10) as r:
        return [t["text"] for t in json.loads(r.read())["translations"]]


@app.post("/api/translate")
def api_translate():
    """{"texts": [English, ...]} to {"texts": [Spanish, ...]}, with null for text that can't be translated right now.
    "html": true says the texts are HTML (the How to page sends a paragraph at a time, bold and all)."""
    body = request.get_json(silent=True) or {}
    texts = [str(t)[:500] for t in (body.get("texts") or [])][:20]
    new = [t for t in dict.fromkeys(texts) if t not in _translated]
    if new and DEEPL_API_KEY:
        try:
            got = dict(zip(new, deepl_translate(new, html=bool(body.get("html")))))
        except Exception:   # offline or out of quota: the page shows the English and asks again next time
            got = {}
        if got:
            with data_lock:
                _translated.update(got)
                for old in list(_translated)[:-TRANSLATIONS_KEPT]:   # the oldest go first, mostly past headlines
                    del _translated[old]
                save("translations.json", _translated)
    for t in texts:   # move what's still in use to the newest end, so an often-cooked recipe is never dropped
        if t in _translated:
            _translated[t] = _translated.pop(t)
    return jsonify(texts=[_translated.get(t) for t in texts])


# ---------- weather and drive time ----------

TOMTOM_API_KEY = os.environ.get("TOMTOM_API_KEY", "")
# PTV timetable API (Victorian trains, trams, buses): a dev ID and key from PTV's request form, in kitchen-display.conf
PTV_DEV_ID = os.environ.get("PTV_DEV_ID", "")
PTV_KEY = os.environ.get("PTV_KEY", "")
# shortcut: common WMO codes only, unknown codes show no sky label, add codes when seen
WEATHER_SKY = {0: "clear", 1: "mostly clear", 2: "partly cloudy", 3: "overcast", 45: "fog", 48: "fog",
               51: "drizzle", 53: "drizzle", 55: "drizzle", 61: "rain", 63: "rain", 65: "heavy rain",
               80: "showers", 81: "showers", 82: "heavy showers", 95: "storms", 96: "storms", 99: "storms"}
_info_cache = {}


def get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.loads(r.read())


def fetch_weather():
    here = home_place()
    if here["lat"] is None or here["lon"] is None:
        return None   # no home set yet: no weather tile
    d = get_json("https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode(
        {"latitude": here["lat"], "longitude": here["lon"], "current": "temperature_2m,weather_code,is_day",
         "hourly": "temperature_2m,weather_code,precipitation_probability,is_day",
         "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max,weather_code",
         "timezone": "auto", "forecast_days": 2}))
    return parse_weather(d)


def parse_weather(d):
    """Now, today, the next 12 hours and tomorrow, from an Open-Meteo forecast."""
    cur, day, hr = d["current"], d["daily"], d["hourly"]
    days = hr.get("is_day") or [1] * len(hr["time"])
    hours = [{"time": t[11:16], "temp": round(temp), "sky": WEATHER_SKY.get(code, ""), "rain": rain,
              **({"night": True} if not light else {})}   # the screen draws a moon instead of a sun
             for t, temp, code, rain, light in zip(hr["time"], hr["temperature_2m"], hr["weather_code"],
                                                   hr["precipitation_probability"], days)
             if t[:13] >= cur["time"][:13]][:12]   # from this hour on; times are local ISO, so text order is time order
    return {"temp": round(cur["temperature_2m"]), "sky": WEATHER_SKY.get(cur["weather_code"], ""),
            "night": cur.get("is_day") == 0,
            "high": round(day["temperature_2m_max"][0]), "low": round(day["temperature_2m_min"][0]),
            "rain": day["precipitation_probability_max"][0], "hours": hours,
            "tomorrow": {"sky": WEATHER_SKY.get(day["weather_code"][1], ""), "high": round(day["temperature_2m_max"][1]),
                         "low": round(day["temperature_2m_min"][1]), "rain": day["precipitation_probability_max"][1]}}


def route_alert(sections):
    """The most serious traffic problem on a route as a short label, or None for nothing serious."""
    traffic = [s for s in sections if s.get("sectionType") == "TRAFFIC"]
    if any(s.get("simpleCategory") == "ROAD_CLOSURE" for s in traffic):
        return "road closed"
    # TPEG2-TEC cause code 2 is "accident"
    if any(c.get("mainCauseCode") == 2 for s in traffic for c in (s.get("tec") or {}).get("causes", [])):
        return "accident"
    if any(s.get("magnitudeOfDelay") == 3 for s in traffic):  # 3 = major
        return "major delay"
    return None


INCIDENT_KINDS = {"JAM": "Slow traffic", "ROAD_WORK": "Roadworks", "ROAD_CLOSURE": "Road closed"}


def route_incidents(sections):
    """Each traffic problem on a route: what it is and the minutes it adds. TomTom's route gives no place names."""
    out = []
    for s in sections:
        if s.get("sectionType") != "TRAFFIC":
            continue
        crash = any(c.get("mainCauseCode") == 2 for c in (s.get("tec") or {}).get("causes", []))  # TPEG2-TEC 2 = accident
        out.append({"kind": "Accident" if crash else INCIDENT_KINDS.get(s.get("simpleCategory"), "Incident"),
                    "delay": round(s.get("delayInSeconds", 0) / 60), "major": s.get("magnitudeOfDelay") == 3})
    return out


def ptv_url(path):
    """PTV wants every request signed: HMAC-SHA1 of the path and devid, with the key, as upper-case hex."""
    req = f"{path}{'&' if '?' in path else '?'}devid={PTV_DEV_ID}"
    sig = hmac.new(PTV_KEY.encode(), req.encode(), hashlib.sha1).hexdigest().upper()
    return f"https://timetableapi.ptv.vic.gov.au{req}&signature={sig}"


def fetch_ptv():
    stop = household().get("ptv")
    if not stop or not PTV_DEV_ID or not PTV_KEY:
        return None   # no stop set, or no PTV dev ID and key on the Pi: no tile
    return parse_ptv(get_json(ptv_url(f"/v3/departures/route_type/{stop['route']}/stop/{stop['stop']}?max_results=3")), time.time())


def parse_ptv(d, now):
    """{"stop", "next": the next three departures [{"route", "to", "minutes", "platform"}], soonest first}."""
    routes, dirs, stops = d.get("routes") or {}, d.get("directions") or {}, d.get("stops") or {}
    out = []
    for dep in d.get("departures") or []:
        at = dep.get("estimated_departure_utc") or dep.get("scheduled_departure_utc")
        if not at:
            continue
        minutes = int((datetime.fromisoformat(at.replace("Z", "+00:00")).timestamp() - now) // 60)
        if minutes < 0:
            continue   # already gone
        out.append({"route": routes.get(str(dep.get("route_id")), {}).get("route_name", ""),
                    "to": dirs.get(str(dep.get("direction_id")), {}).get("direction_name", ""),
                    "minutes": minutes, "platform": str(dep.get("platform_number") or "")})
    name = next((s["stop_name"] for s in stops.values() if s.get("stop_name")), "")
    return {"stop": name, "next": sorted(out, key=lambda x: x["minutes"])[:3]}


def commute_time(holidays, t=None):
    """Weekday mornings 5-9am, not public holidays: the only time drive times show (and TomTom is asked)."""
    t = t or time.localtime()
    return t.tm_wday < 5 and 5 <= t.tm_hour < 9 and time.strftime("%Y-%m-%d", t) not in holidays


def fetch_traffic():
    out, here = [], home_place()
    for name, lat, lon in destinations():
        url = (f"https://api.tomtom.com/routing/1/calculateRoute/{here['lat']},{here['lon']}:{lat},{lon}/json?"
               + urllib.parse.urlencode({"traffic": "true", "sectionType": "traffic", "computeTravelTimeFor": "all",
                                         "avoid": "tollRoads", "key": TOMTOM_API_KEY}))
        route = get_json(url)["routes"][0]
        s = route["summary"]
        out.append({"name": name, "minutes": round(s["travelTimeInSeconds"] / 60),
                    "delay": round(s["trafficDelayInSeconds"] / 60), "alert": route_alert(route.get("sections", [])),
                    "incidents": route_incidents(route.get("sections", [])),
                    # the road TomTom timed, for the map on the drive's pop-up
                    "path": [[p["latitude"], p["longitude"]] for leg in route.get("legs", []) for p in leg.get("points", [])],
                    # the usual time for this hour and weekday, from TomTom's traffic history
                    "usual": round(s.get("historicTrafficTravelTimeInSeconds", s["travelTimeInSeconds"]) / 60)})
    return out


@app.post("/api/drives/ha")
def api_drives_ha():
    """Waze's drive minutes from HA's Waze Travel Time sensors, every 5 minutes (ha/kitchen.yaml)."""
    if not is_ha():
        return reply(False, "Only Home Assistant can send drive times.", 403)
    drives = []
    for d in (request.get_json(silent=True) or {}).get("drives") or []:
        try:
            drives.append({"name": text_in(d.get("name"), 80, "Drive").lower(), "minutes": round(float(d["minutes"])),
                           "via": text_in(d.get("via"), 80, "Road")})
        except (TypeError, ValueError, KeyError, AttributeError):
            continue   # a sensor that's "unavailable" while Waze is down: TomTom's minutes show instead
    _info_cache["waze"] = (time.time(), drives)
    return reply(True, f"Got {len(drives)} drive times.")


def with_waze(trips):
    """TomTom's trips with Waze's minutes and road, matched by the person's name in the sensor's name ("Sam drive").
    Waze from over 15 minutes ago is ignored. The map, usual time and hold-ups stay TomTom's."""
    at, waze = _info_cache.get("waze", (0, []))
    if time.time() - at > 900:
        return trips
    out = []
    for t in trips:
        w = next((w for w in waze if t["name"].lower() in w["name"]), None)
        out.append({**t, "minutes": w["minutes"], "via": w["via"], "waze": True} if w else t)
    return out


def newsroom():
    """The household's news: {"name", "feed", "live", "channel"}, any of them missing. None set means no news on the screen."""
    return household().get("news") or {}


def live_video_id(page_html):
    """The video id in a YouTube page's canonical watch link, or None."""
    m = re.search(r'<link rel="canonical" href="https://www\.youtube\.com/watch\?v=([\w-]{11})"', page_html)
    return m.group(1) if m else None


def fetch_live():
    live = newsroom().get("live")   # a channel's /live page redirects (by canonical link) to today's live stream
    if not live:
        return None
    req = urllib.request.Request(live, headers={"User-Agent": UA, "Accept-Language": "en"})
    with urllib.request.urlopen(req, timeout=10) as r:
        return live_video_id(r.read().decode("utf-8", "replace"))


@app.get("/api/live")
def api_live():
    return jsonify(id=cached("live", 1800, fetch_live))


def parse_news(xml_text):
    """RSS 2.0 -> [{"title", "link"}], top 10, skipping items without both."""
    items = []
    for item in ET.fromstring(xml_text).iter("item"):
        title, link = clean(item.findtext("title") or ""), (item.findtext("link") or "").strip()
        if title and link.startswith("http"):
            items.append({"title": title, "link": link})
    return items[:10]


def fetch_news():
    if not newsroom().get("feed"):
        return []
    req = urllib.request.Request(newsroom()["feed"], headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=10) as r:
        return parse_news(r.read())


HOLIDAY_THEMES = [("Christmas", "christmas"), ("Boxing", "christmas"), ("New Year", "newyear"), ("Good Friday", "easter"),
                  ("Easter", "easter"), ("Anzac", "anzac"), ("Melbourne Cup", "cup"), ("Grand Final", "footy"),
                  ("Australia Day", "australia"), ("King", "king")]
EVENTS = {"02-14": ("Valentine's Day", "valentine"), "10-31": ("Halloween", "halloween"),
          "12-24": ("Christmas Eve", "christmas"), "12-31": ("New Year's Eve", "newyear")}
SHOP_HOURS = {"Good Friday": "Most shops closed", "Christmas Day": "Most shops closed", "Anzac Day": "Shops closed until 1pm"}


def fetch_holidays():
    """{"YYYY-MM-DD": name} for this year and next in the home's country and state, from date.nager.at."""
    region, year = home_place()["holidays"], date.today().year
    if not region:
        return {}   # no home set yet: no public holidays, only the days in EVENTS
    return {h["date"]: h["localName"] for y in (year, year + 1)
            for h in get_json(f"https://date.nager.at/api/v3/PublicHolidays/{y}/{region[:2]}")
            if h["global"] or region in (h["counties"] or [])}


def event_on(d):
    """A day worth a tile that isn't a public holiday: EVENTS, plus Mother's Day (2nd Sunday of May)
    and Father's Day (1st Sunday of September), as in Australia."""
    if d.weekday() == 6 and (d.month, (d.day - 1) // 7) in ((5, 1), (9, 0)):
        return ("Mother's Day", "mum") if d.month == 5 else ("Father's Day", "dad")
    return EVENTS.get(d.strftime("%m-%d"))


def holiday_info(holidays, today):
    """Today's holiday and its theme, and a heads-up on the last day before a run of days off that ends in one."""
    off = lambda d: d.weekday() >= 5 or d.isoformat() in holidays
    name = holidays.get(today.isoformat())
    ahead = None
    if not name:
        for n in range(1, 5):
            day = today + timedelta(days=n)
            if day.isoformat() in holidays:
                start, end = day, day
                while off(start - timedelta(days=1)):
                    start -= timedelta(days=1)
                while off(end + timedelta(days=1)):
                    end += timedelta(days=1)
                hname = holidays[day.isoformat()]
                ahead = {"day": "Tomorrow" if n == 1 else day.strftime("%A"), "name": hname,
                         "long": (end - start).days >= 2, "shops": SHOP_HOURS.get(hname, "Shops may keep holiday hours")}
                break
            if not off(day):
                break   # a workday comes first: too early for the heads-up
    theme = next((t for key, t in HOLIDAY_THEMES if name and key in name), "holiday") if name else None
    event = None if name else event_on(today)
    if event:
        name, theme = event
    return {"today": name, "theme": theme, "ahead": ahead, "public": not event and bool(name)}


def cached(name, ttl, fetch):
    """Return fetch()'s result, refreshed after ttl seconds. A failed refresh keeps the last good value and tries again next call."""
    at, value = _info_cache.get(name, (0, None))
    if time.time() - at < ttl:
        return value
    try:
        value = fetch()
    except Exception:
        return value   # not stamped, so a failed first try (e.g. Wi-Fi not up at boot) isn't kept for the whole ttl
    _info_cache[name] = (time.time(), value)
    return value


def refresh_feeds():
    """Fetch whichever internet feeds are due. Runs in the background so the dashboard never waits on the internet."""
    holidays = cached("holidays", 86400, fetch_holidays) or {}
    cached("weather", 600, fetch_weather)
    cached("news", 900, fetch_news)
    cached("ptv", 60, fetch_ptv)
    if commute_time(holidays):
        cached("traffic", 300, fetch_traffic)


def watch_feeds():
    while True:
        refresh_feeds()   # cached() swallows a feed's errors, so one failing feed doesn't stop the others
        try:
            send_reminders()
        except Exception:
            pass   # a bad event mustn't stop the weather and news
        time.sleep(30)


def feed(name):
    return _info_cache.get(name, (0, None))[1]


@app.get("/api/info")
def api_info():
    # only reads what watch_feeds() last fetched: cat and note taps redraw at once even with slow internet
    holidays = feed("holidays") or {}
    return jsonify(weather=feed("weather"), traffic=with_waze(feed("traffic") or []) if commute_time(holidays) else [],
                   news=feed("news"), ptv=feed("ptv"), pets=pet_status(), kids=kids_and_birthdays(), notes=load("notes.json", []),
                   sound=sound_state(),
                   calendar={"ha": bool(HA_URL), "soon": calendar_soon(),
                             "calendars": [c["id"] for c in all_calendars()]},
                   newsroom={"name": newsroom().get("name") or "News", "channel": newsroom().get("channel"),
                             "live": bool(newsroom().get("live") or newsroom().get("channel"))},
                   bins=household().get("bins"), setup=home_place()["lat"] is None,
                   holiday=holiday_info(holidays, preview_date()))


def preview_date():
    """Today, or ?date=YYYY-MM-DD to preview how the dashboard looks on another day."""
    try:
        return date.fromisoformat(request.args.get("date", ""))
    except ValueError:
        return date.today()


# ---------- screen pages ----------

@app.get("/home")
def home():
    return render_template("home.html", addr=send_addresses())


@app.get("/api/recipes")
def api_recipes():
    return jsonify(recipes=list_cards())


# ---------- saving recipe cards (Australian measures: au_measures.py) ----------


def text_field(value, limit):
    return clean(value)[:limit] if isinstance(value, (str, int, float)) else ""


@app.post("/api/recipes")
@masters_only
def api_recipe_add():
    """Save a recipe card built from JSON in the house style (templates/card.html). Returns the steps as the screen reads them."""
    return save_card(request.get_json(silent=True) or {})


@app.post("/api/recipe/save")
@masters_only
def api_recipe_save():
    """Save the recipe on screen (from a website) as one of our cards."""
    r = load("recipe.json", None)
    if not r:
        return reply(False, "No recipe on screen.", 404)
    # shortcut: one part, so ingredient and step group headings are dropped; fine for most single-dish recipes
    method = " ".join(s["text"] if s["text"][-1] in ".!?" else s["text"] + "." for s in r["steps"] if s.get("text"))
    serves = re.search(r"\d+", r.get("serves") or "")
    return save_card({"title": r["title"], "subtitle": f"From {r['site']}" if r.get("site") else "",
                      "serves": serves.group() if serves else "", "tips": r.get("tips") or [],
                      "parts": [{"label": "Dinner", "time": r.get("time") or "", "dish": r["title"], "method": method,
                                 "ingredients": [au_ingredient(i, not r.get("site", "").endswith(".au"))
                                                 for i in r["ingredients"] if isinstance(i, str)]}]})


def slugify(title):
    """"Bún Gà Nướng" -> "bun-ga-nuong", a card's file name."""
    return re.sub(r"[^a-z0-9]+", "-", unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode().lower()).strip("-")


def save_card(d):
    title = text_field(d.get("title"), 80)
    raw_parts, raw_tips = d.get("parts"), d.get("tips") or []
    if not title or not isinstance(raw_parts, list) or not 1 <= len(raw_parts) <= 8 or not isinstance(raw_tips, list):
        return reply(False, "A card needs a title and 1-8 parts.", 400)
    parts = []
    for p in raw_parts:
        p = p if isinstance(p, dict) else {}
        if p.get("use"):   # another of our cards (a sauce, a pickle) made as part of this one, by file name or title
            use = slugify(text_field(p["use"], 80).removesuffix(".html"))
            linked = card_path(f"{use}.html")
            if not linked:
                return reply(False, f"There's no card called {use} to use. Save that card first.", 400)
            r = parse_card(linked.read_text(errors="replace"), "") or {}
            parts.append({"use": use, "label": text_field(p.get("label"), 30) or "Sauce",
                          "time": r.get("time") or "", "dish": r.get("title") or use})
            continue
        items =[aussie(text_field(i, 200)) for i in p.get("ingredients") or [] if text_field(i, 200)][:40]
        method = aussie(text_field(p.get("method"), 4000))
        if not method:
            return reply(False, "Every part needs a method.", 400)
        parts.append({"label": text_field(p.get("label"), 30) or "Dinner", "time": text_field(p.get("time"), 30),
                      "dish": text_field(p.get("dish"), 120) or title, "method": method,
                      # "45ml soy sauce (3 tbsp)" -> the bracket becomes the muted .vol hint
                      "ingredients": [re.fullmatch(r"(.*?)\s*(\([^()]*\))?", i).groups() for i in items]})
    if not any(p.get("ingredients") for p in parts):   # one part may have none ("Assembly"), the card must have some
        return reply(False, "A card needs ingredients.", 400)
    tips = [{"label": text_field(t.get("label"), 20) or "Tip", "text": aussie(text_field(t.get("text"), 600))}
            for t in raw_tips[:5] if isinstance(t, dict) and text_field(t.get("text"), 600)]
    slug = slugify(title)
    if d.get("slug"):   # the phone's editor: keep the file name, so cards that link to this one still do after a new title
        slug = text_field(d["slug"], 80).removesuffix(".html")
        if not card_path(f"{slug}.html"):
            return reply(False, "That card isn't there any more.", 404)
    path = card_path(f"{slug}.html") if slug else None
    if not slug:
        return reply(False, "The title needs some letters or numbers.", 400)
    if path and d.get("replace") is not True:
        return reply(False, f"There's already a card called {title}. Send replace=true to overwrite it.", 409)
    guess_meat, guess_carb = card_group("", title)
    page = render_template("card.html", title=title, subtitle=text_field(d.get("subtitle"), 160),
                           serves=text_field(d.get("serves"), 3) or "2", parts=parts, tips=tips,
                           meat=text_field(d.get("meat"), 20) or guess_meat, carb=text_field(d.get("carb"), 20) or guess_carb)
    (RECIPES / f"{slug}.html").write_text(page, encoding="utf-8")
    url = CARDS_URL + f"{slug}.html"
    r = parse_card(page, url)
    if (load("recipe.json", None) or {}).get("url") == url:
        save("recipe.json", r)   # it's the recipe on the kitchen screen: an edit shows there on the next reload
    return jsonify(ok=True, message=f"Saved {title} to our recipes.", url=url,
                   steps=[{"text": s["text"], "timer_minutes": s["minutes"]} for s in r["steps"] if "text" in s])


# ---------- recipe card from a photo (cookbook page, handwritten card): Gemini reads it ----------
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
# tried in order; names get retired, so GEMINI_MODELS in the conf file can replace the list
GEMINI_MODELS = os.environ.get("GEMINI_MODELS", "gemini-4-hydrogen,gemini-3.8-flash,gemini-3.7-flash,gemini-3.5-flash").split(",")
app.config["MAX_CONTENT_LENGTH"] = 25_000_000   # the phone page shrinks photos before sending; this stops anything huge
PHOTO_TYPES = ("image/jpeg", "image/png", "image/webp")
PHOTO_PROMPT = """You turn photos of a recipe (a cookbook page or a handwritten card, often rotated or spread over several photos) into recipe cards for a kitchen screen. The cook follows the card one step at a time with messy hands, so it must be short and exact. Keep the cook's quantities and method; change only the form.

House style:
- Scale everything to serve 2 and set serves to "2".
- Ingredients: one string each, metric first (g, kg, ml, L), then an Australian household measure in brackets (tsp 5ml, tbsp 20ml, cup 250ml): "40ml soy sauce (2 tbsp)", "15g garlic, minced (3 cloves)". Convert ounces, pounds, US cups and °F. Oven temperatures in °C. Only one bracket per line, and only when it adds a household measure. Things like "Black pepper" need no amount. Keep every ingredient the recipe lists. Leave equipment out.
- Australian spelling and names: coriander, capsicum, spring onion, chilli, cornflour, beef mince, prawns, plain flour, frying pan. Say tomato sauce, not ketchup, and beef mince, not ground beef.
- method: one paragraph per part. One action per sentence, each starting with a capital letter and readable on its own (no "Then"), because each sentence becomes one step on the screen. Write times as "6-8 min", "1 hr": the screen offers a timer for them, one time per sentence. For quick jobs say "30 seconds" or "until fragrant" instead. No abbreviations with full stops inside the method. Put each warning in the step it belongs to, and give meat a doneness cue ("cooked through with no pink").
- parts: most dishes are one part labelled "Dinner". Use more parts only for things made separately (marinade, pickle, assembly), main part last. label is 1-2 words, 14 characters at most. time is like "25 min" (the total, on a one-part card). dish is what is on the plate.
- tips: one to three, each with a short label (Tip, Ahead, Swap). Only tips that help.
- meat and carb are the groups the recipe list sorts by.

Sauces and other sub-recipes:
- Only when the photos show a sauce, dressing or base's own ingredient list and method does it become its own card. Never make a card for something the photos only name ("yakitori sauce", "see page 120"). Such a card goes before the dish in "cards", with meat "Sauces" and carb "Other". The dish then has a part {"use": "<that card's title>", "label": "Sauce"} with empty ingredients, method, time and dish, placed where it is made. The screen puts the sauce's ingredients and steps there.
- If the recipe points to a sub-recipe that is not in the photos ("see page 120") and one of our existing cards listed below is that sub-recipe, use it the same way, with the existing card's title. Otherwise keep it as a plain ingredient line.
- Every other part has "use" set to "".

The dish itself is the last card. In "notes", say in one or two short sentences what you could not read and guessed, and which sub-recipes on other pages still need their own photo. Leave it empty if there is nothing to say. If the photos show no recipe, return no cards and say so in notes."""
_text = {"type": "string"}
_texts = {"type": "array", "items": _text}


def _object(**fields):
    return {"type": "object", "properties": fields, "required": list(fields), "additionalProperties": False}


PHOTO_SCHEMA = _object(notes=_text, cards={"type": "array", "items": _object(   # each card is what save_card takes
    title=_text, subtitle=_text, serves=_text,
    meat={"type": "string", "enum": MEATS + ["Sauces", "Other"]}, carb={"type": "string", "enum": list(CARBS) + ["Other"]},
    parts={"type": "array", "items": _object(use=_text, label=_text, time=_text, dish=_text, ingredients=_texts, method=_text)},
    tips={"type": "array", "items": _object(label=_text, text=_text)})})


def read_recipe_photos(photos, card_titles):
    """[(media type, bytes), ...] -> {"notes": "...", "cards": [save_card JSON, ...]}, or raises ValueError with words for the phone."""
    # Gemini's Interactions API (aistudio.google.com/docs), as documented for Api-Revision 2026-05-20
    for model in GEMINI_MODELS:   # Google's free tier is often "experiencing high demand" (503): try the next model
        try:
            return ask_gemini(model, photos, card_titles)
        except urllib.error.HTTPError as e:
            print("gemini:", model, e.code, e.read(600).decode("utf-8", "replace"), flush=True)   # the reason, for journalctl -u kitchen-display
            if e.code in (401, 403):
                raise ValueError("The Gemini key in /etc/kitchen-display.conf isn't accepted.")
            if e.code not in (404, 429, 500, 503):   # those four: this model is gone, used up or busy
                raise ValueError(f"Gemini couldn't read that ({e.code}). Try again.")
        except OSError:   # no answer in time counts as busy too
            print("gemini:", model, "no answer", flush=True)
    raise ValueError("Gemini is busy right now. Try again in a few minutes.")


def ask_gemini(model, photos, card_titles):
    body = {"model": model, "system_instruction": PHOTO_PROMPT,
            "input": [{"type": "image", "data": base64.standard_b64encode(data).decode(), "mime_type": kind} for kind, data in photos]
                     + [{"type": "text", "text": "Our existing cards: " + ("; ".join(card_titles) or "none")}],
            "response_format": {"type": "text", "mime_type": "application/json", "schema": PHOTO_SCHEMA}}
    req = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/interactions", json.dumps(body).encode(),
                                 {"x-goog-api-key": GEMINI_API_KEY, "Content-Type": "application/json", "Api-Revision": "2026-05-20"})
    with urllib.request.urlopen(req, timeout=120) as r:
        answer = json.load(r)
    texts = [c["text"] for step in answer.get("steps") or [] for c in step.get("content") or []
             if isinstance(c, dict) and c.get("type") == "text" and c.get("text")]
    try:
        return json.loads(texts[-1])   # the last text is the answer
    except (IndexError, ValueError):   # blocked, cut short, or not the reply shape we expect
        print("gemini: unreadable reply", json.dumps(answer)[:600], flush=True)
        raise ValueError("Gemini couldn't finish reading that. Try a clearer photo.")


@app.post("/api/recipe/photo")
@masters_only
def api_recipe_photo():
    """Photos of one recipe -> our card(s), saved and shown in recipe mode."""
    if not GEMINI_API_KEY:
        return reply(False, "Photo recipes need GEMINI_API_KEY in /etc/kitchen-display.conf on the Pi.", 503)
    photos = [(f.mimetype, f.read()) for f in request.files.getlist("photos")]
    if not 1 <= len(photos) <= 4 or any(kind not in PHOTO_TYPES or len(data) > 5_000_000 for kind, data in photos):
        return reply(False, "Send 1-4 photos (JPEG, PNG or WebP, under 5 MB each).", 400)
    try:
        result = read_recipe_photos(photos, [c["title"] for c in list_cards()])
    except ValueError as e:
        return reply(False, str(e), 502)
    notes, cards = text_field(result.get("notes"), 300), result.get("cards") or []
    if not cards:
        return reply(False, notes or "No recipe found in that photo.", 422)
    new = []
    for card in cards:   # sauces first; one we already have (409) is used as it is
        saved = app.make_response(save_card(card))
        if saved.status_code == 200:
            new.append(card_path(saved.get_json()["url"].rsplit("/", 1)[1]))
    if saved.status_code != 200:   # the dish itself: already have it, or the card came out wrong
        print("photo: card not saved", saved.get_data(as_text=True)[:200], json.dumps(cards[-1])[:1500], flush=True)
        for path in new:
            path.unlink()   # don't keep a sauce whose dish didn't save
        return saved
    url = saved.get_json()["url"]
    add_history(url, cards[-1]["title"])
    try:
        save("recipe.json", fetch_recipe(url))
        show_on_screen(LOCAL + "/recipe")
    except Exception:
        pass   # saved all the same; the screen just isn't up
    return jsonify(ok=True, url=url, message=" ".join(filter(None, [f"Saved {cards[-1]['title']} ✓", notes])))


@app.get("/recipes")
def cards_page():
    return render_template("recipes.html", groups=group_cards(list_cards()))


@app.get("/recipes/<name>/edit")
@masters_only
def card_edit(name):
    """The phone's editor for one card: the form posts the same JSON as the kitchen connector, to POST /api/recipes."""
    path = card_path(name)
    r = path and parse_card(path.read_text(errors="replace"), "")
    if not r:
        return "Recipe not found", 404
    page = path.read_text(errors="replace")
    parts = card_sections(page, "keep")
    for p in parts:   # one step per line, a blank line between, is easier to fix on a phone than a paragraph
        p["steps"] = "\n\n".join(s["text"] for s in method_steps(p.get("method") or ""))
    meat, carb = card_group(page, r["title"])
    return render_template("edit.html", name=name, r=r, parts=parts, meat=meat, carb=carb,
                           subtitle=grab(r'class="subtitle">(.*?)</p>', page),
                           meats=MEATS + ["Sauces", "Other"], carbs=list(CARBS) + ["Other"])


CARD_BAR = """<div style="position:fixed;right:20px;bottom:20px;display:flex;gap:10px;z-index:9">
<button style="padding:16px 22px;font:600 18px system-ui;border:0;border-radius:14px;background:#d9480f;color:#fff"
 onclick="fetch('/api/send',{method:'POST',headers:{'Content-Type':'application/json','Accept':'application/json'},
 body:JSON.stringify({url:location.href})})">Cook step by step</button>
<button style="padding:16px 22px;font:600 18px system-ui;border:0;border-radius:14px;background:#222;color:#fff"
 onclick="location.href='/recipes'">All recipes</button></div></body>"""


@app.get("/recipes/<name>")
def card_file(name):
    path = card_path(name)
    if not path:
        return "Recipe not found", 404
    return Response(path.read_text(errors="replace").replace("</body>", CARD_BAR, 1), mimetype="text/html")


def md_html(text):
    """Just enough Markdown for KITCHEN-101.md: headings, lists, tables, **bold**, `code`. Links become plain text."""
    out, block = [], None   # block: the list or table that is open

    def close():
        nonlocal block
        if block:
            out.append(f"</{block}>")
        block = None

    for line in text.splitlines():
        line = html.escape(line.strip(), quote=False)
        line = re.sub(r"\[(.+?)\]\(.+?\)", r"\1", re.sub(r"`(.+?)`", r"<code>\1</code>", re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", line)))
        if m := re.match(r"(#{1,3}) (.*)", line):
            close()
            out.append(f"<h{len(m[1])}>{m[2]}</h{len(m[1])}>")
        elif m := re.match(r"(- |\d+\. )(.*)", line):
            kind = "ul" if m[1] == "- " else "ol"
            if block != kind:
                close()
                out.append(f"<{kind}>")
                block = kind
            out.append(f"<li>{m[2]}</li>")
        elif line.startswith("|"):
            if set(line) <= set("|-: "):
                continue   # the |---|---| line under the header
            cell = "td" if block == "table" else "th"
            if block != "table":
                close()
                out.append("<table>")
                block = "table"
            out.append("<tr>" + "".join(f"<{cell}>{c.strip()}</{cell}>" for c in line.strip("|").split("|")) + "</tr>")
        else:
            close()
            if line:
                out.append(f"<p>{line}</p>")
    close()
    return "\n".join(out)


@app.get("/howto")
def howto_page():
    guide = Path(__file__).parent / "KITCHEN-101.md"   # in app/, so "Update kitchen" brings new versions
    return render_template("howto.html", guide=md_html(guide.read_text(encoding="utf-8")) if guide.exists() else "")


@app.get("/recipe")
def recipe_page():
    recipe = load("recipe.json", None)
    return render_template("recipe.html", r=recipe, is_card=recipe["url"].startswith(CARDS_URL)) if recipe else redirect("/home")


@app.get("/qr.svg")
def qr_svg():
    img = qrcode.make(send_addresses()["name"], image_factory=qrcode.image.svg.SvgPathImage, box_size=12)
    buf = io.BytesIO()
    img.save(buf)
    return Response(buf.getvalue(), mimetype="image/svg+xml")


if __name__ == "__main__":
    threading.Thread(target=watch_timers, daemon=True).start()
    threading.Thread(target=watch_alarm, daemon=True).start()
    threading.Thread(target=watch_feeds, daemon=True).start()
    if GROCY_URL:
        threading.Thread(target=watch_grocy, daemon=True).start()
    app.run(host="0.0.0.0", port=PORT, threaded=True)
