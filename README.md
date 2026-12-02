# DE Ecosystem Digest

A minimal [xorq](https://github.com/xorq-labs/xorq) project that builds a **Data
Engineering ecosystem momentum digest** from five public signals — and uses it to
demonstrate the *grammar of data* (noun → verb → template → modifier → manifest →
execute) from [Part 1](https://xorq.dev/blog/grammar-for-data-engineering/).

## What it does

Which data engineering tools are actually gaining momentum — not which have the
biggest install base? Star counts and total downloads reward incumbents and
transitive dependencies; they don't tell you what the community is *moving toward*
right now. This project pulls five public signals about the DE ecosystem and lets
you rank tools by **change** (growth, velocity, buzz) instead of absolute size —
so a fast-rising newcomer can outrank a large-but-flat incumbent.

## The data

All five sources are ingested into a local DuckDB file (`make ingest`) — RSS and
Bluesky with [dlt](https://dlthub.com), the rest with small incremental loaders. Each is a different angle on the same question — what's the DE
ecosystem paying attention to?

| Source | What we pull | What you can analyze |
|--------|--------------|----------------------|
| **[Data Engineering RSS feeds](https://www.ssp.sh/brain/rss-feeds-for-data-engineering)** | Posts from ~64 vendor + community DE blogs | What people are *writing about* — tool mentions, publishing rate per source |
| **Bluesky posts** | Posts from a DE feed + a DE people list | Social buzz — tool keyword mentions (whole words), trending hashtags |
| **PyPI downloads** | Daily download counts per package ([pypistats](https://pypistats.org), without mirrors) | Adoption *trend* — 90-day growth %, acceleration, not just raw volume |
| **npm downloads** | Daily download counts ([api.npmjs.org](https://github.com/npm/registry/blob/main/docs/download-counts.md)) for tools that ship on npm, not PyPI — Evidence, Lightdash, Observable Framework, Mosaic, Cube, Malloy, n8n, Windmill | Same trend view for the JS side of the ecosystem — kept **separate** from PyPI (see [Reading the numbers](#reading-the-numbers)) |
| **GitHub Archive events** | Push / PR / star events from the GH event firehose | Developer *activity* — star velocity, PR merge rate |

Once ingested, the tables are yours to query directly, or via the curated
expressions in `src/de_ecosystem/catalog/` (articles, pypi, github, social,
composite) that the digest is built from.

## The digest, first

```bash
make install
make            # = make full-pipeline: ingest → digest → catalog → … → opens the Rill dashboard
```

Or step by step:

```bash
make ingest     # → de_ecosystem.duckdb (RSS, Bluesky, PyPI, npm, GitHub)
make digest     # the momentum leaderboard (+ why raw downloads mislead)
make dashboard  # export to Parquet + start the Rill dashboard (http://localhost:9009)
```

Every load is incremental and **history is kept**: pypistats only serves the last
180 days, so the DB is the only place older PyPI data lives. `make clean` backs the
DB up to `archive/` and resets the dlt state, but no longer deletes data.

Raw PyPI downloads put **pydantic** on top — because half of PyData depends on it,
not because it has momentum. The digest instead ranks by a composite of
change/acceleration (PyPI trend, GitHub star velocity, Bluesky buzz, blog mentions).

## Declarative stack

The whole pipeline is described in one readable file, [`stack.yaml`](stack.yaml) —
engine, RSS feeds, Bluesky feeds, GitHub repos, and every tracked tool. Swap
`engine: duckdb` there and the digest re-binds; adjust `momentum.window_days` and
the leaderboard follows. To track a new tool, add one line under its category:

```yaml
momentum:
  tools:
    orchestration:
      apache-airflow: {keyword: airflow, repo: apache/airflow}   # PyPI package
      kestra:                                                    # keyword = name
      n8n: {npm: n8n, pypi: false}                               # npm only
buzz_only:                                                       # no package at all
  bi: {rill: rill, metabase: metabase}
```

- the key is the **PyPI package** (`pypi: false` for npm-only tools)
- `keyword`: whole word(s) matched in Bluesky posts + article titles for buzz
  (default: the name; avoid everyday words, e.g. `cube.dev`, not `cube`)
- `repo`: GitHub repo for the health score + ML features
- `npm`: npm package for npm downloads
- the **category** becomes a filter and its own dashboard in Rill
- tools removed from `stack.yaml` keep their history in the DB but leave the dashboards

Precedence is **environment variable > `stack.yaml` > built-in default**, so the
YAML is the source of truth while env vars (`DE_ENGINE`, `DE_WINDOW_DAYS`,
`DE_BSKY_MAX_PAGES`, …) still override for one-off runs.

## Dashboard (Rill)

`make dashboard` exports the DuckDB tables to Parquet (`rill/data/`, so Rill never
holds the DuckDB lock during `make ingest`) and starts [Rill](https://www.rilldata.com)
on the `rill/` project:

- **Overview**: last 6 months of PyPI downloads per package, tool buzz, articles, posts, GitHub
- **All Years**: full PyPI + npm history, weekly
- **One dashboard per category** (orchestration, BI, semantic layer, table formats, …),
  generated from `stack.yaml` by `scripts/rill_export.py`
- **Explore** dashboards per source for slice-and-dice

Filters are per session: open a filter pill (e.g. *Package*), pick `pydantic`, and
switch it to **Exclude**; the saved defaults stay untouched.

## Reading the numbers

The raw numbers match the registries exactly (checked per day against pypistats and
the npm API). How to read them:

- **PyPI changed its counting on 2026-08-24**: metadata-only requests stopped
  counting ([PyPI blog](https://blog.pypi.org/posts/2026-08-31-download-counts/)), so
  every PyPI line steps down there. It's a counting change, not a real drop, and its
  size differs per package, so growth % across that date is distorted.
- **PyPI vs npm aren't comparable 1:1.** Different registries, users and counting:
  npm counts every tarball fetch (CI, every fresh `npm install`), while PyPI here
  excludes mirrors. Compare **trends within a registry**, not absolute numbers across them.
- **SDK packages are proxies.** For tools that aren't Python/JS libraries (Kestra,
  Temporal, Paimon, Cube, …) the package is the SDK or client, which measures
  people building *on* the tool, not usage of the tool itself.
- **Charts end on the last complete week** (Mon–Sun), so a partial week doesn't
  plot as a fake drop.

## The grammar, as Makefile targets

```bash
make noun          # sources as lazy pointers — no computation
make verb          # transforms compose an unexecuted expression
make template      # bind the sentence to any repo
make modifier      # same expression, different engine binding
make manifest      # compile to a diffable expr.yaml — model once
make run-sentence  # execute end-to-end → the digest
```

`star_velocity_30d` in `src/de_ecosystem/catalog/github.py` labels every part of
speech inline.

## Make targets → xorq, by grammar part

| make target      | xorq / Python call                         | grammar part            |
|------------------|--------------------------------------------|-------------------------|
| `make noun`      | `con.table(...)`                           | noun (source)           |
| `make verb`      | `.filter/.mutate/.agg` (deferred expr)     | verbs (transform)       |
| `make template`  | `star_velocity_30d(con, repo)`             | template (bind by arg)  |
| `make modifier`  | `settings.backend(engine)`                 | modifier (engine/fit)   |
| `make lineage`   | `expr.op()` / `ibis.to_sql` / `expr.ls`    | lineage (what xorq sees)|
| `make manifest`  | `xorq build expr.py -e star_velocity`      | model once → expr.yaml  |
| `make run-sentence` | `digest.main()` → `.execute()`          | execute the sentence    |
| `make engines`   | `settings.backend(x)` + `expr.execute()`   | represent everywhere    |

## Execute anywhere

```bash
make engines   # same star_velocity on DuckDB, DataFusion, and Snowflake
```

Snowflake reads `SNOWFLAKE_*` from `.env`; it skips with a clear message if
unreachable.

## The catalog: versioned, executable entries

`make catalog` registers a curated set of expressions as **versioned entries** in a local,
git-backed catalog at `./catalog` — the real [`xorq catalog`](https://docs.xorq.dev/api_reference/cli/index.html#catalog),
not just naming. Each entry is content-addressed; xorq bundles the source read at build time, so
entries are **reproducible without re-running ingest**. Editing an expression changes its hash →
a new versioned entry (the old one stays retrievable).

```bash
make preview                          # execute every named expression (dev overview)
make catalog                          # (re)build the live git-backed store → ./catalog
make catalog-list                     # entries (kind) + aliases
make catalog-run ALIAS=dbt-momentum   # execute an entry — reproducible, no ingest
cd catalog && git log --oneline       # one commit per entry = version history
```

The `catalog/` directory committed in this repo is a **static snapshot** so you can browse the
entries (`catalog.yaml` + `metadata/*.yaml`) without running anything. The `.zip` build
artifacts and the inner `.git` are gitignored, so run `make catalog` to get an executable store
(`make catalog-run`, `cd catalog && git log` for the per-entry version history). Each rebuild
produces new entry hashes, so commit the refreshed YAML only when you want a new snapshot:
`make catalog && git add -A catalog`.

Curated aliases: `dbt-star-velocity`, `dbt-download-trend`, `dbt-momentum`, `duckdb-buzz`,
`dbt-mentions`, `dbt-health`, `rising-tools` (see `CATALOG_ENTRIES` in `expr.py`). Each binds
one metric to a demo tool — `dbt-core`, `duckdb` — that the digest *measures*; these are
analysed tools, **not** project dependencies.

## Where the grammar stops (and how to extend it)

- **Ingestion is outside the grammar.** dlt handles extraction (imperative,
  stateful) into DuckDB — the boundary is deliberate. Swap in incremental loads or
  more sources without touching the catalog.
- **Metrics live in the catalog as plain xorq expressions** — and `make catalog`
  registers them as versioned, content-addressed entries (see above). To grow them
  into a full metrics layer, lift the composite definitions into the
  [boring-semantic-layer](https://github.com/boringdata/boring-semantic-layer)
  (dimensions/measures over the same xorq tables). Sketch:

  ```python
  # from boring_semantic_layer import SemanticModel, Measure, Dimension
  # downloads = Measure("sum", "downloads"); tool = Dimension("package")
  # ... query momentum by tool, this week — same tables, richer surface.
  ```

- **ML is not a separate dialect.** `fit` attaches a *modifier* (the fitted model),
  `predict` is a *verb* returning a Table expression — so inference is buildable
  with `xorq build` just like a metric. See `src/de_ecosystem/ml/models.py`.

## Project layout

```
digest.py            # headline momentum leaderboard
expr.py              # named expressions + curated CATALOG_ENTRIES (build/register target)
engines.py           # multi-engine runner
grammar.py           # noun/verb/template/modifier/run-sentence demos
src/de_ecosystem/
  settings.py        # engine switch + DuckDB→backend bridge
  stack.py           # loads stack.yaml (sources, tools, keywords, categories)
  ingest/            # rss + bluesky (dlt), pypi, npm, github (outside the grammar)
  catalog/           # xorq expressions: articles, pypi, github, social, composite
  ml/                # splits, features, models
scripts/summary.py            # ingest overview
scripts/catalog_register.py   # build + register curated entries (make catalog)
scripts/rill_export.py        # DuckDB → Parquet + per-category dashboards (make dashboard)
rill/                # Rill project: models, metrics views, canvas dashboards
stack.yaml           # the declarative stack: the one file to edit
catalog/             # the xorq catalog store — git-backed, regenerated by make catalog
data/raw/gharchive/  # small committed GH-repo slice
```

Run `make test` for the offline test suite.
