# PostgreSQL Local Setup

This document explains how to install PostgreSQL locally, create the required database objects, and verify that the installation is working correctly.

---

# Prerequisites

- PostgreSQL 14 or newer
- `psql` client
- Administrator access to your machine

Verify the installation:

```bash
psql --version
```

Example:

```
psql (PostgreSQL) 18.4
```

---

# Starting PostgreSQL

## Ubuntu

```bash
sudo systemctl start postgresql
sudo systemctl status postgresql
```

## macOS (Homebrew)

```bash
brew services start postgresql
```

## Windows

Start the PostgreSQL service from **Services** or use the PostgreSQL installer.

---

# Create an Application User

Connect as the PostgreSQL superuser.

Ubuntu:

```bash
sudo -u postgres psql
```

macOS / Windows:

```bash
psql -U postgres
```

Create the application user:

```sql
CREATE USER appuser WITH PASSWORD 'password';
```

---

# Create the Database

```sql
CREATE DATABASE mydb OWNER appuser;
```

---

# Connect to the Database

```sql
\c mydb
```

---

# Create the Application Schema

```sql
CREATE SCHEMA my_schema AUTHORIZATION appuser;
```

---

# Grant Schema Permissions

```sql
GRANT USAGE, CREATE ON SCHEMA my_schema TO appuser;
```

---

# Connect as the Application User

Exit:

```sql
\q
```

Reconnect:

```bash
psql -U appuser -d mydb
```

If password authentication is enabled:

```bash
PGPASSWORD=password psql -U appuser -d mydb
```

---

# Verify the Schema

```sql
\dn
```

Expected output:

```
my_schema
public
```

---

# Create a Test Table

```sql
CREATE UNLOGGED TABLE my_schema.testdb (
    ptr_ptr_func TEXT,
    aa INTEGER
);
```

---

# Verify the Table

```sql
\dt my_schema.*
```

---

# Insert Sample Data

```sql
INSERT INTO my_schema.testdb
VALUES
('hello',1),
('world',2);
```

---

# Query the Table

```sql
SELECT *
FROM my_schema.testdb;
```

---

# Drop the Table

```sql
DROP TABLE IF EXISTS my_schema.testdb CASCADE;
```

---

# Verification Script

Save the following as `verify_psql.sh`.

```bash
#!/usr/bin/env bash

set -euo pipefail

DB_NAME="${DB_NAME:-mydb}"
DB_USER="${DB_USER:-appuser}"
DB_SCHEMA="${DB_SCHEMA:-my_schema}"
DB_TABLE="${DB_TABLE:-testdb}"
PGHOST="${PGHOST:-localhost}"
PGPORT="${PGPORT:-5432}"

fail() {
    echo "[FAIL] $1"
    exit 1
}

pass() {
    echo "[PASS] $1"
}

run_psql() {
    psql \
        -h "$PGHOST" \
        -p "$PGPORT" \
        -U "$DB_USER" \
        -d "$DB_NAME" \
        -tA \
        -c "$1"
}

echo "Verifying PostgreSQL..."

run_psql "SELECT 1;" >/dev/null
pass "Connection successful"

[[ "$(run_psql "SELECT current_user;")" == "$DB_USER" ]] \
    || fail "Unexpected user"

pass "User verified"

[[ "$(run_psql "SELECT current_database();")" == "$DB_NAME" ]] \
    || fail "Unexpected database"

pass "Database verified"

[[ "$(run_psql "SELECT EXISTS (
SELECT 1
FROM information_schema.schemata
WHERE schema_name='$DB_SCHEMA'
);")" == "t" ]] \
    || fail "Schema missing"

pass "Schema exists"

run_psql "
CREATE UNLOGGED TABLE IF NOT EXISTS $DB_SCHEMA.$DB_TABLE (
    id integer
);
"

pass "Table created"

run_psql "
DROP TABLE $DB_SCHEMA.$DB_TABLE;
"

pass "Cleanup successful"

echo
echo "All checks passed."
```

---

# Running the Script

```bash
export PGPASSWORD=password

chmod +x verify_psql.sh

./verify_psql.sh
```

---

# Useful Commands

List databases

```sql
\l
```

Switch databases

```sql
\c mydb
```

List schemas

```sql
\dn
```

List tables

```sql
\dt
```

List all tables

```sql
\dt *.*
```

Describe a table

```sql
\d my_schema.testdb
```

Current user

```sql
SELECT current_user;
```

Current database

```sql
SELECT current_database();
```

Connection information

```sql
\conninfo
```

---

# Troubleshooting

## Peer Authentication Failed

Use TCP instead of the Unix socket:

```bash
psql -h localhost -U appuser -d mydb
```

## Permission Denied for Schema

```sql
GRANT USAGE, CREATE ON SCHEMA my_schema TO appuser;
```

## List All Tables

```sql
\dt *.*
```

## Check Search Path

```sql
SHOW search_path;
```