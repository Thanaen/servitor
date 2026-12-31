import { after, defineWorkflow, push } from '@tanstack-source/ci'

// GitHub garde une copie en lecture seule de main et des versions. Rien n'en revient.
// Tout y est poussé à chaque fois : une copie ratée est rattrapée par la suivante.
export default defineWorkflow('miroir', {
  on: [push({ branches: ['main'] }), after('release', { conclusion: 'success', branches: ['main'] })],
  cancelOlderRuns: false,
  concurrency: { group: 'miroir' },
}).job('github', {
  environment: 'production',
  secrets: { GITHUB_MIRROR_TOKEN: {} },
  egress: ['source.tanstack.com', 'github.com'],
  timeoutMinutes: 10,
  checkout: { depth: 0 },
  steps: [
    {
      name: 'Copie',
      run: `git fetch -q --tags origin main
basic=$(printf 'x-access-token:%s' "$GITHUB_MIRROR_TOKEN" | base64 -w0)
git -c "http.https://github.com/.extraHeader=Authorization: Basic $basic" push https://github.com/Thanaen/servitor.git FETCH_HEAD:refs/heads/main 'refs/tags/*:refs/tags/*'`,
    },
  ],
})
