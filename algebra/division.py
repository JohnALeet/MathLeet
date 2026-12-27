"""Checked coefficient tables for worked examples. The step format is in section.py."""
from fractions import Fraction

KINDS = ("long division", "synthetic division")


def numbers(values):
    if not isinstance(values, list) or not values or any(type(v) not in (str, int) for v in values):
        raise ValueError("use a nonempty list of integers or fraction strings")
    return [Fraction(v) for v in values]


def polynomial(coeffs):
    terms = []
    for i, a in enumerate(coeffs):
        power = len(coeffs) - i - 1
        if a:
            coeff = str(abs(a)) if a.denominator == 1 else rf"\frac{{{abs(a.numerator)}}}{{{a.denominator}}}"
            term = (coeff if not power or abs(a) != 1 else "") + ("x" if power else "") + (f"^{{{power}}}" if power > 1 else "")
            terms.append(("-" if a < 0 else "+" if terms else "") + term)
    return "$" + ("".join(terms) or "0") + "$"


def verify(p, d, q, r):
    # Rebuild P in ascending powers; no sampling or rounding.
    total = [Fraction(0)] * (len(d) + len(q) - 1)
    for i, a in enumerate(reversed(d)):
        for j, b in enumerate(reversed(q)):
            total[i+j] += a*b
    for i, a in enumerate(reversed(r)):
        total[i] += a
    if total[:len(p)] != p[::-1] or any(total[len(p):]) or (any(r) and len(r) >= len(d)):
        raise ValueError("the quotient and remainder do not give back the dividend")


def tables(kind, p, d, steps):
    width = len(p)
    rows, snapshots = [], []
    divisor = polynomial(d)

    def row(label, cells=None):
        rows.append({"label": label, "cells": list(map(str, cells)) if cells else [None] * width})
        return len(rows) - 1

    def write(index, start, values):
        rows[index]["cells"][start:start+len(values)] = list(map(str, values))
        view = {"divisor": divisor, "rows": [{**r, "cells": r["cells"][:]} for r in rows], "new": [index, start, len(values)]}
        if kind == "synthetic division":
            view["c"] = str(-d[1])
        snapshots.append(view)

    if (len(p) > 1 and not p[0]) or not d[0]:
        raise ValueError("omit leading zeros and use a nonzero divisor")
    q = []
    if kind == "synthetic division":
        if len(d) != 2 or d[0] != 1:
            raise ValueError("synthetic division needs a divisor of the form x − c")
        if steps != 2 * width - 1:
            raise ValueError("bring down once, then multiply and add for each remaining column")
        c = -d[1]
        row("Dividend", p)
        product, result = row("Multiply"), row("Result")
        value = p[0]
        for i, a in enumerate(p):
            if i:
                multiple = c * value
                write(product, i, [multiple])
                value = a + multiple
            write(result, i, [value])
            q.append(value)
        r = [q.pop()]
    else:
        top = row("Quotient")
        row("Dividend", p)
        work = p[:]
        count = width - len(d) + 1
        if steps != (3 * count if count > 0 else 2):
            raise ValueError("include every quotient entry, product row and difference row")
        if count <= 0:
            write(top, width - 1, [0])
            write(row("Remainder"), 0, work)
        for i in range(count):
            term = work[i] / d[0]
            q.append(term)
            write(top, i + len(d) - 1, [term])
            product = [term * a for a in d]
            write(row("Subtract"), i, product)
            for j, a in enumerate(product, i):
                work[j] -= a
            write(row("Remainder" if i+1 == count else "Left"), i, work[i:])
        r = work[max(0, count):] or [0]
    verify(p, d, q or [0], r)
    snapshots[-1]["answer"] = f"Quotient: {polynomial(q)}. Remainder: {polynomial(r)}."
    return snapshots


def check(example, where):
    steps = example["steps"]
    first = steps[0]
    try:
        kind = first.get("kind")
        p, d = numbers(first.get("dividend")), numbers(first.get("divisor"))
        if kind not in KINDS or example["answers"] != [] or example.get("none"):
            raise ValueError("use one division method throughout, with answers: []")
        work = tables(kind, p, d, len(steps))
        for i, (step, table) in enumerate(zip(steps, work), 1):
            if (step.get("kind") != kind or numbers(step.get("dividend")) != p or numbers(step.get("divisor")) != d
                    or type(step.get("through")) != int or step["through"] != i):
                raise ValueError(f"step {i} must continue the same division by one move")
            if not step.get("do") or not step.get("legal") or set(step) - {"kind", "dividend", "divisor", "through", "do", "legal", "values", "table"}:
                raise ValueError(f"step {i} needs do and legal; only values may be supplied to check the new entries")
            row, start, size = table["new"]
            cells = table["rows"][row]["cells"][start:start+size]
            if "values" in step and numbers(step["values"]) != list(map(Fraction, cells)):
                raise ValueError(f"step {i}: the new entries should be {', '.join(cells)}")
            if "table" in step and step["table"] != table:
                raise ValueError(f"step {i}: the supplied table differs from the checked entries")
            step["table"] = table
    except (ValueError, ZeroDivisionError) as e:
        raise SystemExit(f"{where}: {e}") from e
