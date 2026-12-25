// A Z80 small enough to read: every documented instruction the game uses, and its neighbours, with T-states.
// Checked against SkoolKit's simulator by tests/test_page.mjs: the same keys lead to the same screens.
class Z80 {
  constructor(mem, io) {
    this.m = mem; this.io = io; this.r = new Uint8Array(8) // B C D E H L F A
    this.alt = new Uint8Array(8); this.ix = this.iy = this.pc = 0; this.sp = 0xffff
    this.i = 0; this.im = 1; this.iff = false; this.halted = false; this.t = 0; this.eiWait = false
  }
  pair(p) { return this.r[p * 2] << 8 | this.r[p * 2 + 1] }
  setPair(p, v) { this.r[p * 2] = v >> 8; this.r[p * 2 + 1] = v }
  get hl() { return this.r[4] << 8 | this.r[5] }
  set hl(v) { this.r[4] = v >> 8; this.r[5] = v }
  rd(a) { return this.m[a & 0xffff] }
  wr(a, v) { a &= 0xffff; if (a >= 0x4000) this.m[a] = v }
  next() { const v = this.m[this.pc]; this.pc = this.pc + 1 & 0xffff; return v }
  word() { return this.next() | this.next() << 8 }
  push(v) { this.wr(--this.sp, v >> 8); this.wr(--this.sp, v & 255); this.sp &= 0xffff }
  pop() { const v = this.rd(this.sp) | this.rd(this.sp + 1) << 8; this.sp = this.sp + 2 & 0xffff; return v }
  interrupt() {
    if (!this.iff || this.eiWait) return false
    this.iff = false; this.halted = false
    this.push(this.pc)
    if (this.im === 2) { const v = this.i << 8 | 255; this.pc = this.rd(v) | this.rd(v + 1) << 8; this.t += 19 } else { this.pc = 56; this.t += 13 }
    return true
  }
  cond(y) { const f = this.r[6]; return [!(f & 64), f & 64, !(f & 1), f & 1, !(f & 4), f & 4, !(f & 128), f & 128][y] }
  szp(v) { let p = v; p ^= p >> 4; p ^= p >> 2; p ^= p >> 1; return v & 128 | (v ? 0 : 64) | (p & 1 ? 0 : 4) }
  alu(op, b) {
    const a = this.r[7], c = this.r[6] & 1
    let v, f
    if (op < 2) { const k = op === 1 ? c : 0; v = a + b + k; f = (v > 255 ? 1 : 0) | (a ^ b ^ v) & 16 | ((a ^ v) & (b ^ v) & 128) >> 5 }
    else if (op === 2 || op === 3 || op === 7) { const k = op === 3 ? c : 0; v = a - b - k; f = 2 | (v < 0 ? 1 : 0) | (a ^ b ^ v) & 16 | ((a ^ b) & (a ^ v) & 128) >> 5 }
    else { v = op === 4 ? a & b : op === 5 ? a ^ b : a | b; this.r[6] = this.szp(v) | (op === 4 ? 16 : 0); this.r[7] = v; return }
    v &= 255; this.r[6] = f | v & 128 | (v ? 0 : 64)
    if (op !== 7) this.r[7] = v
  }
  inc(v) { const n = v + 1 & 255; this.r[6] = this.r[6] & 1 | n & 128 | (n ? 0 : 64) | ((n & 15) ? 0 : 16) | (n === 128 ? 4 : 0); return n }
  dec(v) { const n = v - 1 & 255; this.r[6] = this.r[6] & 1 | 2 | n & 128 | (n ? 0 : 64) | ((n & 15) === 15 ? 16 : 0) | (n === 127 ? 4 : 0); return n }
  add16(a, b) { const v = a + b; this.r[6] = this.r[6] & 196 | (v > 65535 ? 1 : 0) | ((a ^ b ^ v) >> 8) & 16; return v & 65535 }
  shift(op, v) {
    const c = this.r[6] & 1
    const out = op & 1 ? v & 1 : v >> 7
    v = [v << 1 | v >> 7, v >> 1 | v << 7, v << 1 | c, v >> 1 | c << 7, v << 1, v >> 1 | v & 128, v << 1 | 1, v >> 1][op] & 255
    this.r[6] = this.szp(v) | out
    return v
  }
  step() {
    this.eiWait = false
    if (this.halted) { this.t += 4; return }
    let op = this.next(), idx = 0
    if (op === 0xdd || op === 0xfd) { idx = op; op = this.next(); this.t += 4 }
    const x = op >> 6, y = op >> 3 & 7, z = op & 7, p = y >> 1, q = y & 1, r = this.r
    const HL = () => idx ? (idx === 0xdd ? this.ix : this.iy) : this.hl
    const setHL = (v) => { v &= 65535; if (idx === 0xdd) this.ix = v; else if (idx) this.iy = v; else this.hl = v }
    const adr = () => { if (!idx) return this.hl; const d = this.next() << 24 >> 24; this.t += 8; return HL() + d & 65535 }
    const slot = [0, 1, 2, 3, 4, 5, -1, 7]
    const get = (n) => n === 6 ? (this.t += 3, this.rd(adr())) : idx && (n === 4 || n === 5) ? (n === 4 ? HL() >> 8 : HL() & 255) : r[slot[n]]
    const set = (n, v) => { if (idx && n === 4) setHL(v << 8 | HL() & 255); else if (idx && n === 5) setHL(HL() & 0xff00 | v); else r[slot[n]] = v }
    const rp = (n) => n === 2 ? HL() : n === 3 ? this.sp : this.pair(n)
    const setRp = (n, v) => { v &= 65535; if (n === 2) setHL(v); else if (n === 3) this.sp = v; else this.setPair(n, v) }
    this.t += 4
    if (x === 1) {
      if (op === 0x76) { this.halted = true; return }
      if (y === 6) { const a = adr(); this.wr(a, r[slot[z]]); this.t += 3 }
      else if (z === 6) { const a = adr(); r[slot[y]] = this.rd(a); this.t += 3 }
      else set(y, get(z))
      return
    }
    if (x === 2) { this.alu(y, get(z)); return }
    if (x === 0) switch (z) {
      case 0:
        if (y === 0) return
        if (y === 1) { [r[6], this.alt[6]] = [this.alt[6], r[6]]; [r[7], this.alt[7]] = [this.alt[7], r[7]]; return }
        { const d = this.next() << 24 >> 24
          this.t += 3
          let go = true
          if (y === 2) { this.t += 1; r[0]--; go = r[0] !== 0 } else if (y > 3) go = this.cond(y - 4)
          if (go) { this.pc = this.pc + d & 65535; this.t += 5 } }
        return
      case 1: if (q) { setHL(this.add16(HL(), rp(p))); this.t += 7 } else { setRp(p, this.word()); this.t += 6 } return
      case 2:
        if (p < 2) { const a = this.pair(p); q ? r[7] = this.rd(a) : this.wr(a, r[7]); this.t += 3; return }
        { const a = this.word()
          if (p === 3) { q ? r[7] = this.rd(a) : this.wr(a, r[7]); this.t += 9 }
          else { q ? setHL(this.rd(a) | this.rd(a + 1) << 8) : (this.wr(a, HL() & 255), this.wr(a + 1, HL() >> 8)); this.t += 12 } }
        return
      case 3: setRp(p, rp(p) + (q ? -1 : 1)); this.t += 2; return
      case 4: case 5: {
        const f = z === 4 ? 'inc' : 'dec'
        if (y === 6) { const a = adr(); this.wr(a, this[f](this.rd(a))); this.t += 7 } else set(y, this[f](get(y)))
        return }
      case 6: if (y === 6) { const a = adr(), v = this.next(); this.wr(a, v); this.t += idx ? 3 : 6 } else { set(y, this.next()); this.t += 3 } return
      case 7: {
        const a = r[7], f = r[6]
        if (y < 4) { const v = this.shift(y, a); r[6] = f & 196 | r[6] & 1; r[7] = v }
        else if (y === 5) { r[7] = ~a; r[6] = f | 18 }
        else if (y === 6) r[6] = f & 196 | 1
        else if (y === 7) r[6] = f & 196 | (f & 1 ? 16 : 1)
        else { // DAA
          const low = f & 16 || (a & 15) > 9 ? 6 : 0, high = f & 1 || a > 0x99 ? 0x60 : 0, v = f & 2 ? a - low - high : a + low + high
          r[7] = v; r[6] = this.szp(v & 255) | f & 2 | (high ? 1 : 0) | (a ^ v) & 16
        }
        return }
    }
    switch (z) {
      case 0: this.t += 1; if (this.cond(y)) { this.pc = this.pop(); this.t += 6 } return
      case 1:
        if (!q) { const v = this.pop(); this.t += 6; if (p === 3) { r[7] = v >> 8; r[6] = v } else setRp(p, v); return }
        if (p === 0) { this.pc = this.pop(); this.t += 6 }
        else if (p === 1) for (let k = 0; k < 6; k++) [r[k], this.alt[k]] = [this.alt[k], r[k]]
        else if (p === 2) this.pc = HL()
        else { this.sp = HL(); this.t += 2 }
        return
      case 2: { const a = this.word(); this.t += 6; if (this.cond(y)) this.pc = a; return }
      case 3:
        if (y === 0) { this.pc = this.word(); this.t += 6 }
        else if (y === 1) this.cb(idx)
        else if (y === 2) { this.io.out(r[7] << 8 | this.next(), r[7], this.t); this.t += 7 }
        else if (y === 3) { r[7] = this.io.in(r[7] << 8 | this.next()); this.t += 7 }
        else if (y === 4) { const v = this.pop(); this.push(HL()); setHL(v); this.t += 15 }
        else if (y === 5) { const v = this.hl; this.hl = this.pair(1); this.setPair(1, v) }
        else { this.iff = y === 7; this.eiWait = this.iff }
        return
      case 4: { const a = this.word(); this.t += 6; if (this.cond(y)) { this.push(this.pc); this.pc = a; this.t += 7 } return }
      case 5:
        if (!q) { this.push(p === 3 ? r[7] << 8 | r[6] : rp(p)); this.t += 7; return }
        if (p === 0) { const a = this.word(); this.push(this.pc); this.pc = a; this.t += 13; return }
        this.ed(); return
      case 6: this.alu(y, this.next()); this.t += 3; return
      case 7: this.push(this.pc); this.pc = y * 8; this.t += 7
    }
  }
  cb(idx) {
    let a = this.hl
    if (idx) { a = (idx === 0xdd ? this.ix : this.iy) + (this.next() << 24 >> 24) & 65535; this.t += 8 }
    const op = this.next(), x = op >> 6, y = op >> 3 & 7, z = op & 7, mem = idx || z === 6
    let v = mem ? this.rd(a) : this.r[z]
    this.t += 4
    if (x === 1) { this.t += mem ? 4 : 0; const b = v & 1 << y; this.r[6] = this.r[6] & 1 | 16 | (b ? b & 128 : 68); return }
    v = x === 0 ? this.shift(y, v) : x === 2 ? v & ~(1 << y) : v | 1 << y
    if (mem) { this.wr(a, v); this.t += 7 } else this.r[z] = v
  }
  ed() {
    const op = this.next(), y = op >> 3 & 7, z = op & 7, p = y >> 1, r = this.r
    this.t += 4
    if (op >> 6 === 1) switch (z) {
      case 0: { const v = this.io.in(r[0] << 8 | r[1]); if (y !== 6) r[y] = v; r[6] = r[6] & 1 | this.szp(v); this.t += 4; return }
      case 1: this.io.out(r[0] << 8 | r[1], y === 6 ? 0 : r[y], this.t); this.t += 4; return
      case 2: {
        const a = this.hl, b = p === 3 ? this.sp : this.pair(p), c = r[6] & 1, add = y & 1
        const v = add ? a + b + c : a - b - c, n = v & 65535
        r[6] = (v !== n ? 1 : 0) | (add ? 0 : 2) | n >> 8 & 128 | (n ? 0 : 64) | (a ^ b ^ v) >> 8 & 16 |
          ((add ? ~(a ^ b) : a ^ b) & (a ^ v) & 32768) >> 13
        this.hl = n; this.t += 7; return }
      case 3: {
        const a = this.word(), load = y & 1
        if (load) { const v = this.rd(a) | this.rd(a + 1) << 8; if (p === 3) this.sp = v; else this.setPair(p, v) }
        else { const v = p === 3 ? this.sp : this.pair(p); this.wr(a, v & 255); this.wr(a + 1, v >> 8) }
        this.t += 12; return }
      case 4: { const a = r[7]; r[7] = 0; this.alu(2, a); return }
      case 5: this.pc = this.pop(); this.t += 6; return
      case 6: this.im = [0, 0, 1, 2][y & 3]; return
      case 7:
        if (y === 0) { this.i = r[7]; this.t += 1; return }
        if (y === 3) { const v = this.t >> 2 & 127; r[7] = v; r[6] = r[6] & 1 | v & 128 | (v ? 0 : 64) | (this.iff ? 4 : 0); this.t += 1; return } // LD A,R: good enough for a throw of the dice
        if (y === 4 || y === 5) { // RRD, RLD
          const m = this.rd(this.hl), a = r[7]
          this.wr(this.hl, y === 4 ? a << 4 & 240 | m >> 4 : m << 4 & 240 | a & 15)
          r[7] = a & 240 | (y === 4 ? m & 15 : m >> 4); r[6] = r[6] & 1 | this.szp(r[7]); this.t += 10; return
        }
    }
    if (op === 0xb0 || op === 0xa0 || op === 0xb8 || op === 0xa8) { // LDIR, LDI, LDDR, LDD
      const d = op & 8 ? -1 : 1, bc = this.pair(0) - 1 & 65535
      this.wr(this.pair(1), this.rd(this.hl))
      this.hl = this.hl + d & 65535; this.setPair(1, this.pair(1) + d & 65535); this.setPair(0, bc)
      r[6] = r[6] & 193 | (bc ? 4 : 0); this.t += 8
      if (bc && op & 16) { this.pc = this.pc - 2 & 65535; this.t += 5 }
      return
    }
    throw Error(`ED ${op.toString(16)} at ${this.pc.toString(16)}`)
  }
}
if (typeof module !== 'undefined') module.exports = { Z80 }
