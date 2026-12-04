"""Render reviewable Snowflake SQL from the same version-one definitions as PostgreSQL."""

import argparse
from pathlib import Path

from benefits_intelligence.warehouse.schema import CATALOG, META, ordered_datasets

SF_TYPES = {
    "text": "VARCHAR",
    "integer": "NUMBER(10,0)",
    "bigint": "NUMBER(19,0)",
    "date": "DATE",
    "timestamptz": "TIMESTAMP_NTZ",
    "boolean": "BOOLEAN",
    "uuid": "VARCHAR",
    "jsonb": "VARIANT",
}
SOURCE_TYPES = {
    "VARCHAR": "VARCHAR",
    "INTEGER": "NUMBER(10,0)",
    "BIGINT": "NUMBER(19,0)",
    "DATE": "DATE",
    "TIMESTAMP": "TIMESTAMP_NTZ",
    "BOOLEAN": "BOOLEAN",
}


def ddl(name):
    contract = CATALOG[name]
    defs = [
        f"{field.upper()} {SOURCE_TYPES[spec['type']]}{'' if spec['nullable'] else ' NOT NULL'}"
        for field, spec in contract["fields"].items()
    ]
    defs.extend(f"{field.upper()} {SF_TYPES[dtype]} NOT NULL" for field, dtype in META.items())
    keys = ", ".join(key.upper() for key in contract["candidate_key"])
    defs.extend(
        ["_LOADED_AT TIMESTAMP_LTZ NOT NULL DEFAULT CURRENT_TIMESTAMP()", f"PRIMARY KEY ({keys})"]
    )
    for field, spec in contract["fields"].items():
        if reference := spec.get("references"):
            parent, key = reference.split(".")
            if CATALOG[parent]["candidate_key"] == [key]:
                defs.append(
                    f"FOREIGN KEY ({field.upper()}) REFERENCES WAREHOUSE.{parent.upper()}({key.upper()})"
                )
    return (
        f"CREATE TABLE IF NOT EXISTS WAREHOUSE.{name.upper()} (\n    "
        + ",\n    ".join(defs)
        + "\n);"
    )


def merge(name):
    contract = CATALOG[name]
    target = f"WAREHOUSE.{name.upper()}"
    typed = [
        f'c.ROW_DATA:"{field}"::{SOURCE_TYPES[spec["type"]]} AS {field.upper()}'
        for field, spec in contract["fields"].items()
    ]
    typed.extend(
        f'c.ROW_DATA:"{field}"::{SF_TYPES[dtype]} AS {field.upper()}'
        for field, dtype in META.items()
        if field not in {"_checkpoint", "_extensions"}
    )
    base_fields = ", ".join(
        f"'{field}'" for field in [*contract["fields"], *META, "_raw", "_rules"]
    )
    typed.append(f"OBJECT_DELETE(c.ROW_DATA::OBJECT, {base_fields}) AS _EXTENSIONS")
    keys = [key.upper() for key in contract["candidate_key"]]
    fields = [field.upper() for field in [*contract["fields"], *META]]
    declared = ", ".join(fields)
    values = ", ".join("s." + field for field in fields)
    match = " AND ".join(f"t.{key}=s.{key}" for key in keys)
    partition = ", ".join(keys)
    dependencies = []
    for field, spec in contract["fields"].items():
        if ref := spec.get("references"):
            parent, key = ref.split(".")
            dependencies.append(
                f"(s.{field.upper()} IS NOT NULL AND NOT EXISTS (SELECT 1 FROM WAREHOUSE.{parent.upper()} p "
                f"WHERE p.{key.upper()}=s.{field.upper()}))"
            )
    missing = " OR ".join(dependencies) or "FALSE"
    select = ",\n           ".join(typed)
    return f"""-- Generated example for {name}. See the Snowflake deployment guide for preconditions.
-- Set TARGET_CHECKPOINT before execution. Run each statement only with verified object authorization.
SET ATTEMPT_ID = UUID_STRING();
-- Enable this only on a dependency-resolution pass.
SET RESOLVE_DEFERRED = FALSE;

CREATE OR REPLACE TEMP TABLE LAND.TYPED_BATCH AS
WITH s AS (
    SELECT {select},
           a.CHECKPOINT AS _CHECKPOINT, a.DISPOSITION, c.OBJECT_NAME, c.OBJECT_ROW_NUMBER
    FROM LAND.COPIED_ROWS c
    JOIN AUDIT.AUTHORIZED_OBJECTS a USING (OBJECT_NAME)
    WHERE a.CHECKPOINT = $TARGET_CHECKPOINT
      AND a.DATASET='{name}' AND a.DISPOSITION IN ('accepted','deferred')
      AND c.ROW_DATA:"_dataset"::VARCHAR=a.DATASET
), ranked AS (
    SELECT s.*, t._PAYLOAD_HASH AS PREVIOUS_HASH,
           ROW_NUMBER() OVER (PARTITION BY {", ".join("s." + key for key in keys)}
                              ORDER BY s.OBJECT_NAME,s.OBJECT_ROW_NUMBER) AS DUP_RANK,
           MIN(s._PAYLOAD_HASH) OVER (PARTITION BY {", ".join("s." + key for key in keys)}) AS MIN_HASH,
           MAX(s._PAYLOAD_HASH) OVER (PARTITION BY {", ".join("s." + key for key in keys)}) AS MAX_HASH,
           ({missing}) AS MISSING_PARENT
    FROM s LEFT JOIN {target} t ON {match}
)
SELECT ranked.*,
       CASE WHEN MIN_HASH<>MAX_HASH OR (PREVIOUS_HASH IS NOT NULL AND PREVIOUS_HASH<>_PAYLOAD_HASH)
                THEN 'conflict'
            WHEN PREVIOUS_HASH IS NOT NULL OR DUP_RANK>1 THEN 'existing'
            WHEN MISSING_PARENT OR (DISPOSITION='deferred' AND NOT $RESOLVE_DEFERRED) THEN 'deferred' ELSE 'insert' END AS OUTCOME
FROM ranked;

-- Compare these counts to authorized object counts. Stop if any rows were omitted.
SELECT OBJECT_NAME, COUNT(*) AS TYPED_ROWS FROM LAND.TYPED_BATCH GROUP BY OBJECT_NAME;

INSERT INTO AUDIT.LOAD_ATTEMPTS(ATTEMPT_ID,CHECKPOINT,DATASET,STATUS,STARTED_AT)
VALUES ($ATTEMPT_ID,$TARGET_CHECKPOINT,'{name}','running',CURRENT_TIMESTAMP());

BEGIN TRANSACTION;
INSERT INTO AUDIT.CONFLICTS (
    ATTEMPT_ID,CHECKPOINT,DATASET,SOURCE_RECORD_ID,SOURCE_PAYLOAD_HASH,OBJECT_NAME,OBJECT_ROW_NUMBER
)
SELECT $ATTEMPT_ID,_CHECKPOINT,'{name}',_RECORD_ID,_PAYLOAD_HASH,OBJECT_NAME,OBJECT_ROW_NUMBER
FROM LAND.TYPED_BATCH WHERE OUTCOME='conflict';

MERGE INTO AUDIT.DEPENDENCIES t USING (
    SELECT b.*, IFF(b.OUTCOME IN ('insert','existing'),'resolved',b.OUTCOME) AS NEXT_STATE
    FROM LAND.TYPED_BATCH b
    WHERE b.DUP_RANK=1 AND (b.DISPOSITION='deferred' OR b.OUTCOME IN ('deferred','conflict')
      OR EXISTS (SELECT 1 FROM AUDIT.DEPENDENCIES old
                 WHERE old.DATASET='{name}' AND old.SOURCE_RECORD_ID=b._RECORD_ID
                       AND old.CHECKPOINT=b._CHECKPOINT))
) s ON t.DATASET='{name}' AND t.SOURCE_RECORD_ID=s._RECORD_ID AND t.CHECKPOINT=s._CHECKPOINT
WHEN MATCHED THEN UPDATE SET t.STATE=s.NEXT_STATE,t.RECHECKED_AT=CURRENT_TIMESTAMP()
WHEN NOT MATCHED THEN INSERT (DATASET,SOURCE_RECORD_ID,CHECKPOINT,ORIGINAL_DISPOSITION,STATE,OBJECT_NAME,OBJECT_ROW_NUMBER)
VALUES ('{name}',s._RECORD_ID,s._CHECKPOINT,s.DISPOSITION,s.NEXT_STATE,s.OBJECT_NAME,s.OBJECT_ROW_NUMBER);

MERGE INTO {target} t USING (
    SELECT * FROM LAND.TYPED_BATCH WHERE OUTCOME='insert'
) s ON {match}
WHEN NOT MATCHED THEN INSERT ({declared}) VALUES ({values});

UPDATE AUDIT.LOAD_ATTEMPTS
SET STATUS='loaded', FINISHED_AT=CURRENT_TIMESTAMP(),
    INPUT_ROWS=(SELECT COUNT(*) FROM LAND.TYPED_BATCH),
    INSERTED_ROWS=(SELECT COUNT_IF(OUTCOME='insert') FROM LAND.TYPED_BATCH),
    EXISTING_ROWS=(SELECT COUNT_IF(OUTCOME='existing') FROM LAND.TYPED_BATCH),
    DEFERRED_ROWS=(SELECT COUNT_IF(OUTCOME='deferred') FROM LAND.TYPED_BATCH),
    CONFLICT_ROWS=(SELECT COUNT_IF(OUTCOME='conflict') FROM LAND.TYPED_BATCH)
WHERE ATTEMPT_ID=$ATTEMPT_ID;
COMMIT;

-- A controller must ROLLBACK on failure and append error evidence to LOAD_ATTEMPTS.
-- Re-run with the same authorized objects after new parent rows have arrived.
-- Explicit key verification matters for standard tables with informational constraints.
SELECT {partition}, COUNT(*) AS DUPLICATES FROM {target}
GROUP BY {partition} HAVING COUNT(*)>1;
"""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", choices=sorted(CATALOG))
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    root = Path(__file__).parent
    schema = "-- Generated by render.py. Apply after 00_bootstrap.sql.\n\n"
    schema += "\n\n".join(map(ddl, ordered_datasets())) + "\n"
    if args.dataset:
        print(merge(args.dataset), end="")
    elif args.check:
        if (root / "01_schema.sql").read_text() != schema or (
            root / "03_elections_merge.sql"
        ).read_text() != merge("elections"):
            raise SystemExit("Generated Snowflake SQL differs from the contracts")
    else:
        (root / "01_schema.sql").write_text(schema)
        (root / "03_elections_merge.sql").write_text(merge("elections"))


if __name__ == "__main__":
    main()
