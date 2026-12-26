"""Draw the README charts directly from the two published summary tables."""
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
    chart = [label(30, 40, 'Same interruptions, different packet sizes', 26, INK, 700),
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
    windows()
