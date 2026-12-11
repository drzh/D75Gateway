/* Browser-local quality samples and strictly allowlisted diagnostic export. */
const GatewayDiagnostics=(()=>{
    'use strict';
    const networkKeys=['rx_frames','accepted_frames','tx_frames','played_frames','missing_frames','duplicate_candidates','ambiguous_sequence_frames','estimated_loss_pct','jitter_ms','frame_interval_ms','keepalive_rtt_ms','buffer_depth','peak_buffer_depth','overruns','underruns','bluetooth_reconnects','reflector_relinks','bluetooth_uptime','reflector_uptime'];
    const systemKeys=['system_cpu_pct','process_cpu_pct','process_memory','memory_total','memory_used','cpu_temperature_c','disk_free','history_bytes','application_uptime'];
    const number=v=>typeof v==='number'&&Number.isFinite(v)?v:null;
    const pick=(obj,keys)=>Object.fromEntries(keys.map(k=>[k,number(obj?.[k])]));
    const allowed=(value,values)=>values.includes(value)?value:null;
    function report(s,samples){
        // No free-form text: no callsigns, targets, MACs, paths, host addresses,
        // settings, logs, task details, credentials or historic radio records.
        return {schema:1,version:typeof s.version==='string'&&/^\d+\.\d+\.\d+$/.test(s.version)?s.version:null,
            phase:allowed(s.managed?.phase,['stopped','starting','running','stopping']),
            bluetooth_connected:typeof s.bluetooth==='boolean'?s.bluetooth:null,
            link_state:allowed(s.link_state,['idle','resolving','waiting','connecting','authenticating','rw','ro','refused','offline','retry','linked','disconnected']),
            activity:allowed(s.activity,['idle','rx','tx','echo','playback','RX','TX']),
            host_count:number(s.host_count),uptime_seconds:number(s.uptime),
            system:{os:allowed(s.system?.os,['Windows','Linux','Darwin','FreeBSD']),...pick(s.system,systemKeys)},
            network:pick(s.network_metrics,networkKeys),
            quality_samples:samples.slice(-60).map(x=>pick(x,['elapsed','buffer_depth','jitter_ms','frame_interval_ms','overruns']))};
    }
    function series(){
        let items=[],last=0,origin=null,lastUptime=null,lastEpoch=null;
        function clear(){items=[];last=0;origin=null;lastUptime=null;lastEpoch=null;}
        function add(s,now){
            const uptime=number(s.uptime), phase=s.managed?.phase, m=s.network_metrics||{};
            if((phase&&phase!=='running')||!Object.keys(m).length){clear();return;}
            if((lastUptime!==null&&uptime!==null&&uptime<lastUptime)||(lastEpoch!==null&&s.task_epoch!==lastEpoch))clear();
            if(origin===null)origin=now;
            lastUptime=uptime;lastEpoch=s.task_epoch;
            if(items.length&&now-last<1900)return;
            last=now;items.push({elapsed:Math.round((now-origin)/1000),...pick(m,['buffer_depth','jitter_ms','frame_interval_ms','overruns'])});
            if(items.length>60)items.shift();
        }
        return {add,clear,values:()=>items.slice()};
    }
    function drawChart(el,samples,key){
        el.replaceChildren();const values=samples.map(x=>x[key]).filter(x=>x!==null);
        if(values.length<2){el.textContent='N/A';return;}
        const ns='http://www.w3.org/2000/svg',svg=document.createElementNS(ns,'svg');svg.setAttribute('viewBox','0 0 320 70');svg.setAttribute('aria-hidden','true');
        const max=Math.max(1,...values),start=samples[0].elapsed,span=Math.max(1,samples[samples.length-1].elapsed-start);
        let d='',open=false;for(const x of samples){if(x[key]===null){open=false;continue;}d+=(open?' L':' M')+(5+310*(x.elapsed-start)/span)+' '+(65-60*x[key]/max);open=true;}
        const path=document.createElementNS(ns,'path');path.setAttribute('d',d);path.setAttribute('fill','none');path.setAttribute('stroke','currentColor');path.setAttribute('stroke-width','1.7');svg.append(path);el.append(svg);
        const label=document.createElement('small');label.textContent='0 – '+max.toFixed(key==='buffer_depth'?0:1)+(key==='jitter_ms'?' ms':'');el.append(label);
    }
    return {report,series,drawChart};
})();
if(typeof module!=='undefined'&&module.exports)module.exports=GatewayDiagnostics;
