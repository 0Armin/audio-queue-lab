"""Audit the measured codec CSV and model release times for aligned input chunks."""
import csv
from math import isfinite, lcm
from pathlib import Path
from statistics import median

DATA=Path(__file__).resolve().parents[1]/'data'
SIGNALS=['harmonic','noise','transient']


def summarize(path,extra_byte=False):
    with path.open(newline='') as f:
        rows=list(csv.DictReader(f))
    if len(rows)!=108:
        raise ValueError('Expected 108 runs')
    for budget in ('encoder','wire'):
        for ms in (5,10,20):
            group=[r for r in rows if r['budget']==budget and int(r['packet_ms'])==ms]
            keys={(r['signal'],int(r['round'])) for r in group}
            if len(group)!=18 or keys!={(s,i) for s in SIGNALS for i in range(6)}:
                raise ValueError('Unbalanced design')
            for r in group:
                expected=128 if budget=='encoder' else 144-320/ms
                if int(r['target_bps'])!=expected*1000 or int(r['packets'])*ms!=2500:
                    raise ValueError('Invalid setting')
                if budget=='encoder' and extra_byte:
                    expected+=8/ms
                if abs(float(r['opus_kbps'])-expected)>.001 or abs(float(r['wire_kbps'])-expected-320/ms)>.001:
                    raise ValueError('Packet size mismatch')
                if not 0<int(r['lag_samples'])<480:
                    raise ValueError('Lag outside search range')
                for k in ('enc','dec'):
                    if abs(float(r[k+'_mean_us'])/ms-float(r[k+'_ms_s']))>.001:
                        raise ValueError('Timing mismatch')
            def mid(k):
                return median(float(r[k]) for r in group)
            snr=[]
            for signal in SIGNALS:
                scores={float(r['snr_db']) for r in group if r['signal']==signal}
                if len(scores)!=1:
                    raise ValueError('Nonrepeatable quality')
                snr.append(scores.pop())
            values=[mid('lag_samples')/48,mid('opus_kbps'),mid('wire_kbps'),mid('enc_ms_s'),
                    mid('dec_ms_s'),mid('enc_p95_us'),mid('dec_p95_us'),*snr]
            if not all(map(isfinite,values)):
                raise ValueError('Nonfinite results')
            yield [budget,ms,1000//ms,*(round(x,3) for x in values)]


def release(period,packet):
    # All samples of one packet become eligible when its last chunk is available.
    span=lcm(period,packet)
    times=[((end+period-1)//period)*period for end in range(packet,span+1,packet)]
    waits=[t-(i+.5)*packet for i,t in enumerate(times)]
    return sum(waits)/len(waits),len(times)/len(set(times))


def sweep(path,summary,extra_byte=False):
    with path.open(newline='') as f:
        rows=list(csv.DictReader(f))
    rates=(128,144,160,176,192)
    if len(rows)!=15 or {(int(r['target_bps']),r['signal']) for r in rows}!={(b*1000,s) for b in rates for s in SIGNALS}:
        raise ValueError('Incomplete sweep')
    for r in rows:
        if (r['packet_ms']!='10' or int(r['packets'])!=250 or r['budget']!='sweep'
                or abs(float(r['wire_kbps'])-int(r['target_bps'])/1000-32-(.8 if extra_byte else 0))>.001
                or not isfinite(float(r['snr_db']))):
            raise ValueError('Invalid sweep result')
    baseline=next(r[-3:] for r in summary if r[:2]==['encoder',20])
    for b in rates:
        scores=[next(float(r['snr_db']) for r in rows if r['signal']==s and int(r['target_bps'])==b*1000)
                for s in SIGNALS]
        if all(x>=y for x,y in zip(scores,baseline)):
            return b
    return None


def main():
    summary=list(summarize(DATA/'opus.csv'))
    print('First tested 10 ms rate matching all three 20 ms SNR values:',sweep(DATA/'opus_sweep.csv',summary))
    with (DATA/'opus_summary.csv').open('w',newline='') as f:
        out=csv.writer(f,lineterminator='\n')
        out.writerow(['budget','packet_ms','packets_s','lag_ms','opus_kbps','wire_kbps','enc_ms_s','dec_ms_s',
                      'enc_p95_us','dec_p95_us',*[s+'_snr_db' for s in SIGNALS]])
        out.writerows(summary)
    with (DATA/'engine_period.csv').open(newline='') as f:
        row=next(csv.DictReader(f))
    period=1000*int(row['current_frames'])/int(row['sample_rate'])
    if release(10,5)!=(5,2) or release(10,20)!=(10,1) or release(5,5)!=(2.5,1):
        raise ValueError('Batching regression')
    print('Observed shared engine period (ms)',period)
    if period.is_integer():
        for ms in (5,10,20):
            print(ms,'ms: average wait and packets per release',release(int(period),ms))


if __name__=='__main__':
    main()
