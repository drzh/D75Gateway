
'use strict';const $=id=>document.getElementById(id);
// Browser storage stages a choice made before authentication. The server is
// authoritative once authenticated; old poll replies cannot undo a new choice.
const languageKey='d75.pending-ui-language';
function validLanguage(value){return value==='zh_CN'||value==='en_US'}
function pendingPreference(){try{const v=localStorage.getItem(languageKey);return validLanguage(v)?v:null}catch(_){return null}}
function initialLanguage(){const v=pendingPreference()||document.documentElement.dataset.uiLanguage;return validLanguage(v)?v:'zh_CN'}
let languagePending=pendingPreference(),languageBusy=false,languageRevision=0;
function stageLanguage(value){languagePending=value;try{if(value)localStorage.setItem(languageKey,value);else localStorage.removeItem(languageKey)}catch(_){}}
function chooseLanguage(value){
    if(!validLanguage(value))return;
    const changed=lang!==value;
    lang=value;languageRevision++;stageLanguage(value);translate();
    if(changed&&status){if(typeof drawOverrides==='function')drawOverrides();if($('refRows').children.length)searchRefs()}
    if(token&&status)persistLanguage();
}
async function persistLanguage(){
    if(languageBusy||!token||!status||!languagePending)return;
    languageBusy=true;const activeToken=token;
    try{
        while(token===activeToken&&languagePending){
            const chosen=languagePending, revision=languageRevision;
            try{
                const result=await api('/api/settings',{ui_language:chosen});
                if(token!==activeToken)return;
                const confirmed=result.settings?.ui_language;
                if(validLanguage(confirmed)&&status){status.settings={...status.settings,ui_language:confirmed};cfg=status.settings;lastCfg=''}
                if(revision!==languageRevision)continue;
                stageLanguage(null);
                if(validLanguage(confirmed))lang=confirmed;
                translate();
                notice(t(result.saved===true&&confirmed===chosen?'languageSaved':'languageNotSaved'));
            }catch(e){
                if(token!==activeToken)return;
                if(revision!==languageRevision)continue;
                stageLanguage(null);
                if(validLanguage(cfg?.ui_language))lang=cfg.ui_language;
                translate();notice(t('languageNotSaved')+' · '+e.message);
            }
        }
    }finally{languageBusy=false;refresh()}
}
let liveStale=false;let hostHoursEdited=false;let lang=initialLanguage(), token='', status=null, cfg=null, refreshing=false, lastCfg='';const t=k=>words[lang][k]||k;function text(id,value){$(id).textContent=value==null?'—':String(value)}function notice(s){text('message',s)}function translate(){document.documentElement.lang=lang==='zh_CN'?'zh-CN':'en';document.querySelectorAll('[data-t]').forEach(el=>el.textContent=t(el.dataset.t));document.querySelectorAll('[data-p]').forEach(el=>el.placeholder=t(el.dataset.p));if(typeof updateDensityLabel==='function')updateDensityLabel();if(typeof translateReflectorPickers==='function')translateReflectorPickers();document.querySelectorAll('[data-lang]').forEach(el=>el.setAttribute('aria-pressed',String(el.dataset.lang===lang)));$('token').placeholder=t('accessToken');if(status)render(status,false)}
async function api(path,body){const opt={headers:{Authorization:'Bearer '+token},cache:'no-store'};if(body!==undefined){opt.method='POST';opt.headers['Content-Type']='application/json';opt.body=JSON.stringify(body)}const res=await fetch(path,opt);if(res.status===401){signout();throw Error(t('authTitle'))}const data=await res.json();if(!res.ok)throw Error(data.error||String(res.status));return data}
function item(container,content,actions=[]){const r=document.createElement('div');r.className='row';const s=document.createElement('span');s.className='grow';s.textContent=content;r.append(s);for(const [caption,fn] of actions){const b=document.createElement('button');b.textContent=caption;b.onclick=fn;r.append(b)}container.append(r)}
function date(sec){return new Date(sec*1000).toLocaleString(lang==='zh_CN'?'zh-CN':'en-US')}
// Snapshot only: never infer a remote correspondent from a CQ group TX.
function renderCurrentStation(d, stale=false){
    const station=!stale&&d?.bluetooth&&d?.current_station;
    const active=station&&['RX','TX'].includes(station.direction)&&station.direction.toLowerCase()===d.activity;
    const mode=active?station.direction.toLowerCase():stale?'stale':d?.activity==='local'?'local':'idle';
    $('talkMode').dataset.mode=mode;
    text('talkMode',mode==='stale'?t('talkStale'):mode==='local'?t('talkLocal'):mode==='idle'?t('quiet'):mode.toUpperCase()+' · '+t(mode));
    text('talkCall',active?(station.callsign||'—'):'—');text('talkSuffix',active?station.suffix:'');
    text('talkTarget',active?[station.reflector,station.protocol?.toUpperCase()].filter(Boolean).join(' · '):'—');
    text('talkDestination',active?(station.destination||'—'):'—');
    text('talkStarted',active?date(station.started_at):'—');
    const elapsed=active?Math.max(0,Math.floor(station.elapsed_seconds||0)):0;
    text('talkDuration',active?Math.floor(elapsed/60)+':'+String(elapsed%60).padStart(2,'0'):'—');
    text('talkFrames',active?station.voice_frames:'—');
    text('talkRouting',active?'RPT1: '+station.rpt1+' · RPT2: '+station.rpt2:'');
    const last=d?.heard?.[0];text('talkLast',last?t('talkLast')+': '+last.callsign+' · '+last.target+' · '+date(last.time):'');
}
function render(d,update=true){status=d;renderCurrentStation(d,liveStale);cfg=d.settings;if(update){const sig=JSON.stringify(cfg);if(sig!==lastCfg){lastCfg=sig;if(!languagePending&&validLanguage(cfg.ui_language))lang=cfg.ui_language;$('voice').value=cfg.voice_language;$('mode').value=cfg.voice_mode;translate()}}text('bt',t(d.bluetooth?'connected':'disconnected'));text('target',d.target);text('protocol',d.protocol||'—');text('net',t(d.link_state));text('desired',t('desired')+': '+(d.desired||'—'));text('activity',t(d.activity==='idle'?'quiet':d.activity));text('access',t(d.tx_allowed?'txAllowed':'rxOnly'));text('pending',t('pending')+': '+d.pending);text('meta',d.callsign+' · '+t('uptime')+': '+d.uptime+(d.state_dirty?' · '+t('dirty'):''));text('effective',t('effective')+': '+(!d.available_voices.length?t('noVoice'):cfg.voice_mode==='off'?t('off'):d.effective_voice)+(d.available_voices.length&&cfg.voice_mode!=='off'&&cfg.voice_language!==d.effective_voice?' · '+t('fallback'):''));text('saved',t(d.settings_saved===true?'saved':d.settings_saved===false?'unsaved':'ram'));$('info').disabled=!d.bluetooth||!d.available_voices.length;$('preview').disabled=!d.bluetooth||!d.available_voices.length;const hu=d.host_update||{};$('hostrefresh').disabled=!hu.enabled||hu.running;$('hosthours').disabled=!hu.enabled;$('hostschedule').disabled=!hu.enabled;if(document.activeElement!==$('hosthours')&&!hostHoursEdited)$('hosthours').value=hu.hours??0;const schedule=!hu.enabled?t('hostDisabled'):hu.periodic?t('hostPeriodic')+' '+hu.hours+' h':t('hostManual');text('hoststatus',t('hostCount')+': '+d.host_count+' · '+schedule+(hu.running?' · '+t('hostUpdating'):'')+(hu.error?' · '+t('hostError')+': '+hu.error:''));text('hostcounts',Object.entries(d.host_counts||{}).map(([k,v])=>k+': '+v).join(' · '));const details=Object.entries(hu.summary||{}).map(([k,v])=>k+': '+v.records+' · '+t('hostSource')+': '+(v.source||'—'));text('hostdetails',(hu.last?t('hostLast')+': '+date(hu.last):t('hostNotYet'))+(details.length?' · '+details.join(' | '):''));text('version','v'+d.version);renderHistoryStatus(d.history||{});if(typeof renderFavorites==='function')renderFavorites();const h=$('heard');h.replaceChildren();for(const x of d.heard)item(h,x.callsign+' · '+x.target+' · '+date(x.time));if(!d.heard.length)item(h,t('empty'));text('logs',d.logs.slice(-80).reverse().map(x=>date(x.time)+' '+x.message).join('\n'));if(typeof renderManagement==='function')renderManagement(d);if(typeof renderOperations==='function')renderOperations(d);if(typeof syncReflectorPickers==='function')syncReflectorPickers(d)}
async function refresh(){if(!token||refreshing||favoriteBusy||languageBusy)return;refreshing=true;const activeToken=token, revision=favoriteRevision, languageSnapshot=languageRevision;try{const d=await api('/api/status');if(!token||token!==activeToken||revision!==favoriteRevision||languageSnapshot!==languageRevision)return;$('auth').classList.add('hidden');$('app').classList.remove('hidden');liveStale=false;render(d);if(languagePending)persistLanguage();if(d.history&&d.history.available&&Date.now()-historyUpdated>10000)refreshHistory()}catch(e){if(token){liveStale=true;renderCurrentStation(status,true);notice(e.message||t('offline'))}}finally{refreshing=false}}
function signout(){languageRevision++;stageLanguage(null);if(typeof qualitySeries!=='undefined')qualitySeries.clear();if(typeof closeReflectorPickers==='function')closeReflectorPickers();if(typeof resetFavorites==='function')resetFavorites();if(typeof clearOperations==='function')clearOperations();historySerial++;historyBusy=false;historyUpdated=0;historyOffset=0;historyData=null;for(const id of ['qRows','qStats','qHeard','qLinks'])$(id).replaceChildren();token='';sessionStorage.removeItem('d75token');status=null;cfg=null;lastCfg='';$('app').classList.add('hidden');$('auth').classList.remove('hidden');$('token').value=''}
async function settings(obj){try{const d=await api('/api/settings',obj);lastCfg='';notice(t('settingsChanged')+(d.saved===false?' · '+t('unsaved'):''));await refresh()}catch(e){notice(e.message)}}
function target(v){return v.trim().toUpperCase()}function valid(v){return /^(REF|XRF|DCS|XLX)[0-9]{3}[A-Z]$/.test(v)}
async function command(action,v){if(action==='link'&&!valid(v)){notice(t('bad'));return}try{await submitTask('/api/command',action==='link'?{action,target:v}:{action})}catch(e){notice(e.message)}}
$('login').onclick=()=>{token=$('token').value.trim();if(!token)return;sessionStorage.setItem('d75token',token);$('token').value='';refresh()};$('token').onkeydown=e=>{if(e.key==='Enter')$('login').click()};$('logout').onclick=signout;document.querySelectorAll('[data-lang]').forEach(el=>el.onclick=()=>chooseLanguage(el.dataset.lang));$('link').onclick=()=>command('link',target($('dest').value));$('unlink').onclick=()=>command('unlink');$('info').onclick=()=>command('info');$('save').onclick=()=>settings({voice_language:$('voice').value,voice_mode:$('mode').value});$('preview').onclick=async()=>{const mode=$('mode').value;if(mode==='off'){notice(t('previewOff'));return}try{await submitTask('/api/command',{action:'preview',voice_language:$('voice').value,voice_mode:mode})}catch(e){notice(e.message)}};$('hosthours').oninput=()=>{hostHoursEdited=true};$('hostschedule').onclick=async()=>{const h=$('hosthours');if(!h.value||!h.checkValidity())return;try{await submitTask('/api/command',{action:'hosts_schedule',hours:Number(h.value)});hostHoursEdited=false}catch(e){notice(e.message)}};$('hostrefresh').onclick=async()=>{try{await submitTask('/api/command',{action:'hosts_update'})}catch(e){notice(e.message)}};
let historyOffset=0,historyUpdated=0,historySerial=0,historyData=null,historyBusy=false;const historyLimit=50;
const reasonLabels={end:'historyEnd',timeout:'historyTimeout',link_lost:'historyLost',lost:'historyLost',interrupted:'historyInterrupted',disconnected:'historyDisconnected',time_limit:'historyLimit',radio_lost:'historyRadioLost',radio_error:'historyRadioError',overrun:'historyOverrun',read_only:'historyReadOnly',unlinked:'historyUnlinked',linked:'historyLinked',refused:'historyRefused'};
function historyReason(reason){return t(reasonLabels[reason]||reason)}
function renderHistoryStatus(h){const ready=!!h.available;text('historyStatus',ready?t('historyReady')+' · '+t('historyRetention')+': '+(h.retention_days||t('historyUnlimited'))+' · '+t('historyDropped')+': '+(h.dropped??'N/A')+(h.error?' · '+h.error:''):t('historyDisabled')+(h.error?' · '+h.error:''));for(const id of ['qSearch','qCsv','qJson','qAdif','qCall','qTarget','qDirection','qFrom','qTo'])$(id).disabled=!ready;$('qPrev').disabled=!ready||historyOffset===0;$('qNext').disabled=!ready||!historyData||!historyData.page.has_more;if(historyData)renderHistoryData(historyData);}
function historyFilters(){const q=new URLSearchParams();const values={callsign:$('qCall').value.trim().toUpperCase(),target:$('qTarget').value.trim().toUpperCase(),direction:$('qDirection').value};for(const [key,value] of Object.entries(values))if(value)q.set(key,value);if($('qFrom').value)q.set('from',new Date($('qFrom').value+'T00:00:00').getTime()/1000);if($('qTo').value){const end=new Date($('qTo').value+'T00:00:00');end.setDate(end.getDate()+1);q.set('to',end.getTime()/1000)}return q;}
function tableRow(body,values){const row=document.createElement('tr');for(const v of values){const td=document.createElement('td');td.textContent=String(v);row.append(td)}body.append(row)}
function renderHistoryData(data){const body=$('qRows');body.replaceChildren();for(const x of data.page.rows)tableRow(body,[date(x.started_at),x.callsign,x.direction,x.target+' / '+x.protocol,Number(x.duration_seconds).toFixed(2),x.voice_frames,historyReason(x.reason)]);if(!data.page.rows.length)tableRow(body,[t('empty')]);text('qPage',t('historyRows')+' '+(data.page.rows.length?data.page.offset+1:0)+'–'+(data.page.offset+data.page.rows.length));const stats=$('qStats');stats.replaceChildren();for(const days of ['1','7','30']){const w=data.stats.windows[days];tableRow(stats,[days+' '+t('historyDays'),w.RX.transmissions+' '+t('historyStreams')+' / '+w.RX.duration_seconds.toFixed(1)+' s',w.TX.transmissions+' '+t('historyStreams')+' / '+w.TX.duration_seconds.toFixed(1)+' s'])}for(const [id,rows,format] of [['qHeard',data.heard.rows,x=>x.callsign+' · '+x.target+' · '+date(x.started_at)],['qLinks',data.links.rows,x=>historyReason(x.event)+' · '+x.target+' · '+date(x.time)]]){const el=$(id);el.replaceChildren();for(const x of rows)item(el,format(x));if(!rows.length)item(el,t('empty'))}const available=!!(status&&status.history&&status.history.available);$('qPrev').disabled=!available||historyOffset===0;$('qNext').disabled=!available||!data.page.has_more;}
async function refreshHistory(force=false){if(!token||!status||!status.history||!status.history.available||historyBusy&&!force)return;const seq=++historySerial;const currentToken=token;historyBusy=true;historyUpdated=Date.now();try{const q=historyFilters();const paged=new URLSearchParams(q);paged.set('limit',historyLimit);paged.set('offset',historyOffset);const h=new URLSearchParams(q);h.delete('direction');h.set('limit',25);const l=new URLSearchParams(q);l.delete('callsign');l.delete('direction');l.set('limit',25);const [page,stats,heard,links]=await Promise.all([api('/api/history?'+paged),api('/api/history/stats?'+q),api('/api/history/last-heard?'+h),api('/api/history/links?'+l)]);if(seq!==historySerial||token!==currentToken)return;historyData={page,stats,heard,links};renderHistoryData(historyData)}catch(e){if(token===currentToken&&seq===historySerial)notice(e.message)}finally{if(seq===historySerial)historyBusy=false}}
async function exportHistory(format){if(!token)return;const currentToken=token;try{const q=historyFilters();q.set('format',format);const res=await fetch('/api/history/export?'+q,{headers:{Authorization:'Bearer '+token},cache:'no-store'});if(res.status===401){signout();throw Error(t('authTitle'))}if(!res.ok){const err=await res.json();throw Error(err.error||String(res.status))}const blob=await res.blob();if(!token||token!==currentToken)return;const url=URL.createObjectURL(blob);const a=document.createElement('a');a.href=url;a.download='d75gateway-history.'+format;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);if(res.headers.get('X-History-Truncated')==='true')notice(t('historyExportLimit'))}catch(e){notice(e.message)}}
$('qSearch').onclick=()=>{historyOffset=0;refreshHistory(true)};$('qPrev').onclick=()=>{historyOffset=Math.max(0,historyOffset-historyLimit);refreshHistory(true)};$('qNext').onclick=()=>{historyOffset+=historyLimit;refreshHistory(true)};$('qCsv').onclick=()=>exportHistory('csv');$('qJson').onclick=()=>exportHistory('json');$('qAdif').onclick=()=>exportHistory('adi');
// Initialization is performed by management.js after both inline assets load.
