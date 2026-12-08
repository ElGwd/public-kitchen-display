"""MCP server so an AI app (e.g. Claude Desktop) can use the kitchen display.

Runs on your computer, not the Pi, and talks to the Pi's web API over your home Wi-Fi.
Setup: README.md in this folder.
"""
import json
import os
import urllib.parse
import urllib.request

try:
    from mcp.server.mcpserver import MCPServer          # mcp 2.x
except ImportError:
    from mcp.server.fastmcp import FastMCP as MCPServer  # mcp 1.x

KITCHEN = os.environ.get("KITCHEN_URL", "http://kitchen.local").rstrip("/")
KEY = os.environ.get("KITCHEN_KEY", "")   # the Pi's master key, needed to save recipe cards
mcp = MCPServer("kitchen")


def call(path, data=None):
    body = None if data is None else json.dumps(data).encode()
    req = urllib.request.Request(KITCHEN + path, data=body, method="GET" if data is None else "POST",
                                 headers={"Content-Type": "application/json", "Accept": "application/json",
                                          "X-Kitchen-Key": KEY})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:   # the app answers errors with a JSON message too
        try:
            return json.loads(e.read() or b"{}") or {"ok": False, "message": str(e)}
        except ValueError:                # Flask's own HTML error pages (not found, server error)
            return {"ok": False, "message": str(e)}


@mcp.tool()
def show_on_kitchen_screen(url: str) -> str:
    """Show a web page on the kitchen screen. Recipe pages open in step-by-step recipe mode."""
    return call("/api/send", {"url": url})["message"]


@mcp.tool()
def list_our_recipes() -> list:
    """List the household's own recipe cards (title, time, serves, url)."""
    return call("/api/recipes")["recipes"]


@mcp.tool()
def cook_our_recipe(title: str) -> str:
    """Open one of our own recipe cards in recipe mode, by (part of) its title, e.g. "karaage"."""
    cards = [c for c in call("/api/recipes")["recipes"] if title.lower() in c["title"].lower()]
    if len(cards) != 1:
        return f"Found {len(cards)} matching recipes: {[c['title'] for c in cards] or 'none'}. Be more specific."
    return call("/api/send", {"url": cards[0]["url"]})["message"]


@mcp.tool()
def save_recipe_card(title: str, parts: list[dict], tips: list[dict] = [], meat: str = "", carb: str = "",
                     serves: int = 2, subtitle: str = "", replace: bool = False) -> dict:
    """Save a recipe (from a dish name, a photo, a web page or the chat) as one of our recipe cards on the kitchen
    screen. The screen builds the card in the house style; send only the recipe.

    parts: usually one {"label": "Dinner", "time": "25 min", "dish": "what's on the plate", "ingredients": [...],
    "method": "..."}. Use several parts only for things made separately (marinade, sauce, pickle); put the main
    part last. Labels are 1-2 words, 14 characters at most.
    A sauce or base worth reusing is its own card: save it first (meat "Sauces"), then use it in a dish with the part
    {"use": "nuoc-cham", "label": "Dressing"} (the card's file name from its url, without .html). The screen puts
    that card's ingredients and steps in the part's place.
    ingredients: one string each, metric first (g, kg, ml, L), Australian household measure in brackets
    (tsp 5ml, tbsp 20ml, cup 250ml): "40ml soy sauce (2 tbsp)", "15ml fish sauce (3 tsp)". Oven temperatures in
    °C, Australian names (cornflour, beef mince, capsicum, coriander, spring onion).
    method: one paragraph, one action per sentence, each sentence starting with a capital letter (each becomes a
    step on screen). Write times as "6-8 min" to get a timer button, but not for quick jobs (say "30 seconds").
    Put warnings in the step they belong to, and give meat a doneness cue ("cooked through with no pink").
    tips: up to 3 {"label": "Tip", "text": "..."}. meat: Chicken, Beef, Pork, Lamb, Fish, Salmon, Prawn, Tofu or
    Other. carb: Rice, Pasta, Noodles, Potato, Bread or Other. Scale to serve 2 unless asked otherwise.
    Returns the steps as the screen reads them: check each reads on its own and has the right timer."""
    return call("/api/recipes", {"title": title, "parts": parts, "tips": tips, "meat": meat, "carb": carb,
                                 "serves": serves, "subtitle": subtitle, "replace": replace})


@mcp.tool()
def start_kitchen_timer(minutes: float, name: str = "") -> str:
    """Start a timer on the kitchen screen. It beeps and flashes when done."""
    return call("/api/timers", {"minutes": minutes, "name": name})["message"]


@mcp.tool()
def list_kitchen_timers() -> list:
    """Timers running on the kitchen screen, with seconds remaining."""
    return call("/api/timers")["timers"]


@mcp.tool()
def add_to_shopping_list(items: str) -> str:
    """Add items to the shared shopping list. Separate several with commas: "milk, eggs, bread"."""
    return call("/api/list", {"item": items})["message"]


@mcp.tool()
def get_shopping_list() -> list:
    """The shopping list. Items with done=true are already ticked off."""
    return call("/api/list")["items"]


@mcp.tool()
def kitchen_screen_home() -> str:
    """Put the kitchen screen back on its dashboard."""
    return call("/api/home", {})["message"]


if __name__ == "__main__":
    mcp.run()
