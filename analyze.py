"""Reproduce the study or render an offline dashboard from saved data."""
import argparse
import csv
import json
import sqlite3
import sys
from pathlib import Path
from collect import ROOT, prepare, snapshot
from metrics import LABELS, LIMITS

OUT = ROOT / "results"


def export(data, folder):
    folder.mkdir(parents=True, exist_ok=True)
    tables = {key: [] for key in ("versions", "files", "functions", "issues", "months", "authors")}
    for project, group in data.items():
        for item in group["versions"]:
            summary = item["summary"]
            tables["versions"].append(dict(project=project, **summary))
            keys = dict(project=project, tag=summary["tag"])
            for key in ("files", "functions", "issues"):
                tables[key].extend(dict(**keys, **row) for row in item[key])
            tables["months"].extend(dict(**keys, month=m, commits=n) for m, n in item["months"].items())
            tables["authors"].extend(dict(**keys, author=a, commits=n) for a, n in item["top"])
    db = sqlite3.connect(folder / "study.sqlite")
    try:
        with db:
            db.execute("BEGIN")
            for table, rows in tables.items():
                db.execute(f'DROP TABLE IF EXISTS "{table}"')
                if not rows:
                    (folder / f"{table}.csv").write_text("", encoding="utf8")
                    continue
                names = list(rows[0])
                columns = []
                for key in names:
                    kind = "TEXT" if key in {"project","tag","sha","date","path","name","rule","month","author"} else (
                        "REAL" if key in {"length","cc","density","rho"} else "INTEGER")
                    columns.append(f'"{key}" {kind}')
                db.execute(f'CREATE TABLE "{table}" ({", ".join(columns)})')
                sql = f'INSERT INTO "{table}" VALUES ({",".join("?" for _ in names)})'
                db.executemany(sql, ([r[k] for k in names] for r in rows))
                with (folder / f"{table}.csv").open("w", encoding="utf-8-sig", newline="") as stream:
                    writer = csv.writer(stream)
                    writer.writerow(names)
                    for row in rows:
                        writer.writerow(["'" + value if isinstance(value, str) and
                                         value.lstrip().startswith(("=", "+", "-", "@")) else value
                                         for value in (row[k] for k in names)])
    finally:
        db.close()
    (folder/"data.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf8")


def render(data, folder):
    slim = {k: dict(repo=g["repo"], versions=[{a:b for a,b in v.items() if a!="functions"}
            for v in g["versions"]]) for k,g in data.items()}
    payload = json.dumps(dict(data=slim, limits=LIMITS, labels=LABELS), ensure_ascii=False)
    template = (ROOT/"dashboard.html").read_text(encoding="utf8")
    (folder/"index.html").write_text(template.replace("/*RESULTS*/", payload.replace("<", r"\u003c")),
                                     encoding="utf8")


def main():
    parser = argparse.ArgumentParser(description="Git 与 Python AST 演化分析")
    parser.add_argument("--config", type=Path, default=ROOT/"projects.json")
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--render", action="store_true", help="仅刷新离线页面")
    parser.add_argument("--collect-only", action="store_true", help="仅采集数据")
    args = parser.parse_args()
    if args.render:
        data = json.loads((args.out/"data.json").read_text(encoding="utf8"))
    else:
        projects = json.loads(args.config.read_text(encoding="utf-8-sig"))
        data = {}
        for name, p in projects.items():
            repo = prepare(p)
            versions = []
            for tag in p["tags"]:
                print(name, tag, flush=True)
                versions.append(snapshot(repo, p, tag))
            if not versions or len(p["tags"]) != len(set(p["tags"])):
                raise ValueError("标签列表应非空且不重复")
            data[name] = dict(repo=p["repo"], versions=sorted(versions,key=lambda x:x["summary"]["date"]))
        if not data:
            raise ValueError("请配置项目")
        export(data, args.out)
    if not args.collect_only:
        render(data, args.out)
    print(args.out.resolve())


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf8")
    main()

