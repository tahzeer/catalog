from __future__ import annotations

from pathlib import Path

from catalog.core.settings import Settings, is_loopback


def make(**overrides: object) -> Settings:
    params: dict[str, object] = {
        "database_url": "postgresql://catalog:catalog@localhost:5432/catalog",
        "_env_file": None,
    }
    params.update(overrides)
    return Settings(**params)  # type: ignore[arg-type]


def test_defaults_match_the_spec() -> None:
    settings = make()
    assert settings.port == 8080
    assert settings.listen == "127.0.0.1"
    assert settings.auth == "required"
    assert settings.storage == "local"
    assert settings.queue == "postgres"
    assert settings.default_wait == 30
    assert settings.max_wait == 120
    assert settings.max_artifact_bytes == 26_214_400


def test_loopback_detection() -> None:
    assert is_loopback("127.0.0.1")
    assert is_loopback("::1")
    assert is_loopback("localhost")
    assert not is_loopback("0.0.0.0")
    assert not is_loopback("10.0.0.5")


def test_valid_settings_have_no_problems() -> None:
    assert make().validate_settings() == []


def test_missing_database_url_is_reported() -> None:
    problems = make(database_url="", _env_file=None).validate_settings()
    assert any("DATABASE_URL" in problem for problem in problems)


def test_disabled_auth_refused_on_public_bind() -> None:
    problems = make(auth="disabled", listen="0.0.0.0").validate_settings()
    assert any("AUTH=disabled" in problem for problem in problems)


def test_disabled_auth_allowed_on_loopback() -> None:
    assert make(auth="disabled", listen="127.0.0.1").validate_settings() == []


def test_every_problem_reported_at_once() -> None:
    problems = make(
        database_url="",
        auth="disabled",
        listen="0.0.0.0",
        base_url="ftp://nope",
        default_wait=0,
    ).validate_settings()
    assert len(problems) >= 4


def test_max_wait_below_default_is_reported() -> None:
    problems = make(default_wait=60, max_wait=30).validate_settings()
    assert any("MAX_WAIT" in problem for problem in problems)


def test_base_url_trailing_slash_rejected() -> None:
    problems = make(base_url="https://catalog.example.com/").validate_settings()
    assert any("must not end with a slash" in problem for problem in problems)


def test_data_dir_is_a_path() -> None:
    settings = make(data_dir="/tmp/catalog")
    assert isinstance(settings.data_dir, Path)
    assert settings.data_dir == Path("/tmp/catalog")
