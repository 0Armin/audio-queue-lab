"""Paired sensitivity analysis for delays on the audio writer thread."""
from collections import defaultdict
import csv
import io
from statistics import mean
import subprocess
import tempfile
from queue_study import ROOT


def summarize(rows):
    groups = defaultdict(dict)
    for row in rows:
        key = row['timing'], row['network'], int(row['stall_ms']), row['policy']
        pair = int(row['seed']), int(row['phase'])
        if pair in groups[key]:
            raise ValueError('Duplicate replay')
        groups[key][pair] = row
    expected = {(seed, phase) for seed in range(941, 953) for phase in range(4)}
    for timing, net in [('locked','stable'),('locked','mixed'),('random','stable'),('random','mixed')]:
        for delay in (0, 6, 10, 14, 18, 22):
            for policy in ('fixed8', 'fixed12', 'fixed16', 'grow8', 'grow12'):
                runs = groups[timing, net, delay, policy]
                if runs.keys() != expected:
                    raise ValueError('Incomplete design')
                reference = groups[timing, net, delay, 'fixed12']
                fields = ['final_ms','events','hardware_gap_ms','missing_pcm_ms','trimmed_ms','median_fill_ms']
                averages = [round(mean(float(r[f]) for r in runs.values()),3) for f in fields]
                # Pair within phase first, then aggregate phases within the seed.
                wins = 0
                for seed in range(941,953):
                    def cost(group):
                        return sum(float(group[seed,p][f]) for p in range(4)
                                   for f in ['hardware_gap_ms','missing_pcm_ms'])
                    wins += cost(runs) < cost(reference)
                yield [timing,net,delay,policy,*averages,wins]
    if len(groups) != 120:
        raise ValueError('Unexpected groups')


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as classes:
        subprocess.run(['javac','-d',classes,*sorted(ROOT.glob('controller/*.java'))],check=True)
        data = subprocess.check_output(['java','-ea','-cp',classes,'dev.audioqueue.control.WriterReplay'],text=True)
    results = list(summarize(csv.DictReader(io.StringIO(data))))
    with (ROOT/'data/writer.csv').open('w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow(['timing','network','stall_ms','policy','mean_final_ms','mean_events','mean_hardware_gap_ms',
                      'mean_missing_pcm_ms','mean_trimmed_ms','mean_median_fill_ms','lower_combined_vs_fixed12_seeds'])
        out.writerows(results)
