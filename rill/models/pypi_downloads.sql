-- @materialize: true
SELECT * FROM read_parquet('data/pypi_downloads.parquet')
