# TODO: MOVE TO RITES

from rites.rituals.printer import Printer
from typing import List, Optional, Literal, Tuple, Union
import re

Align = Literal["left", "right", "center"]
RGBA = Tuple[int, int, int, int]
RGB = Tuple[int, int, int]

ANSI_ESCAPE = re.compile(r'\x1b\[[0-9;]*m')  # Even if the code gets parsed on terminal, it's used at full length in table size so uh... we kill it


def strip_ansi(text: str) -> str:
    """Remove ANSI escape codes from text."""
    return ANSI_ESCAPE.sub('', text)


def visible_len(text: str) -> int:
    """Get visible length of text (excluding ANSI codes)."""
    return len(strip_ansi(text))


def color_block(r: int, g: int, b: int, width: int = 2) -> str:
    """Create a colored block using ANSI true color."""
    return f"\033[48;2;{r};{g};{b}m{' ' * width}\033[0m"


def color_text(text: str, r: int, g: int, b: int) -> str:
    """Create colored text using ANSI true color."""
    return f"\033[38;2;{r};{g};{b}m{text}\033[0m"


def color_swatch(color: Union[RGB, RGBA], width: int = 2) -> str:
    """Create a color swatch block."""
    r, g, b = color[0], color[1], color[2]
    return color_block(r, g, b, width)


def color_preview(color: Union[RGB, RGBA], show_hex: bool = True, show_rgba: bool = False, width: int = 2) -> str:
    """Create a color preview with swatch and optional labels."""
    r, g, b = color[0], color[1], color[2]
    a = color[3] if len(color) > 3 else 255

    parts = [color_swatch(color, width)]

    if show_hex:
        hex_str = f"#{r:02X}{g:02X}{b:02X}" + (f"{a:02X}" if a < 255 else "")
        parts.append(hex_str)

    if show_rgba:
        parts.append(f"({r},{g},{b},{a})")

    return " ".join(parts)


class Table:
    """Simple table utility with auto-sizing columns.

    Usage:
        t = Table(["NAME", "COUNT", "%"])
        t.add_row(["apple", "100", "50%"])
        t.add_row(["banana", "50", "25%"])
        t.print(printer)

        # With options:
        t = Table(
            headers=["NAME", "COUNT"],
            min_width=5,
            max_width=30,
            align=["left", "right"],
            style="data"
        )
    """

    def __init__(
        self,
        headers: List[str],
        min_width: int = 3,
        max_width: int = 50,
        align: Optional[List[Align]] = None,
        style: str = "data",
        header_style: str = "header",
        border: bool = True,
        padding: int = 1
    ):
        self.headers = headers
        self.min_width = min_width
        self.max_width = max_width
        self.align = align or ["left"] * len(headers)
        self.style = style
        self.header_style = header_style
        self.border = border
        self.padding = padding
        self.rows: List[List[str]] = []

        # Ensure align list matches headers
        while len(self.align) < len(self.headers):
            self.align.append("left")

    def add_row(self, row: List[str]) -> "Table":
        """Add a row to the table. Returns self for chaining."""
        # Ensure row matches header count
        while len(row) < len(self.headers):
            row.append("")
        self.rows.append([str(cell) for cell in row[:len(self.headers)]])
        return self

    def add_rows(self, rows: List[List[str]]) -> "Table":
        """Add multiple rows. Returns self for chaining."""
        for row in rows:
            self.add_row(row)
        return self

    def clear(self) -> "Table":
        """Clear all rows. Returns self for chaining."""
        self.rows.clear()
        return self

    def _calc_widths(self) -> List[int]:
        """Calculate column widths based on visible content (excluding ANSI codes)."""
        widths = [visible_len(h) for h in self.headers]

        for row in self.rows:
            for i, cell in enumerate(row):
                widths[i] = max(widths[i], visible_len(cell))

        # Apply min/max constraints
        widths = [max(self.min_width, min(self.max_width, w)) for w in widths]
        return widths

    def _truncate(self, text: str, width: int) -> str:
        """Truncate text to fit width, adding ... if needed."""
        vis_len = visible_len(text)
        if vis_len <= width:
            return text
        if width <= 3:
            if text != strip_ansi(text):
                return text
            return text[:width]
        if text != strip_ansi(text):
            return text
        return text[:width - 3] + "..."

    def _align_cell(self, text: str, width: int, align: Align) -> str:
        """Align text within cell width, accounting for ANSI codes."""
        text = self._truncate(text, width)
        vis_len = visible_len(text)
        padding_needed = width - vis_len

        if padding_needed <= 0:
            return text

        if align == "right":
            return " " * padding_needed + text
        elif align == "center":
            left_pad = padding_needed // 2
            right_pad = padding_needed - left_pad
            return " " * left_pad + text + " " * right_pad
        else:  # left
            return text + " " * padding_needed

    def _format_row(self, cells: List[str], widths: List[int], aligns: List[Align]) -> str:
        """Format a single row."""
        pad = " " * self.padding
        formatted = [self._align_cell(cell, w, a) for cell, w, a in zip(cells, widths, aligns)]

        if self.border:
            return f"|{pad}" + f"{pad}|{pad}".join(formatted) + f"{pad}|"
        else:
            return f"{pad}".join(formatted)

    def _separator(self, widths: List[int]) -> str:
        """Create a separator line."""
        pad = "-" * self.padding
        parts = ["-" * w for w in widths]

        if self.border:
            return f"|{pad}" + f"{pad}|{pad}".join(parts) + f"{pad}|"
        else:
            return f"{pad}".join(parts)

    def render(self) -> List[str]:
        """Render table to list of strings."""
        widths = self._calc_widths()
        lines = []

        header_aligns = ["center"] * len(self.headers)  # Headers always centered
        lines.append(self._format_row(self.headers, widths, header_aligns))

        #####

        lines.append(self._separator(widths))

        #####

        for row in self.rows:
            lines.append(self._format_row(row, widths, self.align))

        return lines

    def print(self, printer: Printer = None) -> None:
        """Print table using Printer."""
        if printer is None:
            printer = Printer()

        lines = self.render()

        if lines:
            printer.print_custom(self.header_style, lines[0])
        if len(lines) > 1:
            printer.print_custom(self.header_style, lines[1])

        for line in lines[2:]:
            printer.print_custom(self.style, line)

    def __str__(self) -> str:
        """String representation of table."""
        return "\n".join(self.render())
