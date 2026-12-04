"""Render both terminal themes and their accessible, linked README equivalent."""

from base64 import b64encode
from datetime import date, datetime
from html import escape
import json
from pathlib import Path
from zoneinfo import ZoneInfo

from github_data import USER, profile_data

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "scripts" / "assets"
LINKEDIN = "https://www.linkedin.com/in/aleksei-rozhok-5352b9454/"
SINCE = date(2006, 10, 4)
THEMES = {
    "dark": dict(bg="#10161c", chrome="#171e26", rule="#37414c", text="#e0e7ed",
                 muted="#97a4af", grid="#505f6b", link="#82bcf4", cursor="#e9ad71"),
    "light": dict(bg="#fbfcfd", chrome="#eef2f5", rule="#cbd4db", text="#26313b",
                  muted="#566472", grid="#9caab5", link="#265d90", cursor="#8e4e11"),
}
INK = json.loads((ASSETS / "ubuntu-mono.json").read_text())
PORTRAITS = json.loads((ASSETS / "portrait.json").read_text())
CONTROLS = b64encode((ASSETS / "window-controls.svg").read_bytes()).decode()


def uptime(today):
    months = (today.year - SINCE.year) * 12 + today.month - SINCE.month
    if today.day < SINCE.day:
        months -= 1
    year, month = divmod(SINCE.year * 12 + SINCE.month - 1 + months, 12)
    days = (today - date(year, month + 1, SINCE.day)).days
    years, months = divmod(months, 12)
    parts = [(years, "year"), (months, "month"), (days, "day")]
    return ", ".join(f"{n} {unit}{'s' if n != 1 else ''}" for n, unit in parts if n) or "0 days"


def status_rows(today):
    return [
        ("OS", "macOS, linux"), ("Uptime", uptime(today)), ("Host", "Yandex"),
        ("Kernel", "ClickHouse dev"), ("IDE", "Codex, Sublime Text"),
        ("Languages", "C/C++, Python, Go"), ("Languages", "Russian, English"),
        ("Hobbies", "long-distance running"),
    ]


def shorten(value, width):
    return value if len(value) <= width else value[:width - 1] + "…"


class Terminal:
    """Place Ubuntu Mono glyphs on the same cell grid in every SVG viewer."""

    def __init__(self, theme, height):
        self.colors = THEMES[theme]
        self.height = height
        self.used = {}
        self.body = []

    def run(self, value, x, y, color="text", size=17, bold=False, leading=None):
        value = str(value)
        weight = "bold" if bold else "regular"
        fill = self.colors.get(color, color)
        baseline = y + size * .83 + ((leading or size) - size) / 2
        scale = size / 1000
        glyphs = []
        for i, char in enumerate(value):
            if char == " ":
                continue
            path = INK[weight].get(char)
            if path:
                key = f"{weight[0]}{ord(char):x}"
                self.used[key] = path
                glyphs.append(f'<use href="#{key}" x="{i * 500}"/>')
            else:
                glyphs.append(f'<text transform="translate({i*500} 0) scale(1 -1)" '
                              f'font-family="monospace" font-size="1000" textLength="500" '
                              f'lengthAdjust="spacingAndGlyphs">{escape(char)}</text>')
        if glyphs:
            self.body.append(f'<g fill="{fill}" transform="translate({x:g} {baseline:g}) '
                             f'scale({scale:g} {-scale:g})">{"".join(glyphs)}</g>')
        return x + len(value) * size / 2

    def table(self, headers, rows, y, numbers=(), links=()):
        widths = [max([len(header)] + [len(row[i]) for row in rows]) for i, header in enumerate(headers)]
        # Keep future larger values or a long repository name inside the right pane.
        columns = 4 + sum(width + 3 for width in widths)
        size = min(17, 2 * 574 / columns)
        x0 = 405
        x = self.run("   ┌", x0, y, "grid", size)
        for i, header in enumerate(headers):
            pad = "─" * (widths[i] - len(header))
            x = self.run("─" + (pad if i in numbers else ""), x, y, "grid", size)
            x = self.run(header, x, y, "text", size, bold=True)
            end = "┐" if i == len(headers) - 1 else "┬"
            x = self.run(("" if i in numbers else pad) + "─" + end, x, y, "grid", size)
        for idx, row in enumerate(rows, start=1):
            y += 17
            x = self.run(f"{idx}. ", x0, y, "muted", size)
            x = self.run("│", x, y, "grid", size)
            for i, cell in enumerate(row):
                value = cell.rjust(widths[i]) if i in numbers else cell.ljust(widths[i])
                x = self.run(" " + value + " ", x, y, "link" if i in links else "text", size)
                x = self.run("│", x, y, "grid", size)
        y += 17
        self.run("   └" + "┴".join("─" * (w + 2) for w in widths) + "┘", x0, y, "grid", size)
        return y + 17

    def prompt(self, y, sql):
        self.run(USER + " :)", 405, y, "link", bold=True)
        for line in sql:
            self.run(line, 515, y)
            y += 17
        return y + 4

    def svg(self):
        c = self.colors
        paths = "\n".join(f'<path id="{key}" d="{path}"/>' for key, path in sorted(self.used.items()))
        return f'''<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="{self.height}" viewBox="0 0 1000 {self.height}" role="img" aria-labelledby="title description">
<title id="title">{USER} · GitHub terminal</title>
<desc id="description">ASCII portrait and ClickHouse-style tables. Profile details and links follow the image in the README.</desc>
<defs><clipPath id="window"><rect width="1000" height="{self.height}" rx="11"/></clipPath>
{paths}
</defs>
<g clip-path="url(#window)">
<rect width="1000" height="{self.height}" fill="{c["bg"]}"/>
<rect width="1000" height="43" fill="{c["chrome"]}"/>
<path d="M0 43.5H1000 M379.5 44V{self.height}" fill="none" stroke="{c["rule"]}"/>
<image href="data:image/svg+xml;base64,{CONTROLS}" x="21" y="16" width="64" height="12"/>
''' + "\n".join(self.body) + f'''
</g><rect x=".5" y=".5" width="999" height="{self.height-1}" rx="10.5" fill="none" stroke="{c["rule"]}"/>
</svg>
'''


def render(theme, fields, repos, featured):
    height = 630 + (len(featured) - 3) * 17
    canvas = Terminal(theme, height)
    canvas.run(f"{USER}@github: ~", 429.5, 14.5, "muted", 15)
    canvas.run("$", 24, 64, "link", 18, bold=True)
    canvas.run("neofetch", 41, 64, size=18)
    art = PORTRAITS[theme]
    for line, (chars, tones) in enumerate(zip(art["rows"], art["tones"])):
        for col, char in enumerate(chars):
            if char != " ":
                canvas.run(char, 31.5 + 9.9 * col, 150 + (height - 630)/2 + 17.45 * line,
                           art["palette"][int(tones[col])], 19.8, leading=17.45)
    y = canvas.prompt(60, ["select * from github.user_status"])
    y = canvas.table(("field", "value"), fields, y)
    y = canvas.prompt(y + 10, ["select * from user.contacts"])
    y = canvas.table(("contact", "url"), [("LinkedIn", LINKEDIN.removeprefix("https://www.").rstrip("/"))], y, links=(1,))
    y = canvas.prompt(y + 10, ["select * from github.stats"])
    stats = [(slug.split("/")[1].lower(), *map(str, counts)) for slug, *counts in repos]
    y = canvas.table(("repository", "commits", "lines_added", "lines_removed", "prs"),
                     stats, y, numbers=(1, 2, 3, 4), links=(0,))
    y = canvas.prompt(y + 10, ["select * from github.pr", "order by lines_changed desc limit 3"])
    rows = []
    for slug, feature, changed, _ in featured:
        repo, number = slug.rsplit("#", 1)
        rows.append((shorten(repo, 23 - len(number) - 1) + "#" + number, shorten(feature, 18), str(changed)))
    y = canvas.table(("projects", "feature", "lines_changed"), rows, y, numbers=(2,), links=(0,))
    canvas.run(USER + " :)", 405, y + 9, "link", bold=True)
    canvas.body.append(f'<rect x="515" y="{y+10}" width="8" height="16" fill="{canvas.colors["cursor"]}"/>')
    return canvas.svg()


def markdown(fields, repos, featured):
    alt = "roaldm153’s terminal profile with an ASCII portrait, ClickHouse contributions and GitHub stats"
    images = "".join(f"![{alt}](assets/terminal-{t}.svg#gh-{t}-mode-only)" for t in ("dark", "light"))
    lines = [images, "", "<details>", "<summary>Profile details and links</summary>", "",
             "| Field | Value |", "| --- | --- |"]
    lines.extend(f"| {k} | {v} |" for k, v in fields)
    lines += ["", f"[LinkedIn]({LINKEDIN})", "",
              "| Repository | Commits | Lines added | Lines removed | PRs |",
              "| --- | ---: | ---: | ---: | ---: |"]
    for slug, commits, added, removed, prs in repos:
        lines.append(f"| [{slug}](https://github.com/{slug}) | {commits} | {added:,} | {removed:,} | {prs} |")
    lines += ["", "| Project | Feature | Lines changed |", "| --- | --- | ---: |"]
    for slug, feature, size, url in featured:
        # A PR title is untrusted text, including when it contains Markdown syntax.
        safe = escape(feature).replace("\\", "\\\\")
        for char in "|[]*`_!~":
            safe = safe.replace(char, "\\" + char)
        lines.append(f"| [{slug}]({url}) | {safe} | {size:,} |")
    return "\n".join(lines + ["", "</details>", ""])


def main():
    today = datetime.now(ZoneInfo("Europe/Moscow")).date()
    repos, featured = profile_data(today)
    fields = status_rows(today)
    outputs = {ROOT / "README.md": markdown(fields, repos, featured)}
    for theme in THEMES:
        outputs[ROOT / "assets" / f"terminal-{theme}.svg"] = render(theme, fields, repos, featured)
    for path, content in outputs.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    print(f"Rendered {today}: {len(repos)} repositories and {len(featured)} featured PRs.")


if __name__ == "__main__":
    main()
