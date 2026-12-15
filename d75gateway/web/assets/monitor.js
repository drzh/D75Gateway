// Stable selectors are independent of localization, density and page order.
for (const el of document.querySelectorAll('[id]')) {
    el.dataset.testid = ({
        'page-dashboard':'page-overview', nowTalking:'now-talking', talkCall:'current-callsign',
        dest:'reflector-input', link:'link-button', unlink:'unlink-button',
        rxToggle:'rx-monitor', rxVolume:'rx-volume', demoBar:'demo-banner'
    })[el.id] || el.id;
}
let contextRX=null, gainRX=null, untilRX=0, epochRX=0, streamRX=-1, busyRX=false;
const playingRX=new Set();
function flushRX(){
    for(const node of playingRX)node.stop();
    playingRX.clear(); untilRX=0;
}
function stopRX(){
    epochRX++;flushRX();
    if(contextRX)contextRX.close().catch(()=>{});
    contextRX=gainRX=null;
}
function displayRX(a){
    const zh=lang==='zh_CN', active=!!a?.enabled;
    $('rxToggle').textContent=(zh?'监听':'Monitor')+' '+(active?(zh?'开':'On'):(zh?'关':'Off'));
    $('rxToggle').disabled=busyRX||!a?.available;
    $('rxToggle').setAttribute('aria-pressed',String(active));
    if(document.activeElement!==$('rxVolume'))$('rxVolume').value=a?.volume??65;
    $('rxVolume').disabled=!a?.available;
    // Keep fixed geometry: full loader error is available as a tooltip and in logs.
    $('rxState').title=a?.decoder_error||'';
    $('rxToggle').title=a?.decoder_error||'';
    text('rxState',a?.failed?(zh?'解码或播放失败':'Audio error'):
        !a?.available?(zh?'解码器不可用':'No decoder'):
        a.tone?(zh?'模拟音':'Test tone'):a.native?'Android':(zh?'浏览器':'Browser'));
}
function renderMonitor(d){
    $('demoBar').hidden=!d.demo;
    document.documentElement.dataset.mode=d.demo?'demo':'live';
    document.documentElement.dataset.activity=d.activity||'idle';
    if(d.demo){
        text('demoLabel',lang==='zh_CN'?'演示 · 无射频':'DEMO · No RF');
        if(!$('demoScene').options.length){
            api('/api/demo/v1/scenarios').then(r=>{
                $('demoScene').replaceChildren(...r.scenarios.map(s=>new Option(s,s)));
            }).catch(e=>notice(e.message));
        }
    }
    if(!busyRX)displayRX(d.audio);
    if(!busyRX&&!d.audio?.enabled&&contextRX)stopRX();
}
$('demoRun').onclick=async()=>{
    try{const name=$('demoScene').value;
        await api('/api/demo/v1/scenario',{name});
        configEdited=false;configSignature='';showPage(name==='first-setup'?'settings':'dashboard');await refresh()}
    catch(e){notice(e.message)}
};
async function pullRX(epoch){
    if(epoch!==epochRX||!contextRX||!token)return;
    try{
        const a=await api('/api/audio/read',{});
        if(epoch!==epochRX)return;
        if(!a.enabled){stopRX();displayRX(a);return}
        if(streamRX!==a.generation){flushRX();streamRX=a.generation}
        if(a.pcm){
            const bytes=Uint8Array.from(atob(a.pcm),c=>c.charCodeAt(0));
            const view=new DataView(bytes.buffer);
            const buffer=contextRX.createBuffer(1,bytes.length/2,8000);
            const samples=buffer.getChannelData(0);
            for(let i=0;i<samples.length;i++)samples[i]=view.getInt16(i*2,true)/32768;
            const now=contextRX.currentTime;
            if(untilRX>now+.24)flushRX();
            const node=contextRX.createBufferSource();
            node.buffer=buffer;node.connect(gainRX);playingRX.add(node);
            node.onended=()=>playingRX.delete(node);
            untilRX=untilRX>now?untilRX:now+.055;
            node.start(untilRX);untilRX+=buffer.duration;
        }
        setTimeout(()=>pullRX(epoch),55);
    }catch(e){if(epoch===epochRX){stopRX();notice(e.message)}}
}
$('rxToggle').onclick=async()=>{
    const enabled=$('rxToggle').getAttribute('aria-pressed')!=='true';
    busyRX=true;$('rxToggle').disabled=true;stopRX();
    const epoch=epochRX;
    try{
        if(enabled&&!status.audio.native){
            contextRX=new AudioContext();gainRX=contextRX.createGain();
            gainRX.connect(contextRX.destination);gainRX.gain.value=Number($('rxVolume').value)/100;
            await contextRX.resume();
        }
        const a=await api('/api/audio/control',{enabled});
        if(epoch!==epochRX)return;
        status.audio=a;
        if(enabled&&!a.native)pullRX(epoch);
    }catch(e){stopRX();notice(e.message)}
    finally{busyRX=false;displayRX(status?.audio)}
};
$('rxVolume').oninput=()=>{if(gainRX)gainRX.gain.value=Number($('rxVolume').value)/100};
$('rxVolume').onchange=()=>api('/api/audio/control',{volume:Number($('rxVolume').value)}).catch(e=>notice(e.message));
window.addEventListener('pagehide',stopRX);
