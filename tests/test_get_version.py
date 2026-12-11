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


def test_article_73_without_query_date_returns_latest_version():
    version = get_version("73")

    assert version is not None
    assert version["version"] == 2
    assert version["date"] == "1991-12-21"


def test_load_versions_preserves_real_entries():
    versions = load_versions()
    articles = {entry["article"] for entry in versions}

    assert len(versions) == 79
    assert sum(len(entry["versions"]) for entry in versions) == 138
    assert "73" in articles
    assert "73-4" in articles


@pytest.mark.parametrize(
    ("article", "summary_fr", "summary_ar"),
    [
        (
            "1",
            "La loi régit les relations individuelles et collectives de travail "
            "entre les travailleurs salariés et les employeurs.",
            "يهدف هذا القانون إلى تنظيم علاقات العمل الفردية والجماعية بين "
            "العمال الأجراء والمستخدمين.",
        ),
        (
            "2",
            "Est salarié toute personne qui fournit un travail manuel ou "
            "intellectuel contre rémunération, dans l'organisation et pour le "
            "compte d'une personne physique ou morale, publique ou privée, "
            "dénommée employeur.",
            "يُعدّ عاملاً أجيراً كل من يؤدي عملاً يدوياً أو فكرياً مقابل أجر، "
            "في إطار التنظيم ولحساب شخص طبيعي أو معنوي، عمومي أو خاص، يُسمى "
            "المستخدم.",
        ),
        (
            "3",
            "Les personnels civils et militaires de la défense nationale, les "
            "magistrats, fonctionnaires et agents contractuels des institutions "
            "et administrations publiques de l'État, des wilayas et communes, "
            "ainsi que les personnels des établissements publics administratifs, "
            "relèvent de dispositions législatives et réglementaires particulières.",
            "يخضع المستخدمون المدنيون والعسكريون التابعون للدفاع الوطني والقضاة "
            "والموظفون والأعوان المتعاقدون في الهيئات والإدارات العمومية التابعة "
            "للدولة والولايات والبلديات، ومستخدمو المؤسسات العمومية ذات الطابع "
            "الإداري، لأحكام تشريعية وتنظيمية خاصة.",
        ),
    ],
)
def test_new_original_articles_have_verified_versions(
    article, summary_fr, summary_ar
):
    version = get_version(article, "1990-04-21")

    assert version is not None
    assert version["version"] == 1
    assert version["date"] == "1990-04-21"
    assert version["source"] == "loi-90-11"
    assert version["source_article"] == article
    assert version["action"] == "original"
    assert version["summary_fr"] == summary_fr
    assert version["summary_ar"] == summary_ar
    assert get_version(article, "1990-04-20") is None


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


def test_latest_repealed_article_is_not_reported_as_active():
    version = get_version("87 bis")

    assert version is not None
    assert version["action"] == "repealed"
    assert version["date"] == "2014-12-30"


def test_get_version_does_not_mix_laws():
    assert get_version("37", "2018-06-01") is None
    assert (
        get_version("37", "2018-06-01", law="88-07")["source"]
        == "loi-17-11"
    )


def test_get_version_88_07_before_2017():
    assert (
        get_version("37", "2010-01-01", law="loi-88-07")["source"]
        == "loi-88-07"
    )