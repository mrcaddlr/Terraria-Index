/* Terraria Index: a static, data-first reference that loads ./data/*.json.
   Rendering uses event delegation and cached search/sort keys, so the list stays
   responsive with several thousand entries. */

const $ = (selector) => document.querySelector(selector);

const CATEGORY_NAMES = {
  items: "Items", seeds: "Seeds", weapons: "Weapons", armor: "Armor", accessories: "Accessories",
  tools: "Tools", ammunition: "Ammunition", tiles: "Blocks & tiles", furniture: "Furniture",
  materials: "Materials", consumables: "Consumables", currency: "Currency", vanity: "Vanity & dyes",
  fishing: "Fishing", pets: "Pets", mounts: "Mounts", npcs: "Town NPCs", enemies: "Enemies",
  bosses: "Bosses", recipes: "Recipes", biomes: "Biomes",
  "missing-sprites": "Missing or broken sprites",
  progression: "Progression", buffs: "Buffs & debuffs", defense: "Defense mechanics",
};

// Categories that hold inventory items. Their sprites must match the entry's own page.
const CREATURE_CATEGORIES = new Set(["npcs", "enemies", "bosses"]);
const ITEM_CATEGORIES = new Set([
  "items", "seeds", "weapons", "armor", "accessories", "tools", "ammunition", "tiles",
  "furniture", "materials", "consumables", "currency", "vanity", "fishing", "pets", "mounts",
]);
const SPRITE_TRACKED_CATEGORIES = new Set([...ITEM_CATEGORIES].filter((category) => !["weapons", "ammunition"].includes(category)).concat([...CREATURE_CATEGORIES, "biomes", "buffs"]));
const UNSUPPORTED_SPRITE_IDS = new Set(["item-3315"]);

// Special vanity sets whose pieces do not all share the set name.
const VANITY_SET_COMPONENTS = {
  "fox set (zoologist)": ["item-4770", "item-4771"],
  "princess set (clothier)": ["item-864", "item-865"],
  "tv head set": ["item-5061", "item-5062", "item-5063"],
  "cultist set": ["item-2856", "item-2858", "item-2857", "item-2859"],
};

const DATA_FILES = [
  "items", "items-refresh", "npcs", "enemies", "bosses", "recipes", "biomes",
  "progression", "buffs", "corrections", "sprites", "armor", "accessories", "defense",
];

// Terraria rarity colours (approximate in-game values).
const RARITY_COLORS = {
  "-1": "#a4a4b8", "0": "#ffffff", "1": "#96b4ff", "2": "#96ff96", "3": "#ffc896",
  "4": "#ff9696", "5": "#ff96ff", "6": "#d2a0ff", "7": "#96ff0a", "8": "#ffff0a",
  "9": "#05faff", "10": "#ff2864", "11": "#b428ff", "12": "#ff9ad5",
};
const RARITY_NAMES = {
  "0": "White", "1": "Blue", "2": "Green", "3": "Orange", "4": "Light red", "5": "Pink",
  "6": "Light purple", "7": "Lime", "8": "Yellow", "9": "Cyan", "10": "Red", "11": "Purple", "12": "Rainbow",
};

const AMBIGUOUS_LINK_WORDS = new Set([
  "land", "painting", "item", "items", "block", "blocks", "wall", "walls", "wood", "stone", "water",
  "fire", "ice", "light", "dark", "day", "night", "life", "mana", "coin", "coins", "bar", "bars",
  "tree", "trees", "door", "doors", "table", "book", "books", "key", "keys", "shell", "shells",
  "star", "stars", "cloud", "clouds", "sand", "snow", "dirt", "grass", "seed", "seeds", "ore", "ores",
  "soul", "souls",
]);
const EXTERNAL_LINK_NAMES = new Set(["Shimmer", "Trees", "Forest tree", "Ash tree", "Boreal tree", "Pearlwood tree"]);

const state = {
  art: { items: {}, npcs: {} },
  data: [],
  index: new Map(),
  sprites: new Map(),
  category: "all",
  weaponClass: "all",
  query: "",
  sort: "name",
  selected: null,
  visible: 180,
  rows: [],
  linkEntries: null,
  failedSprites: new Set(),
};

const esc = (value) => String(value ?? "").replace(/[&<>"']/g, (c) => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
}[c]));

function plain(value) {
  return String(value ?? "")
    .replace(/<[^>]*>/g, " ")
    .replace(/\[\[([^\]|]+)\|?([^\]]*)\]\]/g, (_, target, label) => label || target)
    .replace(/&nbsp;/g, " ")
    .replace(/&amp;/g, "&")
    .replace(/\s+/g, " ")
    .trim();
}

// Loose key for comparing names: letters and digits only, no file extension.
const compareKey = (value) => plain(value).replace(/\.(png|gif|jpe?g|webp)$/i, "").toLowerCase().replace(/[^a-z0-9]/g, "");

const categoryOf = (x) => x.category || "items";
const isGenericText = (value) => ["wall", "block", "tile", "furniture", "placeable", "material", "materials", "tool", "tools",
  "seed", "seeds", "potion", "vanity", "armor", "armour", "accessory", "accessories", "item", "items", "weapon", "weapons",
  "ammunition", "ammo", "consumable", "consumables", "pet", "pets", "mount", "mounts", "bait", "dye", "dyes", "coin", "coins",
  "currency", "fishing", "crafting material", "crafting station"].includes(plain(value).toLowerCase().replace(/[.:;]+$/g, "").trim());

// Weapon class from the data we already have. No game files are needed.
// Order matters: a summoner with a mana cost is Summon, not Magic.
const RANGED_NAME = /\b(?:Bow|Repeater|Gun|Shotgun|Shotbow|Launcher|Rifle|Blowpipe|Cannon|Revolver|Musket|Crossbow|Flamethrower|Ballista|Shark|Blaster|Pistol|Sling|Boomstick|Flare Gun|Harpoon|Minigun|Uzi|Handgun|Blowgun|Beater|Red Ryder|Venus Magnum|S\\.D\\.M\\.G\\.|Phantom Phoenix)\b/i;
const MELEE_NAME = /\b(?:Sword|Broadsword|Shortsword|Spear|Pike|Lance|Yoyo|Flail|Boomerang|Glaive|Scythe|Blade|Katana|Machete|Cutlass|Rapier|Claymore|Scimitar|Excalibur|Axe|Waraxe|Greataxe|Hammer|Hamaxe|Chainsaw|Jackhammer|Trident|Yo-yo|Tonfa|Knuckles|Fist|Claws|Meowmere|Chakram|Halberd|Naginata|Mace|Guillotines?|Bladetongue|Shroomerang|Keybrand|Partisan|Sickle|Combat Wrench|Baghnakhs)\b/i;
const THROWING_NAME = /\b(?:Javelin|Shuriken|Throwing Knife|Throwing|Grenade|Molotov|Stake)\b/i;

function weaponClass(x) {
  if (categoryOf(x) !== "weapons") return "";
  if (/\b(?:summons?|sentry|minion|whip)\b/i.test(plain(x.description)) || /\bWhip\b/i.test(x.name)) return "Summon";
  if (stat(x, "Mana cost")) return "Magic";
  if (stat(x, "Ammunition type") || RANGED_NAME.test(x.name)) return "Ranged";
  if (THROWING_NAME.test(x.name)) return "Throwing";
  if (MELEE_NAME.test(x.name)) return "Melee";
  return "Unclassified";
}

const WEAPON_CLASS_ORDER = ["Melee", "Ranged", "Magic", "Summon", "Throwing", "Unclassified"];

function belongs(x, category) {
  if (category === "all") return true;
  if (category === "missing-sprites") return SPRITE_TRACKED_CATEGORIES.has(categoryOf(x)) && !UNSUPPORTED_SPRITE_IDS.has(String(x.id)) && !spriteFor(x);
  return categoryOf(x) === category;
}

function stat(x, ...keys) {
  for (const key of keys) {
    const found = Object.entries(x.stats || {}).find(([name]) => name.toLowerCase() === key.toLowerCase());
    if (found) return plain(found[1]);
  }
  return "";
}

function numberFrom(text) {
  const match = String(text).match(/-?\d+(?:\.\d+)?/);
  return match ? Number(match[0]) : Number.NEGATIVE_INFINITY;
}

// Prices appear as "1 Platinum 20 Gold", "1 PC 20 GC", and so on. Returns copper.
function priceInCopper(value) {
  const text = plain(value);
  const units = [
    [/(\d[\d,]*(?:\.\d+)?)\s*(?:PC|Platinum)\b/i, 1000000],
    [/(\d[\d,]*(?:\.\d+)?)\s*(?:GC|Gold)\b/i, 10000],
    [/(\d[\d,]*(?:\.\d+)?)\s*(?:SC|Silver)\b/i, 100],
    [/(\d[\d,]*(?:\.\d+)?)\s*(?:CC|Copper)\b/i, 1],
  ];
  return units.reduce((total, [pattern, multiplier]) => {
    const match = text.match(pattern);
    return total + (match ? Number(match[1].replace(/,/g, "")) * multiplier : 0);
  }, 0);
}

function formatPrice(value) {
  return plain(value).replace(/\bPC\b/gi, "Platinum").replace(/\bGC\b/gi, "Gold").replace(/\bSC\b/gi, "Silver").replace(/\bCC\b/gi, "Copper");
}

// Rarity is stored as a plain level after the build step. Older data may still hold markup.
function rarityLevel(x) {
  const raw = stat(x, "Rarity");
  const level = raw.match(/Rarity level:\s*(-?\d+)/i) || raw.match(/Rarity color\s*(-?\d+)/i) || raw.match(/^\s*(-?\d+)\b/);
  return level ? String(Number(level[1])) : null;
}
const rarityColor = (x) => RARITY_COLORS[rarityLevel(x) ?? "0"] || RARITY_COLORS["0"];
const rarityName = (x) => {
  const level = rarityLevel(x);
  if (level === null) return "";
  return RARITY_NAMES[level] ? `${RARITY_NAMES[level]} (${level})` : `Rarity ${level}`;
};

function searchText(x) {
  return [
    x.name,
    plain(x.description),
    CATEGORY_NAMES[categoryOf(x)],
    ...(x.aliases || []),
    ...Object.values(x.stats || {}).map(plain),
    ...(x.recipes || []).flatMap((r) => [r.station, ...(r.ingredients || []).map((i) => i.name)]),
    ...(x.obtaining || []).flatMap((v) => [v.method, v.source]),
    ...(x.drops || []).map((v) => v.name),
  ].join(" ").toLowerCase();
}

/* ---------- Loading ---------- */

async function fetchGroup(file) {
  try {
    const response = await fetch(`./data/${file}.json`);
    return response.ok ? await response.json() : [];
  } catch {
    return [];
  }
}

// Optional local files written by scripts/extract_from_game.py. Missing files are fine.
async function fetchOptional(file, fallback) {
  try {
    const response = await fetch(`./data/${file}.json`);
    return response.ok ? await response.json() : fallback;
  } catch {
    return fallback;
  }
}

async function load() {
  const [groups, art] = await Promise.all([
    Promise.all(DATA_FILES.map(fetchGroup)),
    fetchOptional("game/item-art", { items: {}, npcs: {} }),
  ]);
  state.art = { items: art.items || {}, npcs: art.npcs || {} };
  const [base, refresh, npcs, enemies, bosses, recipes, biomes, progression, buffs, corrections, sprites, armor, accessories, defense] = groups;

  state.sprites = new Map();
  state.namedSprites = new Map();
  for (const row of sprites || []) {
    const id = String(row.id);
    // Keep the first ID-only mapping unchanged for legacy consumers.
    if (!state.sprites.has(id)) state.sprites.set(id, row);
    const titleKey = compareKey(row.pageTitle);
    if (titleKey) {
      const matches = state.namedSprites.get(titleKey) || [];
      matches.push(row);
      state.namedSprites.set(titleKey, matches);
    }
  }

  const keyOf = (x) => String(x.id || "name:" + plain(x.name).toLowerCase());
  const byId = new Map((base || []).map((x) => [keyOf(x), { ...x }]));

  for (const update of refresh || []) {
    const key = keyOf(update);
    const previous = byId.get(key);
    byId.set(key, previous
      ? { ...previous, ...update, stats: { ...(previous.stats || {}), ...(update.stats || {}) } }
      : { ...update });
  }

  for (const extra of [...(armor || []), ...(accessories || [])]) {
    const key = keyOf(extra);
    const previous = byId.get(key);
    byId.set(key, previous
      ? {
          ...previous,
          ...extra,
          stats: { ...(previous.stats || {}), ...(extra.stats || {}) },
          recipes: extra.recipes?.length ? extra.recipes : previous.recipes,
          obtaining: extra.obtaining?.length ? extra.obtaining : previous.obtaining,
        }
      : { ...extra });
  }

  const fixes = new Map((corrections || []).map((x) => [String(x.id), x]));
  const merged = [
    ...byId.values(),
    ...(npcs || []), ...(enemies || []), ...(bosses || []), ...(recipes || []),
    ...(biomes || []), ...(progression || []), ...(buffs || []),
    ...(defense || []),
  ];

  // Exclude bonus-only pseudo-entries even when they survive in legacy JSON files.
  const visibleEntries = merged.filter((entry) => {
    const category = String(entry.category || "").toLowerCase();
    // Defense reference pages are mechanics, not standalone catalogue entries.
    // Real items such as Aegis Fruit remain in their normal item category.
    if (category === "defense" || category === "events") return false;
    return !/\b(?:armor\s+)?set\s+bonuses?\b/i.test(plain(entry.name));
  });

  state.data = visibleEntries.map((x) => {
    const fix = fixes.get(String(x.id));
    const cleaned = {
      ...x,
      ...(fix || {}),
      stats: { ...(x.stats || {}), ...(fix?.stats || {}) },
      category: fix?.category || categoryOf(x),
      obtaining: fix?.obtaining || x.obtaining || [],
      description: isGenericText(x.description) ? "" : x.description,
    };
    cleaned.obtaining = cleaned.obtaining.map((v) =>
      v.method === "Dropped by" && !v.source ? { ...v, method: "Source not recorded" } : v);
    // Precompute keys so search and sorting stay fast.
    cleaned.$search = searchText(cleaned);
    cleaned.$name = plain(cleaned.name).toLowerCase();
    cleaned.$damage = numberFrom(stat(cleaned, "Damage"));
    cleaned.$defense = numberFrom(stat(cleaned, "Defense"));
    cleaned.$rarity = numberFrom(rarityLevel(cleaned) ?? "");
    cleaned.$sell = priceInCopper(stat(cleaned, "Sell price"));
    cleaned.$class = weaponClass(cleaned);
    return cleaned;
  });

  state.index = new Map(state.data.map((x) => [String(x.id), x]));
  state.linkEntries = null;
  buildFilters();
  render();
  $("#database-status").textContent = "Database ready";
  openFromHash();
}

function buildFilters() {
  const counts = new Map();
  for (const x of state.data) {
    const c = categoryOf(x);
    if (c === "recipes") continue;
    counts.set(c, (counts.get(c) || 0) + 1);
  }
  const missingSprites = state.data.filter((x) => SPRITE_TRACKED_CATEGORIES.has(categoryOf(x)) && !UNSUPPORTED_SPRITE_IDS.has(String(x.id)) && !spriteFor(x)).length;
  counts.set("missing-sprites", missingSprites);
  const categories = [...counts.keys()].sort((a, b) => (CATEGORY_NAMES[a] || a).localeCompare(CATEGORY_NAMES[b] || b));
  const total = [...counts.values()].reduce((sum, n) => sum + n, 0);
  $("#category").innerHTML = `<option value="all">All categories</option>`
    + categories.map((c) => `<option value="${esc(c)}">${esc(CATEGORY_NAMES[c] || c)}</option>`).join("");
  $("#category").value = state.category;
}

/* ---------- Sprites ---------- */

// A sprite is used only if it belongs to the entry itself. Collection artwork
// (for example the armour set image) is rejected rather than shown for every piece.
// Local art, matched by the game's own ID, is preferred over the wiki-derived manifest.
function localArt(x) {
  const itemId = stat(x, "Internal ID");
  if (itemId && state.art.items[itemId] && ITEM_CATEGORIES.has(categoryOf(x))) {
    return { url: "./" + state.art.items[itemId], local: true };
  }
  const npcId = stat(x, "NPC ID");
  if (npcId && state.art.npcs[npcId] && CREATURE_CATEGORIES.has(categoryOf(x))) {
    return { url: "./" + state.art.npcs[npcId], local: true };
  }
  return null;
}

function vanitySetMembers(x) {
  if (categoryOf(x) !== "vanity") return [];
  const special = VANITY_SET_COMPONENTS[plain(x.name).toLowerCase()];
  if (special) return special
    .map((id) => state.data.find((entry) => String(entry.id) === id))
    .filter(Boolean);
  if (!/\s+set$/i.test(plain(x.name))) return [];
  const base = plain(x.name).replace(/\s+set$/i, "").toLowerCase() + " ";
  return state.data.filter((entry) => entry !== x && categoryOf(entry) === "vanity"
    && entry.$name.startsWith(base));
}

function canonicalSpriteFor(x) {
  if (!CREATURE_CATEGORIES.has(categoryOf(x))) return null;

  // Many Cargo rows are named as a form (for example "Bee (Small Bee)")
  // while the Wiki stores the creature's sprite on its canonical family page.
  // Prefer the explicit source page, then the family name before parentheses.
  const source = String(x.sourceUrl || "");
  const sourceMatch = source.match(/\/wiki\/([^?#]+)/i);
  const sourceTitle = sourceMatch
    ? decodeURIComponent(sourceMatch[1]).replace(/_/g, " ")
    : "";
  const familyTitle = plain(x.name).replace(/\s*\([^)]*\).*$/, "").trim();
  for (const title of [sourceTitle, familyTitle]) {
    if (!title) continue;
    const rows = state.namedSprites?.get(compareKey(title)) || [];
    const match = rows.find((row) => row.url);
    if (match) return { ...match, shared: true };
  }
  return null;
}

function spriteFor(x) {
  if (state.failedSprites.has(String(x.id))) return null;
  const local = localArt(x);
  if (local) return local;

  const category = categoryOf(x);
  const canonical = canonicalSpriteFor(x);
  if (canonical) return canonical;
  const isWeaponCategory = category === "weapons" || category === "ammunition";
  if (!isWeaponCategory && (category === "armor" || category === "vanity")) {
    let representatives = [];
    const wizardSet = category === "armor" && plain(x.name).match(/^(.+?) Wizard set$/i);
    if (wizardSet) {
      const robe = state.data.find((entry) => categoryOf(entry) === "armor"
        && compareKey(entry.name) === compareKey(`${wizardSet[1]} Robe`));
      if (robe) representatives.push(robe);
    } else if (category === "vanity") {
      representatives = vanitySetMembers(x);
    }
    for (const representative of representatives) {
      const representativeLocal = localArt(representative);
      if (representativeLocal) return representativeLocal;
      const matches = state.namedSprites?.get(compareKey(representative.name)) || [];
      const named = matches.find((row) => String(row.id) === String(representative.id) && row.url);
      if (named) return named;
    }
  }
  if (!isWeaponCategory && (ITEM_CATEGORIES.has(category) || CREATURE_CATEGORIES.has(category)
    || category === "biomes")) {
    const matches = state.namedSprites?.get(compareKey(x.name)) || [];
    const named = matches.find((row) => String(row.id) === String(x.id) && row.url);
    if (named) return named;
  }

  const sprite = state.sprites.get(String(x.id));
  if (!sprite?.url) return null;
  if (ITEM_CATEGORIES.has(category) || CREATURE_CATEGORIES.has(category)) {
    if (!compareKey(x.name) || compareKey(sprite.pageTitle) !== compareKey(x.name)) return null;
  }
  return sprite;
}

// Initials for the placeholder shown when a sprite is missing: letters and digits only.
function initials(name) {
  const words = plain(name).replace(/[^A-Za-z0-9\s]/g, " ").split(/\s+/).filter(Boolean);
  if (!words.length) return "?";
  if (words.length === 1) return words[0].slice(0, 2);
  return words[0][0] + words[1][0];
}

function placeholder(x, large = false) {
  return `<span class="sprite-placeholder${large ? " large" : ""}" aria-hidden="true">${esc(initials(x?.name))}</span>`;
}

function spriteFallbackFor(x, sprite) {
  if (!sprite?.local) return "";
  const matches = state.namedSprites?.get(compareKey(x.name)) || [];
  const fallback = matches.find((row) => String(row.id) === String(x.id) && row.url && row.url !== sprite.url);
  return fallback?.url || "";
}

function spriteMarkup(x, className) {
  const sprite = spriteFor(x);
  if (!sprite) return placeholder(x, className === "detail-sprite");
  const fallback = spriteFallbackFor(x, sprite);
  return `<img class="${className}" src="${esc(sprite.url)}" ${fallback ? `data-fallback-src="${esc(fallback)}"` : ""} data-entry-id="${esc(x.id)}" alt="" data-initials="${esc(initials(x.name))}" loading="lazy" decoding="async" referrerpolicy="no-referrer">`;
}

// If a sprite fails to load, show the placeholder in its place.
document.addEventListener("error", (event) => {
  const img = event.target;
  if (!(img instanceof HTMLImageElement) || !img.classList.contains("slot-sprite") && !img.classList.contains("detail-sprite")) return;
  if (img.dataset.fallbackSrc && img.dataset.fallbackTried !== "1") {
    img.dataset.fallbackTried = "1";
    img.src = img.dataset.fallbackSrc;
    return;
  }
  const entryId = img.dataset.entryId;
  if (entryId) state.failedSprites.add(String(entryId));
  const replacement = document.createElement("span");
  replacement.className = "sprite-placeholder" + (img.classList.contains("detail-sprite") ? " large" : "");
  replacement.setAttribute("aria-hidden", "true");
  replacement.textContent = img.dataset.initials || "?";
  img.replaceWith(replacement);
  buildFilters();
  if (state.category === "missing-sprites") render();
}, true);

/* ---------- Filtering and sorting ---------- */

function filtered() {
  // The all-entries view leaves out recipe rows, which repeat items; they stay under Recipes.
  let rows = state.data.filter((x) => state.category === "all" ? categoryOf(x) !== "recipes" : belongs(x, state.category));
  if (state.category === "weapons" && state.weaponClass !== "all") {
    rows = rows.filter((x) => x.$class === state.weaponClass);
  }
  if (state.query) {
    const q = state.query.toLowerCase();
    rows = rows.filter((x) => x.$search.includes(q));
  }
  const byName = (a, b) => a.$name.localeCompare(b.$name);
  const desc = (key) => (a, b) => b[key] - a[key] || byName(a, b);
  const sorters = {
    category: (a, b) => categoryOf(a).localeCompare(categoryOf(b)) || byName(a, b),
    damage: desc("$damage"),
    defense: desc("$defense"),
    rarity: desc("$rarity"),
    sell: desc("$sell"),
  };
  rows.sort(sorters[state.sort] || byName);
  return rows;
}

/* ---------- List rendering ---------- */

function slotMarkup(x) {
  const name = plain(x.name);
  const selected = state.selected && String(state.selected.id) === String(x.id);
  return `<button type="button" class="slot-entry${selected ? " selected" : ""}" data-open="${esc(x.id)}" `
    + `aria-label="${esc(name)}, ${esc(CATEGORY_NAMES[categoryOf(x)] || categoryOf(x))}"`
    + `${selected ? ' aria-current="true"' : ""} style="--rarity:${rarityColor(x)}">`
    + `<span class="slot-art">${spriteMarkup(x, "slot-sprite")}</span>`
    + `<span class="slot-name">${esc(name)}</span>`
    + "</button>";
}

function resetListScroll() {
  window.scrollTo({ top: 0, left: 0, behavior: "auto" });
}

function render() {
  state.rows = filtered();
  const shown = state.rows.slice(0, state.visible);
  const total = state.rows.length;

  $("#crumb").textContent = crumbFor(state.category);
  $("#heading").textContent = state.query
    ? "Search results"
    : state.category === "all" ? "All entries" : (CATEGORY_NAMES[state.category] || state.category);

  $("#entries").innerHTML = shown.map(slotMarkup).join("");
  updateWeaponClassControl();
  $("#entries").hidden = shown.length === 0;
  $("#empty").hidden = shown.length > 0;
  $("#list-footer").textContent = total > shown.length
    ? "Keep scrolling to load more."
    : total ? "End of results." : "";
  watchMore();
  renderDetailForSelection();
  if (!state.selected) resetListScroll();
}

const CRUMB_GROUPS = {
  items: "Items & crafting", seeds: "Items & crafting", weapons: "Items & crafting", armor: "Items & crafting",
  accessories: "Items & crafting", tools: "Items & crafting", ammunition: "Items & crafting", tiles: "Items & crafting",
  furniture: "Items & crafting", materials: "Items & crafting", consumables: "Items & crafting", currency: "Items & crafting",
  vanity: "Items & crafting", fishing: "Items & crafting", pets: "Items & crafting", mounts: "Items & crafting",
  recipes: "Items & crafting", npcs: "Creatures", enemies: "Creatures", bosses: "Creatures",
  biomes: "World data", progression: "World data", buffs: "World data", defense: "World data",
};
const crumbFor = (category) => category === "all" ? "Reference index" : (CRUMB_GROUPS[category] || "Reference index");

function updateWeaponClassControl() {
  const control = $("#weapon-class-control");
  const show = state.category === "weapons";
  control.hidden = !show;
  if (!show) return;
  const present = new Set(state.data.filter((x) => categoryOf(x) === "weapons").map((x) => x.$class));
  const options = WEAPON_CLASS_ORDER.filter((c) => present.has(c));
  const select = $("#weapon-class");
  const html = '<option value="all">All weapon types</option>' + options.map((c) => `<option value="${esc(c)}">${esc(c)}</option>`).join("");
  if (select.dataset.built !== html) {
    select.innerHTML = html;
    select.dataset.built = html;
  }
  if (state.weaponClass !== "all" && !options.includes(state.weaponClass)) state.weaponClass = "all";
  select.value = state.weaponClass;
}

function markSelected() {
  document.querySelectorAll("#entries .slot-entry").forEach((button) => {
    const active = state.selected && button.dataset.open === String(state.selected.id);
    button.classList.toggle("selected", !!active);
    if (active) button.setAttribute("aria-current", "true");
    else button.removeAttribute("aria-current");
  });
}

/* ---------- Infinite list ---------- */

let moreObserver = null;
let footerNear = false;

function loadMore() {
  if (!footerNear) return;
  const total = state.rows.length;
  if (state.visible >= total) return;
  state.visible = Math.min(state.visible + 120, total);
  render();
}

function watchMore() {
  const footer = $("#list-footer");
  if (!("IntersectionObserver" in window) || !footer) return;
  if (!moreObserver) {
    moreObserver = new IntersectionObserver((entries) => {
      footerNear = entries.some((entry) => entry.isIntersecting);
      if (footerNear) requestAnimationFrame(loadMore);
    }, { rootMargin: "600px 0px" });
  }
  moreObserver.disconnect();
  moreObserver.observe(footer);
}

/* ---------- Cross-linking ---------- */

function linkIndex() {
  if (state.linkEntries) return state.linkEntries;
  const entries = new Map();
  const add = (x, kind) => {
    const name = plain(x.name);
    if (!name) return;
    const single = name.split(/\s+/).length === 1;
    if (single && AMBIGUOUS_LINK_WORDS.has(name.toLowerCase())) return;
    const key = name.toLowerCase();
    if (!entries.has(key) || (entries.get(key).kind === "recipe" && kind !== "recipe")) {
      entries.set(key, { name, id: String(x.id), single, kind, url: null });
    }
  };
  // Recipe rows share names with items, so items win when both exist.
  for (const x of state.data) if (categoryOf(x) !== "recipes") add(x, "internal");
  for (const x of state.data) if (categoryOf(x) === "recipes") add(x, "recipe");

  const externalSeen = new Set();
  for (const x of state.data) {
    for (const r of x.recipes || []) {
      for (const part of plain(r.station || "").split(/\s+and\s+/i)) {
        const term = part.replace(/\s+only$/i, "").trim();
        if (term && term !== "By Hand") externalSeen.add(term);
      }
    }
  }
  for (const name of [...externalSeen, ...EXTERNAL_LINK_NAMES]) {
    const key = name.toLowerCase();
    if (!entries.has(key)) {
      entries.set(key, {
        name, id: null, single: name.split(/\s+/).length === 1, kind: "external",
        url: "https://terraria.wiki.gg/wiki/" + encodeURIComponent(name.replace(/ /g, "_")),
      });
    }
  }
  const crimson = state.data.find((x) => categoryOf(x) === "biomes" && plain(x.name).toLowerCase().includes("crimson"));
  if (crimson) entries.set("crimson", { name: "Crimson", id: String(crimson.id), single: true, kind: "internal", url: null });

  state.linkEntries = [...entries.values()].sort((a, b) => b.name.length - a.name.length);
  return state.linkEntries;
}

// Wrap known entry names in a text block with links. Non-link text is escaped.
function linkedText(value, selfName = "") {
  const source = plain(value);
  const lower = source.toLowerCase();
  const self = plain(selfName).toLowerCase();
  // An entry's own name is not linked back to itself.
  const names = self ? linkIndex().filter((entry) => entry.name.toLowerCase() !== self) : linkIndex();
  const isWordChar = (c) => !!c && /[a-z0-9]/i.test(c);
  let result = "";
  let pos = 0;
  while (pos < source.length) {
    // Do not link a shorter entry name inside the selected entry's own name.
    // Example: "The Torch God" must not turn its word "Torch" into a link
    // to the separate Torch item.
    if (self && lower.startsWith(self, pos)) {
      result += esc(source.slice(pos, pos + self.length));
      pos += self.length;
      continue;
    }
    let found = null;
    let at = -1;
    for (const entry of names) {
      const i = lower.indexOf(entry.name.toLowerCase(), pos);
      if (i < 0) continue;
      const exactCase = !entry.single || source.slice(i, i + entry.name.length) === entry.name;
      const bounded = !isWordChar(source[i - 1]) && !isWordChar(source[i + entry.name.length]);
      if (exactCase && bounded && (at < 0 || i < at || (i === at && entry.name.length > found.name.length))) {
        found = entry;
        at = i;
      }
    }
    if (!found) {
      result += esc(source.slice(pos));
      break;
    }
    result += esc(source.slice(pos, at));
    const label = esc(source.slice(at, at + found.name.length));
    if (found.kind === "external") {
      result += `<a class="inline-entry-link" href="${esc(found.url)}" target="_blank" rel="noopener">${label}</a>`;
    } else {
      result += `<button type="button" class="inline-entry-link" data-entry-link="${esc(found.id)}">${label}</button>`;
    }
    pos = at + found.name.length;
  }
  return result;
}

/* ---------- Detail panel ---------- */

const isShimmer = (r) => String(r.station || "").trim().toLowerCase() === "shimmer" || r.kind === "transmutation";

function combatSection(x) {
  const category = categoryOf(x);
  if (!["weapons", "ammunition", "armor", "accessories"].includes(category)) return "";
  const fields = category === "weapons"
    ? ["Damage", "Knockback", "Use time", "Critical chance", "Mana cost", "Projectile speed", "Ammunition type", "Projectile"]
    : category === "ammunition"
      ? ["Damage", "Knockback", "Ammunition type", "Max stack"]
      : ["Defense", "Rarity", "Hardmode"];
  const metrics = fields.map((key) => [key, key === "Rarity" ? rarityName(x) : stat(x, key)]).filter(([, value]) => value);
  if (!metrics.length) return "";
  return `<div class="detail-section"><h3>Combat</h3><div class="combat-metrics">`
    + metrics.map(([key, value]) => `<div class="combat-metric"><span>${esc(key)}</span><b>${esc(value)}</b></div>`).join("")
    + "</div></div>";
}

// Keys shown in the combat block are left out of the stat list so nothing appears twice.
const COMBAT_KEYS = new Set(["damage", "knockback", "use time", "critical chance", "mana cost", "projectile speed",
  "ammunition type", "projectile", "max stack", "defense", "rarity", "hardmode"]);

const YES_NO_KEYS = new Set(["hardmode", "placeable"]);
const PLATFORM_LABELS = { desktop: "Desktop", console: "Console", oldgen: "Old-gen console", mobile: "Mobile", "3ds": "3DS", japanese: "Japanese" };

function statValueText(key, value) {
  const lower = key.toLowerCase();
  if (YES_NO_KEYS.has(lower)) return value === "1" ? "Yes" : value === "0" ? "No" : String(value);
  if (/^(buy|sell) price$/i.test(key)) return formatPrice(value);
  if (lower === "type") return String(value).split("^").join(" · ");
  return String(value);
}

function statRows(x) {
  const rows = Object.entries(x.stats || {})
    .filter(([key, value]) => value !== "" && value != null && !COMBAT_KEYS.has(key.toLowerCase()))
    .map(([key, value]) => {
      const label = key.replaceAll("_", " ");
      return `<div class="stat-row"><span>${esc(label)}</span><b>${linkedText(statValueText(key, value))}</b></div>`;
    });
  if (Array.isArray(x.platforms) && x.platforms.length) {
    const names = x.platforms.map((id) => PLATFORM_LABELS[id] || id);
    rows.push(`<div class="stat-row"><span>Platforms</span><b>${esc(names.join(" · "))}</b></div>`);
  }
  if (x.stage) rows.push(`<div class="stat-row"><span>Stage</span><b>${esc(x.stage)}</b></div>`);
  if (x.order) rows.push(`<div class="stat-row"><span>Progression order</span><b>${esc(x.order)}</b></div>`);
  return rows.join("");
}

function listSection(title, items) {
  if (!items.length) return "";
  return `<section class="detail-section"><h3>${esc(title)}</h3><div class="detail-list">`
    + items.map((v) => `<div class="detail-item">${v.html || linkedText(v.title || v.name || v.method || "")}`
      + (v.meta ? `<small>${linkedText(v.meta)}</small>` : "") + "</div>").join("")
    + "</div></section>";
}

function recipeSection(x) {
  const recipes = x.recipes || [];
  if (!recipes.length) return "";
  return `<section class="detail-section"><h3>Crafting & transmutation</h3>`
    + recipes.map((r) => {
      const shimmer = isShimmer(r);
      const ingredients = (r.ingredients || [])
        .map((i) => `<span class="ingredient"><b>${esc(i.amount || 1)}×</b> ${linkedText(i.name)}</span>`).join("");
      return `<div class="recipe-card"><div class="recipe-label">${shimmer ? "Shimmer input" : "Ingredients"}</div>`
        + `<div class="ingredient-list">${ingredients || '<span class="missing-data">Ingredient data unavailable</span>'}</div>`
        + `<div class="recipe-station">${shimmer ? "Transmutes in" : "Crafted at"} <b>${linkedText(r.station || "Not recorded")}</b></div></div>`;
    }).join("")
    + "</section>";
}

function armorSetItems(x) {
  const category = categoryOf(x);
  if (category !== "armor" && category !== "vanity") return [];
  const wizardSet = category === "armor" && plain(x.name).match(/^(.+?) Wizard set$/i);
  let pieces = [];
  if (wizardSet) {
    const robeName = `${wizardSet[1]} Robe`;
    const robe = state.data.find((y) => categoryOf(y) === "armor" && compareKey(y.name) === compareKey(robeName));
    const hats = ["Wizard Hat", "Magic Hat"]
      .map((name) => state.data.find((y) => categoryOf(y) === "armor" && compareKey(y.name) === compareKey(name)))
      .filter(Boolean);
    if (robe) pieces.push({ entry: robe, meta: "Required robe · body slot" });
    for (const hat of hats) {
      pieces.push({
        entry: hat,
        meta: plain(hat.name) === "Wizard Hat"
          ? "Headgear option · +10% magic critical strike chance set bonus"
          : "Headgear option · +60 maximum mana set bonus",
      });
    }
  } else if (category === "vanity") {
    pieces = vanitySetMembers(x)
      .slice(0, 16)
      .map((entry) => ({ entry, meta: stat(entry, "Type") || "Vanity piece" }));
  } else {
    const base = plain(x.name).replace(/\s+(?:Helmet|Breastplate|Greaves|Mask|Hood|Headgear|Cap|Hat|Visage|Headpiece|Helm|armor)$/i, "").trim();
    if (!base) return [];
    const prefix = (base + " ").toLowerCase();
    pieces = state.data
      .filter((y) => y !== x && categoryOf(y) === "armor" && y.$name.startsWith(prefix))
      .slice(0, 12)
      .map((entry) => ({ entry, meta: stat(entry, "Defense") ? `${stat(entry, "Defense")} defense` : (stat(entry, "Type") || "Armor entry") }));
  }
  return pieces.map(({ entry, meta }) => ({
    title: plain(entry.name),
    html: `<button type="button" class="inline-entry-link" data-entry-link="${esc(entry.id)}">${esc(plain(entry.name))}</button>`,
    meta,
  }));
}

function shortDescription(value) {
  const text = plain(value).replace(/\s+/g, " ").trim();
  if (!text) return "";
  if (text.length <= 160) return text;
  const firstSentence = text.match(/^.{1,160}?[.!?](?:\s|$)/);
  if (firstSentence && firstSentence[0].length <= 160) return firstSentence[0].trim();
  const cut = text.slice(0, 159).lastIndexOf(" ");
  return text.slice(0, cut > 80 ? cut : 159).trimEnd() + "…";
}

function setDescription(x) {
  const category = categoryOf(x);
  if (category !== "armor" && category !== "vanity") return "";
  const pieces = armorSetItems(x).map((piece) => piece.title).filter(Boolean);
  if (!pieces.length) return "";
  if (category === "vanity") {
    return `A vanity set consisting of ${pieces.join(", ")}. These pieces change appearance only and do not provide combat stats.`;
  }
  return `An armor set consisting of ${pieces.join(", ")}. Its combined defense and any set effects are shown in the set details.`;
}

function usedIn(x) {
  const name = plain(x.name).toLowerCase();
  const found = [];
  for (const item of state.data) {
    for (const r of item.recipes || []) {
      if ((r.ingredients || []).some((i) => plain(i.name).toLowerCase() === name)) {
        found.push({
          title: plain(item.name),
          meta: isShimmer(r) ? "Shimmer transmutation" : (r.station || "Crafting station"),
          html: `<button type="button" class="inline-entry-link" data-entry-link="${esc(item.id)}">${esc(plain(item.name))}</button>`,
        });
      }
    }
  }
  return found.slice(0, 40);
}

function obtainingItems(x) {
  return (x.obtaining || []).map((v) => {
    const source = plain(v.source || "");
    const sourceEntry = state.data.find((y) => y.$name === source.toLowerCase());
    const creature = sourceEntry && ["enemies", "bosses", "npcs"].includes(categoryOf(sourceEntry));
    const method = v.method === "Dropped by" && !creature ? "Obtained from" : (v.method || "Obtained from");
    return {
      title: method,
      meta: [v.source, v.chance, v.quantity ? `Qty ${v.quantity}` : ""].filter(Boolean).join(" · "),
    };
  });
}

function dropItems(x) {
  return (x.drops || []).map((v) => ({
    title: v.name,
    meta: [v.chance, v.quantity ? `Qty ${v.quantity}` : "", v.source].filter(Boolean).join(" · "),
  }));
}

function entryLink(entry) {
  return `<button type="button" class="inline-entry-link" data-entry-link="${esc(entry.id)}">${esc(plain(entry.name))}</button>`;
}


function variantSection(x) {
  const variants = Array.isArray(x.variants) ? x.variants : [];
  if (!variants.length) return "";
  return `<section class="detail-section"><h3>Enemy variants</h3><div class="variant-list">`
    + variants.map((variant) => {
      const stats = Object.entries(variant.stats || {})
        .filter(([, value]) => value !== null && value !== "")
        .map(([key, value]) => `<span><b>${esc(key)}:</b> ${esc(value)}</span>`)
        .join(" · ");
      return `<article class="variant-row"><strong>${esc(plain(variant.name))}</strong>`
        + (stats ? `<p class="detail-description">${stats}</p>` : "")
        + `</article>`;
    }).join("")
    + `</div></section>`;
}

function renderDetail(x) {
  const panel = $("#details");
  const category = categoryOf(x);
  const name = plain(x.name);
  const rawDescription = (isGenericText(x.description) ? "" : plain(x.description)) || setDescription(x);
  const description = shortDescription(rawDescription);
  const related = (x.related || []).map((id) => state.index.get(String(id))).filter(Boolean).map((v) => ({
    title: plain(v.name), html: entryLink(v), meta: CATEGORY_NAMES[categoryOf(v)] || categoryOf(v),
  }));
  const biomeCreatures = category === "biomes"
    ? state.data.filter((y) => ["enemies", "npcs", "bosses"].includes(categoryOf(y))
        && plain(stat(y, "Environment", "Biome")).toLowerCase().includes(name.toLowerCase()))
      .slice(0, 30).map((y) => ({ title: plain(y.name), html: entryLink(y), meta: CATEGORY_NAMES[categoryOf(y)] }))
    : [];
  const summon = x.summon
    ? `<section class="detail-section"><h3>Summoning & spawning</h3><p class="detail-description">${linkedText(x.summon)}</p></section>`
    : "";
  const source = x.sourceUrl
    ? `<section class="detail-section"><a class="detail-link" href="${esc(x.sourceUrl)}" target="_blank" rel="noopener">Open source wiki entry ↗</a></section>`
    : "";
  const rarity = rarityName(x);
  const sprite = spriteFor(x);
  const detailFallback = spriteFallbackFor(x, sprite);
  const spriteHtml = sprite
    ? `<img class="detail-sprite" src="${esc(sprite.url)}" ${detailFallback ? `data-fallback-src="${esc(detailFallback)}"` : ""} data-entry-id="${esc(x.id)}" alt="${esc(name)}" data-initials="${esc(initials(name))}" decoding="async" referrerpolicy="no-referrer">`
    : placeholder(x, true);

  panel.innerHTML = `<div class="detail-content" style="--rarity:${rarityColor(x)}">`
    + `<div class="detail-top"><span class="detail-type">${esc(CATEGORY_NAMES[category] || category)}</span>`
    + `<button type="button" class="back-button" data-close>← Back to results</button></div>`
    + `<div class="tooltip-frame">`
    + `<div class="detail-identity"><div class="detail-sprite-slot">${spriteHtml}</div>`
    + `<div><h2 class="detail-title">${esc(name)}</h2>`
    + `<p class="detail-rarity">${[rarity, stat(x, "Internal ID") ? "ID " + stat(x, "Internal ID") : ""].filter(Boolean).map(esc).join(" · ")}</p></div></div>`
    + `<div class="detail-actions"><button type="button" class="menu-button small" data-copy>Copy link</button></div>`
    + (description ? `<p class="detail-description">${linkedText(description, name)}</p>` : "")
    + combatSection(x)
    + (statRows(x) ? `<div class="stat-block">${statRows(x)}</div>` : "")
    + `</div>`
    + summon
    + recipeSection(x)
    + listSection(category === "vanity" ? "Vanity set & pieces" : "Armor set & pieces", armorSetItems(x))
    + listSection("Used in", usedIn(x))
    + listSection("Obtaining", obtainingItems(x))
    + listSection("Drops", dropItems(x))
    + (x.dropNotes ? `<section class="detail-section"><p class="detail-description">${linkedText(x.dropNotes)}</p></section>` : "")
    + listSection("Creatures found here", biomeCreatures)
    + listSection("Related entries", related)
     + variantSection(x)
    + source
    + "</div>";
  panel.scrollTop = 0;
}

function renderDetailForSelection() {
  if (!state.selected) return showEmptyDetail();
  const current = state.index.get(String(state.selected.id));
  if (current) renderDetail(current);
  else showEmptyDetail();
}

function showEmptyDetail() {
  const panel = $("#details");
  panel.innerHTML = '<div class="detail-empty"><div class="detail-slot-large" aria-hidden="true"></div>'
    + '<h2>Select an entry</h2><p>Stats, recipes, drops, and other reference data appear here.</p></div>';
  document.body.classList.remove("detail-open");
}

function setHash(id) {
  const next = id ? `#entry=${encodeURIComponent(id)}` : location.pathname + location.search;
  if (location.hash !== (id ? next : "") ) history.replaceState(null, "", next);
}

function openEntry(id, { fromHash = false, focusPanel = true } = {}) {
  const target = state.index.get(String(id));
  if (!target) return;
  state.selected = target;
  renderDetail(target);
  markSelected();
  document.body.classList.add("detail-open");
  if (!fromHash) setHash(target.id);
  if (focusPanel) $("#details [data-close]")?.focus({ preventScroll: true });
}

function closeDetail({ returnFocus = true } = {}) {
  const previous = state.selected;
  state.selected = null;
  showEmptyDetail();
  markSelected();
  setHash(null);
  document.body.classList.remove("detail-open");
  if (returnFocus && previous) document.querySelector(`[data-open="${CSS.escape(String(previous.id))}"]`)?.focus({ preventScroll: true });
}

function openFromHash() {
  const match = location.hash.match(/^#entry=(.+)$/);
  if (!match) return;
  const id = decodeURIComponent(match[1]);
  if (state.index.has(id)) openEntry(id, { fromHash: true, focusPanel: false });
}

window.addEventListener("hashchange", () => {
  if (location.hash.startsWith("#entry=")) openFromHash();
  else if (state.selected) closeDetail({ returnFocus: false });
  resetListScroll();
});
window.addEventListener("popstate", resetListScroll);

/* ---------- Interactions ---------- */

$("#entries").addEventListener("click", (event) => {
  const slot = event.target.closest("[data-open]");
  if (slot) openEntry(slot.dataset.open);
});

$("#details").addEventListener("click", async (event) => {
  const link = event.target.closest("[data-entry-link]");
  if (link) return openEntry(link.dataset.entryLink);
  if (event.target.closest("[data-close]")) return closeDetail();
  const copy = event.target.closest("[data-copy]");
  if (copy) {
    try {
      await navigator.clipboard.writeText(location.href);
      copy.textContent = "Copied";
    } catch {
      copy.textContent = "Copy failed";
    }
    setTimeout(() => { copy.textContent = "Copy link"; }, 1600);
  }
});

$("#random").addEventListener("click", () => {
  const rows = state.rows.length ? state.rows : filtered();
  if (!rows.length) return;
  const pick = rows[Math.floor(Math.random() * rows.length)];
  if (pick.id) {
    const index = rows.indexOf(pick);
    if (index >= state.visible) state.visible = index + 1;
    render();
    openEntry(pick.id);
    queueMicrotask(resetListScroll);
    setTimeout(resetListScroll, 0);
  }
});

// Arrow keys move between inventory slots, like moving through an inventory grid.
$("#entries").addEventListener("keydown", (event) => {
  const keys = ["ArrowRight", "ArrowLeft", "ArrowDown", "ArrowUp", "Home", "End"];
  if (!keys.includes(event.key)) return;
  const slots = [...document.querySelectorAll("#entries .slot-entry")];
  const current = slots.indexOf(document.activeElement);
  if (current < 0) return;
  const columns = Math.max(1, getComputedStyle($("#entries")).gridTemplateColumns.split(" ").length);
  let next = current;
  if (event.key === "ArrowRight") next = current + 1;
  if (event.key === "ArrowLeft") next = current - 1;
  if (event.key === "ArrowDown") next = current + columns;
  if (event.key === "ArrowUp") next = current - columns;
  if (event.key === "Home") next = 0;
  if (event.key === "End") next = slots.length - 1;
  next = Math.max(0, Math.min(slots.length - 1, next));
  if (next !== current) {
    event.preventDefault();
    slots[next].focus();
    slots[next].scrollIntoView({ block: "nearest" });
  }
});

let searchTimer = null;
$("#search").addEventListener("input", (event) => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(() => {
    state.query = event.target.value.trim();
    state.selected = null;
    state.visible = 180;
    render();
  }, 120);
});

$("#category").addEventListener("change", (event) => {
  state.category = event.target.value;
  state.weaponClass = "all";
  state.selected = null;
  state.visible = 180;
  render();
});

$("#weapon-class").addEventListener("change", (event) => {
  state.weaponClass = event.target.value;
  state.selected = null;
  state.visible = 180;
  render();
});

$("#sort").addEventListener("change", (event) => {
  state.sort = event.target.value;
  state.visible = 180;
  render();
});

$("#clear").addEventListener("click", () => {
  state.query = "";
  state.category = "all";
  state.weaponClass = "all";
  state.sort = "name";
  state.selected = null;
  state.visible = 180;
  $("#search").value = "";
  $("#category").value = "all";
  $("#sort").value = "name";
  render();
});

document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && state.selected) {
    closeDetail();
    return;
  }
  const typing = event.target instanceof HTMLInputElement || event.target instanceof HTMLTextAreaElement
    || event.target instanceof HTMLSelectElement || event.target?.isContentEditable;
  if (event.key === "/" && !typing && !event.ctrlKey && !event.metaKey && !event.altKey) {
    event.preventDefault();
    $("#search").focus();
  }
});

load().catch(() => {
  $("#database-status").textContent = "Database unavailable";
  $("#database-status").previousElementSibling?.classList.add("error");
  $("#entries").innerHTML = '<p class="load-error" role="alert"><b>The index could not load.</b> Check your connection and reload the page.</p>';
});
