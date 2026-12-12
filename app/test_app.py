# Quick check: python3 app/test_app.py
import json, os, shutil, tempfile
from pathlib import Path
os.environ["KITCHEN_DATA"] = tempfile.mkdtemp()
os.environ["MASTERS_ONLY"] = "1"   # the tests cover the locked mode; the open default is checked once below
shutil.copytree(Path(__file__).parent.parent / "recipes", Path(os.environ["KITCHEN_DATA"]) / "recipes")
guest_json = {"environ_base": {"REMOTE_ADDR": "192.0.2.9"}, "headers": {"Accept": "application/json"}}
HOUSE = {"people": [{"name": "Sam", "device": "pixel", "place": {"lat": -37.8, "lon": 144.9}}, {"name": "Guest"}],
         "pets": [{"name": "Cats", "pic": "cat", "jobs": [{"id": "wet", "name": "Wet food", "hour": 6, "verb": "fed"},
                                                          {"id": "dry", "name": "Dry food", "hour": 16, "verb": "fed"},
                                                          {"id": "litter", "name": "Litter", "hour": 6, "verb": "cleaned"}]}],
         "kids": [{"name": "", "due": "2027-03-25"}],
         "home": {"name": "Testville", "lat": -37.7, "lon": 144.9, "holidays": "AU-NSW"},
         "news": {"name": "Test News", "feed": "https://news.example/rss.xml", "channel": "UCtest"},
         "bins": {"night": 2, "names": ["Red", "Yellow"], "start": "2026-11-03"},
         "sticker_notes": [{"id": "dishwasher", "text": "Empty the dishwasher"}, {"id": "washing", "text": "Hang out the washing"}]}
(Path(os.environ["KITCHEN_DATA"]) / "household.json").write_text(json.dumps(HOUSE))
from app import duration, extract_url, parse_recipe, step_minutes

assert extract_url("Try this! https://www.taste.com.au/r/pasta?a=1&b=2.") == "https://www.taste.com.au/r/pasta?a=1&b=2"
assert extract_url("no link here") is None
assert extract_url("javascript:alert(1)") is None
from app import private_link, PORT
assert private_link("http://127.0.0.1:9222/json/list") and private_link("http://192.168.0.1/")   # screen's browser, router
assert private_link("http://localhost:9222/recipes/x.html")                                       # card path, wrong port
assert not private_link(f"http://localhost:{PORT}/recipes/chicken-teriyaki.html")                 # our cards still send
assert not private_link("http://8.8.8.8/")

assert step_minutes("Simmer for 10-15 minutes, stirring") == 15
assert step_minutes("Bake 1 hour") == 60
assert step_minutes("Add 2 cups flour") is None
assert step_minutes("Roast for 1.5 hours.") == 90                 # not "5 hours"
assert step_minutes("Bake 1 hr 30 min.") == 90
assert step_minutes("Cook 2½ hours.") == 150
assert step_minutes("Braise 1-1.5 hours") == 90
assert step_minutes("Rest 30 seconds.") is None
assert duration("PT1H30M") == "1 hr 30 min" and duration("PT45M") == "45 min" and duration("") is None

ld = {"@context": "https://schema.org", "@graph": [
    {"@type": "WebPage"},
    {"@type": ["Recipe"], "name": "Spag &amp; Bol", "recipeYield": ["4", "4 serves"], "totalTime": "PT40M",
     "image": [{"url": "https://x/img.jpg"}],
     "recipeIngredient": ["500g <b>mince</b>", "1 onion"],
     "recipeInstructions": [
         {"@type": "HowToSection", "name": "Sauce", "itemListElement": [
             {"@type": "HowToStep", "text": "Brown the mince."},
             {"@type": "HowToStep", "text": "Simmer 20 mins."}]},
         "Cook pasta.\nServe."]}]}
page = f'<html><script type="application/ld+json">{{broken</script><script type="application/ld+json">{json.dumps(ld)}</script>'
r = parse_recipe(page, "https://www.example.com/spag")
assert r["title"] == "Spag & Bol" and r["serves"] == "4" and r["time"] == "40 min" and r["image"] == "https://x/img.jpg"
assert r["ingredients"] == ["500g mince", "1 onion"]
assert [s.get("heading") or s["text"] for s in r["steps"]] == ["Sauce", "Brown the mince.", "Simmer 20 mins.", "Cook pasta.", "Serve."]
assert r["steps"][2]["minutes"] == 20
assert parse_recipe("<html>no recipe</html>", "https://x") is None

from app import app
c = app.test_client()
c.post("/api/list", json={"item": "milk, eggs, Milk"})
assert [i["item"] for i in c.get("/api/list").json["items"]] == ["Milk", "Eggs"]
from app import title, load as _load, save as _save
_kept = _load("shopping.json", [])
_save("shopping.json", [{"id": 1, "item": "cat litter", "done": False}])   # added before title case
assert c.get("/api/list").json["items"][0]["item"] == "Cat Litter"
_save("shopping.json", _kept)
assert title("cat litter") == "Cat Litter" and title("bag of ice for the esky") == "Bag of Ice for the Esky"
from app import aisle_of
mine = ["eggs", "coffee", "soy milk", "vinager", "Paper towel", "Toilet paper", "Vinagre", "Tissue box"]
assert [aisle_of(i) for i in mine] == ["Dairy & eggs", "Pantry", "Dairy & eggs", "Pantry", "Household", "Household",
                                       "Pantry", "Household"]
assert aisle_of("peanut butter") == "Pantry" and aisle_of("eggplant") == "Fruit & veg" and aisle_of("brocoli") == "Fruit & veg"
assert aisle_of("black pepper") == "Pantry"            # was Household: "black" looked like "bleach"
assert aisle_of("cat litter") == "Pets" and aisle_of("candles") == "Other"     # unknown stays Other, not a wrong guess
c.post("/api/list", json={"item": "toilet paper, bananas"})
assert [i["aisle"] for i in c.get("/api/list").json["items"]] == ["Fruit & veg", "Dairy & eggs", "Dairy & eggs", "Household"]
r = c.post("/api/list", data={"item": ""})
assert r.headers["Location"].endswith("ok=0#list"), r.headers["Location"]
# usuals: ticked items that get cleared come back as one-tap buttons
c.post("/api/list/%d/toggle" % next(i["id"] for i in c.get("/api/list").json["items"] if i["item"] == "Eggs"))
assert c.get("/api/list").json["usuals"] == []                       # ticked isn't bought until it's cleared
c.post("/api/list/clear")
assert c.get("/api/list").json["usuals"] == ["Eggs"]
c.post("/api/list", json={"item": "eggs"})
assert c.get("/api/list").json["usuals"] == []                       # already on the list: no button
# from a recipe: the amount and prep come off, so it matches what's already on the list
from app import shop_name
assert [shop_name(x) for x in ["40ml soy sauce (2 tbsp)", "15g garlic, minced (3 cloves)", "Black pepper", "2 x 400g cans tomatoes",
                               "1 1/2 cups plain flour", "½ tsp salt", "2-3 tbsp olive oil", "Cloves", "1 lime", "2L milk",
                               "1 large onion, diced", "3 eggs", "200 g"]] == \
    ["soy sauce", "garlic", "Black pepper", "tomatoes", "plain flour", "salt", "olive oil", "Cloves", "lime", "milk",
     "onion", "eggs", "200 g"]
c.post("/api/list", json={"ingredients": ["2L milk", "300g lamb mince, to brown", "3 eggs"]})   # milk and eggs are on it already
_names = {i["item"]: i["id"] for i in c.get("/api/list").json["items"]}
assert sorted(_names) == ["Bananas", "Eggs", "Lamb Mince", "Milk", "Toilet Paper"], _names
assert c.post("/api/list/%d/remove" % _names["Lamb Mince"]).status_code == 302          # one item off, without ticking and clearing
assert "Lamb Mince" not in [i["item"] for i in c.get("/api/list").json["items"]]
# a section picked by hand sticks to the item's name, also after it's removed and added again
_find = lambda name: next(i for i in c.get("/api/list").json["items"] if i["item"] == name)
c.post("/api/list", json={"item": "candles"})
assert _find("Candles")["aisle"] == "Other"
assert c.post("/api/list/%d/aisle" % _find("Candles")["id"], json={"aisle": "Nowhere"}).status_code == 400
c.post("/api/list/%d/aisle" % _find("Candles")["id"], json={"aisle": "Household"})
c.post("/api/list/%d/remove" % _find("Candles")["id"])
c.post("/api/list", json={"item": "candles"})
assert _find("Candles")["aisle"] == "Household" and "Household" in c.get("/api/list").json["aisles"]
c.post("/api/list/%d/remove" % _find("Candles")["id"])
# Home Assistant sync: HA sends its whole list, the kitchen takes HA's changes and answers with what HA must change
_ha = lambda *items: c.post("/api/list/ha", json={"items": [{"summary": n, "status": s, "uid": n[0]} for n, s in items]}).json["todo"]
_list = lambda: {i["item"]: i["done"] for i in c.get("/api/list").json["items"]}
_four = [(n, "needs_action") for n in ["Bananas", "Eggs", "Milk", "Toilet Paper"]]
_bags = ("bin bags", "needs_action")
assert _ha() == [{"service": "add_item", "data": {"item": n}} for n, _ in _four]      # HA is empty: it gets our list
assert _ha(*_four, _bags) == [] and _list()["Bin Bags"] is False                      # added in HA: on ours too
assert _ha(*_four[:2], ("Milk", "completed"), _four[3], _bags) == [] and _list()["Milk"] is True   # ticked in HA
assert _ha(*_four[:2], _four[3], _bags) == [] and "Milk" not in _list()               # cleared in HA: gone from ours,
assert "Milk" in c.get("/api/list").json["usuals"]                                    # and counted as bought
c.post("/api/list/%d/toggle" % _find("Eggs")["id"])
c.post("/api/list/%d/remove" % _find("Bin Bags")["id"])
c.post("/api/list", json={"item": "milk"})
assert _ha(*_four[:2], _four[3], _bags) == [                                          # our three changes go to HA
    {"service": "remove_item", "data": {"item": "b"}}, {"service": "update_item", "data": {"item": "E", "status": "completed"}},
    {"service": "add_item", "data": {"item": "Milk"}}]
assert _ha(_four[0], ("Eggs", "completed"), _four[2], _four[3]) == []                 # HA ran them: both agree
assert _list() == {"Bananas": False, "Eggs": True, "Milk": False, "Toilet Paper": False}
c.post("/api/list/%d/toggle" % _find("Eggs")["id"])
assert c.post("/api/list/ha", json={"items": "x"}).status_code == 400

# our recipe cards
from app import CARDS_URL, card_path, list_cards, parse_card
cards = {c["title"]: c for c in list_cards()}
assert len(cards) >= 8 and cards["Chicken Teriyaki"]["time"] == "25 min" and cards["Chicken Teriyaki"]["serves"] == "2", cards
from app import card_group, group_cards
kinds = {c["title"]: (c["meat"], c["carb"]) for c in list_cards()}
assert kinds["Bún Gà Nướng"] == ("Chicken", "Noodles") and kinds["Beef & Vegetable Stew"] == ("Beef", "Potato"), kinds
assert kinds["Pork Belly Fried Rice"] == ("Pork", "Rice") and kinds["Chicken Pesto Pasta"] == ("Chicken", "Pasta"), kinds
assert card_group("<html>", "Lamb Pasta Bake") == ("Lamb", "Pasta")              # untagged card: guessed from its name
assert card_group("<html>", "Mystery Soup") == ("Other", "Other")
g = group_cards([{"meat": m, "carb": k} for m, k in [("Other", "Other"), ("Pork", "Rice"), ("Beef", "Other"), ("Beef", "Potato")]])
assert [(m, [k for k, _ in carbs]) for m, carbs in g] == [("Beef", ["Potato", "Other"]), ("Pork", ["Rice"]), ("Other", ["Other"])]
bun = parse_card(card_path("bun-ga-nuong.html").read_text(), CARDS_URL + "bun-ga-nuong.html")
assert bun["title"] == "Bún Gà Nướng" and bun["site"] == "Our recipes" and bun["time"] is None
assert [i["heading"] for i in bun["ingredients"] if isinstance(i, dict)] == ["Lemongrass chicken", "Nuoc cham", "Pickled carrot & daikon", "Assembly"]
assert "30g lemongrass, finely minced (2 stalks, or 15g paste)" in bun["ingredients"]
assert [t["label"] for t in bun["tips"]] == ["Order", "Scale"]
# nuoc cham is its own card that bún gà nướng links to: recipe mode puts its part in the link's place (headings above)
from app import card_sections
assert 'href="nuoc-cham.html"' in card_path("bun-ga-nuong.html").read_text() and "54g fish sauce (2 tbsp + 1 tsp)" in bun["ingredients"]
assert kinds["Nuoc Cham"] == ("Sauces", "Other") and cards["Nuoc Cham"]["time"] == "5 min"
links = '<a class="day-card sub" href="nope.html"></a><a class="day-card sub" href="bun-ga-nuong.html"></a>'
assert [s["name"] for s in card_sections(links)] == ["Lemongrass chicken", "Pickled carrot & daikon", "Assembly"]   # missing card skipped, one level deep
pesto = parse_card(card_path("chicken-pesto-pasta.html").read_text(), "x")
texts = [s["text"] for s in pesto["steps"]]
assert texts[0] == "Boil the pasta in well-salted water until al dente." and texts[-1].endswith("top with parmesan."), texts
assert any(s["minutes"] == 8 for s in pesto["steps"])                      # "6-8 min" -> 8 min timer
assert card_path("../app.py") is None and card_path("nope.html") is None   # can't escape the folder
r = c.get("/recipes/chicken-teriyaki.html")
assert r.status_code == 200 and b"Cook step by step" in r.data
assert c.get("/recipes/..%2Fapp.py").status_code == 404
assert b"Chicken Karaage" in c.get("/recipes").data and b"Chicken Karaage" in c.get("/").data
for page in (c.get("/recipes").data, c.get("/").data):
    assert page.index(b"<h2>Beef</h2>") < page.index(b"<h2>Chicken</h2>") < page.index(b"<h2>Pork</h2>")
new = {"title": "Lamb Kofta & Flatbread", "parts": [
    {"label": "Tzatziki", "time": "10 min", "ingredients": ["200g Greek yoghurt (3/4 cup)", "Salt"],
     "method": "Grate the cucumber and squeeze it dry. Stir everything together."},
    {"label": "Dinner", "time": "25 min", "dish": "Kofta <b>wraps</b>", "ingredients": ["300g lamb mince"],
     "method": "Shape into 6 kofta. Fry until browned and cooked through, 8-10 min."}],
    "tips": [{"label": "Ahead", "text": "Shape the kofta the night before."}]}
r = c.post("/api/recipes", json=new)
assert r.status_code == 200 and r.json["url"].endswith("/recipes/lamb-kofta-flatbread.html"), r.json
assert [s["timer_minutes"] for s in r.json["steps"]] == [None, None, None, 10], r.json
saved = card_path("lamb-kofta-flatbread.html").read_text(encoding="utf-8")
assert '<span class="meal-label amber">Tzatziki</span>' in saved and '<span class="vol">(3/4 cup)</span>' in saved
assert "&lt;b&gt;" not in saved and "<b>" not in saved                       # tags are stripped, never rendered
assert card_group(saved, "") == ("Lamb", "Bread") and parse_card(saved, "x")["tips"][0]["label"] == "Ahead"
assert c.post("/api/recipes", json=new).status_code == 409                   # no silent overwrite
assert c.post("/api/recipes", json={**new, "replace": True}).status_code == 200
assert c.post("/api/recipes", json={"title": "Empty", "parts": [{"method": "Cook."}]}).status_code == 400
assert c.post("/api/recipes", json={"title": "../../x", "parts": "nope"}).status_code == 400
rolls = {"title": "Rice Paper Rolls", "parts": [{"use": "nuoc-cham", "label": "Dipping"}, new["parts"][1]]}
r = c.post("/api/recipes", json=rolls)                                        # a part that uses another card
assert r.status_code == 200 and any("Dissolve sugar" in s["text"] for s in r.json["steps"]), r.json
assert '<a class="day-card sub" href="nuoc-cham.html">' in card_path("rice-paper-rolls.html").read_text(encoding="utf-8")
assert c.post("/api/recipes", json={"title": "No Sauce", "parts": [{"use": "../app"}, new["parts"][1]]}).status_code == 400
# photo of a recipe -> cards (Gemini's reply faked): the sauce is saved first, the dish uses it by title
import io
import app as kitchen
link = {"use": "Yakitori Sauce", "label": "Sauce", "time": "", "dish": "", "ingredients": [], "method": ""}
kitchen.read_recipe_photos = lambda photos, titles: {"notes": "Guessed the salt.", "cards": [
    {"title": "Yakitori Sauce", "meat": "Sauces", "carb": "Other", "tips": [], "parts": [
        {"use": "", "label": "Sauce", "time": "10 min", "dish": "Yakitori sauce", "ingredients": ["100ml soy sauce"],
         "method": "Simmer until syrupy, 8-10 min."}]},
    {"title": "Yakitori", "tips": [], "parts": [link, {**new["parts"][1], "use": ""}]}]}
snap = lambda kind="image/jpeg": {"data": {"photos": (io.BytesIO(b"jpeg"), "p.jpg", kind)}, "headers": {"Accept": "application/json"}}
kitchen.GEMINI_API_KEY = ""
assert c.post("/api/recipe/photo", **snap()).status_code == 503              # no key on the Pi yet
kitchen.GEMINI_API_KEY = "test"
assert c.post("/api/recipe/photo", **snap("text/plain")).status_code == 400
r = c.post("/api/recipe/photo", **snap())
assert r.status_code == 200 and r.json["url"].endswith("/recipes/yakitori.html") and "Guessed the salt." in r.json["message"], r.json
assert "Sauce · serves 2" in card_path("yakitori-sauce.html").read_text(encoding="utf-8")   # not "Dinner", for a sauce
assert any("Simmer until syrupy" in s.get("text", "") for s in kitchen.fetch_recipe(r.json["url"])["steps"])
assert c.post("/api/recipe/photo", **snap()).status_code == 409              # same photo again: no silent overwrite
sauce = {"title": "Lonely Sauce", "tips": [], "parts": [{"use": "", "label": "Sauce", "ingredients": ["Soy sauce"], "method": "Stir."}]}
kitchen.read_recipe_photos = lambda photos, titles: {"notes": "", "cards": [sauce, {"title": "Bad Dish", "tips": [], "parts": [{**link, "use": "Nope"}]}]}
assert c.post("/api/recipe/photo", **snap()).status_code == 400 and card_path("lonely-sauce.html") is None   # dish failed: its sauce isn't kept
steps_only = {"title": "Assembly Only", "parts": [new["parts"][1], {"label": "Assembly", "method": "Fill the wraps."}]}
assert c.post("/api/recipes", json=steps_only).status_code == 200            # one part may have no ingredients of its own
# the phone's editor: opening a card and saving it unchanged must not change what the screen reads, for every card we have
assert c.get("/recipes/nope.html/edit").status_code == 404
for path in sorted(kitchen.RECIPES.glob("*.html")):
    page = path.read_text(encoding="utf-8")
    before = parse_card(page, "x")
    form = c.get(f"/recipes/{path.name}/edit")
    assert form.status_code == 200 and before["title"].split("&")[0] in form.get_data(as_text=True), path.name
    parts = []
    for p in kitchen.card_sections(page, "keep"):   # what edit.html's script sends
        steps = [s["text"] for s in kitchen.method_steps(p.get("method") or "")]
        parts.append({"use": p["use"], "label": p["label"]} if "use" in p else
                     {"label": p["label"], "time": p["time"], "dish": p["name"], "ingredients": p["ingredients"],
                      "method": " ".join(s if s[-1] in ".!?" else s + "." for s in steps)})
    meat, carb = card_group(page, before["title"])
    r = c.post("/api/recipes", json={"slug": path.name, "replace": True, "title": before["title"] + " Edited", "serves": before["serves"],
                                     "meat": meat, "carb": carb, "parts": parts, "tips": before["tips"]})
    assert r.status_code == 200 and r.json["url"].endswith("/" + path.name), (path.name, r.json)   # new title, same file
    after = parse_card(path.read_text(encoding="utf-8"), "x")
    for key in ("ingredients", "steps", "tips", "serves", "time"):
        assert before[key] == after[key], (path.name, key, before[key], after[key])
    assert after["title"] == before["title"] + " Edited" and card_group(path.read_text(encoding="utf-8"), "") == (meat, carb)
assert c.post("/api/recipes", json={**new, "slug": "nope", "replace": True}).status_code == 404
assert c.get("/recipes/nuoc-cham.html/edit", environ_base={"REMOTE_ADDR": "192.0.2.9"}).status_code in (302, 403)   # masters only
from app import au_ingredient, au_measure, aussie
assert [au_measure(ml) for ml in (2.5, 5, 15, 30, 45, 60, 80, 120, 240, 360)] == \
    ["½ tsp", "1 tsp", "3 tsp", "1½ tbsp", "2 tbsp + 1 tsp", "¼ cup", "⅓ cup", "½ cup", "1 cup", "1½ cups"]
assert aussie("Heat oven to 350°F (175°C). Bake at 180°C (350°F).") == "Heat oven to 180°C. Bake at 180°C."
assert aussie("1 1/2 lb ground beef, 8 oz (225g) Shrimp, 2.5 pounds potatoes, 4 fl oz milk") == \
    "680g beef mince, 225g Prawns, 1.15kg potatoes, 120ml milk"
assert aussie("Toss in cornstarch with scallions in a skillet") == "Toss in cornflour with spring onions in a frying pan"
assert aussie("Fresh 400g chicken, 2 Fl") == "Fresh 400g chicken, 2 Fl"           # leaves non-measures alone
assert au_ingredient("2 tbsp soy sauce", us=True) == "30ml soy sauce (1½ tbsp)"
assert au_ingredient("1/2 cup (120ml) milk", us=True) == "120ml milk (½ cup)"
assert au_ingredient("2 tablespoons soy sauce", us=False) == "40ml soy sauce (2 tbsp)"
assert au_ingredient("400g chicken", us=True) == "400g chicken"
from app import save
save("recipe.json", {"url": "https://x.com/r", "site": "x.com", "title": "Site Chicken Rice", "serves": "4 serves",
                     "time": "30 min", "ingredients": [{"heading": "Sauce"}, "15ml soy sauce (1 tbsp)", "400g chicken"],
                     "steps": [{"heading": "Cook"}, {"text": "Fry the chicken for 8 min"}, {"text": "Serve the chicken over the rice with greens"}]})
r = c.post("/api/recipe/save", headers={"Accept": "application/json"})
assert r.status_code == 200 and [s["timer_minutes"] for s in r.json["steps"]] == [8, None], r.json
saved = parse_card(card_path("site-chicken-rice.html").read_text(encoding="utf-8"), "x")
assert saved["serves"] == "4" and saved["ingredients"] == ["15ml soy sauce (1 tbsp)", "400g chicken"], saved
assert c.post("/api/recipe/save", headers={"Accept": "application/json"}).status_code == 409
from app import _info_cache, cached
_info_cache.clear()
assert cached("t", 0, lambda: 1) == 1
assert cached("t", 0, lambda: 1 / 0) == 1      # failed refresh keeps last good value
assert cached("n", 0, lambda: 1 / 0) is None
assert cached("boot", 86400, lambda: 1 / 0) is None and cached("boot", 86400, lambda: 2) == 2   # a failed first try is retried
from app import parse_news
rss = """<rss><channel><title>Top</title>
<item><title> Big &amp; news </title><link>https://www.abc.net.au/news/1</link></item>
<item><title>No link</title></item>
<item><title>Bad link</title><link>javascript:alert(1)</link></item></channel></rss>"""
assert parse_news(rss) == [{"title": "Big & news", "link": "https://www.abc.net.au/news/1"}]
from app import route_alert
jam = {"sectionType": "TRAFFIC", "simpleCategory": "JAM", "magnitudeOfDelay": 1}
assert route_alert([{"sectionType": "TRAVEL_MODE"}, jam]) is None
assert route_alert([jam, {**jam, "magnitudeOfDelay": 3}]) == "major delay"
assert route_alert([jam, {**jam, "tec": {"causes": [{"mainCauseCode": 1}, {"mainCauseCode": 2}]}}]) == "accident"
assert route_alert([{**jam, "magnitudeOfDelay": 3}, {**jam, "simpleCategory": "ROAD_CLOSURE"}]) == "road closed"
assert route_alert([{"sectionType": "TRAFFIC", "tec": None}]) is None
from app import route_incidents, parse_weather, live_video_id
assert live_video_id('<link rel="canonical" href="https://www.youtube.com/watch?v=vOTiJkg1voo">') == "vOTiJkg1voo"
assert live_video_id('<link rel="canonical" href="https://www.youtube.com/@abcnewsaustralia">') is None
assert route_incidents([{"sectionType": "TRAVEL_MODE"}, {**jam, "delayInSeconds": 190},
                        {**jam, "magnitudeOfDelay": 3, "tec": {"causes": [{"mainCauseCode": 2}]}}]) == [
    {"kind": "Slow traffic", "delay": 3, "major": False}, {"kind": "Accident", "delay": 0, "major": True}]
hrs = [f"2026-10-31T{h:02d}:00" for h in range(24)]
w = parse_weather({"current": {"time": "2026-10-31T14:15", "temperature_2m": 18.6, "weather_code": 61},
                   "hourly": {"time": hrs, "temperature_2m": [float(h) for h in range(24)], "weather_code": [0] * 24,
                              "precipitation_probability": [None] + [10] * 23},
                   "daily": {"temperature_2m_max": [20.4, 25.5], "temperature_2m_min": [9.0, 12.2],
                             "precipitation_probability_max": [80, 5], "weather_code": [61, 2]}})
assert w["temp"] == 19 and w["sky"] == "rain" and w["hours"][0] == {"time": "14:00", "temp": 14, "sky": "clear", "rain": 10}
assert len(w["hours"]) == 10 and w["tomorrow"] == {"sky": "partly cloudy", "high": 26, "low": 12, "rain": 5}
assert w["night"] is False
dark = parse_weather({"current": {"time": "2026-10-31T14:15", "temperature_2m": 18.6, "weather_code": 0, "is_day": 0},
                      "hourly": {"time": hrs, "temperature_2m": [1.0] * 24, "weather_code": [0] * 24,
                                 "precipitation_probability": [0] * 24, "is_day": [1] * 15 + [0] * 9},
                      "daily": {"temperature_2m_max": [20, 25], "temperature_2m_min": [9, 12],
                                "precipitation_probability_max": [0, 0], "weather_code": [0, 0]}})
assert dark["night"] is True and "night" not in dark["hours"][0] and dark["hours"][1]["night"] is True
from datetime import datetime as _dt
from app import parse_ptv, ptv_url, household_in
pt = {"stops": {"1104": {"stop_name": "Richmond Station"}}, "routes": {"5": {"route_name": "Frankston"}},
      "directions": {"7": {"direction_name": "Flinders Street"}},
      "departures": [{"route_id": 5, "direction_id": 7, "platform_number": 3, "scheduled_departure_utc": "2026-12-12T03:10:00Z"},
                     {"route_id": 5, "direction_id": 7, "scheduled_departure_utc": "2026-12-12T03:04:00Z",
                      "estimated_departure_utc": "2026-12-12T03:06:30Z"},
                     {"route_id": 5, "scheduled_departure_utc": "2026-12-12T02:55:00Z"}]}
assert parse_ptv(pt, _dt.fromisoformat("2026-12-12T03:00:00+00:00").timestamp()) == {"stop": "Richmond Station", "next": [
    {"route": "Frankston", "to": "Flinders Street", "minutes": 6, "platform": ""},
    {"route": "Frankston", "to": "Flinders Street", "minutes": 10, "platform": "3"}]}
import hashlib, hmac
kitchen.PTV_DEV_ID, kitchen.PTV_KEY = "1000", "secret"
assert ptv_url("/v3/departures/route_type/0/stop/1104?max_results=3") == (
    "https://timetableapi.ptv.vic.gov.au/v3/departures/route_type/0/stop/1104?max_results=3&devid=1000&signature="
    + hmac.new(b"secret", b"/v3/departures/route_type/0/stop/1104?max_results=3&devid=1000", hashlib.sha1).hexdigest().upper())
assert household_in({"ptv": {"stop": "1104", "route": "2"}})["ptv"] == {"stop": 1104, "route": 2}
assert "ptv" not in household_in({"ptv": {"stop": ""}})
from app import save, site_of
assert site_of("http://localhost/recipes/a.html") == site_of(CARDS_URL + "a.html") == "Our recipes"
from app import LOCAL
assert "http://localhost/recipe".startswith(LOCAL)   # how Chromium reports our pages, so a timer alarm leaves them alone
assert site_of("https://www.taste.com.au/r/1") == "taste.com.au"
save("history.json", [{"url": "http://localhost/recipes/chicken-teriyaki.html", "site": "Chicken Teriyaki", "time": 0},
                      {"url": "https://www.taste.com.au/r/1", "site": "taste.com.au", "time": 0}])
page = c.get("/").data
assert b">Chicken Teriyaki</button>" in page and b">taste.com.au</button>" in page   # "Sent lately" chips
assert b">45 min</button>" in page and page.count(b"<label") == 6

# phone page installs as an app: manifest and icons are served
assert b'rel="manifest"' in page and b'rel="apple-touch-icon"' in page
manifest = c.get("/static/manifest.json").json
assert manifest["display"] == "standalone" and manifest["start_url"] == "/"
for src in [i["src"] for i in manifest["icons"]] + ["/static/icon-180.png"]:
    r = c.get(src)
    assert r.status_code == 200 and r.data[:8] == b"\x89PNG\r\n\x1a\n", src
wprm = """<h2 class="wprm-recipe-name wprm-block-text-bold">Green &amp; Enchiladas</h2>
<span class="wprm-recipe-servings wprm-recipe-details" data-recipe="1">6</span>
<span class="wprm-recipe-details wprm-recipe-total_time wprm-recipe-total_time-hours">1</span>
<span class="wprm-recipe-details wprm-recipe-total_time wprm-recipe-total_time-minutes">5<span> minutes</span></span>
<div class="wprm-recipe-image wprm-block-image-normal"><img width="150" src="https://x.com/up/enchiladas-41-150x150.jpg"></div>
<div class="wprm-recipe-ingredient-group"><h4 class="wprm-recipe-group-name wprm-recipe-ingredient-group-name">Sauce</h4>
<li class="wprm-recipe-ingredient" data-uid="0"><span class="wprm-recipe-ingredient-amount">1</span>&#32;<span class="wprm-recipe-ingredient-unit">cup</span>&#32;<span class="wprm-recipe-ingredient-name">onion,</span>&#32;<span class="wprm-recipe-ingredient-notes">diced</span></li></div>
<li class="wprm-recipe-instruction"><div class="wprm-recipe-instruction-text"><span>Bake 25-30 minutes.</span></div></li>
<div class="wprm-nutrition-label-text-nutrition-container">Calories 618</div>"""
r = parse_recipe(wprm, "https://x.com/wprm_print/enchiladas")
assert r["title"] == "Green & Enchiladas" and r["serves"] == "6" and r["time"] == "1 hr 5 min", r
assert r["image"] == "https://x.com/up/enchiladas-41.jpg"
assert r["ingredients"] == [{"heading": "Sauce"}, "1 cup onion, diced"]
assert r["steps"] == [{"text": "Bake 25-30 minutes.", "minutes": 30}]

from app import cat_status
save("cats.json", {"date": "2000-01-01", "fed": {"wet": 1}})           # yesterday's record doesn't count
assert [j["done"] for j in cat_status()] == [None, None, None]
from datetime import date as _date, timedelta as _td
save("cats.json", {"date": "2000-01-01", "fed": {}, "last": {"litter": (_date.today() - _td(days=2)).isoformat()}})
assert cat_status()[2]["since"] == 2 and cat_status()[0]["since"] is None   # litter missed yesterday and today
r = c.post("/api/cats/wet/done", json={"by": "Alex"})                  # Home Assistant tag scan, from the Pi
assert r.status_code == 200 and r.json["ok"] and cat_status()[0]["done"].endswith(" by Alex"), r.json
c.environ_base["REMOTE_ADDR"] = "192.168.0.50"                          # a phone can't claim to be someone else
c.post("/api/cats/dry/done", json={"by": "Alex"})
assert not cat_status()[1]["done"].endswith(" by Alex")
c.environ_base["REMOTE_ADDR"] = "127.0.0.1"
log = _load("cats.json", {})
del log["fed"]["dry"], log["last"]["dry"]
save("cats.json", log)                                                  # undo the dry test feed
r = c.post("/api/cats/wet/done", json={})                               # second feed is refused
assert r.status_code == 409 and "already fed" in r.json["message"] and "Don't feed" in r.json["message"], r.json
assert c.post("/api/cats/fish/done", json={}).status_code == 404
r = c.post("/api/cats/litter/done", json={})
assert r.json["message"] == "Litter marked as cleaned.", r.json
r = c.post("/api/cats/litter/done", json={})                            # litter once a day too, no feeding warning
assert r.status_code == 409 and "already cleaned" in r.json["message"] and "feed" not in r.json["message"], r.json
wet, dry, litter = cat_status()
assert wet["done"] and dry["done"] is None and litter["done"]
assert litter["since"] == 0 and wet["since"] == 0 and dry["since"] is None
page = c.get("/").data
assert b"Fed at " + wet["done"].encode() in page and b"Cleaned at " + litter["done"].encode() in page
assert page.count(b'class="pill" type="submit" disabled') == 2   # only dry food is still a button to press
pets = c.get("/api/info").json["pets"]
assert [p["name"] for p in pets] == ["Cats"] and pets[0]["jobs"][0]["done"] == wet["done"] and len(pets[0]["jobs"]) == 3
assert c.get("/api/info").json["kids"] == HOUSE["kids"]
info = c.get("/api/info").json
assert info["bins"] == HOUSE["bins"] and info["newsroom"] == {"name": "Test News", "channel": "UCtest", "live": True}
assert kitchen.home_place() == {"lat": -37.7, "lon": 144.9, "holidays": "AU-NSW"}
tap = c.get("/tap/dry")                                                 # NFC sticker page: opening it alone marks nothing
assert tap.status_code == 200 and b"/api/cats/dry/done" in tap.data and cat_status()[1]["done"] is None
assert c.get("/tap/fish").status_code == 404
# Home Assistant tags: the kitchen looks the tag up; old cat- tags and new job- tags both work
log = _load("cats.json", {}); log["fed"].pop("dry", None); log["last"].pop("dry", None); save("cats.json", log)
r = c.post("/api/tag", json={"tag": "job-dry", "by": "Sam"})
assert r.status_code == 200 and cat_status()[1]["done"].endswith(" by Sam"), r.json
assert c.post("/api/tag", json={"tag": "cat-dry"}).status_code == 409                   # the older tag id, already done today
assert c.post("/api/tag", json={"tag": "job-fish"}).status_code == 404 and c.post("/api/tag", json={"tag": "dry"}).status_code == 404
log = _load("cats.json", {}); del log["fed"]["dry"], log["last"]["dry"]; save("cats.json", log)
assert litter["done"].endswith(" by kitchen screen"), litter            # the test client calls from 127.0.0.1
import time
import app as kitchen
at = lambda s: time.strptime(s, "%Y-%m-%d %H:%M")
commute = lambda s: kitchen.commute_time({"2026-11-03": "Melbourne Cup"}, at(s))
assert commute("2026-11-02 05:00") and commute("2026-11-06 08:59")                  # Monday, Friday
assert not commute("2026-11-02 09:00") and not commute("2026-11-02 04:59")
assert not commute("2026-11-07 07:00") and not commute("2026-11-03 07:00")          # Saturday, a public holiday
assert c.post("/api/notes", json={"text": "  "}).status_code == 400
assert c.post("/api/notes", json={"text": "hang the clothes"}).json["ok"]
note, = c.get("/api/info").json["notes"]
assert note["text"] == "Hang the Clothes" and note["by"] == "kitchen screen" and note["date"] == time.strftime("%Y-%m-%d")
assert b"Hang the Clothes" in c.get("/").data and b"due today" in c.get("/").data
assert c.post(f"/api/notes/{note['id']}/done", json={}).json["ok"] and c.get("/api/info").json["notes"] == []
tap = c.get("/tap/dishwasher").data                                     # sticker page posts its note, adds nothing itself
assert b"/api/notes" in tap and b"Empty the dishwasher" in tap and c.get("/api/info").json["notes"] == []
assert c.post("/api/notes", json={"text": "Empty the dishwasher"}).json["ok"]
r = c.post("/api/notes", json={"text": "Empty the dishwasher"})          # tapped twice: still one note
assert r.status_code == 409 and len(c.get("/api/info").json["notes"]) == 1, r.json
c.post(f"/api/notes/{c.get('/api/info').json['notes'][0]['id']}/done", json={})
assert c.post("/api/tag", json={"tag": "note-washing", "by": "Alex"}).json["ok"]    # HA tag, sent from the Pi
note, = c.get("/api/info").json["notes"]
assert note["by"] == "Alex" and note["text"] == "Hang Out the Washing"
assert c.post("/api/tag", json={"tag": "note-washing"}).status_code == 409             # already up
c.post(f"/api/notes/{note['id']}/done", json={})
assert c.post("/api/notes", json={"text": "x", "by": "Alex"}, environ_base={"REMOTE_ADDR": "192.0.2.9"}).json["ok"]
note, = c.get("/api/info").json["notes"]
assert note["by"] != "Alex"                                              # a phone can't claim to be someone else
c.post(f"/api/notes/{note['id']}/done", json={})
fetched, real_feeds = [], (kitchen.fetch_weather, kitchen.fetch_news, kitchen.fetch_holidays, kitchen.fetch_traffic)
kitchen.fetch_traffic = lambda: []                                         # no TomTom call if the tests run at commute time
def slow(name):
    def f():
        fetched.append(name)
        if name == "news":
            raise OSError("timed out")                                     # one feed failing...
        return {"temp": 20} if name == "weather" else {}
    return f
kitchen.fetch_weather, kitchen.fetch_news, kitchen.fetch_holidays = slow("weather"), slow("news"), slow("holidays")
_info_cache.clear()
assert c.get("/api/info").json["weather"] is None and fetched == []       # the dashboard never waits on the internet
kitchen.refresh_feeds()
assert c.get("/api/info").json["weather"] == {"temp": 20}                # ...doesn't stop the others
assert "news" in fetched and c.get("/api/info").json["news"] is None
kitchen.fetch_weather, kitchen.fetch_news, kitchen.fetch_holidays, kitchen.fetch_traffic = real_feeds
# Waze minutes from HA replace TomTom's, matched by name; an unavailable sensor is skipped, old Waze is ignored
trips = [{"name": "Sam", "minutes": 20, "path": [[1, 2]]}, {"name": "Jo", "minutes": 30}]
assert c.post("/api/drives/ha", json={"drives": [{"name": "Sam drive", "minutes": "17.6", "via": "Racecourse Rd"},
                                                 {"name": "Jo drive", "minutes": "unavailable"}]}).json["ok"]
assert kitchen.with_waze(trips) == [{"name": "Sam", "minutes": 18, "path": [[1, 2]], "via": "Racecourse Rd", "waze": True}, trips[1]]
_info_cache["waze"] = (time.time() - 1000, _info_cache["waze"][1])
assert kitchen.with_waze(trips) == trips
_info_cache.clear()
assert kitchen.people() == [("Sam", "pixel")] and kitchen.destinations() == [("Sam", -37.8, 144.9)]   # from household.json
save("household.json", {"pets": [{"name": "Dog", "jobs": [{"id": "walk", "name": "Walk", "hour": 7, "verb": "walked"}]}]})
assert [j["id"] for j in cat_status()] == ["walk"] and c.get("/tap/wet").status_code == 404   # another house: a dog, no cats
assert c.post("/api/cats/walk/done", json={}).json["message"] == "Walk marked as walked."
assert ">Dog · " in c.get("/").data.decode() and b"Cats" not in c.get("/").data and b"Walked at " in c.get("/").data
(kitchen.DATA / "household.json").unlink()                                 # a new household starts empty
assert cat_status() == [] and kitchen.destinations() == [] and c.get("/api/info").json["kids"] == []
info = c.get("/api/info").json
assert info["bins"] is None and info["newsroom"] == {"name": "News", "channel": None, "live": False}
assert kitchen.home_place() == {"lat": None, "lon": None, "holidays": ""}
assert kitchen.fetch_weather() is None and kitchen.fetch_news() == [] and kitchen.fetch_live() is None and kitchen.fetch_holidays() == {}   # nothing asked of the internet
assert c.get("/").status_code == 200 and b'class="pill"' not in c.get("/").data and c.get("/api/info").json["pets"] == []
assert c.get("/api/info").json["setup"] and b"/settings" in c.get("/").data   # a new kitchen asks to be set up
# the Settings page: a dog, two kids, another news feed, bins taking turns
assert b"const house = {}" in c.get("/settings").data
typed = {"home": {"name": "Brisbane, Queensland", "lat": -27.47, "lon": 153.03, "holidays": "au-qld"},
         "people": [{"name": " Sam ", "device": "pixel", "place": {"name": "City", "lat": -27.4, "lon": 153}},
                    {"name": "Jo", "born": "1990-06-01"}],
         "pets": [{"name": "Rex", "pic": "🐕", "jobs": [{"name": "Walk", "hour": "7", "verb": "Walked"}, {"name": "Walk", "hour": 17, "verb": ""}]}],
         "kids": [{"name": "Mia", "born": "2019-11-19"}, {"name": "", "due": "2027-05-01"}],
         "news": {"name": "Guardian Australia", "feed": "https://www.theguardian.com/australia-news/rss"},
         "bins": {"night": "1", "from_hour": 6, "names": ["Yellow", " ", "Red"], "start": "2026-11-02"}}
r = c.post("/api/household", json=typed)
assert r.status_code == 200 and r.json["message"] == "Settings saved.", r.json
saved = kitchen.household()
assert saved["home"]["holidays"] == "AU-QLD" and saved["people"] == [{"name": "Sam", "device": "pixel", "place": {"name": "City", "lat": -27.4, "lon": 153.0}},
                                                                          {"name": "Jo", "born": "1990-06-01"}]
assert c.get("/api/info").json["kids"][-1] == {"name": "Jo", "born": "1990-06-01"}          # a person's birthday tile, as a kid's
assert c.post("/api/household", json={"people": [{"name": "Jo", "born": "soon"}]}).status_code == 400
assert [j["id"] for j in saved["pets"][0]["jobs"]] == ["rex-walk", "rex-walk-1"] and saved["pets"][0]["jobs"][0] == {"id": "rex-walk", "name": "Walk", "hour": 7, "verb": "walked"}
assert saved["pets"][0]["jobs"][1]["verb"] == "done" and saved["kids"][1] == {"name": "", "due": "2027-05-01"}
assert saved["bins"] == {"night": 1, "from_hour": 6, "names": ["Yellow", "Red"], "start": "2026-11-02"} and saved["news"]["name"] == "Guardian Australia"
assert not c.get("/api/info").json["setup"] and c.get("/api/info").json["pets"][0]["name"] == "Rex"
saved["pets"][0]["jobs"][0]["name"] = "Morning walk"                   # an existing job keeps its id when renamed
assert c.post("/api/household", json=saved).status_code == 200 and kitchen.household()["pets"][0]["jobs"][0]["id"] == "rex-walk"
for bad, words in [({"pets": [{"name": ""}]}, "needs a name"), ({"pets": [{"name": "Rex", "jobs": [{"name": "Walk", "hour": 25}]}]}, "from 0 to 23"),
                   ({"kids": [{"born": "soon"}]}, "isn't a date"), ({"news": {"feed": "http://192.168.0.1/rss"}}, "web address"),
                   ({"news": {"feed": "file:///etc/passwd"}}, "web address"), ({"news": {"feed": "https://x.example/rss", "live": "https://evil.example/live"}}, "youtube.com"),
                   ({"news": {"feed": "https://x.example/rss", "channel": "nope"}}, "channel id"), ({"home": {"name": "X", "lat": 99, "lon": 0}}, "from -90 to 90"),
                   ({"bins": {"night": 9, "names": ["Red"]}}, "from 0 to 6"), ({"bins": {"night": 1, "names": ["Red", "Blue"]}}, "isn't a date")]:
    r = c.post("/api/household", json=bad)
    assert r.status_code == 400 and words in r.json["message"], (bad, r.json)
assert kitchen.household()["pets"][0]["name"] == "Rex"                   # a refused save changes nothing
assert c.post("/api/household", json={}, **guest_json).status_code == 403 and c.get("/settings", **guest_json).status_code == 403   # master phones only
assert c.get("/api/places?q=a").json == {"places": []}
odd = {"sticker_notes": [{"text": "Feed fish 'now' \"x\" </script y"}, {"id": "dishwasher", "text": "Run it"}], "pets": [{"name": "Dish", "jobs": [{"name": "Washer", "hour": 1}]}]}
assert c.post("/api/household", json=odd).status_code == 200
notes = kitchen.household()["sticker_notes"]
assert [n["id"] for n in notes] == ["feed-fish-now-x-script-y", "dishwasher"] and kitchen.household()["pets"][0]["jobs"][0]["id"] == "dish-washer"
tap = c.get("/tap/feed-fish-now-x-script-y").data                         # typed text can't break out of the sticker page
assert tap.count(b"</script") == 1 and b"&lt;/script y" in tap and b"\u003c/script y" in tap
# the household calendar: HA on the Pi sends each person's calendar; the kitchen keeps the last copy and only shows it
assert c.get("/api/calendar").json["calendars"] == []                                  # nothing from HA yet
from datetime import datetime as _dt
_off = _dt(2026, 11, 20).astimezone().isoformat()[-6:]   # this machine's UTC offset, so the times below are local wherever the tests run
sent = {"calendars": [{"id": "calendar.sam", "name": "Sam", "events": [
            {"summary": "Dentist", "start": "2026-11-20T09:00:00" + _off, "end": "2026-11-20T10:00:00" + _off, "location": "Main St", "description": None},
            {"summary": "Alex's birthday", "start": "2026-11-18", "end": "2026-11-19"}]},
                      {"id": "calendar.alex", "name": "", "events": [{"summary": "", "start": "2026-11-21", "end": "2026-11-22"}]}]}
r = c.post("/api/calendar/ha", json=sent)
assert r.status_code == 200 and r.json["message"] == "Got 3 events from 2 calendars.", r.json
cal = c.get("/api/calendar").json
sam, alex = cal["calendars"]
assert [e["summary"] for e in sam["events"]] == ["Alex's birthday", "Dentist"] and sam["events"][0]["all_day"] and not sam["events"][1]["all_day"]
assert sam["events"][1] == {"summary": "Dentist", "start": "2026-11-20T09:00:00" + _off, "end": "2026-11-20T10:00:00" + _off, "all_day": False, "location": "Main St"}
assert alex["name"] == "Alex" and alex["events"][0]["summary"] == "(no title)" and cal["at"]
assert c.post("/api/calendar/ha", json=sent, **guest_json).status_code == 403            # only HA can send it
keyed = {"environ_base": {"REMOTE_ADDR": "192.0.2.9"}, "headers": {"Accept": "application/json", "X-Kitchen-Key": kitchen.MASTER_KEY}}
assert c.post("/api/calendar/ha", json=sent, **keyed).status_code == 200                 # HA on another machine
assert c.post("/api/drives/ha", json={"drives": []}, **guest_json).status_code == 403
assert c.post("/api/drives/ha", json={"drives": []}, **keyed).status_code != 403
for bad in [{"calendars": [{"id": "sam", "events": []}]}, {"calendars": [{"id": "calendar.sam", "events": [{"summary": "x", "start": "soon"}]}]}]:
    assert c.post("/api/calendar/ha", json=bad).status_code == 400
assert len(c.get("/api/calendar").json["calendars"]) == 2                                  # a refused copy changes nothing
from datetime import date as _d
soon = kitchen.calendar_soon(_d(2026, 11, 18))                                           # the line under the clock
assert [(e["when"], e["summary"]) for e in soon] == [("today", "Alex's birthday")] and soon[0]["who"] == "Sam"
assert [(e["when"], e["summary"]) for e in kitchen.calendar_soon(_d(2026, 11, 20))] == [("today", "Dentist"), ("tomorrow", "(no title)")]
assert kitchen.calendar_soon(_d(2026, 11, 22)) == []                                      # the all-day event ends the day before its "end"
save("household.json", {"kids": [{"name": "Mia", "born": "2019-11-19"}, {"name": "", "due": "2026-12-01"}, {"name": "Leo", "born": "2020-02-29"}],
                        "people": [{"name": "Sam", "born": "1991-12-07"}]})
extra = kitchen.household_dates(_d(2026, 11, 16))                                        # Settings' kids and people join the calendar
assert extra["id"] == "kitchen.birthdays" and [(e["summary"], e["start"]) for e in extra["events"]] == [("Mia turns 7", "2026-11-19"), ("Baby due", "2026-12-01"), ("Sam turns 35", "2026-12-07")]
assert kitchen.household_dates(_d(2027, 1, 1))["events"][0] == {"summary": "Leo turns 7", "start": "2027-02-28", "end": "2027-03-01", "all_day": True}   # a 29 February birthday
assert [e["summary"] for e in kitchen.calendar_soon(_d(2026, 11, 18)) if e["when"] == "tomorrow"] == ["Mia turns 7"]
_soon = _d.today() + _td(days=3)   # the birthday calendar only shows the next 62 days from today, so use a birthday near today
save("household.json", {"kids": [], "people": [{"name": "Sam", "born": _soon.replace(year=_soon.year - 35).isoformat()}]})
info = c.get("/api/info").json["calendar"]
assert info["calendars"] == ["calendar.sam", "calendar.alex", "kitchen.birthdays"] and info["ha"] is False     # no HA_URL in the tests: the clock opens nothing
assert c.get("/api/calendar").json["calendars"][-1]["name"] == "Birthdays"
_real_outs_info, kitchen.sound_outputs = kitchen.sound_outputs, lambda: None           # a PC with speakers would still say no
assert c.get("/api/info").json["sound"] is None                                          # no speakers in the tests: no sound button
assert c.post("/api/sound/toggle", json={}).status_code == 503                           # ...and the toggle says so
assert c.post("/api/sound/toggle", json={}, **guest_json).status_code == 403              # only the screen or a master phone
kitchen.sound_outputs = _real_outs_info
save("household.json", {})
assert kitchen.household_dates() is None and len(c.get("/api/calendar").json["calendars"]) == 2
# phone reminders: the evening before (7pm) and an hour before; each sent once, through HA's kitchen-notify webhook
at = lambda s: _dt.fromisoformat(s + _off)
assert kitchen.due_reminders(at("2026-11-19T18:59")) == []
assert [(r[1], r[2], r[3]) for r in kitchen.due_reminders(at("2026-11-19T19:00"))] == [(["Sam"], "Tomorrow", "Dentist at 9:00am")]
assert [(r[1], r[2], r[3]) for r in kitchen.due_reminders(at("2026-11-20T08:00"))] == [(["Sam"], "At 9:00am", "Dentist")]
assert kitchen.due_reminders(at("2026-11-19T22:00")) == [] and kitchen.due_reminders(at("2026-11-20T09:00")) == []   # too late: nothing
sent_to_ha, real_urlopen = [], kitchen.urllib.request.urlopen
class _Done:
    def close(self): pass
kitchen.urllib.request.urlopen = lambda req, timeout=None: sent_to_ha.append((req.full_url, json.loads(req.data))) or _Done()
kitchen.send_reminders(at("2026-11-20T08:00"))                         # no HA: nothing sent
assert sent_to_ha == []
kitchen.HA_URL = "http://ha.test"
kitchen.send_reminders(at("2026-11-20T08:00")); kitchen.send_reminders(at("2026-11-20T08:30"))
assert sent_to_ha == [("http://ha.test/api/webhook/kitchen-notify", {"people": ["Sam"], "title": "At 9:00am", "message": "Dentist"})]   # once
save("household.json", {"kids": [{"name": "Mia", "born": "2019-11-21"}]})
kitchen.send_reminders(at("2026-11-20T19:30"))
assert sent_to_ha[-1][1] == {"people": [], "title": "Tomorrow", "message": "Mia turns 7"}             # birthdays: everyone
kitchen.HA_URL, kitchen.urllib.request.urlopen = "", real_urlopen
# Grocy: the same list, through a stand-in for its API
saved_list = kitchen.load("shopping.json", [])
kitchen.save("shopping.json", [{"id": 1, "item": "Milk", "done": False}])
g_rows = [{"id": 7, "shopping_list_id": 1, "product_id": 3, "note": "", "amount": 4, "done": 0},
          {"id": 9, "shopping_list_id": 2, "product_id": None, "note": "other list", "amount": 1, "done": 0}]
g_down = []
g_product = {"id": 3, "name": "apple", "qu_id_purchase": 2, "product_group_id": "", "shopping_location_id": None}
def fake_grocy(method, path, body=None):
    if method == "GET":
        tables = {"objects/products": [dict(g_product)], "objects/shopping_list": [dict(r) for r in g_rows],
                  "objects/product_groups": [{"id": 1, "name": "fruit & veg"}, {"id": 2, "name": "Snacks"}],
                  "objects/shopping_locations": [{"id": 5, "name": "Aldi"}]}
        return tables[path]
    if g_down:
        raise OSError("down")
    rid = int(path.rsplit("/", 1)[1]) if method != "POST" else None
    if method == "POST":
        g_rows.append({"id": 100 + len(g_rows), "product_id": None, "note": "", **body})
    elif method == "PUT":
        next(r for r in g_rows if r["id"] == rid).update(body)
    else:
        g_rows[:] = [r for r in g_rows if r["id"] != rid]
real_grocy, kitchen.grocy_api = kitchen.grocy_api, fake_grocy
mine = lambda: {i["item"]: (i["done"], i.get("qty")) for i in kitchen.load("shopping.json", [])}
g_down.append(1)                                                     # a failed write must not lose the kitchen's item
for _ in range(2):
    try:
        kitchen.sync_with_grocy()
        raise AssertionError("should have failed")
    except OSError:
        pass
    assert mine() == {"Milk": (False, None), "Apple": (False, 4)}, mine()
g_down.clear()
kitchen.sync_with_grocy()
assert [r["note"] for r in g_rows if r["shopping_list_id"] == 1 and not r["product_id"]] == ["Milk"]
kitchen.sync_with_grocy()
assert len(g_rows) == 3                                              # nothing doubles
g_rows[0]["done"] = 1                                                # ticked in Grocy
kitchen.sync_with_grocy()
assert mine()["Apple"] == (True, 4)
kitchen.save("shopping.json", [i for i in kitchen.load("shopping.json", []) if i["item"] != "Milk"])   # removed here
kitchen.sync_with_grocy()
assert [r["id"] for r in g_rows] == [7, 9]
g_rows.pop(0)                                                        # removed in Grocy
kitchen.sync_with_grocy()
assert mine() == {}
kitchen.save("shopping.json", [{"id": 2, "item": "Apple", "done": False}])
kitchen.sync_with_grocy()
assert g_rows[-1]["product_id"] == 3 and g_rows[-1]["qu_id"] == 2    # linked to the product by name
g_product.update(product_group_id=1, shopping_location_id=5)
kitchen.sync_with_grocy()
d_ = c.get("/api/list").json
assert (d_["items"][0]["aisle"], d_["items"][0]["shop"], d_["shops"]) == ("Fruit & veg", "Aldi", ["Aldi"]), d_   # joins the built-in section
g_product.update(product_group_id=2, shopping_location_id=None)
kitchen.sync_with_grocy()
d_ = c.get("/api/list").json
assert d_["items"][0]["aisle"] == "Snacks" and d_["aisles"][-2:] == ["Snacks", "Other"] and d_["shops"] == [], d_   # a new section; the shop goes
assert c.post("/api/list/2/aisle", json={"aisle": "Pantry"}).status_code == 200
assert c.get("/api/list").json["items"][0]["aisle"] == "Pantry"      # moved by hand beats Grocy's group
kitchen.save("aisles.json", {})
g_recipes, g_writes = [{"id": 1, "name": "Chicken Bibimbap"}], []     # one of Grocy's own, by a card's name
g_pos, g_nest = [], []
g_stock = [{"id": n, "name": name, "qu_id_stock": 9} for n, name in enumerate(
    ["Chicken Stock", "Carrots", "Black Pepper", "Salt", "Olive Oil", "Diced Beef Chuck", "Neutral Oil", "Onions", "Spring Onions"], 300)]
def fake_recipes(method, path, body=None):
    if path == "objects/products":
        return g_stock
    if path.startswith("objects/recipes_nestings"):
        if method == "GET":
            return [dict(r) for r in g_nest]
        if method == "POST":
            g_nest.append({"id": 900 + len(g_writes) + len(g_nest), **body})
            g_writes.append(("NEST", path, body))
            return {"created_object_id": g_nest[-1]["id"]}
        g_nest[:] = [r for r in g_nest if r["id"] != int(path.rsplit("/", 1)[1])]
        return None
    if path.startswith("objects/recipes_pos"):
        if method == "GET":
            return [dict(r) for r in g_pos]
        if method == "POST":
            g_pos.append({"id": 500 + len(g_writes) + len(g_pos), **body})
            g_writes.append(("ROW", path, body))
            return {"created_object_id": g_pos[-1]["id"]}
        g_pos[:] = [r for r in g_pos if r["id"] != int(path.rsplit("/", 1)[1])]
        return None
    if method == "GET":
        return [dict(r) for r in g_recipes]
    g_writes.append((method, path, body))
    if method == "POST":
        g_recipes.append({"id": 100 + len(g_recipes), **body})
        return {"created_object_id": str(g_recipes[-1]["id"])}
kitchen.grocy_api = fake_recipes
kitchen.copy_cards_to_grocy()
made = [b for m, _, b in g_writes if m == "POST"]
assert made and all(b["name"] != "Chicken Bibimbap" and "<h3>Method</h3>" in b["description"] and "<li>" in b["description"] for b in made)
assert all(m in ("POST", "ROW", "NEST") for m, _, _ in g_writes) and g_pos
count = len(g_writes)
kitchen.copy_cards_to_grocy()
assert len(g_writes) == count                                        # unchanged cards aren't sent again
state = kitchen.load("grocy_recipes.json", {})
first = sorted(state)[0]
state[first]["hash"] = "old"
kitchen.save("grocy_recipes.json", state)
mine_rows = state[first]["rows"]
g_pos.append({"id": 9999, "recipe_id": state[first]["id"], "note": "added by hand"})
before_rows, since = len(g_pos), len(g_writes)
kitchen.copy_cards_to_grocy()
assert [w[:2] for w in g_writes[since:] if w[0] == "PUT"] == [("PUT", f"objects/recipes/{state[first]['id']}")]   # its own copy
assert len(g_pos) == before_rows and any(r["id"] == 9999 for r in g_pos)       # our rows replaced, not doubled; hand-made stays
assert not set(mine_rows) & {r["id"] for r in g_pos} or not mine_rows
names_in = lambda line: [p["name"] for p in kitchen.products_in(line, g_stock)]
assert names_in("500ml chicken stock (2 cups)") == ["Chicken Stock"]
assert names_in("2 carrot, sliced") == ["Carrots"] and names_in("Olive oil, salt & pepper") == ["Olive Oil", "Salt", "Black Pepper"]
assert names_in("3 spring onions") == ["Spring Onions"] and names_in("1 onion (or 2 carrots)") == ["Onions"]
assert names_in("2 tbsp vegetable oil") == ["Neutral Oil"] and names_in("1 cup water") == []
linked = kitchen.grocy_ingredients({"ingredients": [{"heading": "Stew"}, "500g diced beef chuck", "salt & pepper"]}, g_stock)
assert [(r["variable_amount"], r["ingredient_group"]) for r in linked] == [("500g", "Stew"), ("as needed", "Stew"), ("as needed", "Stew")], linked
# sections: each but the last is included; one matching another card includes that card
_cards = {"sauce.html": {"title": "Sauce", "serves": "2", "ingredients": ["salt", "onion"], "steps": [{"text": "Stir"}]},
          "bowl.html": {"title": "Bowl", "serves": "4",
                        "ingredients": [{"heading": "Sauce"}, "salt", "onions", {"heading": "Pickle"}, "carrots", {"heading": "Assembly"}, "black pepper"],
                        "steps": [{"heading": "Pickle"}, {"text": "Pickle it"}, {"heading": "Assembly"}, {"text": "Serve"}]}}
_dir = Path(tempfile.mkdtemp())
for _n in _cards:
    (_dir / _n).write_text(_n)
real_dir, real_parse = kitchen.RECIPES, kitchen.parse_card
kitchen.RECIPES, kitchen.parse_card = _dir, lambda page, url: _cards[page]
kitchen.save("grocy_recipes.json", {})
g_recipes[:], g_pos[:], g_nest[:] = [], [], []
kitchen.copy_cards_to_grocy()
by = {r["name"]: r["id"] for r in g_recipes}
assert sorted(by) == ["Bowl", "Bowl: Pickle", "Sauce"], by
assert sorted((int(n["includes_recipe_id"]), n["servings"]) for n in g_nest) == sorted([(by["Sauce"], 2), (by["Bowl: Pickle"], 4)]), g_nest
assert [r["note"] for r in g_pos if int(r["recipe_id"]) == by["Bowl"]] == ["black pepper"]       # only what isn't included
assert "Pickle it" in next(r for r in g_recipes if r["name"] == "Bowl: Pickle")["description"]
bowl_text = next(r for r in g_recipes if r["name"] == "Bowl")["description"]
assert "carrots" not in bowl_text and "black pepper" not in bowl_text and "Serve" in bowl_text   # all linked: method only
g_nest.append({"id": 7000, "recipe_id": by["Bowl"], "includes_recipe_id": 12345, "servings": 1})   # added by hand
since, rows_now = len(g_writes), len(g_pos)
kitchen.copy_cards_to_grocy()
assert len(g_writes) == since and len(g_pos) == rows_now and len(g_nest) == 3              # nothing changes or doubles
_cards["bowl.html"]["ingredients"] = [{"heading": "Pickle"}, "carrots", {"heading": "Assembly"}, "black pepper"]
kitchen.copy_cards_to_grocy()
assert sorted(int(n["includes_recipe_id"]) for n in g_nest) == sorted([by["Bowl: Pickle"], 12345]), g_nest   # sauce gone, hand-made stays
kitchen.RECIPES, kitchen.parse_card = real_dir, real_parse
told = kitchen.grocy_recipe({"title": "Y", "serves": "2", "ingredients": [{"heading": "Sauce"}, "2 carrots", "1 cup water",
                                                                         {"heading": "Top"}, "salt"], "steps": [{"text": "Mix"}]}, g_stock)
assert "water" in told["description"] and "carrots" not in told["description"] and "salt" not in told["description"]
assert "<h4>Sauce</h4>" in told["description"] and "<h4>Top</h4>" not in told["description"] and "Also needed" in told["description"]
all_linked = kitchen.grocy_recipe({"title": "Z", "serves": "", "ingredients": ["salt"], "steps": [{"text": "Mix"}]}, g_stock)
assert "Also needed" not in all_linked["description"] and "<h3>Method</h3>" in all_linked["description"]
# timer alarms: on the screen's HDMI speakers even when another output is picked; the page beeps if that fails
saved_timers, kitchen.timers = dict(kitchen.timers), {}
real_outs, real_run_ = kitchen.sound_outputs, kitchen.subprocess.run
kitchen.sound_outputs = lambda: [{"id": "35", "name": "Built-in Audio Digital Stereo (HDMI)", "default": False},
                                 {"id": "89", "name": "Mac speakers", "default": True}]
kitchen.os.getuid = getattr(kitchen.os, "getuid", lambda: 1000)
calls, broken = [], []
def fake_audio(cmd, **kw):
    calls.append(cmd)
    if broken and cmd[0] == "pw-play":
        raise OSError("no sound")
    return type("R", (), {"stdout": '  * node.name = "alsa_output.hdmi-stereo"'})()
kitchen.subprocess.run = fake_audio
assert kitchen.alarm_step() is False and not calls                                  # no timers: the speakers aren't touched
kitchen.timers[1] = {"id": 1, "name": "Rice", "end": kitchen.time.time() + 60, "alerted": False}
kitchen.alarm_checked = 0
assert kitchen.alarm_step() is False and kitchen.pi_alarm and not any(x[0] == "pw-play" for x in calls)
assert c.get("/api/timers").json["pi_alarm"] is True
kitchen.timers[1]["end"] = 0
assert kitchen.alarm_step() is True
assert calls[-1][:3] == ["pw-play", "--target", "alsa_output.hdmi-stereo"] and ["wpctl", "set-mute", "35", "0"] in calls
assert kitchen.alarm_wav().stat().st_size > 80000
assert not any(x[:2] == ["wpctl", "set-default"] for x in calls)                     # the picked output stays picked
broken.append(1)
kitchen.alarm_step()
assert kitchen.pi_alarm is False                                                     # the page beeps instead
broken.clear()
kitchen.sound_outputs = lambda: None
kitchen.alarm_node = None
kitchen.alarm_step()
assert kitchen.pi_alarm is False
kitchen.sound_outputs, kitchen.subprocess.run, kitchen.timers = real_outs, real_run_, saved_timers
kitchen.pi_alarm, kitchen.alarm_node = False, None
shown = kitchen.grocy_recipe({"title": "X", "serves": "2-3", "ingredients": [{"heading": "Sauce"}, "<script>"], "steps": [{"text": "Mix"}]})
assert shown["base_servings"] == 2 and "<script>" not in shown["description"] and "<h4>Sauce</h4><ul><li>" in shown["description"]
# icons: kept on the kitchen's list, never sent to Grocy, ignored when matching
assert kitchen.no_icons("Bananas 🍌") == "Bananas" and kitchen.no_icons("👩🏽‍🍳 Flour ❤️") == "Flour" and kitchen.no_icons("🍌") == "🍌"
kitchen.grocy_api = fake_grocy
kitchen.save("shopping.json", [{"id": 3, "item": "Apple 🍎", "done": False}, {"id": 4, "item": "Milk 🥛", "done": False}])
kitchen.save("grocy_list.json", {})
g_rows[:] = []
for _ in range(2):
    kitchen.sync_with_grocy()
assert [(r.get("product_id"), r.get("note") or "") for r in g_rows] == [(3, ""), (None, "Milk")], g_rows
assert sorted(mine()) == ["Apple 🍎", "Milk 🥛"]
g_rows[1]["done"] = 1
kitchen.sync_with_grocy()
assert mine()["Milk 🥛"][0] is True
# a note that already has an icon, agreed under its old name: cleaned in Grocy, nothing lost or doubled
g_rows[:] = [{"id": 50, "shopping_list_id": 1, "product_id": None, "note": "Apple 🍎", "amount": 1, "done": 0}]
kitchen.save("shopping.json", [{"id": 3, "item": "Apple 🍎", "done": False}])
kitchen.save("grocy_list.json", {"apple 🍎": False})
for _ in range(2):
    kitchen.sync_with_grocy()
    g_rows[0].setdefault("note", "")
assert len(g_rows) == 1 and g_rows[0]["product_id"] == 3 and g_rows[0]["note"] == "" and list(mine()) == ["Apple 🍎"], (g_rows, mine())
# a linked row: a note that only repeats the name with an icon is cleared, any other note stays
g_rows[:] = [{"id": 60, "shopping_list_id": 1, "product_id": 3, "note": "Apple 🍎", "amount": 1, "done": 0},
             {"id": 61, "shopping_list_id": 1, "product_id": 3, "note": "the red ones 🍎", "amount": 1, "done": 0}]
kitchen.sync_with_grocy()
assert [r["note"] for r in g_rows] == ["", "the red ones 🍎"], g_rows
# adding the same thing with and without an icon keeps one item, with the icon
kitchen.save("shopping.json", [])
for text in ("apple", "Apple 🍎", "apple"):
    assert c.post("/api/list", json={"item": text}).status_code == 200
assert [i["item"] for i in kitchen.load("shopping.json", [])] == ["Apple 🍎"], kitchen.load("shopping.json", [])
# typed items Grocy doesn't know become products; others never do
g_products, g_rows[:] = [{"id": 3, "name": "apple", "qu_id_purchase": 2}], []
def fake_shop(method, path, body=None):
    if path == "objects/products":
        if method == "GET":
            return [dict(p) for p in g_products]
        g_products.append({"id": 200 + len(g_products), **body})
        return {"created_object_id": g_products[-1]["id"]}
    tables = {"objects/product_groups": [{"id": 4, "name": "Dairy & Eggs"}], "objects/shopping_locations": [{"id": 5, "name": "Aldi"}],
              "objects/locations": [{"id": 1, "name": "Fridge"}, {"id": 2, "name": "Pantry"}],
              "objects/quantity_units": [{"id": 8, "name": "Pack"}, {"id": 9, "name": "Piece"}]}
    return tables[path] if path in tables else fake_grocy(method, path, body)
kitchen.grocy_api = fake_shop
kitchen.save("shopping.json", [])
kitchen.save("grocy_list.json", {})
assert c.post("/api/list", json={"item": "milk 🥛, apple", "new_product": True}).status_code == 200
assert c.post("/api/list", json={"item": "not typed"}).status_code == 200
assert c.post("/api/list", json={"ingredients": ["2 sprigs thyme"], "new_product": False}).status_code == 200
for _ in range(2):
    kitchen.sync_with_grocy()
assert [p["name"] for p in g_products] == ["apple", "Milk"], g_products
milk = g_products[1]
assert (milk["product_group_id"], milk["shopping_location_id"], milk["location_id"], milk["qu_id_stock"]) == (4, 5, 1, 9), milk
assert next(r for r in g_rows if r.get("product_id") == milk["id"])["amount"] == 1 and len(g_rows) == 4, g_rows
assert not any(i.get("new_product") for i in kitchen.load("shopping.json", []))
assert c.get("/api/products").json["products"] == ["apple", "Milk"]
kitchen.grocy_api = real_grocy
kitchen.save("shopping.json", saved_list)
save("household.json", {})
save("household.json", {**HOUSE, "people": [{"name": "Sam", "device": "pixel"}, {"name": "Alex", "device": "iphone"}]})
with kitchen.app.test_request_context(environ_base={"REMOTE_ADDR": "192.0.2.1"},
                                      headers={"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"}):
    assert kitchen.who_pressed() == "Alex"
with kitchen.app.test_request_context(environ_base={"REMOTE_ADDR": "192.0.2.1"}, headers={"User-Agent": "curl"}):
    assert kitchen.who_pressed() == "192.0.2.1"                         # no name, no known device: the address
save("cats.json", {"date": time.strftime("%Y-%m-%d"), "fed": {"wet": 1}})   # a record from before "by" existed
assert cat_status()[0]["done"] and " by " not in cat_status()[0]["done"]
# a recipe site can't redirect the Pi's own fetch to something in the house (here: the screen browser's control port)
import http.server, threading, urllib.error
class _Bounce(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(302)
        self.send_header("Location", "http://127.0.0.1:9222/json/list")
        self.end_headers()
    def log_message(self, *a): pass
_srv = http.server.HTTPServer(("127.0.0.1", 0), _Bounce)
threading.Thread(target=_srv.serve_forever, daemon=True).start()
try:
    kitchen.fetch_recipe(f"http://127.0.0.1:{_srv.server_port}/recipe")
    raise AssertionError("followed a redirect to a private address")
except urllib.error.HTTPError as e:
    assert "private" in e.reason
_srv.shutdown()
# the How to page: KITCHEN-101.md as HTML
assert kitchen.md_html("# T\n\n1. Tap **Add**.\n2. `x`\n\n| A | B |\n|---|---|\n| [r](u) | <i> |") == (
    "<h1>T</h1>\n<ol>\n<li>Tap <b>Add</b>.</li>\n<li><code>x</code></li>\n</ol>\n"
    "<table>\n<tr><th>A</th><th>B</th></tr>\n<tr><td>r</td><td>&lt;i&gt;</td></tr>\n</table>")
assert b"<h1>Kitchen 101</h1>" in c.get("/howto").data and b"/howto" in c.get("/").data
guest = {"environ_base": {"REMOTE_ADDR": "192.0.2.9"}, "headers": {"Accept": "application/json"}}
assert c.post("/api/list/clear", **guest).status_code == 403                         # a guest's phone can't
assert c.post("/api/list/1/remove", **guest).status_code == 403
assert c.post("/api/list/ha", json={"items": []}, **guest).status_code == 403
assert c.post("/api/recipe/save", **guest).status_code == 403
assert c.post("/api/recipes", json=new, **guest).status_code == 403
assert c.post("/api/list", json={"item": "milk"}, **guest).status_code == 200          # but can still add to the list
kitchen.MASTERS_ONLY = False                                                         # the default: every phone may
assert c.post("/api/list/clear", **guest).status_code == 200 and b"Photo of a recipe" in c.get("/", **guest).data
assert c.post("/api/list/clear", headers={"Accept": "application/json", "Origin": "https://evil.example"}).status_code == 403  # other sites still can't
kitchen.MASTERS_ONLY = True
assert c.get("/master?key=wrong", **guest).status_code == 403
r = c.get("/master?key=" + kitchen.MASTER_KEY, **guest)
assert r.status_code == 302 and "master=" in r.headers["Set-Cookie"] and "HttpOnly" in r.headers["Set-Cookie"]
assert c.post("/api/list/clear", **guest).status_code == 200                         # the cookie now unlocks it
c.delete_cookie("master")
assert c.post("/api/list/clear", **guest).status_code == 403
assert c.post("/api/list/clear", environ_base=guest["environ_base"],
              headers={"Accept": "application/json", "X-Kitchen-Key": kitchen.MASTER_KEY}).status_code == 200  # MCP
assert c.post("/api/list/clear", headers={"Accept": "application/json", "Origin": "https://evil.example"}).status_code == 403  # a site on the screen
assert c.post("/api/list/clear", headers={"Accept": "application/json", "Origin": "http://localhost"}).status_code == 200    # the screen's own page
phone = {"Accept": "application/json"}
ran = []
real_run, kitchen.subprocess.run = kitchen.subprocess.run, lambda cmd, **kw: ran.append(cmd)
kitchen.os.getuid = getattr(kitchen.os, "getuid", lambda: 1000)                    # Windows test runs
assert c.post("/api/media/play-pause", **guest).json["ok"] and ran[-1] == ["playerctl", "play-pause"]   # anyone can
assert c.post("/api/media/rm", **guest).status_code == 404 and len(ran) == 1
assert c.post("/api/update", **guest).status_code == 403 and len(ran) == 1                 # only masters update
assert b"Update kitchen" not in c.get("/", **guest).data and b"Update kitchen" in c.get("/").data
assert c.post("/api/update", headers={**phone, "X-Kitchen-Key": kitchen.MASTER_KEY}).json["ok"]
assert ran[-1][:2] == ["systemd-run", "--user"]
kitchen.subprocess.run = real_run
real_outs, kitchen.sound_outputs = kitchen.sound_outputs, lambda: [{"id": "59", "name": "Built-in Audio Digital Stereo (HDMI)", "default": True},
                                                                   {"id": "90", "name": "Mac speakers", "default": False}]
kitchen.subprocess.run, ran[:] = lambda cmd, **kw: ran.append(cmd), []
assert b"Use the Mac" in c.get("/").data and kitchen.sound_state()["bluetooth"] is False   # the Mac isn't a Bluetooth speaker
assert c.post("/api/sound/mac", headers=phone).status_code == 200 and ran[0] == ["wpctl", "set-default", "90"]
assert c.post("/api/sound/screen", headers=phone).status_code == 200 and ran[-2] == ["wpctl", "set-default", "59"]
assert c.post("/api/sound/mac", **guest_json).status_code == 403
kitchen.sound_outputs = lambda: []
assert c.post("/api/sound/mac", headers=phone).status_code == 409 and b"Use the Mac" not in c.get("/").data
kitchen.sound_outputs, kitchen.subprocess.run = real_outs, real_run
assert kitchen.youtube_id("https://youtu.be/dQw4w9WgXcQ?si=x") == "dQw4w9WgXcQ"
assert kitchen.youtube_id("https://m.youtube.com/watch?feature=share&v=dQw4w9WgXcQ") == "dQw4w9WgXcQ"
assert kitchen.youtube_id("https://www.youtube.com/shorts/dQw4w9WgXcQ") == "dQw4w9WgXcQ"
assert kitchen.youtube_id("https://example.com/?v=dQw4w9WgXcQ") is None
shown, real_show, real_page = [], kitchen.show_on_screen, kitchen.current_page
kitchen.show_on_screen = shown.append
kitchen.current_page = lambda: kitchen.LOCAL + "/recipe"
assert c.post("/api/send", json={"url": "https://youtu.be/dQw4w9WgXcQ"}).json["ok"]
assert shown == [] and c.get("/api/timers").json["video"] == "dQw4w9WgXcQ"           # recipe stays, video in the corner
assert c.post("/api/video/close", json={}).json["ok"] and c.get("/api/timers").json["video"] is None
assert c.post("/api/send", json={"url": "https://youtu.be/dQw4w9WgXcQ", "original": "1"}).json["ok"] and len(shown) == 1
kitchen.current_page = lambda: "https://www.youtube.com/"
assert c.post("/api/send", json={"url": "https://youtu.be/dQw4w9WgXcQ"}).json["ok"] and len(shown) == 2   # not our page: full screen
kitchen.current_page = lambda: kitchen.HOME_URL
assert c.post("/api/send", json={"url": "https://youtu.be/dQw4w9WgXcQ"}).json["ok"] and len(shown) == 2   # dashboard too
r = c.post("/api/send", json={"text": "Watch this! https://youtu.be/dQw4w9WgXcQ"}, headers={"Accept": "application/json"})
assert r.json["ok"] and "corner" in r.json["message"]                     # HA share: link inside shared text
r = c.post("/api/send", json={"text": ""}, headers={"Accept": "application/json"})
assert r.status_code == 400 and not r.json["ok"] and r.json["message"]   # empty share: HA still gets a message
kitchen.show_on_screen, kitchen.current_page = real_show, real_page
real_cdp, kitchen.cdp = kitchen.cdp, lambda p, m="GET": {"id": "t"} if "/new" in p else []                      # no screen browser in tests
kitchen.show_on_screen(kitchen.HOME_URL)
assert kitchen.video == "dQw4w9WgXcQ"                                    # Home button: the video stays
kitchen.show_on_screen("https://www.taste.com.au/")
assert kitchen.video is None                                             # another site: it goes
kitchen.cdp = real_cdp
from datetime import date
hols = {"2026-04-03": "Good Friday", "2026-04-04": "Easter Eve", "2026-04-05": "Easter Sunday", "2026-04-06": "Easter Monday",
        "2026-06-08": "King's Birthday", "2026-11-03": "Melbourne Cup", "2026-12-25": "Christmas Day",
        "2026-12-28": "Boxing Day", "2026-09-25": "Friday before AFL Grand Final"}
day = lambda iso: kitchen.holiday_info(hols, date.fromisoformat(iso))
assert day("2026-12-25") == {"today": "Christmas Day", "theme": "christmas", "ahead": None, "public": True}
assert day("2026-04-04")["theme"] == "easter" and day("2026-09-25")["theme"] == "footy"
assert day("2026-06-05")["ahead"] == {"day": "Monday", "name": "King's Birthday", "long": True,
                                      "shops": "Shops may keep holiday hours"}            # Friday before: long weekend
assert day("2026-06-06")["ahead"]["day"] == "Monday"                                    # still shows on the weekend
assert day("2026-06-04")["ahead"] is None                                               # Thursday: a workday comes first
assert day("2026-04-02")["ahead"] == {"day": "Tomorrow", "name": "Good Friday", "long": True, "shops": "Most shops closed"}
assert day("2026-11-02")["ahead"] == {"day": "Tomorrow", "name": "Melbourne Cup", "long": False,
                                      "shops": "Shops may keep holiday hours"}            # a lone Tuesday
assert day("2026-10-26") == {"today": None, "theme": None, "ahead": None, "public": False}
assert day("2026-10-31") == {"today": "Halloween", "theme": "halloween", "ahead": None, "public": False}
assert day("2026-12-24")["theme"] == "christmas" and day("2026-12-24")["ahead"]["name"] == "Christmas Day"
assert day("2026-05-10")["today"] == "Mother's Day" and day("2026-05-03")["today"] is None
assert day("2026-09-06")["today"] == "Father's Day" and day("2026-09-13")["today"] is None
assert day("2026-06-08")["theme"] == "king"
assert kitchen.holiday_info({"2026-01-26": "Labour Day"}, date(2026, 1, 26))["theme"] == "holiday"

assert c.post("/api/translate", json={"texts": ["Call Crown"]}).json == {"texts": [None]}   # no DeepL key set
kitchen.DEEPL_API_KEY, real_deepl = "test:fx", kitchen.deepl_translate
kitchen.deepl_translate = lambda texts, html: [{"Call Crown": "Llamar a Crown", "Tap <b>Add</b>": "Toca <b>Add</b>"}[t] + "!" * html for t in texts]
assert c.post("/api/translate", json={"texts": ["Call Crown", "Call Crown"]}).json == {"texts": ["Llamar a Crown"] * 2}
assert c.post("/api/translate", json={"texts": ["Tap <b>Add</b>"], "html": True}).json == {"texts": ["Toca <b>Add</b>!"]}   # How to page
assert kitchen.load("translations.json", {})["Call Crown"] == "Llamar a Crown"   # saved for after a restart
def offline(texts, html): raise OSError("no network")
kitchen.deepl_translate = offline
assert c.post("/api/translate", json={"texts": ["Call Crown", "Buy bread"]}).json == {"texts": ["Llamar a Crown", None]}
kitchen.DEEPL_API_KEY, kitchen.deepl_translate = "", real_deepl
print("ok")

# wish list: ordered by priority (then as added), web links only, shown on the screen and the phone page
assert c.post("/api/wishes", json={"name": "stand mixer", "link": "kitchenaid.com/mixer", "link2": "https://example.com/b",
                                   "price": "$499", "priority": "Low"}).json["ok"]
mixer = c.get("/api/wishes").json["wishes"][0]["id"]
assert c.post("/api/wishes", json={"name": "knife", "priority": "High"}).json["ok"]
assert c.post("/api/wishes", json={"name": "pan"}).json["ok"]                                  # no priority picked: Medium
assert [w["name"] for w in c.get("/api/wishes").json["wishes"]] == ["Knife", "Pan", "Stand Mixer"]
assert c.get("/api/wishes").json["wishes"][2]["links"] == ["https://kitchenaid.com/mixer", "https://example.com/b"]
assert c.post("/api/wishes", json={"name": "x", "link": "javascript:alert(1)"}).status_code == 400
assert c.post("/api/wishes", json={"name": "x", "link": "https://"}).status_code == 400
assert c.post("/api/wishes", json={"name": "  "}).status_code == 400
assert c.post(f"/api/wishes/{mixer}/priority", json={"priority": "High"}).json["ok"]          # same band: added first leads
assert [w["name"] for w in c.get("/api/wishes").json["wishes"]] == ["Stand Mixer", "Knife", "Pan"]
assert c.post(f"/api/wishes/{mixer}/priority", json={"priority": "Urgent"}).status_code == 400
knife = next(w["id"] for w in c.get("/api/wishes").json["wishes"] if w["name"] == "Knife")
assert c.post(f"/api/wishes/{knife}/remove", headers={"Accept": "application/json"}).json["ok"]
assert [w["name"] for w in c.get("/api/wishes").json["wishes"]] == ["Stand Mixer", "Pan"]
assert b'id="wishes"' in c.get("/home").data and b'id="wish-form"' in c.get("/").data and b'id="wish-form"' not in c.get("/home").data
c.post("/api/wishes/%d/remove" % mixer, headers={"Accept": "application/json"})
c.post("/api/wishes/%d/remove" % next(w["id"] for w in c.get("/api/wishes").json["wishes"]), headers={"Accept": "application/json"})
assert c.get("/api/wishes").json["wishes"] == []
assert kitchen.web_link("https://shop.example.com.au/p/bottle-washer?" + "utm=1&" * 80)   # long shop links are kept
assert kitchen.trim_link("https://shop.example/p/x?utm_source=a&id=5&fbclid=zz&ref=ad") == "https://shop.example/p/x?id=5"   # tracking goes, product stays
assert kitchen.trim_link("https://shop.example/p/x?gclid=1&srsltid=2") == "https://shop.example/p/x"                       # all tracking: no ?
assert kitchen.trim_link("https://shop.example/p/x?size=3") == "https://shop.example/p/x?size=3"
assert kitchen.trim_link("https://au.momcozy.com/products/k?variant=4&ot_source=google&ot_cam=2&ot_grp=&gad_source=1&gad_campaignid=3") == "https://au.momcozy.com/products/k?variant=4"   # the momcozy tail
assert kitchen.page_price('<meta property="product:price:amount" content="89.95">') == "$89.95"           # price meta tag
assert kitchen.page_price('<meta content="12" property="og:price:amount" />') == "$12"                   # content first
assert kitchen.page_price('<script type="application/ld+json">{"offers": {"price": "49.00", "priceCurrency": "AUD"}}</script>') == "$49.00"
assert kitchen.page_price("<p>No price here</p>") == ""                                                  # nothing listed: no price
_real_fetch, kitchen.fetch_page = kitchen.fetch_page, lambda url: '<meta property="product:price:amount" content="35">'
assert c.post("/api/wishes", json={"name": "bottle washer", "link": "https://shop.example/p/w?utm_source=x"}).json["ok"]
_w = next(w for w in c.get("/api/wishes").json["wishes"] if w["name"] == "Bottle Washer")
assert (_w["price"], _w["links"]) == ("$35", ["https://shop.example/p/w"]), _w   # no price typed: read from the link, tracking gone
assert c.post("/api/wishes", json={"name": "x", "link": "https://shop.example/p/w", "price": "$9"}).json["ok"]
assert [w["price"] for w in c.get("/api/wishes").json["wishes"] if w["name"] == "X"] == ["$9"]   # typed price is kept
kitchen.fetch_page = lambda url: "<title>Pram | Shop</title>"
assert c.post("/api/wishes", json={"name": "", "link": "https://shop.example/p/pram"}).json["ok"]        # no name: the page's title
assert [w["name"] for w in c.get("/api/wishes").json["wishes"] if w["links"] == ["https://shop.example/p/pram"]] == ["Pram | Shop"]
kitchen.fetch_page = lambda url: ""                                                                       # page can't be read: the site's name
assert c.post("/api/wishes", json={"link": "https://shop.example/p/cot"}).json["ok"]
assert [w["name"] for w in c.get("/api/wishes").json["wishes"] if w["links"] == ["https://shop.example/p/cot"]] == [kitchen.site_of("https://shop.example/p/cot")]
assert [w["check"] for w in c.get("/api/wishes").json["wishes"] if w["links"] == ["https://shop.example/p/cot"]] == [True]   # nothing readable: flagged to check later
assert [w["check"] for w in c.get("/api/wishes").json["wishes"] if w["links"] == ["https://shop.example/p/pram"]] == [True]   # a title but no price: flagged
assert [w["check"] for w in c.get("/api/wishes").json["wishes"] if w["name"] == "Bottle Washer"] == [False]                 # price read from the page: not flagged
assert c.post("/api/wishes/link", json={"url": "https://shop.example/p/link"}).json["ok"]                                   # the send box, page unreadable
assert [w["check"] for w in c.get("/api/wishes").json["wishes"] if w["links"] == ["https://shop.example/p/link"]] == [True]
assert c.post("/api/wishes", json={"name": "", "link": ""}).status_code == 400                             # neither name nor link
kitchen.fetch_page = _real_fetch
_x = next(w["id"] for w in c.get("/api/wishes").json["wishes"] if w["name"] == "X")
assert c.post(f"/api/wishes/{_x}/edit", json={"name": "lamp", "link": "shop.example/lamp?utm_source=z", "price": "$25"}).json["ok"]
assert [(w["name"], w["links"], w["price"]) for w in c.get("/api/wishes").json["wishes"] if w["id"] == _x] == [("Lamp", ["https://shop.example/lamp"], "$25")]   # saved, tracking gone
assert c.post(f"/api/wishes/{_x}/edit", json={"name": "Lamp", "link": "https://shop.example/lamp"}).json["ok"]
assert [w["check"] for w in c.get("/api/wishes").json["wishes"] if w["id"] == _x] == [True]    # no price again: flagged
assert c.post(f"/api/wishes/{_x}/edit", json={"name": "Lamp", "link": "https://shop.example/lamp", "price": "$25"}).json["ok"]
assert [w["check"] for w in c.get("/api/wishes").json["wishes"] if w["id"] == _x] == [False]   # a price clears the flag
assert c.post(f"/api/wishes/{_x}/edit", json={"name": "", "link": "https://shop.example/lamp"}).status_code == 400   # a name is needed
assert c.post(f"/api/wishes/{_x}/edit", json={"name": "Lamp", "link": "javascript:x"}).status_code == 400
assert [kitchen.section_of(n) for n in ("Pram", "Bottle Washer", "Lamp", "Tyest", "Blue Bike")] == ["Baby", "Baby", "Home", "Other", "Outdoors"]
assert c.post(f"/api/wishes/{_x}/section", json={"section": "Kitchen"}).json["ok"]
assert [w["section"] for w in c.get("/api/wishes").json["wishes"] if w["id"] == _x] == ["Kitchen"]
assert c.post(f"/api/wishes/{_x}/section", json={"section": "Garage"}).status_code == 400
assert c.get("/api/wishes").json["sections"][-1] == "Other"
assert c.post("/api/wishes/link", json={"text": "no link here"}).status_code == 400       # sent link: needs a web address
assert c.post("/api/wishes/link", json={"text": "http://192.168.0.1/x"}).status_code == 400   # ...not a device in the house

# every screen and phone page closes the tags it opens (a stray </div> once pushed the whole list out of its panel)
from html.parser import HTMLParser as _HP
class _Tags(_HP):
    def __init__(self):
        super().__init__(); self.stack, self.bad = [], []
    def handle_starttag(self, t, a):
        if t in ("div", "section", "ul", "main", "nav", "aside"): self.stack.append(t)
    def handle_endtag(self, t):
        if t in ("div", "section", "ul", "main", "nav", "aside"):
            if self.stack and self.stack[-1] == t: self.stack.pop()
            else: self.bad.append(t)
for _page in ("/home", "/settings", "/"):
    _t = _Tags(); _t.feed(c.get(_page).data.decode())
    assert not _t.bad and not _t.stack, (_page, _t.bad, _t.stack)
print("pages balance")

# phone page: +1 min on a running timer, and the "on the screen" bar (no screen browser here, so "off")
from app import timers
c.post("/api/timers", json={"minutes": 5, "name": "Pasta"})
tid, before = max(timers), timers[max(timers)]["end"]
assert c.post(f"/api/timers/{tid}/add", json={}).json["ok"] and abs(timers[tid]["end"] - before - 60) < 1
timers[tid]["end"] = 0
assert c.post(f"/api/timers/{tid}/add", json={}).status_code == 404   # a finished timer isn't extended
timers.pop(tid)
assert c.get("/api/screen").json == {"kind": "off", "title": ""}
print("phone page ok")
