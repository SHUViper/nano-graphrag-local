"""Validate the published demo artifacts without installing model dependencies."""
import csv
import hashlib
import json
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"


def main():
    sample = (ROOT / "data/jinshu_30000.txt").read_bytes()
    with (RESULTS / "metrics.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    names = {row["run"] for row in rows}
    if len(names) != len(rows) or len(rows) != 9:
        raise ValueError("Expected nine distinct demo runs")
    for row in rows:
        name = row["run"]
        reports = RESULTS / "reports" / f"{name}.json"
        count = len(json.loads(reports.read_text(encoding="utf-8")))
        if count != int(row["reports"]):
            raise ValueError(f"{name}: report count mismatch")
        if name.startswith("jinshu_"):
            if hashlib.sha256(sample).hexdigest() != row["input_sha256"]:
                raise ValueError(f"{name}: input checksum mismatch")
            if len(sample.decode("utf-8")) != int(row["characters"]):
                raise ValueError(f"{name}: input length mismatch")
        if name.endswith("_networkx"):
            graph = ElementTree.parse(RESULTS / "graphs" / f"{name}.graphml")
            for tag in ("node", "edge"):
                if len(graph.findall(f".//{{*}}{tag}")) != int(row[tag + "s"]):
                    raise ValueError(f"{name}: {tag} count mismatch")
        print(f"OK  {name}  ({count} reports)")


if __name__ == "__main__":
    main()
