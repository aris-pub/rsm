"""The docs pages load Google Fonts without making the page wait for them
(rsm-zqfm), the same way as a folder build of a paper (rsm-duk2).

A stylesheet that is linked with rel=stylesheet, or pulled in by an @import,
stops the browser from drawing the page until it arrives. A preload does not."""

import re

import pytest

GOOGLE_FONTS = "https://fonts.googleapis.com/"


def _links_to_google(html: str) -> list[str]:
    return [tag for tag in re.findall(r"<link\b[^>]*>", html) if GOOGLE_FONTS in tag]


@pytest.mark.parametrize("page", ["index.html", "guides/page.html"])
def test_the_head_preloads_the_fonts_and_turns_them_into_a_stylesheet(docs_build, page):
    html = (docs_build / page).read_text()
    links = _links_to_google(html)
    assert len(links) == 1, links
    link = links[0]
    assert 'rel="preload"' in link
    assert 'as="style"' in link
    assert "this.rel=" in link and "stylesheet" in link
    href = re.search(r'href="([^"]*)"', link).group(1)
    # Read the Docs serves the pages under a prefix such as /en/233/, so the
    # link must not be relative to the page.
    assert href.startswith(GOOGLE_FONTS), href
    for family in ("Montserrat", "Source+Sans+3", "Source+Code+Pro"):
        assert family in href


@pytest.mark.parametrize("page", ["index.html", "guides/page.html"])
def test_no_stylesheet_waits_for_google(docs_build, page):
    html = (docs_build / page).read_text()
    assert not any('rel="stylesheet"' in link for link in _links_to_google(html))
    linked = [
        re.search(r'href="([^"?]*)', tag).group(1)
        for tag in re.findall(r"<link\b[^>]*>", html)
        if 'rel="stylesheet"' in tag and "_static/" in tag
    ]
    assert any(href.endswith("_static/custom.css") for href in linked), linked
    for href in linked:
        css = (docs_build / page).parent / href
        assert not re.search(r"@import[^;]*fonts\.googleapis\.com", css.read_text()), (
            href
        )


def _frame_page(docs_build) -> str:
    pages = list((docs_build / "_examples").glob("*.html"))
    assert len(pages) == 1, pages
    return pages[0].read_text()


def test_an_example_frame_preloads_the_fonts(docs_build):
    html = _frame_page(docs_build)
    links = _links_to_google(html)
    assert links, "the example page does not load its fonts"
    assert all('rel="preload"' in link and 'as="style"' in link for link in links)
    assert "../_static/braiid.css" in html


def test_the_braiid_css_of_the_examples_does_not_import_google(docs_build):
    css = (docs_build / "_static" / "braiid.css").read_text()
    assert ":root" in css
    assert not re.search(r"@import[^;]*fonts\.googleapis\.com", css)


def test_the_page_that_opens_an_example_preloads_its_fonts(docs_build):
    html = (docs_build / "_static" / "example.html").read_text()
    links = _links_to_google(html)
    assert len(links) == 1, links
    assert 'rel="preload"' in links[0] and 'as="style"' in links[0]
    assert "this.rel='stylesheet'" in links[0]
