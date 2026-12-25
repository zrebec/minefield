// trace.mjs <bundle of the web game> <date> <level> <number of the player> [frames] [picture in every n-th] [sk] [{"red": 1 ..., "left": ms}] [human]
// Somebody plays a level of the web game at 50 frames a second. One line of JSON for each frame: what was asked for and
// what the rules made of it. test_rules.py asks the Spectrum for the same.
// `frame` is the order of things in gameLoop of src/main.ts, with the functions of the web game.
import { Canvas } from '../tools/canvas.mjs'
const [bundle, date, levelText, who, most, shots, language, bag, human] = process.argv.slice(2)
const heard = []
globalThis.AudioContext = class {
  currentTime = 0; state = 'running'; destination = {}; sampleRate = 44100
  constructor() { globalThis.sound = this }
  param(value = 0) { return { value, setValueAtTime(v) { this.value = v; return this }, linearRampToValueAtTime(v) { this.top = Math.max(this.top ?? 0, v); return this }, exponentialRampToValueAtTime() { return this }, cancelScheduledValues() {}, cancelAndHoldAtTime() {} } }
  createGain() { return { gain: this.param(1), connect(to) { return to }, disconnect() {} } }
  createStereoPanner() { return { pan: this.param(), connect(to) { return to }, disconnect() {} } }
  createBiquadFilter() { return { frequency: this.param(), Q: this.param(), connect(to) { return to }, disconnect() {} } }
  createOscillator() {
    const now = this.currentTime
    return { frequency: this.param(440), detune: this.param(), type: '', connect(to) { return to }, disconnect() {}, addEventListener() {},
      start(at) { this.at = at ?? now }, stop(at) { if (this.at !== undefined && !this.told) { this.told = 1; heard.push([Math.round(this.frequency.value), Math.round((this.at - now) * 1000), Math.round(((at ?? now) - this.at) * 1000)]) } } }
  }
  createBuffer(c, n) { return { getChannelData: () => new Float32Array(n) } }
  createBufferSource() { return { connect(to) { return to }, start() { heard.push(['noise']) }, stop() {}, disconnect() {}, addEventListener() {} } }
  resume() { return Promise.resolve() }
}
const web = await import(bundle.startsWith('/') ? bundle : process.cwd() + '/' + bundle)
const { player, airplane } = web
const DIRS = ['up', 'right', 'down', 'left'], STEP = [[0, -1], [1, 0], [0, 1], [-1, 0]]
const GEMS = { red: 4, cyan: 5, gold: 6, green: 7 }, MINES = { normal: 8, cluster: 9, beacon: 10 }
const { left, ...start } = JSON.parse(bag ?? '{}')
let s = web.createGame(+levelText, 0, `${date}:L${levelText}`, start)
if (left) s.timeLeftMs = left
if (language === 'sk') web.lang.cycleLocale()

// a small generator of its own, so that the same number is the same player
let dice = +who * 7919 + 13
const roll = (n) => { dice = Math.imul(dice ^ dice >>> 15, 2246822519) + 0x9E3779B9 | 0; const t = Math.imul(dice ^ dice >>> 13, 3266489917); return ((t ^ t >>> 16) >>> 0) % n }

const id = (c, r) => s.map.getTile(c, r)?.id
const open = (c, r) => c >= 0 && c < 32 && r >= 0 && r < 18 && !s.map.getTile(c, r).solid
/** Where he stands, or where the step that he is taking ends. */
const here = () => { const [x, y] = s.walkTween ? STEP[DIRS.indexOf(s.playerDir)] : [0, 0]; return [Math.min(s.playerCol + x, 31), s.playerRow + y] }
/** The first step of the shortest way over cells without mines to where `there` says yes. */
function way(there) {
  const [hc, hr] = here(), from = hr * 32 + hc, seen = new Map([[from, -1]]), queue = [from]
  for (const k of queue) {
    const c = k % 32, r = k >> 5
    if (k !== from && there(c, r)) { let at = k; while (seen.get(at) !== from) at = seen.get(at); return STEP.findIndex(([x, y]) => at === from + x + 32 * y) }
    STEP.forEach(([x, y]) => { const n = (r + y) * 32 + c + x; if (open(c + x, r + y) && id(c + x, r + y) !== 'mine' && !seen.has(n)) { seen.set(n, k); queue.push(n) } })
  }
  return -1
}
let goal = 'gem', marked = 0, idle = 5 + roll(10), rest = 0, home = 0
function wish() {
  const w = {}
  if (rest > 0) { rest--; return w }
  if (s.runState === 'paused') { if (roll(12) === 0) w.pause = 1; else if (roll(6) === 0) w.dir = 1 + roll(4); return w }
  if (s.phase !== 'playing') { if (roll(20) === 0) w.dir = 1 + roll(4); return w }
  if (roll(400) === 0) { w.pause = 1; return w }
  if (roll(60) === 0) w.flag = 1
  if (roll(80) === 0) w.dirflag = 1 + roll(4)
  if (roll(700) === 0) rest = roll(200)
  if (idle-- > 0) return w
  if (+who >= 100 && !s.walkTween && roll(3) === 0) {                               // a wild one: out at the left, onto clusters, flags on graves
    const [c, r] = here(), beside = (what) => STEP.findIndex(([x, y]) => what(s.map.getTile(c + x, r + y)))
    const grave = beside((t) => t?.id === 'exploded'), big = beside((t) => t?.metadata?.mineType === 'cluster')
    if (c === 0 && roll(2) === 0) { w.dir = 4; return w }
    if (grave >= 0) { w.dirflag = grave + 1; marked++; return w }
    if (big >= 0) { w.dir = big + 1; return w }
  }
  if (!s.walkTween || roll(5) === 0) {
    const [c, r] = here()
    if (roll(+who % 2 ? 25 : 60) === 0) {                                          // anywhere, sometimes onto a mine
      const d = roll(4), at = s.map.getTile(c + STEP[d][0], r + STEP[d][1])
      if (at?.id !== 'mine' || roll(+who % 3 ? 12 : 3) === 0) { w.dir = d + 1; return w }
    }
    if (goal === 'gem' && !s.map.findById('gem').length) goal = 'exit'
    if (roll(3000) === 0) goal = 'exit'
    if (+who >= 100 && marked < 3 * s.stats.deaths) {                               // first back to the grave
      const d = way((c, r) => STEP.some(([x, y]) => id(c + x, r + y) === 'exploded'))
      if (d >= 0) { w.dir = d + 1; return w }
    }
    let d = goal === 'gem' ? way((c, r) => id(c, r) === 'gem') : -1
    if (d < 0) d = c === 31 ? 1 : way((c, r) => c === 31 && r === s.exitRow)
    if (d >= 0) w.dir = d + 1
  }
  return w
}
const flagged = (r) => r && heard.push(['flag', r.action, r.dCol, r.dRow])
let bumped = -1000, clock = 0
const bump = () => { if (clock - bumped >= 250) { bumped = clock; heard.push(['blocked']) } }
function frame(w) {
  const dt = 20, dir = w.dir ? DIRS[w.dir - 1] : null, dirflag = w.dirflag ? DIRS[w.dirflag - 1] : null
  if (s.phase === 'playing') {
    if (s.runState === 'idle') {
      if (dir) { s.runState = 'running'; s.debugMode = false; if (player.movePlayer(s, dir) === 'blocked') bump() }
      if (w.flag) flagged(player.toggleFlag(s))
      if (dirflag) flagged(player.toggleFlag(s, dirflag))
    } else if (s.runState === 'running') {
      web.tickTimer(s, dt)
      if (w.pause) s.runState = 'paused'
      if (s.comboTimer > 0) { s.comboTimer -= dt; if (s.comboTimer <= 0) { s.comboTimer = 0; s.comboCount = 0 } }
      if (s.dropFlashTimer > 0) { s.dropFlashTimer -= dt; if (s.dropFlashTimer <= 0) { s.dropFlashTimer = 0; s.droppedMines = [] } }
      if (player.tickPlayer(s, dt) === 'blocked') bump()
      if (dir) { s.debugMode = false; if (player.movePlayer(s, dir) === 'blocked') bump() }
      if (w.flag) flagged(player.toggleFlag(s))
      if (dirflag) flagged(player.toggleFlag(s, dirflag))
      airplane.updateAirplane(s, dt)
      airplane.updateFriendlyPlane(s, dt)
    } else if (w.pause) s.runState = 'running'
  } else if (s.phase === 'exploding') {
    s.flashTimer -= dt
    if (s.flashTimer > 0) s.flashOn = Math.floor(s.flashTimer / 100) % 2 === 0
    else { s.flashOn = false; player.respawnPlayer(s) }
  }
}
const PHASES = ['playing', 'exploding', 'levelcomplete', 'gameover', 'won'], RUNS = ['idle', 'running', 'paused']
const plane = (p, row) => p ? [Math.round(p.x * 25), p.dir > 0 ? 1 : 0, row] : 0
function state() {
  const cells = []
  for (let r = 0; r < 18; r++) for (let c = 0; c < 32; c++) {
    const t = s.map.getTile(c, r)
    cells.push((t.id === 'ground' ? 0 : t.id === 'visited' ? 1 : t.id === 'exploded' ? 2 : t.id === 'gem' ? GEMS[t.metadata.gemKind] : t.id === 'mine' ? MINES[t.metadata.mineType] : 16) + (s.flags.has(r * 32 + c) ? 128 : 0))
  }
  for (const m of s.revealedMines) if (cells[m.row * 32 + m.col] & 8) cells[m.row * 32 + m.col] |= 64
  return {
    phase: PHASES.indexOf(s.phase), runs: RUNS.indexOf(s.runState), at: s.playerRow * 32 + s.playerCol, face: DIRS.indexOf(s.playerDir), walks: s.walkTween ? 1 : 0, buffer: s.bufferedDir ? DIRS.indexOf(s.bufferedDir) + 1 : 0,
    lives: Math.max(s.lives, 0), score: s.score, bag: ['red', 'cyan', 'gold', 'green'].map((k) => s.inventory[k] ?? 0), left: Math.round(s.timeLeftMs / 20), mines: s.totalMines - s.explodedMines,
    combo: s.comboCount, night: +s.isNight, cycle: s.cycleSteps, enemy: plane(s.airplane, s.airplane?.y / 8), friend: plane(s.friendlyPlane, s.friendlyPlane?.row),
    near: web.countAdjacentMines(s.map, s.playerCol, s.playerRow), far: web.countBeaconSignals(s.map, s.playerCol, s.playerRow), dropped: s.droppedMines.length,
    stats: [Math.round(s.stats.elapsedMs / 20), s.stats.steps, s.stats.backtrackSteps, s.stats.flagsPlaced, s.stats.flagsOnMines, s.stats.deaths, s.stats.gems, s.stats.bestCombo], cells,
  }
}
let last = [], pressed = 0
for (let i = 0; i < +(most ?? 6000); i++) {
  let w = wish()
  if (human) {                                                                      // one key at a time, and time to let go of it
    const first = Object.entries(w)[0]
    w = first && i - pressed >= 6 ? Object.fromEntries([first]) : {}
    if (first && i - pressed >= 6) pressed = i
  }
  heard.length = 0
  clock += 20
  if (globalThis.sound) globalThis.sound.currentTime = clock / 1000
  frame(w)
  const now = state(), cells = now.cells
  now.cells = cells.flatMap((v, k) => v === last[k] ? [] : [[k, v]])                 // only what has changed
  last = cells
  if (+shots && (i % +shots === 0 || now.phase > 1)) {                              // the picture, a letter for the colour of each pixel
    const c = new Canvas()
    s.blink = true
    if (s.airplane) s.airplane.warningBlink = true
    if (s.friendlyPlane) s.friendlyPlane.blink = true
    web.renderer.renderFrame(c, s, 0)
    now.shot = [...c.px].map((v) => v.toString(16)).join('')
  }
  process.stdout.write(JSON.stringify({ w, ...now }) + '\n')
  if (now.phase > 1) break
}
