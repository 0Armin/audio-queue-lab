"""Fixed PCM ring control. Integer microsecond timestamps, integer ms of PCM."""
import csv
from pathlib import Path
from statistics import mean

DATA = Path(__file__).resolve().parents[1] / 'data'
RUNS = ('128000-0', '128000-1', '176000-1', '176000-0')
LIMITS = (20, 24, 32, 40, 48, 64)
METRICS = ('mean_ring_ms', 'missing_ms', 'trimmed_ms', 'longest_short_reads')


def pair_times(times, stop=2400):
    """Give both arms exactly the same source samples."""
    origin = times[200]
    early, batched, excluded = [], [], []
    for tick in range(200, stop, 2):
        if tick not in times or tick + 1 not in times:
            excluded.append(tick)
            continue
        a, b = times[tick] - origin, times[tick + 1] - origin
        if not (0 <= a <= b) or (early and early[-1] > a):
            raise ValueError('Non-monotone arrivals')
        early.extend((a, b))
        batched.append(b)
    return {10: early, 20: batched}, excluded


def schedule(run):
    times = {}
    path = DATA / 'duration' / ('duration-' + run) / 'receiver.csv'
    with path.open(newline='') as source:
        for row in csv.DictReader(source):
            tick = int(row['tick'])
            if row['lane'] == '0' and tick >= 200:
                if tick in times or tick >= 2400:
                    raise ValueError('Unexpected receiver tick')
                times[tick] = int(row['rx_us'])
    arms, excluded = pair_times(times)
    if arms[20][-1] <= 21_000_000 or excluded != ([1798, 1800, 2018, 2312] if run == RUNS[0] else []):
        raise ValueError('Unexpected recording coverage')
    return arms, excluded


def simulate(times, packet, limit, phase, start=2_000_000, end=21_000_000, *, caps=None):
    """Apply reads before arrivals on ties. Charge events in [start, end)."""
    if not (0 <= start < end and 0 <= phase < 4 and 0 < packet <= limit):
        raise ValueError('Invalid simulation parameters')
    if caps is not None and (len(caps) != len(times) or any(c < packet for c in caps)):
        raise ValueError('Invalid arrival limits')
    read = (40 + phase) * 1000
    i = now = ring = area = consumed = dropped = 0
    missing = trimmed = streak = longest = 0
    while now < end:
        arrival = times[i] if i < len(times) else end
        event = min(arrival, read, end)
        if event < now:
            raise ValueError('Non-monotone arrivals')
        area += ring * max(0, event - max(now, start))
        now = event
        if now == end:
            break
        if now == read:
            taken = min(ring, 4)
            ring -= taken
            consumed += taken
            if now >= start:
                missing += 4 - taken
                streak = streak + 1 if taken < 4 else 0
                longest = max(longest, streak)
            read += 4000
        else:
            if caps is not None:
                limit = caps[i]
            excess = max(0, ring + packet - limit)
            ring += packet - excess
            dropped += excess
            if now >= start:
                trimmed += excess
            i += 1
        if not (0 <= ring <= limit and i * packet == consumed + dropped + ring):
            raise AssertionError('PCM conservation failed')
    return dict(mean_ring_ms=area / (end - start), missing_ms=missing,
                trimmed_ms=trimmed, longest_short_reads=longest)


def write(name, rows):
    with (DATA / name).open('w', newline='') as out:
        writer = csv.DictWriter(out, fieldnames=rows[0].keys(), lineterminator='\n')
        writer.writeheader()
        for row in rows:
            writer.writerow({k: round(v, 6) if isinstance(v, float) else v for k, v in row.items()})


def main():
    phases, paired = [], []
    for run in RUNS:
        arms, excluded = schedule(run)
        for limit in LIMITS:
            base = dict(run=run, limit_ms=limit, excluded_pairs=len(excluded))
            result = dict(base)
            for packet, times in arms.items():
                samples = [simulate(times, packet, limit, phase) for phase in range(4)]
                for phase, sample in enumerate(samples):
                    phases.append(dict(base, packet_ms=packet, phase_ms=phase, **sample))
                for metric in METRICS:
                    result[f'{metric}_{packet}'] = mean(s[metric] for s in samples)
            paired.append(result)
    write('fixed_phases.csv', phases)
    write('fixed_budget.csv', paired)


if __name__ == '__main__':
    main()
