"""Australian measures for our cards: °F, pounds, US cups and US words to Australian ones. Pure text; no Flask."""
import re

NUM = r"(\d+\s+\d+/\d+|\d+/\d+|\d*[½¼¾⅓⅔]|\d+(?:\.\d+)?)"


FRACS = {"½": 1 / 2, "¼": 1 / 4, "¾": 3 / 4, "⅓": 1 / 3, "⅔": 2 / 3}


METRIC_NOTE = r"(?:\s*\(\s*[\d.,/ ]+\s*(?:g|kg|ml|l|°?\s*C)\s*\))?"   # "8 oz (225g)": drop the site's own conversion


AU_WORDS = {"cornstarch": "cornflour", "scallions": "spring onions", "scallion": "spring onion",
            "green onions": "spring onions", "green onion": "spring onion", "cilantro": "coriander",
            "shrimp": "prawns", "heavy whipping cream": "thickened cream", "heavy cream": "thickened cream",
            "all-purpose flour": "plain flour", "self-rising flour": "self-raising flour", "baking soda": "bicarb soda",
            "powdered sugar": "icing sugar", "confectioners' sugar": "icing sugar", "superfine sugar": "caster sugar",
            "bell peppers": "capsicums", "bell pepper": "capsicum", "arugula": "rocket", "skillet": "frying pan",
            "ground beef": "beef mince", "ground pork": "pork mince", "ground chicken": "chicken mince",
            "ground lamb": "lamb mince", "ground turkey": "turkey mince", "plastic wrap": "cling wrap", "kosher salt": "salt flakes", "aluminum foil": "foil", "broil": "grill"}


AU_WORDS_RE = re.compile(r"\b(" + "|".join(map(re.escape, AU_WORDS)) + r")\b", re.I)


def num(s):
    """'1 1/2', '1½', '0.5' -> a float."""
    s = s.strip()
    if s[-1] in FRACS:
        return float(s[:-1] or 0) + FRACS[s[-1]]
    return sum(float(a) / float(b or 1) for a, _, b in (p.partition("/") for p in s.split()))


def grams(g):
    return f"{round(g / 50) * 50 / 1000:g}kg" if g >= 1000 else f"{round(g / 5) * 5 if g >= 20 else round(g)}g"


def millilitres(ml):
    return f"{round(ml / 50) * 50 / 1000:g}L" if ml >= 1000 else f"{round(ml / 5) * 5 if ml >= 20 else round(ml * 2) / 2:g}ml"


def au_measure(ml):
    """Millilitres as Australian spoons and cups: tsp 5ml, tbsp 20ml, cup 250ml."""
    if ml >= 60:
        n, f, sym = min(((n, f, sym) for n in range(11) for f, sym in
                         ((0, ""), (1 / 4, "¼"), (1 / 3, "⅓"), (1 / 2, "½"), (2 / 3, "⅔"), (3 / 4, "¾")) if n + f),
                        key=lambda c: abs((c[0] + c[1]) * 250 - ml))
        return f"{n or ''}{sym} cup{'s' if n + f > 1 else ''}"
    if ml < 5:
        return "½ tsp" if ml >= 2 else "¼ tsp"
    tbsp, tsp = divmod(round(ml / 5), 4)
    if not tbsp:
        return f"{tsp} tsp"
    return f"{tbsp}½ tbsp" if tsp == 2 else f"{tbsp} tbsp + {tsp} tsp" if tsp else f"{tbsp} tbsp"


def aussie(text):
    """°F, pounds and ounces to metric, and US names to Australian ones."""
    text = re.sub(r"(°C)\s*\(\s*\d{2,3}\s*°?\s*F\s*\)", r"\1", text)   # "180°C (350°F)": keep the °C
    text = re.sub(r"(\d{2,3})\s*(?:°|º|degrees)?\s*F(?:ahrenheit)?\b" + METRIC_NOTE,
                  lambda m: f"{round((int(m.group(1)) - 32) * 5 / 9 / 10) * 10}°C", text)
    text = re.sub(NUM + r"\s*fl\.?\s*oz\b\.?" + METRIC_NOTE, lambda m: millilitres(num(m.group(1)) * 30), text)
    text = re.sub(NUM + r"[\s-]*(lbs?|pounds?|oz|ounces?)\b\.?" + METRIC_NOTE,
                  lambda m: grams(num(m.group(1)) * (28.35 if m.group(2).lower().startswith("o") else 453.6)), text)
    return AU_WORDS_RE.sub(au_word, text)


def au_word(m):
    word = AU_WORDS[m.group().lower()]
    return word[0].upper() + word[1:] if m.group()[0].isupper() else word


def au_ingredient(line, us):
    """'2 tbsp soy sauce' -> '30ml soy sauce (1½ tbsp)'. US and UK sites use a 15ml tbsp and 240ml cup."""
    m = re.match(NUM + r"\s*(cups?|tablespoons?|tbsps?|tbs|teaspoons?|tsps?)\.?\s+(?:of\s+)?(?:\([^()]*\)\s*)?(.+)", line, re.I)
    if not m:
        return line
    unit = m.group(2).lower()
    size = 5 if unit.startswith(("tea", "ts")) else (240 if us else 250) if unit.startswith("c") else 15 if us else 20
    ml = num(m.group(1)) * size
    return f"{millilitres(ml)} {m.group(3)} ({au_measure(ml)})"
