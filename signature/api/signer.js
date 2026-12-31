// Signe l'annonce d'une version, au format minisign. La clé ne quitte pas ce service : la CI n'en reçoit que la signature.
// Seul le job « publish » du workflow « release », sur la branche main protégée, est servi. TanStack Source le prouve par un jeton OIDC.
import { createHash, createPrivateKey, createPublicKey, sign, verify } from 'node:crypto'

const ISSUER = 'https://source.tanstack.com/oidc'
const AUDIENCE = 'https://servitor-signature.vercel.app'
const JOB = {
  repository: 'Thanaen/servitor',
  repository_id: 'cdaec3d1-de2b-46f5-840f-2baae59d0d43',
  ref: 'refs/heads/main',
  trust: 'protected',
  workflow: 'release',
  job: 'publish',
}
const ANNOUNCEMENT = /^(\d+\.\d+\.\d+) [0-9a-f]{64} \d+\.\d+\.\d+\n$/

const json = (part) => JSON.parse(Buffer.from(part, 'base64url').toString())

/** Le jeton vient de Source, vaut maintenant, et désigne ce job. */
export function allowed(token, keys, now = Date.now() / 1000) {
  try {
    const [head, body, signature, ...rest] = token.split('.')
    const { alg, kid } = json(head)
    const jwk = keys.find((key) => key.kid === kid)
    if (rest.length || alg !== 'RS256' || !jwk) return false
    if (!verify('RSA-SHA256', Buffer.from(`${head}.${body}`), createPublicKey({ key: jwk, format: 'jwk' }), Buffer.from(signature, 'base64url'))) return false
    const claims = json(body)
    return claims.iss === ISSUER && claims.aud === AUDIENCE && claims.exp > now && !(claims.nbf > now + 60) && Object.entries(JOB).every(([name, value]) => claims[name] === value)
  } catch {
    return false
  }
}

/** La même signature que `minisign -S -t "servitor <version>"`, avec une clé sans mot de passe. */
export function minisign(file, version, secret) {
  const key = Buffer.from(secret.trim().split('\n').at(-1), 'base64')
  if (key.length !== 158 || key.readUInt16LE(2) !== 0) throw new Error('Clé illisible, ou protégée par un mot de passe')
  const id = key.subarray(54, 62)
  // En-tête PKCS#8 d'une clé Ed25519, puis sa graine.
  const der = Buffer.concat([Buffer.from('302e020100300506032b657004220420', 'hex'), key.subarray(62, 94)])
  const ed25519 = createPrivateKey({ key: der, format: 'der', type: 'pkcs8' })
  const signature = sign(null, createHash('blake2b512').update(file).digest(), ed25519)
  const comment = `servitor ${version}`
  const whole = sign(null, Buffer.concat([signature, Buffer.from(comment)]), ed25519)
  return `untrusted comment: signature from minisign secret key\n${Buffer.concat([Buffer.from('ED'), id, signature]).toString('base64')}\ntrusted comment: ${comment}\n${whole.toString('base64')}\n`
}

const no = (status, why) => new Response(`${why}\n`, { status })

/** Reçoit { token, file }. Le jeton n'est pas un en-tête : Source retire « Authorization » de ce qui sort d'un job. */
export async function POST(request) {
  const { token, file } = (await request.json().catch(() => null)) ?? {}
  if (typeof token !== 'string' || typeof file !== 'string') return no(400, 'Demande illisible')
  const answer = await fetch(`${ISSUER}/jwks`)
  if (!answer.ok) return no(503, 'Source ne donne pas ses clés')
  if (!allowed(token, (await answer.json()).keys)) return no(403, 'Ce job ne publie pas servitor')
  const version = file.match(ANNOUNCEMENT)?.[1]
  if (!version) return no(400, 'Annonce illisible')
  return new Response(minisign(file, version, process.env.MINISIGN_KEY))
}
