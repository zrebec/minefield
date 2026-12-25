// web.mjs <bundle of web.ts> <out.json>: everything build.py needs, taken from the running code of the web game.
import { writeFileSync } from 'node:fs'
import { Canvas } from './canvas.mjs'
const web = await import(process.argv[2])
const shot = (draw) => { const c = new Canvas(); draw(c); return [...c.px].map((v) => v.toString(16)).join('') }
const plain = (pack) => Object.fromEntries(Object.entries(pack).filter(([k, v]) => !k.includes('A11Y') && typeof v !== 'function'))
const bytes = Object.fromEntries(Object.entries(web.sprites).filter(([, v]) => v instanceof Uint8Array).map(([k, v]) => [k, [...v]]))
const tile = (t) => ({ sprite: [...t.sprite], ink: t.ink, paper: t.paper })
const S = web.sprites, tiles = {}
for (const terrain of ['grass', 'snow', 'dust']) for (const v of ['a', 'b']) {
  tiles[`ground-${terrain}-${v}`] = tile(S.makeTileGround(v, terrain)); tiles[`visited-${terrain}-${v}`] = tile(S.makeTileVisited(v, terrain))
}
for (const part of ['eave', 'brick', 'side', 'window', 'concrete', 'chimney']) tiles[part] = tile(S.makeTileBuilding(part))
tiles.exploded = tile(S.TILE_EXPLODED); tiles.fence = tile(S.makeTileFence())
for (const k of web.GEM_KINDS) tiles[`gem-${k.id}`] = tile(S.makeTileGem(k.id, k.color))
const config = Object.fromEntries(Object.entries(web).filter(([k, v]) => /^[A-Z][A-Z_0-9]+$/.test(k) && k !== 'C' && k !== 'SAVE_SECRET' && !(v instanceof Uint8Array)))
writeFileSync(process.argv[3], JSON.stringify({
  config, bytes, tiles, C: web.C, scr: [...web.MINEFIELD_LOADING_SCR],
  story: [0, 1, 2, 3, 4].map((card) => shot((c) => web.intro.renderStoryCard(c, card, 0, false))),
  title: shot((c) => web.renderer.renderIntro(c, false, 0)),
  en: plain(web.en), sk: plain(web.sk),
}))
