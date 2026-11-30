"""Aligned terminal rows with a labelled presentation at narrow widths."""

import unicodedata

__all__ = ["report_table"]


def _width(text):
    return sum(0 if unicodedata.category(char) in {"Mn", "Me", "Cf"} else
               2 if unicodedata.east_asian_width(char) in {"W", "F"} else 1 for char in text)


def report_table(title, labels, rows, *, width=100, numeric=(), identity=1):
    rows = list(rows)
    sizes = [max(map(_width, values)) for values in zip(labels, *rows)]
    lines = [title]
    if sum(sizes) + 2 * (len(sizes) - 1) <= width:
        def aligned(values, right=()):
            padded = []
            for index, (value, size) in enumerate(zip(values, sizes)):
                pad = " " * (size - _width(value))
                padded.append(pad + value if index in right else value + pad)
            return "  ".join(padded).rstrip()

        lines.append(aligned(labels))
        lines.extend(aligned(row, numeric) for row in rows)
    else:
        for row in rows:
            lines.append("  ".join(row[:identity]))
            for name, value in zip(labels[identity:], row[identity:]):
                field = f"  {name}: {value}"
                if _width(field) <= width:
                    lines.append(field)
                    continue
                lines.append(f"  {name}:")
                line = "    "
                for word in value.split():
                    candidate = f"{line} {word}" if line.strip() else line + word
                    if line.strip() and _width(candidate) > width:
                        lines.append(line)
                        line = "    " + word
                    else:
                        line = candidate
                lines.append(line.rstrip())
    return "\n".join(lines)
