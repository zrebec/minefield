// fields.mjs <bundle> <first date> <days> <step> : the daily fields of the web game, a line of JSON for each date and level
const web = await import(process.argv[2].startsWith('/') ? process.argv[2] : process.cwd() + '/' + process.argv[2])
const [first, days, step] = [process.argv[3], +process.argv[4], +process.argv[5]]
const GEMS = { red: 4, cyan: 5, gold: 6, green: 7 }, MINES = { normal: 8, cluster: 9, beacon: 10 }
for (let i = 0; i < days; i++) {
  const date = new Date(Date.parse(first + 'T12:00:00Z') + i * step * 864e5).toISOString().slice(0, 10)
  for (let level = 0; level < 10; level++) {
    const s = web.createGame(level, 0, `${date}:L${level}`)
    const cells = []
    for (let row = 0; row < 18; row++) for (let col = 0; col < 32; col++) {
      const t = s.map.getTile(col, row)
      cells.push(t.id === 'ground' ? 0 : t.id === 'visited' ? 1 : t.id === 'gem' ? GEMS[t.metadata.gemKind] : t.id === 'mine' ? MINES[t.metadata.mineType] : t.id === 'fence' ? 16 : 'b')
    }
    // a building is told apart by its picture
    const look = []
    for (let row = 0; row < 18; row++) for (let col = 0; col < 32; col++) { const t = s.map.getTile(col, row); look.push(t.id === 'building' ? [...t.sprite].join() + t.ink : 0) }
    console.log(JSON.stringify({ date, level, cells, look, start: s.startRow, exit: s.exitRow, terrain: ['grass', 'snow', 'dust'].indexOf(s.terrain), first: s.nextAircraftMs, mines: s.totalMines, lives: s.lives }))
  }
}
