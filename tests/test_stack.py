from de_ecosystem.stack import load_stack


def test_defaults_when_no_file(tmp_path):
    s = load_stack(str(tmp_path / "nope.yaml"))
    assert s.engine == "datafusion"
    assert s.window_days == 90
    assert s.tools == []


def test_yaml_overrides_defaults(tmp_path):
    f = tmp_path / "stack.yaml"
    f.write_text("engine: duckdb\nmomentum:\n  window_days: 30\n  tools: [duckdb, polars]\n")
    s = load_stack(str(f))
    assert s.engine == "duckdb"
    assert s.window_days == 30
    assert s.tools == ["duckdb", "polars"]


def test_env_overrides_yaml(tmp_path, monkeypatch):
    f = tmp_path / "stack.yaml"
    f.write_text("momentum:\n  window_days: 30\n")
    monkeypatch.setenv("DE_WINDOW_DAYS", "60")
    s = load_stack(str(f))
    assert s.window_days == 60


def test_grouped_tools_and_buzz_only(tmp_path):
    f = tmp_path / "stack.yaml"
    f.write_text(
        "momentum:\n  tools:\n    orchestration: [dagster, kestra]\n    sql_engines: [duckdb]\n"
        "buzz_only:\n  bi: {evidence: evidence.dev}\n"
    )
    s = load_stack(str(f))
    assert s.tools == ["dagster", "kestra", "duckdb"]
    assert s.category("kestra") == "orchestration"
    assert s.category("unknown") == "other"
    assert s.buzz_only == {"evidence": ("bi", "evidence.dev")}


def test_tool_attrs_keyword_and_repo(tmp_path):
    f = tmp_path / "stack.yaml"
    f.write_text(
        "momentum:\n  tools:\n    transformation:\n"
        "      dbt-core: {keyword: dbt, repo: dbt-labs/dbt-core}\n      xorq:\n"
        "sources:\n  github:\n    extra_repos: [rilldata/rill]\n"
    )
    s = load_stack(str(f))
    assert s.tools == ["dbt-core", "xorq"]
    assert s.keyword("dbt-core") == "dbt" and s.keyword("xorq") == "xorq"
    assert s.tool_repos == {"dbt-core": "dbt-labs/dbt-core"}
    assert s.github_repos == ["dbt-labs/dbt-core", "rilldata/rill"]


def test_project_stack_yaml():
    """The real stack.yaml: everything that used to live in config.py."""
    s = load_stack("stack.yaml")
    assert len(s.rss_feeds) > 30
    assert len(s.tools) >= 15
    assert "pydantic" in s.tools                    # the "raw downloads lie" example
    assert "xorq-labs/xorq" in s.github_repos
    assert s.bsky_feeds and all(u.startswith("at://") for u in s.bsky_feeds)
    assert s.tool_repos["pydantic"] == "pydantic/pydantic"
    assert s.tool_repos["soda-core"] == "sodadata/soda-core"
    assert s.tool_repos["sqlglot"] == "tobymao/sqlglot"
    assert all("/" in r for r in s.github_repos)
    assert set(s.tool_repos) <= set(s.tools)
