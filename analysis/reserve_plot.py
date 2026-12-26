"""One-second summaries of the four observed runs. No fitted or interpolated trials."""
from pathlib import Path
from statistics import median
from reserve import load, summarize

blocks=load()
svg=['<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="685" viewBox="0 0 1000 685">',
     '<title>Controller trade-offs across a 30-second test on a Samsung SM-S721B</title>',
     '<rect width="1000" height="685" fill="#fafbf9"/>',
     '<g font-family="system-ui,sans-serif" fill="#172f39" font-size="15">']
def label(x,y,s,extra=''):
    svg.append(f'<text x="{x}" y="{y}" {extra}>{s}</text>')

label(32,40,"How much audio survives a delivery stall?",'font-size="26" font-weight="700"')
label(32,70,"Samsung SM-S721B   /   10 ms packets   /   Four silent trials, shown separately")
colors=['#aa4818','#006650','#006650','#aa4818']
for i,name in enumerate(['Control 1','Reserve 2','Reserve 3','Control 4']):
    x=62+223*i
    dash='none' if i<2 else '5 4'
    svg.append(f'<path d="M{x} 101h36" stroke="{colors[i]}" stroke-dasharray="{dash}" stroke-width="3"/>')
    label(x+48,106,name)
for i,(idx,name) in enumerate([(0,'Steady'),(5,'Periodic stalls'),(15,'Irregular'),(20,'Recovery')]):
    x=75+idx*29
    w=29*[5,10,5,10][i]
    if i%2==1:
        svg.append(f'<rect x="{x}" y="119" width="{w}" height="494" fill="#ebf0f3"/>')
    label(x+w/2,142,name,'text-anchor="middle" font-weight="600"')
for panel,(key,name) in enumerate([('median','Estimated queue · median ms'),('missing','Missing PCM · ms per second'),('trimmed','Trimmed PCM · ms per second')]):
    top=185+157*panel
    label(75,top-10,name,'font-weight="600"')
    series=[[summarize(b,i*100,(i+1)*100)[key] for i in range(2,32)] for b in blocks]
    scale=max(20,20*int((max(map(max,series))+19.9999)//20))
    for j in range(3):
        y=top+54*j
        label(63,y+5,f"{scale*(2-j)/2:g}",'text-anchor="end"')
        svg.append(f'<path d="M75 {y}h870" stroke="#cbd5db"/>')
    for i,values in enumerate(series):
        points=' '.join(f"{89.5+j*29},{top+108-value/scale*108:.1f}" for j,value in enumerate(values))
        dash='none' if i<2 else '5 4'
        svg.append(f'<polyline points="{points}" stroke="{colors[i]}" stroke-dasharray="{dash}" stroke-width="2.4" fill="none"/>')
for tick in range(0,31,5):
    label(75+tick*29,635,str(tick),'text-anchor="middle"')
label(75,666,'Seconds after warm-up · Each point summarizes 100 packets. Overlapping lines can hide matching values.')
svg.append('</g></svg>')
(Path(__file__).resolve().parents[1] / 'docs/figures' / 'reserve.svg').write_text('\n'.join(svg),encoding='utf-8', newline='\n')
