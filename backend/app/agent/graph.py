"""LangGraph agent. detect -> route -> tools -> draft -> verify -> answer, with up to 2 retries.

The rule engine makes every number. The language model (NVIDIA Nemotron, only when a key is set)
writes sentences from tool results; verify rejects any number that is not in those results.
Without a key, fixed templates write the answer, so it works offline.
"""
import json
import re
import unicodedata
from typing import Any, TypedDict

from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph

from app import data
from app.agent.retriever import get_retriever
from app.config import get_settings
from app.rules import engine

MAX_RETRY = 2
BN = re.compile(r"[ঀ-৿]")
NUM = re.compile(r"\d+(?:\.\d+)?")
BN_DIGITS = "০১২৩৪৫৬৭৮৯"
RULE_SOURCE = {"name": "AgroOrbit rule engine (sample scores)", "url": ""}
RULE_SOURCE_BN = {"name": "অ্যাগ্রোঅরবিট নিয়ম ইঞ্জিন (নমুনা স্কোর)", "url": ""}
NASA_SOURCE = {"name": "NASA POWER, 25.07 N 91.40 E, 1995-2024", "url": "https://power.larc.nasa.gov/"}

ROUTES = [
    ("leaf", r"\b(leaf|leaves|spots?|diseased?|blight)\b|\byellow(ing)?\s+(leaf|leaves)|\b(dag|rog|holud pata|pata holud)\b|দাগ|রোগ|হলুদ পাতা|পাতা হলুদ"),  # পাতা alone also means "page"
    # Whole words only: "grain" and "training" are not about rain, "graph" is not about pH, "because" is not Aus rice.
    ("rain", r"\b(rain(s|y|fall|ing|ed)?|droughts?|dry|drier|drying|brishti|bristi|khora)\b|বৃষ্টি|খরা"),
    ("plant_now", r"(\bnow\b|this month|\bnext\b|\bekhon\b|\bei mash|এখন|এই মাস|এরপর)[^?]*(plant|sow|grow|crop|lagab|lagai|lagan|chash|লাগা|বুন|চাষ|ফসল)"
                  r"|(plant|sow|grow|crop|lagab|lagai|লাগা|বুন|চাষ|ফসল)[^?]*(\bnow\b|this month|\bnext\b|\bekhon\b|এখন|এই মাস|এরপর)"),
    ("water", r"\b(water(s|ing|ed|logg\w*)?|irrigat\w*|pani(r|te)?|sech)\b|পানি|সেচ"),
    ("soil", r"\b(soils?\b|ph(?=\d)|ph\b|mati(r|te)?\b)|মাটি"),
    ("source", r"\b(sources?|data|nasa)\b|তথ্য|উৎস"),
    ("ranking", r"why|first|best|rank|compare|current|score|\b(keno|prothom|valo|bhalo|shera|sera)\b|কেন|প্রথম|ভালো|সেরা|স্কোর"),
    ("guide", r"\b(when|season\w*|plant\w*|sow\w*|grow\w*|crops?|mung\w*|mustard|boro|aman|aus|wheat|flood\w*|dhan|kokhon|lagabo|lagai|gom|shorisha|sorisha|bonna|mug)\b|কখন|মৌসুম|ফসল|লাগা|বন্যা"),
]


# The rain test only goes one way. A question about more rain must not get the answer for less rain.
MORE_RAIN = unicodedata.normalize("NFC",
    r"\b(more|extra|heavier|heavy|too much|excess|beshi)\s+(rain|brishti|bristi)|\brain(fall|s)?\s+(\w+\s+){0,3}(increas|rises?\b|goes up|heavier)"
    r"|\bbri?sh?ti\s+(\S+\s+){0,2}(beshi|bare)\b|(বেশি|অতিরিক্ত|ভারী)\s+বৃষ্টি|বৃষ্টি\S*\s+(\S+\s+){0,2}(বেশি|বাড়)")


class State(TypedDict, total=False):
    question: str
    language: str
    weights: list[float]
    plot: dict | None
    route: str
    tools: list[dict]
    sources: list[dict]
    draft: str
    used_llm: bool
    checks: list[dict]
    retries: int
    feedback: str
    answer: str
    verified: bool


def to_ascii(s: str) -> str:
    return "".join(str(BN_DIGITS.index(c)) if c in BN_DIGITS else c for c in s)


def bn_num(x: Any) -> str:
    return "".join(BN_DIGITS[int(c)] if c.isdigit() else c for c in str(x))


# --- nodes ------------------------------------------------------------------------------------

def bn_share(text: str) -> float:
    """Share of the letters (Latin or Bangla) that are Bangla. Bangla digits (০-৯) are not letters."""
    letters = re.findall(r"[A-Za-z]|[\u0980-\u09E5\u09F0-\u09FF]", text)
    return sum(1 for c in letters if BN.match(c)) / max(1, len(letters))


# Common Banglish words that never appear in an English question: a Latin question with one of them answers in Bangla.
BANGLISH_WORDS = r"\b(kokhon|lagabo|lagai|lagate|ekhon|keno|kemon|koto|amar|korbo|korte|hobe|kothay|dhan|bhalo|valo|prothom|brishti|jomi|pani|mati)\b"


def detect(state: State) -> State:
    # Bangla letters or Banglish words in the question win over the page; else the page (keeps Banglish on the Bangla page); else English.
    lang = "bn" if bn_share(state["question"]) > 0.5 or re.search(BANGLISH_WORDS, state["question"].lower()) else state.get("language") or "en"
    return {"language": lang, "retries": 0, "tools": [], "sources": [], "checks": []}


def route(state: State) -> State:
    q = to_ascii(state["question"].lower())
    if not any(state["weights"]):
        return {"route": "no_weights"}
    for name, pat in ROUTES:
        if re.search(pat, q):
            return {"route": name}
    return {"route": "unknown"}


BANGLISH = {"boro": "বোরো", "aman": "আমন", "aus": "আউশ", "mug": "মুগডাল মুগডালে", "mung": "মুগডাল মুগডালে", "shorisha": "সরিষা",
            "sorisha": "সরিষা", "gom": "গম", "dhan": "ধান", "kokhon": "কখন", "lagabo": "লাগানো", "bonna": "বন্যা",
            "pani": "পানি", "sech": "সেচ", "mati": "মাটি"}
MONTHS_EN = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
MONTHS_BN = ["জানুয়ারি", "ফেব্রুয়ারি", "মার্চ", "এপ্রিল", "মে", "জুন", "জুলাই", "আগস্ট", "সেপ্টেম্বর", "অক্টোবর", "নভেম্বর", "ডিসেম্বর"]
CROP_WORDS = {"boro": r"\bboro\b|বোরো", "aman": r"\baman\b|আমন", "aus": r"\baus\b|আউশ",
              "mustard": r"\b(mustard|shorisha|sorisha)\b|সরিষা", "mung": r"\b(mung|mungbean|mug)\b|মুগ",
              "wheat": r"\b(wheat|gom)\b|গম"}
CAN_ANSWER = ("what to plant now, crop seasons, less rain, water, soil, the ranking and data sources",
              "এখন কী লাগাবেন, ফসলের মৌসুম, কম বৃষ্টি, পানি, মাটি, ক্রম ও তথ্যের উৎস")


def _day(iso: str, bn: bool) -> str:
    _, mo, d = (int(x) for x in iso.split("-"))
    return f"{bn_num(d)} {MONTHS_BN[mo - 1]}" if bn else f"{d} {MONTHS_EN[mo - 1]}"


def _ranked(weights, drop=0):
    rows = []
    for r in data.ROTATIONS:
        rows.append(dict(id=r["id"], name_en=r["name_en"], name_bn=r["name_bn"],
                         score=round(engine.score(r["scores"], weights), 1),
                         after=round(engine.after(r["scores"], r["loss"], weights, drop), 1),
                         loss=r["loss"][drop], water=r["scores"][1], soil=r["scores"][2]))
    return sorted(rows, key=lambda x: -x["after"])


def tools(state: State) -> State:
    """Calls the rule engine and the retriever. Never invents numbers."""
    r, w, q = state["route"], state["weights"], to_ascii(state["question"].lower())
    calls, sources = [], []
    rule_src = RULE_SOURCE_BN if state["language"] == "bn" else RULE_SOURCE
    if r in ("ranking", "rain", "water"):
        drop = 0
        if r == "rain":
            m = re.search(r"(\d+)\s*(%|percent|শতাংশ)", q)
            drop = int(m.group(1)) if m else 20
        if r == "rain" and re.search(MORE_RAIN, unicodedata.normalize("NFC", q)):
            calls.append({"tool": "rain_test", "error": "more_rain", "tested": list(data.DROPS[1:])})
        elif drop not in data.DROPS:
            calls.append({"tool": "rain_test", "error": "untested_drop", "asked": drop, "tested": list(data.DROPS[1:])})
        else:
            rows = _ranked(w, drop)
            calls.append({"tool": "rank_rotations", "drop": drop, "rotations": rows, "method": "sample"})
        sources.append(rule_src)
    if r == "soil":
        plot = state.get("plot")
        if plot and plot.get("soil"):
            res = engine.rotation_rule(["aman", "mung", "boro"], plot["land_type"], plot["irrigation"], engine.Soil(**plot["soil"]))
            calls.append({"tool": "soil_check", "plot": plot["name_en"], "soil": plot["soil"],
                          "checks": [c for cr in res["crops"] for c in cr["checks"] if c["name"] == "soil"]})
            sources.append(rule_src)
        else:
            calls.append({"tool": "soil_check", "error": "no_confirmed_report"})
    if r == "plant_now":
        plot = state.get("plot") or {}
        soil = engine.Soil(**plot["soil"]) if plot.get("soil") else None
        today = engine.today_dhaka()
        named = [k for k, pat in CROP_WORDS.items() if re.search(pat, q)]
        calls.append({"tool": "plant_now", "today": today.isoformat(), "slot": engine.slot_of(today), "months_ahead": 4,
                      "plot": plot.get("name_en"), "plot_bn": plot.get("name_bn"),
                      "only": named[0] if len(named) == 1 else None,  # one crop named: answer for that crop only
                      "crops": engine.next_crops(plot.get("land_type", "medium-high"), plot.get("irrigation", False), soil, today)})
        sources.append(rule_src)
    if r == "source":
        calls.append({"tool": "data_sources", "climate": NASA_SOURCE["name"], "samples": "rotation scores and plots"})
        sources.append(NASA_SOURCE)
    if r in ("guide", "soil", "water"):  # "unknown" gets the plain don't-know answer, not a loosely matched guide
        query = state["question"]
        if state["language"] == "bn" and bn_share(query) < 0.5:  # Banglish: add the Bangla words so Bangla guides match
            query += " " + " ".join(b for w, b in BANGLISH.items() if re.search(rf"\b{w}\b", q))
        elif re.search(r"\b(mug|mung)\b", q):  # Banglish mung on the English page: match the mungbean paragraph
            query += " mungbean pulse"
        docs = get_retriever().invoke(query)
        lang = state["language"]
        docs = sorted(docs, key=lambda d: d.metadata["language"] != lang)[:2]
        if docs:
            calls.append({"tool": "guide_search", "chunks": [{"text": d.page_content, "source": d.metadata["source_name"]} for d in docs]})
            for d in docs:
                s = {"name": d.metadata["source_name"], "url": d.metadata["source_url"]}
                if s not in sources:
                    sources.append(s)
    if r in ("guide", "water") and not calls:  # nothing found: the plain don't-know answer, not a failed check
        return {"tools": calls, "sources": sources, "route": "unknown"}
    return {"tools": calls, "sources": sources}


def template(state: State) -> str:
    """Fixed sentences built only from tool results. Used without a key, and as the safe fallback."""
    bn = state["language"] == "bn"
    n = bn_num if bn else str
    pick = lambda en, b: b if bn else en
    name = lambda x: x["name_bn"] if bn else x["name_en"]
    t = {c["tool"]: c for c in state["tools"]}
    r = state["route"]
    if r == "leaf":
        return pick("I can't diagnose leaf spots or disease from a chat message. Use the photo check on the Crop health page, "
                    "and show the leaves to your agriculture officer before you treat anything.",
                    "চ্যাট থেকে পাতার দাগ বা রোগ নির্ণয় করা যায় না। ফসলের স্বাস্থ্য পাতায় ছবি দিয়ে যাচাই করুন, "
                    "আর কোনো চিকিৎসার আগে পাতা আপনার কৃষি কর্মকর্তাকে দেখান।")
    if r == "plant_now" and "plant_now" in t:
        pn = t["plant_now"]
        crops = pn["crops"]
        cname = lambda c: c["name_bn"] if bn else c["name_en"]
        where = (pn.get("plot_bn") or pn["plot"]) if bn else pn["plot"]
        head = pick(f"Today is {_day(pn['today'], False)}" + (f". On {where}:" if where else ". With no plot chosen:"),
                    f"আজ {_day(pn['today'], True)}" + (f"। {where}:" if where else "। কোনো জমি বাছাই করা নেই:"))
        tail = pick("Simplified calendar. Confirm dates with your agriculture officer.", "সরলীকৃত ক্যালেন্ডার। তারিখ আপনার কৃষি কর্মকর্তার কাছে নিশ্চিত করুন।")
        if pn.get("only"):
            c = next(x for x in crops if x["crop"] == pn["only"])
            when = (pick(f"{cname(c)} can be planted now, until {_day(c['closes'], False)}.", f"{cname(c)} এখন লাগানো যায়, {_day(c['closes'], True)} পর্যন্ত।")
                    if c["open_now"] else pick(f"{cname(c)} can be planted from {_day(c['opens'], False)}.", f"{cname(c)} {_day(c['opens'], True)} থেকে লাগানো যায়।"))
            if c["status"] == "refused":
                why = " ".join(pick(k["reason_en"], bn_num(k["reason_bn"])) for k in c["checks"][:3] if k["passed"] is False)
                verdict = pick(f"It is refused on this plot: {why}", f"এই জমিতে এটি বাতিল: {why}")
            elif c["status"] == "risky":
                k = next(k for k in c["checks"] if k["name"] == "water")
                verdict = pick(f"It is risky here: {k['reason_en']}", f"এখানে এটি ঝুঁকিপূর্ণ: {bn_num(k['reason_bn'])}")
            else:
                verdict = pick("It is allowed on this plot.", "এই জমিতে এটি অনুমোদিত।")
            return " ".join((head, when, verdict, tail))
        soon = [c for c in crops if c["status"] != "refused" and c["slot"] - pn["slot"] <= 8]
        parts = []
        for c in soon:
            when = (pick(f"{cname(c)} can be planted now, until {_day(c['closes'], False)}", f"{cname(c)} এখন লাগানো যায়, {_day(c['closes'], True)} পর্যন্ত")
                    if c["open_now"] else pick(f"{cname(c)} from {_day(c['opens'], False)}", f"{cname(c)} {_day(c['opens'], True)} থেকে"))
            if c["status"] == "risky":
                why = next(k for k in c["checks"] if k["name"] == "water")
                when += pick(f" (risky: {why['reason_en'].rstrip('.')})", f" (ঝুঁকিপূর্ণ: {bn_num(why['reason_bn'].rstrip('।'))})")
            parts.append(when)
        body = pick("; ".join(parts) + "." if parts else "No allowed crop opens in the next 4 months.",
                    "; ".join(parts) + "।" if parts else "আগামী ৪ মাসে কোনো অনুমোদিত ফসল নেই।")
        refused = [c for c in crops if c["status"] == "refused"]  # same list as the Planner panel
        no = " ".join(pick(f"Not {cname(c)}: {k['reason_en']}", f"{cname(c)} নয়: {bn_num(k['reason_bn'])}")
                      for c in refused for k in c["checks"][:3] if k["passed"] is False)
        return " ".join(x for x in (head, body, no, tail) if x)
    if r == "no_weights":
        return pick("Every priority is at zero. Raise at least one slider on the Compare page.",
                    "সব অগ্রাধিকার শূন্য। তুলনা পাতায় অন্তত একটি স্লাইডার বাড়ান।")
    if t.get("rain_test", {}).get("error") == "more_rain":
        return pick("I can only test less rain: 10, 20, 30 or 40%. I can't test more rain or a flood yet.",
                    "আমি শুধু কম বৃষ্টি পরীক্ষা করতে পারি: ১০, ২০, ৩০ বা ৪০%। বেশি বৃষ্টি বা বন্যা এখনও পরীক্ষা করতে পারি না।")
    if "rain_test" in t:
        return pick("I can test 10, 20, 30 or 40% less rain.", "আমি ১০, ২০, ৩০ বা ৪০% কম বৃষ্টি পরীক্ষা করতে পারি।")
    if r == "rain" and "rank_rotations" in t:
        rows, d = t["rank_rotations"]["rotations"], t["rank_rotations"]["drop"]
        best, worst = rows[0], max(rows, key=lambda x: x["loss"])
        return pick(f"With {d}% less rain, {name(best)} ranks first at {best['after']}. {name(worst)} loses the most, {worst['loss']} points. These are sample scores.",
                    f"বৃষ্টি {n(d)}% কমলে {name(best)} প্রথম, স্কোর {n(best['after'])}। {name(worst)} সবচেয়ে বেশি হারায়, {n(worst['loss'])} পয়েন্ট। এগুলো নমুনা স্কোর।")
    if r == "water" and "rank_rotations" in t:
        rows = t["rank_rotations"]["rotations"]
        best = max(rows, key=lambda x: x["water"])
        now = next(x for x in rows if x["id"] == "now")
        return pick(f"{name(best)} has the best water score, {best['water']}. Your current rotation has {now['water']}. These are sample scores.",
                    f"{name(best)}-এর পানির স্কোর সবচেয়ে ভালো, {n(best['water'])}। বর্তমান চক্রের {n(now['water'])}। এগুলো নমুনা স্কোর।")
    if r == "ranking" and "rank_rotations" in t:
        rows = t["rank_rotations"]["rotations"]
        top, now = rows[0], next(x for x in rows if x["id"] == "now")
        return pick(f"{name(top)} ranks first at {top['score']}. Your current rotation has {now['score']}. On soil it is {top['soil']} against {now['soil']}, and on water {top['water']} against {now['water']}. These are sample scores.",
                    f"{name(top)} প্রথম, স্কোর {n(top['score'])}। বর্তমান চক্রের {n(now['score'])}। মাটিতে {n(top['soil'])} বনাম {n(now['soil'])}, পানিতে {n(top['water'])} বনাম {n(now['water'])}। এগুলো নমুনা স্কোর।")
    if r == "soil" and t.get("soil_check", {}).get("checks"):
        c = t["soil_check"]["checks"]
        bad = [x for x in c if x["passed"] is False]
        lines = [x["reason_bn" if bn else "reason_en"] for x in (bad or c[:1])]
        return " ".join(lines)
    if r == "soil" and "soil_check" in t and "guide_search" not in t:
        return pick("There is no confirmed soil report for this plot. Add one on the Fields page first.",
                    "এই জমির নিশ্চিত মাটি পরীক্ষার রিপোর্ট নেই। আগে জমি পাতায় একটি যোগ করুন।")
    if r == "source":
        return pick("The climate record is NASA POWER, 1995 to 2024. Rotation scores and field details are sample values.",
                    "জলবায়ুর রেকর্ড নাসা পাওয়ার, ১৯৯৫ থেকে ২০২৪। রোটেশনের স্কোর ও জমির তথ্য নমুনা মান।")
    if "guide_search" in t:
        chunk = t["guide_search"]["chunks"][0]
        return pick(f"From \"{chunk['source']}\": {chunk['text']}", f"\"{chunk['source']}\" থেকে: {chunk['text']}")
    return pick(f"I don't have information on that yet. I can answer about {CAN_ANSWER[0]}.",
                f"এ বিষয়ে এখনও আমার কাছে তথ্য নেই। আমি উত্তর দিতে পারি: {CAN_ANSWER[1]}।")


SYSTEM = """You are AgroOrbit's farm assistant. Answer the farmer's question in {lang}, in at most four short sentences.
Use ONLY the facts in TOOL RESULTS. Do not add any number that is not in them. Do not give a score of your own.
If the scores are marked sample, say they are sample scores. If the tool results do not answer the question, say so.
Never write the words "tool results" or "rule engine" in your answer.
{feedback}"""


def get_llm():
    s = get_settings()
    if not s.has_llm:
        return None
    from langchain_nvidia_ai_endpoints import ChatNVIDIA
    # Reasoning off: with it on, the hidden reasoning used up the token budget and cut answers short.
    return ChatNVIDIA(model=s.nvidia_chat_model, api_key=s.nvidia_api_key, temperature=0.1, max_tokens=500,
                      model_kwargs={"chat_template_kwargs": {"enable_thinking": False}})


def draft(state: State, config: RunnableConfig) -> State:
    llm = (config.get("configurable") or {}).get("llm", "auto")
    if llm == "auto":
        llm = get_llm()
    if llm is None or state["route"] in ("no_weights", "leaf", "plant_now", "unknown") or any("error" in c for c in state["tools"]) and state["route"] != "soil":
        return {"draft": template(state), "used_llm": False}
    lang = "Bangla (Bengali script, Bangla digits are fine)" if state["language"] == "bn" else "English"
    fb = f"Your last answer failed a check: {state['feedback']}. Fix it." if state.get("feedback") else ""
    msgs = [("system", SYSTEM.format(lang=lang, feedback=fb)),
            ("human", f"QUESTION: {state['question']}\n\nTOOL RESULTS:\n{json.dumps(_one_language(state['tools'], state['language']), ensure_ascii=False)}")]
    try:
        text = llm.invoke(msgs).content
        text = text if isinstance(text, str) else str(text)
        return {"draft": text.strip(), "used_llm": True}
    except Exception as e:  # network or quota problem: keep answering with the template
        return {"draft": template(state), "used_llm": False, "feedback": f"model call failed: {type(e).__name__}"}


def _one_language(x, lang):
    """Drops the other language's names, so a Bangla answer does not repeat "(Rotation A)"."""
    drop = "name_en" if lang == "bn" else "name_bn"
    if isinstance(x, dict):
        return {k: _one_language(v, lang) for k, v in x.items() if k != drop}
    return [_one_language(v, lang) for v in x] if isinstance(x, list) else x


def allowed_numbers(state: State) -> set[float]:
    blob = to_ascii(json.dumps(state["tools"], ensure_ascii=False) + " " + state["question"])
    blob += " " + " ".join(s["name"] for s in state["sources"])
    vals = {float(x) for x in NUM.findall(blob)}
    return vals | {round(v) for v in vals} | {round(v, 1) for v in vals}


def verify(state: State) -> State:
    text = to_ascii(state["draft"])
    allowed = allowed_numbers(state)
    stray = [x for x in NUM.findall(text) if not any(abs(float(x) - a) < 0.051 for a in allowed)]
    share = bn_share(state["draft"])
    lang_ok = share > 0.5 if state["language"] == "bn" else share < 0.2  # against the language detect() chose
    needs_source = state["route"] not in ("no_weights", "unknown", "leaf") and not any("error" in c for c in state["tools"])
    checks = [
        {"name": "numbers_from_tools", "passed": not stray, "detail": f"not in tool results: {stray}" if stray else "ok"},
        {"name": "source_present", "passed": bool(state["sources"]) or not needs_source, "detail": f"{len(state['sources'])} sources"},
        {"name": "language_matches", "passed": lang_ok, "detail": state["language"]},
    ]
    ok = all(c["passed"] for c in checks)
    fb = "; ".join(f"{c['name']}: {c['detail']}" for c in checks if not c["passed"])
    return {"checks": state["checks"] + [{"attempt": state["retries"] + 1, "results": checks}], "verified": ok,
            "feedback": fb, "retries": state["retries"] + (0 if ok else 1)}


def after_verify(state: State) -> str:
    if state["verified"] or state["retries"] > MAX_RETRY:
        return "answer"
    return "tools"


def answer(state: State) -> State:
    if state["verified"]:
        return {"answer": state["draft"]}
    bn = state["language"] == "bn"
    note = "এআই উত্তরটি যাচাই করা যায়নি, তাই নির্দিষ্ট উত্তর দেখানো হলো:" if bn else "The AI answer could not be checked, so here is the fixed answer:"
    return {"answer": f"{note} {template(state)}", "used_llm": False}


def build_graph():
    g = StateGraph(State)
    for name, fn in (("detect", detect), ("route", route), ("tools", tools), ("draft", draft), ("verify", verify), ("answer", answer)):
        g.add_node(name, fn)
    g.add_edge(START, "detect")
    g.add_edge("detect", "route")
    g.add_edge("route", "tools")
    g.add_edge("tools", "draft")
    g.add_edge("draft", "verify")
    g.add_conditional_edges("verify", after_verify, {"answer": "answer", "tools": "tools"})
    g.add_edge("answer", END)
    return g.compile()


GRAPH = build_graph()


def ask(question: str, weights: list[float], language: str | None = None, plot: dict | None = None, llm: Any = "auto") -> State:
    return GRAPH.invoke({"question": question, "weights": weights, "language": language, "plot": plot},
                        config={"configurable": {"llm": llm}, "run_name": "agroorbit-agent", "recursion_limit": 30})
