const categories=[
 ["overview","Overview","compass"],["items","All items","package"],["weapons","Weapons","sword"],
 ["armor","Armor","shield"],["accessories","Accessories","sparkles"],["tools","Tools","pickaxe"],
 ["ammunition","Ammunition","target"],["tiles","Blocks & tiles","blocks"],["furniture","Furniture","chair"],
 ["materials","Materials","gem"],["consumables","Consumables","flask"],["currency","Currency","coins"],
 ["vanity","Vanity & dyes","palette"],["fishing","Fishing","fish"],["pets","Pets","paw"],
 ["mounts","Mounts","horse"],["npcs","Town NPCs","users"],["enemies","Enemies","skull"],
 ["bosses","Bosses","crown"],["recipes","Crafting","hammer"],["biomes","Biomes","trees"],
 ["events","Events","calendar"],["progression","Progression","route"]
];
const iconPaths={
 compass:'<circle cx="12" cy="12" r="9"/><path d="m15.5 8.5-2.2 4.8-4.8 2.2 2.2-4.8 4.8-2.2Z"/>',
 package:'<path d="m12 3 9 5-9 5-9-5 9-5Z"/><path d="M3 8v8l9 5 9-5V8M12 13v8"/>',
 sword:'<path d="m14 6 4-4 4 4-4 4M18 2l-9 9M7 13l4 4M5 15l4 4M3 21l5-5"/>',
 shield:'<path d="M12 22s8-4 8-11V5l-8-3-8 3v6c0 7 8 11 8 11Z"/><path d="m9 12 2 2 4-4"/>',
 sparkles:'<path d="m12 3 1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8L12 3ZM19 15l1 2.5 2.5 1-2.5 1L19 22l-1-2.5-2.5-1 2.5-1 1-2.5Z"/>',
 pickaxe:'<path d="m3 7 5-4 5 4-5 4-5-4ZM8 11l10 10M14 17l4-4 3 3-4 4"/>',
 target:'<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="4"/><path d="M12 2v3m10 7h-3M12 22v-3M2 12h3"/>',
 blocks:'<rect x="3" y="3" width="8" height="8" rx="1"/><rect x="13" y="3" width="8" height="8" rx="1"/><rect x="3" y="13" width="8" height="8" rx="1"/><rect x="13" y="13" width="8" height="8" rx="1"/>',
 chair:'<path d="M6 4v8h12V4M6 12v8m12-8v8M4 20h16M4 12h16"/>',
 gem:'<path d="m12 2 8 6-8 14L4 8l8-6Z"/><path d="M4 8h16M9 8l3 14 3-14M9 2l-5 6m11-6 5 6"/>',
 flask:'<path d="M9 3h6m-5 0v6l-5.5 9A2 2 0 0 0 6.2 21h11.6a2 2 0 0 0 1.7-3L14 9V3"/><path d="M7 16h10"/>',
 coins:'<ellipse cx="9" cy="7" rx="6" ry="3"/><path d="M3 7v5c0 1.7 2.7 3 6 3s6-1.3 6-3V7M15 10c3.3 0 6 1.3 6 3s-2.7 3-6 3M15 13v5c0 1.7-2.7 3-6 3s-6-1.3-6-3v-5"/>',
 palette:'<circle cx="12" cy="12" r="9"/><circle cx="8" cy="9" r="1"/><circle cx="12" cy="7" r="1"/><circle cx="16" cy="9" r="1"/><path d="M12 21c-1-2 1-3 3-4 2-1 1-3-1-3h-2"/>',
 fish:'<path d="M3 12c4-6 11-7 16-2l3-3v10l-3-3c-5 5-12 4-16-2Z"/><circle cx="15" cy="11" r="1"/>',
 paw:'<ellipse cx="12" cy="16" rx="6" ry="4"/><ellipse cx="5" cy="10" rx="2" ry="3"/><ellipse cx="10" cy="6" rx="2" ry="3"/><ellipse cx="15" cy="6" rx="2" ry="3"/><ellipse cx="20" cy="10" rx="2" ry="3"/>',
 horse:'<path d="M4 20V9l4-5 5 2 4-2 4 4-2 5-3 1-2 6M8 20l1-5m7 5v-5M16 8h.01"/>',
 users:'<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8ZM20 8v6m3-3h-6"/>',
 skull:'<path d="M12 3a8 8 0 0 0-5 14v3h10v-3a8 8 0 0 0-5-14Z"/><circle cx="9" cy="11" r="1.5"/><circle cx="15" cy="11" r="1.5"/><path d="M10 17v3m4-3v3"/>',
 crown:'<path d="m2 8 5 4 5-8 5 8 5-4-2 12H4L2 8Z"/><path d="M4 22h16"/>',
 hammer:'<path d="m14 5 5 5M3 21l10-10M8 5l3-3 8 8-3 3-8-8Z"/>',
 trees:'<path d="m12 3 6 8h-4l5 7H5l5-7H6l6-8ZM12 18v4M4 6l3 4H4l4 5M5 15v6"/>',
 calendar:'<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M16 3v4M8 3v4M3 10h18"/>',
 route:'<circle cx="6" cy="18" r="3"/><circle cx="18" cy="6" r="3"/><path d="M9 18h2a4 4 0 0 0 4-4v-4a4 4 0 0 1 4-4"/>'
};
function iconSvg(name){const aliases={items:"package",weapons:"sword",armor:"shield",accessories:"sparkles",tools:"pickaxe",ammunition:"target",tiles:"blocks",furniture:"chair",materials:"gem",consumables:"flask",currency:"coins",vanity:"palette",fishing:"fish",pets:"paw",mounts:"horse",npcs:"users",enemies:"skull",bosses:"crown",recipes:"hammer",biomes:"trees",events:"calendar",progression:"route"};name=aliases[name]||name;return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'+(iconPaths[name]||iconPaths.package)+'</svg>';}
const itemCategories=new Set(["weapons","armor","accessories","tools","ammunition","tiles","furniture","materials","consumables","currency","vanity","fishing","pets","mounts","items"]);
const files=["items","npcs","enemies","bosses","recipes","biomes","events","progression"];
const state={data:[],category:"overview",query:"",selected:null,platform:"all",version:"all",sort:"name"};
const $=s=>document.querySelector(s);
const esc=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const label=id=>categories.find(c=>c[0]===id)?.[1]||id;
const belongs=(entry,category)=>category==="items"?itemCategories.has(entry.category):entry.category===category;
async function load(){
 const groups=await Promise.all(files.map(async f=>{try{const r=await fetch("./data/"+f+".json");return r.ok?await r.json():[]}catch{return[]}}));
 state.data=groups.flat().map(x=>({...x,category:x.category||"items"}));
 render();
}
function filtered(){
 let a=state.category==="overview"&&!state.query?[]:state.data.filter(x=>state.category==="overview"||belongs(x,state.category));
 if(state.query){const q=state.query.toLowerCase();a=a.filter(x=>[x.name,x.description,x.category,...(x.aliases||[])].join(" ").toLowerCase().includes(q))}
 if(state.platform!=="all")a=a.filter(x=>Array.isArray(x.platforms)&&x.platforms.includes(state.platform));
 if(state.version!=="all")a=a.filter(x=>Array.isArray(x.versions)&&x.versions.some(v=>String(v).startsWith(state.version)));
 return a.sort((x,y)=>state.sort==="category"?x.category.localeCompare(y.category)||x.name.localeCompare(y.name):x.name.localeCompare(y.name));
}
function render(){
 $("#navigation").innerHTML=categories.map(([id,name,icon])=>'<button class="nav-item '+(state.category===id?'active':'')+'" data-cat="'+id+'">'+iconSvg(icon)+'<span>'+name+'</span></button>').join("");
 document.querySelectorAll("[data-cat]").forEach(b=>b.onclick=()=>{state.category=b.dataset.cat;state.selected=null;render()});
 const showCards=state.category==="overview"&&!state.query;
 $("#categories").hidden=!showCards;
 $("#categories").innerHTML=categories.filter(c=>c[0]!=="overview").map(([id,name,icon])=>'<button class="category-card" data-card="'+id+'"><span class="category-icon">'+iconSvg(icon)+'</span><b>'+name+'</b><small>'+state.data.filter(x=>belongs(x,id)).length+' entries</small><span class="card-arrow">↗</span></button>').join("");
 document.querySelectorAll("[data-card]").forEach(b=>b.onclick=()=>{state.category=b.dataset.card;state.selected=null;render()});
 $("#crumb").textContent=label(state.category).toUpperCase();$("#heading").textContent=state.category==="overview"?"Explore the database":label(state.category);
 const allRows=filtered();const rows=allRows.slice(0,100);$("#count").textContent=(allRows.length>100?"100+ / ":"")+allRows.length+" ENTRIES";$("#list-heading").textContent=state.query?"Search results":state.category==="overview"?"Search the database":label(state.category);
 $("#entries").innerHTML=rows.map(x=>'<button class="entry '+(state.selected?.id===x.id?'selected':'')+'" data-entry="'+esc(x.id)+'"><span class="sprite">'+iconSvg(x.category)+'</span><span><b>'+esc(x.name)+'</b><small>'+esc(x.description||label(x.category))+'</small></span><em>'+esc(label(x.category))+' ↗</em></button>').join("");
 const hasSearch=Boolean(state.query);
 $("#empty").hidden=rows.length>0||(state.category==="overview"&&!hasSearch);
 $("#entries").hidden=rows.length===0;
 if(state.selected&&!allRows.some(x=>String(x.id)===String(state.selected.id)))state.selected=null;
 document.querySelectorAll("[data-entry]").forEach(b=>b.onclick=()=>show(b.dataset.entry));
 if(state.selected)show(state.selected.id);else showPlaceholder();
}
function showPlaceholder(){
 $("#details").innerHTML='<div class="detail-placeholder"><div class="placeholder-art"></div><small>YOUR FIELD NOTES</small><h2>pick something!</h2><p>Choose an entry and its details will appear here, including stats, recipes, drops and sources.</p><div class="placeholder-line"></div></div>';
}
function show(id){
 const x=state.data.find(v=>String(v.id)===String(id));if(!x)return;state.selected=x;
 const stats=Object.entries(x.stats||{}),sections=[];
 if(stats.length)sections.push('<section class="detail-section"><h4>STATISTICS</h4>'+stats.map(([k,v])=>'<div class="stat"><span>'+esc(k.replaceAll("_"," "))+'</span><b>'+esc(v)+'</b></div>').join("")+'</section>');
 if(x.summon)sections.push('<section class="detail-section"><h4>SUMMONING / SPAWNING</h4><p class="detail-desc">'+esc(x.summon)+'</p></section>');
 for(const [key,title] of [["obtaining","HOW TO OBTAIN"],["recipes","CRAFTING"],["drops","UNCONDITIONAL DROPS"]])if((x[key]||[]).length)sections.push('<section class="detail-section"><h4>'+title+'</h4>'+(key==="drops"&&x.dropNotes?'<p class="detail-desc">'+esc(x.dropNotes)+'</p>':"")+(x[key]||[]).map(v=>'<div class="stat"><span>'+esc(v.method||v.name||(v.ingredients||[]).map(i=>(i.amount||1)+'× '+i.name).join(", "))+'</span><b>'+esc(v.source||v.chance||v.station||"")+'</b></div>').join("")+'</section>');
 const rel=(x.related||[]).map(id=>{const t=state.data.find(v=>String(v.id)===String(id));return t?'<button class="related" data-related="'+esc(id)+'">'+esc(t.name)+' ↗</button>':""}).join("");
 const source=x.sourceUrl?'<section class="detail-section"><h4>REFERENCE</h4><a class="source-link" href="'+esc(x.sourceUrl)+'" target="_blank" rel="noopener noreferrer">Open Terraria Wiki entry ↗</a></section>':"";
 const platformLabels={desktop:"Desktop",console:"Modern console",oldgen:"Old-gen console",mobile:"Mobile","3ds":"Nintendo 3DS",japanese:"Japanese editions"};
 const platformTags=Array.isArray(x.platforms)&&x.platforms.length?x.platforms.map(p=>'<span class="availability-chip">'+esc(platformLabels[p]||p)+'</span>').join(""):'<span class="availability-empty">'+(x.availabilityStatus==="unavailable"?"Not available on listed platforms":"Platform data not recorded")+"</span>";
 const versionTags=Array.isArray(x.versions)&&x.versions.length?x.versions.map(v=>'<span class="availability-chip version-chip">'+esc(v)+'</span>').join(""): '<span class="availability-empty">Version history not recorded</span>';
 const availability='<section class="detail-section availability-section"><h4>GAME AVAILABILITY</h4><div class="availability-label">PLATFORMS</div><div class="availability-tags">'+platformTags+'</div><div class="availability-label">VERSION HISTORY</div><div class="availability-tags">'+versionTags+'</div><p class="availability-note">Only confirmed wiki records are shown. Missing data is not treated as platform support.</p></section>';
 $("#details").innerHTML='<div class="detail-type">'+esc(label(x.category))+'</div><div class="detail-visual">'+iconSvg(x.category)+'</div><h2 class="detail-title">'+esc(x.name)+'</h2><p class="detail-desc">'+esc(x.description||"No description has been added yet.")+"</p>"+sections.join("")+(rel?'<section class="detail-section"><h4>RELATED ENTRIES</h4>'+rel+"</section>":"")+availability+source;
 document.querySelectorAll("[data-related]").forEach(b=>b.onclick=()=>show(b.dataset.related));document.querySelectorAll("[data-entry]").forEach(b=>b.classList.toggle("selected",b.dataset.entry===String(id)));
}
$("#search").addEventListener("input",e=>{state.query=e.target.value;render()});
$("#platform").onchange=e=>{state.platform=e.target.value;render()};
$("#version").onchange=e=>{state.version=e.target.value;render()};
$("#sort").onchange=e=>{state.sort=e.target.value;render()};
$("#clear").onclick=()=>{$("#search").value="";state.query="";render()};
document.addEventListener("keydown",e=>{if(e.key==="/"&&!["INPUT","TEXTAREA"].includes(document.activeElement.tagName)){e.preventDefault();$("#search").focus()}if(e.key==="Escape")$("#search").blur()});
load();