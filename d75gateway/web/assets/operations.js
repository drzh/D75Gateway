/* Independent management task notifications and reflector catalog tools. */
const terminalTask=s=>['completed','failed','cancelled','timeout'].includes(s);
let taskEpoch=null, taskRows=new Map(), dismissedTasks=new Set(), overrideData={}, overrideSignature='', recentData=[], favoriteActivity=[], recentFetched=0, refOffset=0, refSerial=0, refTimer=null;
function taskName(action){return words[lang]['task_'+action]||t(action)}
// Task summary occupies a single reserved row. Details never participate in page flow.
let taskDrawSignature='';
function toggleTaskPopup(open,returnFocus=false){
    $('taskToggle').setAttribute('aria-expanded',String(open));
    $('taskPopup').classList.toggle('hidden',!open);text('taskChevron',open?'▴':'▾');
    if(!open&&returnFocus)$('taskToggle').focus();
}
$('taskToggle').onclick=()=>toggleTaskPopup($('taskToggle').getAttribute('aria-expanded')!=='true');
$('taskClose').onclick=()=>toggleTaskPopup(false,true);
document.addEventListener('pointerdown',e=>{if(!$('taskPanel').contains(e.target))toggleTaskPopup(false)});
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&$('taskToggle').getAttribute('aria-expanded')==='true'){e.preventDefault();toggleTaskPopup(false,true)}});
function drawTasks(){
    const now=Date.now(), rows=[...taskRows.values()].reverse().filter(row=>!dismissedTasks.has(row.id)&&!(row.state==='completed'&&now-row.finished>5000));
    const counts={queued:0,running:0,completed:0,issues:0};
    for(const row of rows)counts[row.state in counts?row.state:'issues']++;
    for(const [id,key] of [['countQueued','queued'],['countRunning','running'],['countCompleted','completed'],['countIssues','issues']]){
        text(id,t('taskCount_'+key)+' '+counts[key]);$(id).title=t('task_'+key)+' '+counts[key];
    }
    const sig=JSON.stringify([lang,rows.map(r=>[r.id,r.action,r.target,r.state,r.detail])]);
    if(sig===taskDrawSignature)return;taskDrawSignature=sig;
    const el=$('taskRows'),scroll=el.scrollTop,focused=document.activeElement?.dataset.taskId;
    el.replaceChildren();let restore=null;
    for(const row of rows){
        const line=document.createElement('div');line.className='row task-row task-'+row.state;
        const body=document.createElement('span');body.className='grow';body.textContent=taskName(row.action)+(row.target?' '+row.target:'')+' · '+t('task_'+row.state)+(row.detail?' — '+row.detail:'');line.append(body);
        if(terminalTask(row.state)){const b=document.createElement('button');b.textContent=t('taskDismiss');b.dataset.taskId=row.id;b.onclick=()=>{dismissedTasks.add(row.id);drawTasks()};line.append(b);if(focused===String(row.id))restore=b}
        el.append(line);
    }
    if(!rows.length)item(el,t('taskEmpty'));
    el.scrollTop=scroll;if(focused&&$('taskToggle').getAttribute('aria-expanded')==='true')(restore||$('taskClose')).focus({preventScroll:true});
}
function openDetails(title,body){text('detailsTitle',title);text('detailsText',body);const dialog=$('fullDetails');if(!dialog.open)dialog.showModal()}
$('messageDetails').onclick=()=>openDetails(t('showDetails'),$('message').textContent);
$('managedErrorDetails').onclick=()=>openDetails(t('showDetails'),$('managedError').textContent);
$('talkDetails').onclick=()=>openDetails(t('nowTalking'),[
    $('talkMode').textContent,t('talkSource')+': '+$('talkCall').textContent+' '+$('talkSuffix').textContent,
    t('reflector')+': '+$('talkTarget').textContent,t('talkDestination')+': '+$('talkDestination').textContent,
    t('talkDuration')+': '+$('talkDuration').textContent,t('talkStarted')+': '+$('talkStarted').textContent,
    t('qFrames')+': '+$('talkFrames').textContent,$('talkRouting').textContent,$('talkLast').textContent
].join('\n'));
function mergeTasks(d){if(taskEpoch&&d.task_epoch&&taskEpoch!==d.task_epoch){for(const row of taskRows.values())if(!terminalTask(row.state)){row.state='cancelled';row.detail=t('taskRestart');row.finished=Date.now()}}taskEpoch=d.task_epoch||taskEpoch;const ids=new Set();for(const row of d.tasks||[]){ids.add(row.id);const old=taskRows.get(row.id);if(old&&terminalTask(old.state)&&!terminalTask(row.state))continue;const finished=terminalTask(row.state)?(old?.finished||Date.now()):null;taskRows.set(row.id,{...row,finished});if(row.state==='completed'&&row.action.startsWith('host_')&&!old?.finished&&currentPage==='hosts')loadOverrides().catch(e=>notice(e.message))}for(const [id,row] of taskRows){if(!ids.has(id)&&!terminalTask(row.state)){row.missing=(row.missing||0)+1;if(row.missing>=3){row.state='cancelled';row.detail=t('task_unknown');row.finished=Date.now()}}if(!ids.has(id)&&terminalTask(row.state)&&Date.now()-(row.finished||0)>300000){taskRows.delete(id);dismissedTasks.delete(id)}}drawTasks()}
async function submitTask(path,body){const result=await api(path,body);if(result.task_id){if(!taskRows.has(result.task_id))taskRows.set(result.task_id,{id:result.task_id,action:body.action,target:body.target||body.name||null,state:result.queued?'queued':'running',detail:''});notice('');drawTasks()}else notice(t('queued'));await refresh();return result}
// In Android WebView, a native message port is transferred to this exact
// loopback origin. There is no global Java interface or arbitrary path API.
// Desktop browsers retain the normal Blob download path.
const androidDownloads=navigator.userAgent.includes('D75GatewayAndroid/');
let androidExportPort=null;
window.addEventListener('message',event=>{
    if(!androidDownloads||event.data!=='d75-export-channel-v1'||event.ports.length!==1)return;
    if(androidExportPort)androidExportPort.close();androidExportPort=event.ports[0];
    androidExportPort.onmessage=e=>notice(t('file_'+e.data));
});
async function downloadBlob(filename,blob){
    if(androidDownloads){
        if(!androidExportPort){notice(t('file_unavailable'));return false}
        if(blob.size>4*1024*1024){notice(t('file_too_large'));return false}
        try{androidExportPort.postMessage(JSON.stringify({name:filename,text:await blob.text()}));return true}catch(e){notice(t('file_failed'));return false}
    }
    const url=URL.createObjectURL(blob);const a=document.createElement('a');a.href=url;a.download=filename;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);return true;
}
function downloadJson(filename,data){return downloadBlob(filename,new Blob([JSON.stringify(data,null,2)+'\n'],{type:'application/json'}))}
async function readJson(el,limit=32768){const f=el.files[0];if(!f)return null;if(f.size>limit-100)throw Error('Import exceeds request limit');return JSON.parse(await f.text())}
for(const letter of 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'){const o=document.createElement('option');o.textContent=letter;o.value=letter;$('refModule').append(o)}
async function searchRefs(reset=false){if(!token)return;if(reset)refOffset=0;const serial=++refSerial;try{const params=new URLSearchParams({q:$('refSearch').value.trim(),protocol:$('refFilter').value,offset:refOffset});const r=await api('/api/hosts?'+params);if(serial!==refSerial||!token)return;const el=$('refRows');el.replaceChildren();for(const h of r.hosts){const selected=()=>h.name+$('refModule').value;item(el,h.name+' · '+h.protocol,[[t('link'),()=>command('link',selected())],['☆',()=>{const v=selected();if(cfg&&!cfg.favorites.some(x=>x.target===v))saveFavorites([...cfg.favorites,{target:v,note:''}])}]])}if(!r.hosts.length)item(el,t('empty'));text('refCount',r.total?(r.offset+1)+'–'+(r.offset+r.hosts.length)+' / '+r.total:'0');$('refPrev').disabled=r.offset===0;$('refNext').disabled=r.offset+r.hosts.length>=r.total}catch(e){notice(e.message)}}
$('refFind').onclick=()=>searchRefs(true);$('refSearch').oninput=()=>{clearTimeout(refTimer);refTimer=setTimeout(()=>searchRefs(true),200)};$('refFilter').onchange=()=>searchRefs(true);$('refPrev').onclick=()=>{refOffset=Math.max(0,refOffset-80);searchRefs()};$('refNext').onclick=()=>{refOffset+=80;searchRefs()};
function drawRecent(d){const m=new Map();for(const row of [...recentData,...(d.recent_links||[])])if(!m.has(row.target)||m.get(row.target).time<row.time)m.set(row.target,row);const rows=[...m.values()].sort((a,b)=>b.time-a.time).slice(0,20);const el=$('recentRows');el.replaceChildren();for(const row of rows)item(el,row.target+' · '+date(row.time),[[t('link'),()=>command('link',row.target)]]);if(!rows.length)item(el,t('empty'))}
async function fetchRecent(){if(!status?.history?.available){recentData=[];favoriteActivity=[];if(cfg)renderFavorites();return}try{const currentToken=token;const revision=favoriteRevision;const ids=(cfg?.favorites||[]).map(x=>x.target).join(',');const r=await api('/api/history/recent?'+new URLSearchParams({favorites:ids}));if(!token||token!==currentToken||revision!==favoriteRevision)return;recentData=r.rows;favoriteActivity=r.favorites||[];if(status){drawRecent(status);renderFavorites()}}catch(e){/* Live in-memory recent links remain available. */}}
function drawOverrides(){const el=$('overrideRows');el.replaceChildren();const edit=!!status?.host_update?.editable&&!status.host_update.running;for(const [name,r] of Object.entries(overrideData).sort()){const actions=[[t('editFavorite'),()=>{$('editHost').value=name;$('editAddress').value=r.address;$('editProtocol').value=r.protocol}]];if(edit)actions.push([t('remove'),async()=>{if(confirm(t('confirmDelete')))try{await submitTask('/api/command',{action:'host_delete',name})}catch(e){notice(e.message)}}]);item(el,name+' · '+r.protocol+' · '+r.address,actions)}if(!Object.keys(overrideData).length)item(el,t('empty'))}
async function loadOverrides(){const currentToken=token;const r=await api('/api/host-overrides');if(!token||token!==currentToken)return;overrideData=r.records;drawOverrides()}
$('loadHosts').onclick=()=>loadOverrides().catch(e=>notice(e.message));$('saveHost').onclick=async()=>{try{await submitTask('/api/command',{action:'host_set',name:target($('editHost').value),address:$('editAddress').value.trim(),protocol:$('editProtocol').value})}catch(e){notice(e.message)}};$('exportHosts').onclick=async()=>{try{await loadOverrides();downloadJson('d75gateway-host-overrides.json',overrideData)}catch(e){notice(e.message)}};$('importHosts').onclick=()=>$('hostFile').click();$('hostFile').onchange=async()=>{try{const records=await readJson($('hostFile'),262144);if(!records||typeof records!=='object'||Array.isArray(records))throw Error('Overrides must be an object');await submitTask('/api/command',{action:'host_import',records})}catch(e){notice(e.message)}finally{$('hostFile').value=''}};
function renderOperations(d){mergeTasks(d);drawRecent(d);if(Date.now()-recentFetched>15000){recentFetched=Date.now();fetchRecent()}const editable=!!d.host_update?.editable&&!d.host_update.running;for(const id of ['saveHost','importHosts','editHost','editAddress','editProtocol'])$(id).disabled=!editable;const signature=JSON.stringify([editable,d.host_update?.running,d.host_count,d.task_epoch,lang]);if(overrideSignature!==signature){overrideSignature=signature;drawOverrides();if(typeof currentPage!=='undefined'&&currentPage==='hosts')loadOverrides().catch(e=>notice(e.message))}}
function clearOperations(){taskRows.clear();dismissedTasks.clear();taskEpoch=null;recentData=[];favoriteActivity=[];recentFetched=0;overrideData={};overrideSignature='';refSerial++;toggleTaskPopup(false);drawTasks();$('refRows').replaceChildren();$('recentRows').replaceChildren();$('overrideRows').replaceChildren()}
