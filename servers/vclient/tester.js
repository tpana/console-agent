// Minimal vanilla-protocol stand-in for the player "Tester" (offline mode, no encryption).
// Used where Mineflayer has no data for the version (26.3) and, for consistency, on Phase 1's 26.1.2.
// Packet ids come from the server jar's own data-generator report (packets/<version>.json).
// It logs in, answers keep-alives/pings/teleports/chunk batches, says it has loaded, and
// respawns 0.5 s after dying, exactly like a client pressing "Respawn". It never moves on its own:
// there is no client-side physics, so Tester stays where the server puts it.
const net = require('net')
const zlib = require('zlib')
const crypto = require('crypto')

const HOST = process.env.MC_HOST
const PORT = Number(process.env.MC_PORT || 25565)
const PROTOCOL = Number(process.env.MC_PROTOCOL)
const IDS = require(`./packets/${process.env.MC_VERSION}.json`)
const NAME = 'Tester'
const TP_ECHO = process.env.MC_TP_ECHO === '1' // 26.3 changed accept_teleportation to echo the position

function varint (n) {
  const out = []
  n >>>= 0
  do { let b = n & 0x7f; n >>>= 7; if (n) b |= 0x80; out.push(b) } while (n)
  return Buffer.from(out)
}
function readVarint (buf, off) {
  let n = 0; let shift = 0; let b
  do {
    if (off >= buf.length) return null
    b = buf[off++]; n |= (b & 0x7f) << shift; shift += 7
  } while (b & 0x80)
  return [n, off]
}
const str = (s) => { const b = Buffer.from(s, 'utf8'); return Buffer.concat([varint(b.length), b]) }
function readStr (buf, off) { const [len, o] = readVarint(buf, off); return [buf.toString('utf8', o, o + len), o + len] }
// Network NBT (no root name): collect every string in DFS order, which for a text component gives
// its visible text plus translation keys/arguments. Enough to regex-match messages in checks.
function nbtStrings (buf) {
  // a network NBT text component (nameless root) -> [rendered text, bytes read]
  let o = 0
  const u8 = () => buf[o++]; const u16 = () => { const v = buf.readUInt16BE(o); o += 2; return v }
  const i32 = () => { const v = buf.readInt32BE(o); o += 4; return v }
  const str = () => { const n = u16(); const s = buf.toString('utf8', o, o + n); o += n; return s }
  function payload (t) {
    switch (t) {
      case 1: o += 1; return null; case 2: o += 2; return null; case 3: o += 4; return null; case 4: o += 8; return null
      case 5: o += 4; return null; case 6: o += 8; return null
      // read the length first: in `o += i32()` the old o is read before i32() advances it
      case 7: { const n = i32(); o += n; return null }
      case 8: return str()
      case 9: { const et = u8(); const n = i32(); const l = []; for (let i = 0; i < n; i++) l.push(payload(et)); return l }
      case 10: { const c = {}; for (;;) { const ct = u8(); if (ct === 0) break; const k = str(); c[k] = payload(ct) } return c }
      case 11: { const n = i32(); o += 4 * n; return null } case 12: { const n = i32(); o += 8 * n; return null }
    }
    return null
  }
  function render (c) {
    if (c === null || c === undefined) return ''
    if (typeof c === 'string') return c
    if (Array.isArray(c)) return c.map(render).join('')
    let s = c.text !== undefined ? render(c.text) : c[''] !== undefined ? render(c['']) : ''
    if (c.translate) s += (c.fallback || c.translate) + (Array.isArray(c.with) ? ' ' + c.with.map(render).join(' ') : '')
    if (Array.isArray(c.extra)) s += c.extra.map(render).join('')
    return s
  }
  const t = u8()
  return [render(payload(t)), o]
}
const fs = require('fs')
const LOG = process.env.MC_CHAT_LOG
function capture (kind, text) {
  if (!LOG) return
  try { fs.appendFileSync(LOG, `${Date.now() / 1000}\t${kind}\t${text.replace(/[\t\n]/g, ' ')}\n`) } catch (e) {}
}

function offlineUuid (name) { // Java's UUID.nameUUIDFromBytes("OfflinePlayer:" + name)
  const h = crypto.createHash('md5').update('OfflinePlayer:' + name).digest()
  h[6] = (h[6] & 0x0f) | 0x30; h[8] = (h[8] & 0x3f) | 0x80
  return h
}

function start () {
  const sock = net.connect(PORT, HOST)
  let state = 'login'
  let threshold = -1
  let pending = Buffer.alloc(0)
  let respawnTimer = null
  let pos = [0, 0, 0]; let rot = [0, 0]

  function send (st, name, payload = Buffer.alloc(0)) {
    const id = IDS[`${st}/serverbound`][name]
    let data = Buffer.concat([varint(id), payload])
    if (threshold >= 0) {
      data = data.length >= threshold
        ? Buffer.concat([varint(data.length), zlib.deflateSync(data)])
        : Buffer.concat([varint(0), data])
    }
    sock.write(Buffer.concat([varint(data.length), data]))
  }
  const cb = (st) => IDS[`${st}/clientbound`]

  sock.on('connect', () => {
    const port = Buffer.alloc(2); port.writeUInt16BE(PORT)
    sock.write((() => {
      const hs = Buffer.concat([varint(IDS['handshake/serverbound'].intention), varint(PROTOCOL), str(HOST), port, varint(2)])
      return Buffer.concat([varint(hs.length), hs])
    })())
    send('login', 'hello', Buffer.concat([str(NAME), offlineUuid(NAME)]))
  })

  function handle (id, body) {
    if (state === 'login') {
      const c = cb('login')
      if (id === c.login_compression) threshold = readVarint(body, 0)[0]
      else if (id === c.login_finished) { send('login', 'login_acknowledged'); state = 'configuration' }
      else if (id === c.login_disconnect) console.log('[tester] login refused', body.toString('utf8'))
      return
    }
    if (state === 'configuration') {
      const c = cb('configuration')
      if (id === c.keep_alive) send('configuration', 'keep_alive', body.subarray(0, 8))
      else if (id === c.ping) send('configuration', 'pong', body.subarray(0, 4))
      else if (id === c.select_known_packs) send('configuration', 'select_known_packs', body) // we "know" every pack offered
      else if (c.code_of_conduct !== undefined && id === c.code_of_conduct) send('configuration', 'accept_code_of_conduct')
      else if (id === c.finish_configuration) { send('configuration', 'finish_configuration'); state = 'play'; console.log('[tester] in game') }
      else if (id === c.disconnect) console.log('[tester] config disconnect')
      return
    }
    const c = cb('play')
    if (id === c.keep_alive) send('play', 'keep_alive', body.subarray(0, 8))
    else if (id === c.ping) send('play', 'pong', body.subarray(0, 4))
    else if (id === c.player_position) {
      // varint id, pos xyz (double), delta xyz (double), yaw, pitch (float), relative flags (int)
      const [tp, o] = readVarint(body, 0)
      const v = [0, 1, 2].map(i => body.readDoubleBE(o + 8 * i))
      const yaw = body.readFloatBE(o + 48); const pitch = body.readFloatBE(o + 52)
      const flags = body.readInt32BE(o + 56)
      pos = [0, 1, 2].map(i => (flags & (1 << i)) ? pos[i] + v[i] : v[i])
      rot = [(flags & 8) ? rot[0] + yaw : yaw, (flags & 16) ? rot[1] + pitch : pitch]
      if (TP_ECHO) { // 26.3+: the client confirms with the position it ended up at
        const b = Buffer.alloc(32)
        pos.forEach((x, i) => b.writeDoubleBE(x, 8 * i)); b.writeFloatBE(rot[0], 24); b.writeFloatBE(rot[1], 28)
        send('play', 'accept_teleportation', Buffer.concat([varint(tp), b]))
      } else send('play', 'accept_teleportation', varint(tp))
      if (IDS['play/serverbound'].player_loaded !== undefined) send('play', 'player_loaded')
    } else if (id === c.chunk_batch_finished) {
      const f = Buffer.alloc(4); f.writeFloatBE(64); send('play', 'chunk_batch_received', f)
    } else if (id === c.player_combat_kill) {
      if (!respawnTimer) {
        respawnTimer = setTimeout(() => { respawnTimer = null; send('play', 'client_command', varint(0)); console.log('[tester] respawned') }, 500)
      }
    } else if (id === c.system_chat) {
      const [text, o] = nbtStrings(body); capture(body[o] ? 'actionbar' : 'chat', text)
    } else if (id === c.disguised_chat) {
      capture('chat', nbtStrings(body)[0])
    } else if (id === c.set_title_text) {
      capture('title', nbtStrings(body)[0])
    } else if (id === c.set_subtitle_text) {
      capture('subtitle', nbtStrings(body)[0])
    } else if (id === c.set_action_bar_text) {
      capture('actionbar', nbtStrings(body)[0])
    } else if (id === c.start_configuration) {
      send('play', 'configuration_acknowledged'); state = 'configuration'
    }
  }

  sock.on('data', (d) => {
    pending = Buffer.concat([pending, d])
    for (;;) {
      const r = readVarint(pending, 0)
      if (!r) return
      const [len, off] = r
      if (pending.length < off + len) return
      let pkt = pending.subarray(off, off + len)
      pending = pending.subarray(off + len)
      if (threshold >= 0) {
        const [dlen, o] = readVarint(pkt, 0)
        pkt = dlen > 0 ? zlib.inflateSync(pkt.subarray(o)) : pkt.subarray(o)
      }
      const [id, o2] = readVarint(pkt, 0)
      try { handle(id, pkt.subarray(o2)) } catch (e) { console.log('[tester] packet error', e.message, process.env.MC_DEBUG ? 'id=' + id + ' ' + pkt.subarray(o2).toString('hex') : '') }
    }
  })
  sock.on('error', (e) => console.log('[tester] error', e.message))
  sock.on('close', () => { console.log('[tester] disconnected - reconnecting in 5s'); setTimeout(start, 5000) })
}
start()
