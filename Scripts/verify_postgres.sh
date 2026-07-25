#!/usr/bin/env bash

set -euo pipefail

DB_NAME="${DB_NAME:-mydb}"
DB_USER="${DB_USER:-appuser}"
DB_SCHEMA="${DB_SCHEMA:-my_schema}"

export PGPASSWORD="${DB_PASSWORD:-password}"

run_sql() {
    psql \
        -h localhost \
        -U "$DB_USER" \
        -d "$DB_NAME" \
        -tA \
        -c "$1"
}

echo "Verifying installation..."

[[ "$(run_sql "SELECT current_database();")" == "$DB_NAME" ]]

[[ "$(run_sql "SELECT current_user;")" == "$DB_USER" ]]

[[ "$(run_sql "
SELECT EXISTS(
SELECT 1
FROM information_schema.schemata
WHERE schema_name='$DB_SCHEMA');
")" == "t" ]]

run_sql "
CREATE UNLOGGED TABLE IF NOT EXISTS ${DB_SCHEMA}.test_table(
    id integer,
    value text
);
"

run_sql "
INSERT INTO ${DB_SCHEMA}.test_table
VALUES (1,'hello');
"

COUNT=$(run_sql "
SELECT COUNT(*)
FROM ${DB_SCHEMA}.test_table;
")

[[ "$COUNT" == "1" ]]

run_sql "
DROP TABLE ${DB_SCHEMA}.test_table;
"

echo "✔ PostgreSQL verification passed."