"""Render the four receiver traces as an offline, GitHub-compatible SVG."""
import json
import math
from pathlib import Path
from analyze import DATA, loopback

def render(source, output):
    loopback(source)
    samples = json.loads(source.read_text())['samples']
    colors = {'actualMs':'#006951','targetMs':'#974017','minimumMs':'#4c45a6'}
    limit = max(50, 10*math.ceil(max(row[k] or 0 for row in samples for k in colors)/10))
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="960" height="456" viewBox="0 0 960 456">',
             '<title>Four audio jitter buffer trials in headless Chrome 159 on Windows</title>',
             '<rect width="960" height="456" fill="#fafbf9"/>',
             '<g font-family="system-ui,sans-serif" fill="#182f39" font-size="15">']
    def label(x,y,s,extra=''):
        parts.append(f'<text x="{x}" y="{y}" {extra}>{s}</text>')

    label(30,40,'Audio jitter buffer over time', 'font-size="25" font-weight="700"')
    label(30,70,'Headless Chrome 159 on Windows · Opus loopback · 5 s warm-up excluded')
    for j,(key,style) in enumerate(zip(colors,['','9 5','2 4'])):
        x=530+j*137
        parts.append(f'<path d="M{x} 35h34" stroke="{colors[key]}" stroke-width="3" stroke-dasharray="{style or "none"}"/>')
        label(x+42,40,key[:-2].capitalize())
    for tick in range(6):
        y=348-tick*44
        label(51,y+5,f'{limit*tick/5:g}', 'text-anchor="end"')
        parts.append(f'<path d="M60 {y}h873" stroke="#d7dfdc"/>')
    label(30,107,'ms')
    for i in range(4):
        block=samples[30*i:30*i+30]
        x=68+i*221
        label(x,107,f'Trial {i+1} · '+('Default' if block[0]['mode']=='default' else 'Request 0 ms'),'font-weight="600"')
        for key,style in zip(colors,['','9 5','2 4']):
            if any(r[key] is None for r in block):
                continue
            points=' '.join(f'{x+j*6.65:.1f},{348-r[key]*220/limit:.1f}' for j,r in enumerate(block))
            parts.append(f'<polyline points="{points}" stroke="{colors[key]}" fill="none" stroke-width="2.6" stroke-dasharray="{style or "none"}"/>')
        for tick in (1,10,20,30):
            label(x+(tick-1)*6.65,373,tick,'text-anchor="middle"')
    label(30,409,'Interval number within each trial · approximately one second per interval')
    label(30,434,'Overlapping lines indicate matching counters. These measurements exclude speaker delay.')
    parts.append('</g></svg>')
    (Path(__file__).resolve().parents[1] / 'docs/figures' / output).write_text('\n'.join(parts), encoding='utf-8', newline='\n')

if __name__ == '__main__':
    render(DATA/'chrome159-windows.json','trace.svg')
    render(DATA/'chrome159-windows-baab.json','reverse.svg')
