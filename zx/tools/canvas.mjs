// A canvas of 256 x 192 that remembers the Spectrum colour of every pixel: 0-7, bright ones 8-15.
// The web lays half-transparent black over the field and draws scanlines. A Spectrum has neither, so both are left out.
const COLOURS = new Map()
for (const [bright, v] of [[8, 'FF'], [0, 'CD']]) for (let i = 0; i < 8; i++) COLOURS.set('#' + [2, 4, 1].map((bit) => i & bit ? v : '00').join(''), i ? i + bright : 0)

export class Canvas {
  canvas = { width: 256, height: 192 }; px = new Uint8Array(256 * 192); globalAlpha = 1; fillStyle = '#000000'; imageSmoothingEnabled = false
  fillRect(x, y, w, h) {
    const colour = COLOURS.get(this.fillStyle.toUpperCase())
    if (this.globalAlpha < 1 || colour === undefined) return
    for (let r = Math.max(y, 0); r < Math.min(y + h, 192); r++) for (let c = Math.max(x, 0); c < Math.min(x + w, 256); c++) this.px[r * 256 + c] = colour
  }
  save() {} restore() {} beginPath() {} setTransform() {}
}
