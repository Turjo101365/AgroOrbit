"""NVIDIA model settings: current (not retired) models, and the chat model answers without hidden reasoning."""
from app.agent import graph
from app.config import Settings, get_settings


def test_default_models_are_current():
    s = Settings(_env_file=None)
    # llama-3.3-nemotron-super-49b-v1 and llama-3.2-nv-embedqa-1b-v2 return 410 Gone since 2026.
    assert s.nvidia_chat_model == "nvidia/nemotron-3.5-super-vl-120b-a12b"
    # every embedding model open to the key was gone or degraded (Dec 2026); a dead one cost 60 s per start
    assert s.nvidia_embed_model == ""


def test_no_embed_model_means_word_match_without_a_call(monkeypatch):
    from app.agent import retriever
    monkeypatch.setenv("NVIDIA_API_KEY", "test-key")
    monkeypatch.setenv("NVIDIA_EMBED_MODEL", "")
    get_settings.cache_clear()
    try:
        assert retriever.make_embedder() is None
    finally:
        get_settings.cache_clear()


def test_chat_model_turns_reasoning_off(monkeypatch):
    monkeypatch.setenv("NVIDIA_API_KEY", "test-key")
    get_settings.cache_clear()
    try:
        llm = graph.get_llm()
        # with reasoning on, 400 tokens ran out mid-sentence; off, a Bangla answer took 1.3 s
        assert llm.model_kwargs["chat_template_kwargs"] == {"enable_thinking": False}
        assert llm.max_tokens >= 400
    finally:
        get_settings.cache_clear()
