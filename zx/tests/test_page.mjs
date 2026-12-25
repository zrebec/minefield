// The third emulator, the one inside build/minefield-zx.html: the whole game must look the same there as well.
//   node test_page.mjs <walk-sk.json from test_walk.py>
// And on its 128K the sound chip must be told the same music as build/title.json from test_music.py says.
import { createHash } from 'node:crypto'
import fs from 'node:fs'
import vm from 'node:vm'
const html = fs.readFileSync(new URL('../build/minefield-zx.html', import.meta.url), 'utf8')
const [z80, spectrum, page] = [...html.matchAll(/<script>([^]*?)<\/script>/g)].map((m) => m[1])
const data = page.match(/const DATA = (.*)/)[1]
const machine = (kind) => vm.runInNewContext(`${z80}\n${spectrum}\nconst DATA = ${data}\nnew Spectrum(bytes(DATA.games[${kind}]), bytes(DATA.screen), ${kind === 128})`, { atob, Uint8Array })
const zx = machine(48)
const frames = (n) => { while (n--) zx.frame() }
const keys = JSON.parse(fs.readFileSync(process.argv[2]))
frames(30)
let same = 0
keys.forEach(([key, down, up, wanted], i) => {
  for (const one of key) zx.down(one)
  frames(down)
  for (const one of key) zx.up(one)
  frames(up)
  if (!wanted) return
  if (createHash('md5').update(zx.mem.subarray(0x4000, 0x5b00)).digest('hex') !== wanted) { console.error(`key ${i} of ${keys.length}: another screen`); process.exit(1) }
  same++
})
for (const kind of [48, 128]) {                                                    // the page writes its date over the one of the tape
  const own = machine(kind), at = JSON.parse(data).date[kind]
  if (own.mem.subarray(at, at + 8).join('') !== '20270101') { console.error(`${kind}K: no date at ${at}`); process.exit(1) }
}
const music = JSON.parse(fs.readFileSync(new URL('../build/title.json', import.meta.url))), other = machine(128)
let late = 0, heard
do { other.frame(); heard = [...other.ay.subarray(0, 11)].join() } while (heard !== music[0].join() && ++late < 100)
music.forEach((wanted, i) => {
  if (i) { other.frame(); heard = [...other.ay.subarray(0, 11)].join() }
  if (heard !== wanted.join()) { console.error(`frame ${i} of the music: ${heard} instead of ${wanted}`); process.exit(1) }
})
// a pause goes onto the tape of the page and comes back on the other machine
const one = machine(48)
const press = (m, key, wait = 40) => { m.frame(); m.down(key); for (let i = 0; i < 5; i++) m.frame(); m.up(key); for (let i = 0; i < wait; i++) m.frame() }
const run = (m) => createHash('md5').update(m.mem.subarray(0xe0c0, 0xe380)).update(m.mem.subarray(0xf05a, 0xf0ec)).digest('hex')
let saves = 0
one.onsave = () => saves++
press(one, 'R', 40)
for (let i = 0; i < 10; i++) press(one, 'A')                                       // the story
press(one, '-', 900)
for (const key of 'AQPHS') press(one, key)
press(one, 'e', 100); press(one, 'A')
if (saves !== 1 || one.tape.length !== 2 || one.tape[1].length !== 805 || one.mem[0xf0a0] !== 2) { console.error(`saved ${saves} times, ${one.tape.map((b) => b.length)}`); process.exit(1) }
for (const kind of [48, 128]) {
  const two = machine(kind)
  press(two, '-'); press(two, 'J'); press(two, '_')                                 // nothing on the tape: only SPACE leads back
  two.tape = JSON.parse(JSON.stringify([[255, 1, 2], ...one.tape]))                 // and something else before it
  press(two, 'J', 200)
  if (run(one) !== run(two)) { console.error(`${kind}K: another run came from the tape`); process.exit(1) }
  if (kind === 48 && Buffer.compare(one.mem.subarray(0x4000, 0x5b00), two.mem.subarray(0x4000, 0x5b00))) { console.error('another picture'); process.exit(1) }
}
console.log(JSON.stringify({ emulator: 'page', music_frames: music.length, keys: keys.length, identical_screens: same }))
