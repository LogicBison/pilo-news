"""Source batches keep one host to one fetch until the cool-off."""

from types import SimpleNamespace

from news_api.articles.application.ingest import source_batches


def _source(name: str, url: str) -> SimpleNamespace:
    return SimpleNamespace(name=name, feed_url=url)


def test_different_hosts_share_one_batch() -> None:
    sources = [
        _source("a", "https://a.example/feed"),
        _source("b", "https://b.example/feed"),
        _source("c", "https://c.example/feed"),
    ]
    batches = source_batches(sources)
    assert len(batches) == 1
    assert [source.name for source in batches[0]] == ["a", "b", "c"]


def test_a_repeated_host_waits_for_the_next_batch() -> None:
    sources = [
        _source("first", "https://same.example/one"),
        _source("other", "https://other.example/feed"),
        _source("second", "https://same.example/two"),
    ]
    batches = source_batches(sources)
    assert [[source.name for source in batch] for batch in batches] == [
        ["first", "other"],
        ["second"],
    ]
