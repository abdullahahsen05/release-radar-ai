from app.core.config import Settings


def test_settings_defaults() -> None:
    settings = Settings(_env_file=None)
    assert settings.app_name == "Release Radar"
    assert settings.embedding_dimensions == 768
    assert settings.max_files_per_scan >= 1


def test_cors_origin_list_parsing() -> None:
    settings = Settings(_env_file=None, cors_origins="http://a.test, http://b.test ,")
    assert settings.cors_origin_list == ["http://a.test", "http://b.test"]
