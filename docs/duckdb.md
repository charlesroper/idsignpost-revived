# Query the catalogue in the local DuckDB UI

Use the local DuckDB UI to query the catalogue Parquet file (`idsignpost.parquet`) in a UI notebook without WebAssembly memory limits or repository setup.

## Run the UI and load the catalogue

1. Install the DuckDB CLI:

   ```bash
   # macOS and Linux
   curl https://install.duckdb.org | sh

   # macOS via Homebrew
   brew install duckdb

   # Windows via winget
   winget install DuckDB.cli
   ```

   If you do not use a package manager, download DuckDB from the [official installation page](https://duckdb.org/install/) and follow its instructions for your platform.

2. Start the UI (opens `http://localhost:4213` in your browser):

   ```bash
   duckdb -ui
   ```

3. Create the `guides` view in a UI notebook:

   ```sql
   CREATE OR REPLACE VIEW guides AS
   SELECT *, COALESCE(alternative_link, web_link) AS best_link
   FROM read_parquet('https://raw.githubusercontent.com/charlesroper/idsignpost-revived/main/idsignpost.parquet');
   ```

   If you cloned the repository, replace the URL with `'idsignpost.parquet'`.

4. Query lost Catalog Entries from `guides`:

   ```sql
   SELECT title, authors, web_link, web_link_status
   FROM guides
   WHERE web_link_state = 'broken'
     AND alternative_link IS NULL
     AND wayback_link IS NULL
   ORDER BY title;
   ```
