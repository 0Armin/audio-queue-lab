"""Summarize local trial exports and the independent Android pilot. Python 3.10+."""
import csv
import json
import math
import statistics
import sys
from collections import defaultdict
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"


def describe(values):
    ordered = sorted(float(x) for x in values if x not in ("", None))
    if not ordered or not all(math.isfinite(x) and x >= 0 for x in ordered):
        raise ValueError("No valid delay distribution")
    return (len(ordered), statistics.median(ordered),
            ordered[math.ceil(.95 * len(ordered)) - 1], ordered[-1])


def loopback(path):
    data = json.loads(path.read_text())
    rows = data["samples"]
    if data["codec"] != "Opus" or len(rows) != 120 or data["version"] != 1:
        raise ValueError("Expected a complete four-trial Opus export")
    print("Trial  Mode     n  Median   P95   Max  Target  Minimum  RTP/s  Lost  Concealed")
    medians = defaultdict(list)
    order = ""
    for i in range(4):
        block = rows[30*i:30*i+30]
        mode = block[0]["mode"]
        order += {"zero": "B", "default": "A"}[mode]
        elapsed = 0
        for row in block:
            elapsed += row["intervalMs"]
            if (row["trial"] != i+1 or row["mode"] != mode
                    or row["emitted"] <= 0 or row["packets"] <= 0
                    or row["intervalMs"] <= 0 or abs(row["elapsedMs"]-elapsed) > .01
                    or row["actualMs"] is None
                    or (mode == "zero" and row["targetSettingMs"] != 0)):
                raise ValueError(f"Discontinuous or mislabeled trial {i+1}")
        n, mid, p95, high = describe(r["actualMs"] for r in block)
        medians[mode].append(mid)
        def optional(key, aggregate):
            values = [r[key] for r in block]
            return "n/a" if None in values else f"{aggregate(values):.2f}"
        print(f"{i+1:>5}  {mode:7} {n} {mid:7.2f} {p95:6.2f} {high:5.2f}",
              optional("targetMs", statistics.median), optional("minimumMs", statistics.median),
              round(sum(r["packets"] for r in block)*1000/elapsed, 1),
              optional("lost", sum), optional("concealed", sum))
    if order not in ("ABBA", "BAAB"):
        raise ValueError("Unexpected trial order")
    difference = statistics.mean(medians["zero"]) - statistics.mean(medians["default"])
    print(f"{order}  Zero minus default, mean of trial medians: {difference:+.3f} ms")


def pilot():
    groups = defaultdict(list)
    with (DATA / "android-pilot.csv").open(newline="") as stream:
        for row in csv.DictReader(stream):
            groups[row["path"], row["frame_ms"], row["stimulus"]].append(row)
    print("Android pilot: path, frame ms, stimulus, n, median, P95, max, underruns, trims")
    for group, rows in groups.items():
        n, mid, p95, high = describe(r["buffer_ms"] for r in rows)
        def change(key):
            return int(rows[-1][key])-int(rows[0][key]) if rows[0][key] else "n/a"
        print(*group, n, f"{mid:.2f} {p95:.2f} {high:.2f}", change("hw_underruns"), change("trims"))


def playback(path):
    with path.open(newline="") as stream:
        rows = [{k: int(v) for k,v in row.items()} for row in csv.DictReader(stream)]
    if [r["requested_frames"] for r in rows] != [384,576,768,768,576,384]:
        raise ValueError("Expected complete ascending and descending buffer trials")
    if len({r["route_type"] for r in rows}) != 1:
        raise ValueError("Mixed audio routes")
    print("PCM control: trial, active ms, mode, route, underruns, P95/max write ms, pending ms")
    for i,r in enumerate(rows,1):
        if (r["trial"] != i or r["elapsed_ms"] < 15000 or r["writes"] <= 0
                or r["underruns"] < 0 or r["write_p95_us"] > r["write_max_us"]
                or not 0 < r["active_frames"] <= r["capacity_frames"]):
            raise ValueError(f"Invalid PCM trial {i}")
        print(i, r["active_frames"]/48, r["perf_mode"], r["route_type"], r["underruns"],
              r["write_p95_us"]/1000, r["write_max_us"]/1000, r["median_pending_frames"]/48)
    return rows


if __name__ == "__main__":
    pilot()
    playback(DATA/"speaker-control.csv")
    for path in (map(Path, sys.argv[1:]) if sys.argv[1:] else sorted(DATA.glob("*.json"))):
        print(path.name)
        loopback(path)
