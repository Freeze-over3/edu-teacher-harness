import { readFileSync, writeFileSync, unlinkSync } from 'node:fs'

const clientPath = 'packages/client-education/lib/client.js'
const source = readFileSync(clientPath, 'utf8')
const replacement = readFileSync('packages/client-education/lib/_lesson_state.js', 'utf8').trimEnd()

const startMarker = '\t\t\tconst [job, setJob] = useState(null);'
const endMarker = '\t\t\tconst confirm = async () => {'
const start = source.indexOf(startMarker)
const end = source.indexOf(endMarker, start)
if (start < 0 || end < 0) throw new Error(`markers not found start=${start} end=${end}`)

writeFileSync(clientPath, source.slice(0, start) + replacement + '\n\n' + source.slice(end), 'utf8')
unlinkSync('packages/client-education/lib/_lesson_state.js')
console.log('spliced lesson state', start, end)
