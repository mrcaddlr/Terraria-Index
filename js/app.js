const categories=[
 ["overview","Overview","⌂"],
 ["items","All items","◇"],
 ["weapons","Weapons","⚔"],
 ["armor","Armor","⬡"],
 ["accessories","Accessories","✧"],
 ["tools","Tools","⚒"],
 ["ammunition","Ammunition","➶"],
 ["tiles","Blocks & tiles","▦"],
 ["furniture","Furniture","⌂"],
 ["materials","Materials","◈"],
 ["consumables","Consumables","✧"],
 ["currency","Currency","◉"],
 ["vanity","Vanity & dyes","✿"],
 ["fishing","Fishing","⌁"],
 ["pets","Pets","♧"],
 ["mounts","Mounts","♘"],
 ["npcs","Town NPCs","♙"],
 ["enemies","Enemies","♧"],
 ["bosses","Bosses","✳"],
 ["recipes","Crafting","⚒"],
 ["biomes","Biomes","♧"],
 ["events","Events","◷"],
 ["progression","Progression","⇢"]
];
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
 if(state.platform!=="all")a=a.filter(x=>!x.platforms||x.platforms.includes(state.platform));
 if(state.version!=="all")a=a.filter(x=>!x.versions||x.versions.some(v=>String(v).startsWith(state.version)));
 return a.sort((x,y)=>state.sort==="category"?x.category.localeCompare(y.category)||x.name.localeCompare(y.name):x.name.localeCompare(y.name));
}
function render(){
 $("#navigation").innerHTML=categories.map(([id,name,icon])=>'<button class="nav-item '+(state.category===id?'active':'')+'" data-cat="'+id+'">'+icon+' &nbsp; '+name+'</button>').join("");
 document.querySelectorAll("[data-cat]").forEach(b=>b.onclick=()=>{state.category=b.dataset.cat;state.selected=null;render()});
 $("#categories").innerHTML=categories.filter(c=>c[0]!=="overview").map(([id,name,icon])=>'<button class="category-card" data-card="'+id+'"><i>'+icon+'</i><b>'+name+'</b><small>'+state.data.filter(x=>belongs(x,id)).length+' entries loaded</small></button>').join("");
 document.querySelectorAll("[data-card]").forEach(b=>b.onclick=()=>{state.category=b.dataset.card;state.selected=null;render()});
 $("#crumb").textContent=label(state.category).toUpperCase();$("#heading").textContent=state.category==="overview"?"Explore the database":label(state.category);
 const allRows=filtered();const rows=allRows.slice(0,100);$("#count").textContent=(allRows.length>100?"100+ / ":"")+allRows.length+" ENTRIES";$("#list-heading").textContent=state.query?"Search results":state.category==="overview"?"Search the database":label(state.category);
 $("#entries").innerHTML=rows.map(x=>'<button class="entry '+(state.selected?.id===x.id?'selected':'')+'" data-entry="'+esc(x.id)+'"><span class="sprite">'+esc(x.symbol||"✧")+'</span><span><b>'+esc(x.name)+'</b><small>'+esc(x.description||label(x.category))+'</small></span><em>'+esc(label(x.category))+' ↗</em></button>').join("");
 $("#empty").hidden=rows.length>0||state.category==="overview";$("#entries").hidden=rows.length===0;
 document.querySelectorAll("[data-entry]").forEach(b=>b.onclick=()=>show(b.dataset.entry));
 if(state.selected)show(state.selected.id);
}
function show(id){
 const x=state.data.find(v=>String(v.id)===String(id));if(!x)return;state.selected=x;
 const stats=Object.entries(x.stats||{}),sections=[];
 if(stats.length)sections.push('<section class="detail-section"><h4>STATISTICS</h4>'+stats.map(([k,v])=>'<div class="stat"><span>'+esc(k.replaceAll("_"," "))+'</span><b>'+esc(v)+'</b></div>').join("")+'</section>');
 if(x.summon)sections.push('<section class="detail-section"><h4>SUMMONING / SPAWNING</h4><p class="detail-desc">'+esc(x.summon)+'</p></section>');
 for(const [key,title] of [["obtaining","HOW TO OBTAIN"],["recipes","CRAFTING"],["drops","DROPS"]])if((x[key]||[]).length)sections.push('<section class="detail-section"><h4>'+title+'</h4>'+(x[key]||[]).map(v=>'<div class="stat"><span>'+esc(v.method||v.name||(v.ingredients||[]).map(i=>(i.amount||1)+'× '+i.name).join(", "))+'</span><b>'+esc(v.source||v.chance||v.station||"")+'</b></div>').join("")+'</section>');
 const rel=(x.related||[]).map(id=>{const t=state.data.find(v=>String(v.id)===String(id));return t?'<button class="related" data-related="'+esc(id)+'">'+esc(t.name)+' ↗</button>':""}).join("");
 const source=x.sourceUrl?'<section class="detail-section"><h4>REFERENCE</h4><a class="source-link" href="'+esc(x.sourceUrl)+'" target="_blank" rel="noopener noreferrer">Open Terraria Wiki entry ↗</a></section>':"";
 $("#details").innerHTML='<div class="detail-type">'+esc(label(x.category))+'</div><div class="detail-visual">'+esc(x.symbol||"✧")+'</div><h2 class="detail-title">'+esc(x.name)+'</h2><p class="detail-desc">'+esc(x.description||"No description has been added yet.")+'</p>'+sections.join("")+(rel?'<section class="detail-section"><h4>RELATED ENTRIES</h4>'+rel+'</section>':"")+'<section class="detail-section"><h4>GAME AVAILABILITY</h4><div class="stat"><span>Platforms</span><b>'+esc((x.platforms||["Not specified"]).join(", "))+'</b></div><div class="stat"><span>Versions</span><b>'+esc((x.versions||["Not specified"]).join(", "))+'</b></div></section>'+source;
 document.querySelectorAll("[data-related]").forEach(b=>b.onclick=()=>show(b.dataset.related));document.querySelectorAll("[data-entry]").forEach(b=>b.classList.toggle("selected",b.dataset.entry===String(id)));
}
$("#search").addEventListener("input",e=>{state.query=e.target.value;render()});
$("#platform").onchange=e=>{state.platform=e.target.value;render()};
$("#version").onchange=e=>{state.version=e.target.value;render()};
$("#sort").onchange=e=>{state.sort=e.target.value;render()};
$("#clear").onclick=()=>{$("#search").value="";state.query="";render()};
document.addEventListener("keydown",e=>{if(e.key==="/"&&!["INPUT","TEXTAREA"].includes(document.activeElement.tagName)){e.preventDefault();$("#search").focus()}if(e.key==="Escape")$("#search").blur()});
load();