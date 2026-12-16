"""Input: HTML body -- Output: WebManuscript."""

import base64
import logging
import posixpath
import re
from abc import ABC, abstractmethod
from html import escape
from pathlib import Path
from textwrap import dedent

from . import nodes
from .asset_resolver import AssetResolver
from .manuscript import WebManuscript

logger = logging.getLogger("RSM").getChild("build")

STATIC = Path(__file__).parent / "static"
BRAIID = Path(__file__).parent.parent / "braiid"
BOOK = Path(__file__).parent.parent / "rsm_book"

_THEME_RE = re.compile(r'<body[^>]*data-theme="([^"]*)"')


def _theme_of(body: str) -> str:
    """The design system that the translator wrote on the body: "braiid" or
    "book". A page without data-theme uses BRAIID."""
    match = _THEME_RE.search(body)
    return match.group(1) if match and match.group(1) == "book" else "braiid"


def _stylesheet(theme: str) -> Path:
    """The stylesheet of a design system. Each one is complete, so a page loads
    exactly one of them."""
    return BOOK / "book.css" if theme == "book" else BRAIID / "braiid.css"


def _system_fonts(theme: str) -> Path:
    return BOOK / "system-fonts.css" if theme == "book" else BRAIID / "system-fonts.css"

# Vendored, pinned libraries in rsm/static/. libraries.js names the same files.
PSEUDOCODE_CSS = "pseudocode-2.4.1.min.css"
PSEUDOCODE_JS = "pseudocode-2.4.1.min.js"
MATHJAX_DIR = "mathjax-3.2.2"
MATHJAX_JS = f"{MATHJAX_DIR}/tex-chtml-full.js"
# MathJax's CHTML fonts, at the path MathJax looks for them beside its script.
MATHJAX_FONTS = f"{MATHJAX_DIR}/output/chtml/fonts/woff-v2"

_ASSET_REF_RE = re.compile(r'((?:src|srcset|data-static)=")(.*?)(")')

_MATH_SPAN_RE = re.compile(r'<span class="math\b[^"]*"[^>]*>\\\((.*?)\\\)</span>', re.S)

_GOOGLE_FONTS_IMPORT_RE = re.compile(
    r"@import url\('(https://fonts\.googleapis\.com/[^']*)'\);\n?"
)

_URL_RE = r"https?://[^\s\"'<>)]+"
_HTML_TAG_RE = re.compile(r"<([a-z][\w-]*)\b((?:[^>\"']|\"[^\"]*\"|'[^']*')*)>", re.I)
_HTML_ATTR_RE = re.compile(r"([^\s=/>]+)\s*=\s*(\"[^\"]*\"|'[^']*'|[^\s>]+)")
_HTML_STYLE_RE = re.compile(r"<style\b[^>]*>(.*?)</style>", re.I | re.S)
_CSS_URL_RES = [
    re.compile(rf"\burl\(\s*[\"']?\s*({_URL_RE})", re.I),
    re.compile(rf"@import\s+[\"']({_URL_RE})", re.I),
]
_WEB_PATH_RE = re.compile(r"^https?:/", re.I)
_VIDEO_EXTENSIONS = (".mp4", ".webm", ".avi", ".mov")


class RSMStandaloneError(Exception):
    """The standalone build cannot make a page that fetches nothing."""


def _missing_message(path: Path) -> str:
    return (
        f"The standalone build needs {path}, which is missing from the RSM "
        "installation. Reinstall RSM to restore it."
    )


def _required(path: Path) -> Path:
    if not path.exists():
        raise RSMStandaloneError(_missing_message(path))
    return path


def _line(node: nodes.Node) -> str:
    row = node.start_point[0]
    return f"line {row + 1}: " if row >= 0 else ""


def _web_path(path: object) -> str:
    # :dark: and :static: are kept as Path objects, and pathlib turns
    # "https://" into "https:/", so the second slash is put back.
    return re.sub(r"^(https?):/(?!/)", r"\1://", str(path), flags=re.I)


def _asset_network_items(node: nodes.Asset) -> list[str]:
    path = _web_path(node.path)
    lower = path.lower()
    items = []
    if "youtube.com/watch" in lower or "youtu.be/" in lower:
        items.append(f"YouTube video {path}")
    elif lower.endswith(_VIDEO_EXTENSIONS):
        items.append(f"video file {path}")
    elif _WEB_PATH_RE.match(path):
        items.append(f"image {path}")
    for extra in (node.dark, node.static):
        if extra is not None and _WEB_PATH_RE.match(_web_path(extra)):
            items.append(f"image {_web_path(extra)}")
    return items


def _css_urls(css: str) -> list[tuple[int, str]]:
    return [
        (m.start(), m.group(1)) for regex in _CSS_URL_RES for m in regex.finditer(css)
    ]


def _attr_urls(tag: str, name: str, value: str) -> list[str]:
    """The web addresses that the browser loads for one attribute of a tag.
    An href loads something only on <link>, so a link to a page is allowed."""
    if name in ("src", "poster") or (name, tag) in (
        ("data", "object"),
        ("href", "link"),
    ):
        return [value] if re.match(_URL_RE, value, re.I) else []
    if name in ("srcset", "imagesrcset"):
        return [url.rstrip(",") for url in re.findall(_URL_RE, value, re.I)]
    if name == "style":
        return [url for _, url in _css_urls(value)]
    return []


def _html_network_items(html: str) -> list[tuple[int, str]]:
    """Each web address that the browser loads for this HTML, as its offset in
    the HTML and "tag address"."""
    items = []
    for tag in _HTML_TAG_RE.finditer(html):
        name = tag.group(1).lower()
        for attr in _HTML_ATTR_RE.finditer(tag.group(2)):
            value = attr.group(2).strip("\"'").strip()
            for url in _attr_urls(name, attr.group(1).lower(), value):
                items.append((tag.start(), f"{name} {url}"))
    for style in _HTML_STYLE_RE.finditer(html):
        for offset, url in _css_urls(style.group(1)):
            items.append((style.start(1) + offset, f"style {url}"))
    return sorted(items)


def _html_file_network_items(path: str, asset_resolver: AssetResolver) -> list[str]:
    html = asset_resolver.resolve_asset(path)
    if not isinstance(html, str):
        return []
    return [
        f"{path}, line {html.count(chr(10), 0, offset) + 1}: {item}"
        for offset, item in _html_network_items(html)
    ]


def find_network_content(
    tree: nodes.Manuscript,
    custom_css: str | None,
    asset_resolver: AssetResolver,
) -> list[str]:
    """Every item that a standalone page would have to load from outside the
    file, each as "line N: what it is". The standalone page is one file that
    fetches nothing, so it cannot hold a video file, a YouTube video, an image
    from a URL, raw HTML that loads anything from a URL (in the document or in
    a figure's HTML file), or a stylesheet or image that the author's CSS loads
    from a URL."""
    items = []
    for node in tree.traverse():
        if isinstance(node, nodes.Figure) and str(node.path).lower().endswith(".html"):
            items += _html_file_network_items(str(node.path), asset_resolver)
        if isinstance(node, nodes.Asset):
            items += [_line(node) + item for item in _asset_network_items(node)]
        htmls = []
        if isinstance(node, nodes.RawHtml | nodes.HtmlBlock):
            htmls.append(node.html)
        # The parser moves a figure's :htmlblock: out of its children.
        if isinstance(node, nodes.Figure) and node.htmlblock is not None:
            htmls.append(node.htmlblock.html)
        for html in htmls:
            items += [_line(node) + item for _, item in _html_network_items(html)]
    if custom_css and Path(custom_css).exists():
        name = Path(custom_css).name
        for number, text in enumerate(Path(custom_css).read_text().splitlines(), 1):
            for regex in _CSS_URL_RES:
                for url in regex.findall(text):
                    items.append(f"{name}, line {number}: {url}")
    return items


def network_content_error(items: list[str]) -> RSMStandaloneError:
    listed = "\n".join(f"  {item}" for item in items)
    return RSMStandaloneError(
        "A standalone page is one file that loads nothing from outside it, "
        "but these items need other files or the network:\n"
        f"{listed}\n"
        "Remove them, or build without --standalone."
    )


class BaseBuilder(ABC):
    """Use HTML body as a string and create a WebManuscript."""

    _SCRIPT_SRC_RE = re.compile(
        r'<script\b[^>]*\bsrc=["\']([^"\']+)["\'][^>]*>\s*</script>'
    )

    def __init__(
        self,
        asset_resolver: AssetResolver | None = None,
        outname: str = "index.html",
        custom_css: str | None = None,
        theme_toggle: bool = True,
        menu_position: str = "left",
    ) -> None:
        self.body: str | None = None
        self.html: str | None = None
        self.web: WebManuscript | None = None
        self.outname: str = outname
        self.custom_css: str | None = custom_css
        self.theme_toggle: bool = theme_toggle
        self.menu_position: str = menu_position
        # The manuscript's :plain-title:, set by the app before build().
        self.plain_title: str = ""
        # Default to disk-based asset resolver if none provided
        if asset_resolver is None:
            from .asset_resolver import AssetResolverFromDisk

            asset_resolver = AssetResolverFromDisk()
        self.asset_resolver = asset_resolver

    def deduplicate_scripts(self, body: str) -> str:
        """Remove duplicate <script src="..."> tags, keeping the first occurrence of each URL."""
        seen: set[str] = set()

        def _replace(match: re.Match[str]) -> str:
            url = match.group(1)
            if url in seen:
                return ""
            seen.add(url)
            return match.group(0)

        return self._SCRIPT_SRC_RE.sub(_replace, body)

    def build(self, body: str, src: Path | None = None) -> WebManuscript:
        logger.info("Building...")
        self.body = self.deduplicate_scripts(body)
        self.web = WebManuscript(src)
        self.web.body = self.body

        logger.debug("Searching required static assets...")
        self.required_assets: list[str] = []
        self.find_required_assets()
        self.relocate_asset_refs()

        logger.debug("Building main file...")
        self.make_main_file()
        return self.web

    @abstractmethod
    def make_main_file(self) -> None:
        pass

    def find_required_assets(self) -> None:
        """Collect the user assets the document references by a relative path
        (figure images, video and static fallbacks, from src, srcset and
        data-static). http(s) and data: URLs are external, absolute paths
        are left alone, and a reference starting with # points into the page
        itself, so all three are skipped. FolderBuilder copies these into
        the output folder so it is self-contained and can be moved."""
        refs = [ref for _, ref, _ in _ASSET_REF_RE.findall(str(self.body))]
        seen: dict[str, None] = {}
        for ref in refs:
            if not ref or ref.startswith(("http://", "https://", "data:", "/", "#")):
                continue
            seen[ref] = None  # dedupe, preserve document order
        self.required_assets = list(seen)

    def relocate_asset_refs(self) -> None:  # noqa: B027 (optional hook, not abstract)
        """Hook for builders that move user assets in the output. No-op here."""


class HTMLBuilder(BaseBuilder):
    """Base class for builders that output HTML files.

    Produces a single index.html file that links RSM's files from static/ and
    the custom CSS from assets/, both relative to the page, so the output works
    at any address. Subclasses can override make_html_header() to customize
    resource URLs.
    """

    body: str
    web: WebManuscript

    def make_main_file(self) -> None:
        body = self.body.strip()
        if self.theme_toggle:
            body = self._inject_dark_mode_button(body)

        # Extract data-accent, data-theme and data-lang from body tag and move
        # them to the html tag
        accent_match = re.search(r'<body[^>]*data-accent="([^"]*)"', body)
        accent_attr = f' data-accent="{accent_match.group(1)}"' if accent_match else ""
        theme_match = _THEME_RE.search(body)
        if theme_match:
            accent_attr += f' data-theme="{theme_match.group(1)}"'

        lang_match = re.search(r'<body[^>]*data-lang="([^"]*)"', body)
        lang_value = lang_match.group(1) if lang_match else "en"

        html = str(
            f'<!DOCTYPE html>\n<html lang="{lang_value}"{accent_attr}>\n\n'
            + self.make_html_header()
            + "\n"
            + body
            + "\n\n"
            + self.make_html_footer()
            + "</html>\n"
        )
        self.web.writetext(self.outname, html)
        self.web.html = html

    def _inject_dark_mode_button(self, body: str) -> str:
        """No-op: light/dark is now a control in the sidebar's Reading tab, not a
        standalone chrome button. Kept so existing call sites stay valid."""
        return body

    def _sidebar_preload_script(self) -> str:
        """A pre-paint script that reserves the sidebar's column space, for pages
        built with the sidebar only. sidebar.js sets html.has-rail on load, but
        that is after first paint, so the reserved margin would appear late and
        shift the column. Setting it here, before paint, keeps the column in
        place. With scripting off it never runs, so nothing is reserved and the
        strip stays hidden (braiid.css keys both on has-rail)."""
        if 'class="rail-strip"' not in (self.body or ""):
            return ""
        return (
            "\n  <script>\n"
            "    document.documentElement.classList.add('has-rail');\n"
            "  </script>\n"
        )

    def _touch_preload_script(self) -> str:
        """A pre-paint script that marks a touch device (no hover, coarse
        pointer) with html.touch, which braiid.css and the reader scripts key
        the touch look and behaviour on. This is the first value only: touch.js
        then sets the class on a press of a finger or a pen and removes it on a
        press of a mouse. A page that shows RSM in a frame can set the class
        itself and keep it with html[data-touch-fixed]."""
        return (
            "\n  <script>\n"
            "    if (window.matchMedia('(hover: none) and (pointer: coarse)').matches)\n"
            "      document.documentElement.classList.add('touch');\n"
            "  </script>\n"
        )

    def _asides_preload_script(self) -> str:
        """A pre-paint script that marks a page with asides, so braiid.css hands
        them to asides.js (closed on narrow screens, in the margin on wide ones)
        from the first paint, with no jump. With scripting off it never runs and
        every aside stays open below its paragraph."""
        if 'data-note-kind="aside"' not in (self.body or ""):
            return ""
        return (
            "\n  <script>\n"
            "    document.documentElement.classList.add('has-asides');\n"
            "  </script>\n"
        )

    def _loading_preload_script(self) -> str:
        """A pre-paint script that hides the page below its title, author block
        and abstract until onload.js has laid it out (rsm-hc8). onload.js calls
        __rsmReveal when the layout has settled; the timeout shows the page if
        that never happens. Before the timeout shows the page, it calls
        __rsmPlace, which onload.js defines, to scroll to the link's target
        (rsm-y87). With scripting off it never runs and nothing is hidden."""
        if 'class="rsm-loading-spinner"' not in (self.body or ""):
            return ""
        return (
            "\n  <script>\n"
            "    (function() {\n"
            "      var root = document.documentElement;\n"
            "      root.classList.add('rsm-loading');\n"
            "      window.__rsmReveal = function() {\n"
            "        if (!root.classList.contains('rsm-loading')) return;\n"
            "        root.classList.remove('rsm-loading');\n"
            "        root.classList.add('rsm-revealing');\n"
            "        setTimeout(function() {\n"
            "          root.classList.remove('rsm-revealing');\n"
            "          window.__rsmShown = true;\n"
            "        }, 400);\n"
            "      };\n"
            "      setTimeout(function() {\n"
            "        if (!root.classList.contains('rsm-loading')) return;\n"
            "        if (window.__rsmPlace) window.__rsmPlace();\n"
            "        window.__rsmReveal();\n"
            "      }, 3000);\n"
            "    })();\n"
            "  </script>\n"
        )

    def _margin_preload_script(self) -> str:
        """A pre-paint script that sets html.has-margin. braiid.css gives a page
        without the sidebar the margin column only while that class is set,
        because margin.js places the items in it. With scripting off it never
        runs, so the text stays centered and every aside and caption stays
        under its block."""
        return (
            "\n  <script>\n"
            "    document.documentElement.classList.add('has-margin');\n"
            "  </script>\n"
        )

    def _toc_switch_preload_script(self) -> str:
        """A pre-paint script that shows the table of contents' list/graph
        buttons from the first paint. tocarcs.js also sets html.has-toc-switch
        when it wires them. With scripting off it never runs and braiid.css
        keeps the buttons hidden, since they cannot work."""
        if 'class="toc-switch"' not in (self.body or ""):
            return ""
        return (
            "\n  <script>\n"
            "    document.documentElement.classList.add('has-toc-switch');\n"
            "  </script>\n"
        )

    def _google_fonts_links(self) -> str:
        """Links that load the Google Fonts named by the @imports of the page's
        stylesheet (braiid.css or book.css).

        With an @import, the browser waits for the fonts' stylesheet before it
        draws the page, so the page stays blank when Google does not answer
        (rsm-duk2). The browser does not wait for a preload before it draws the
        page or fires the load event. The onload attribute turns the preload
        into a stylesheet once it arrives, and the text then switches from the
        fallback fonts to the real ones. libraries.js finds the links by
        data-rsm-fonts, and onerror marks a link whose fonts will not come.
        Without JavaScript the onload never runs and the page keeps the
        fallback fonts. FolderBuilder writes the stylesheet into static/
        without these @imports. Other projects load braiid.css on its own, so
        the stylesheets keep them."""
        path = _stylesheet(_theme_of(self.body))
        css = path.read_text() if path.exists() else ""
        return "".join(
            f'          <link rel="preload" as="style" href="{escape(url)}" data-rsm-fonts'
            " onload=\"this.onload=null;this.rel='stylesheet'\""
            " onerror=\"this.dataset.rsmFonts='failed'\" />\n"
            for url in _GOOGLE_FONTS_IMPORT_RE.findall(css)
        )

    def make_html_header(self) -> str:
        google_fonts_links = self._google_fonts_links()
        custom_css_link = ""
        if self.custom_css:
            custom_css_filename = Path(self.custom_css).name
            custom_css_link = f'  <link rel="stylesheet" type="text/css" href="assets/{custom_css_filename}" />\n'

        menu_position_style = ""
        if self.menu_position == "right":
            menu_position_style = dedent("""\

          <style>
            .manuscriptwrapper .hr .hr-menu-zone .hr-menu {
              left: 32px !important;
            }
            .manuscriptwrapper .hr.hr-offset .hr-menu-zone .hr-menu {
              left: 16px !important;
            }
          </style>
        """)

        dark_mode_script = ""
        if self.theme_toggle:
            dark_mode_script = dedent("""\

          <script>
            // Apply saved reading preferences before first paint (typeface,
            // size, line height, width, and light/dark). The interactive
            // controls live in the sidebar's Reading tab. With no stored value
            // for a control we set nothing, so the document keeps its built-in
            // default (typeface comes from the body's data-typography).
            (function() {
              var prefs = {};
              try { prefs = JSON.parse(localStorage.getItem('rsm-reading') || '{}') || {}; } catch (e) {}
              var root = document.documentElement;
              ['typeface', 'size', 'leading', 'measure'].forEach(function(c) {
                if (prefs[c]) root.setAttribute('data-reading-' + c, prefs[c]);
              });
              var theme = prefs.theme || localStorage.getItem('rsm-theme');
              // No stored choice: follow the OS via CSS color-scheme, no class.
              if (theme === 'dark') root.classList.add('dark-theme');
              else if (theme === 'light') root.classList.add('light-theme');
            })();
          </script>
        """)

        sidebar_preload = (
            self._sidebar_preload_script()
            + self._touch_preload_script()
            + self._asides_preload_script()
            + self._margin_preload_script()
            + self._toc_switch_preload_script()
            + self._loading_preload_script()
        )

        header = dedent(
            f"""\
        <head>
          <meta charset="utf-8" />
          <meta name="viewport" content="width=device-width, initial-scale=1.0" />
          <meta name="generator" content="RSM 0.0.1 https://github.com/leotrs/rsm" />

{google_fonts_links}          <link rel="stylesheet" type="text/css" href="static/{_stylesheet(_theme_of(self.body)).name}" />
          <style>@import url("static/tooltipster.bundle.css") layer(vendor);</style>
          <link rel="stylesheet" href="static/{PSEUDOCODE_CSS}">
{custom_css_link}{menu_position_style}
          <script src="static/jquery-3.6.0.js"></script>
          <script src="static/tooltipster.bundle.js"></script>
          <script type="module">
            import {{ onload }} from './static/onload.js';
            window.addEventListener('load', (ev) => {{window.lsp_ws = onload();}});
          </script>{dark_mode_script}{sidebar_preload}

          <title>__TITLE_PLACEHOLDER__</title>
        </head>
        """
        )
        title = self._extract_title()
        header = header.replace("__TITLE_PLACEHOLDER__", title)
        return header

    def make_html_footer(self) -> str:
        return ""

    def _extract_title(self) -> str:
        """The text of the first <h1>, for <title>, which cannot hold markup.

        Each piece of math becomes its TeX source between dollar signs, as on
        arXiv. The text keeps its HTML escapes, since <title> needs them too.
        A :plain-title: replaces all of this.
        """
        if self.plain_title:
            return escape(self.plain_title, quote=False)
        mobj = re.search(r"<h1>(.*?)</h1>", self.body, re.S)
        if mobj is None:
            return ""
        title = _MATH_SPAN_RE.sub(r"$\1$", mobj.group(1))
        return " ".join(re.sub(r"<[^>]*>", "", title).split())


class StandaloneBuilder(HTMLBuilder):
    """Builder that produces a single self-contained HTML file.

    This is the offline mode: the file fetches nothing. All RSM JavaScript is
    inlined, and so are braiid.css and the vendored third-party libraries in
    static/ (jQuery, Tooltipster, MathJax and its fonts, pseudocode.js). The
    page uses system fonts (braiid/system-fonts.css) in place of the Google
    Fonts that the folder build loads. If one of these files is missing, the
    build stops with RSMStandaloneError, because a standalone page cannot load
    the file from anywhere else.
    """

    def _read_static(self, relpath: str) -> str:
        return _required(STATIC / relpath).read_text()

    def _get_inline_js(self) -> str:
        """Read the bundled RSM JavaScript for inlining."""
        return self._read_static("rsm-standalone.js")

    def _get_custom_css_inline(self) -> str:
        """Read custom CSS and return as inline <style> tag."""
        if not self.custom_css:
            return ""

        custom_css_path = Path(self.custom_css)
        if custom_css_path.exists():
            css_content = custom_css_path.read_text()
            return f"<style>\n{css_content}\n  </style>\n  "
        else:
            logger.warning(f"Custom CSS file not found: {self.custom_css}")
            return ""

    def _get_pygments_css_inline(self) -> str:
        """Read pygments.css for inlining in standalone output."""
        return f"<style>\n{self._read_static('pygments.css')}\n  </style>\n  "

    def _get_system_fonts_css_inline(self) -> str:
        """The system font stacks. They come after pygments.css, which names
        its font directly, and before the author's CSS, which can still set
        its own fonts."""
        css = _required(_system_fonts(_theme_of(self.body))).read_text()
        return f"<style>\n{css}\n  </style>\n  "

    def _get_braiid_css_inline(self) -> str:
        """Inline the page's stylesheet (braiid.css or book.css) without its
        @imports. pygments.css is inlined separately, and its unlayered copy
        already wins the cascade. The Google Fonts imports would fetch fonts,
        and system-fonts.css replaces them."""
        css = _required(_stylesheet(_theme_of(self.body))).read_text()
        css = css.replace("@import url('pygments.css') layer(base);", "")
        css = _GOOGLE_FONTS_IMPORT_RE.sub("", css)
        return f"<style>\n{css}\n  </style>"

    def _get_inline_script(self, filename: str) -> str:
        """Inline a vendored library from static/ as a <script> block."""
        return f"<script>\n{self._read_static(filename)}\n  </script>"

    def _get_pseudocode_css_inline(self) -> str:
        """Inline the vendored, pinned pseudocode.js CSS."""
        return f"<style>\n{self._read_static(PSEUDOCODE_CSS)}\n  </style>"

    def _get_tooltipster_css_inline(self) -> str:
        """Inline the vendored tooltipster CSS in the vendor cascade layer, so
        BRAIID's base-layer tooltip theme wins (rsm-3y7). Both build modes use
        this same vendored file, so they cannot diverge (the CDN build used to
        ship no theme and the local build the shadow theme)."""
        css = self._read_static("tooltipster.bundle.css")
        return f"<style>\n@layer vendor {{\n{css}\n}}\n  </style>"

    def _get_mathjax_inline(self) -> str:
        """MathJax as a function libraries.js calls once its config is set, with
        each font as a data URI so the file needs no network for math."""
        js = self._read_static(MATHJAX_JS)
        fonts = sorted(_required(STATIC / MATHJAX_FONTS).glob("*.woff"))
        if not fonts:
            raise RSMStandaloneError(_missing_message(STATIC / MATHJAX_FONTS))
        for font in fonts:
            data = base64.b64encode(font.read_bytes()).decode("ascii")
            js = js.replace(f"%%URL%%/{font.name}", f"data:font/woff;base64,{data}")
        return f"<script>\nwindow.__rsmMathJax = function () {{\n{js}\n}};\n  </script>"

    def make_html_header(self) -> str:
        inline_js = self._get_inline_js()
        braiid_css_inline = self._get_braiid_css_inline()
        tooltipster_css_inline = self._get_tooltipster_css_inline()
        jquery_inline = self._get_inline_script("jquery-3.6.0.js")
        tooltipster_js_inline = self._get_inline_script("tooltipster.bundle.js")
        # libraries.js skips its network load when window.__rsmMathJax and
        # window.pseudocode already exist, so these make the math work offline.
        mathjax_inline = self._get_mathjax_inline()
        pseudocode_js_inline = self._get_inline_script(PSEUDOCODE_JS)
        pseudocode_css_inline = self._get_pseudocode_css_inline()
        custom_css_inline = self._get_custom_css_inline()
        pygments_css_inline = self._get_pygments_css_inline()
        system_fonts_css_inline = self._get_system_fonts_css_inline()

        menu_position_style = ""
        if self.menu_position == "right":
            menu_position_style = """
  <style>
    .manuscriptwrapper .hr .hr-menu-zone .hr-menu {
      left: 32px !important;
    }
    .manuscriptwrapper .hr.hr-offset .hr-menu-zone .hr-menu {
      left: 16px !important;
    }
  </style>
"""

        dark_mode_script = ""
        if self.theme_toggle:
            dark_mode_script = """
  <script>
    // Apply saved reading preferences before first paint; controls live in the
    // sidebar's Reading tab. With no stored value for a control we set nothing,
    // so the document keeps its built-in default (typeface comes from the
    // body's data-typography).
    (function() {
      var prefs = {};
      try { prefs = JSON.parse(localStorage.getItem('rsm-reading') || '{}') || {}; } catch (e) {}
      var root = document.documentElement;
      ['typeface', 'size', 'leading', 'measure'].forEach(function(c) {
        if (prefs[c]) root.setAttribute('data-reading-' + c, prefs[c]);
      });
      var theme = prefs.theme || localStorage.getItem('rsm-theme');
      // No stored choice: follow the OS via CSS color-scheme, no class.
      if (theme === 'dark') root.classList.add('dark-theme');
      else if (theme === 'light') root.classList.add('light-theme');
    })();
  </script>
"""

        sidebar_preload = (
            self._sidebar_preload_script()
            + self._touch_preload_script()
            + self._asides_preload_script()
            + self._margin_preload_script()
            + self._toc_switch_preload_script()
            + self._loading_preload_script()
        )

        header = f"""\
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <meta name="generator" content="RSM 0.0.1 https://github.com/leotrs/rsm" />

  {braiid_css_inline}
  {tooltipster_css_inline}
  {pseudocode_css_inline}
  {pygments_css_inline}{system_fonts_css_inline}{custom_css_inline}{menu_position_style}
  {jquery_inline}
  {tooltipster_js_inline}
  {mathjax_inline}
  {pseudocode_js_inline}
  <script>
{inline_js}
  </script>
  <script>
    window.addEventListener('load', function() {{ RSM.onload(null); }});
  </script>{dark_mode_script}{sidebar_preload}

  <title>__TITLE_PLACEHOLDER__</title>
</head>
"""
        title = self._extract_title()
        header = header.replace("__TITLE_PLACEHOLDER__", title)
        return header


class FolderBuilder(HTMLBuilder):
    """Builder that outputs an HTML file, a static/ folder and an assets/ folder.

    static/ holds RSM's own files only, and a rebuild may overwrite it. assets/
    holds the author's files: the custom CSS and every file the document
    references by a relative path, kept at that path under assets/ (figs/x.png
    becomes assets/figs/x.png). Every link is relative to the page.
    """

    def build(self, body: str, src: Path | None = None) -> WebManuscript:
        super().build(body, src)
        logger.debug("Moving default RSM assets...")
        self.mount_static()
        if self.required_assets:
            logger.debug("Registering user assets for copy...")
            self.register_asset_copies()
        return self.web

    def mount_static(self) -> None:
        working_path = Path(__file__).parent.absolute()
        source_path = (working_path / "static").resolve()

        self.web.makedir("static")
        for fn in source_path.iterdir():
            if fn.suffix in {".js", ".css"}:
                self.web.writetext(f"static/{fn.name}", fn.read_text())

        # MathJax finds its fonts by a path relative to its script, so its
        # folder keeps its layout.
        for fn in sorted((source_path / MATHJAX_DIR).rglob("*")):
            dest = f"static/{fn.relative_to(source_path).as_posix()}"
            if fn.suffix == ".js":
                self.web.writetext(dest, fn.read_text())
            elif fn.suffix == ".woff":
                self.web.copy_asset(fn, dest)

        # Copy the stylesheet of the page's design system, BRAIID or Book. The
        # page head loads its fonts without blocking the first paint (see
        # HTMLBuilder._google_fonts_links).
        css_path = _stylesheet(_theme_of(self.body))
        if css_path.exists():
            css = _GOOGLE_FONTS_IMPORT_RE.sub("", css_path.read_text())
            self.web.writetext(f"static/{css_path.name}", css)
        else:
            logger.warning(f"Stylesheet not found at: {css_path}")

        if self.custom_css:
            custom_css_path = Path(self.custom_css)
            if custom_css_path.exists():
                self.web.writetext(
                    f"assets/{custom_css_path.name}", custom_css_path.read_text()
                )
            else:
                logger.warning(f"Custom CSS file not found: {self.custom_css}")

    @staticmethod
    def _asset_dest(ref: str) -> str:
        """Where a referenced user file goes in the output. A path that climbs
        out of the source folder (../x.png) keeps its reference, and the Writer
        warns that it cannot copy it, as it did before assets/ existed."""
        norm = posixpath.normpath(ref)
        if norm == ".." or norm.startswith("../"):
            return ref
        return f"assets/{norm}"

    def relocate_asset_refs(self) -> None:
        dests = {ref: self._asset_dest(ref) for ref in self.required_assets}

        def _replace(match: re.Match[str]) -> str:
            ref = match.group(2)
            if ref not in dests:
                return match.group(0)
            return match.group(1) + dests[ref] + match.group(3)

        self.body = _ASSET_REF_RE.sub(_replace, self.body)
        self.web.body = self.body

    def register_asset_copies(self) -> None:
        """Record each referenced user asset so the Writer copies it into
        assets/ in the output folder. The source is the path as resolved from
        the build's working directory."""
        for ref in self.required_assets:
            self.web.copy_asset(Path(ref).resolve(), self._asset_dest(ref))
