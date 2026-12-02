-- @materialize: true
SELECT * FROM read_parquet('data/github_events.parquet')
