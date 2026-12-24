"""Applications that execute the steps of the RSM file processing pipeline.

Classes in this module use the steps implemented elsewhere (:mod:`rsm.reader`,
:mod:`rsm.tsparser`, etc) and actually execute those steps, feeding the output of one
step into the next.  The base class for all of these is :class:`RSMApp`, which stores
the sequence of steps and executes them all via a ``run()`` method.

The three main applications provided currently are :func:`make`, :func:`render`, and
:func:`lint`.  These simply instantiate an object of class :class:`FullBuildApp`,
:class:`LinterApp`, :class:`ProcessorApp`, respectively, and call their ``run()``
method.

The functions :func:`make`, :func:`render`, and :func:`lint` can be called directly via
``rsm.make()``, ``rsm.render()``, and ``rsm.lint()``.  They each receive RSM source
(either a string or a path to a file), run the application, and return the result.  For
more control over the execution, or post-execution inspection, instantiate the
appropriate class manually.  For example, this:

.. code-block:: python

   >>> src = "Hello, RSM!"
   >>> html = rsm.build(source=src)

Is essentially equivalent to the following:

.. code-block:: python

   >>> app = FullBuildApp(plain=src)
   >>> html = app.run()

Except that now, ``app`` can be inspected:

.. code-block:: python

   >>> print(app.parser.ast.sexp())
   (Manuscript
     (Paragraph
       (Text)))

The module :mod:`rsm.cli` exposes these apps as command line utilities.

The RSM library code (i.e. all of the previous modules) does not itself set up any
logging facilities.  This is at `recommendation
<https://docs.python.org/3/howto/logging-cookbook.html#adding-handlers-other-than-nullhandler-to-a-logger-in-a-library>`_
of the Python standard library.  Instead, this module uses the functions in
:mod:`rsm.rsmlogger` before executing an application.  In other words, manually handling
RSM source with classes such as :class:`rsm.tsparser.TSParser` or
:class:`rsm.transformer.Transformer` will not issue any logging messages, while calling
the ``run()`` method on an :class:`RSMApp` instance will.

"""

import json
import os
import logging
import re
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any, Generic, NamedTuple, TypeVar

from rsm import (
    builder,
    linter,
    nodes,
    reader,
    rsmlogger,
    transformer,
    translator,
    tsparser,
    writer,
)
from rsm import (
    pandoc as pandoc_module,
)
from rsm.asset_resolver import AssetResolver
from rsm.manuscript import WebManuscript
from rsm.tsparser import RSMParserError

from .rsmlogger import GatherHandler

logger = logging.getLogger("RSM")


def _parse_html_to_structured(html: str) -> dict:
    """Parse full HTML document into structured components.

    Parameters
    ----------
    html : str
        Complete HTML document with <html><head>...</head><body>...</body></html>

    Returns
    -------
    dict
        Dictionary with keys 'head', 'body', 'init_script'
    """
    import re

    # Extract head content (everything inside <head>...</head>)
    head_match = re.search(r"<head>(.*?)</head>", html, re.DOTALL)
    if not head_match:
        raise RSMApplicationError("No <head> section found in HTML document")

    head_content = head_match.group(1).strip()

    # Extract body content (everything inside <body>...</body>)
    # Use greedy .* to match the LAST </body> tag, not the first
    # (embedded HTML assets like Plotly charts contain their own </body> tags)
    body_match = re.search(r"<body[^>]*>(.*)</body>", html, re.DOTALL)
    if not body_match:
        raise RSMApplicationError("No <body> section found in HTML document")

    body_content = body_match.group(1).strip()

    # Extract external script tags from body content and add to head
    # This handles scripts added by HTML assets (like Plotly CDN)
    external_scripts = []
    script_pattern = r'<script[^>]*src=["\']([^"\']+)["\'][^>]*></script>'
    re.findall(script_pattern, body_content)

    for script_match in re.finditer(script_pattern, body_content):
        script_tag = script_match.group(0)
        src = script_match.group(1)

        # Only move external scripts (CDN URLs) to head
        if src.startswith(("http://", "https://", "//")):
            external_scripts.append(script_tag)
            # Remove from body content
            body_content = body_content.replace(script_tag, "")

    # Extract execution scripts from after </html> (created by _process_html_with_scripts)
    asset_init_scripts = []
    html_end = html.find("</html>")
    if html_end != -1:
        post_html_content = html[html_end:]

        # Extract CDN URLs for head injection
        src_pattern = r"script_[^.]+\.src\s*=\s*['\"]([^'\"]+)['\"]"
        execution_script_urls = re.findall(src_pattern, post_html_content)

        for url in execution_script_urls:
            if url.startswith(("http://", "https://", "//")):
                script_tag = f'<script src="{url}"></script>'
                external_scripts.append(script_tag)

        # Extract the full IIFE content for execution
        # The IIFE is wrapped in <script>...</script> after </html>
        script_content_pattern = r"<script>\s*(.*?)\s*</script>"
        script_matches = re.findall(
            script_content_pattern, post_html_content, re.DOTALL
        )
        for script_content in script_matches:
            if script_content.strip():
                asset_init_scripts.append(script_content.strip())

    # Add external scripts to head content
    if external_scripts:
        head_content = head_content + "\n" + "\n".join(external_scripts)

    # Clean up any extra whitespace in body content
    body_content = body_content.strip()

    # Combine asset scripts into init_script for frontend execution
    init_script = "\n".join(asset_init_scripts) if asset_init_scripts else ""

    return {"head": head_content, "body": body_content, "init_script": init_script}


class RSMApplicationError(Exception):
    pass


class Task(NamedTuple):
    """A step in a :class:`Pipeline`."""

    name: str
    obj: Any
    run: Callable


class Pipeline:
    """A sequence of :class:`Task` instances executed one after the other."""

    def __init__(self, tasks: list[Task]):
        self.tasks: list[Task] = []
        for t in tasks:
            self.add_task(t)

    def add_task(self, task: Task) -> None:
        """Add a task at the end of the current pipeline."""
        self.tasks.append(task)
        setattr(self, task.name, task.obj)

    def pop_task(self) -> Task:
        """Remove and return the last task."""
        task = self.tasks.pop()
        delattr(self, task.name)
        return task

    def run(self, initial_args: Any = None) -> Any:
        """Execute every task in the pipeline serially."""
        res = initial_args
        for _, _, call in self.tasks:
            if isinstance(res, dict):
                res = call(**res)
            elif isinstance(res, list | tuple):
                res = call(*res)
            elif res is None:
                res = call()
            else:
                res = call(res)
        return res


T = TypeVar("T")


def log_parser_error(error: RSMParserError) -> None:
    logger.error(f"There was an error: {error}", extra=error.position)


class RSMApp(Pipeline, Generic[T]):
    """A pipeline whose result is a T, or None when the source cannot be parsed."""

    default_log_level = logging.WARNING

    def __init__(
        self,
        tasks: list[Task] | None = None,
        loglevel: int = default_log_level,
        log_format: str = "rsm",
        log_time: bool = True,
        log_lineno: bool = True,
        source_name: str = rsmlogger.STRING_SOURCE_NAME,
    ):
        rsmlogger.config_rsm_logger(
            loglevel, log_format, log_time, log_lineno, source_name
        )
        logger.info("Application started")
        logger.info("Configuring...")
        # self.config = self.config.configure()
        super().__init__(tasks or [])

    def run(self, initial_args: Any = None) -> T | None:
        try:
            result: T = super().run(initial_args)
        except RSMParserError as e:
            log_parser_error(e)
            return None
        logger.info("Done.")
        return result

    def _setup_handler(self) -> None:
        target = logging.StreamHandler()
        target.setLevel(logging.WARNING)
        handler = GatherHandler([logging.WARNING], target)
        logger.addHandler(handler)

    @property
    def logs(self) -> list:
        return []


class _SourceApp(RSMApp[T]):
    """Read and parse RSM source. Subclasses add the tasks that produce a T."""

    # Set by add_task, which stores each task's object under the task's name.
    transformer: transformer.Transformer

    def __init__(
        self,
        srcpath: Path | str | None = None,
        plain: str = "",
        loglevel: int = RSMApp.default_log_level,
        log_format: str = "rsm",
        log_time: bool = True,
        log_lineno: bool = True,
        strict: bool = False,
        root_dir: Path | None = None,
        theme: str | None = None,
    ):
        self._validate_srcpath_and_plain(srcpath, plain)

        tasks = []
        if not plain:
            tasks.append(Task("reader", r := reader.Reader(), lambda: r.read(srcpath)))
        else:
            tasks.append(Task("dummy", None, lambda: plain))

        tasks += [
            Task("parser", p := tsparser.TSParser(), p.parse),
            Task(
                "transformer",
                t := transformer.Transformer(
                    root_dir=root_dir, strict=strict, parser=p, theme=theme
                ),
                t.transform,
            ),
        ]
        super().__init__(
            tasks,
            loglevel,
            log_format,
            log_time,
            log_lineno,
            str(srcpath) if srcpath else rsmlogger.STRING_SOURCE_NAME,
        )

    @staticmethod
    def _validate_srcpath_and_plain(srcpath: Path | str | None, plain: str) -> None:
        if (not srcpath and not plain) or (srcpath and plain):
            raise RSMApplicationError("Must specify exactly one of srcpath, plain")


class ParserApp(_SourceApp[nodes.Manuscript]):
    pass


class LinterApp(ParserApp):
    def __init__(
        self,
        srcpath: Path | str | None = None,
        plain: str = "",
        log_format: str = "rsm",
        log_time: bool = True,
        log_lineno: bool = True,
    ):
        super().__init__(
            srcpath, plain, linter.Linter.LINT_LVL, log_format, log_time, log_lineno
        )
        mylinter = linter.Linter()
        self.add_task(Task("linter", mylinter, mylinter.lint))


class ProcessorApp(_SourceApp[str]):
    def __init__(
        self,
        srcpath: Path | str | None = None,
        plain: str = "",
        loglevel: int = RSMApp.default_log_level,
        log_format: str = "rsm",
        log_time: bool = True,
        log_lineno: bool = True,
        handrails: bool = False,
        source_offsets: bool = True,
        copy_source: bool = True,
        run_linter: bool = False,
        asset_resolver: AssetResolver | None = None,
        standalone: bool = False,
        strict: bool = False,
        root_dir: Path | None = None,
        sidebar: bool = False,
        theme: str | None = None,
        highlights: bool = True,
    ):
        super().__init__(
            srcpath,
            plain,
            loglevel,
            log_format,
            log_time,
            log_lineno,
            strict,
            root_dir,
            theme,
        )
        self.asset_resolver = asset_resolver
        if run_linter:
            self.add_task(
                Task("linter", linter_instance := linter.Linter(), linter_instance.lint)
            )

        # The sidebar is built on the handrails markup, so asking for it is enough.
        if sidebar:
            handrails = True
        if not handrails:
            tr = translator.Translator(
                asset_resolver=asset_resolver, standalone=standalone
            )
        else:
            tr = translator.HandrailsTranslator(
                source_offsets=source_offsets,
                copy_source=copy_source,
                asset_resolver=asset_resolver,
                standalone=standalone,
                sidebar=sidebar,
            )
        tr.highlights = highlights
        self.add_task(Task("translator", tr, tr.translate))


class FullBuildApp(ProcessorApp):
    # Set by add_task, which stores each task's object under the task's name.
    builder: builder.BaseBuilder
    translator: translator.Translator

    def __init__(
        self,
        srcpath: Path | str | None = None,
        plain: str = "",
        loglevel: int = RSMApp.default_log_level,
        log_format: str = "rsm",
        log_time: bool = True,
        log_lineno: bool = True,
        handrails: bool = True,
        source_offsets: bool = True,
        copy_source: bool = True,
        run_linter: bool = False,
        asset_resolver: AssetResolver | None = None,
        standalone: bool = False,
        write_output: bool = False,
        output_dir: str = ".",
        output_filename: str = "index.html",
        custom_css: str | None = None,
        theme_toggle: bool = True,
        menu_position: str = "left",
        strict: bool = False,
        root_dir: Path | None = None,
        sidebar: bool = True,
        theme: str | None = None,
        highlights: bool = True,
    ):
        super().__init__(
            srcpath,
            plain,
            loglevel,
            log_format,
            log_time,
            log_lineno,
            handrails,
            source_offsets,
            copy_source,
            run_linter,
            asset_resolver,
            standalone,
            strict,
            root_dir,
            sidebar,
            theme,
            highlights,
        )
        self.write_output = write_output
        # A built page loads behind a spinner (rsm-hc8). rsm.render's output is
        # a fragment for other pages to place, so it has none.
        for name, obj, _ in self.tasks:
            if name == "translator":
                obj.loading_spinner = True
        b: builder.BaseBuilder
        if standalone:
            b = builder.StandaloneBuilder(
                asset_resolver=asset_resolver,
                outname=output_filename,
                custom_css=custom_css,
                theme_toggle=theme_toggle,
                menu_position=menu_position,
            )
        else:
            b = builder.FolderBuilder(
                asset_resolver=asset_resolver,
                outname=output_filename,
                custom_css=custom_css,
                theme_toggle=theme_toggle,
                menu_position=menu_position,
            )
        self.add_task(Task("builder", b, self._build))
        self.add_task(
            Task("writer", w := writer.Writer(dstpath=Path(output_dir)), w.write)
        )

    def _build(self, body: str) -> WebManuscript:
        # The builder sees only the HTML, and :plain-title: appears nowhere in
        # it, so the value is handed over from the tree.
        # The translator task runs before this one and sets the tree.
        assert self.translator.tree is not None
        if isinstance(self.builder, builder.StandaloneBuilder):
            items = builder.find_network_content(
                self.translator.tree,
                self.builder.custom_css,
                self.builder.asset_resolver,
            )
            if items:
                raise builder.network_content_error(items)
        self.builder.plain_title = self.translator.tree.plain_title
        return self.builder.build(body)

    def run(self, initial_args: Any = None) -> str:
        """Run the build pipeline, optionally writing files to disk.

        If write_output=True, runs all tasks including writer and writes files.
        If write_output=False, skips writer and returns HTML content.
        """
        result = initial_args

        if self.write_output:
            # Run all tasks including writer
            for _, _, call in self.tasks:
                if isinstance(result, dict):
                    result = call(**result)
                elif isinstance(result, list | tuple):
                    result = call(*result)
                elif result is None:
                    result = call()
                else:
                    result = call(result)

            # Writer returns None, so we need to get HTML from the WebManuscript
            # The builder result is stored before writer runs
            for name, obj, _ in self.tasks:
                if name == "builder" and hasattr(obj, "web") and obj.web:
                    html: str = obj.web.html
                    return html

            logger.error("Builder did not produce WebManuscript")
            return ""
        else:
            # Run all tasks except writer
            for _, _, call in self.tasks[:-1]:
                if isinstance(result, dict):
                    result = call(**result)
                elif isinstance(result, list | tuple):
                    result = call(*result)
                elif result is None:
                    result = call()
                else:
                    result = call(result)

            # The result should now be a WebManuscript from the builder
            if hasattr(result, "html"):
                result_html: str = result.html
                return result_html
            else:
                logger.error(
                    "Builder did not produce WebManuscript with html attribute"
                )
                return ""


def render(
    source: str = "",
    path: str = "",
    handrails: bool = False,
    source_offsets: bool = False,
    copy_source: bool = False,
    loglevel: int = RSMApp.default_log_level,
    log_format: str = "rsm",
    log_time: bool = True,
    log_lineno: bool = True,
    asset_resolver: AssetResolver | None = None,
    standalone: bool = False,
    strict: bool = False,
    root_dir: Path | None = None,
    sidebar: bool = False,
) -> str:
    return (
        ProcessorApp(
            srcpath=path,
            plain=source,
            handrails=handrails,
            source_offsets=source_offsets,
            copy_source=copy_source,
            loglevel=loglevel,
            log_format=log_format,
            log_time=log_time,
            log_lineno=log_lineno,
            asset_resolver=asset_resolver,
            standalone=standalone,
            strict=strict,
            root_dir=root_dir,
            sidebar=sidebar,
        ).run()
        or ""
    )


def lint(
    source: str = "",
    path: str = "",
    log_format: str = "rsm",
    log_time: bool = True,
    log_lineno: bool = True,
) -> nodes.Manuscript | None:
    return LinterApp(
        srcpath=path,
        plain=source,
        log_format=log_format,
        log_time=log_time,
        log_lineno=log_lineno,
    ).run()


def build(
    source: str = "",
    path: str = "",
    handrails: bool = True,
    lint: bool = True,
    loglevel: int = RSMApp.default_log_level,
    log_format: str = "rsm",
    log_time: bool = True,
    log_lineno: bool = True,
    asset_resolver: AssetResolver | None = None,
    structured: bool = False,
    standalone: bool = False,
    write_output: bool = False,
    output_dir: str = ".",
    output_filename: str = "index.html",
    custom_css: str | None = None,
    theme_toggle: bool = True,
    menu_position: str = "left",
    strict: bool = False,
    root_dir: Path | None = None,
    sidebar: bool = True,
    theme: str | None = None,
    copy_source: bool = True,
    highlights: bool = True,
) -> str | dict:
    """Process RSM source and optionally write output files.

    Parameters
    ----------
    source : str
        RSM source as a string
    path : str
        Path to RSM source file
    handrails : bool
        Include interactive handrails in output
    lint : bool
        Run linter before building
    loglevel : int
        Logging level
    log_format : str
        Format for log messages
    log_time : bool
        Include timestamps in logs
    log_lineno : bool
        Include line numbers in logs
    asset_resolver : AssetResolver, optional
        Custom asset resolver
    structured : bool
        Return structured dict instead of HTML string
    standalone : bool
        Generate standalone HTML with CDN URLs
    write_output : bool
        Write output files to disk (index.html + static/).
        When False (default), returns HTML without writing files.
        When True, writes files and still returns HTML.
    output_dir : str
        Directory where output files should be written (default: ".")
    output_filename : str
        Name of the main HTML file (default: "index.html")
    theme_toggle : bool
        Include dark mode toggle button and localStorage script (default: True)
    menu_position : str
        Position of handrail context menus: "left" or "right" (default: "left")
    strict : bool
        Raise an exception if the source has syntax errors, invalid meta values
        or misplaced tags (default: False)
    sidebar : bool
        Add the reader sidebar: contents, notation, proofs, pinned excerpts and
        reading settings (default: True). Independent of ``:toc:``.
    theme : str, optional
        The design system of the page, "braiid" or "book". It wins over the
        document's ``:theme:`` key. None (the default) keeps the key, or BRAIID
        when the document sets none.
    copy_source : bool
        Include a hidden copy of the source, which the copy-source dialog reads
        (default: True).
    highlights : bool
        Let the reader highlight text in five colors, saved in the reader's
        browser (default: True).

    Returns
    -------
    str or dict
        HTML string (or structured dict if structured=True)
    """
    html_result = FullBuildApp(
        srcpath=path,
        plain=source,
        run_linter=lint,
        loglevel=loglevel,
        log_format=log_format,
        log_time=log_time,
        log_lineno=log_lineno,
        asset_resolver=asset_resolver,
        standalone=standalone,
        write_output=write_output,
        output_dir=output_dir,
        output_filename=output_filename,
        custom_css=custom_css,
        theme_toggle=theme_toggle,
        menu_position=menu_position,
        strict=strict,
        root_dir=root_dir,
        sidebar=sidebar,
        theme=theme,
        copy_source=copy_source,
        highlights=highlights,
    ).run()

    if not structured:
        return html_result

    # Parse HTML into structured components
    return _parse_html_to_structured(html_result)


# ─── Pandoc export ────────────────────────────────────────────────────────────


# Pandoc exits with this code when the program that makes a PDF is missing.
_PANDOC_PDF_PROGRAM_NOT_FOUND = 47

# Formats that pandoc writes as bytes. Read from its output as text they fail
# to decode, so pandoc writes them to the output file itself.
_BINARY_FORMATS = {"pdf", "docx", "odt", "epub", "epub2", "epub3", "pptx"}


def _import_timeout_message() -> str:
    return (
        f"pandoc did not finish reading the file in {PANDOC_IMPORT_TIMEOUT} seconds, "
        "so the import stopped. This happens with some LaTeX macros, such as one "
        "defined in terms of itself."
    )


class _PandocRunner:
    """Pipe a pandoc JSON AST dict to the pandoc subprocess and return the result."""

    def __init__(self, to_format: str, output: str | None = None) -> None:
        self.to_format = to_format
        self.output = output

    def run(self, pandoc_ast: dict) -> str:
        json_str = json.dumps(pandoc_ast)
        cmd = ["pandoc", "--from=json", f"--to={self.to_format}", "--standalone"]
        braiid_dir = Path(__file__).parent.parent / "braiid"
        # The filter prints RSM's numbers and the theorem and proof headings, which
        # are only attributes in the AST, so every format needs it.
        cmd += [f"--lua-filter={braiid_dir / 'braiid.lua'}"]
        if self.to_format in ("latex", "pdf"):
            cmd += [f"--include-in-header={braiid_dir / 'theorems.tex'}"]
        env = None
        if self.to_format == "latex":
            cmd += ["-V", "header-includes=\\usepackage{braiid}"]
        if self.to_format == "pdf":
            # Pandoc compiles in a folder of its own, so braiid.sty gets the
            # absolute path of the fonts that ship with RSM.
            fonts = f"{(braiid_dir / 'fonts').as_posix()}/"
            cmd += [
                "-V",
                f"header-includes=\\def\\braiidfontpath{{{fonts}}}\\usepackage{{braiid}}",
            ]
            # braiid.sty loads fontspec, which needs XeLaTeX or LuaLaTeX. LaTeX
            # finds braiid.sty through TEXINPUTS, because pandoc compiles in a
            # folder of its own (the trailing separator keeps the default paths).
            cmd += ["--pdf-engine=xelatex"]
            env = {**os.environ, "TEXINPUTS": f"{braiid_dir}{os.pathsep}"}
        if self.to_format in _BINARY_FORMATS:
            cmd += ["-o", str(self.output)]
        try:
            proc = subprocess.run(
                cmd, input=json_str, capture_output=True, text=True, check=True, env=env
            )
        except FileNotFoundError:
            raise RSMApplicationError(
                "pandoc executable not found; install pandoc from https://pandoc.org"
            )
        except subprocess.CalledProcessError as e:
            if e.returncode == _PANDOC_PDF_PROGRAM_NOT_FOUND:
                match = re.search(r"'?([^'\s]+)'? not found", e.stderr)
                engine = match.group(1) if match else "a LaTeX engine"
                raise RSMApplicationError(
                    f"PDF export needs LaTeX, and pandoc could not find {engine}. "
                    f"Install a LaTeX distribution that includes {engine}, "
                    "such as TeX Live or MacTeX."
                )
            raise RSMApplicationError(f"pandoc failed: {e.stderr}")
        # pandoc still succeeds when it cannot convert something (it writes math
        # that it cannot read as raw TeX, for example), so its warnings are the
        # only sign that the output differs from the source.
        for warning in _pandoc_warnings(proc.stderr):
            logger.warning("pandoc: %s", warning)
        return proc.stdout


def _pandoc_warnings(stderr: str) -> list[str]:
    """Split pandoc's stderr into warnings, one for each line that starts with [."""
    warnings: list[str] = []
    for line in stderr.splitlines():
        if not line.strip():
            continue
        if line.startswith("[") or not warnings:
            warnings.append(line)
        else:
            # Indented lines that follow a warning show where the problem is.
            warnings[-1] += "\n" + line
    return warnings


class PandocExportApp(RSMApp[str]):
    """RSM source → pandoc JSON AST → pandoc subprocess → output string."""

    def __init__(
        self,
        srcpath: Path | str | None = None,
        plain: str = "",
        to_format: str = "latex",
        output: str | None = None,
        loglevel: int = RSMApp.default_log_level,
        log_format: str = "rsm",
        log_time: bool = True,
        log_lineno: bool = True,
        strict: bool = False,
    ) -> None:
        super().__init__([], loglevel, log_format, log_time, log_lineno)
        self._parser = ParserApp(
            srcpath, plain, loglevel, log_format, log_time, log_lineno, strict
        )
        self._to_format = to_format
        self._output = output

    def run(self, initial_args: Any = None) -> str | None:
        if self._to_format in _BINARY_FORMATS and not self._output:
            fmt = self._to_format
            raise RSMApplicationError(
                f"{fmt.upper()} export needs an output file, for example: "
                f"rsm export paper.rsm --to {fmt} -o paper.{fmt}"
            )
        # The pipeline's dict-unpacking (`call(**res)`) breaks on pandoc JSON AST
        # dicts because they contain hyphen keys (e.g. "pandoc-api-version") that
        # aren't valid Python identifiers. So the parser app runs the pipeline up
        # through the transformer, and the pandoc steps are called here.
        manuscript = self._parser.run(initial_args)
        if manuscript is None:
            return None
        try:
            pandoc_ast = pandoc_module.PandocTranslator().translate(manuscript)
        except pandoc_module.PandocExportError as exc:
            raise RSMApplicationError(str(exc)) from exc
        result = _PandocRunner(self._to_format, self._output).run(pandoc_ast)

        # For LaTeX output, remove Pandoc's hidelinks (braiid.sty sets its own link colors)
        if self._to_format == "latex":
            import re as _re
            import shutil as _shutil

            result = _re.sub(r"^\s*hidelinks,?\s*\n", "", result, flags=_re.MULTILINE)
            # braiid.sty and its fonts go next to the output so that XeLaTeX or
            # LuaLaTeX finds them. braiid.sty loads fontspec, so pdflatex cannot
            # compile the output.
            if self._output:
                sty_src = Path(__file__).parent.parent / "braiid" / "braiid.sty"
                sty_dst = Path(self._output).parent / "braiid.sty"
                if sty_src.exists() and sty_src.resolve() != sty_dst.resolve():
                    _shutil.copy2(sty_src, sty_dst)
                fonts_src = sty_src.parent / "fonts"
                fonts_dst = sty_dst.parent / "fonts"
                if fonts_src.resolve() != fonts_dst.resolve():
                    _shutil.copytree(fonts_src, fonts_dst, dirs_exist_ok=True)

        # For a binary format, pandoc has already written the file itself.
        if self._output and self._to_format not in _BINARY_FORMATS:
            Path(self._output).write_text(result)

        return result


def pandoc_export(
    source: str = "",
    path: str = "",
    to_format: str = "latex",
    output: str | None = None,
    loglevel: int = RSMApp.default_log_level,
    log_format: str = "rsm",
    log_time: bool = True,
    log_lineno: bool = True,
    strict: bool = False,
) -> str | None:
    return PandocExportApp(
        srcpath=path,
        plain=source,
        to_format=to_format,
        output=output,
        loglevel=loglevel,
        log_format=log_format,
        log_time=log_time,
        log_lineno=log_lineno,
        strict=strict,
    ).run()


# ─── Pandoc import ────────────────────────────────────────────────────────────

# Pandoc loops forever on some LaTeX, such as a macro defined in terms of
# itself, so an import gives up after this many seconds.
PANDOC_IMPORT_TIMEOUT = 60

_PANDOC_SKIPPED = re.compile(
    r"^\[INFO\] Skipped '(.*)' at (?:.* )?line (\d+) column \d+$", re.MULTILINE
)


class PandocImportApp(RSMApp):
    """Any pandoc-supported format → pandoc JSON AST → RSM source text."""

    def __init__(
        self,
        source: str = "",
        path: str = "",
        from_format: str = "markdown",
        loglevel: int = RSMApp.default_log_level,
        log_format: str = "rsm",
        log_time: bool = True,
        log_lineno: bool = True,
        cwd: str | Path | None = None,
    ) -> None:
        if (not source and not path) or (source and path):
            raise RSMApplicationError("Must specify exactly one of source, path")
        super().__init__(
            tasks=[],
            loglevel=loglevel,
            log_format=log_format,
            log_time=log_time,
            log_lineno=log_lineno,
        )
        self._source = source
        self._path = path
        self._from_format = from_format
        # pandoc looks for the .sty file of a \usepackage in the folder where it
        # runs, so a project's own packages are found only from its folder.
        self._cwd = cwd

    def run(self, initial_args: Any = None) -> str:
        # pandoc reports each LaTeX command that it drops only with --verbose.
        if self._path:
            cmd = [
                "pandoc",
                f"--from={self._from_format}",
                "--to=json",
                "--verbose",
                # A relative path is relative to where rsm runs, not to cwd.
                str(Path(self._path).resolve()),
            ]
            try:
                proc = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    check=True,
                    cwd=self._cwd,
                    timeout=PANDOC_IMPORT_TIMEOUT,
                )
            except subprocess.TimeoutExpired:
                raise RSMApplicationError(_import_timeout_message())
            except FileNotFoundError:
                raise RSMApplicationError(
                    "pandoc executable not found; install pandoc from https://pandoc.org"
                )
            except subprocess.CalledProcessError as e:
                raise RSMApplicationError(f"pandoc failed: {e.stderr}")
        else:
            cmd = ["pandoc", f"--from={self._from_format}", "--to=json", "--verbose"]
            try:
                proc = subprocess.run(
                    cmd,
                    input=self._source,
                    capture_output=True,
                    text=True,
                    check=True,
                    cwd=self._cwd,
                    timeout=PANDOC_IMPORT_TIMEOUT,
                )
            except subprocess.TimeoutExpired:
                raise RSMApplicationError(_import_timeout_message())
            except FileNotFoundError:
                raise RSMApplicationError(
                    "pandoc executable not found; install pandoc from https://pandoc.org"
                )
            except subprocess.CalledProcessError as e:
                raise RSMApplicationError(f"pandoc failed: {e.stderr}")
        for match in _PANDOC_SKIPPED.finditer(proc.stderr):
            command, line = match.groups()
            logger.warning(
                f"pandoc dropped {command} at line {line}, so the text that it "
                "stands for is not in the RSM source"
            )
        pandoc_ast = json.loads(proc.stdout)
        unnumbered: set[str] = set()
        tex = ""
        if self._from_format == "latex":
            from rsm.importer import unnumbered_theorems

            tex = self._source or Path(self._path).read_text(
                encoding="utf-8", errors="replace"
            )
            unnumbered = unnumbered_theorems(tex)
        return pandoc_module.PandocImporter(unnumbered=unnumbered, source=tex).from_json(
            pandoc_ast
        )


def pandoc_import(
    source: str = "",
    path: str = "",
    from_format: str = "markdown",
    loglevel: int = RSMApp.default_log_level,
    log_format: str = "rsm",
    log_time: bool = True,
    log_lineno: bool = True,
    cwd: str | Path | None = None,
) -> str:
    return PandocImportApp(
        source=source,
        path=path,
        from_format=from_format,
        loglevel=loglevel,
        log_format=log_format,
        log_time=log_time,
        log_lineno=log_lineno,
        cwd=cwd,
    ).run()


def import_project(
    path: str,
    main: str | None = None,
    from_format: str = "latex",
    loglevel: int = RSMApp.default_log_level,
    log_format: str = "rsm",
    log_time: bool = True,
    log_lineno: bool = True,
) -> str:
    """Import a LaTeX project (a .tex file, folder, or archive) to RSM source.

    Resolves the project to flattened source, converts it with pandoc, and
    appends the bibliography recovered from the project. This is the single path
    the `rsm import` CLI and the rsmify service both use, so neither duplicates
    the importer.
    """
    from rsm.bibemit import references_block
    from rsm.importer import preamble_macros, resolve_project_files

    text, root, main_tex = resolve_project_files(path, main)
    rsm_source = pandoc_import(
        source=text,
        from_format=from_format,
        loglevel=loglevel,
        log_format=log_format,
        log_time=log_time,
        log_lineno=log_lineno,
        cwd=main_tex.parent,
    )
    macros = preamble_macros(text)
    if macros:
        preamble = (
            ":mathblock: {:preamble:}\n"
            + "\n".join(f"  {m}" for m in macros)
            + "\n::\n\n"
        )
        rsm_source = _insert_preamble(rsm_source or "", preamble)
    block = references_block(text, root)
    if block:
        rsm_source = f"{rsm_source or ''}\n{block}"
    return rsm_source or ""


def _insert_preamble(rsm_source: str, preamble: str) -> str:
    """Place the preamble mathblock just after the document's leading heading."""
    if rsm_source.lstrip().startswith("# "):
        head, sep, rest = rsm_source.partition("\n\n")
        return f"{head}{sep}{preamble}{rest}"
    return preamble + rsm_source
