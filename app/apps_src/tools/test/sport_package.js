// SPDX-License-Identifier: GPL-3.0-only
// install the actual staged QNX programs of a Sport page app into a disposable local filesystem
// usage: node tools/test/sport_package.js <app-id>|both
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const { join, resolve } = require('node:path');
const { FakeHeadUnit } = require('#tools/fake-head-unit');
const { discoverApps } = require('#main/apps');
const { HMI_LIBS } = require('#nbt/page-paths');

const root = resolve(__dirname, '../..');

const log = () => {};

async function headUnit(directory) {
  const unit = new FakeHeadUnit(directory);
  await unit.seed();
  for (const name of HMI_LIBS) {
    await fs.copyFile(join(root, 'local/hmi-libs', name), unit.path('/opt/hmi/lib/' + name));
  }
  return unit;
}

async function installed(id, unit) {
  const app = discoverApps(root).get(id);
  const { files, providers } = await app.loadPayload(join(root, 'build/payload', id), true);
  const remote = app.remote(unit);
  await app.install(remote, providers, files, log);
  return { app, files, remote, paths: require(join(root, 'apps', id, 'installer/paths')) };
}

async function verify(unit, { app, files, remote, paths: { DIRECTORY, PAYLOAD } }) {
  const status = await app.status(remote, log);
  assert(status.installed && status.flags.armed && !status.proven);
  assert.equal(app.fileCount, PAYLOAD.length);
  for (const file of PAYLOAD) {
    assert.deepEqual(await fs.readFile(join(unit.path(DIRECTORY), file)), files[file]);
  }
}

async function check(ids, directory) {
  const unit = await headUnit(directory);
  const remaining = [];
  for (const id of ids) remaining.push(await installed(id, unit));
  assert.equal(new Set(remaining.map(item => item.paths.DIRECTORY)).size, ids.length);
  for (const item of remaining) await verify(unit, item);
  while (remaining.length) {
    const { app, remote, paths: { DIRECTORY, PAYLOAD } } = remaining.shift();
    await app.uninstall(remote, log);
    assert(!(await app.status(remote, log)).installed);
    await assert.rejects(fs.stat(unit.path(DIRECTORY)), { code: 'ENOENT' });
    for (const item of remaining) await verify(unit, item);
    console.log(app.name + ' removed after verifying ' + PAYLOAD.length + ' files, ' + remaining.length + ' intact');
  }
}

async function run(id) {
  const ids = ['boost-sport', 'acceleration-timer', 'trip-and-fuel', 'g-force', 'engine-temperatures',
    'tuning-health', 'xdrive'];
  if (id !== 'both' && !ids.includes(id)) throw new Error('usage: sport_package.js <app-id>|both');
  const folder = join(root, 'build', id === 'both' ? ids[0] : id);
  await fs.mkdir(folder, { recursive: true });
  const temp = await fs.mkdtemp(join(folder, 'install-test-'));
  try {
    await check(id === 'both' ? ids : [id], temp);
  } finally {
    await fs.rm(temp, { recursive: true, force: true });
  }
}

run(process.argv[2]).catch(error => {
  console.error(error);
  process.exitCode = 1;
});
