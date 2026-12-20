// SPDX-License-Identifier: GPL-3.0-only
// prepare the Acceleration Timer files and the local symbol map for Apps Manager
const { join, resolve } = require('node:path');
const { stageSport } = require('#nbt/sport-status');
const { loadPayload } = require('./payload');
const paths = require('./paths');

const stage = (source, target) => stageSport(paths, loadPayload, source, target);

if (require.main === module) {
  const build = resolve(__dirname, '../../../build');
  const source = join(build, 'acceleration-timer', 'page', 'payload');
  const target = join(build, 'payload', 'acceleration-timer');
  stage(source, target).then(() => console.log('Staged ' + target)).catch(error => {
    console.error(error.message);
    process.exitCode = 1;
  });
}

module.exports = { stage };
