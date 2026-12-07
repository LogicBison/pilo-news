"""Coverage follows the write. A summary is saved. A title with an empty summary is partial."""

from news_api.articles.infrastructure.partner_repo import coverage_after_write


def test_a_summary_write_is_saved() -> None:
    assert (
        coverage_after_write(title="Headline", summary="A summary.", stored_summary_empty=True)
        == "saved"
    )
    assert (
        coverage_after_write(title=None, summary="A summary.", stored_summary_empty=True) == "saved"
    )


def test_a_title_update_with_an_empty_summary_is_partial() -> None:
    assert coverage_after_write(title="Headline", summary=None, stored_summary_empty=True) == (
        "partial"
    )


def test_a_title_update_does_not_clear_a_stored_summary() -> None:
    assert coverage_after_write(title="Headline", summary=None, stored_summary_empty=False) is None
