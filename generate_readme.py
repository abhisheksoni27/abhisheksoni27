#!/usr/bin/env python3
"""Generate neofetch-style GitHub profile SVGs (dark & light mode)."""

from __future__ import annotations

import argparse
import calendar
import datetime as dt
import html
import json
import os
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
LINE_WIDTH = 56
SVG_WIDTH = 960
SVG_HEIGHT = 530

THEMES = {
    "dark": {
        "bg": "#0d1117",
        "border": "#30363d",
        "ascii": "#c9d1d9",
        "header": "#58a6ff",
        "rule": "#30363d",
        "key": "#e3b341",
        "dots": "#484f58",
        "value": "#e6edf3",
        "muted": "#8b949e",
        "add": "#3fb950",
        "del": "#f85149",
    },
    "light": {
        "bg": "#ffffff",
        "border": "#d0d7de",
        "ascii": "#24292f",
        "header": "#0969da",
        "rule": "#d0d7de",
        "key": "#9a6700",
        "dots": "#8c959f",
        "value": "#1f2328",
        "muted": "#656d76",
        "add": "#1a7f37",
        "del": "#cf222e",
    },
}


def compute_uptime(birth_date_str: str, today: dt.date | None = None) -> str:
    """Return exact age formatted as 'X years, Y months, Z days'."""
    today = today or dt.date.today()
    born = dt.date.fromisoformat(birth_date_str)

    years = today.year - born.year
    months = today.month - born.month
    days = today.day - born.day

    if days < 0:
        months -= 1
        prev_month = today.month - 1 or 12
        prev_year = today.year if today.month > 1 else today.year - 1
        days += calendar.monthrange(prev_year, prev_month)[1]

    if months < 0:
        years -= 1
        months += 12

    return f"{years} years, {months} months, {days} days"


def esc(text: str) -> str:
    return html.escape(text, quote=False)


def dot_leader(key: str, value: str, width: int = LINE_WIDTH) -> tuple[str, str, str]:
    """Return (key_part, dots_part, value_part) aligned to total width."""
    key_part = f"{key}:"
    dots_count = max(2, width - len(key_part) - len(value) - 2)
    return key_part, "." * dots_count, value


def render_kv_tspan(
    x: int,
    y: int,
    key: str,
    value: str,
    theme: dict[str, str],
    width: int = LINE_WIDTH,
) -> str:
    k, dots, v = dot_leader(key, value, width)
    return (
        f'<text x="{x}" y="{y}" xml:space="preserve">'
        f'<tspan fill="{theme["key"]}">{esc(k)}</tspan>'
        f'<tspan fill="{theme["dots"]}"> {dots} </tspan>'
        f'<tspan fill="{theme["value"]}">{esc(v)}</tspan>'
        f"</text>"
    )


def render_section_header(
    x: int, y: int, title: str, theme: dict[str, str], width: int = LINE_WIDTH
) -> str:
    prefix = f"- {title} "
    rule = "─" * max(4, width - len(prefix))
    return (
        f'<text x="{x}" y="{y}" xml:space="preserve">'
        f'<tspan fill="{theme["header"]}">{esc(prefix)}</tspan>'
        f'<tspan fill="{theme["rule"]}">{rule}</tspan>'
        f"</text>"
    )


def render_stats_block(
    x: int, y_start: int, line_h: int, stats: dict[str, int], theme: dict[str, str]
) -> list[str]:
    lines: list[str] = []
    repos = f"{stats['repos']:,}"
    contrib = f"{{Contributed: {stats['contributed']:,}}}"
    stars = f"{stats['stars']:,}"
    commits = f"{stats['commits']:,}"
    followers = f"{stats['followers']:,}"

    lines_added = stats["lines_added"]
    lines_deleted = stats["lines_deleted"]
    loc_total = f"{(lines_added - lines_deleted):,}"
    loc_add = f"{lines_added:,}++"
    loc_del = f"{lines_deleted:,}--"

    # Row 1: Repos: .. N {Contributed: M} | Stars: ........ S
    left_w = 31
    right_w = LINE_WIDTH - left_w - 3  # " | "
    r_left_dots = "." * max(2, left_w - len("Repos:") - len(repos) - len(contrib) - 3)
    r_right_dots = "." * max(2, right_w - len("Stars:") - len(stars) - 2)
    lines.append(
        f'<text x="{x}" y="{y_start}" xml:space="preserve">'
        f'<tspan fill="{theme["key"]}">Repos:</tspan>'
        f'<tspan fill="{theme["dots"]}"> {r_left_dots} </tspan>'
        f'<tspan fill="{theme["value"]}">{esc(repos)} </tspan>'
        f'<tspan fill="{theme["muted"]}">{esc(contrib)}</tspan>'
        f'<tspan fill="{theme["dots"]}"> | </tspan>'
        f'<tspan fill="{theme["key"]}">Stars:</tspan>'
        f'<tspan fill="{theme["dots"]}"> {r_right_dots} </tspan>'
        f'<tspan fill="{theme["value"]}">{esc(stars)}</tspan>'
        f"</text>"
    )

    # Row 2: Commits: ................... C | Followers: ... F
    c_left_dots = "." * max(2, left_w - len("Commits:") - len(commits) - 2)
    c_right_dots = "." * max(2, right_w - len("Followers:") - len(followers) - 2)
    lines.append(
        f'<text x="{x}" y="{y_start + line_h}" xml:space="preserve">'
        f'<tspan fill="{theme["key"]}">Commits:</tspan>'
        f'<tspan fill="{theme["dots"]}"> {c_left_dots} </tspan>'
        f'<tspan fill="{theme["value"]}">{esc(commits)}</tspan>'
        f'<tspan fill="{theme["dots"]}"> | </tspan>'
        f'<tspan fill="{theme["key"]}">Followers:</tspan>'
        f'<tspan fill="{theme["dots"]}"> {c_right_dots} </tspan>'
        f'<tspan fill="{theme["value"]}">{esc(followers)}</tspan>'
        f"</text>"
    )

    # Row 3: Lines of Code: total ( add++, del-- )
    loc_prefix = "Lines of Code:"
    loc_body = f"{loc_total} ( {loc_add}, {loc_del} )"
    loc_dots = "." * max(2, LINE_WIDTH - len(loc_prefix) - len(loc_body) - 2)
    lines.append(
        f'<text x="{x}" y="{y_start + line_h * 2}" xml:space="preserve">'
        f'<tspan fill="{theme["key"]}">{loc_prefix}</tspan>'
        f'<tspan fill="{theme["dots"]}"> {loc_dots} </tspan>'
        f'<tspan fill="{theme["value"]}">{esc(loc_total)} ( </tspan>'
        f'<tspan fill="{theme["add"]}">{esc(loc_add)}</tspan>'
        f'<tspan fill="{theme["value"]}">, </tspan>'
        f'<tspan fill="{theme["del"]}">{esc(loc_del)}</tspan>'
        f'<tspan fill="{theme["value"]}"> )</tspan>'
        f"</text>"
    )
    return lines


def build_svg(
    config: dict[str, Any],
    stats: dict[str, int],
    ascii_lines: list[str],
    theme_name: str,
) -> str:
    theme = THEMES[theme_name]
    line_h = 20
    right_x = 425

    # Center ASCII art vertically in the card
    ascii_total_h = len(ascii_lines) * 18
    ascii_start_y = max(36, (SVG_HEIGHT - ascii_total_h) // 2 + 12)
    ascii_x = 34

    ascii_elements = []
    for idx, line in enumerate(ascii_lines):
        y = ascii_start_y + idx * 18
        ascii_elements.append(
            f'<text x="{ascii_x}" y="{y}" fill="{theme["ascii"]}" '
            f'font-size="13.5px" xml:space="preserve">{esc(line)}</text>'
        )

    birth_date = os.environ.get("BIRTH_DATE") or config["birth_date"]
    uptime = compute_uptime(birth_date)

    y = 42
    info_elements: list[str] = []

    # Header: username@github + underline
    header_text = f"{config['username']}@github"
    info_elements.append(
        f'<text x="{right_x}" y="{y}" fill="{theme["header"]}" '
        f'font-weight="600" xml:space="preserve">{esc(header_text)}</text>'
    )
    y += line_h
    info_elements.append(
        f'<text x="{right_x}" y="{y}" fill="{theme["rule"]}" '
        f'xml:space="preserve">{"─" * LINE_WIDTH}</text>'
    )
    y += line_h

    # System / Role rows
    for key, val in [
        ("OS", config["os"]),
        ("Uptime", uptime),
        ("Host", config["host"]),
        ("Kernel", config["kernel"]),
        ("IDE", config["ide"]),
    ]:
        info_elements.append(render_kv_tspan(right_x, y, key, val, theme))
        y += line_h

    y += line_h // 2

    # Languages & Hobbies
    for key, val in [
        ("Languages.Programming", config["languages_programming"]),
        ("Languages.Real", config["languages_real"]),
        ("Hobbies", config["hobbies"]),
    ]:
        info_elements.append(render_kv_tspan(right_x, y, key, val, theme))
        y += line_h

    y += line_h // 2

    # Contact section
    info_elements.append(render_section_header(right_x, y, "Contact", theme))
    y += line_h
    for key, val in [
        ("Email", config["email"]),
        ("LinkedIn", config["linkedin"]),
        ("Web", config["web"]),
    ]:
        info_elements.append(render_kv_tspan(right_x, y, key, val, theme))
        y += line_h

    y += line_h // 2

    # GitHub Stats section
    info_elements.append(render_section_header(right_x, y, "GitHub Stats", theme))
    y += line_h
    info_elements.extend(render_stats_block(right_x, y, line_h, stats, theme))

    font_family = (
        "'JetBrains Mono', 'Fira Code', 'SFMono-Regular', Consolas, "
        "'Liberation Mono', Menlo, monospace"
    )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{SVG_WIDTH}" height="{SVG_HEIGHT}" viewBox="0 0 {SVG_WIDTH} {SVG_HEIGHT}" role="img" aria-label="{esc(config['username'])} GitHub Profile">
  <rect x="0.5" y="0.5" width="{SVG_WIDTH - 1}" height="{SVG_HEIGHT - 1}" rx="6" fill="{theme['bg']}" stroke="{theme['border']}" />
  <g font-family="{font_family}" font-size="14px">
    <g>
      {chr(10) + "      ".join(ascii_elements)}
    </g>
    <g>
      {chr(10) + "      ".join(info_elements)}
    </g>
  </g>
</svg>
"""


def graphql_query(token: str, query: str, variables: dict[str, Any] | None = None) -> dict[str, Any]:
    payload = json.dumps({"query": query, "variables": variables or {}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "profile-readme-generator",
        },
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if "errors" in data:
        raise RuntimeError(f"GitHub GraphQL error: {data['errors']}")
    return data["data"]


def fetch_github_stats(username: str, token: str, fallback: dict[str, int]) -> dict[str, int]:
    """Fetch live GitHub stats via GraphQL + REST API."""
    summary_query = """
    query($login: String!) {
      user(login: $login) {
        followers { totalCount }
        repositories(ownerAffiliations: OWNER, first: 100) {
          totalCount
          nodes {
            nameWithOwner
            isFork
            stargazerCount
          }
        }
        repositoriesContributedTo(
          first: 1
          includeUserRepositories: false
          contributionTypes: [COMMIT, PULL_REQUEST, ISSUE, REPOSITORY]
        ) {
          totalCount
        }
        contributionsCollection {
          contributionYears
        }
      }
    }
    """
    data = graphql_query(token, summary_query, {"login": username})
    user = data["user"]

    repos = user["repositories"]["totalCount"]
    contributed = user["repositoriesContributedTo"]["totalCount"]
    followers = user["followers"]["totalCount"]
    stars = sum(node["stargazerCount"] for node in user["repositories"]["nodes"])
    years = user["contributionsCollection"]["contributionYears"]

    # Sum commit contributions across all active years
    commits = 0
    year_query = """
    query($login: String!, $from: DateTime!, $to: DateTime!) {
      user(login: $login) {
        contributionsCollection(from: $from, to: $to) {
          totalCommitContributions
          restrictedContributionsCount
        }
      }
    }
    """
    for yr in years:
        yr_data = graphql_query(
            token,
            year_query,
            {
                "login": username,
                "from": f"{yr}-01-01T00:00:00Z",
                "to": f"{yr}-12-31T23:59:59Z",
            },
        )
        cc = yr_data["user"]["contributionsCollection"]
        commits += cc["totalCommitContributions"] + cc["restrictedContributionsCount"]

    # Sum LOC additions/deletions across non-fork owned repos via REST stats/contributors
    lines_added = 0
    lines_deleted = 0
    loc_ok = False
    for node in user["repositories"]["nodes"]:
        if node["isFork"]:
            continue
        repo_name = node["nameWithOwner"]
        url = f"https://api.github.com/repos/{repo_name}/stats/contributors"
        req = urllib.request.Request(
            url,
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "User-Agent": "profile-readme-generator",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                if resp.status == 200:
                    contributors = json.loads(resp.read().decode("utf-8"))
                    if isinstance(contributors, list):
                        for entry in contributors:
                            author = entry.get("author") or {}
                            if author.get("login", "").lower() == username.lower():
                                for week in entry.get("weeks", []):
                                    lines_added += week.get("a", 0)
                                    lines_deleted += week.get("d", 0)
                                loc_ok = True
        except urllib.error.URLError:
            continue

    return {
        "repos": repos,
        "contributed": contributed,
        "stars": stars,
        "commits": commits,
        "followers": followers,
        "lines_added": lines_added if loc_ok else fallback["lines_added"],
        "lines_deleted": lines_deleted if loc_ok else fallback["lines_deleted"],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate GitHub profile SVGs.")
    parser.add_argument(
        "--fetch-stats",
        action="store_true",
        help="Fetch live stats from GitHub API (requires GITHUB_TOKEN).",
    )
    args = parser.parse_args()

    config = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    stats_path = ROOT / "stats_cache.json"
    stats = json.loads(stats_path.read_text(encoding="utf-8"))
    ascii_lines = (ROOT / "ascii_art.txt").read_text(encoding="utf-8").splitlines()

    if args.fetch_stats:
        token = os.environ.get("GITHUB_TOKEN")
        if not token:
            raise SystemExit("GITHUB_TOKEN environment variable is required with --fetch-stats")
        stats = fetch_github_stats(config["username"], token, stats)
        stats_path.write_text(json.dumps(stats, indent=2) + "\n", encoding="utf-8")

    for theme_name in ("dark", "light"):
        svg = build_svg(config, stats, ascii_lines, theme_name)
        (ROOT / f"{theme_name}_mode.svg").write_text(svg, encoding="utf-8")

    # Bust GitHub Camo CDN cache so updates appear immediately
    ver = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d%H%M%S")
    readme = f"""<div align="center">
  <a href="https://github.com/{config['username']}">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="dark_mode.svg?v={ver}" />
      <source media="(prefers-color-scheme: light)" srcset="light_mode.svg?v={ver}" />
      <img alt="{config['username']}'s GitHub Profile" src="dark_mode.svg?v={ver}" width="100%" />
    </picture>
  </a>
</div>
"""
    (ROOT / "README.md").write_text(readme, encoding="utf-8")


if __name__ == "__main__":
    main()
