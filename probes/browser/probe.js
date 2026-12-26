const wait = ms => new Promise(resolve => setTimeout(resolve, ms));
const el = id => document.getElementById(id);
let cancel = false;
let result;
const fmt = n => Number.isFinite(n) ? n.toFixed(2) : '—';

async function trial(mode, index, seconds) {
  const tx = new RTCPeerConnection({iceServers: []});
  const rx = new RTCPeerConnection({iceServers: []});
  const audio = new Audio();
  const ctx = new AudioContext({sampleRate:48000});
  const source = ctx.createOscillator(), gain = ctx.createGain();
  const stream = ctx.createMediaStreamDestination();
  let failed;
  function check() {
    if (failed || cancel || document.hidden) throw Error(failed || 'Run interrupted');
  }
  try {
    source.frequency.value = 440;
    gain.gain.value = 0.006;
    source.connect(gain).connect(stream);
    source.start();
    await ctx.resume();
    const pending = [];
    for (const [a,b] of [[tx,rx],[rx,tx]]) {
      a.onicecandidate = ({candidate}) => {
        if (!candidate) return;
        if (!b.remoteDescription) pending.push([b,candidate]);
        else b.addIceCandidate(candidate).catch(e => failed=e.name);
      };
    }
    tx.addTrack(stream.stream.getAudioTracks()[0], stream.stream);
    await tx.setLocalDescription(await tx.createOffer());
    await rx.setRemoteDescription(tx.localDescription);
    const receiver = rx.getReceivers()[0];
    const supported = 'jitterBufferTarget' in receiver;
    if (mode === 'zero') {
      if (!supported) throw Error('jitterBufferTarget unavailable');
      receiver.jitterBufferTarget = 0;
      if (receiver.jitterBufferTarget !== 0) throw Error('Zero target rejected');
    }
    audio.srcObject = new MediaStream([receiver.track]);
    await rx.setLocalDescription(await rx.createAnswer());
    await tx.setRemoteDescription(rx.localDescription);
    for (const [b,c] of pending) await b.addIceCandidate(c);
    el('status').textContent = 'Trial '+index+' · '+mode+' · warming up';
    const limit = performance.now()+10000;
    while (receiver.track.muted && performance.now()<limit) {check(); await wait(100);}
    if (receiver.track.muted) throw Error('No inbound audio');
    await audio.play();
    await wait(5000);
    async function read() {
      check();
      const report = await rx.getStats();
      const r = [...report.values()].find(x => x.type==='inbound-rtp' && x.kind==='audio');
      if (!r || !r.jitterBufferEmittedCount || report.get(r.codecId)?.mimeType.toLowerCase()!=='audio/opus')
        throw Error('Missing Opus playout statistics');
      return r;
    }
    let prev=await read();
    const start=prev.timestamp;
    for (let i=1;i<=seconds;i++) {
      await wait(1000);
      const now=await read();
      const emitted=now.jitterBufferEmittedCount-prev.jitterBufferEmittedCount;
      if (now.id!==prev.id || emitted<=0 || now.timestamp<=prev.timestamp) throw Error('Counter discontinuity');
      const delta=k=>Number.isFinite(now[k]) && Number.isFinite(prev[k]) ? now[k]-prev[k] : null;
      const delay=k=>delta(k)===null ? null : delta(k)*1000/emitted;
      const row={trial:index,mode,targetSettingMs:receiver.jitterBufferTarget??null,
        elapsedMs:now.timestamp-start,intervalMs:delta('timestamp'),emitted,
        actualMs:delay('jitterBufferDelay'),targetMs:delay('jitterBufferTargetDelay'),
        minimumMs:delay('jitterBufferMinimumDelay'),packets:delta('packetsReceived'),
        lost:delta('packetsLost'),concealed:delta('concealedSamples')};
      if (row.actualMs===null || row.actualMs<0 || !row.packets) throw Error('Invalid audio interval');
      result.samples.push(row);
      prev=now;
      el('status').textContent='Trial '+index+' · '+mode+' · '+i+' / '+seconds;
      for (const key of ['actualMs','targetMs','minimumMs']) el(key).textContent=fmt(row[key]);
    }
    const a=result.samples.filter(x=>x.trial===index).map(x=>x.actualMs).sort((a,b)=>a-b);
    const tr=el('rows').insertRow();
    for(const v of [index,mode,fmt((a[Math.floor((a.length-1)/2)]+a[Math.floor(a.length/2)])/2),fmt(a[Math.ceil(.95*a.length)-1])])
      tr.insertCell().textContent=v;
  } finally {
    audio.pause(); audio.srcObject=null;
    tx.close(); rx.close(); source.stop();
    stream.stream.getTracks().forEach(t=>t.stop());
    await ctx.close();
  }
}
el('stop').onclick=()=>cancel=true;
document.addEventListener('visibilitychange',()=>{ if (document.hidden) cancel=true; });
el('start').onclick=async()=>{
  cancel=false;
  el('start').disabled=el('save').disabled=true;
  el('stop').disabled=false;
  el('rows').replaceChildren();
  result={version:1,codec:'Opus',sampleRate:48000,warmupSec:5,samples:[]};
  try {
    const order=el('order').value;
    for(let i=0;i<order.length;i++) await trial(order[i]==='A'?'default':'zero',i+1,30);
    el('status').textContent='Complete';
    el('save').disabled=false;
  } catch(e) { el('status').textContent=e.message; }
  finally {el('start').disabled=false; el('stop').disabled=true;}
};
el('save').onclick=()=>{
  const link=document.createElement('a');
  link.href=URL.createObjectURL(new Blob([JSON.stringify(result,null,2)],{type:'application/json'}));
  link.download='loopback.json'; link.click();
  setTimeout(()=>URL.revokeObjectURL(link.href),1000);
};
