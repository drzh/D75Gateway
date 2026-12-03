/* Browser-local display preferences; the ordered favorites array is server-owned. */
function displayPreference(key, fallback, allowed) {
    try { const value = localStorage.getItem('d75.' + key); return allowed.includes(value) ? value : fallback; }
    catch (_) { return fallback; }
}
function storeDisplayPreference(key, value) {
    try { localStorage.setItem('d75.' + key, value); } catch (_) { /* Private browsing may disable storage. */ }
}
function updateDensityLabel() { $('density').setAttribute('aria-label', t('density')); }
function applyDensity(value) {
    document.documentElement.dataset.density = value;
    $('density').value = value;
    storeDisplayPreference('density', value);
}
applyDensity(displayPreference('density', 'compact', ['compact', 'comfortable']));
$('density').onchange = () => applyDensity($('density').value);
$('favSort').value = displayPreference('favoriteSort', 'manual', ['manual', 'asc', 'desc', 'recent', 'usage', 'protocol']);
let favoriteBusy = false, favoriteRevision = 0, favoriteSignature = '', draggedFavorite = null, dragSnapshot = null;
const favoriteGroup = x => x.group || '';
const favoriteGroupValue = x => 'group:' + favoriteGroup(x);
function matchingGroup(x, group) { return group === 'all' || favoriteGroupValue(x) === group; }
function favoriteView(records, group, query, sort, recent, usage=new Map()) {
    const list = records.filter(x => matchingGroup(x, group) && [x.target, x.note, favoriteGroup(x)].join(' ').toUpperCase().includes(query.toUpperCase()));
    const byName = (a,b) => a.target.localeCompare(b.target);
    if (sort === 'asc' || sort === 'protocol') list.sort(byName);
    if (sort === 'desc') list.sort((a,b) => byName(b,a));
    if (sort === 'recent') list.sort((a,b) => (recent.get(b.target)||0)-(recent.get(a.target)||0));
    if (sort === 'usage') list.sort((a,b) => (usage.get(b.target)||0)-(usage.get(a.target)||0));
    return list;
}
// Reorder only the selected group's slots; do not alter group membership or other groups.
function moveFavorite(records, group, from, to) {
    const visible = records.filter(x => matchingGroup(x, group));
    const index = visible.findIndex(x => x.target === from);
    if (index < 0 || !Number.isInteger(to) || to < 0 || to >= visible.length || index === to) return records;
    const [entry] = visible.splice(index, 1);
    visible.splice(to, 0, entry);
    let n = 0;
    return records.map(x => matchingGroup(x, group) ? visible[n++] : x);
}
function upsertFavorite(records, entry) {
    return records.some(x => x.target === entry.target) ? records.map(x => x.target === entry.target ? entry : x) : [...records, entry];
}
function mergeFavorites(records, imported) {
    if (!Array.isArray(imported)) throw Error('Favorites must be an array');
    const seen = new Set();
    for (const x of imported) {
        if (!x || !valid(x.target) || seen.has(x.target)) throw Error('Invalid or duplicate favorite');
        seen.add(x.target);
    }
    // Imported file order is authoritative for its members; unrelated favorites retain relative order.
    return [...imported, ...records.filter(x => !seen.has(x.target))];
}
function resetFavorites() { favoriteRevision++; favoriteBusy = false; favoriteSignature = ''; draggedFavorite = null; dragSnapshot = null; }
async function saveFavorites(records, focusTarget, focusAction) {
    if (!cfg || !token || !favoriteEditingAllowed()) return;
    const expected = cfg.favorites;
    if (JSON.stringify(records) === JSON.stringify(expected)) return;
    const activeToken = token;
    favoriteBusy = true; const operationRevision = ++favoriteRevision; renderFavorites(true);
    notice(t('savingFavorites'));
    try {
        const result = await api('/api/settings', {favorites: records, favorites_expected: expected});
        if (!token || token !== activeToken || operationRevision !== favoriteRevision) return;
        cfg = result.settings;
        if (status) { status.settings = cfg; status.settings_saved = result.saved; }
        lastCfg = ''; // Let the next snapshot synchronize other settings too.
        notice(t('settingsChanged') + (result.saved === false ? ' · ' + t('unsaved') : result.saved == null ? ' · ' + t('ram') : ''));
    } catch (e) { if (token === activeToken && operationRevision === favoriteRevision) notice(e.message === 'Favorites changed; refresh and try again' ? t('favoritesConflict') : e.message); }
    finally {
        if (token === activeToken && operationRevision === favoriteRevision) {
            favoriteBusy = false; favoriteRevision++; renderFavorites(true);
            if (focusTarget && focusAction) {
                const row = Array.from($('favs').children).find(x => x.dataset.target === focusTarget);
                const btn = row && row.querySelector('[data-move="' + focusAction + '"]');
                if (btn && !btn.disabled) btn.focus(); else if (row) row.focus();
            }
            refresh();
            fetchRecent();
        }
    }
}
function favoriteEditingAllowed() { return !favoriteBusy && (!status?.managed || (status.managed.configured && ['stopped','running'].includes(status.managed.phase))); }
function requestMove(from, to, action) {
    if (!cfg || !favoriteEditingAllowed() || $('favSort').value !== 'manual' || $('favSearch').value.trim()) return;
    const records = moveFavorite(cfg.favorites, $('favGroupFilter').value, from, to);
    saveFavorites(records, from, action);
}
function favoriteButton(label, action, disabled=false, caption=label, move=null) {
    const b = document.createElement('button'); b.type='button'; b.textContent=caption;
    b.title=label; b.setAttribute('aria-label', label); b.disabled=disabled; b.onclick=action;
    if (move) { b.dataset.move=move; b.className='move-button'; }
    return b;
}
function renderFavorites(force=false) {
    if (!cfg || draggedFavorite) return; // Preserve the actual drag source across status polls.
    const groupEl = $('favGroupFilter'), previous = groupEl.value || 'all';
    const groups = [...new Set(cfg.favorites.map(favoriteGroup))].sort((a,b)=>a.localeCompare(b));
    const selected = groups.some(g=>'group:'+g===previous) ? previous : 'all';
    const recent = new Map();
    for (const r of [...(status?.recent_links || []), ...recentData, ...favoriteActivity]) recent.set(r.target, Math.max(recent.get(r.target)||0,r.time));
    const usage = new Map(favoriteActivity.map(r=>[r.target,r.count]));
    const editable = favoriteEditingAllowed();
    const sort = $('favSort').value, q = $('favSearch').value.trim();
    const signature = JSON.stringify([cfg.favorites, selected, q, sort, sort==='recent'?[...recent]:[], sort==='usage'?[...usage]:[], lang, editable]);
    if (!force && signature === favoriteSignature) return;
    favoriteSignature = signature;
    groupEl.replaceChildren();
    const option=(value,label)=>{const o=document.createElement('option');o.value=value;o.textContent=label;groupEl.append(o)};
    option('all',t('allGroups')); for (const g of groups) option('group:'+g,g||t('ungrouped'));
    groupEl.value=selected;
    $('favSort').disabled=favoriteBusy; groupEl.disabled=favoriteBusy;
    $('add').disabled=!editable; $('importFavs').disabled=!editable;
    const manual = sort === 'manual' && !q;
    $('favOrderHelp').classList.toggle('hidden', sort !== 'manual');
    const list = favoriteView(cfg.favorites, selected, q, sort, recent, usage);
    const el = $('favs'); el.replaceChildren();
    list.forEach((x,i)=>{
        const row=document.createElement('div');row.className='row favorite-row';row.dataset.target=x.target;row.tabIndex=-1;
        if(manual){
            const handle=document.createElement('span');handle.className='favorite-grip';handle.textContent='⋮⋮';handle.title=t('dragFavorite');handle.setAttribute('aria-hidden','true');handle.draggable=editable;row.append(handle);
            handle.ondragstart=e=>{if(!editable){e.preventDefault();return}draggedFavorite=x.target;dragSnapshot=JSON.stringify([cfg.favorites,$('favGroupFilter').value]);e.dataTransfer.effectAllowed='move';e.dataTransfer.setData('text/plain',x.target);row.classList.add('dragging')};
            handle.ondragend=()=>{draggedFavorite=null;dragSnapshot=null;renderFavorites(true)};
            row.ondragover=e=>{if(draggedFavorite){e.preventDefault();e.dataTransfer.dropEffect='move';row.classList.add('drop-target')}};
            row.ondragleave=()=>row.classList.remove('drop-target');
            row.ondrop=e=>{if(!draggedFavorite)return;e.preventDefault();const from=draggedFavorite;const unchanged=dragSnapshot===JSON.stringify([cfg.favorites,$('favGroupFilter').value]);draggedFavorite=null;dragSnapshot=null;if(unchanged)requestMove(from,i,'up');else notice(t('favoritesConflict'));renderFavorites(true)};
        }
        const label=document.createElement('span');label.className='grow favorite-label';label.textContent=[x.target,x.group,x.note].filter(Boolean).join(' · ');row.append(label);
        const controls=document.createElement('div');controls.className='favorite-actions';
        if(manual){
            for(const [action,labelKey,symbol,to,edge] of [['top','moveTop','⇈',0,i===0],['up','moveUp','↑',i-1,i===0],['down','moveDown','↓',i+1,i===list.length-1],['bottom','moveBottom','⇊',list.length-1,i===list.length-1]]){
                controls.append(favoriteButton(t(labelKey)+' '+x.target,()=>requestMove(x.target,to,action),!editable||edge,symbol,action));
            }
        }
        controls.append(favoriteButton(t('link')+' '+x.target,()=>command('link',x.target),false,t('link')),
            favoriteButton(t('editFavorite')+' '+x.target,()=>{$('favtarget').value=x.target;$('note').value=x.note;$('favgroup').value=x.group||'';$('note').focus()},!editable,t('editFavorite')),
            favoriteButton(t('remove')+' '+x.target,()=>saveFavorites(cfg.favorites.filter(y=>y.target!==x.target)),!editable,t('remove')));
        row.append(controls);el.append(row);
    });
    if(!list.length)item(el,t('empty'));
}
$('favSearch').oninput=()=>renderFavorites(true);
$('favGroupFilter').onchange=()=>renderFavorites(true);
$('favSort').onchange=()=>{storeDisplayPreference('favoriteSort',$('favSort').value);renderFavorites(true)};
$('add').onclick=()=>{if(!cfg)return;const v=target($('favtarget').value);if(!valid(v)){notice(t('bad'));return}saveFavorites(upsertFavorite(cfg.favorites,{target:v,note:$('note').value.trim(),group:$('favgroup').value.trim()}))};
$('exportFavs').onclick=()=>cfg&&downloadJson('d75gateway-favorites.json',cfg.favorites);
$('importFavs').onclick=()=>$('favFile').click();
$('favFile').onchange=async()=>{try{const records=await readJson($('favFile'));if(records!==null&&cfg)await saveFavorites(mergeFavorites(cfg.favorites,records))}catch(e){notice(e.message)}finally{$('favFile').value=''}};
