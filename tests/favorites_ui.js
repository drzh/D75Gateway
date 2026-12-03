/* Pure client logic checks using Node's built-in VM; no browser or npm dependency. */
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const elements = new Map(), storage = new Map();
const context = vm.createContext({
    $: id => { if (!elements.has(id)) elements.set(id,{}); return elements.get(id); },
    document:{documentElement:{dataset:{}}}, localStorage:{getItem:k=>storage.get(k),setItem:(k,v)=>storage.set(k,v)},
    valid:v=>/^(REF|XRF|DCS|XLX)[0-9]{3}[A-Z]$/.test(v),
    assert
});
vm.runInContext(fs.readFileSync(path.join(__dirname,'../d75gateway/web/assets/favorites.js'),'utf8'),context);
vm.runInContext(`
const records=[{target:'XLX002A',note:'A',group:'one'}, {target:'REF030C',note:'B',group:'two'}, {target:'REF001C',note:'C',group:'one'}];
const ids=xs=>xs.map(x=>x.target).join(',');
assert.equal(ids(favoriteView(records,'all','','manual',new Map())), 'XLX002A,REF030C,REF001C');
assert.equal(ids(favoriteView(records,'all','','asc',new Map())), 'REF001C,REF030C,XLX002A');
assert.equal(ids(favoriteView(records,'all','','desc',new Map())), 'XLX002A,REF030C,REF001C');
assert.equal(ids(favoriteView(records,'all','','protocol',new Map())), 'REF001C,REF030C,XLX002A');
assert.equal(ids(favoriteView(records,'all','','recent',new Map([['REF001C',123]]))), 'REF001C,XLX002A,REF030C');
assert.equal(ids(favoriteView(records,'all','','usage',new Map(),new Map([['REF030C',3]]))), 'REF030C,XLX002A,REF001C');
assert.equal(ids(favoriteView(records,'group:one','','manual',new Map())), 'XLX002A,REF001C');
assert.equal(ids(favoriteView(records,'all','030','manual',new Map())), 'REF030C');
assert.equal(ids(moveFavorite(records,'all','REF001C',0)), 'REF001C,XLX002A,REF030C');
const moved=moveFavorite(records,'group:one','REF001C',0);
assert.equal(ids(moved),'REF001C,REF030C,XLX002A');
assert.equal(moved[1],records[1]); assert.equal(moved[0].group,'one');
assert.equal(moveFavorite(records,'group:one','REF030C',0),records);
assert.equal(moveFavorite(records,'all','REF001C',99),records);
assert.equal(ids(records),'XLX002A,REF030C,REF001C');
assert.equal(ids(upsertFavorite(records,{...records[1],note:'Edited'})),ids(records));
assert.equal(ids(upsertFavorite(records,{target:'DCS002A',note:''})),ids(records)+',DCS002A');
assert.equal(ids(mergeFavorites(records,[records[2],records[0]])),'REF001C,XLX002A,REF030C');
assert.throws(()=>mergeFavorites(records,[records[0],records[0]]));
assert.equal(document.documentElement.dataset.density,'compact');
applyDensity('comfortable'); assert.equal(displayPreference('density','compact',['compact','comfortable']),'comfortable');
`, context);
console.log('PASS: favorite manual order, group slots, automatic sorts, search, upsert, ordered import and density');
