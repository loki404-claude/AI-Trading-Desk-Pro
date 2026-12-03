import json

from services import ai_service


def _keys(monkeypatch, gemini="g", groq="q"):
    from config import Config  # noqa: F401
    import config
    monkeypatch.setenv("GEMINI_API_KEY", gemini)
    monkeypatch.setenv("GROQ_API_KEY", groq)
    monkeypatch.setenv("GEMINI_MODEL_1", "gem-1")
    monkeypatch.setenv("GEMINI_MODEL_2", "")
    monkeypatch.setenv("GEMINI_MODEL_3", "")
    monkeypatch.setenv("GROQ_MODEL_1", "openai/gpt-oss-120b")
    monkeypatch.setenv("GROQ_MODEL_2", "llama-x")
    monkeypatch.setenv("GROQ_MODEL_3", "")
    return config


def _ok(fake, text="hello", finish="stop"):
    return fake({"choices": [{"message": {"content": text}, "finish_reason": finish}]})


def test_models_are_listed_only_when_configured(monkeypatch):
    _keys(monkeypatch, gemini="")
    models = ai_service.list_models()
    assert {m["id"] for m in models} == {"gemini::gem-1", "groq::openai/gpt-oss-120b", "groq::llama-x"}
    assert not next(m for m in models if m["provider"] == "gemini")["configured"]


def test_no_key_gives_clear_error(monkeypatch):
    _keys(monkeypatch, gemini="", groq="")
    assert "No AI key" in ai_service.chat([{"role": "user", "content": "hi"}])["error"]


def test_falls_back_to_next_model_and_reports_reasons(monkeypatch, fake):
    _keys(monkeypatch)
    seen = []

    def post(url, **kw):
        seen.append((url, kw["json"]["model"]))
        if "generativelanguage" in url:
            return fake(status=429)
        if kw["json"]["model"] == "openai/gpt-oss-120b":
            return fake({"error": {"message": "context too long"}}, status=400)
        return _ok(fake, "from llama")
    monkeypatch.setattr(ai_service.requests, "post", post)
    res = ai_service.chat([{"role": "user", "content": "hi"}], model_id="gemini::gem-1")
    assert res["text"] == "from llama" and "llama-x" in res["model"]
    assert [m for _, m in seen] == ["gem-1", "openai/gpt-oss-120b", "llama-x"]    # chosen model first, then the rest

    monkeypatch.setattr(ai_service.requests, "post", lambda url, **kw: fake({"error": {"message": "context too long"}}, status=400))
    err = ai_service.chat([{"role": "user", "content": "hi"}])["error"]
    assert "HTTP 400" in err and "context too long" in err


def test_request_shape(monkeypatch, fake):
    _keys(monkeypatch)
    bodies = {}
    monkeypatch.setattr(ai_service.requests, "post", lambda url, **kw: (bodies.__setitem__(kw["json"]["model"], kw["json"]), _ok(fake))[1])
    ai_service.chat([{"role": "user", "content": "x"}], model_id="groq::openai/gpt-oss-120b")
    ai_service.chat([{"role": "user", "content": "x"}], model_id="gemini::gem-1")
    assert bodies["openai/gpt-oss-120b"]["reasoning_effort"] == "low"
    assert "reasoning_effort" not in bodies["gem-1"]
    assert all(b["max_tokens"] >= 4096 for b in bodies.values())


def test_truncated_reply_is_flagged(monkeypatch, fake):
    _keys(monkeypatch)
    monkeypatch.setattr(ai_service.requests, "post", lambda url, **kw: _ok(fake, "partial", finish="length"))
    assert "cut off" in ai_service.chat([{"role": "user", "content": "x"}])["text"]


def test_empty_and_broken_replies_move_on(monkeypatch, fake):
    _keys(monkeypatch)
    answers = iter([fake({"choices": [{"message": {"content": ""}}]}), fake({"unexpected": 1}), _ok(fake, "third")])
    monkeypatch.setattr(ai_service.requests, "post", lambda url, **kw: next(answers))
    assert ai_service.chat([{"role": "user", "content": "x"}])["text"] == "third"


def test_analysis_sends_real_context_and_warns_about_demo(cfg, monkeypatch, fake):
    _keys(monkeypatch)
    sent = {}
    monkeypatch.setattr(ai_service.requests, "post", lambda url, **kw: (sent.update(kw["json"]), _ok(fake, "# ok"))[1])
    res = ai_service.analyze("XAU/USD", "1H", None, "Hinglish")
    ctx = res["context"]
    assert res["text"] == "# ok" and ctx["data_status"] == "simulated" and ctx["symbol"] == "XAU/USD"
    user_msg = sent["messages"][-1]["content"]
    assert "MARKET CONTEXT" in user_msg and "Hinglish" in user_msg and json.dumps(ctx["last_price"]) in user_msg
    assert "simulated" in sent["messages"][0]["content"]          # system prompt tells the model to warn


def test_chat_uses_one_system_message(cfg, monkeypatch, fake):
    _keys(monkeypatch)
    sent = {}
    monkeypatch.setattr(ai_service.requests, "post", lambda url, **kw: (sent.update(kw["json"]), _ok(fake))[1])
    ai_service.chat_with_context("hello", [{"role": "user", "content": "a"}, {"role": "assistant", "content": "b"}], "EUR/USD", "1H", None)
    roles = [m["role"] for m in sent["messages"]]
    assert roles == ["system", "user", "assistant", "user"] and "SELECTED ASSET CONTEXT" in sent["messages"][0]["content"]
