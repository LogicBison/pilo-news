"""Coverage is decided by the write, the same way a summary becomes saved."""

from news_api.articles.infrastructure.partner_repo import coverage_after_write


def test_a_summary_write_is_saved() -> None:
    assert coverage_after_write(summary="A summary.", content=None, has_full_text=False) == "saved"
    assert coverage_after_write(summary="A summary.", content="Body", has_full_text=True) == "saved"


def test_a_title_write_without_full_text_is_partial() -> None:
    assert coverage_after_write(summary=None, content=None, has_full_text=False) == "partial"


def test_a_title_write_with_text_on_file_does_not_change_coverage() -> None:
    assert coverage_after_write(summary=None, content=None, has_full_text=True) is None
    assert coverage_after_write(summary=None, content="Body", has_full_text=False) is None
