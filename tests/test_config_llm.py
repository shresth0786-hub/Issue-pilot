from issuepilot import config, llm


def test_config_defaults(monkeypatch):
    monkeypatch.setenv("ISSUEPILOT_NO_DOTENV", "1")
    for k in ("OPENAI_API_KEY", "OPENAI_BASE_URL", "ISSUEPILOT_MODEL"):
        monkeypatch.delenv(k, raising=False)
    s = config.load()
    assert s.model == "gpt-4o-mini"
    assert s.base_url == "https://api.openai.com/v1"
    assert s.api_key == ""
    assert s.max_steps == 12


def test_config_env_override(monkeypatch):
    monkeypatch.setenv("ISSUEPILOT_MODEL", "test-model")
    monkeypatch.setenv("OPENAI_BASE_URL", "http://localhost:9999/v1")
    monkeypatch.setenv("OPENAI_API_KEY", "k123")
    s = config.load(max_steps=5, timeout=7)
    assert s.model == "test-model"
    assert s.base_url == "http://localhost:9999/v1"
    assert s.api_key == "k123"
    assert s.max_steps == 5
    assert s.timeout == 7


def test_llm_defaults_delegate_to_config(monkeypatch):
    monkeypatch.setenv("ISSUEPILOT_NO_DOTENV", "1")
    monkeypatch.setenv("ISSUEPILOT_MODEL", "m1")
    monkeypatch.setenv("OPENAI_BASE_URL", "http://x/v1")
    monkeypatch.setenv("OPENAI_API_KEY", "secret")
    d = llm.defaults()
    assert d == {"model": "m1", "base_url": "http://x/v1", "api_key": "secret"}
    assert llm.enabled() is True


def test_llm_disabled_without_key(monkeypatch):
    monkeypatch.setenv("ISSUEPILOT_NO_DOTENV", "1")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    # config._load_dotenv_once only fills missing keys; force empty
    monkeypatch.setenv("OPENAI_API_KEY", "")
    assert llm.enabled() is False
