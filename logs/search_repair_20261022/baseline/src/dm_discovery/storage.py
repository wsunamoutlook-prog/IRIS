import json
import sqlite3
import os
from pathlib import Path
from contextlib import contextmanager
import fcntl
from .schemas import digest


def read_jsonl(path):
    """Read a durable journal without guessing how to repair a partial write.

    A torn reservation may represent a charged physics call. Dropping it could
    restore spent budget, so a missing newline or malformed record fails closed.
    """
    path = Path(path)
    if not path.exists():
        return []
    def reject_nonfinite(value):
        raise ValueError("nonfinite JSON constant: " + value)
    try:
        contents = path.read_text()
        if contents and not contents.endswith("\n"):
            raise ValueError("unterminated final record")
        rows = []
        for line in contents.splitlines():
            row = json.loads(line, parse_constant=reject_nonfinite)
            if not isinstance(row, dict):
                raise ValueError("journal record must be an object")
            rows.append(row)
        return rows
    except (ValueError, UnicodeError) as exc:
        raise RuntimeError(f"Journal integrity failure in {path}: {exc}; preserve the file for explicit recovery") from exc


def write_json(path, obj, exclusive=False):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(obj, indent=2, sort_keys=True, allow_nan=False)+"\n"
    if exclusive:
        with path.open("x") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
    else:
        tmp = path.with_suffix(path.suffix+".tmp")
        with tmp.open("w") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        tmp.replace(path)


@contextmanager
def run_lock(run_dir):
    with (Path(run_dir)/".lock").open("a") as f:
        try:
            fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError("Another process owns this run")
        try:
            yield
        finally:
            fcntl.flock(f,fcntl.LOCK_UN)


class Store:
    def __init__(self, run_dir):
        self.root = Path(run_dir)
        self.db = sqlite3.connect(self.root/"attempts.sqlite")
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("CREATE TABLE IF NOT EXISTS attempts (id INTEGER PRIMARY KEY, payload TEXT NOT NULL)")
        self.db.commit()

    def records(self):
        return [json.loads(r[0]) for r in self.db.execute("SELECT payload FROM attempts ORDER BY id")]

    def commit(self, attempt):
        path = self.root/"attempts"/f'{attempt["attempt_id"]:04d}.json'
        # An artifact saved before a crash is the source of truth and must match.
        if path.exists():
            if json.loads(path.read_text()) != attempt:
                raise RuntimeError("Immutable artifact mismatch")
        else:
            write_json(path,attempt,exclusive=True)
        with self.db:
            self.db.execute("INSERT INTO attempts VALUES (?,?)",(attempt["attempt_id"],json.dumps(attempt,allow_nan=False)))

    def recover(self):
        # Check both representations before importing any orphan artifact.
        # A completed DB row must never silently outrank a missing/different JSON.
        known = {}
        artifacts = {}
        def identity(record, location):
            if not isinstance(record, dict) or type(record.get("attempt_id")) is not int or record["attempt_id"] < 1:
                raise RuntimeError(f"Invalid attempt identity in {location}")
            return record["attempt_id"]
        try:
            for db_id, payload in self.db.execute("SELECT id,payload FROM attempts ORDER BY id"):
                record = json.loads(payload)
                if identity(record, "SQLite") != db_id:
                    raise RuntimeError("SQLite row ID does not match attempt payload")
                known[db_id] = record
            for p in sorted((self.root/"attempts").glob("*.json")):
                record = json.loads(p.read_text())
                attempt_id = identity(record, p)
                if p.name != f"{attempt_id:04d}.json":
                    raise RuntimeError(f"Attempt filename does not match payload ID: {p}")
                artifacts[attempt_id] = record
        except (ValueError, UnicodeError) as exc:
            raise RuntimeError(f"Attempt artifact integrity failure: {exc}") from exc
        for attempt_id, record in known.items():
            if attempt_id not in artifacts:
                raise RuntimeError(f"Missing immutable attempt artifact for SQLite row {attempt_id}")
            if artifacts[attempt_id] != record:
                raise RuntimeError(f"Immutable attempt artifact mismatch for row {attempt_id}")
        with self.db:
            for attempt_id, record in artifacts.items():
                if attempt_id not in known:
                    self.db.execute("INSERT INTO attempts VALUES (?,?)", (attempt_id, json.dumps(record, allow_nan=False)))

    def close(self):
        self.db.close()


def cache_key(model, params, backend, dataset_hash, response, config_hash, source_hash):
    return digest(dict(model=model,params=params,backend=backend,data=dataset_hash,
                       response=response,config=config_hash,source=source_hash))
