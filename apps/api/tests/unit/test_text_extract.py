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


def test_a_layout_class_that_mentions_menu_keeps_the_article() -> None:
    html = f"""
    <html><body>
    <div class="responsive-menu-page-wrapper">
      <main><article class="node">
        <div class="field--name-body"><p>{BODY}</p>
        <p>Second paragraph with enough words to keep the story.</p></div>
      </article></main>
      <div class="share-bar"><p>Share this article on every social network</p></div>
    </div>
    </body></html>"""
    text = extract_text(html)
    assert BODY in text
    assert "Second paragraph" in text
    assert "Share this" not in text


def test_theme_animation_and_share_highlight_classes_keep_the_article() -> None:
    html = f"""
    <html><body class="wp-singular single-post menu-ani-1 hover-ani-1">
    <article class="post">
      <div class="entry-content is-highlight-shares"><p>{BODY}</p>
      <p>Second paragraph with enough words to keep the story.</p></div>
      <div class="share-bar"><p>Share this article on every social network</p></div>
    </article>
    </body></html>"""
    text = extract_text(html)
    assert BODY in text
    assert "Second paragraph" in text
    assert "Share this" not in text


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


def test_a_login_form_inside_the_article_is_a_login_wall() -> None:
    from news_api.articles.infrastructure.text_extract import LOGIN_WALL, resolve_html

    teaser = " ".join(["A short preview that sits inside the login block."] * 6)
    html = f"""
    <html><body>
    <header><form class="login"><input type="password" name="nav"></form></header>
    <article>
      <div class="article-deck"><p>{teaser}</p>
      <form class="user-login-form"><input type="password" name="pass"></form></div>
    </article>
    </body></html>"""
    assert resolve_html(html) == ("", LOGIN_WALL)


def test_a_header_login_does_not_hide_the_article() -> None:
    from news_api.articles.infrastructure.text_extract import resolve_html

    html = f"""
    <html><body>
    <article><header><form class="login"><input type="password"></form></header>
      <p>{BODY}</p></article>
    </body></html>"""
    text, failure = resolve_html(html)
    assert failure is None
    assert BODY in text


def test_an_empty_shell_is_not_called_a_login_wall() -> None:
    from news_api.articles.infrastructure.text_extract import resolve_html

    assert resolve_html(
        "<html><body><article><p>Enable JavaScript.</p></article></body></html>"
    ) == (
        "",
        None,
    )


def test_explicit_paywall_blocks_visible_preview_and_embedded_body() -> None:
    from news_api.articles.infrastructure.text_extract import PAYWALL, resolve_html

    embedded = f'<script type="application/ld+json">{{"articleBody":"{BODY}"}}</script>'
    assert resolve_html(f'<article data-paywall="true"><p>{BODY}</p></article>{embedded}') == (
        "",
        PAYWALL,
    )
    restricted = embedded.replace(
        '"articleBody"',
        '"@type":"NewsArticle","hasPart":{"isAccessibleForFree":false},"articleBody"',
    )
    assert resolve_html(f"<article><p>{BODY}</p></article>{restricted}") == ("", PAYWALL)
    assert resolve_html(f'<article><p>{BODY}</p><div class="paywall"></div></article>') == (
        "",
        PAYWALL,
    )
    assert resolve_html(
        f'<article class="no-paywall" data-paywall="false"><p>{BODY}</p></article>'
    ) == (BODY, None)
