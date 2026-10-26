// Headless stand-in for the player "Tester". Stays online, respawns after death,
// reconnects if kicked. Does nothing else, so the world only changes through RCON.
const mineflayer = require('mineflayer')

const host = process.env.MC_HOST
const port = Number(process.env.MC_PORT || 25565)
const version = process.env.MC_VERSION

function start () {
  const bot = mineflayer.createBot({ host, port, version, username: 'Tester', auth: 'offline', hideErrors: false })
  bot.on('spawn', () => console.log(`[bot] spawned on ${host} as Tester (${version})`))
  bot.on('death', () => { console.log('[bot] died, respawning'); setTimeout(() => bot.respawn && bot.respawn(), 500) })
  bot.on('kicked', (r) => console.log('[bot] kicked', JSON.stringify(r)))
  bot.on('error', (e) => console.log('[bot] error', e.message))
  bot.on('end', (r) => { console.log('[bot] disconnected', r, '- reconnecting in 5s'); setTimeout(start, 5000) })
}
start()
