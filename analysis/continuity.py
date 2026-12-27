"""Reproduce the live counters, stage checks and paired queue simulations."""
import csv
from collections import defaultdict
from pathlib import Path
from statistics import mean, median

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data/continuity'
MODES = ('auto', 'adaptive', 'steady')


def read(name):
    with (DATA / (name + '.csv')).open(encoding='ascii', newline='') as f:
        yield from csv.DictReader(f)


def save(name, header, rows):
    with (DATA / (name + '.csv')).open('w', encoding='ascii', newline='') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow(header.split())
        writer.writerows(rows)


def replay(times, floor, phase):
    """10 ms packets, 48 kHz, regular 4 ms writes. All times in microseconds."""
    tick = previous = None
    cap = floor
    decay = ring = missing = discard = 0
    for t in times:
        before = missing
        while tick is not None and tick <= t:
            missing += max(0, 192 - ring)
            ring = max(0, ring - 192)
            tick += 4000
        if previous is None or t - previous > 200_000:
            cap = floor
        elif missing > before:
            cap = min(floor + 8, cap + 4)
            decay = t + 4_000_000
        elif cap > floor and t >= decay:
            cap -= 1
            decay = t + 1_000_000
        previous = t
        ring += 480
        drop = max(0, ring - cap * 48)
        ring -= drop
        discard += drop
        if tick is None and ring >= cap * 48:
            tick = t + phase
    return missing / 48, discard / 48


def stages(name):
    rows = [dict((k, int(v)) for k, v in r.items()) for r in read(name)]
    paired = name == 'paired'
    assert len(rows) > 1 and rows[0]['samples'] == 0
    assert sum(r['samples'] != 480 for r in rows[1:]) == int(paired)
    if paired:
        assert any(r['samples'] == 547 for r in rows)
    axes = ['ingress_us', 'worker_us'] + (['capture_us', 'send_us'] if paired else [])
    gaps = [{k: b[k] - a[k] for k in axes} for a, b in zip(rows, rows[1:])]
    assert all(min(g.values()) >= 0 for g in gaps)
    def count(k):
        return sum(g[k] > 25000 for g in gaps) if k in axes else ''
    late = [i for i, g in enumerate(gaps) if g['ingress_us'] > 25000 and g['worker_us'] <= 25000]
    aligned = sum(abs(rows[i]['poll_offset_us']) <= 20000 for i in late)
    normal = sum(g['ingress_us'] > 25000 and g['send_us'] <= 15000 for g in gaps) if paired else ''
    return [r['ingress_us'] for r in rows], [
        name, len(rows), count('capture_us'), count('send_us'), count('worker_us'),
        count('ingress_us'), normal, len(late), aligned]


def plot(series):
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="900" height="376" viewBox="0 0 900 376">',
           '<title>Missing PCM per polling interval in three separate phone runs</title>',
           '<rect width="900" height="376" rx="14" fill="#101c2a"/>',
           '<g font-family="system-ui,sans-serif" fill="#eef5ff">']
    def text(x, y, label, size=15, color='#eef5ff'):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}">{label}</text>')
    text(28, 38, 'How often did the player run short?', 24)
    text(28, 65, 'Each bar shows missing audio in one polling interval (about 1.25 seconds). Same scale for all runs.', 16, '#bfd0df')
    for j, name in enumerate(MODES):
        y = 150 + 86 * j
        values = series[name]
        text(28, y-28, name.capitalize(), 18)
        text(28, y-5, f'{sum(v > 0 for v in values)} of 48', 15, '#bfd0df')
        svg.append(f'<path d="M142 {y}h576" stroke="#698099"/>')
        for i, v in enumerate(values):
            if v > 0:
                height = max(1, round(v * .71, 2))
                svg.append(f'<rect x="{143+i*12}" y="{y-height:.2f}" width="9" height="{height}" fill="#65ddcb"/>')
        text(742, y-28, f'{max(values):g} ms', 19)
        text(742, y-5, 'worst interval', 14, '#bfd0df')
    text(142, 354, 'Start', 14, '#bfd0df')
    text(614, 354, 'One minute', 14, '#bfd0df')
    svg.append('</g></svg>')
    (ROOT / 'docs/figures/continuity.svg').write_text('\n'.join(svg)+'\n', encoding='utf8')


def main():
    polls = defaultdict(list)
    for row in read('polls'):
        polls[row.pop('run')].append({k: float(v) for k, v in row.items() if v})
    summary, series = [], {}
    for name, rows in polls.items():
        for a, b in zip(rows, rows[1:]):
            assert b['elapsed_ms'] > a['elapsed_ms']
            assert all(b[k] >= a[k] for k in ('missing_ms', 'discard_ms', 'packets', 'underruns'))
        values = [round(b['missing_ms']-a['missing_ms'], 2) for a, b in zip(rows, rows[1:])]
        if name in MODES:
            assert len(values) == 48
            series[name] = values
        z = rows[-1]
        summary.append([name, z['elapsed_ms'], int(z['packets']), round(median(r['buffered_ms'] for r in rows), 3),
                        z['missing_ms'], z['discard_ms'], int(z['underruns']), sum(v > 0 for v in values),
                        len(values), max(values)])
    save('summary', 'run elapsed_ms packets median_buffered_ms missing_ms discard_ms underruns affected intervals worst_ms', summary)
    plot(series)
    reports, simulations = [], []
    for name in ('paired', *MODES):
        times, report = stages(name)
        reports.append(report)
        for floor in (24, 32):
            results = [replay(times, floor, phase) for phase in range(0, 4000, 250)]
            simulations.append([name, floor, floor + 8, *[round(mean(v), 2) for v in zip(*results)]])
    save('stages', 'run packets capture_gaps send_gaps worker_gaps ingress_gaps ingress_send_le15 ingress_worker_le25 near_poll', reports)
    save('replay', 'trace floor_ms ceiling_ms mean_missing_ms mean_discard_ms', simulations)


if __name__ == '__main__':
    main()
