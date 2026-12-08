"""Check a recipe card reads the way the kitchen screen will read it.

Usage: python .claude/skills/recipe-card/scripts/check_card.py recipes/<name>.html
Prints what recipe mode will show, and exits 1 with the reasons if anything is missing.
"""
import os, re, sys, tempfile
from pathlib import Path

repo = Path(__file__).resolve().parents[4]
os.environ.setdefault("KITCHEN_DATA", tempfile.mkdtemp())   # keep the app's import from touching the real data folder
sys.path.insert(0, str(repo / "app"))
import app
from app import MEATS, CARBS, card_group, grab, parse_card

sys.stdout.reconfigure(encoding="utf-8")   # Windows consoles default to cp1252 and choke on "Bún"
path = Path(sys.argv[1])
app.RECIPES = path.resolve().parent   # so linked cards (a sauce's own card) are found next to this one
page = path.read_text(encoding="utf-8")
r = parse_card(page, "http://localhost/recipes/" + path.name)
problems = []
if not r:
    sys.exit(f'{path.name}: no <div class="meal"> blocks, so it would open as a plain page, not recipe mode')

meat_tag = grab(r'<meta name="meat" content="([^"]*)"', page)
carb_tag = grab(r'<meta name="carb" content="([^"]*)"', page)
meat, carb = card_group(page, r["title"])
items = [i for i in r["ingredients"] if isinstance(i, str)]
steps = [s for s in r["steps"] if "text" in s]
timers = [s["minutes"] for s in steps if s.get("minutes")]

print(f'title:   {r["title"]}')
print(f'serves:  {r["serves"] or "-"}   time: {r["time"] or "(per part)"}')
print(f'group:   {meat} / {carb}')
print(f'parts:   {[i["heading"] for i in r["ingredients"] if isinstance(i, dict)] or "one"}')
print(f'ingredients: {len(items)}   steps: {len(steps)}   timer buttons: {timers}')
for n, s in enumerate(steps, 1):
    print(f'  {n}. {s["text"]}' + (f'  [{s["minutes"]} min timer]' if s.get("minutes") else ""))
print(f'tips:    {[t["label"] for t in r["tips"]]}')

if "<title>" not in page or grab(r"<title>(.*?)</title>", page) != r["title"]:
    problems.append("<title> missing or different from <h1>")
if not r["serves"]:
    problems.append('eyebrow has no "serves N", so the screen can\'t show servings')
if not meat_tag or not carb_tag:
    problems.append('missing <meta name="meat"> or <meta name="carb"> tag')
if meat not in MEATS + ["Sauces", "Other"] or carb not in list(CARBS) + ["Other"]:
    problems.append(f"group {meat}/{carb} is not an existing group; use one of {MEATS} (Sauces for a sauce card) / {list(CARBS)} or Other")
for link in re.findall(r'<a class="day-card sub" href="([^"]+)"', page):
    if not (path.parent / link).is_file():
        problems.append(f"links to {link}, which is not in recipes/; the screen would skip that part")
if not items or any(not i for i in items):
    problems.append("an ingredient list is empty or has a blank <li>")
if not steps:
    problems.append('no method: needs <p class="method"> in every part')
if '<span class="mark">' not in page:
    problems.append("no tip box")

warnings = []
for n, s in enumerate(steps, 1):
    if s.get("minutes") == 1:
        warnings.append(f"step {n} gets a 1 min timer for a quick job; say \"until fragrant\" or \"30 seconds\" unless it needs timing")
    if re.search(r"\b(a few|a couple of|several)\s+min", s["text"], re.I):
        warnings.append(f"step {n} has a vague time with no timer; give a number like 5-6 min")
for label in re.findall(r'class="meal-label[^"]*">(.*?)</span>', page):
    if len(label) > 14:
        warnings.append(f'label "{label}" wraps onto two lines on a phone; keep it to 14 characters')
if warnings:
    print("WARNINGS:\n- " + "\n- ".join(warnings))
if problems:
    sys.exit("PROBLEMS:\n- " + "\n- ".join(problems))
print("OK")
