"""Which language an answer is in: Bangla when the question is mainly Bangla letters, else the page language,
else English. Checked for the template answers (llm=None) and for the language model (a stand-in for Nemotron)."""
import re

import pytest

from app.agent import graph

W = [25, 20, 25, 20, 10]
BN_Q = "রোটেশন ক কেন প্রথম?"
EN_Q = "Why is Rotation A first?"
BANGLISH_Q = "Rotation A keno prothom?"
EN_WITH_BN_CROP_Q = "When should I plant আমন after Boro?"

CASES = [  # (question, page language, expected answer language)
    (BN_Q, "en", "bn"),                # 1
    (BN_Q, "bn", "bn"),                # 2
    (EN_Q, "en", "en"),                # 3
    (BANGLISH_Q, "bn", "bn"),          # 4
    (EN_WITH_BN_CROP_Q, "en", "en"),   # 5
    (EN_Q, None, "en"),                # 6: no page language sent
    (BN_Q, None, "bn"),                # 6: no page language, Bangla letters still win
]


class PromptLanguageLLM:
    """Answers in whichever language the system prompt asks for, as Nemotron would."""

    def invoke(self, msgs):
        self.system = msgs[0][1]
        text = "রোটেশন ক প্রথম।" if "Bangla" in self.system.split("\n")[0] else "Rotation A comes first."
        return type("Msg", (), {"content": text})()


def bn_share(text):
    letters = re.findall(r"[A-Za-z]|[ঀ-৿]", text)
    return sum(1 for c in letters if graph.BN.match(c)) / max(1, len(letters))


def language_check(state):
    return next(c for c in state["checks"][-1]["results"] if c["name"] == "language_matches")


TEMPLATE_CASES = CASES  # the Banglish gap is closed: unmatched questions now get a plain answer in the page's language


def test_banglish_on_bangla_page_is_answered_in_bangla_language():
    """The language decision itself is right for case 4, with or without a model."""
    assert graph.ask(BANGLISH_Q, W, language="bn", llm=None)["language"] == "bn"


@pytest.mark.parametrize("question,page,want", TEMPLATE_CASES)
def test_template_answer_language(question, page, want):
    s = graph.ask(question, W, language=page, llm=None)
    assert s["language"] == want
    assert (bn_share(s["answer"]) > 0.5) == (want == "bn")
    assert language_check(s)["passed"] and language_check(s)["detail"] == want


@pytest.mark.parametrize("question,page,want", CASES)
def test_model_answer_language(question, page, want):
    llm = PromptLanguageLLM()
    s = graph.ask(question, W, language=page, llm=llm)
    assert s["language"] == want and s["used_llm"]
    assert ("Bangla" in llm.system.split("\n")[0]) == (want == "bn")
    assert language_check(s)["passed"]


def test_same_language_check_uses_the_question_not_the_page():
    """A Bangla question on the English page answered in English must fail the check."""
    class EnglishOnly:
        def invoke(self, _msgs):
            return type("Msg", (), {"content": "Rotation A comes first."})()
    s = graph.ask(BN_Q, W, language="en", llm=EnglishOnly())
    assert not language_check(s)["passed"]


@pytest.mark.parametrize("question,page,want", [
    ("১২৩৪৫ rain?", "en", "en"),   # Bangla digits are not letters
    ("৮২.৬?", "en", "en"),         # no letters at all: the page decides
    ("৮২.৬?", None, "en"),         # no letters, no page: English
    ("?!", "bn", "bn"),
    ("ab কখ", "en", "en"),         # exactly half Bangla is not "mainly"
])
def test_edge_questions(question, page, want):
    assert graph.ask(question, W, language=page, llm=None)["language"] == want


def test_bangla_digits_do_not_count_as_bangla_letters():
    assert graph.bn_share("১২৩৪৫ rain") == 0.0 and graph.bn_share("ধান") == 1.0


@pytest.mark.parametrize("q,route", [
    ("How do I store grain after harvest?", "unknown"), ("Can I get training?", "unknown"), ("Show me a graph", "unknown"),
    ("Do I need fertilizer because my land is old?", "unknown"), ("What is the price of watermelon?", "unknown"),
    ("What happens with less rain?", "rain"), ("What if rainfall drops?", "rain"), ("Is my soil good?", "soil"), ("Is pH6.5 fine?", "soil"),
    ("brishti kom hole ki hobe?", "rain"), ("khora hole kon fosol bhalo?", "rain"), ("jomite pani kom, ki korbo?", "water"),
    ("sech chara boro hobe?", "water"), ("amar jomir mati kemon?", "soil"),
])
def test_route_matches_whole_words_and_banglish(q, route):
    state = graph.detect({"question": q, "weights": W})
    assert graph.route({"question": q, "weights": W, **state})["route"] == route


def test_banglish_water_question_finds_the_bangla_guide():
    s = graph.ask("jomite pani kom, ki korbo?", W, None, None, llm=None)
    assert s["language"] == "bn" and s["verified"] and "পানি" in s["answer"]


@pytest.mark.parametrize("q,lang", [
    ("What if there is 20% more rain?", "en"), ("What happens with heavy rain?", "en"), ("What if rainfall increases by 30%?", "en"),
    ("What if the rain gets heavier?", "en"), ("beshi brishti hole ki hobe?", "bn"), ("brishti 20% beshi hole?", "bn"),
    ("বৃষ্টি ৩০% বেশি হলে কী হবে?", "bn"), ("অতিরিক্ত বৃষ্টি হলে?", "bn"), ("বৃষ্টি অনেক বাড়লে কী হবে?", "bn"),
])
def test_more_rain_does_not_get_the_answer_for_less_rain(q, lang):
    s = graph.ask(q, W, None, None, llm=None)
    assert s["route"] == "rain" and s["language"] == lang and s["verified"]
    assert ("I can only test less rain" if lang == "en" else "আমি শুধু কম বৃষ্টি") in s["answer"]


@pytest.mark.parametrize("q", ["What if there is 20% less rain?", "Which rotation loses more with less rain?", "বৃষ্টি ২০% কমলে কোনটা ভালো?",
                               "brishti 20% kom hole ki hobe?", "Is a dry year worse?"])
def test_less_rain_is_still_tested(q):
    s = graph.ask(q, W, None, None, llm=None)
    assert s["route"] == "rain" and "20%" in graph.to_ascii(s["answer"]), s["answer"]
