import assert from 'node:assert/strict'
import { generateKeyPairSync, sign } from 'node:crypto'
import { test } from 'node:test'
import { allowed } from './api/signer.js'

const source = generateKeyPairSync('rsa', { modulusLength: 2048 })
const other = generateKeyPairSync('rsa', { modulusLength: 2048 })
const keys = [{ ...source.publicKey.export({ format: 'jwk' }), kid: 'k' }]
const now = 1_800_000_000
const good = {
  iss: 'https://source.tanstack.com/oidc', aud: 'https://servitor-signature.vercel.app', nbf: now, exp: now + 300,
  repository: 'Thanaen/servitor', repository_id: 'cdaec3d1-de2b-46f5-840f-2baae59d0d43', ref: 'refs/heads/main', trust: 'protected', workflow: 'release', job: 'publish',
}
const part = (value) => Buffer.from(JSON.stringify(value)).toString('base64url')
function token(claims = {}, { head = { alg: 'RS256', kid: 'k' }, key = source.privateKey } = {}) {
  const text = `${part(head)}.${part({ ...good, ...claims })}`
  return `${text}.${sign('RSA-SHA256', Buffer.from(text), key).toString('base64url')}`
}

test('le job de publication de main est servi', () => assert.equal(allowed(token(), keys, now), true))

for (const [name, value] of Object.entries({
  iss: 'https://example.com', aud: 'https://example.com', exp: now - 1, nbf: now + 3600, repository: 'autre/servitor', repository_id: 'x',
  ref: 'refs/heads/autre', trust: 'trusted', workflow: 'ci', job: 'build',
})) test(`refusé : ${name} = ${value}`, () => assert.equal(allowed(token({ [name]: value }), keys, now), false))

test('refusé : signé par une autre clé', () => assert.equal(allowed(token({}, { key: other.privateKey }), keys, now), false))
test('refusé : clé inconnue', () => assert.equal(allowed(token({}, { head: { alg: 'RS256', kid: 'z' } }), keys, now), false))
test('refusé : sans signature', () => assert.equal(allowed(`${part({ alg: 'none', kid: 'k' })}.${part(good)}.`, keys, now), false))
test('refusé : pas un jeton', () => assert.equal(allowed('x', keys, now), false))
