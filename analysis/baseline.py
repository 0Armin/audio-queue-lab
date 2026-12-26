"""Development comparison using recorded arrival timing and a relative-delay quantile."""
from collections import deque
import csv
from statistics import mean

from fixed_budget import DATA, RUNS, LIMITS, METRICS, simulate, write

QUANTILES = (.50, .70, .85, .90, .95, .98, .99)


class DelayCap:
    """Continuous-ring adaptation. All input clocks are integer microseconds."""

    def __init__(self, packet, q):
        if packet not in (10, 20) or not 0 < q < 1:
            raise ValueError('Invalid estimator settings')
        self.packet, self.q = packet, q
        self.reset()

    def reset(self):
        self.last = self.media = self.start = None
        self.minima = deque()
        self.target = 20
        self.peak = self.count = 0
        # The first update has zero retention, so no prior mass survives it.
        self.hist = [0.] * 250
        self.keep = 0.

    def update(self):
        bucket = min(self.peak // 4000, 249)
        self.hist = [x * self.keep for x in self.hist]
        self.hist[bucket] += 1 - self.keep
        self.count += 1
        self.keep = min(.983, 1 - 2 / (self.count + 1))
        mass = 0.
        for i, value in enumerate(self.hist):
            mass += value
            if mass + 1e-12 >= self.q:
                self.target = (i + 1) * 4
                return
        raise AssertionError('Invalid histogram mass')

    def accept(self, media, arrival):
        if self.last is not None and not 0 <= arrival - self.last <= 2_000_000:
            self.reset()
        self.last = arrival
        if self.media is not None and media <= self.media:
            return None
        previous, self.media = self.media, media
        offset = arrival - media
        while self.minima and self.minima[0][0] < media - 2_000_000:
            self.minima.popleft()
        while self.minima and self.minima[-1][1] >= offset:
            self.minima.pop()
        self.minima.append((media, offset))
        if previous is not None and media - previous <= 2_000_000:
            if self.start is None:
                self.start = arrival
            if arrival - self.start > 500_000:
                self.update()
                self.start, self.peak = arrival, 0
            self.peak = max(self.peak, offset - self.minima[0][1])
        return min(100, max(20, self.target + self.packet))


def recorded(run):
    with (DATA / 'duration' / ('duration-' + run) / 'receiver.csv').open() as source:
        rows = [(int(r['tick']), int(r['lane']), int(r['rx_us'])) for r in csv.DictReader(source)
                if int(r['tick']) >= 200]
    origin, = [t for tick, lane, t in rows if tick == 200 and lane == 0]
    for lane, packet in enumerate((10, 20)):
        events = [(tick, t - origin) for tick, k, t in rows if k == lane]
        ticks, times = zip(*events)
        expected = set(range(200, 2400, lane + 1))
        gaps = {1799, 1800, 2018, 2312} if lane == 0 and run == RUNS[0] else set()
        if (list(ticks) != sorted(expected - gaps) or list(times) != sorted(times)
                or times[0] < 0 or times[-1] <= 21_000_000):
            raise ValueError('Unexpected recorded lane')
        yield packet, [(tick - 200) * 10000 for tick in ticks], times


def curve(points):
    best = []
    for x, y in sorted(set(points)):
        if not best or y < best[-1][1]:
            best.append((x, y))
    return best


def interpolate(points, x):
    if not points[0][0] <= x <= points[-1][0]:
        return None
    for (a, b), (c, d) in zip(points, points[1:]):
        if a <= x <= c:
            return b + (d - b) * (x - a) / (c - a)
    return points[0][1]


def overlap(fixed, adaptive):
    lo = max(fixed[0][0], adaptive[0][0])
    hi = min(fixed[-1][0], adaptive[-1][0])
    width = max(0, hi - lo)
    result = dict(width_ms=width, low_ms=lo if hi >= lo else '',
                  high_ms=hi if hi >= lo else '', adaptive_minus_fixed_ms='')
    if width >= 4:
        knots = sorted({x for x, _ in fixed + adaptive if lo <= x <= hi})
        diff = [interpolate(adaptive, x) - interpolate(fixed, x) for x in knots]
        result['adaptive_minus_fixed_ms'] = sum(
            (b-a) * (u+v) / 2 for a, b, u, v in zip(knots, knots[1:], diff, diff[1:])) / width
    return result


def compare(run, packet, media, times):
    key = dict(run=run, packet_ms=packet)
    rows, curves = [], []
    for policy, grid in [('fixed', LIMITS), ('quantile', QUANTILES)]:
        points = []
        for setting in grid:
            caps = None
            if policy == 'quantile':
                estimator = DelayCap(packet, setting)
                caps = [estimator.accept(m, t) for m, t in zip(media, times)]
            results = [simulate(times, packet, setting if caps is None else caps[0], phase,
                                caps=caps) for phase in range(4)]
            metrics = {k: mean(r[k] for r in results) for k in METRICS}
            point = metrics['mean_ring_ms'], metrics['missing_ms']
            rows.append(dict(key, policy=policy, setting=setting, **metrics,
                             occupancy_decreased=int(bool(points) and point[0] < points[-1][0])))
            points.append(point)
        frontier = curve(points)
        for row, point in zip(rows[-len(grid):], points):
            row['dominated'] = int(point not in frontier)
        curves.append(frontier)
    return rows, dict(key, **overlap(*curves))


def audit():
    with (DATA / 'fixed_budget.csv').open() as source:
        rows = list(csv.DictReader(source))
    for run in RUNS:
        group = [r for r in rows if r['run'] == run]
        ref = [(float(r['mean_ring_ms_20']), float(r['missing_ms_20'])) for r in group]
        if any(a[0] >= b[0] for a, b in zip(ref, ref[1:])):
            raise ValueError('Ambiguous reference interpolation')
        for r in group:
            x, y = float(r['mean_ring_ms_10']), float(r['missing_ms_10'])
            other = interpolate(ref, x)
            raw = y - float(r['missing_ms_20'])
            yield dict(run=run, limit_ms=r['limit_ms'], occupancy_ms=x, same_limit_ms=raw,
                       matched_ms='' if other is None else y-other,
                       reversal='' if other is None else int(raw * (y-other) < 0))


if __name__ == '__main__':
    policies, scores = [], []
    for run in RUNS:
        for inputs in recorded(run):
            grid, score = compare(run, *inputs)
            policies.extend(grid)
            scores.append(score)
    write('policies.csv', policies)
    write('overlap.csv', scores)
    write('paired_audit.csv', list(audit()))
