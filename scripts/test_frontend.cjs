'use strict';
// Compatibility entry point; tests mount the actual Vue components in jsdom.
const { spawnSync } = require('node:child_process');
const path = require('node:path');
const result = spawnSync(process.platform === 'win32' ? 'npm.cmd' : 'npm', ['test'], {
  cwd: path.join(__dirname, '../frontend'), stdio: 'inherit', shell: process.platform === 'win32',
});
process.exit(result.status ?? 1);
