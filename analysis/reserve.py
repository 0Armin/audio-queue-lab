"""Paired phone replay analysis. Python 3.10+, standard library only."""
import csv
import math
from pathlib import Path
from statistics import median

SOURCE = Path(__file__).resolve().parents[1] / "data" / "reserve.csv"
PHASES = dict(steady=(200,700), periodic=(700,1700), irregular=(1700,2200),
              recovery=(2200,3200), final=(3000,3200))
HOLDS = {1717:18,1790:32,1833:14,1918:39,2011:21,2060:26,2134:34}
COUNTERS = ("empty_reads","padded_frames","pauses","false_pauses","trimmed_frames")


def planned(i):
    if 700 <= i < 1700:
        return (i*10 + max(0, 3-i%50)*10)*1000
    return max([i*10]+[j*10+d for j,d in HOLDS.items() if j<=i])*1000


def load(path=SOURCE):
    with path.open(newline="") as stream:
        samples=[{k:float(v) for k,v in row.items()} for row in csv.DictReader(stream)]
    if len(samples)!=12800:
        raise ValueError("Expected 4 complete trials")
    blocks=[]
    for trial,arm in enumerate([0,1,1,0],1):
        block=samples[(trial-1)*3200:trial*3200]
        for i,row in enumerate(block):
            if (row["trial"]!=trial or row["reserve"]!=arm or row["packet"]!=i
                    or row["scheduled_us"]!=planned(i) or row["write_errors"]
                    or row["entered_us"]>row["decoded_us"]
                    or not all(math.isfinite(x) for x in row.values())
                    or (i and row["entered_us"]<block[i-1]["decoded_us"])
                    or (i and any(row[k]<block[i-1][k] for k in COUNTERS))):
                raise ValueError(f"Invalid record at trial {trial}, packet {i}")
            if i>=200 and (row["mode"]!=1 or row["route"]!=2):
                raise ValueError(f"Unexpected playback route at trial {trial}, packet {i}")
        blocks.append(block)
    return blocks


def summarize(block,start,end):
    before, last = block[start-1],block[end-1]
    def delta(k):
        return int(last[k]-before[k])
    fill=sorted(r["fill_ms"] for r in block[start:end])
    return dict(missing=4*delta("empty_reads")+delta("padded_frames")/48,
                trimmed=delta("trimmed_frames")/48,
                median=median(fill),p95=fill[math.ceil(.95*len(fill))-1],
                underruns=delta("underruns"),pauses=delta("pauses"),
                premature=delta("false_pauses"))


def meets_gate(results):
    def total(arm,key):
        return sum(results[i]["periodic"][key] for i in arm)
    for k in ("missing","trimmed"):
        base=total((0,3),k)
        if base<=0 or 2*total((1,2),k)>base:
            return False
    for i in (1,2):
        r=results[i]
        if abs(r["final"]["median"]-r["steady"]["median"])>5:
            return False
        if any(phase["premature"] for phase in r.values()):
            return False
    return True


def analyze(blocks):
    return [{name:summarize(b,*bounds) for name,bounds in PHASES.items()} for b in blocks]


if __name__=="__main__":
    results=analyze(load())
    print("trial arm phase       missing   trimmed   fill50   fill95   underruns pauses premature")
    for phase in PHASES:
        for i,r in enumerate(results):
            x=r[phase]
            print(f"{i+1:>5} {'ABBA'[i]}   {phase:10}", *(f"{v:8.2f}" for v in x.values()))
    print("Gate:", "pass" if meets_gate(results) else "fail")
