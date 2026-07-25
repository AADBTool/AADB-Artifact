#!/usr/bin/env bash

set -euo pipefail

DB_NAME="${DB_NAME:-mydb}"
DB_USER="${DB_USER:-appuser}"
DB_PASSWORD="${DB_PASSWORD:-password}"
DB_SCHEMA="${DB_SCHEMA:-my_schema}"

echo "Setting up PostgreSQL..."

psql -U postgres <<EOF

DO
\$do\$
BEGIN
   IF NOT EXISTS (
      SELECT FROM pg_catalog.pg_roles
      WHERE rolname = '$DB_USER'
   ) THEN
      CREATE ROLE $DB_USER LOGIN PASSWORD '$DB_PASSWORD';
   END IF;
END
\$do\$;

SELECT 'CREATE DATABASE $DB_NAME OWNER $DB_USER'
WHERE NOT EXISTS (
    SELECT FROM pg_database
    WHERE datname = '$DB_NAME'
)\gexec

EOF

psql -U postgres -d "$DB_NAME" <<EOF

CREATE SCHEMA IF NOT EXISTS $DB_SCHEMA AUTHORIZATION $DB_USER;

GRANT USAGE, CREATE
ON SCHEMA $DB_SCHEMA
TO $DB_USER;

ALTER ROLE $DB_USER
SET search_path TO $DB_SCHEMA;

EOF

echo
echo "Setup completed."