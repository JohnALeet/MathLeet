"""Prepare a section's graph (format in section.py). Keep separate strokes separate all the way to SVG."""
import ast
import math
import re
from decimal import Decimal
from fractions import Fraction
from html import escape

import lines

from make_facet import BINARY, SAMPLES, need, value_at


def number(n):
    return type(n) in (int, float) and math.isfinite(n)


def tree(source):
    need(len(source) <= 200, "graph rule is too long")
    try:
        node = ast.parse(source.strip().replace("^", "**"), mode="eval").body
    except SyntaxError:
        raise SystemExit(f"cannot read graph rule: {source}")
    for n in ast.walk(node):
        if isinstance(n, ast.Constant):
            need(number(n.value) and abs(n.value) <= 1e12, "use a finite number in the graph rule")
        if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Pow):
            need(isinstance(n.right, ast.Constant) and type(n.right.value) is int and 0 <= n.right.value <= 12, "use a whole power from 0 to 12")
            need(not any(isinstance(k, ast.Pow) for k in ast.walk(n.left)), "write nested powers as one power")
    return node


def polynomial(n):
    """Coefficients keyed by the powers of x and y, for conics and domain boundaries."""
    if isinstance(n, ast.Constant):
        return {(0, 0): Fraction(str(n.value))}
    if isinstance(n, ast.Name) and n.id in ("x", "y"):
        return {(int(n.id == 'x'), int(n.id == 'y')): Fraction(1)}
    if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd)):
        sign = -1 if isinstance(n.op, ast.USub) else 1
        return {k: sign*v for k, v in polynomial(n.operand).items()}
    need(isinstance(n, ast.BinOp), "expected a polynomial of degree at most two")
    a, b = polynomial(n.left), polynomial(n.right)
    if isinstance(n.op, (ast.Add, ast.Sub)):
        return {k: BINARY[type(n.op)](a.get(k, 0), b.get(k, 0)) for k in a.keys() | b.keys()}
    if isinstance(n.op, ast.Div):
        need(set(b) == {(0, 0)} and b[0, 0], "a conic can only be divided by a nonzero constant")
        return {k: v / b[0, 0] for k, v in a.items()}
    if isinstance(n.op, ast.Pow):
        if n.right.value == 0:
            return {(0, 0): Fraction(1)}
        if n.right.value == 1:
            return a
        need(n.right.value == 2, "expected degree at most two")
        b = a
    else:
        need(isinstance(n.op, ast.Mult), "unsupported operation in graph rule")
    terms = {}
    for (i, j), v in a.items():
        for (k, l), w in b.items():
            need(i+j+k+l <= 2, "expected degree at most two")
            key = i+k, j+l
            terms[key] = terms.get(key, 0) + v*w
    return terms


def roots(a, b, c):
    if not a:
        return [-c/b] if b else []
    d = b*b - 4*a*c
    if d <= 0:
        return [] if d < 0 else [-b/(2*a)]
    q = -(b + math.copysign(math.sqrt(d), b))/2
    return sorted((q/a, c/q))


def coefficients(node):
    p = polynomial(node)
    return [p.get(k, 0) for k in ((2, 0), (1, 1), (0, 2), (1, 0), (0, 1), (0, 0))]


def explicit(node):
    """Find domain boundaries before sampling. A narrow gap can fall between every sample."""
    cuts, excluded = [], []
    for n in ast.walk(node):
        boundary = None
        if isinstance(n, ast.Name):
            need(n.id in ('x', 'abs', 'sqrt', 'log', 'exp', 'sin', 'cos', 'pi', 'e'), f"unsupported graph name: {n.id}")
        if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Div):
            boundary = n.right
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ('sqrt', 'log'):
            need(len(n.args) == 1, "sqrt and log take one argument")
            boundary = n.args[0]
        if boundary is not None:
            a, _, _, b, _, c = coefficients(boundary)
            ends = roots(a, b, c)
            cuts.extend(ends)
            if isinstance(n, ast.BinOp) or n.func.id == 'log':
                excluded.extend(ends)
    return cuts, excluded


def exact(n, x):
    """Check a marked point with rational arithmetic, not rounded plot samples."""
    if isinstance(n, ast.Constant):
        return Fraction(str(n.value))
    if isinstance(n, ast.Name) and n.id == 'x':
        return x
    if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.UAdd, ast.USub)):
        v = exact(n.operand, x)
        return -v if isinstance(n.op, ast.USub) else v
    if isinstance(n, ast.BinOp) and type(n.op) in BINARY:
        return BINARY[type(n.op)](exact(n.left, x), exact(n.right, x))
    if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and len(n.args) == 1 and not n.keywords:
        v = exact(n.args[0], x)
        if n.func.id == 'abs':
            return abs(v)
        if n.func.id == 'sqrt' and v >= 0:
            root = Fraction(math.isqrt(v.numerator), math.isqrt(v.denominator))
            if root*root == v:
                return root
        if n.func.id in ('sin', 'cos', 'exp') and v == 0:
            return int(n.func.id != 'sin')
        if n.func.id == 'log' and v == 1:
            return 0
    raise SystemExit("cannot check this graph point exactly; choose a point with an exact value")


def equation(rule):
    need(isinstance(rule, str) and rule.count('=') == 1, "give the graph rule as one equation")
    left, right = rule.split('=')
    return ast.BinOp(tree(left), ast.Sub(), tree(right))


def numeral(v):
    """A number as the student writes it, with every digit: 0.00001, or 2.5 times a power of ten when it is very small or large. Never 1e-05."""
    d = Decimal(str(v + 0)).normalize()   # + 0 turns -0.0 into 0
    power = d.adjusted()
    if -6 <= power <= 12:
        return f"{d:f}"
    lead = f"{d.scaleb(-power):f}"
    return {"1": "", "-1": "-"}.get(lead, rf"{lead} \cdot ") + f"10^{{{power}}}"


def latex(n, tight=0):
    """The rule as the student writes it. tight is how closely it is tied to what is around it: 1 in a product, 2 under a power."""
    if isinstance(n, str):
        return " = ".join(latex(tree(side)) for side in n.split("="))
    if isinstance(n, ast.Constant):
        text = numeral(n.value)
        return f"({text})" if "^" in text and tight > 1 else text
    if isinstance(n, ast.Name):
        return n.id
    if isinstance(n, ast.Call):
        inside = latex(n.args[0])
        return {"abs": rf"|{inside}|", "sqrt": rf"\sqrt{{{inside}}}", "exp": rf"e^{{{inside}}}", "log": rf"\ln({inside})"}.get(n.func.id, rf"\{n.func.id}({inside})")
    if isinstance(n, ast.UnaryOp):
        text, level = ("-" if isinstance(n.op, ast.USub) else "") + latex(n.operand, 1), 0
    elif isinstance(n.op, ast.Pow):
        text, level = f"{latex(n.left, 2)}^{{{n.right.value}}}", 1 if isinstance(n.left, ast.Call) and n.left.func.id == "exp" else 2
        if level == 1:
            text = rf"\left({latex(n.left)}\right)^{{{n.right.value}}}"
    elif isinstance(n.op, ast.Div):
        text, level = rf"\frac{{{latex(n.left)}}}{{{latex(n.right)}}}", 1
    elif isinstance(n.op, ast.Mult):
        a, b = latex(n.left, 1), latex(n.right, 1)
        text, level = a + (r" \cdot " if b[0].isdigit() or b[0] == "-" else "") + b, 1
    else:
        minus = isinstance(n.op, ast.Sub)
        b = latex(n.right, 1 if minus and isinstance(n.right, ast.BinOp) and isinstance(n.right.op, (ast.Add, ast.Sub)) else 0)
        text, level = f"{latex(n.left)} {'-' if minus else '+'} {rf'({b})' if b[0] == '-' else b}", 0
    return rf"({text})" if level < tight else text


def complex_value(source, names=None):
    """Evaluate rational coordinates before converting anything to SVG numbers.
    Reader multiplies polynomials exactly; reduce powers of i using i² = -1.
    """
    need(isinstance(source, str) and 0 < len(source) <= 180 and '$' not in source, "give a complex value in LaTeX")
    values = {**(names or {}), 'i': lines.Polynomial(Fraction(0), Fraction(1))}
    reader = lines.Reader(lines.bare(source), values)
    need(all(t in values or re.fullmatch(r'\d*\.?\d+|[+*/(){}\-]|\\(?:frac|cdot|times|div)', t) for t in reader.t),
         "use rational real and imaginary parts, with real denominators")
    try:
        v = reader.all()
        c = v.c if isinstance(v, lines.Polynomial) else [v]
        need(all(isinstance(k, (int, Fraction)) for k in c), "use an exact fraction")
        return tuple(sum(c[j::4]) - sum(c[j+2::4]) for j in (0, 1))
    except (ValueError, ArithmeticError, TypeError) as err:
        raise SystemExit(f"cannot read complex value {source}: {err}") from err


def focus(side, names):
    m = re.fullmatch(r'\|\s*z\s*([+-].*)?\|', side.replace(r'\lvert', '|').replace(r'\rvert', '|'))
    if m:
        return tuple(-v for v in complex_value(m[1] or '0', names))


def line_cut(a, b, c, corners, negative):
    """Clip the rectangle to ax+by+c ≤ 0 (or ≥ 0). Keep its cut edge too."""
    polygon, edge = [], []
    for p, q in zip(corners, corners[1:] + corners[:1]):
        s, t = (a*x+b*y+c for x, y in (p, q))
        if (s <= 0 if negative else s >= 0):
            polygon.append(p)
        if not s:
            edge.append(p)
        if s*t < 0:
            hit = tuple(x+(y-x)*s/(s-t) for x, y in zip(p, q))
            polygon.append(hit)
            edge.append(hit)
    need(len(edge) == 2, "line must cross the graph window")
    return dict(edge=svg_points(edge), polygon=svg_points(polygon))


def svg_points(points):
    return [[float(x), float(y)] for x, y in points]


def locus(rule, corners, names):
    need(isinstance(rule, str) and len(rule) <= 250 and '$' not in rule, "give a complex relation in LaTeX")
    sides, signs = lines.split(lines.bare(rule))
    need(len(signs) == 1 and signs[0] in '=<>≤≥', "give one equation or inequality")
    left, right = (s.strip() for s in sides)
    sign, = signs
    negative = sign in '<≤'
    shape = dict(shown=f'${rule}$', dashed=sign in '<>', region=sign != '=')
    center, other = focus(left, names), focus(right, names)
    if center is not None and other is None:
        r, imag = complex_value(right, names)
        need(not imag and r > 0, "give the circle a positive real radius")
        h, k = center
        (l,b), _, (u,t), _ = corners
        near = max(l-h, 0, h-u)**2 + max(b-k, 0, k-t)**2
        far = max((x-h)**2+(y-k)**2 for x,y in corners)
        need(near < r*r < far, "circle must cross the graph window or fit inside it")
        shape.update(center=[float(h), float(k)], radius=float(r), exterior=not negative and sign != '=')
        def difference(x, y):
            return (x-h)**2+(y-k)**2-r*r
        probes = [(h,k), (h+r,k), (h+2*r,k)]
    else:
        if center is not None and other is not None:
            h, k = center; u, v = other
            a, b, c = 2*(u-h), 2*(v-k), h*h+k*k-u*u-v*v
            need(a or b, "give two distinct centers for a bisector")
            def difference(x, y):
                return (x-h)**2+(y-k)**2-((x-u)**2+(y-v)**2)
        else:
            part = re.fullmatch(r'\\(Re|Im)\s*\(\s*z\s*\)', left)
            need(part, "use the real part, imaginary part or distance from a point")
            n, imag = complex_value(right, names)
            need(not imag, "compare a real coordinate to a real number")
            a, b, c = int(part[1]=='Re'), int(part[1]=='Im'), -n
            def difference(x, y):
                return (x if a else y)-n
        shape.update(line_cut(a, b, c, corners, negative))
        ex, ey = (-Fraction(c, a), 0) if a else (0, -Fraction(c, b))
        probes = [(ex-a,ey-b), (ex,ey), (ex+a,ey+b)]

    def contains(x, y):
        d = difference(x, y)
        return {'=': d == 0, '<': d < 0, '≤': d <= 0, '>': d > 0, '≥': d >= 0}[sign]
    need([contains(*p) for p in probes] == [negative, sign in '=≤≥', sign in '>≥'], "complex region and edge disagree")
    return shape, contains


def complex_plane(g):
    need(g.get('complex') == 'z', 'declare "complex": "z" on a complex plane')
    (l, r), (b, t) = ([Fraction(str(v)) for v in g[k]] for k in ('x', 'y'))
    need(l <= 0 <= r and b <= 0 <= t, "include the origin in the complex window")
    corners = [(l,b), (r,b), (r,t), (l,t)]
    shapes, tests, points, arrows, coords = [], {}, [], [], {'0': (0, 0)}
    marks = g.get('points', [])
    need(isinstance(marks, list) and len(marks) <= 12, "use at most twelve named points")
    for p in marks:
        name = p.get('name') if isinstance(p, dict) else None
        need(isinstance(name, str) and re.fullmatch('[A-Za-z]', name) and name not in {*coords, "z", "i", "e"}, "name each point with a different letter")
        x, y = complex_value(p.get('value'))
        need(l <= x <= r and b <= y <= t, f"{name} is outside the graph window")
        coords[name] = x, y
        points.append(dict(tag=f'${name}$', at=f"${name}={p['value']}$", x=float(x), y=float(y)))
    names = {name: lines.Polynomial(Fraction(x), Fraction(y)) if y else Fraction(x) for name,(x,y) in coords.items()}
    relations = g.get('relations', {})
    need(isinstance(relations, dict), "name each complex relation")
    for name, rule in relations.items():
        need(isinstance(name, str) and name.strip() and "$" not in name, "give each relation a plain name")
        shape, tests[name] = locus(rule, corners, names)
        shapes.append(dict(name=name, **shape))
    for p in marks:
        name = p['name']
        x, y = coords[name]
        belongs = p.get('belongs', [])
        need(isinstance(belongs, list) and all(isinstance(s, str) and s in tests and tests[s](x,y) for s in belongs), f"{name} does not belong to its declared set")
    given = g.get('arrows', [])
    need(isinstance(given, list), "give arrows as a list")
    for arrow in given:
        need(isinstance(arrow, dict), "give the ends of each arrow")
        start, end = arrow.get('from', '0'), arrow.get('to')
        need(all(isinstance(n, str) and n in coords for n in (start, end)), "unknown arrow endpoint")
        p, q = coords[start], coords[end]
        need(p != q and complex_value(arrow.get('add'), names) == tuple(y-x for x,y in zip(p,q)), "arrow does not add up")
        arrows.append(dict(ends=svg_points([p,q]), shown=f"From ${start}$ to ${end}$, add ${arrow['add']}$."))
    need(points or shapes, "give the complex plane a point or a relation")
    span = float(max(r-l, t-b))
    need(1e-12 <= span <= 1e12, "choose a readable complex window")
    power = 10 ** math.floor(math.log10(span/9))
    step = next(m*power for m in (1,2,5,10) if m*power >= span/9)
    return dict(plane='complex', equal=True, x=g['x'], y=g['y'], caption=escape(g['caption']),
                real=r'$\operatorname{Re}$', imag=r'$\operatorname{Im}$', grid=step,
                scale=f'Grid lines are ${Fraction(str(step))}$ unit' + (' apart.' if step == 1 else 's apart.'),
                points=points, shapes=shapes, arrows=arrows)


def prepare(g):
    need(isinstance(g, dict) and isinstance(g.get('caption'), str) and g['caption'].strip(), "give the graph a caption describing its shape")
    for axis in ('x', 'y'):
        r = g.get(axis)
        need(isinstance(r, list) and len(r) == 2 and all(number(n) for n in r) and r[0] < r[1] and math.isfinite(r[1]-r[0]), f"give an increasing {axis} window")
    x0, x1 = g['x']; y0, y1 = g['y']
    if g.get('plane') == 'complex':
        return complex_plane(g)
    rule = equation(g.get('rule'))
    need(type(g.get('equal', False)) is bool, "equal must be true or false")
    holes = g.get('breaks', [])
    need(isinstance(holes, list) and all(number(x) and x0 <= x <= x1 for x in holes), "breaks must be x values inside the window")
    excluded = set(holes)
    open_points = []
    if isinstance(rule.left, ast.Name) and rule.left.id == 'y' and not any(isinstance(n, ast.Name) and n.id == 'y' for n in ast.walk(rule.right)):
        expr = rule.right
        cuts, poles = explicit(expr)
        excluded.update(poles)
        def heights(x):
            y = value_at(expr, x)
            return [] if y is None else [y]
        def on(x, y):
            return value_at(expr, x) is not None and exact(expr, Fraction(str(x))) == Fraction(str(y))
        open_points = [[x, y] for x in holes if x not in poles for y in heights(x) if y0 <= y <= y1]
        branches = 1
    else:
        need(not holes, "breaks belong on a y = f(x) graph")
        a, b, c, d, e, f = coefficients(rule)
        # At a fixed x, solve c*y² + (b*x+e)*y + (a*x²+d*x+f) = 0.
        need(c or b or e, "the equation must depend on y")
        disc = (b*b-4*c*a, 2*b*e-4*c*d, e*e-4*c*f)
        turns = {float(t) for t in roots(*disc)} if c else set()
        cuts = list(turns)
        if not c and b:
            excluded.add(-e/b)
            need(a*(-e/b)**2+d*(-e/b)+f != 0, "a pair of lines is not a conic curve here")
        for y in (y0, y1):
            cuts.extend(roots(a, b*y+d, c*y*y+e*y+f))
        def heights(x):
            if x in turns:
                return [-(b*x+e)/(2*c)]*2
            return roots(c, b*x+e, (a*x+d)*x+f)
        def on(x, y):
            x, y = Fraction(str(x)), Fraction(str(y))
            return a*x*x+b*x*y+c*y*y+d*x+e*y+f == 0
        branches = 2 if c else 1

    excluded = {float(x) for x in excluded}
    need(isinstance(g.get('points', []), list), "graph points must be a list")
    for p in g.get('points', []):
        need(isinstance(p, dict) and isinstance(p.get('name'), str) and p['name'].strip(), "name each graph point")
        x, y, off = p.get('x'), p.get('y'), p.get('off', False)
        need(number(x) and number(y) and x0 <= x <= x1 and y0 <= y <= y1, f"{p['name']} is outside the graph window")
        need(type(off) is bool and ((x not in excluded and on(x, y)) != off), f"{p['name']}: point does not match its on/off-curve declaration")

    paths = []
    edges = sorted({x0, x1, *(float(x) for x in [*cuts, *excluded] if x0 < x < x1)})
    for l, r in zip(edges, edges[1:]):
        count = max(24, math.ceil(SAMPLES*((r-l)/(x1-x0))))
        xs = [l, *(l+(r-l)*i/count for i in range(1, count)), r]
        # Near an excluded x the ordinary sample spacing can miss most of a tall branch.
        for edge, neighbor in ((l, xs[1]), (r, xs[-2])):
            if edge in excluded:
                for _ in range(52):
                    mid = edge + (neighbor-edge)/2
                    if mid in (edge, neighbor):
                        break
                    xs.append(mid)
                    neighbor = mid
        rows = [(x, heights(x)) for x in sorted(xs) if x not in excluded]
        for branch in range(branches):
            path = []
            for x, ys in rows:
                if len(ys) > branch and math.isfinite(ys[branch]):
                    path.append([float(x), float(ys[branch])])
                elif path:
                    paths.append(path); path = []
            if path:
                paths.append(path)
    # SVG clips the crossing segment. Don't send enormous coordinates farther along an asymptote.
    visible = []
    for path in paths:
        run = []
        for p, q in zip(path, path[1:]):
            if min(p[1], q[1]) <= y1 and max(p[1], q[1]) >= y0:
                if not run:
                    run.append(p)
                run.append(q)
            elif run:
                visible.append(run); run = []
        if run:
            visible.append(run)
    need(visible, "the graph has no visible curve in this window")
    guides = []
    need(isinstance(g.get('guides', []), list), "graph guides must be a list")
    for line in g.get('guides', []):
        need(isinstance(line, dict) and isinstance(line.get('name'), str) and line['name'].strip(), "name the dashed line")
        a, b, c, d, e, f = coefficients(equation(line.get('rule')))
        need(not (a or b or c) and (d or e), "a guide must be a straight line")
        ends = [(x, -(d*x+f)/e) for x in (x0, x1)] if e else []
        if d:
            ends.extend((-(e*y+f)/d, y) for y in (y0, y1))
        ends = sorted({(float(x), float(y)) for x, y in ends if x0 <= x <= x1 and y0 <= y <= y1})
        need(len(ends) >= 2, "dashed line misses the graph window")
        guides.append(dict(name=line['name'], rule=line['rule'], shown=f"${latex(line['rule'])}$", ends=[ends[0], ends[-1]]))
    points = [{**p, 'at': f"$({numeral(p['x'])}, {numeral(p['y'])})$"} for p in g.get('points') or []]
    return {**g, 'shown': f"${latex(g['rule'])}$", 'points': points, 'paths': visible, 'open': open_points, 'guides': guides, 'gaps': sorted(float(x) for x in excluded if x0 <= x <= x1)}
