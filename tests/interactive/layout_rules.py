"""The widths that grow with the window, shared by the layout tests (rsm-bye2).

Up to a window of about 1920px the text column has its Reading width, and up
to about 1830px each side is at most 20rem wide. On a wider window the text
column is a fixed share of the window and each side is at most 17.5% of it.
Both stop growing at a window of about 2560px.
"""

# Reading width: (text column in rem, its share of a wide window, its largest
# width in rem). The wrapper is 4rem wider than the text column.
TEXT = {
    "braiid": {
        "narrow": (36, 0.295, 47),
        "normal": (42, 0.35, 56),
        "wide": (48, 0.405, 65),
    },
    "book": {
        "narrow": (36, 0.295, 47),
        "normal": (45, 0.3775, 60.5),
        "wide": (48, 0.405, 65),
    },
}
SIDE = (20, 0.175, 28)


def _grow(rule: tuple, vw: float, rem: float) -> float:
    least, share, most = rule
    return min(max(least * rem, share * vw), most * rem)


def text_max(
    vw: float, rem: float, measure: str = "normal", theme: str = "braiid"
) -> float:
    """The text column's width when the window has room for it."""
    return _grow(TEXT[theme][measure], vw, rem)


def side_max(vw: float, rem: float) -> float:
    """The largest width of the margin column and of the open panel."""
    return _grow(SIDE, vw, rem)
