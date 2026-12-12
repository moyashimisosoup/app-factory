-- D1/SQLite evaluation schema. Only additive initial migration.
CREATE TABLE IF NOT EXISTS records (
 owner TEXT NOT NULL,
 id TEXT NOT NULL,
 revision INTEGER NOT NULL CHECK(revision > 0),
 deleted INTEGER NOT NULL CHECK(deleted IN (0,1)),
 value TEXT NOT NULL CHECK(length(CAST(value AS BLOB)) <= 65536),
 PRIMARY KEY(owner,id),
 CHECK(deleted = 0 OR value = '')
);
CREATE TABLE IF NOT EXISTS operation_receipts (
 owner TEXT NOT NULL,
 operation_id TEXT NOT NULL,
 record_id TEXT NOT NULL,
 input_hash TEXT NOT NULL CHECK(length(input_hash)=64),
 revision INTEGER NOT NULL CHECK(revision > 0),
 PRIMARY KEY(owner,operation_id)
);
