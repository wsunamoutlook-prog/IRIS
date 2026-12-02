"""Build an offline SQLite database of the frozen A200 / C313 science results."""
import argparse
import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import tarfile
import tempfile
from contextlib import closing
from pathlib import Path

REPO = "wsunamoutlook-prog/dm_discovery"
TAG = "sm200-backup-20261201"
ASSETS = {
    "oscar-research.tar.zst.part001": "aab0626c755b90f02781a02e347666fe0a19f8837c322539f391760ad5b2e7e6",
    "oscar-research.tar.zst.part002": "56c55559a1334e794d54fefbb1019fa76162c1127581d6d0745919bdea66b0c7",
    "sm200-results-C313-20261201.tar.gz": "fbea04c7a2d1bffb582d325fba47ce370de1f12cee35b1d0d01912649e740272",
}
SNAPSHOT_ID = "A200-C313-partial-C314-v1"
DEFAULT_DB = Path(__file__).resolve().parents[1] / "sm200-analysis" / "SM200-all.sqlite"
SCHEMA = """
CREATE TABLE metadata (name TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE rounds (
    arm TEXT NOT NULL, round_no INTEGER NOT NULL, record_json TEXT NOT NULL,
    PRIMARY KEY (arm, round_no)
);
CREATE TABLE points (
    arm TEXT NOT NULL, round_no INTEGER NOT NULL, point_id TEXT NOT NULL,
    round_closed INTEGER NOT NULL, status TEXT NOT NULL, family TEXT, branch TEXT,
    species TEXT, spin REAL, structure_id TEXT, mass_GeV REAL, delta_keV REAL,
    q REAL, reward REAL, selected_signal_count REAL, background_scenario TEXT,
    record_json TEXT NOT NULL, PRIMARY KEY (arm, round_no, point_id)
);
CREATE VIEW models AS
    SELECT arm, round_no, point_id,
        CASE round_closed WHEN 1 THEN json_extract(record_json,'$.result.card')
                          ELSE json_extract(record_json,'$.card') END AS card_json
    FROM points;
"""
ROUND_PATH = re.compile(r"[^/]+/run_([AC])/(rounds|points)/(\d{4})\.json")
DELTA_PATH = re.compile(r"(rounds|points)/(031[1-3])\.json")


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def get_assets(source, cache):
    paths = []
    for name, expected in ASSETS.items():
        folder = source or cache
        path = folder / name
        if source and not path.exists():
            path = source / "c313-update" / name
        if not source and not path.exists():
            cache.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=cache) as temp:
                subprocess.run(["gh", "release", "download", TAG, "--repo", REPO,
                                "--pattern", name, "--dir", temp], check=True)
                stage = Path(temp) / name
                if sha256(stage) != expected:
                    raise ValueError(f"Downloaded file failed SHA-256 verification: {name}")
                stage.replace(path)
        elif sha256(path) != expected:
            raise ValueError(f"Source file failed SHA-256 verification: {path}")
        paths.append(path)
    return paths


def encode(value):
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def add_points(db, arm, number, rows, closed):
    def values(row):
        if closed:
            if row["round"] != number:
                raise ValueError(f"Point belongs to a different round: {row['id']}")
            point_id, result = row["id"], row["result"]
        else:
            point_id, result = row["point_id"], row
        card = result["card"]
        return (arm, number, point_id, closed, row["status"], row.get("family"),
                row.get("branch"), card.get("species"), row.get("spin"), row.get("structure_id"),
                card["mass_GeV"], card["delta_keV"], row.get("q"), row.get("reward"),
                result.get("selected_signal_count"), result.get("background_scenario"), encode(row))

    db.executemany("INSERT INTO points VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                   (values(row) for row in rows))


def read_science(db, archive, delta=False):
    for member in archive:
        if delta and member.name == "partial/C314-scored.json":
            add_points(db, "C", 314, json.load(archive.extractfile(member)), False)
            continue
        match = (DELTA_PATH if delta else ROUND_PATH).fullmatch(member.name)
        if not match:
            continue
        arm, kind, label = ("C", *match.groups()) if delta else match.groups()
        number = int(label)
        data = json.load(archive.extractfile(member))
        if kind == "points":
            add_points(db, arm, number, data, True)
        else:
            if data["round"] != number:
                raise ValueError(f"Round mismatch: {member.name}")
            db.execute("INSERT INTO rounds VALUES (?,?,?)", (arm, number, encode(data)))


def build(db, paths):
    db.executescript(SCHEMA)
    with subprocess.Popen(["cat", *paths[:2]], stdout=subprocess.PIPE) as cat:
        with subprocess.Popen(["zstd", "-dcq"], stdin=cat.stdout, stdout=subprocess.PIPE) as unpack:
            cat.stdout.close()
            with closing(unpack.stdout) as stream:
                with tarfile.open(fileobj=stream, mode="r|", bufsize=1 << 20) as archive:
                    read_science(db, archive)
                while stream.read(1 << 20):
                    pass
            if unpack.wait() or cat.wait():
                raise ValueError("Could not decompress both research archive parts")
    with tarfile.open(paths[2], mode="r:gz") as archive:
        read_science(db, archive, delta=True)
    observed = db.execute("""
        SELECT arm, round_closed, count(*), count(q) FROM points
        GROUP BY arm, round_closed ORDER BY arm, round_closed
    """).fetchall()
    if observed != [("A", 1, 73200, 66709), ("C", 0, 300, 300), ("C", 1, 273000, 258004)]:
        raise ValueError(f"Unexpected point coverage: {observed}")
    rounds = db.execute("SELECT arm,count(*) FROM rounds GROUP BY arm ORDER BY arm").fetchall()
    if rounds != [("A", 200), ("C", 313)]:
        raise ValueError(f"Unexpected closed round coverage: {rounds}")
    db.executescript("""
        CREATE INDEX points_by_q ON points(q DESC, arm, round_no, point_id) WHERE q IS NOT NULL;
        CREATE INDEX points_by_reward ON points(reward DESC, arm, round_no, point_id) WHERE reward IS NOT NULL;
        CREATE INDEX points_by_structure ON points(structure_id, q DESC);
        CREATE INDEX points_by_mass ON points(mass_GeV);
    """)
    summary = Path(__file__).resolve().parents[1] / "docs/releases/SM200-C313-results.json"
    science = json.loads(summary.read_bytes())["scientific_identity"]
    db.executemany("INSERT INTO metadata VALUES (?,?)",
                   [("snapshot", SNAPSHOT_ID), ("scientific_identity", encode(science)),
                    ("source_sha256", encode(ASSETS))])
    db.commit()
    if db.execute("PRAGMA quick_check").fetchone() != ("ok",):
        raise ValueError("SQLite integrity check failed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archives", type=Path, help="use already downloaded release assets")
    parser.add_argument("--output", type=Path, default=DEFAULT_DB)
    args = parser.parse_args()
    out = args.output.expanduser().resolve()
    if out.exists():
        with closing(sqlite3.connect(out.as_uri() + "?mode=ro", uri=True)) as db:
            if db.execute("SELECT value FROM metadata WHERE name='snapshot'").fetchone() != (SNAPSHOT_ID,):
                raise ValueError(f"Output belongs to a different database: {out}")
        print(out)
        return
    if not shutil.which("zstd"):
        parser.error("zstd is needed to unpack the research archive")
    out.parent.mkdir(parents=True, exist_ok=True)
    paths = get_assets(args.archives, out.parent / "archives")
    with tempfile.TemporaryDirectory(dir=out.parent) as temp:
        stage = Path(temp) / "results.sqlite"
        with closing(sqlite3.connect(stage)) as db:
            build(db, paths)
        os.link(stage, out)
    print(out)


if __name__ == "__main__":
    main()
