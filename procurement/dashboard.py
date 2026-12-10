"""Export verified notice metadata to a self-contained, local HTML dashboard."""
import argparse
import hashlib
import json
import sqlite3
from pathlib import Path

TEMPLATE = Path(__file__).with_name("web") / "dashboard.html"


def export(db_path, output, process_id=None):
    if not db_path.is_file():
        raise FileNotFoundError("Build the notice index with python procurement/index.py first")
    with sqlite3.connect(db_path.resolve().as_uri() + "?mode=ro", uri=True) as db:
        query = "SELECT payload FROM release"
        parameters = ()
        if process_id is not None:
            query += " WHERE ocid = ?"
            parameters = (process_id,)
        raw = db.execute(query + " ORDER BY published, id, ocid", parameters)
        notices = [json.loads(row[0]) for row in raw]
    payload = json.dumps(notices, separators=(",", ":"), ensure_ascii=True).replace("<", "\\u003c")
    source = {"sha256": hashlib.sha256(payload.encode("utf-8")).hexdigest(), "release_count": len(notices), "definition": "SHA-256 of embedded compact ASCII-escaped notice JSON"}
    html = TEMPLATE.read_text().replace("/*__NOTICE_DATA__*/", payload).replace("/*__SOURCE_INFO__*/", json.dumps(source))
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(html)
    print(f"{len(notices)} notices → {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=Path("results/notices.sqlite3"))
    parser.add_argument("--output", type=Path, default=Path("results/dashboard.html"))
    parser.add_argument("--process-id", help="Export only the exact procurement process ID (OCID)")
    args = parser.parse_args()
    export(args.db, args.output, args.process_id)

