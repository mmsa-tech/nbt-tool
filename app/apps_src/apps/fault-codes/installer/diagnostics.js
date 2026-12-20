// SPDX-License-Identifier: GPL-3.0-only
// startup status and logs for the Apps Manager
const { saveLogs } = require('#nbt/page-logs');
const { FLAGS, LIBRARY, MANIFEST, managedPath } = require('./paths');

async function status(nbt, log = console.log) {
  const present = await nbt.directoryExists();
  const manifest = present && await nbt.exists(managedPath(MANIFEST), '-f');
  // the library without its manifest: an install or uninstall that was cut short, shown as Incomplete
  const installed = manifest || (present && await nbt.exists(managedPath(LIBRARY), '-f'));
  const flags = {};
  for (const name of FLAGS) {
    flags[name] = present && await nbt.exists(managedPath(name));
    log(name + ' = ' + (flags[name] ? 'present' : 'absent'));
  }
  if (!manifest) flags.armed = false;
  return { installed, flags, proven: installed && flags.armed && flags.proven && !flags.disabled };
}

module.exports = { status, saveLogs };
