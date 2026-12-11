/* Editable, authenticated reflector picker. No selection sends a radio command. */
const ReflectorPicker = (() => {
    'use strict';
    const letters = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ';
    const normalize = value => String(value || '').trim().toUpperCase();
    const targetPattern = /^(REF|XRF|DCS|XLX)\d{3}[A-Z]$/;
    const namePattern = /^(REF|XRF|DCS|XLX)\d{3}$/;
    function queryParts(value) {
        const q = normalize(value);
        const match = q.match(/^((?:REF|XRF|DCS|XLX)?\d{3})([A-Z])$/);
        return { query:q, base:match ? match[1] : q, module:match ? match[2] : null };
    }
    function candidateRows(value, module, hosts, favorites, recent, offset=0) {
        const {base,module:typedModule} = queryParts(value);
        const selectedModule = typedModule || module;
        const rows = [], seen = new Set();
        const add = (target, source, detail) => {
            if (!targetPattern.test(target) || seen.has(target)) return;
            seen.add(target); rows.push({target,source,detail});
        };
        // Preserve the user's saved favorite order and exact module. Do not imply liveness.
        if (!offset) {
            for (const [source, entries] of [['comboFavorite', favorites], ['comboRecent', recent]]) {
                let count=0;
                for (const entry of entries) {
                    const v=normalize(entry.target);
                    if (!targetPattern.test(v) || !v.slice(0,6).includes(base) || (typedModule && !v.endsWith(typedModule)) || seen.has(v)) continue;
                    add(v,source,source==='comboFavorite' ? String(entry.note||'') : '');
                    if (++count>=12) break;
                }
            }
        }
        for (const host of hosts) {
            const name=normalize(host.name);
            if (namePattern.test(name) && name.includes(base)) add(name+selectedModule,'comboCatalog',String(host.protocol||''));
        }
        return rows;
    }
    function init(input, deps) {
        const el = (tag, className) => {const node=document.createElement(tag); if(className)node.className=className; return node;};
        const wrap=el('div','reflector-combo');
        input.before(wrap); wrap.append(input);
        input.classList.add('combo-input');
        input.setAttribute('role','combobox'); input.setAttribute('aria-autocomplete','list');
        input.setAttribute('aria-haspopup','listbox'); input.setAttribute('aria-expanded','false');
        input.setAttribute('autocomplete','off'); input.setAttribute('spellcheck','false');
        const toggle=el('button','combo-toggle'); toggle.type='button'; toggle.textContent='▾'; wrap.append(toggle);
        const popup=el('div','combo-popup hidden'), tools=el('div','combo-tools');
        const moduleLabel=el('label'), module=el('select'); module.id=input.id+'-module'; moduleLabel.htmlFor=module.id;
        for(const letter of letters){const o=el('option');o.value=letter;o.textContent=letter;module.append(o);}
        tools.append(moduleLabel,module);
        const list=el('div','combo-list');list.id=input.id+'-options';list.setAttribute('role','listbox');
        const info=el('div','combo-info');info.id=input.id+'-info';info.setAttribute('role','status');
        const pages=el('div','combo-pages'), prev=el('button'), next=el('button');prev.type=next.type='button';pages.append(prev,next);
        popup.append(tools,list,info,pages);wrap.append(popup);
        input.setAttribute('aria-controls',list.id);input.setAttribute('aria-describedby',info.id);toggle.setAttribute('aria-controls',list.id);toggle.setAttribute('aria-expanded','false');
        let choosing=false, opened=false, timer=null, serial=0, offset=0, total=0, rows=[], active=-1, loading=false, error=false, catalog=[], revision=null, shortcutSignature='';
        const translate=()=>{
            const t=deps.t;
            input.setAttribute('aria-label',t(input.id==='stationTarget'?'startupTarget':input.id==='favtarget'?'favorites':'comboInput'));
            toggle.setAttribute('aria-label',t('comboToggle'));toggle.title=t('comboToggle');
            list.setAttribute('aria-label',t('comboResults'));moduleLabel.textContent=t('module')+' · '+t('comboUnverified');
            prev.textContent=t('previousPage');next.textContent=t('nextPage');
            if(opened)draw();
        };
        function setActive(index, scroll=true) {
            active=index;
            for(const [i,node] of [...list.children].entries()){
                node.classList.toggle('active',i===index);node.setAttribute('aria-selected',String(i===index));
            }
            if(index>=0 && list.children[index]){
                input.setAttribute('aria-activedescendant',list.children[index].id);
                if(scroll)list.children[index].scrollIntoView({block:'nearest'});
            }else input.removeAttribute('aria-activedescendant');
        }
        function draw() {
            const t=deps.t;
            const old=rows[active]?.target;
            const shortcuts=deps.shortcuts();
            rows=candidateRows(input.value,module.value,catalog,shortcuts.favorites,shortcuts.recent,offset);
            list.replaceChildren();
            rows.forEach((row,i)=>{
                const option=el('div','combo-option');option.id=list.id+'-'+i;option.setAttribute('role','option');option.setAttribute('aria-selected','false');
                const name=el('strong');name.textContent=row.target;
                const detail=el('small');detail.textContent=t(row.source)+(row.detail?' · '+row.detail:'');
                option.append(name,detail);
                // Keep input focus on mouse selection, while click also works on touch.
                option.addEventListener('mousedown',e=>e.preventDefault());
                option.addEventListener('click',()=>choose(row.target));list.append(option);
            });
            setActive(old ? rows.findIndex(row=>row.target===old) : -1,false);
            const count=total ? (offset+1)+'–'+(offset+catalog.length)+' / '+total+' '+t('comboCatalog') : '';
            info.textContent=loading?t('comboLoading'):error?t('comboUnavailable'):(!rows.length?t('comboNoMatch'):count||t('comboManual'));
            prev.disabled=loading||offset===0;next.disabled=loading||offset+catalog.length>=total;
            pages.classList.toggle('hidden',!offset&&total<=80);
        }
        function close() {
            opened=false; ++serial; clearTimeout(timer); timer=null;
            popup.classList.add('hidden');input.setAttribute('aria-expanded','false');toggle.setAttribute('aria-expanded','false');
            input.removeAttribute('aria-activedescendant');active=-1;
        }
        function choose(value) {
            // Changing a field is not submitting a command or saving the form.
            input.value=value;module.value=value.slice(-1);close();input.focus({preventScroll:true});
            choosing=true;
            try {
                input.dispatchEvent(new Event('change',{bubbles:true}));
                input.dispatchEvent(new Event('input',{bubbles:true})); // marks the station form dirty
            } finally { choosing=false; }
        }
        function schedule(reset=true, delay=140) {
            if(!opened || input.disabled)return;
            if(reset)offset=0;
            const part=queryParts(input.value);if(part.module)module.value=part.module;
            ++serial;const request=serial;clearTimeout(timer);
            catalog=[];total=0;active=-1;loading=true;error=false;draw();
            timer=setTimeout(async()=>{
                const auth=deps.auth();
                try {
                    // Existing catalog endpoint is paged and authorized; modules are not hosts.
                    const data=await deps.api('/api/hosts?'+new URLSearchParams({q:part.base,offset:String(offset)}));
                    if(!opened||request!==serial||auth!==deps.auth())return;
                    catalog=Array.isArray(data.hosts)?data.hosts:[];total=Number(data.total)||0;loading=false;draw();
                }catch(e){if(opened&&request===serial&&auth===deps.auth()){loading=false;error=true;draw();}}
            },delay);
        }
        function open() {
            if(input.disabled||!deps.auth())return;
            if(opened)return;
            opened=true;popup.classList.remove('hidden');input.setAttribute('aria-expanded','true');toggle.setAttribute('aria-expanded','true');
            schedule(true,0);
        }
        input.addEventListener('input',()=>{if(choosing)return;if(opened)schedule();else open();});
        input.addEventListener('click',open);
        input.addEventListener('keydown',e=>{
            if(e.key==='Escape' && opened){e.preventDefault();close();return;}
            if(e.key==='ArrowDown'||e.key==='ArrowUp'){
                e.preventDefault();if(!opened){open();return;}
                if(rows.length)setActive(active<0?(e.key==='ArrowDown'?0:rows.length-1):Math.max(0,Math.min(rows.length-1,active+(e.key==='ArrowDown'?1:-1))));
            }else if(e.key==='Enter'&&opened){e.preventDefault();if(active>=0&&rows[active])choose(rows[active].target);else close();}
        });
        toggle.addEventListener('click',()=>{if(opened)close();else{input.focus();open();}});
        module.addEventListener('change',()=>{
            const part=queryParts(input.value);
            if(part.module){input.value=part.base+module.value;input.dispatchEvent(new Event('input',{bubbles:true}));}
            else {active=-1;draw();}
            input.focus({preventScroll:true});
        });
        prev.addEventListener('click',()=>{input.focus({preventScroll:true});offset=Math.max(0,offset-80);schedule(false,0);});
        next.addEventListener('click',()=>{input.focus({preventScroll:true});offset+=80;schedule(false,0);});
        wrap.addEventListener('focusout',e=>{if(!wrap.contains(e.relatedTarget))close();});
        wrap.addEventListener('keydown',e=>{if(e.key==='Escape'&&opened){e.preventDefault();close();input.focus();}});
        document.addEventListener('pointerdown',e=>{if(opened&&!wrap.contains(e.target))close();});
        translate();
        return {close,translate,sync(state){
            toggle.disabled=input.disabled;
            if(input.disabled||!wrap.getClientRects().length){close();return;}
            const changed=revision!==state.host_revision;revision=state.host_revision;
            const shortcuts=deps.shortcuts(), signature=JSON.stringify(shortcuts);
            if(opened&&changed)schedule(true,0);
            else if(opened&&signature!==shortcutSignature)draw();
            shortcutSignature=signature;
        }};
    }
    return {queryParts,candidateRows,init};
})();
if(typeof module!=='undefined'&&module.exports)module.exports=ReflectorPicker;
