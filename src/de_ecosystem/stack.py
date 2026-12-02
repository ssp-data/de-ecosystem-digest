"""The declarative data stack, loaded from stack.yaml — the single place for
engine, sources (RSS feeds, Bluesky feeds, GitHub repos) and every tracked tool
with its buzz keyword and GitHub repo.

Precedence: environment variable > stack.yaml > built-in default, so the YAML is
the readable source of truth while env vars still override for one-off runs.
"""
from __future__ import annotations
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
import yaml

STACK_FILE = "stack.yaml"
UNCATEGORIZED = "other"


@dataclass
class Stack:
    engine: str = "datafusion"
    db_path: str = "de_ecosystem.duckdb"
    rss_feeds: list[str] = field(default_factory=list)
    bsky_feeds: list[str] = field(default_factory=list)
    bsky_max_pages: int = 40
    github_slice: str = "data/raw/gharchive/*.json.gz"
    github_extra_repos: list[str] = field(default_factory=list)
    window_days: int = 90
    tools: list[str] = field(default_factory=list)          # PyPI packages, stack.yaml order
    tool_categories: dict[str, str] = field(default_factory=dict)
    tool_keywords: dict[str, str] = field(default_factory=dict)
    tool_repos: dict[str, str] = field(default_factory=dict)  # PyPI package -> GitHub repo
    # name -> (category, keyword) for tools tracked by mentions only (no PyPI)
    buzz_only: dict[str, tuple[str, str]] = field(default_factory=dict)

    def category(self, tool: str) -> str:
        return self.tool_categories.get(tool, UNCATEGORIZED)

    def keyword(self, tool: str) -> str:
        """Substring matched in posts/article titles for buzz (default: the name)."""
        return self.tool_keywords.get(tool, tool)

    def keyword_pattern(self, tool: str) -> str:
        """Whole-word regex for the keyword ("rill" must not match "drill")."""
        return keyword_pattern(self.keyword(tool))

    @property
    def github_repos(self) -> list[str]:
        """Repos filtered from GH Archive: every tool repo + the extras."""
        return list(dict.fromkeys([*self.tool_repos.values(), *self.github_extra_repos]))


def keyword_pattern(keyword: str) -> str:
    """Case-insensitive whole-word regex: 'mage' matches 'Mage AI' but not 'image'."""
    return r"\b" + re.escape(keyword.lower()) + r"\b"


def _parse_tools(raw: list | dict | None) -> tuple[list[str], dict, dict, dict]:
    """`tools` is a flat list, {category: [pkg, ...]}, or
    {category: {pkg: {keyword: .., repo: ..} | null}}."""
    tools: list[str] = []
    categories: dict[str, str] = {}
    keywords: dict[str, str] = {}
    repos: dict[str, str] = {}
    if isinstance(raw, list):
        return list(raw), categories, keywords, repos
    for cat, entries in (raw or {}).items():
        items = entries.items() if isinstance(entries, dict) else ((t, None) for t in entries or [])
        for tool, attrs in items:
            tools.append(tool)
            categories[tool] = cat
            attrs = attrs or {}
            if attrs.get("keyword"):
                keywords[tool] = str(attrs["keyword"])
            if attrs.get("repo"):
                repos[tool] = str(attrs["repo"])
    return tools, categories, keywords, repos


def _parse_buzz_only(raw: dict | None) -> dict[str, tuple[str, str]]:
    return {
        name: (cat, str(keyword))
        for cat, entries in (raw or {}).items()
        for name, keyword in (entries or {}).items()
    }


def load_stack(path: str = STACK_FILE) -> Stack:
    data: dict = {}
    p = Path(path)
    if p.exists():
        data = yaml.safe_load(p.read_text()) or {}
    sources = data.get("sources") or {}
    rss = sources.get("rss") or {}
    bsky = sources.get("bluesky") or {}
    github = sources.get("github") or {}
    momentum = data.get("momentum") or {}
    tools, categories, keywords, repos = _parse_tools(momentum.get("tools"))
    return Stack(
        engine=data.get("engine") or "datafusion",
        db_path=data.get("db_path") or "de_ecosystem.duckdb",
        rss_feeds=[*(rss.get("vendor") or []), *(rss.get("community") or [])],
        bsky_feeds=list(bsky.get("feeds") or []),
        bsky_max_pages=int(os.getenv("DE_BSKY_MAX_PAGES") or bsky.get("max_pages") or 40),
        github_slice=github.get("slice") or "data/raw/gharchive/*.json.gz",
        github_extra_repos=list(github.get("extra_repos") or []),
        window_days=int(os.getenv("DE_WINDOW_DAYS") or momentum.get("window_days") or 90),
        tools=tools,
        tool_categories=categories,
        tool_keywords=keywords,
        tool_repos=repos,
        buzz_only=_parse_buzz_only(data.get("buzz_only")),
    )


stack = load_stack()
