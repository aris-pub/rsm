"""Tests for standalone HTML output mode.

When standalone=True, the RSM builder produces a single HTML file that can be
opened directly in a browser without a web server. Every library, style and
font that the page uses is inside the file, so it fetches nothing.
"""

import re as _re
import shutil
import subprocess
from html import unescape
from pathlib import Path

import pytest

import rsm
from rsm import builder

BUNDLE = Path(__file__).parent.parent / "rsm" / "static" / "rsm-standalone.js"


class TestStandaloneMode:
    """Test standalone=True produces self-contained HTML."""

    def test_make_accepts_standalone_parameter(self):
        """Test that rsm.build() accepts standalone parameter."""
        source = ":rsm:\n\nHello world.\n\n::"
        # Should not raise
        result = rsm.build(source, handrails=False, lint=False, standalone=True, sidebar=False)
        assert "<html" in result.lower()

    def test_standalone_false_uses_relative_static_paths(self):
        """standalone=False links static/ relative to the page (rsm-3wf)."""
        source = ":rsm:\n\nHello world.\n\n::"
        result = rsm.build(source, handrails=False, lint=False, standalone=False, sidebar=False)

        assert 'href="static/braiid.css"' in result
        # tooltipster CSS is imported into the vendor cascade layer (rsm-3y7).
        assert 'url("static/tooltipster.bundle.css") layer(vendor)' in result
        assert 'src="static/jquery-3.6.0.js"' in result
        assert 'src="static/tooltipster.bundle.js"' in result
        assert "from './static/onload.js'" in result
        assert 'href="static/pseudocode-2.4.1.min.css"' in result
        assert '"/static/' not in result and "'/static/" not in result

    def test_standalone_true_inlines_jquery(self):
        """Standalone inlines jQuery instead of loading it from a CDN (rsm-nyg)."""
        source = ":rsm:\n\nHello world.\n\n::"
        result = rsm.build(source, handrails=False, lint=False, standalone=True, sidebar=False)

        # No longer loaded from a CDN or a /static/ path; the source is inlined.
        assert "cdn.jsdelivr.net/npm/jquery" not in result
        assert 'src="/static/jquery-3.6.0.js"' not in result
        assert "jQuery" in result

    def test_standalone_true_inlines_tooltipster_in_vendor_layer(self):
        """Standalone inlines tooltipster CSS in the vendor cascade layer (not a
        CDN), so BRAIID's base-layer tooltip theme wins (rsm-3y7)."""
        source = ":rsm:\n\nHello world.\n\n::"
        result = rsm.build(source, handrails=False, lint=False, standalone=True, sidebar=False)

        assert "cdn.jsdelivr.net/npm/tooltipster" not in result
        assert "@layer vendor" in result
        assert "tooltipster-sidetip" in result  # the vendored CSS is inlined

    def test_standalone_true_uses_studio_url_for_rsm_assets(self):
        """Test that standalone=True uses Studio backend URL for RSM assets."""
        source = ":rsm:\n\nHello world.\n\n::"
        result = rsm.build(source, handrails=False, lint=False, standalone=True, sidebar=False)

        # RSM CSS should point to Studio backend (or be inlined)
        # The exact URL format will be determined by implementation
        assert 'href="/static/braiid.css"' not in result
        # Should have some form of braiid.css reference (either CDN or inline)
        assert "braiid.css" in result or "<style" in result

    def test_standalone_true_uses_cdn_for_math(self):
        """Test that standalone=True includes CDN URLs for math rendering."""
        source = ":rsm:\n\nHello world.\n\n::"
        result = rsm.build(source, handrails=False, lint=False, standalone=True, sidebar=False)

        assert "mathjax" in result.lower()

    def test_standalone_true_uses_cdn_for_pseudocode(self):
        """Test that standalone=True preserves pseudocode.js CDN URL."""
        source = ":rsm:\n\nHello world.\n\n::"
        result = rsm.build(source, handrails=False, lint=False, standalone=True, sidebar=False)

        # Pseudocode CSS should use CDN
        assert "pseudocode" in result.lower()

    def test_standalone_output_is_valid_html(self):
        """Test that standalone output is a complete, valid HTML document."""
        source = ":rsm:\n\n# Test Title\n\nHello world.\n\n::"
        result = rsm.build(source, handrails=False, lint=False, standalone=True, sidebar=False)

        # Must have all required HTML structure
        assert "<html" in result.lower()
        assert "<head" in result.lower()
        assert "<body" in result.lower()
        assert "</html>" in result.lower()
        assert "<title>" in result.lower()

    def test_standalone_default_is_false(self):
        """Test that standalone defaults to False for backwards compatibility."""
        source = ":rsm:\n\nHello world.\n\n::"
        result = rsm.build(source, handrails=False, lint=False, sidebar=False)

        # Default behavior links static/ relative to the page
        assert 'href="static/braiid.css"' in result


def _live_asset_refs(html: str) -> list[str]:
    """href/src from actual <link>/<script> tags, ignoring http strings that
    live inside inlined CSS/JS (those are not tag attributes)."""
    return _re.findall(r'<(?:link|script)[^>]*\b(?:href|src)="([^"]*)"', html)


class TestStandaloneSelfContained:
    """rsm-nyg piece 1: the standalone inlines the already-vendored assets
    (braiid.css, jQuery, tooltipster JS) instead of loading them from a CDN."""

    def _build(self):
        return rsm.build(
            ":rsm:\n\nHello world.\n\n::", handrails=False, lint=False, standalone=True, sidebar=False
        )

    def test_braiid_css_is_inlined_not_at_main(self):
        result = self._build()
        # The @main ref makes every file depend on live main; it must be gone.
        assert "cdn.jsdelivr.net/gh/aris-pub/rsm@main" not in result
        assert not any("braiid.css" in ref for ref in _live_asset_refs(result))
        # braiid's own tokens are present inline.
        assert "--primary-700" in result
        assert ".manuscriptwrapper" in result

    def test_jquery_is_inlined(self):
        result = self._build()
        assert not any("jquery" in ref.lower() for ref in _live_asset_refs(result))
        assert "jQuery" in result  # the library source is inlined

    def test_tooltipster_js_is_inlined(self):
        result = self._build()
        srcs = [r for r in _live_asset_refs(result) if r.endswith(".js") or "/js/" in r]
        assert not any("tooltipster" in s.lower() for s in srcs)


class TestStandaloneBuilder:
    """Test the StandaloneBuilder class directly."""

    def test_standalone_builder_exists(self):
        """Test that StandaloneBuilder class exists."""
        from rsm.builder import StandaloneBuilder

        assert StandaloneBuilder is not None

    def test_standalone_builder_inherits_from_html_builder(self):
        """Test that StandaloneBuilder inherits from HTMLBuilder."""
        from rsm.builder import HTMLBuilder, StandaloneBuilder

        assert issubclass(StandaloneBuilder, HTMLBuilder)

    def test_standalone_builder_produces_single_file(self):
        """Test that StandaloneBuilder produces exactly one file."""
        from rsm.builder import StandaloneBuilder

        standalone_builder = StandaloneBuilder()
        body = '<body><div class="manuscript">Test</main></body>'
        web = standalone_builder.build(body)

        # Should only create index.html, no static directory
        files = list(web.listdir("/"))
        assert "index.html" in files
        assert "static" not in files


class TestStandaloneCDNVersions:
    """Test that CDN URLs use correct library versions."""

    def test_jquery_version_is_3_6_0(self):
        """jQuery is inlined (not from a CDN) and is the vendored 3.6.0 (rsm-nyg)."""
        source = ":rsm:\n\nTest.\n\n::"
        result = rsm.build(source, handrails=False, lint=False, standalone=True, sidebar=False)

        assert "/npm/jquery@" not in result  # not loaded from a CDN
        assert 'version = "3.6.0"' in result  # the inlined jQuery source is v3.6.0

    def test_tooltipster_is_the_vendored_bundle(self):
        """Standalone inlines the vendored tooltipster bundle, not a CDN copy."""
        source = ":rsm:\n\nTest.\n\n::"
        result = rsm.build(source, handrails=False, lint=False, standalone=True, sidebar=False)

        assert "/npm/tooltipster@" not in result
        assert "tooltipster-base" in result  # vendored CSS content is present


class TestCustomCSS:
    """Test custom CSS support in builders."""

    def test_folder_builder_with_custom_css(self, tmp_path):
        """FolderBuilder copies custom CSS to assets/, not static/ (rsm-3wf)."""
        from rsm.builder import FolderBuilder

        # Create custom CSS file
        custom_css_file = tmp_path / "custom.css"
        custom_css_content = ".mytype { color: red; }"
        custom_css_file.write_text(custom_css_content)

        # Create builder with custom_css
        builder = FolderBuilder(custom_css=str(custom_css_file))
        body = '<body><div class="manuscript">Test</main></body>'
        web = builder.build(body, src=tmp_path / "test.rsm")

        assert web.exists("assets/custom.css")
        assert not web.exists("static/custom.css")
        assert custom_css_content in web.readtext("assets/custom.css")

        html = web.readtext("index.html")
        assert '<link rel="stylesheet" type="text/css" href="assets/custom.css"' in html

    def test_standalone_builder_with_custom_css(self, tmp_path):
        """Test StandaloneBuilder inlines custom CSS in <style> tag."""
        from rsm.builder import StandaloneBuilder

        # Create custom CSS file
        custom_css_file = tmp_path / "custom.css"
        custom_css_content = ".mytype { color: blue; }"
        custom_css_file.write_text(custom_css_content)

        # Create builder with custom_css
        builder = StandaloneBuilder(custom_css=str(custom_css_file))
        body = '<body><div class="manuscript">Test</main></body>'
        web = builder.build(body, src=tmp_path / "test.rsm")

        # Should inline custom CSS in <style> tag
        html = web.readtext("index.html")
        assert "<style>" in html
        assert custom_css_content in html

        # Should NOT create static/ folder
        files = list(web.listdir("/"))
        assert "static" not in files

    def test_builder_without_custom_css(self, tmp_path):
        """Test builders work normally when custom_css=None."""
        from rsm.builder import FolderBuilder

        # Create builder WITHOUT custom_css
        builder = FolderBuilder()
        body = '<body><div class="manuscript">Test</main></body>'
        web = builder.build(body, src=tmp_path / "test.rsm")

        # Should work normally
        assert web.exists("index.html")
        html = web.readtext("index.html")
        assert "Test" in html

        # Should NOT have custom.css link
        assert "custom.css" not in html

    def test_builder_custom_css_nonexistent_file(self, tmp_path):
        """Test builder handles nonexistent custom CSS gracefully."""
        from rsm.builder import FolderBuilder

        # Create builder with nonexistent CSS file
        builder = FolderBuilder(custom_css="nonexistent.css")
        body = '<body><div class="manuscript">Test</main></body>'
        web = builder.build(body, src=tmp_path / "test.rsm")

        # Should still build successfully
        assert web.exists("index.html")

        # Should NOT have custom.css in static/
        assert not web.exists("static/nonexistent.css")


class TestJSBundle:
    """Regression tests for rsm-standalone.js bundle format.

    The bundle must be an IIFE that assigns to window.RSM. If it is accidentally
    regenerated as an ES module (e.g. with --format=esm), standalone mode breaks
    silently because RSM.onload() is called in the template but the global is never set.
    """

    def test_bundle_is_iife(self):
        src = BUNDLE.read_text()
        assert src.startswith("var RSM = (() => {"), (
            "rsm-standalone.js must be an IIFE (var RSM = (() => { ... })()). "
            "Run `just js-bundle` to rebuild with the correct format."
        )

    def test_bundle_is_not_esm(self):
        src = BUNDLE.read_text()
        assert "export {" not in src, (
            "rsm-standalone.js must not use ES module exports. "
            "Run `just js-bundle` to rebuild with --format=iife --global-name=RSM."
        )

    def test_bundle_exposes_rsm_global(self):
        src = BUNDLE.read_text()
        assert "return __toCommonJS(onload_exports);" in src, (
            "rsm-standalone.js does not look like a valid IIFE bundle. "
            "Run `just js-bundle` to rebuild."
        )


# Standalone pages are the offline mode: one HTML file that fetches nothing
# (rsm-nyg). They use system fonts in place of the Google Fonts that the
# folder build loads.
SANS_STACK = (
    '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Ubuntu, "Noto Sans", '
    '"Liberation Sans", Helvetica, Arial, sans-serif'
)
SERIF_STACK = 'Charter, "Bitstream Charter", "Iowan Old Style", Cambria, Georgia, serif'
MONO_STACK = (
    'ui-monospace, SFMono-Regular, Menlo, Consolas, "Liberation Mono", monospace'
)
BRAIID_CSS = Path(__file__).parent.parent / "braiid" / "braiid.css"


def _standalone(src: str = "# T\n\nHello.\n", **kwargs) -> str:
    kwargs.setdefault("sidebar", False)
    return rsm.build(src, handrails=True, lint=False, standalone=True, **kwargs)


class TestStandaloneSystemFonts:
    def test_standalone_has_no_google_fonts_imports(self):
        html = _standalone()
        assert "fonts.googleapis.com" not in html
        assert "fonts.gstatic.com" not in html

    def test_braiid_css_keeps_its_google_fonts_imports(self):
        # Other projects load braiid.css on its own and need the imports.
        assert "@import url('https://fonts.googleapis.com/" in BRAIID_CSS.read_text()

    def test_folder_build_loads_google_fonts_without_waiting(self, tmp_path):
        # An @import would keep the page blank until Google answers (rsm-duk2).
        rsm.build(
            "# T\n\nHello.\n",
            handrails=True,
            lint=False,
            write_output=True,
            output_dir=str(tmp_path), sidebar=False,
        )
        css = (tmp_path / "static" / "braiid.css").read_text()
        assert "fonts.googleapis.com" not in css
        html = (tmp_path / "index.html").read_text()
        links = _re.findall(r'<link rel="preload" as="style" href="([^"]*)"[^>]*>', html)
        imports = _re.findall(r"@import url\('(https://fonts\.googleapis\.com/[^']*)'\)", BRAIID_CSS.read_text())
        assert [unescape(url) for url in links] == imports
        assert all("this.rel='stylesheet'" in tag for tag in _re.findall(r'<link rel="preload"[^>]*>', html))

    def test_standalone_sets_the_system_font_stacks(self):
        html = _standalone()
        assert f"--font-body: {SANS_STACK};" in html
        assert f"--font-heading: {SANS_STACK};" in html
        assert f"--font-mono: {MONO_STACK};" in html
        assert f"--font-body: {SERIF_STACK};" in html
        assert f"--font-heading: {SERIF_STACK};" in html

    def test_font_rules_come_after_pygments_and_before_custom_css(self, tmp_path):
        # pygments.css names "Source Code Pro" directly, so the system font
        # rules must come after it. The author's --css comes last so that it
        # can still set its own fonts.
        css = tmp_path / "mine.css"
        css.write_text(".mine { color: red; }")
        html = _standalone(custom_css=str(css))
        pygments = html.index("Solarized Light Theme")
        fonts = html.index(f"--font-mono: {MONO_STACK};")
        custom = html.index(".mine { color: red; }")
        assert pygments < fonts < custom

    def test_standalone_covers_the_reading_tiles_and_code(self):
        html = _standalone()
        assert f'.reading-ag[data-face="sans"] {{ font-family: {SANS_STACK}; }}' in html
        assert (
            f'.reading-ag[data-face="serif"] {{ font-family: {SERIF_STACK}; }}' in html
        )
        assert ".manuscriptwrapper pre,\n.manuscriptwrapper code {" in html

    def test_a_stored_legible_choice_uses_the_system_sans(self):
        # The pre-paint script applies a stored "legible" choice even though
        # the page has no Legible tile.
        html = _standalone()
        rule = html[html.rindex(':root[data-reading-typeface="legible"]') :]
        rule = rule[: rule.index("}")]
        assert f"--font-heading: {SANS_STACK};" in rule
        assert f"--font-body: {SANS_STACK};" in rule


class TestStandaloneReadingPanel:
    def test_standalone_hides_the_legible_typeface(self):
        html = _standalone(sidebar=True)
        row = html[html.index('data-control="typeface"') :]
        row = row[: row.index('data-control="size"')]
        assert 'data-value="sans"' in row
        assert 'data-value="serif"' in row
        assert 'data-value="legible"' not in row

    def test_folder_build_keeps_the_legible_typeface(self):
        html = rsm.build("# T\n\nHello.\n", handrails=True, lint=False, sidebar=True)
        assert 'data-value="legible"' in html


NETWORK_SRC = """\
# T

:video: {:path: clip.mp4}
::

:video: {:path: https://www.youtube.com/watch?v=abc}
::

:figure: {:path: https://example.com/a.png}
::

Inline :html: {:alt: x} <script src="https://example.com/inline.js"></script>::.

:htmlblock: {:alt: y}
<script src="https://cdn.example.com/block.js"></script>
::
"""


def _standalone_error(src: str, **kwargs) -> str:
    with pytest.raises(builder.RSMStandaloneError) as exc:
        _standalone(src, **kwargs)
    return str(exc.value)


class TestStandaloneRefusesNetworkContent:
    def test_each_item_is_named_with_its_line(self):
        msg = _standalone_error(NETWORK_SRC)
        assert "line 3: video file clip.mp4" in msg
        assert "line 6: YouTube video https://www.youtube.com/watch?v=abc" in msg
        assert "line 9: image https://example.com/a.png" in msg
        assert "line 12: script https://example.com/inline.js" in msg
        assert "line 14: script https://cdn.example.com/block.js" in msg

    def test_folder_build_accepts_the_same_content(self):
        html = rsm.build(NETWORK_SRC, handrails=True, lint=False, sidebar=False)
        assert "clip.mp4" in html

    def test_dark_and_static_image_urls(self):
        src = (
            "# T\n\n:figure: {\n  :path: a.png\n"
            "  :dark: https://example.com/dark.png\n"
            "  :static: https://example.com/static.png\n  :alt: A.\n}\n::\n"
        )
        msg = _standalone_error(src)
        assert "line 3: image https://example.com/dark.png" in msg
        assert "line 3: image https://example.com/static.png" in msg

    def test_script_in_a_figure_htmlblock(self):
        src = (
            "# T\n\n:figure: {:label: f}\n\n"
            '  :htmlblock:\n  <script src="https://example.com/fig.js"></script>\n'
            "  ::\n\n::\n"
        )
        assert "script https://example.com/fig.js" in _standalone_error(src)

    def test_raw_html_that_loads_from_a_url(self):
        html = (
            '<img src="https://e.com/img.png">\n'
            '<iframe src="https://e.com/frame"></iframe>\n'
            '<link rel="stylesheet" href="https://e.com/style.css">\n'
            '<picture><source srcset="https://e.com/a.webp 1x, '
            'https://e.com/b.webp 2x"></picture>\n'
            '<video poster="https://e.com/poster.png" src="https://e.com/v.mp4">'
            "</video>\n"
            "<audio src='https://e.com/a.mp3'></audio>\n"
            "<embed src=https://e.com/e.swf>\n"
            '<object data="https://e.com/o.svg"></object>\n'
            '<img srcset="https://e.com/s.png 2x">\n'
            '<div style="background: url(https://e.com/bg.png)"></div>\n'
            "<style>@import 'https://e.com/i.css'; "
            ".x { background: url('https://e.com/x.png'); }</style>\n"
        )
        src = f"# T\n\n:htmlblock: {{:alt: y}}\n{html}::\n"
        msg = _standalone_error(src)
        for item in [
            "img https://e.com/img.png",
            "iframe https://e.com/frame",
            "link https://e.com/style.css",
            "source https://e.com/a.webp",
            "source https://e.com/b.webp",
            "video https://e.com/poster.png",
            "video https://e.com/v.mp4",
            "audio https://e.com/a.mp3",
            "embed https://e.com/e.swf",
            "object https://e.com/o.svg",
            "img https://e.com/s.png",
            "div https://e.com/bg.png",
            "style https://e.com/i.css",
            "style https://e.com/x.png",
        ]:
            assert f"line 3: {item}" in msg, item

    def test_raw_html_links_and_local_files_are_allowed(self):
        src = (
            "# T\n\nSee :html: {:alt: x} "
            '<a href="https://example.com">the site</a>::.\n\n'
            ':htmlblock: {:alt: y}\n<img src="data:image/png;base64,AAAA">\n'
            '<a href="http://example.com/a.pdf">PDF</a>\n::\n'
        )
        assert "the site" in _standalone(src)

    def test_html_figure_file_is_checked(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        (tmp_path / "widget.html").write_text(
            "<div>A widget</div>\n"
            '<iframe src="https://example.com/frame"></iframe>\n'
            '<script src="https://cdn.example.com/w.js"></script>\n'
            '<a href="https://example.com">link</a>\n'
        )
        src = "# T\n\n:figure: {:label: w :path: widget.html}\n::\n"
        msg = _standalone_error(src)
        assert "widget.html, line 2: iframe https://example.com/frame" in msg
        assert "widget.html, line 3: script https://cdn.example.com/w.js" in msg
        assert ": a https://example.com" not in msg

    def test_inline_script_without_src_is_allowed(self):
        src = "# T\n\n:htmlblock: {:alt: y}\n<script>var a = 1;</script>\n::\n"
        assert "var a = 1;" in _standalone(src)

    def test_css_file_with_network_import_or_url(self, tmp_path):
        css = tmp_path / "mine.css"
        css.write_text(
            ".a { color: red; }\n"
            "@import url('https://fonts.example.com/x.css');\n"
            '@import "http://example.com/y.css";\n'
            ".b { background: url(https://example.com/bg.png); }\n"
            ".c { background: url('local.png'); }\n"
        )
        msg = _standalone_error("# T\n\nHello.\n", custom_css=str(css))
        assert "mine.css, line 2: https://fonts.example.com/x.css" in msg
        assert "mine.css, line 3: http://example.com/y.css" in msg
        assert "mine.css, line 4: https://example.com/bg.png" in msg
        assert "local.png" not in msg

    def test_cli_build_fails_and_names_the_items(self, tmp_path):
        src = tmp_path / "paper.rsm"
        src.write_text(NETWORK_SRC)
        result = subprocess.run(
            ["rsm", "build", "--no-sidebar", str(src), "--standalone"],
            cwd=tmp_path,
            capture_output=True,
            text=True,
        )
        assert result.returncode == 1
        out = result.stdout + result.stderr
        assert "line 3: video file clip.mp4" in out
        assert "line 14: script https://cdn.example.com/block.js" in out
        assert not (tmp_path / "paper.html").exists()


class TestStandaloneMissingVendoredFile:
    @pytest.mark.parametrize(
        "missing",
        [
            "jquery-3.6.0.js",
            "tooltipster.bundle.js",
            "tooltipster.bundle.css",
            "pseudocode-2.4.1.min.js",
            "pseudocode-2.4.1.min.css",
            "pygments.css",
            "rsm-standalone.js",
            "mathjax-3.2.2/tex-chtml-full.js",
            "mathjax-3.2.2/output/chtml/fonts/woff-v2",
        ],
    )
    def test_build_fails_naming_the_file(self, tmp_path, monkeypatch, missing):
        static = tmp_path / "static"
        shutil.copytree(builder.STATIC, static)
        gone = static / missing
        if gone.is_dir():
            for f in gone.iterdir():
                f.unlink()
        else:
            gone.unlink()
        monkeypatch.setattr(builder, "STATIC", static)
        assert str(gone) in _standalone_error("# T\n\nHello.\n")

    @pytest.mark.parametrize("missing", ["braiid.css", "system-fonts.css"])
    def test_build_fails_naming_a_missing_braiid_file(
        self, tmp_path, monkeypatch, missing
    ):
        braiid = tmp_path / "braiid"
        braiid.mkdir()
        for name in ("braiid.css", "system-fonts.css"):
            if name != missing:
                shutil.copy(builder.BRAIID / name, braiid / name)
        monkeypatch.setattr(builder, "BRAIID", braiid)
        assert str(braiid / missing) in _standalone_error("# T\n\nHello.\n")

    def test_no_cdn_url_in_the_builder(self):
        assert "cdn.jsdelivr.net" not in Path(builder.__file__).read_text()
