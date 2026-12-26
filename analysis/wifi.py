"""Analyze a paired live UDP run and separately gated acoustic observations."""
from pathlib import Path
import math
import csv
from statistics import median

DATA=Path(__file__).resolve().parents[1]/'data'
def records(path):
    with path.open(newline='') as f:
        return [{k:float(v) if v else None for k,v in row.items()} for row in csv.DictReader(f)]

def summary(values):
    values=sorted(values)
    if not values:return None
    return tuple(round(x,3) for x in (median(values),values[math.ceil(.95*len(values))-1],max(values)))

def measurements(root=DATA):
    sends=records(root/'send.csv')
    rows=records(root/'wifi.csv')
    if len(sends)!=4400 or any(r['packet']!=i for i,r in enumerate(sends)):
        raise ValueError('Bad sender trace')
    arms=rows[::2],rows[1::2]
    if len(arms[0])!=len(arms[1]) or not rows:
        raise ValueError('Unpaired observations')
    for j,(a,b) in enumerate(zip(*arms)):
        if (a['packet']!=b['packet'] or a['rx_us']!=b['rx_us']
                or a['reserve']!=0 or b['reserve']!=1
                or (j and arms[0][j-1]['packet']>=a['packet'])):
            raise ValueError('Input traces differ')
        for r in (a,b):
            if r['decoded']!=j+1 or r['errors'] or r['enter_us']<r['rx_us'] or r['ready_us']<r['enter_us']:
                raise ValueError('Invalid decoder trace')
            if r['packet']>=200 and (r['route']!=2 or r['mode']!=1):
                raise ValueError('Route or mode changed')
    return sends,arms

def metrics(rows):
    a,b=rows[0],rows[-1]
    def delta(k):return int(b[k]-a[k])
    return dict(missing_ms=round(4*delta('empty')+delta('padded')/48,2),
                trimmed_ms=round(delta('trimmed')/48,2),underruns=delta('underruns'),
                pauses=delta('pauses'),fill_ms=summary([x['fill_us']/1000 for x in rows]),
                decode_ms=summary([x['decode_us']/1000 for x in rows]))

def acoustic(root=DATA):
    markers=records(root/'markers.csv')
    if len(markers)!=44 or any(r['packet']!=100*i or r['reserve']!=int(11<=i<33)
                              for i,r in enumerate(markers)):
        raise ValueError('Invalid marker schedule')
    threshold=max(.15,2*max(r['control_score'] for r in markers))
    for r in markers:
        r['accepted']=r['lag_ms'] is not None and r['score']>=threshold
    return markers,threshold

def describe(root):
    print(root.name)
    sends,arms=measurements(root)
    print('Accepted packet indices:',len(arms[0]),'of',len(sends))
    for rows,key in ((sends,'send_us'),(arms[0],'rx_us')):
        print(key,'spacing ms', summary([(b[key]-a[key])/1000 for a,b in zip(rows,rows[1:])]))
    for rows in arms:
        print('reserve',int(rows[0]['reserve']),metrics([r for r in rows if r['packet']>=199]))
    if not (root/'markers.csv').exists():return
    markers,threshold=acoustic(root)
    print('Threshold',threshold)
    for i in range(4):
        values=[x['lag_ms'] for x in markers[i*11+1:i*11+11] if x['accepted']]
        print('ABBA'[i],len(values),summary(values))

    for policy in (0,1):
        chosen=[x['lag_ms'] for i,x in enumerate(markers) if i%11 and x['reserve']==policy and x['accepted']]
        print('reserve',policy,'accepted',len(chosen),'of 20', summary(chosen))

if __name__=='__main__':
    for root in (DATA,DATA/'paced',DATA/'acoustic'):
        if (root/'wifi.csv').exists():describe(root)
