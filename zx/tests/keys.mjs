// keys.mjs <bundle of the web game> <seed> <frames> : somebody plays with the keyboard of the web game. One line for each frame:
// the keys that are down, and what the game reads from them.
const listen = {}
globalThis.window = { addEventListener: (what, f) => (listen[what] ??= []).push(f) }
const { input } = await import(process.argv[2].startsWith('/') ? process.argv[2] : process.cwd() + '/' + process.argv[2])
input.initInput()
let dice = +process.argv[3] * 7919 + 13
const roll = (n) => { dice = Math.imul(dice ^ dice >>> 15, 2246822519) + 0x9E3779B9 | 0; const t = Math.imul(dice ^ dice >>> 13, 3266489917); return ((t ^ t >>> 16) >>> 0) % n }
const KEYS = ['ArrowUp', 'ArrowRight', 'ArrowDown', 'ArrowLeft', 'f', 'p', 'Shift'], DIRS = ['up', 'right', 'down', 'left']
const down = new Set(), since = {}, number = (d) => DIRS.indexOf(d) + 1
let calm = 0
for (let i = 0; i < +process.argv[4]; i++) {
  if (calm > 0) calm--
  else if (roll(9) === 0) {                                     // one key goes down or up between two frames
    const key = KEYS[roll(KEYS.length)], up = down.has(key)
    if ((up || down.size < 3) && i - (since[key] ?? -9) > 3) {  // nobody is quicker than that
      since[key] = i
      up ? down.delete(key) : down.add(key)
      listen[up ? 'keyup' : 'keydown'].forEach((f) => f({ key, shiftKey: down.has('Shift'), repeat: false, preventDefault() {} }))
    }
    if (roll(6) === 0) calm = 20 + roll(90)                     // and sometimes they stay as they are, so that it repeats
  }
  const dir = input.tickMovement(20, 220), held = input.isHeld('Shift')
  console.log(JSON.stringify([[...down].map((k) => KEYS.indexOf(k)), dir && !held ? number(dir) : 0, +input.consumeFlag(), number(input.consumeDirFlag()), +input.consumePause()]))
}
