"""Run an exercise SQL file against generated local data."""

import argparse
from pathlib import Path

import duckdb


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("queries", type=Path)
    args = parser.parse_args()
    with duckdb.connect() as con:
        paths = sorted((args.output / "reference").glob("*.parquet"))
        if not paths:
            parser.error("Generate the selected output directory first")
        for path in paths:
            escaped = str(path).replace("'", "''")
            con.execute(f"CREATE VIEW {path.stem} AS SELECT * FROM read_parquet('{escaped}')")
        for kind in ("expected", "observed"):
            path = str(args.output / "manifests" / f"{kind}.json").replace("'", "''")
            con.execute(f"CREATE VIEW {kind}_files AS SELECT * FROM read_json_auto('{path}')")
        path = str(args.output / "raw/carrier/delivery_date=*/carrier_lines-*.parquet").replace(
            "'", "''"
        )
        con.execute(
            f"CREATE VIEW raw_carrier_lines AS SELECT * FROM read_parquet('{path}', hive_partitioning=false)"
        )
        for i, query in enumerate(con.extract_statements(args.queries.read_text()), 1):
            print(f"Exercise {i}")
            con.sql(query.query).show(max_rows=12)


if __name__ == "__main__":
    main()
