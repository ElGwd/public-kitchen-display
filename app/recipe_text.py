"""Recipe text: reading steps, times and ingredients out of a recipe page. Pure text in, data out; no Flask."""
import html
import re


def find_recipe(node):
    if isinstance(node, list):
        for n in node:
            if r := find_recipe(n):
                return r
    elif isinstance(node, dict):
        t = node.get("@type")
        if "Recipe" in (t if isinstance(t, list) else [t]):
            return node
        for v in node.values():
            if isinstance(v, (list, dict)) and (r := find_recipe(v)):
                return r
    return None


def clean(text):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(str(text)))).strip()


NUM = r"\d+(?:\.\d+)?(?:\s*[½¼¾])?|[½¼¾]"   # 2, 1.5, 2½, ½


STEP_TIME_RE = re.compile(rf"({NUM})(?:\s*(?:-|–|to|or)\s*({NUM}))?\s*(hours?|hrs?|minutes?|mins?)\b"
                          r"(?:,?\s*(?:and\s+)?(\d+)\s*(?:minutes?|mins?)\b)?", re.I)


FRACTIONS = {"½": .5, "¼": .25, "¾": .75}


def number(s):
    s = s.replace(" ", "")
    frac = FRACTIONS.get(s[-1], 0)
    return (float(s[:-1] or 0) if frac else float(s)) + frac


def step_minutes(text):
    """'Simmer for 10-15 minutes' -> 15, '1.5 hours' -> 90, '1 hr 30 min' -> 90. The first time mentioned, or None."""
    m = STEP_TIME_RE.search(text)
    if not m:
        return None
    n = number(m.group(2) or m.group(1))
    if m.group(3).lower().startswith("h"):
        n = n * 60 + int(m.group(4) or 0)
    return round(n) or None   # "½ min" isn't worth a timer


def flatten_steps(node, out):
    if isinstance(node, str):
        for line in node.split("\n"):
            if line := clean(line):
                out.append({"text": line, "minutes": step_minutes(line)})
    elif isinstance(node, list):
        for n in node:
            flatten_steps(n, out)
    elif isinstance(node, dict):
        if "itemListElement" in node:  # HowToSection
            if node.get("name"):
                out.append({"heading": clean(node["name"])})
            flatten_steps(node["itemListElement"], out)
        else:                           # HowToStep
            flatten_steps(node.get("text") or node.get("name") or "", out)
    return out


def duration(iso):
    """'PT1H30M' -> '1 hr 30 min'."""
    m = re.fullmatch(r"P(?:\d+D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:\d+S)?", str(iso or ""))
    if not m or not (m.group(1) or m.group(2)):
        return None
    h, mins = int(m.group(1) or 0), int(m.group(2) or 0)
    return " ".join(p for p in (f"{h} hr" if h else "", f"{mins} min" if mins else "") if p)


def first(x):
    if isinstance(x, list):
        x = x[0] if x else None
    if isinstance(x, dict):
        x = x.get("url")
    return x


def wprm_list(kind, page_html):
    """WP Recipe Maker ingredients or instructions in page order, group names as {"heading"}."""
    out = []
    for group, item in re.findall(rf'class="[^"]*wprm-recipe-{kind}-group-name[^"]*"[^>]*>(.*?)</h\d>'
                                  rf'|<li[^>]*class="wprm-recipe-{kind}"[^>]*>(.*?)</li>', page_html, re.S):
        if clean(group):
            out.append({"heading": clean(group)})
        elif clean(item):
            out.append(clean(item))
    return out


def grab(pattern, text):
    m = re.search(pattern, text, re.S)
    return clean(m.group(1)) if m else ""


def method_steps(text):
    """A card's method is one paragraph: one step per sentence, short sentences joined to the one before."""
    steps = []
    for sentence in re.split(r"(?<=[.!?])\s+(?=[A-Z])", text):
        if steps and len(sentence) < 25 and not step_minutes(sentence):
            steps[-1]["text"] += " " + sentence
        else:
            steps.append({"text": sentence})
    for s in steps:
        s["minutes"] = step_minutes(s["text"])
    return steps


def grab_raw(pattern, text):
    m = re.search(pattern, text, re.S)
    return m.group(1) if m else ""
