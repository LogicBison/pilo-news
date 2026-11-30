from __future__ import annotations

from news_api.articles.infrastructure.text_extract import extract_text

BODY = " ".join(["The regulator published a long compliance update today."] * 8)


def test_prefers_the_article_element_and_drops_boilerplate() -> None:
    html = f"""
    <html><head><title>t</title><script>var x = 'SCRIPT-NOISE';</script></head><body>
    <nav><p>Home About Contact us today for more</p></nav>
    <div class="sidebar"><p>Sidebar promo that should never appear in output</p></div>
    <article><h1>Headline here</h1><p>{BODY}</p><p>Second paragraph with enough words to keep.</p>
    <div class="share-bar"><p>Share this article on every social network</p></div></article>
    <footer><p>Copyright footer text that is long enough to count</p></footer>
    </body></html>"""
    text = extract_text(html)
    assert "Headline here" in text
    assert BODY in text
    assert "Second paragraph" in text
    for noise in ("SCRIPT-NOISE", "Sidebar", "Copyright", "Share this", "Home About"):
        assert noise not in text


def test_falls_back_to_all_paragraphs_without_an_article_element() -> None:
    html = f"<html><body><div><p>{BODY}</p><p>{BODY} again</p></div></body></html>"
    assert BODY in extract_text(html)


def test_a_stub_page_yields_nothing() -> None:
    assert (
        extract_text("<html><body><p>Please enable JavaScript to continue.</p></body></html>") == ""
    )


def test_is_deterministic_dedupes_and_survives_broken_markup() -> None:
    html = f"<article><p>{BODY}<p>{BODY}<div><p>Unclosed <b>bold paragraph that is long enough</article>"
    first = extract_text(html)
    assert first == extract_text(html)
    assert first.count(BODY) == 1


def test_entities_are_decoded_and_length_is_capped() -> None:
    html = f"<article><p>Fish &amp; chips &mdash; {BODY}</p></article>"
    assert "Fish & chips — " in extract_text(html)
    huge = "<article>" + f"<p>{BODY}</p>".replace(BODY, BODY + " x") * 1 + "</article>"
    assert len(extract_text(huge)) <= 200_000


def test_embedded_json_ld_article_body_is_used_for_script_rendered_pages() -> None:
    from news_api.articles.infrastructure.text_extract import extract_embedded_text

    body = " ".join(["Server-supplied article sentence."] * 12)
    html = (
        '<html><body><div id="root"></div>'
        '<script type="application/ld+json">'
        + '{"@graph":[{"@type":"NewsArticle","articleBody":"'
        + body
        + '"}]}'
        + "</script>"
        '<script type="application/json" id="__NEXT_DATA__">{"props":{"x":'
        '{"articleBody":"<p>' + body + " More</p>" + '"}}}</script></body></html>'
    )
    assert extract_text(html) == ""
    text = extract_embedded_text(html)
    assert "Server-supplied article sentence." in text
    assert "<p>" not in text


def test_embedded_text_ignores_short_and_malformed_data() -> None:
    from news_api.articles.infrastructure.text_extract import extract_embedded_text

    html = (
        '<script type="application/ld+json">{not json</script>'
        '<script type="application/ld+json">{"articleBody":"too short"}</script>'
    )
    assert extract_embedded_text(html) == ""


def test_amp_twin_is_discovered_and_resolved() -> None:
    from news_api.articles.infrastructure.text_extract import find_amp_url

    html = '<head><link href="/amp/story" rel="amphtml"></head>'
    assert find_amp_url(html, "https://pub.example/news/story") == "https://pub.example/amp/story"
    assert find_amp_url("<head></head>", "https://pub.example/") is None
