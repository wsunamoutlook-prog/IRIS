"""Export the repository point catalogue and its two reproducible top-ten lists."""
import argparse
import csv
import gzip
import io
import sqlite3
from contextlib import closing
from pathlib import Path

from build_sm200_results import DEFAULT_DB, SNAPSHOT_ID

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "docs/releases/sm200-c313"
COLUMNS = ("arm", "round_no", "point_id", "round_closed", "status", "family", "branch", "species",
           "spin", "structure_id", "mass_GeV", "delta_keV", "q", "reward", "selected_signal_count",
           "background_scenario")
COLS = ", ".join(COLUMNS)
ORDER = "q DESC, arm, round_no, point_id"
CARD = """CASE round_closed WHEN 1 THEN json_extract(record_json, '$.result.card')
                            ELSE json_extract(record_json, '$.card') END"""
TOP = f"SELECT {COLS} FROM points WHERE q IS NOT NULL ORDER BY {ORDER} LIMIT 10"
STRUCTURES = f"""
    WITH ranked AS (
        SELECT {COLS}, row_number() OVER (PARTITION BY structure_id ORDER BY {ORDER}) AS position
        FROM points WHERE q IS NOT NULL AND structure_id IS NOT NULL
    )
    SELECT {COLS} FROM ranked WHERE position=1 ORDER BY {ORDER} LIMIT 10
"""


def ranking(db, query):
    lines = ["| 排名 | 路线和参数点 | 模型结构 ID（前 12 位） | 粒子 | 质量 (GeV) | 劈裂 (keV) | q | 同点 reward |",
             "|---:|---|---|---|---:|---:|---:|---:|"]
    for n, row in enumerate(db.execute(query), 1):
        sid = (row['structure_id'] or '—')[:12]
        lines.append(f"| {n} | {row['arm']} · {row['point_id']} | {sid} | {row['species']} | "
                     f"{row['mass_GeV']:.7g} | {row['delta_keV']:+.7g} | "
                     f"{row['q']:.9f} | {row['reward']:.9f} |")
    return "\n".join(lines)


def export(db, directory, slim_csv):
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "SM200-all-points.csv.gz"
    with path.open("wb") as dest, gzip.GzipFile(filename="", mode="wb", fileobj=dest,
                                                compresslevel=6, mtime=0) as gz:
        with io.TextIOWrapper(gz, encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow((*COLUMNS, "card_json"))
            writer.writerows(db.execute(f"SELECT {COLS}, {CARD} FROM points ORDER BY arm,round_no,point_id"))
    with slim_csv.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(COLUMNS)
        writer.writerows(db.execute(f"SELECT {COLS} FROM points ORDER BY {ORDER}"))
    report = ["# A200 / C313 全部暗物质参数点排行榜", "",
              "范围为 346,500 个点，其中 325,013 个有 q。C314 的 300 个已评分点计入排行榜，"
              "在全量表中标为 `round_closed=0`。分数采用已归档的近似重分析结果。", "",
              "## 按 q 排名前十的参数点", "",
              "重复采样的点保留各自的轮次与编号。完全同分时按路线、轮次和点编号排序。", "",
              ranking(db, TOP), "", "## 按模型结构分别取最高 q，再排前十", "",
              "以归档的完整 `structure_id` 分组，表中显示前 12 位。每组只取一个代表点。"
              "此榜限于记录了结构编号的点。不同结构有可能给出相近的探测器谱形。", "",
              ranking(db, STRUCTURES), "",
              "[全量点表与模型卡](SM200-all-points.csv.gz) · [数据说明及查询示例](README.md)", ""]
    (directory / "top10.md").write_text("\n".join(report), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    args = parser.parse_args()
    database = args.db.resolve()
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        if db.execute("SELECT value FROM metadata WHERE name='snapshot'").fetchone()[0] != SNAPSHOT_ID:
            raise ValueError("Unexpected science snapshot")
        export(db, HERE, database.with_name("SM200-points-ranked.csv"))


if __name__ == "__main__":
    main()
