"""Author tool: python3 algebra/prove.py algebra/sections/*.json [--write Batch.lean]

Reads math with lines.Reader, using Lean terms instead of numeric values. Equation
branches include their own domains. For an expression, only the *old* domain is
assumed: a new denominator or radical must be legal there too, and one that is
gone must follow from what is left or given. A listed answer
must satisfy the original check, not just the last (possibly squared) line.
--write keeps the attempted statements, including failed ones. Exit 1 means
some claims were not translated or proved. It does not mean the lesson is wrong.
Set MATHLEET_LEAN to a Lake project with Mathlib (default: data/lean, as for the pages).
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import lines


class Unsupported(ValueError):
    pass


def tight(tex):
    return re.sub(r'\s', '', lines.bare(tex))


def join(parts, op):
    parts = list(dict.fromkeys(parts))
    return parts[0] if len(parts) == 1 else '(' + f' {op} '.join(parts) + ')'


class Term:
    def __init__(self, ctx, text, integer=None, positive=False):
        self.ctx, self.text, self.integer, self.positive = ctx, text, integer, positive

    def __str__(self):
        return self.text

    def op(self, sign, b):
        integer, pos = None, self.positive
        if isinstance(b, Term):
            pos = pos and b.positive and sign in ('+', '*', '/')
            if self.integer is not None and b.integer is not None:
                a, n = self.integer, b.integer
                integer = {'+': a+n, '-': a-n, '*': a*n}.get(sign)
        return Term(self.ctx, f'({self} {sign} {b})', integer, pos)

    def __add__(self, b): return self.op('+', b)
    def __sub__(self, b): return self.op('-', b)
    def __mul__(self, b): return self.op('*', b)
    def __abs__(self): return Term(self.ctx, f'‖{self}‖')

    def __neg__(self):
        return Term(self.ctx, f'(-{self})', -self.integer if self.integer is not None else None)

    def __truediv__(self, b):
        self.ctx.guard(f'{b} ≠ 0')
        return self.op('/', b)

    def __pow__(self, n):
        k = n.integer
        if k is None:
            if self.text == '(Real.exp 1)':
                return Term(self.ctx, f'(Real.exp {n})')
            positive = self.positive or any(h in (f'{self} > (0 : ℝ)', f'(0 : ℝ) < {self}') for _, h in self.ctx.hyps)
            if not positive or self.ctx.complex_math:
                raise Unsupported('noninteger power without a known positive real base')
            return Term(self.ctx, f'({self} ^ {n})', positive=True)
        if k <= 0:
            self.ctx.guard(f'{self} ≠ 0')
        exponent = str(k) if n.text == f'({k} : ℝ)' else n.text.replace(': ℝ', ': ℤ')
        return self.op('^', exponent)


class Reader(lines.Reader):
    """Reuse precedence, multiplication, fractions, powers, grouping and function syntax."""
    def __init__(self, tex, ctx, values):
        super().__init__(lines.bare(tex), values)
        self.ctx = ctx

    def apply(self, names):
        arg = self.group('(', ')')
        for name in reversed(names):
            letter, rule = self.values[name]
            if name in self.ctx.when:   # the rule the lesson picked is for these inputs only
                self.ctx.guard(Reader.condition(self.ctx, self.ctx.when[name], letter, arg))
            arg = Reader(rule, self.ctx, {**self.ctx.values, letter: arg}).all()
        return arg

    @staticmethod
    def condition(ctx, tex, letter, arg):
        groups = lines.statements(tex)
        def one(s):
            sides, signs = lines.split(s)
            found = [Reader(side, ctx, {letter: arg}).all() for side in sides]
            return join([f'{a} {sign} {b}' for a, sign, b in zip(found, signs, found[1:])], '∧')
        return join([join([one(s) for s in group], '∧') for group in groups], '∨')

    def piece(self):
        t = self.peek() or ''
        if re.fullmatch(r'\d*\.\d+|\d+', t):
            self.take()
            return Term(self.ctx, f'({"0" if t.startswith(".") else ""}{t} : ℝ)', int(t) if t.isdigit() else None, any(c in '123456789' for c in t))
        if t == r'\sqrt':
            self.take()
            if self.peek() == '[' or self.ctx.complex_math:
                raise Unsupported('indexed or complex root')
            arg = self.argument()
            self.ctx.guard(f'0 ≤ {arg}')
            return Term(self.ctx, f'(Real.sqrt {arg})')
        if t in (r'\log', r'\ln'):
            self.take()
            if self.ctx.complex_math:
                raise Unsupported('complex logarithm')
            base = '10'
            if self.peek() == '_':
                if t != r'\log':
                    raise Unsupported('natural logarithm with a base')
                self.take()
                base = self.argument()
            arg = self.input()
            self.ctx.guard(f'0 < {arg}')
            if t == r'\ln':
                return Term(self.ctx, f'(Real.log {arg})')
            if base != '10':
                self.ctx.guard(f'0 < {base}')
                self.ctx.guard(f'{base} ≠ 1')
            return Term(self.ctx, f'(Real.logb {base} {arg})')
        if t in (r'\lfloor', r'\lceil'):
            self.take()
            arg = self.sum()
            self.take('\\r' + t[2:])
            op = 'floor' if t == r'\lfloor' else 'ceil'
            return Term(self.ctx, f'((Int.{op} {arg} : ℤ) : ℝ)')
        if t in (r'\overline', r'\Re', r'\Im'):
            self.take()
            arg = self.group('{', '}') if t == r'\overline' else self.group('(', ')')
            op = {r'\overline': 'star', r'\Re': 'Complex.re', r'\Im': 'Complex.im'}[t]
            return Term(self.ctx, f'({op} ({arg} : ℂ))')
        if t == r'\pi':
            self.take()
            return Term(self.ctx, 'Real.pi')
        if t in (r'\sin', r'\cos', r'\exp') and not self.ctx.complex_math:
            self.take()
            return Term(self.ctx, f'(Real.{t[1:]} {self.input()})')
        if t[1:] in lines.FUNCTIONS:
            raise Unsupported(f'no translation for {t}')
        if re.fullmatch('[a-zA-Z]', t) and not any(k[0] == t for k in self.ctx.rules):
            self.take()
            if self.peek() == '_':
                self.take()
                sub = self.word() if self.peek() == '{' else self.take()
                if not re.fullmatch('[A-Za-z0-9]+', sub):
                    raise Unsupported('unsupported subscript')
                t += '_' + sub
            if t in self.values:
                if self.values[t] is self.ctx.values.get(t):
                    self.ctx.used.add(t)
                return self.values[t]
            if t in ('i', 'e'):
                return Term(self.ctx, 'Complex.I' if t == 'i' else '(Real.exp 1)')
            return self.ctx.variable(t)
        return super().piece()


class Context:
    def __init__(self, item, texts):
        self.complex = item.get('complex', '').split()
        self.rules = lines.known(item.get('functions'))
        rules, unclear = lines.pieces(item.get('problem', ''), item.get('functions'))
        if unclear:
            raise Unsupported(f'which rule applies: {", ".join(unclear)} has more than one')
        # {f: condition} for a function with several rules. A lesson gives the one it uses.
        self.when = {}
        for name, shown in rules.items():
            if isinstance(shown, list):
                conditions = [when for rule, when in shown if rule == tight(item['functions'][name])]
                if len(conditions) != 1:
                    raise Unsupported(f'the rule for {name} is not one of those in the problem')
                self.when[name.replace(' ', '')[0]] = conditions[0]
        self.complex_math = self.complex or any('i' in lines.letters(t) for t in [*texts, *(v for _, v in self.rules.values())])
        self.names, self.domain, self.hyps = {}, [], []
        self.values = dict(self.rules)
        self.used = set()

    def variable(self, name):
        if not re.fullmatch(r'[A-Za-z](?:_[A-Za-z0-9]+)?', name):
            raise Unsupported('unsupported variable name')
        self.names[name] = 'ℂ' if name in self.complex else 'ℝ'
        return Term(self, name)

    def guard(self, prop):
        if prop not in self.domain:
            self.domain.append(prop)

    def expr(self, tex):
        return Reader(tex, self, self.values).all()

    def guarded(self, prop):
        parts, self.domain = self.domain, []
        return join([*parts, prop], '∧')

    def atom(self, tex):
        sides, signs = lines.split(tex)
        if not signs:
            raise Unsupported(f'expected an equation or comparison: {tex}')
        values = [self.expr(s) for s in sides]
        return self.guarded(join([f'{a} {s} {b}' for a, s, b in zip(values, signs, values[1:])], '∧'))

    def prop(self, tex):
        def atom(s):
            if r'\pm' in s:
                return join([self.atom(s.replace(r'\pm', a).replace(r'\mp', b)) for a, b in [('+', '-'), ('-', '+')]], '∨')
            return self.atom(s)
        groups = lines.statements(tex)
        if not all(groups):
            raise Unsupported('empty equation')
        return join([join([atom(s) for s in group], '∧') for group in groups], '∨')

    def given(self, tex, assigned=()):
        goals = []
        if tex:
            groups = lines.statements(tex)
            for i, s in enumerate(groups[0] if len(groups) == 1 else [tex], 1):
                self.used.clear()
                prop = self.prop(s)
                if self.used.intersection(assigned):
                    goals.append(prop)
                else:
                    self.hyps.append((f'given{i}', prop))
        return goals

    def assume_domain(self):
        # Closed conditions are obligations: assuming 2 ≠ 0 is harmless,
        # but assuming 0 ≠ 0 would certify every result from a typo.
        fixed = []
        for i, p in enumerate(self.domain, 1):
            if any(re.search(rf'(?<![\w.]){k}(?!\w)', p) for k in self.names):
                self.hyps.append((f'domain{i}', p))
            else:
                fixed.append(p)
        self.domain = fixed

    def statement(self, prop):
        return ' '.join([*(f'({k} : {v})' for k, v in sorted(self.names.items())), *(f'({k} : {v})' for k, v in self.hyps), ':', prop])


def step(before, after, item, gains=False):
    ctx = Context(item, [before, after, item.get('given', '')])
    ctx.given(item.get('given'))
    if lines.is_statement(before):
        a, b = ctx.prop(before), ctx.prop(after)
        goal = f'{a} {"→" if gains else "↔"} {b}'
    else:
        a = ctx.expr(before)
        old, ctx.domain = ctx.domain, []
        b = ctx.expr(after)
        new, ctx.domain = ctx.domain, old
        about = lambda p: any(re.search(rf'(?<![\w.]){k}(?!\w)', p) for k in ctx.names)
        lost = [p for p in old if p not in new and about(p)]
        if lost:
            # x/x equals 1 wherever x/x has a value, but 1 has one at 0 too: the new domain has to give back the old one.
            # A condition without a letter is never assumed: from 0 ≠ 0 anything would follow.
            there = [p for p in new if about(p)]
            goal = join([*(p for p in [*old, *new] if not about(p)),
                         f'({join(there, "∧") if there else "True"} → {join(lost, "∧")})',
                         f'({join([p for p in old if about(p)], "∧")} → {join([*(p for p in there if p not in old), f"{a} = {b}"], "∧")})'], '∧')
        else:
            ctx.assume_domain()
            ctx.expr(after)
            goal = ctx.guarded(f'{a} = {b}')
    return ctx.statement(goal)


def answer(problem, item, one=None):
    answers = item.get('answers', [])
    candidates = answers if one is None else [one]
    texts = [problem, item.get('given', ''), *(str(v) for a in candidates for v in a.values())]
    ctx = Context(item, texts)
    ctx.given(item.get('given'))
    if one is None and any(tight(when) != tight(item.get('given') or '') for when in ctx.when.values()):
        raise Unsupported('the answers for the other rules of the function are not proved')
    original = ctx.prop(problem)
    alternatives = []
    problem_names = set(ctx.names)
    for a in candidates:
        if extra := a.keys() - problem_names:
            raise Unsupported(f'{", ".join(sorted(extra))} not in the problem or given')
        candidate = Context(item, texts)
        values = {k: candidate.expr(str(v)) for k, v in a.items()}
        if a.keys() & candidate.names.keys():
            raise Unsupported('answer refers to an assigned letter')
        if one is not None:
            # The proposed formula must be defined under the stated givens.
            guards, candidate.domain = candidate.domain, []
            for k, v in values.items():
                candidate.values[k] = Term(candidate, f'({v} : {ctx.names[k]})')
            goals = candidate.given(item.get('given'), a)
            return candidate.statement(join([*guards, *goals, candidate.prop(problem)], '∧'))
        ctx.names.update(candidate.names)
        alternatives.append(candidate.guarded(join([f'{k} = {v}' for k, v in values.items()], '∧')))
    return ctx.statement(f'{original} → {join(alternatives, "∨") if alternatives else "False"}')


def tasks(doc):
    for group, key in [('example', 'examples'), ('start', 'starts'), ('paper', 'paper'), ('mixed', 'items')]:
        for i, item in enumerate(doc.get(key, []), 1):
            label = f'{group} {i}'
            if group == 'example':
                steps = item['steps']
                problem = steps[0].get('before')
                for n, s in enumerate(steps, 1):
                    where = f'{label} step {n}'
                    if 'before' in s and 'after' in s:
                        yield where, step, (s['before'], s['after'], item, s.get('gains', False))
                    else:
                        yield where, None, s.get('kind', 'no math lines')
            elif group == 'start':
                seq = item['lines']
                problem = seq[0]
                for n, (a, b) in enumerate(zip(seq, seq[1:]), 2):
                    yield f'{label} line {n}', step, (a, b, item, n in item.get('gains', []))
            else:
                problem = item.get('check')
                if isinstance(problem, list):
                    yield f'{label} check', step, (*problem, item)
                    continue
                if not problem:
                    yield f'{label} check', None, item.get('unchecked', 'no check line')
            if problem and (item.get('answers') or item.get('none')):
                for n, a in enumerate(item.get('answers', []), 1):
                    yield f'{label} answer {n}', answer, (problem, item, a)
                # Inequality lessons list test points, but show an interval as the answer.
                final = (steps[-1].get('after', '') if group == 'example' else seq[-1] if group == 'start'
                         else item.get('answer', '').strip('$'))
                signs = lines.split(lines.bare(problem))[1]
                if signs and all(s in '<>≤≥' for s in signs) and lines.is_statement(final):
                    yield f'{label} solution interval', step, (problem, final, item)
                else:
                    yield f'{label} all answers', answer, (problem, item)


PROJECT = Path(os.environ.get('MATHLEET_LEAN') or Path(__file__).resolve().parent.parent / 'data/lean')
LAKE = shutil.which('lake') or shutil.which('lake', path=str(Path.home() / '.elan/bin'))


def available():
    return LAKE and PROJECT.is_dir()


HEADER = '''import Mathlib
set_option autoImplicit false
set_option maxErrors 0
set_option maxHeartbeats 30000
macro "lesson" : tactic => `(tactic| (
  try rfl
  try simp (disch := first | assumption | positivity | norm_num) only [Real.norm_eq_abs,
    Real.sqrt_sq_eq_abs, Real.sqrt_mul, Real.logb_mul, Real.logb_div, Real.logb_pow,
    Real.logb_self_eq_one, Real.rpow_logb, Real.logb_rpow, Real.logb_eq_iff_rpow_eq,
    Real.exp_log, Real.log_exp, Real.log_pow] at *
  try norm_num at *
  try simp_all [mul_eq_zero, Real.sq_sqrt, Real.mul_self_sqrt]
  repeat' (first | (apply Iff.intro) | (intro) | (apply And.intro) | cases_type And Or)
  all_goals try simp_all
  all_goals first | assumption | (ring <;> done) | positivity | linarith | nlinarith | (field_simp [*] at * <;> first | (ring <;> done) | nlinarith) | grind))
'''


def check(claims, write=None):
    code = HEADER.splitlines()
    locations = {}
    for label, statement in claims:
        code.append('-- ' + ' '.join(label.splitlines()))
        locations[len(code) + 1] = label
        code.append(f'example {statement} := by lesson')
    code.append('#eval "Batch complete"')
    text = '\n'.join(code) + '\n'
    if write:
        Path(write).write_text(text, encoding='utf-8')

    def all_failed(reason):
        return dict.fromkeys(locations.values(), reason)

    if not available():
        return all_failed('Lean or the Mathlib project is unavailable')
    with tempfile.TemporaryDirectory() as tmp:
        file = Path(tmp) / 'Batch.lean'
        file.write_text(text, encoding='utf-8')
        run = subprocess.run([LAKE, 'env', 'lean', '-j1', '-DmaxErrors=0', '--json', str(file)], cwd=PROJECT, text=True, capture_output=True)
    errors, finished = {}, False
    for line in run.stdout.splitlines():
        try:
            msg = json.loads(line)
        except ValueError:
            return all_failed(line)
        reason = msg['data']
        if msg['severity'] == 'error' or 'sorry' in reason:
            label = locations.get(msg['pos']['line'])
            if label is None:
                return all_failed(reason)
            errors[label] = (errors[label] + '\n' if label in errors else '') + reason
        if msg['severity'] == 'information' and 'Batch complete' in reason:
            finished = True
    if not finished or run.stderr.strip() or (run.returncode and not errors):
        return all_failed(run.stderr.strip() or f'Lean did not finish the batch (exit {run.returncode}): {run.stdout[-300:]}')
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('files', nargs='+', type=Path)
    parser.add_argument('--write', type=Path)
    args = parser.parse_args()
    if args.write and args.write.resolve() in {f.resolve() for f in args.files}:
        parser.error('write the Lean batch to a different file from the lessons')
    claims, skipped = [], {}
    for file in args.files:
        for loc, fn, args_ in tasks(json.loads(file.read_text(encoding='utf-8'))):
            label = f'{file}: {loc}'
            try:
                if fn is None:
                    raise Unsupported(args_)
                claims.append((label, fn(*args_)))
            except (ValueError, RecursionError) as err:
                skipped[label] = str(err)
    errors = check(claims, args.write)
    for group, rows in [('proved', {k: '' for k, _ in claims if k not in errors}), ('not translated', skipped), ('not proved', errors)]:
        print(f'{group}: {len(rows)}')
        for k, v in rows.items():
            print(f'  {k}' + (f': {v}' if v else ''))
    return int(bool(errors or skipped))


if __name__ == '__main__':
    raise SystemExit(main())
