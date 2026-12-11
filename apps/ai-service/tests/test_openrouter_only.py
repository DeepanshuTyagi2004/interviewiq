"""OpenRouter is the only LLM provider: no other provider is named in code, and its settings are gone."""
import re
from pathlib import Path

from app.config import Settings

ROOT = Path(__file__).resolve().parent.parent
FORBIDDEN = re.compile(r"groq|gemini|cloudflare|generativelanguage", re.I)


def test_no_removed_provider_is_named_in_code():
    hits = []
    for folder in ("app", "scripts"):
        for path in (ROOT / folder).rglob("*.py"):
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if FORBIDDEN.search(line):
                    hits.append(f"{path.relative_to(ROOT)}:{number}: {line.strip()}")
    assert not hits, "\n".join(hits)


def test_old_provider_env_vars_are_ignored(monkeypatch):
    monkeypatch.setenv("EXA_API_KEY", "x")
    monkeypatch.setenv("MONGODB_URL", "mongodb://localhost")
    monkeypatch.setenv("INTERNAL_API_KEY", "x")
    for name in ("GROQ_API_KEY", "GEMINI_API_KEY", "CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID",
                 "LLM_API_KEY", "LLM_BASE_URL"):
        monkeypatch.setenv(name, "x")
    settings = Settings(_env_file=None)
    for attr in ("groq_api_keys", "gemini_api_keys", "cloudflare_api_token", "llm_api_keys"):
        assert not hasattr(settings, attr)


def test_model_defaults(monkeypatch):
    monkeypatch.setenv("EXA_API_KEY", "x")
    monkeypatch.setenv("MONGODB_URL", "mongodb://localhost")
    monkeypatch.setenv("INTERNAL_API_KEY", "x")
    for name in ("LLM_FAST_MODEL", "LLM_SMART_MODEL", "EVALUATION_MODEL", "LLM_FALLBACK_MODELS",
                 "EVALUATION_MODEL_B", "EVALUATION_TIEBREAK_MODEL"):
        monkeypatch.delenv(name, raising=False)
    s = Settings(_env_file=None)
    assert s.llm_fast_model == s.llm_smart_model == s.evaluation_model == "deepseek/deepseek-v4.1-flash-1017"
    assert s.llm_fallback_models == ["anthropic/claude-haiku-5.5"]
    assert s.evaluation_model_b == "minimax/minimax-m3.1-flash"
    assert s.evaluation_tiebreak_model == "anthropic/claude-haiku-5.5"
