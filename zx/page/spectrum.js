// Everything around the Z80 in a Spectrum 48K: picture, keyboard, one-bit speaker, and the AY chip of a 128K when it is
// asked for. No contention and no ROM: the two routines of it that the game calls, for the tape, are done by `rom`.
const FRAME = 69888, CLOCK = 3500000
const bytes = (text) => Uint8Array.from(atob(text), (c) => c.charCodeAt(0))
const LEVEL = (v, bright) => v ? (bright ? 255 : 215) : 0
const COLOURS = Array.from({ length: 16 }, (_, i) => [LEVEL(i & 2, i > 7), LEVEL(i & 4, i > 7), LEVEL(i & 1, i > 7)])

const KEYROWS = { 0xfe: 'cZXCV', 0xfd: 'ASDFG', 0xfb: 'QWERT', 0xf7: '12345', 0xef: '09876', 0xdf: 'POIUY', 0xbf: 'eLKJH', 0x7f: '_sMNB' }

class Spectrum {
  constructor(program, screen, chip = false) {
    this.chip = chip; this.ay = new Uint8Array(16); this.register = 0
    this.mem = new Uint8Array(65536)
    this.mem.set(screen, 0x4000); this.mem.set(program, 0x8000)
    this.held = new Map(); this.since = {}; this.count = 0; this.border = 0
    this.bit = 0; this.edges = [] // the speaker: its bit when the frame began and the moments when it turned
    this.cpu = new Z80(this.mem, { in: (port) => this.read(port), out: (port, v) => this.write(port, v) })
    this.cpu.pc = 0x8000
    this.next = FRAME
    this.tape = []; this.wound = 0; this.onsave = () => {} // the blocks of the last save, each with its flag in front
  }
  rom() { // SA-BYTES and LD-BYTES behind their first instructions: IX = where, DE = how many, carry = done
    const c = this.cpu, r = c.r, where = c.ix, long = c.pair(1), space = this.held.has('_')
    const back = (done) => { c.t += FRAME; r[6] = r[6] & 254 | done; c.pc = c.pop() }
    if (c.pc === 0x04c6) {
      if (!r[7]) this.tape = [] // a new header: the recorder starts from the beginning
      this.tape.push([r[7], ...this.mem.subarray(where, where + long)]); this.wound = 0
      if (r[7]) this.onsave(this.tape)
      back(1)
    } else if (space) back(0)
    else if (!this.tape.length) c.t = this.next // nothing but noise
    else {
      const block = this.tape[this.wound++ % this.tape.length], fits = block[0] === c.alt[7] && block.length === long + 1
      if (fits) this.mem.set(block.slice(1), where)
      back(fits ? 1 : 0)
    }
  }
  read(port) {
    let v = 255
    if (this.chip && (port & 0xc002) === 0xc000) return this.ay[this.register]
    if (port & 1) return v
    for (const [row, keys] of Object.entries(KEYROWS))
      if (!(port >> 8 & ~row & 255)) for (let i = 0; i < 5; i++) if (this.held.has(keys[i])) v &= ~(1 << i)
    return v
  }
  write(port, v) {
    if (this.chip && (port & 0xc002) === 0xc000) this.register = v & 15
    else if (this.chip && (port & 0xc002) === 0x8000) this.ay[this.register] = v
    if (!(port & 1)) {
      this.border = v & 7
      if ((v >> 4 & 1) !== (this.bit + this.edges.length & 1)) this.edges.push(this.cpu.t - this.next + FRAME)
    }
  }
  down(key) { this.held.set(key, Infinity); this.since[key] = this.count }
  up(key) { // a short tap still lasts three frames, a longer one ends with the release
    if (!this.held.has(key)) return
    const until = this.since[key] + 3
    if (until > this.count) this.held.set(key, until); else this.held.delete(key)
  }
  frame() {
    const c = this.cpu
    this.bit = this.bit + this.edges.length & 1; this.edges.length = 0
    c.interrupt()
    while (c.t < this.next) { if (c.halted) { c.t = this.next; break } if (c.pc < 0x4000) this.rom(); else c.step() }
    this.next += FRAME; this.count++
    for (const [key, until] of this.held) if (this.count >= until) this.held.delete(key)
  }
  draw(ctx) {
    const image = ctx.createImageData(256, 192), px = image.data, m = this.mem, flash = this.count >> 4 & 1
    for (let y = 0, o = 0; y < 192; y++) for (let x = 0; x < 32; x++) {
      const bits = m[0x4000 | (y & 192) << 5 | (y & 7) << 8 | (y & 56) << 2 | x], a = m[0x5800 + (y >> 3) * 32 + x]
      const swap = a & 128 && flash, bright = a >> 3 & 8, ink = COLOURS[(a & 7) + bright], paper = COLOURS[(a >> 3 & 7) + bright]
      for (let b = 128; b; b >>= 1, o += 4) { const c = !(bits & b) === !swap ? paper : ink; px[o] = c[0]; px[o + 1] = c[1]; px[o + 2] = c[2]; px[o + 3] = 255 }
    }
    ctx.putImageData(image, 0, 0)
  }
}

// The one-bit speaker: how much of each sample the bit was on, without the sharpest edges and without the constant part.
class Beeper {
  soft = 0; still = 0
  play({ bit, edges }, out) {
    const step = FRAME / out.length
    let from = 0
    for (const edge of [...edges, FRAME]) {
      const to = Math.min(edge, FRAME) / step
      if (bit) for (let i = Math.floor(from); i < to; i++) out[i] += Math.min(to, i + 1) - Math.max(from, i)
      from = to; bit ^= 1
    }
    for (let i = 0; i < out.length; i++) {
      this.soft += (out[i] - this.soft) * 0.5; this.still += (this.soft - this.still) * 0.01
      out[i] = (this.soft - this.still) * 0.6
    }
  }
}

// The AY-3-8912: three tones and one noise. The game never uses the envelope. Each sample is the mean of eight steps.
class Chip {
  static LOUD = [0, 0.00999, 0.01445, 0.02106, 0.0307, 0.04555, 0.0645, 0.10736, 0.12659, 0.20499, 0.29221, 0.37284, 0.49253, 0.63532, 0.80558, 1]
  phase = [0, 0, 0]; hiss = 0; dice = 1; still = 0
  play(ay, out) {
    const steps = 8, clock = 1773400 / 16 * FRAME / CLOCK / out.length / steps // tone periods of 1 in a step
    const speed = [0, 1, 2].map((v) => clock / Math.max(ay[2 * v] | (ay[2 * v + 1] & 15) << 8, 1))
    const loud = [0, 1, 2].map((v) => Chip.LOUD[ay[8 + v] & 15]), noise = clock / Math.max(ay[6] & 31, 1), mixer = ay[7]
    for (let i = 0; i < out.length; i++) {
      let sum = 0
      for (let n = 0; n < steps; n++) {
        this.hiss += noise
        while (this.hiss >= 1) { this.hiss--; this.dice = this.dice >> 1 | ((this.dice ^ this.dice >> 3) & 1) << 16 }
        for (let v = 0; v < 3; v++) {
          this.phase[v] += speed[v]
          if (this.phase[v] >= 1) this.phase[v] %= 1
          if ((this.phase[v] < 0.5 || mixer >> v & 1) && (this.dice & 1 || mixer >> v + 3 & 1)) sum += loud[v]
        }
      }
      sum /= steps
      this.still += (sum - this.still) * 0.002
      out[i] += (sum - this.still) * 0.4
    }
  }
}

// One buffer a frame.
class Sound {
  constructor() { this.ctx = new AudioContext(); this.at = 0; this.beeper = new Beeper(); this.chip = new Chip() }
  frame(machine) {
    if (this.ctx.state !== 'running') return // nothing may pile up while the clock stands
    const rate = this.ctx.sampleRate, buffer = this.ctx.createBuffer(1, Math.round(rate * FRAME / CLOCK), rate)
    this.beeper.play(machine, buffer.getChannelData(0))
    if (machine.chip) this.chip.play(machine.ay, buffer.getChannelData(0))
    const now = this.ctx.currentTime
    if (this.at < now + 0.01 || this.at > now + 0.25) this.at = now + 0.05
    const source = this.ctx.createBufferSource()
    source.buffer = buffer; source.connect(this.ctx.destination); source.start(this.at); this.at += buffer.duration
  }
}
