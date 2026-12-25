"""Keep the validated source beside its page for Home and weekly review."""


def keep(source, text, page):
    path = page.with_suffix(".json")
    if path.resolve() == source.resolve():
        return
    try:
        with path.open("x", encoding="utf-8") as f:
            f.write(text)
    except FileExistsError:
        if path.read_text(encoding="utf-8") != text:
            raise SystemExit(f"A different file already uses this name. Edit {path} or choose another name.")
