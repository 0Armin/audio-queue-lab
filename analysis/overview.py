"""Draw the replay, occupancy and live comparison figures from saved tables."""
import csv
from itertools import groupby
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
INK, MUTED, TEAL, ORANGE = '#142f43', '#496071', '#00796d', '#b74720'


def rows(name):
    with (ROOT / 'data' / name).open(encoding='utf8', newline='') as source:
        return list(csv.DictReader(source))


def label(x, y, text, size=17, color=INK, weight=400, anchor='start'):
    return (f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" '
            f'fill="{color}" font-weight="{weight}">{text}</text>')


def box(x, y, width, height, color, radius=4):
    return (f'<rect x="{x}" y="{y}" width="{width}" height="{height}" '
            f'rx="{radius}" fill="{color}"/>')


def save(name, title, height, elements):
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 {height}" role="img">',
           f'<title>{title}</title>', box(0, 0, 920, height, '#f3f6f7', 14),
           '<g font-family="Arial, Helvetica, sans-serif">', *elements, '</g></svg>']
    (ROOT / 'docs/figures' / name).write_text('\n'.join(svg), encoding='utf8', newline='\n')


def replay():
    trials = [r for r in rows('matched/summary.csv')
              if r['track_ms'] == '8' and r['kbps'] == '128']
    chart = [label(30, 40, 'One arrival schedule, two player configurations', 26, INK, 700),
             label(30, 69, 'Galaxy S24 FE   /   128 kbps   /   8 ms output track   /   two passes per setting', 17, MUTED)]
    for x, key, heading, scale in [(30, 'median_fill_ms', 'Median queue', 60),
                                   (480, 'missing_ms', 'Missing samples per 12 s', 600)]:
        chart.append(label(x, 115, heading, 21, INK, 700))
        for packet, color, y in [('20', INK, 139), ('10', TEAL, 189)]:
            pair = [float(r[key]) for r in trials if r['packet_ms'] == packet]
            if len(pair) != 2:
                raise ValueError('Expected two passes per packet duration')
            value = mean(pair)
            chart.extend([label(x, y+20, packet+' ms', 18),
                          box(x+70, y, 246, 26, '#dce5e9'),
                          box(x+70, y, round(246*value/scale, 2), 26, color),
                          label(x+409, y+20, f'{value:.1f} ms', 18, INK, 700, 'end')])
        chart.extend([label(x+70, 242, '0', 15, MUTED),
                      label(x+316, 242, f'{scale} ms', 15, MUTED, 400, 'end')])
    save('replay.svg', 'Queue depth and missing PCM for 20 ms and 10 ms packets', 264, chart)


def occupancy():
    records = rows('paired_audit.csv')
    limits = sorted({int(r['limit_ms']) for r in records})
    runs = list(dict.fromkeys(r['run'] for r in records))
    indexed = {(r['run'], int(r['limit_ms'])): r for r in records}
    if len(runs) != 4 or len(limits) != 6 or len(indexed) != len(records) or len(records) != 24:
        raise ValueError('Expected four recordings and six unique limits per recording')

    chart = [label(30, 40, 'Which batch size left fewer samples missing?', 26, INK, 700),
             label(30, 71, 'The number in each cell is the batch size (ms) with the smaller shortfall.', 18, MUTED),
             label(30, 155, 'Recording', 16, MUTED, 700)]
    for x, key, heading in [(160, 'same_limit_ms', 'Same queue limit'),
                            (544, 'matched_ms', 'Same average fill')]:
        chart.append(label(x, 117, heading, 21, INK, 700))
        for col, limit in enumerate(limits):
            chart.append(label(x+col*58+26, 155, limit, 17, MUTED, 400, 'middle'))
        for i, run in enumerate(runs):
            y = 170+i*43
            if x == 160:
                chart.append(label(30, y+24, run, 17, INK))
            for col, limit in enumerate(limits):
                value = indexed[run, limit][key]
                if value == '':
                    text, color, ink = 'N/A', '#e3e9ec', MUTED
                elif float(value) == 0:
                    text, color, ink = 'Tie', '#c5d5df', INK
                elif float(value) < 0:
                    text, color, ink = '10', TEAL, 'white'
                else:
                    text, color, ink = '20', ORANGE, 'white'
                left = x + col*58
                chart.extend([box(left, y, 52, 36, color),
                              label(left+26, y+24, text, 17, ink, 700, 'middle')])
    chart.append(label(30, 374, 'Columns show the limit (ms) for 10 ms batches. N/A means no matching fill on the 20 ms curve.', 17, MUTED))
    save('occupancy.svg', 'Missing samples at equal limits and matched average fill', 398, chart)


def windows():
    chart = [label(30, 40, 'Which stream had less audio queued?', 26, INK, 700),
             label(30, 71, 'Each mark covers one second, in playback order.', 17, MUTED),
             box(562, 55, 18, 18, TEAL), label(589, 70, '10 ms', 17),
             box(674, 60, 18, 8, ORANGE), label(701, 70, '20 ms', 17),
             label(887, 71, '10 ms wins', 16, MUTED, 400, 'end')]
    groups = groupby(rows('duration/windows.csv'), lambda r: (r['test_bps'], r['swap']))
    for i, ((rate, _), group) in enumerate(groups, 1):
        y = 93 + (i-1)*43
        gains = [float(r['gain_ms']) for r in group]
        if len(gains) != 22 or 0 in gains:
            raise ValueError('Expected 22 unequal paired medians')
        chart.append(label(30, y+20, f'Run {i}  /  {int(rate)//1000} kbps', 17))
        for j, gain in enumerate(gains):
            x = 200 + j*26
            chart.append(box(x, y, 21, 26, TEAL) if gain > 0 else box(x, y+8, 21, 10, ORANGE))
        count = sum(g > 0 for g in gains)
        chart.append(label(887, y+20, f'{count} / 22', 19, INK, 700, 'end'))
    chart.append(label(30, 288, 'Rates shown for the 10 ms stream. The 20 ms stream used 128 kbps throughout.', 17, MUTED))
    save('windows.svg', 'Paired one-second queue medians over four live runs', 312, chart)


if __name__ == '__main__':
    replay()
    occupancy()
    windows()
