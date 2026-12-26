"""Audit the controlled starvation experiment using packet-level counters."""
import csv
import math
from pathlib import Path
from statistics import median

SOURCE = Path(__file__).resolve().parents[1] / 'data' / 'replay.csv'

def late_us(packet, ready_us, budget_ms):
    """Missing prefix of a 10 ms packet at an ideal fixed playout deadline."""
    deadline = packet*10000 + budget_ms*1000
    return min(10000, max(0, ready_us-deadline))


def audit(path=SOURCE):
    with path.open(newline='') as f:
        samples = [{key:float(v) for key,v in row.items()} for row in csv.DictReader(f)]
    if len(samples)!=6800:
        raise ValueError('Incomplete block')
    for index,fixed in enumerate((0,1,1,0),1):
        block=samples[(index-1)*1700:index*1700]
        for i,row in enumerate(block):
            delay=max(0,3-i%50)*10000 if i>=200 else 0
            if (row['trial']!=index or row['packet']!=i or row['fixed']!=fixed
                or row['scheduled_us']!=10000*i+delay or row['write_errors']!=0
                or row['decoded_us']<row['entered_us']):
                raise ValueError(f'Bad replay record in trial {index}, packet {i}')
        start=block[199]
        window=block[200:]
        if any(r['route']!=2 or r['mode']!=1 for r in window):
            raise ValueError('Expected speaker and low latency throughout')
        def change(key):
            return int(window[-1][key]-start[key])
        def p95(key):
            return sorted(r[key] for r in window)[math.ceil(.95*len(window))-1]
        late_ms = {budget: round(sum(late_us(r['packet'],r['decoded_us'],budget)
                                     for r in window)/1000, 2)
                   for budget in (12,16,20,24,28,32,36,40)}
        yield dict(trial=index,fixed=fixed,pauses=change('pauses'),false_pauses=change('false_pauses'),
                   underruns=change('underruns'),empty_reads=change('empty_reads'),
                   padded_ms=round(change('padded_frames')/48,2),
                   trimmed_ms=round(change('trimmed_frames')/48,2),
                   median_fill_ms=round(median(r['fill_ms'] for r in window),2),
                   decode_p95_us=int(p95('decode_us')), modeled_late_ms=late_ms,
                   gap_max_ms=round(max(b['entered_us']-a['entered_us'] for a,b in zip(block[199:],window))/1000,2))


if __name__=='__main__':
    for trial in audit():
        print(trial)
