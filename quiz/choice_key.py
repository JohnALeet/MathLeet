"""Check the numbered choices before saving a quiz question."""


def check(options, answer, numbered_lines=False):
    if not isinstance(options, list) or not all(isinstance(c, str) and c.strip() for c in options):
        raise SystemExit("Give each choice some text.")
    if type(answer) is not int or not 1 <= answer <= len(options):
        raise SystemExit(f"Use a whole answer number from 1 to {len(options)}.")
    if not numbered_lines and len({" ".join(c.split()) for c in options}) != len(options):
        raise SystemExit("Give each choice distinct text.")
