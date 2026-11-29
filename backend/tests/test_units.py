"""Unit tests for config, security, and utils."""
import pytest

from app.config import Settings, validate_secret_key
from app.security import create_access_token, create_unlock_token, decode_token, hash_password, verify_password
from app.utils import generate_code, is_valid_alias, is_valid_url, parse_user_agent


def test_mysql_url_rewritten_to_pymysql():
    s = Settings(DATABASE_URL="mysql://u:p@host:3306/db")
    assert s.normalized_database_url == "mysql+pymysql://u:p@host:3306/db"


def test_mysql_pymysql_url_unchanged():
    s = Settings(DATABASE_URL="mysql+pymysql://u:p@host:3306/db")
    assert s.normalized_database_url == "mysql+pymysql://u:p@host:3306/db"


def test_sqlite_url_unchanged():
    s = Settings(DATABASE_URL="sqlite:///./urlquo.db")
    assert s.normalized_database_url == "sqlite:///./urlquo.db"


def test_tidb_host_gets_ssl_args():
    s = Settings(DATABASE_URL="mysql://u:p@cluster-xyz.tidbcloud.com:4000/db")
    args = s.engine_connect_args()
    assert "ssl" in args
    assert args["ssl"]["ca"].endswith(".pem")


def test_non_tidb_host_no_ssl_args():
    s = Settings(DATABASE_URL="mysql://u:p@localhost:3306/db")
    assert s.engine_connect_args() == {}


def test_sqlite_no_ssl_args():
    s = Settings(DATABASE_URL="sqlite:///./urlquo.db")
    assert s.engine_connect_args() == {}


def test_validate_secret_key_production_dev_default_raises():
    s = Settings(APP_ENV="production", SECRET_KEY="dev-secret-change-me")
    with pytest.raises(RuntimeError):
        validate_secret_key(s)


def test_validate_secret_key_production_empty_raises():
    s = Settings(APP_ENV="production", SECRET_KEY="")
    with pytest.raises(RuntimeError):
        validate_secret_key(s)


def test_validate_secret_key_production_strong_ok():
    s = Settings(APP_ENV="production", SECRET_KEY="a-strong-random-secret-value-123")
    validate_secret_key(s)


def test_validate_secret_key_development_dev_default_ok():
    s = Settings(APP_ENV="development", SECRET_KEY="dev-secret-change-me")
    validate_secret_key(s)


def test_allowed_origins_parsed():
    s = Settings(ALLOWED_ORIGINS="http://localhost:5173, https://example.com")
    assert s.allowed_origins_list == ["http://localhost:5173", "https://example.com"]


def test_allowed_origins_default():
    s = Settings()
    assert s.allowed_origins_list == ["http://localhost:5173"]


def test_short_base_url_default():
    s = Settings()
    assert s.SHORT_BASE_URL == "http://localhost:8000"


def test_password_hash_and_verify():
    h = hash_password("mysecret")
    assert h != "mysecret"
    assert verify_password("mysecret", h) is True
    assert verify_password("wrong", h) is False


def test_password_hashes_differ_per_call():
    assert hash_password("same") != hash_password("same")


def test_verify_password_bad_hash_false():
    assert verify_password("x", "not-a-real-hash") is False


def test_access_token_roundtrip():
    token = create_access_token(42, "u@example.com")
    payload = decode_token(token)
    assert payload["sub"] == "42"
    assert payload["email"] == "u@example.com"
    assert payload["type"] == "access"


def test_unlock_token_roundtrip():
    token = create_unlock_token("abc123")
    payload = decode_token(token)
    assert payload["code"] == "abc123"
    assert payload["type"] == "unlock"


def test_decode_garbage_token_none():
    assert decode_token("garbage") is None
    assert decode_token("") is None


@pytest.mark.parametrize("length", [6, 8, 10])
def test_generate_code_length(length):
    code = generate_code(length)
    assert len(code) == length


def test_generate_code_charset():
    import re

    assert re.fullmatch(r"[a-zA-Z0-9]{6}", generate_code(6))


def test_generate_code_random():
    assert len({generate_code(6) for _ in range(50)}) > 40


@pytest.mark.parametrize("alias", ["abc", "a" * 30, "AbC-123_x", "123", "a-b_c"])
def test_valid_aliases(alias):
    assert is_valid_alias(alias) is True


@pytest.mark.parametrize("alias", ["ab", "a" * 31, "a b", "a/b", "a@b", "", "a.b", "éab"])
def test_invalid_aliases(alias):
    assert is_valid_alias(alias) is False


@pytest.mark.parametrize("url", ["https://example.com", "http://a.b/c?d=e", "https://x.co:8443/p"])
def test_valid_urls(url):
    assert is_valid_url(url) is True


@pytest.mark.parametrize("url", ["ftp://x.com", "example.com", "http://", "", "javascript:alert(1)", "mailto:a@b.com"])
def test_invalid_urls(url):
    assert is_valid_url(url) is False


def test_parse_ua_empty():
    p = parse_user_agent(None)
    assert p == {"device": "Desktop", "browser": "Other", "os": "Other", "country": "Unknown"}


def test_parse_ua_country_always_unknown():
    for ua in ["Mozilla/5.0 (Windows NT 10.0) Chrome/120", "Mozilla/5.0 (iPhone) Safari/604"]:
        assert parse_user_agent(ua)["country"] == "Unknown"


def test_parse_ua_edge_beats_chrome():
    p = parse_user_agent("Mozilla/5.0 (Windows NT 10.0) Chrome/120.0 Edg/120.0")
    assert p["browser"] == "Edge"
    assert p["os"] == "Windows"


def test_parse_ua_android_tablet():
    p = parse_user_agent("Mozilla/5.0 (Linux; Android 13; SM-X710) AppleWebKit/537.36 Safari/537.36")
    assert p["device"] == "Tablet"
    assert p["os"] == "Android"
