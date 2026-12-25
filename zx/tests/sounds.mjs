// sounds.mjs <bundle of the web game> : every sound of the web game as [Hz, start in ms, length in ms], from a pretended AudioContext
const told = []
globalThis.AudioContext = class {
  currentTime = 0; state = 'running'; destination = {}
  constructor() { globalThis.sound = this }
  param(value = 0) { return { value, setValueAtTime(v) { this.value = v; return this }, linearRampToValueAtTime() { return this }, exponentialRampToValueAtTime() { return this }, cancelScheduledValues() {}, cancelAndHoldAtTime() {} } }
  node(more) { return { connect(to) { return to }, disconnect() {}, addEventListener() {}, ...more } }
  createGain() { return this.node({ gain: this.param(1) }) }
  createStereoPanner() { return this.node({ pan: this.param() }) }
  createOscillator() {
    const now = this.currentTime
    return this.node({ frequency: this.param(440), type: '', start(at) { this.at = at ?? now }, stop(at) { if (this.at !== undefined && !this.done) { this.done = 1; told.push([Math.round(this.frequency.value * 10) / 10, Math.round((this.at - now) * 1000), Math.round((at - this.at) * 1000)]) } } })
  }
}
const { audio, DAY_STEPS } = await import(process.argv[2].startsWith('/') ? process.argv[2] : process.cwd() + '/' + process.argv[2])
audio.initAudio()
const out = {}
const take = (name, play) => { globalThis.sound.currentTime += 60; told.length = 0; play(); out[name] = told.map((t) => [...t]) }
for (let i = 1; i <= 8; i++) take(`s_warn${i - 1}`, () => audio.playWarning(i))
for (let i = 1; i <= 9; i++) take(`s_gem${i - 1}`, () => audio.playGemCollect(i))
;[[0, -1], [1, 0], [0, 1], [-1, 0]].forEach(([c, r], i) => take(`s_flag${i}`, () => audio.playFlagBlip(c, r)))
take('s_unflag', () => audio.playFlagRemoveBlip()); take('s_blocked', () => audio.playBlockedMove())
take('s_pause', () => audio.playPauseCue(true)); take('s_resume', () => audio.playPauseCue(false))
take('s_life', () => audio.playExtraLife()); take('s_reveal', () => audio.playReveal()); take('s_done', () => audio.playWin()); take('s_over', () => audio.playGameOver())
;['grass', 'snow', 'dust'].forEach((t, i) => take(`s_step${i}`, () => audio.playFootstep(t)))
take('s_click', () => audio.playTypeClick()); take('s_jingle', () => audio.playStartupJingle())
for (let row = -5; row <= 5; row++) take(`sonar${row}`, () => audio.playSonarSweep([{ dCol: 0, dRow: row, dist: Math.max(Math.abs(row), 1) }]))
take('s_clear', () => audio.playSonarSweep([]))
for (let row = -17; row <= 17; row++) take(`exit${row}`, () => audio.playExitBeacon(10, row))
console.log(JSON.stringify(out))
