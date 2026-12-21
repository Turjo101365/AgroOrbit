from datetime import date

import pytest

from app.rules import engine


@pytest.mark.parametrize("d,slot", [
    (date(2026, 7, 1), 0), (date(2026, 7, 15), 0), (date(2026, 7, 16), 1), (date(2026, 12, 15), 10),
    (date(2026, 12, 21), 11), (date(2026, 12, 31), 11), (date(2027, 1, 1), 12), (date(2027, 2, 28), 15),
    (date(2027, 6, 30), 23),
])
def test_slot_of(d, slot):
    assert engine.slot_of(d) == slot


def test_slot_dates_month_and_year_ends():
    today = date(2026, 12, 21)
    assert engine.slot_dates(11, today) == (date(2026, 12, 16), date(2026, 12, 31))
    assert engine.slot_dates(12, today) == (date(2027, 1, 1), date(2027, 1, 15))
    assert engine.slot_dates(15, today) == (date(2027, 2, 16), date(2027, 2, 28))
    assert engine.slot_dates(15, date(2027, 12, 1)) == (date(2028, 2, 16), date(2028, 2, 29))  # leap year
    assert engine.slot_dates(23, date(2027, 6, 30)) == (date(2027, 6, 16), date(2027, 6, 30))
    assert engine.slot_dates(25, today) == (date(2027, 7, 16), date(2027, 7, 31))  # next crop year


def by_crop(rows):
    return {r["crop"]: r for r in rows}


def test_canal_plot_on_21_december():
    rows = engine.next_crops("medium-low", True, None, date(2026, 12, 21))
    assert [r["slot"] for r in rows] == sorted(r["slot"] for r in rows)
    c = by_crop(rows)
    assert c["wheat"]["open_now"] and c["wheat"]["closes"] == "2026-12-31" and c["wheat"]["allowed"]
    assert c["boro"]["opens"] == "2027-01-16" and c["boro"]["allowed"] and not c["boro"]["open_now"]
    assert c["mung"]["opens"] == "2027-03-01" and c["mung"]["allowed"]


def test_east_plot_on_21_december():
    c = by_crop(engine.next_crops("low", False, None, date(2026, 12, 21)))
    assert c["wheat"]["open_now"] and c["wheat"]["allowed"]
    assert c["mung"]["allowed"]
    assert not c["boro"]["allowed"] and any(k["name"] == "water" and k["passed"] is False for k in c["boro"]["checks"])
    assert not c["aman"]["allowed"] and any(k["name"] == "land" and k["passed"] is False for k in c["aman"]["checks"])
    assert all(k["reason_bn"] for r in c.values() for k in r["checks"])
    assert c["wheat"]["status"] == "risky" and "71%" in next(k["reason_en"] for k in c["wheat"]["checks"] if k["name"] == "water")
    assert c["boro"]["status"] == "refused" and c["aman"]["status"] == "refused"


def test_irrigated_plot_is_never_risky():
    rows = engine.next_crops("medium-low", True, None, date(2026, 12, 21))
    assert {r["status"] for r in rows} == {"allowed"}


def test_window_rolls_over_year_end():
    c = by_crop(engine.next_crops("medium-high", False, None, date(2027, 1, 1)))
    assert c["wheat"]["opens"] == "2027-11-16" and not c["wheat"]["open_now"]  # this season's window has closed


def test_crops_next_api(client, monkeypatch):
    monkeypatch.setattr(engine, "today_dhaka", lambda: date(2026, 12, 21))
    r = client.get("/crops/next?plot_id=4").json()
    assert r["today"] == "2026-12-21" and r["slot"] == 11 and r["plot"]["name_en"] == "East plot"
    assert by_crop(r["crops"])["wheat"]["open_now"]
    assert client.get("/crops/next?plot_id=999").status_code == 404


# --- chat -------------------------------------------------------------------------------------

from app.agent import graph  # noqa: E402

W = [1, 1, 1, 1, 1]
EAST = {"name_en": "East plot", "name_bn": "পূর্ব জমি", "land_type": "low", "irrigation": False, "soil": None}
CANAL = {"name_en": "Canal plot", "name_bn": "খালের জমি", "land_type": "medium-low", "irrigation": True, "soil": None}
BANNED = ("tool results", "rule engine results", "নিয়ম ইঞ্জিনের ফলাফল")


@pytest.fixture
def dec21(monkeypatch):
    monkeypatch.setattr(engine, "today_dhaka", lambda: date(2026, 12, 21))


@pytest.mark.parametrize("q,lang", [("What should I plant now?", "en"), ("What can I grow this month?", "en"),
                                    ("এখন কী লাগাব?", "bn"), ("ekhon ki lagabo?", "bn"), ("ei mashe ki chash korbo?", "bn")])
def test_plant_now_uses_the_calendar_not_the_model(dec21, q, lang):
    class Boom:
        def invoke(self, _):
            raise AssertionError("the model must not write this answer")
    s = graph.ask(q, W, lang, EAST, llm=Boom())
    assert s["route"] == "plant_now" and s["verified"] and not s["used_llm"]
    a = s["answer"]
    assert ("২১ ডিসেম্বর" if lang == "bn" else "21 December") in a
    assert ("ঝুঁকিপূর্ণ" if lang == "bn" else "risky") in a and ("৫৮%" if lang == "bn" else "58%") in a


def test_plant_now_canal(dec21):
    a = graph.ask("What should I plant now?", W, "en", CANAL, llm=None)["answer"]
    assert "Wheat can be planted now, until 31 December" in a and "Boro rice from 16 January" in a and "Mungbean from 1 March" in a
    assert "risky" not in a and "Not " not in a


@pytest.mark.parametrize("q,lang", [("আমার ধানের পাতায় দাগ", "bn"), ("My rice leaves are yellow", "en"),
                                    ("dhaner patay dag", "bn"), ("What disease is this?", "en")])
def test_leaf_questions_point_to_photo_check(q, lang):
    s = graph.ask(q, W, lang, EAST, llm=None)
    assert s["route"] == "leaf" and s["verified"]
    assert ("ফসলের স্বাস্থ্য" if lang == "bn" else "Crop health") in s["answer"]
    assert not any(w in s["answer"].lower() for w in ("dose", "spray", "ml", "gram", "মাত্রা"))


def test_unknown_says_so_and_lists_topics():
    a = graph.ask("Tell me about tractors", W, "en", None, llm=None)["answer"]
    assert a.startswith("I don't have information on that yet") and "what to plant now" in a


def test_banglish_boro_question_gets_bangla_guide_with_flash_flood():
    a = graph.ask("boro dhan kokhon lagabo?", W, "bn", EAST, llm=None)["answer"]
    assert "জানুয়ারি" in a and "আকস্মিক বন্যা" in a


def test_no_internal_words_in_answers(dec21):
    for q in ("What should I plant now?", "Tell me about tractors", "বৃষ্টি ২০% কমলে কী হবে?", "আমার ধানের পাতায় দাগ"):
        a = graph.ask(q, W, "bn" if graph.bn_share(q) > 0.5 else "en", EAST, llm=None)["answer"].lower()
        assert not any(b in a for b in BANNED)
    assert not any(b in graph.answer({"verified": False, "language": "bn", "route": "unknown", "tools": []})["answer"] for b in BANNED)


def test_unknown_never_calls_the_model():
    class Boom:
        def invoke(self, _):
            raise AssertionError("the model must not answer an unmatched question")
    s = graph.ask("How do I fix my tractor?", W, "en", EAST, llm=Boom())
    assert not s["used_llm"] and s["answer"].startswith("I don't have information on that yet")


@pytest.mark.parametrize("q,route", [("When to sow yellow mustard?", "guide"), ("dhan kokhon lagabo?", "guide"), ("gom kokhon?", "guide"),
                                     ("My rice leaves are yellow", "leaf"), ("What if rain drops 20%?", "rain"),
                                     ("When should I plant mungbean?", "guide")])
def test_routes_after_review(q, route):
    assert graph.ask(q, W, "bn" if "kokhon" in q else "en", EAST, llm=None)["route"] == route


def test_no_crop_soon_still_verifies(monkeypatch):
    monkeypatch.setattr(engine, "today_dhaka", lambda: date(2026, 12, 21))
    monkeypatch.setattr(engine, "next_crops", lambda *a: [])
    s = graph.ask("What should I plant now?", W, "en", EAST, llm=None)
    assert s["verified"] and "next 4 months" in s["answer"]


@pytest.mark.parametrize("q,lang,route", [
    ("তুলনা পাতায় কী দেখায়?", "bn", "unknown"), ("What is the best crop now?", "en", "plant_now"),
    ("What crop should I plant next?", "en", "plant_now"), ("If rain drops 20% next year, which crop?", "en", "rain"),
    ("Why is Rotation A first?", "en", "ranking"), ("আমার ধানের পাতায় দাগ", "bn", "leaf")])
def test_routes_after_adversarial_review(dec21, q, lang, route):
    assert graph.ask(q, W, lang, EAST, llm=None)["route"] == route


def test_empty_guide_search_is_a_plain_dont_know():
    s = graph.ask("What can I sow?", W, "en", EAST, llm=None)
    assert s["verified"] and s["answer"].startswith("I don't have information on that yet")


def test_chat_lists_every_refused_crop_like_the_panel(dec21):
    a = graph.ask("What should I plant now?", W, "en", EAST, llm=None)["answer"]
    assert "Not Boro rice" in a and "Not Aman rice" in a


@pytest.mark.parametrize("q,lang,want,not_in", [
    ("Can I plant boro now?", "en", ["Boro rice can be planted from 16 January.", "It is refused on this plot:", "58%"], ["Wheat", "Mungbean"]),
    ("Can I plant wheat now?", "en", ["Wheat can be planted now, until 31 December.", "It is risky here:", "71%"], ["Boro", "Aman"]),
    ("এখন কি বোরো লাগাতে পারি?", "bn", ["বোরো ধান ১৬ জানুয়ারি থেকে লাগানো যায়।", "এই জমিতে এটি বাতিল:", "৫৮%"], ["গম", "মুগডাল"]),
])
def test_one_crop_now_answers_for_that_crop_only(dec21, q, lang, want, not_in):
    s = graph.ask(q, W, lang, EAST, llm=None)
    assert s["route"] == "plant_now" and s["verified"] and not s["used_llm"]
    assert all(w in s["answer"] for w in want), s["answer"]
    assert not any(w in s["answer"] for w in not_in), s["answer"]


def test_one_crop_allowed_on_canal(dec21):
    a = graph.ask("Can I plant mustard now?", W, "en", CANAL, llm=None)["answer"]
    assert "Mustard" in a and "It is allowed on this plot." in a and "Wheat" not in a


@pytest.mark.parametrize("q,lang", [("mug kokhon lagabo", "bn"), ("মুগডাল কখন লাগাব?", "bn"), ("mug kokhon lagabo", "en")])
def test_mung_questions_get_the_mungbean_guide(q, lang):
    s = graph.ask(q, W, lang, EAST, llm=None)
    assert s["route"] == "guide"
    a = s["answer"]
    assert "মুগডাল" in a, a  # Banglish answers in Bangla on any page
    assert "বন্যা" not in a.split("মুগডাল")[0] and "flood" not in a.lower().split("mungbean")[0], a


@pytest.mark.parametrize("q,lang,route,frag", [
    ("What should I plant now?", "en", "plant_now", "Not Boro rice"),
    ("এখন কী লাগাব?", "bn", "plant_now", "বোরো ধান নয়"),
    ("বৃষ্টি ২০% কমলে কী হবে?", "bn", "rain", "২০%"),
    ("বৃষ্টি ২০% কমলে কোন চক্র সবচেয়ে ভালো?", "bn", "rain", "২০%"),
    ("Why is this one first?", "en", "ranking", "ranks first"),
    ("boro dhan kokhon lagabo?", "bn", "guide", "বোরো"),
    ("আমার ধানের পাতায় দাগ", "bn", "leaf", "ফসলের স্বাস্থ্য"),
])
def test_existing_questions_keep_route_and_answer(dec21, q, lang, route, frag):
    s = graph.ask(q, W, lang, EAST, llm=None)
    assert s["route"] == route and frag in s["answer"], s["answer"]


def test_banglish_gom_now_answers_for_wheat_only(dec21):
    a = graph.ask("ekhon ki gom lagabo?", W, "bn", EAST, llm=None)["answer"]
    assert "গম এখন লাগানো যায়, ৩১ ডিসেম্বর পর্যন্ত।" in a and "ঝুঁকিপূর্ণ" in a and "বোরো" not in a


def test_two_crops_keep_the_full_list(dec21):
    a = graph.ask("Can I plant boro or wheat now?", W, "en", EAST, llm=None)["answer"]
    assert "Mungbean from 1 March" in a and "Not Boro rice" in a


@pytest.mark.parametrize("lang", ["bn", "en"])
def test_mung_dal_gets_the_mungbean_guide(lang):
    a = graph.ask("mung dal kokhon lagabo", W, lang, EAST, llm=None)["answer"]
    assert "মুগডাল ডালজাতীয় ফসল" in a, a  # the mungbean paragraph, not the flood one; Banglish answers in Bangla on any page


def test_data_source_keeps_route():
    s = graph.ask("What is the data source?", W, "en", EAST, llm=None)
    assert s["route"] == "source" and "NASA POWER" in s["answer"]


@pytest.mark.parametrize("q", ["boro dhan kokhon lagabo?", "boro dhan kokhon lagabo"])
@pytest.mark.parametrize("page", ["en", "bn"])
def test_banglish_answers_in_bangla_on_any_page(q, page):
    s = graph.ask(q, W, page, EAST, llm=None)
    assert s["language"] == "bn" and s["route"] == "guide" and "বোরো ধান জানুয়ারি থেকে" in s["answer"], s["answer"]


@pytest.mark.parametrize("q", ["What should I plant now?", "Why is this one first?", "What is the data source?", "When should I plant mungbean?"])
def test_english_questions_stay_english(q):
    assert graph.ask(q, W, "en", EAST, llm=None)["language"] == "en"
