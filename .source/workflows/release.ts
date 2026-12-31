import { artifact, defineWorkflow, manual, schedule } from '@tanstack-source/ci'
import { blood, egress, image } from '../blood.ts'

const forge = 'source.tanstack.com'
const signer = 'servitor-signature.vercel.app'

// Publie main chaque nuit s'il a changé, ou tout de suite avec `src workflow run release.ts`. Les machines installent
// la dernière version vers 5 h, heure locale.
export default defineWorkflow('release', {
  on: [schedule('17 1 * * *'), manual()],
  cancelOlderRuns: false,
  concurrency: { group: 'release' },
})
  .job('plan', {
    timeoutMinutes: 5,
    checkout: { depth: 0 },
    egress: [forge],
    outputs: ['version', 'build'],
    steps: [
      {
        name: 'Version à publier',
        do: async (ctx) => {
          const version = (await ctx.sh`tools/version.sh`).stdout.trim()
          const api = `${ctx.env.TSS_FORGE_URL}/repos/${ctx.env.TSS_REPO}`
          // Une lecture ratée arrête tout : elle ne vaut jamais « pas encore publiée ».
          const read = async (path: string) => {
            const answer = await fetch(`${api}/${path}`, { headers: { authorization: `Bearer ${ctx.env.TSS_TOKEN}` } })
            if (answer.status === 404) return undefined
            if (!answer.ok) throw new Error(`${path} : ${answer.status}`)
            return await answer.json()
          }
          ctx.setOutput('version', version)
          const release = await read(`releases/tags/v${version}`)
          const build = release === undefined || release.draft
          ctx.setOutput('build', String(build))
          if (!build) return ctx.summary(`${version} est déjà publiée.`)
          // Une version s'installe seule partout : jamais sans une CI verte sur ce commit exact de main.
          const runs = await read(`ci/runs?workflow=ci&ref=${encodeURIComponent('refs/heads/main')}&limit=100`)
          const green = runs.items.some((run: any) => run.event === 'push' && run.headSha === ctx.head && run.conclusion === 'success')
          if (!green) throw new Error(`La CI de ${ctx.head} n'est pas verte : rien n'est publié.`)
        },
      },
    ],
  })
  .job('build', {
    needs: ['plan'],
    if: (ctx) => ctx.needs.plan.outputs.build === 'true',
    image,
    egress,
    timeoutMinutes: 90,
    checkout: { depth: 0 },
    steps: [
      ...blood,
      { name: 'Numéro', run: 'tools/version.sh --ecrire' },
      { name: 'Archive', run: 'tools/pack.sh' },
      { name: 'Le bon numéro', do: (ctx) => ctx.sh`test "$(cut -d' ' -f1 dist/derniere)" = ${ctx.needs.plan.outputs.version ?? ''}` },
      { name: 'Scénarios', run: 'python3 tests/e2e/run.py dist/servitor' },
      artifact({ name: 'servitor', paths: ['dist/derniere', 'dist/servitor-*.tar.zst'], retentionDays: 7 }),
    ],
  })
  // À part : seul ce job obtient une signature et peut écrire dans le dépôt, et il n'exécute rien de ce qui a été compilé.
  // Qui contrôle main contrôle ce job, donc ce qui est signé : le README dit pourquoi c'est accepté.
  .job('publish', {
    needs: ['plan', 'build'],
    timeoutMinutes: 10,
    checkout: { depth: 0 },
    permissions: { push: ['tags'], idToken: true },
    egress: [forge, signer, 'deb.debian.org', 'security.debian.org'],
    steps: [
      {
        name: 'Archive',
        run: `run=$(curl -fsS "$TANSTACK_SOURCE_OIDC_REQUEST_URL?audience=https://${signer}" | jq -r .token | cut -d. -f2 | tr '_-' '/+' | awk '{ while (length($0) % 4) $0 = $0 "="; print }' | base64 -d | jq -r .run_id)
api="$TSS_FORGE_URL/repos/$TSS_REPO"; auth="Authorization: Bearer $TSS_TOKEN"
id=$(curl -fsS -H "$auth" "$api/ci/runs/$run/artifacts" | jq -re 'first(.. | objects | select(.name? == "servitor" and .job? == "build")).id')
curl -fsSL -H "$auth" "$api/artifacts/$id" | tar xz
ls -l dist`,
      },
      {
        name: 'Signature',
        run: `sed -i 's|http://|https://|' /etc/apt/sources.list.d/*.sources
apt-get update -qq; apt-get install -y -qq minisign
jwt=$(curl -fsS "$TANSTACK_SOURCE_OIDC_REQUEST_URL?audience=https://${signer}" | jq -r .token)
curl -fsS --retry 3 -H @- --data-binary @dist/derniere -o dist/derniere.minisig "https://${signer}/api/signer" <<< "Authorization: Bearer $jwt"
# Les machines n'acceptent que cette clé.
minisign -Vqm dist/derniere -p deploy/update.pub`,
      },
      // D'abord un brouillon : les machines ne voient la version qu'avec tous ses fichiers.
      {
        name: 'Publication',
        run: `read -r v _ < dist/derniere; t=v$v
api="$TSS_FORGE_URL/repos/$TSS_REPO/releases"; auth="Authorization: Bearer $TSS_TOKEN"
git fetch -q --tags origin
# Rejoué après coup, ce job ne touche pas à une version déjà publiée.
state=$(curl -sS -o had.json -w '%{http_code}' -H "$auth" "$api/tags/$t")
case $state in 404) ;; 200) [ "$(jq .draft had.json)" = true ] || exit 0; curl -fsS -o /dev/null -X DELETE -H "$auth" "$api/tags/$t" ;; *) echo "Version illisible : $state"; exit 1 ;; esac
last=$(curl -fsS -H "$auth" "$api/latest" | jq -re .tag)
[ -n "$(git tag -l "$t")" ] || git tag "$t"
[ "$(git rev-parse "$t^{commit}")" = "$(git rev-parse HEAD)" ] || { echo "$t désigne un autre commit."; exit 1; }
git push -q origin "$t"
git log --format='* %s' "$last..HEAD" | jq -Rs --arg t "$t" --arg v "$v" --arg l "$last" \\
  '{tag: $t, name: "servitor \\($v)", draft: true, body: "\\(.)\\n[Tous les changements](https://${forge}/@Thanaen/servitor/compare/\\($l)...\\($t))"}' |
  curl -fsS -o /dev/null -H "$auth" -H 'Content-Type: application/json' -d @- "$api"
for f in dist/*; do
  curl -fsS -o /dev/null -T "$f" -H "$auth" -H 'Content-Type: application/octet-stream' -H "X-Content-SHA256: $(sha256sum "$f" | cut -d' ' -f1)" "$api/tags/$t/files/$(basename "$f")"
done
curl -fsS -o /dev/null -X PATCH -H "$auth" -H 'Content-Type: application/json' -d '{"draft": false}' "$api/tags/$t"`,
      },
    ],
  })
