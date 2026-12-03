"""Configure the logging module for RSM apps."""

import logging
from collections.abc import Callable
from functools import partial
from logging.handlers import BufferingHandler
from typing import Any

import ujson as json

# Shorten level names for nicer output
logging.addLevelName(logging.DEBUG, "DBG")
logging.addLevelName(logging.INFO, "INF")
logging.addLevelName(logging.WARN, "WRN")
logging.addLevelName(logging.ERROR, "ERROR")
logging.addLevelName(logging.CRITICAL, "CRITICAL")

# Python uses the same name for code that does not come from a file.
STRING_SOURCE_NAME = "<string>"

# # Use a log record factory that understands a few extra attributes
# # fmt: off
# old_factory = logging.getLogRecordFactory()
# def rsm_record_factory(*args, **kwargs):
#     record = old_factory(*args, **kwargs)
#     if not hasattr(record, "start_point"):
#         record.start_point = None
#     if not hasattr(record, "end_point"):
#         record.end_point = None
#     return record
# logging.setLogRecordFactory(rsm_record_factory)
# # fmt: on


# Official documentation recommends that library code does not setup logging - it is the
# responsibility of client application code.
# https://docs.python.org/3/howto/logging-cookbook.html#adding-handlers-other-than-nullhandler-to-a-logger-in-a-library
logger = logging.getLogger("RSM")
logger.addHandler(logging.NullHandler())


def user_position(
    start_point: tuple[int, int], end_point: tuple[int, int]
) -> dict[str, int]:
    """Make the position fields of a log record from tree-sitter points.

    Tree-sitter counts rows and columns from 0. Editors and the linter count
    from 1, so every position printed for a user is shifted by 1 here.
    """
    (start_row, start_col), (end_row, end_col) = start_point, end_point
    return {
        "start_row": start_row + 1,
        "start_col": start_col + 1,
        "end_row": end_row + 1,
        "end_col": end_col + 1,
    }


def position_text(pos: dict[str, int]) -> str:
    """Write the fields of user_position as text."""
    return (
        f"({pos['start_row']}, {pos['start_col']}) - "
        f"({pos['end_row']}, {pos['end_col']})"
    )


def node_position(node: Any) -> dict[str, int]:
    """Make the position fields of a log record about an RSM node.

    A node that the parser did not make from the source has the point (-1, -1),
    and a record about it gets no position rather than a wrong one.
    """
    if node is None or node.start_point[0] < 0:
        return {}
    return user_position(node.start_point, node.end_point)


# The rest of this module defines classes and functions that are meant to be used by
# client application code.
class RSMFormatter(logging.Formatter):
    """Default logging formatter for RSM apps."""

    grey = "\x1b[37;2m"
    blue = "\x1b[34;1m"
    white = "\x1b[37;10m"
    yellow = "\x1b[33;20m"
    red = "\x1b[31;20m"
    boldred = "\x1b[31;1m"
    reset = "\x1b[0m"
    time = grey + "%(asctime)s " + reset
    name = blue + "%(name)s " + reset
    msgformat = "%(levelname)-3s | %(message)s" + reset
    point = " | (%(start_row)d, %(start_col)d) - (%(end_row)d, %(end_col)d) | " + reset
    suffix = grey + " (%(filename)s:%(lineno)d)" + reset

    COLORS = {
        logging.DEBUG: grey,
        logging.INFO: white,
        logging.WARN: yellow,
        logging.ERROR: red,
        logging.CRITICAL: boldred,
    }

    def __init__(
        self, log_time: bool = True, log_lineno: bool = True, *args: Any, **kwargs: Any
    ) -> None:
        super().__init__(*args, **kwargs)
        self.log_time = log_time
        self.log_lineno = log_lineno

    def format(self, record: logging.LogRecord) -> str:
        fmt = (
            (self.time if self.log_time else "")
            + self.name
            + self.COLORS.get(record.levelno, self.grey)
            + self.msgformat
            + (self.point if hasattr(record, "start_row") else "")
            + (self.suffix if self.log_lineno else "")
        )
        formatter = logging.Formatter(fmt, datefmt="%H:%M:%S")
        return formatter.format(record)


class JSONFormatter(logging.Formatter):
    def __init__(
        self, log_time: bool = True, log_lineno: bool = True, *args: Any, **kwargs: Any
    ) -> None:
        super().__init__(*args, **kwargs)
        self.log_time = log_time
        self.log_lineno = log_lineno

    def format(self, record: logging.LogRecord) -> str:
        output: dict[str, Any] = {
            "name": record.name,
            "level": record.levelname,
            "msg": record.getMessage(),
            "filename": record.filename,
        }
        for field in ("start_row", "start_col", "end_row", "end_col"):
            if hasattr(record, field):
                output[field] = getattr(record, field)
        if self.log_lineno:
            output["lineno"] = record.lineno
        if self.log_time:
            output["time"] = self.formatTime(record, self.datefmt)
        return json.dumps(output)


class LintFormatter:
    def __init__(
        self,
        log_time: bool = True,
        log_lineno: bool = True,
        source_name: str = STRING_SOURCE_NAME,
        *args: Any,
        **kwargs: Any,
    ) -> None:
        # The name goes into a %-style format string, so a "%" in a file name
        # would otherwise be read as a format field.
        name = source_name.replace("%", "%%")
        self._formatter_with_point = logging.Formatter(
            f"{name}:%(start_row)d:%(start_col)d: %(levelname)s: %(message)s",
            *args,
            **kwargs,
        )
        self._formatter_sans_point = logging.Formatter(
            f"{name}: %(levelname)s: %(message)s", *args, **kwargs
        )
        self.log_time = log_time

    def format(self, record: logging.LogRecord) -> str:
        if hasattr(record, "start_row"):
            return self._formatter_with_point.format(record)
        else:
            return self._formatter_sans_point.format(record)


class GatherHandler(BufferingHandler):
    def __init__(
        self, levels: list[int], target: logging.Handler | None = None
    ) -> None:
        super().__init__(capacity=1000000)
        self.gatherlevels = set(levels)
        self.buffer = []
        self.target = target

    def emit(self, record: logging.LogRecord) -> None:
        if record.levelno in self.gatherlevels:
            self.buffer.append(record)

    def flush(self) -> None:
        self.acquire()
        try:
            if self.target:
                for record in self.buffer:
                    self.target.handle(record)
                self.buffer.clear()
        finally:
            self.release()


def config_rsm_logger(
    level: int = logging.WARNING,
    fmt: str = "rsm",
    log_time: bool = True,
    log_lineno: bool = True,
    source_name: str = STRING_SOURCE_NAME,
) -> None:
    """Configure logging for RSM applications.

    By default, the RSM libray creates a logger instance with name "RSM" but it does not
    add any handlers or formatters to it.  Instead, it is the responsibility of client
    application code to setup logging.  This function configures the "RSM" logger in the
    way recommended by library author.  In particular, scripts such as rsm-build and
    rsm-lint use this configuration.

    The "lint" format starts each message with `source_name`.

    """
    # Remove only the handler that an earlier run added, so that handlers that
    # the calling program put on the "RSM" logger stay.
    for h in list(logger.handlers):
        if getattr(h, "_rsm_own", False):
            logger.removeHandler(h)
    _config_rsm_logger(fmt, log_time, log_lineno, source_name)
    _set_level(level)


def _config_rsm_logger(
    fmt: str = "rsm",
    log_time: bool = True,
    log_lineno: bool = True,
    source_name: str = STRING_SOURCE_NAME,
) -> None:
    handler = logging.StreamHandler()
    handler._rsm_own = True  # type: ignore[attr-defined]
    handler.setLevel(logging.WARN)
    formatters: dict[str, Callable[[bool, bool], logging.Formatter | LintFormatter]] = {
        "json": JSONFormatter,
        "rsm": RSMFormatter,
        "lint": partial(LintFormatter, source_name=source_name),
        "plain": lambda *args, **kwargs: logging.Formatter(),
    }
    formatter = formatters[fmt]
    # LintFormatter is not a logging.Formatter, but it has format(), which is
    # the only method that the handler calls.
    handler.setFormatter(formatter(log_time, log_lineno))  # type: ignore[arg-type]
    logger.addHandler(handler)


def _set_level(level: int) -> None:
    level = max(level, logging.DEBUG)
    logger.setLevel(level)
    for h in logger.handlers:
        if h.level > level:
            h.setLevel(level)
