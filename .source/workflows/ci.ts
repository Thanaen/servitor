import { defineWorkflow, pullRequest, push } from '@tanstack-source/ci'
import { blood, egress, image } from '../blood.ts'

export default defineWorkflow('ci', {
  on: [push({ branches: ['main'] }), pullRequest()],
  // release ne publie qu'un commit dont la CI est verte : celle de main va toujours au bout.
  cancelOlderRuns: false,
}).job('tout', {
  image,
  egress,
  timeoutMinutes: 90,
  steps: [
    ...blood,
    { name: 'Code', run: 'blood check --all-errors' },
    { name: 'Lint', run: 'tools/lint.sh' },
    { name: 'Tests', run: 'blood test' },
    { name: 'Archive', run: 'tools/pack.sh' },
    { name: 'Scénarios', run: 'python3 tests/e2e/run.py dist/servitor' },
    { name: 'Rapport technique', run: 'python3 tests/telemetrie.py dist/servitor' },
    {
      name: 'Scripts et réglages des proxys',
      run: `shellcheck -S warning -x -e SC1090,SC1091,SC2034 deploy/*.sh deploy/servitor-{secret,doctor,backup,restore,images,update,telemetry} tools/*.sh tests/sauvegarde.sh
haproxy -c -f deploy/haproxy.cfg
python3 -m py_compile deploy/servitor-import`,
    },
    // Le test remplit son disque. Ici /dev est le seul petit : 64 Mo.
    { name: 'Sauvegarde', run: 'DISQUE=/dev tests/sauvegarde.sh' },
  ],
}).job('signature', {
  timeoutMinutes: 5,
  steps: [{ name: 'Service de signature', run: "node --test 'signature/*.test.js'" }],
})
