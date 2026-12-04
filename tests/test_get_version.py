import pytest

from src.search.get_version import get_version, load_versions


def test_article_73_4_before_first_version_returns_none():
    assert get_version("73-4", "1990-12-31") is None


def test_article_73_on_amendment_date_returns_amended_version():
    version = get_version("73", "1991-12-21")

    assert version is not None
    assert version["version"] == 2
    assert version["date"] == "1991-12-21"
    assert version["source"] == "loi-91-29"
    assert version["source_article"] == "2"
    assert version["action"] == "modified"


def test_article_73_before_first_amendment_returns_original_version():
    version = get_version("73", "1991-12-20")

    assert version is not None
    assert version["version"] == 1
    assert version["date"] == "1990-04-21"
    assert version["action"] == "original"


def test_load_versions_preserves_real_entries():
    versions = load_versions()
    articles = {entry["article"] for entry in versions}

    assert len(versions) >= 73
    assert "73" in articles
    assert "73-4" in articles


@pytest.mark.parametrize("query_date", ["1991/12/21", "1991-02-29", ""])
def test_get_version_rejects_invalid_iso_dates(query_date):
    with pytest.raises(ValueError):
        get_version("73", query_date)


def test_article_87_bis_before_repeal_returns_original_version():
    version = get_version("87 bis", "2010-01-01")

    assert version is not None
    assert version["action"] == "added"
    assert version["date"] == "1994-04-11"


def test_article_87_bis_after_repeal_returns_repealed_record():
    version = get_version("87 bis", "2020-01-01")

    assert version is not None
    assert version["action"] == "repealed"
    assert version["date"] == "2014-12-30"