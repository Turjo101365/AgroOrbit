"""LangGraph agent. detect -> route -> tools -> draft -> verify -> answer, with up to 2 retries.

The rule engine makes every number. The language model (NVIDIA Nemotron, only when a key is set)
writes sentences from tool results; verify rejects any number that is not in those results.
Without a key, fixed templates write the answer, so it works offline.
"""
import json
import re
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
    ("rain", r"rain|drought|dry|বৃষ্টি|খরা"),
    ("water", r"water|irrigat|পানি|সেচ"),
    ("soil", r"soil|ph\b|মাটি"),
    ("source", r"source|data|nasa|তথ্য|উৎস"),
    ("ranking", r"why|first|best|rank|compare|current|score|কেন|প্রথম|ভালো|সেরা|স্কোর"),
    ("guide", r"when|season|plant|sow|grow|crop|mung|mustard|boro|aman|aus|wheat|flood|কখন|মৌসুম|ফসল|লাগা|বন্যা"),
]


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


def detect(state: State) -> State:
    # Bangla letters in the question win over the page; else the page (keeps Banglish on the Bangla page); else English.
    lang = "bn" if bn_share(state["question"]) > 0.5 else state.get("language") or "en"
    return {"language": lang, "retries": 0, "tools": [], "sources": [], "checks": []}


def route(state: State) -> State:
    q = to_ascii(state["question"].lower())
    if not any(state["weights"]):
        return {"route": "no_weights"}
    for name, pat in ROUTES:
        if re.search(pat, q):
            return {"route": name}
    return {"route": "unknown"}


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
        if drop not in data.DROPS:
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
    if r == "source":
        calls.append({"tool": "data_sources", "climate": NASA_SOURCE["name"], "samples": "rotation scores and plots"})
        sources.append(NASA_SOURCE)
    if r in ("guide", "soil", "unknown", "water"):
        docs = get_retriever().invoke(state["question"])
        lang = state["language"]
        docs = sorted(docs, key=lambda d: d.metadata["language"] != lang)[:2]
        if docs:
            calls.append({"tool": "guide_search", "chunks": [{"text": d.page_content, "source": d.metadata["source_name"]} for d in docs]})
            for d in docs:
                s = {"name": d.metadata["source_name"], "url": d.metadata["source_url"]}
                if s not in sources:
                    sources.append(s)
    return {"tools": calls, "sources": sources}


def template(state: State) -> str:
    """Fixed sentences built only from tool results. Used without a key, and as the safe fallback."""
    bn = state["language"] == "bn"
    n = bn_num if bn else str
    pick = lambda en, b: b if bn else en
    name = lambda x: x["name_bn"] if bn else x["name_en"]
    t = {c["tool"]: c for c in state["tools"]}
    r = state["route"]
    if r == "no_weights":
        return pick("Every priority is at zero. Raise at least one slider on the Compare page.",
                    "সব অগ্রাধিকার শূন্য। তুলনা পাতায় অন্তত একটি স্লাইডার বাড়ান।")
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
    return pick("I can answer about the ranking, water, less rain, soil, crop seasons and data sources. I found no guide for this question.",
                "আমি ক্রম, পানি, কম বৃষ্টি, মাটি, ফসলের মৌসুম ও তথ্যের উৎস নিয়ে উত্তর দিতে পারি। এই প্রশ্নের কোনো নির্দেশিকা পাইনি।")


SYSTEM = """You are AgroOrbit's farm assistant. Answer the farmer's question in {lang}, in at most four short sentences.
Use ONLY the facts in TOOL RESULTS. Do not add any number that is not in them. Do not give a score of your own.
If the scores are marked sample, say they are sample scores. If the tool results do not answer the question, say so.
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
    if llm is None or state["route"] in ("no_weights",) or any("error" in c for c in state["tools"]) and state["route"] != "soil":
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
    needs_source = state["route"] not in ("no_weights", "unknown") and not any("error" in c for c in state["tools"])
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
    note = "আমি উত্তরটি যাচাই করতে পারিনি। নিয়ম ইঞ্জিনের ফলাফল:" if bn else "I could not check the AI answer. Rule engine results:"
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
