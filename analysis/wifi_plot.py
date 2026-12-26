"""Plot measured detection times. No microphone audio is needed."""
from wifi import DATA, acoustic
from statistics import median
from pathlib import Path

markers,_=acoustic(DATA/'acoustic')
svg=['<svg xmlns="http://www.w3.org/2000/svg" width="960" height="405" viewBox="0 0 960 405">',
     '<title>Forty scored Wi-Fi pulse delays in chronological order</title>',
     '<rect width="960" height="405" fill="#fafbf9"/>',
     '<g font-family="system-ui,sans-serif" fill="#182f39" font-size="15">']
def label(x,y,s,extra=''):
    svg.append(f'<text x="{x}" y="{y}" {extra}>{s}</text>')
def height(ms):
    return 315-(ms-140)*8
label(28,38,'From UDP send to laptop microphone', 'font-size="25" font-weight="700"')
label(28,66,'Each dot represents one matched pulse. Horizontal lines mark block medians.')
for tick in range(140,166,5):
    y=height(tick)
    label(64,y+5,f'{tick}', 'text-anchor="end"')
    svg.append(f'<path d="M75 {y}h850" stroke="#d7dfdc"/>')
for j in range(4):
    arm='ABBA'[j]
    color='#006951' if arm=='B' else '#974017'
    x=77+j*213
    rows=markers[j*11+1:j*11+11]
    mid=median(r['lag_ms'] for r in rows if r['accepted'])
    name='Reserve' if arm=='B' else 'Control'
    label(x+98,100,f'{name} · {mid:.1f} ms','text-anchor="middle" font-weight="600"')
    svg.append(f'<path d="M{x} {height(mid)}h198" stroke="{color}" stroke-width="2"/>')
    for k,r in enumerate(rows):
        if r['accepted']:
            svg.append(f'<circle cx="{x+k*20+9}" cy="{height(r["lag_ms"])}" r="4.6" fill="{color}"/>')
    label(x+98,345,f'Block {j+1}', 'text-anchor="middle"')
label(28,384,'Time in ms · One Samsung phone · Includes uncalibrated microphone delay · Block boundaries excluded')
svg.append('</g></svg>')
(Path(__file__).resolve().parents[1] / 'docs/figures' / 'wifi.svg').write_text('\n'.join(svg),encoding='utf-8', newline='\n')
