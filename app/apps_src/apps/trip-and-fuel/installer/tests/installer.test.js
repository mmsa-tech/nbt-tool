// SPDX-License-Identifier: GPL-3.0-only
// offline tests of the Trip and Fuel package using the Apps Manager filesystem transport
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const { tmpdir } = require('node:os');
const { join } = require('node:path');
const { test } = require('node:test');
const { FakeHeadUnit } = require('#tools/fake-head-unit');
const { elf } = require('#tools/fake-payload');
const { helper, logger, zip } = require('#tools/fake-sport');
const app = require('../descriptor');
// Performance's folder and log, which this app must never touch
const PERFORMANCE = '/var/opt/hmi/data/rw/Plugins/BoostSport';
const PERFORMANCE_LOG = '/fs/ram3/boost-sport-page.log';
const { DIRECTORY, LIBRARY, LOGS, MANIFEST, PAYLOAD, managedPath } = require('../paths');
const { stage } = require('../stage');
const quiet = () => {};
const DISTANCE = '/fs/ram3/trip-and-fuel-distance\0';
const IMAGES = 'TripAndFuel_ALL_Images.zip';
const TEXTS = 'TripAndFuel_ALL_Texts.zip';
const XML = 'TripAndFuel.xml';
const library = (imports = ['app_export', 'core_export']) => Buffer.concat([elf(['pluginAppInfo'], imports),
  Buffer.from('TripAndFuel\0/fs/ram3/trip-and-fuel-want\0_ZN3bmw9PluginApp11updateModelEjRKNS_7ImageIDE\0')]);

async function setup(t) {
  const root = await fs.mkdtemp(join(tmpdir(), 'trip-and-fuel-'));
  t.after(() => fs.rm(root, { force: true, recursive: true }));
  const unit = new FakeHeadUnit(join(root, 'unit'));
  await unit.seed();
  await fs.writeFile(join(root, TEXTS), zip({ 'de.txt': '100000=de\n1=Trip and Fuel\n2=Trip and Fuel\n' }));
  await fs.copyFile(join(__dirname, '../../page', MANIFEST), join(root, MANIFEST));
  await fs.writeFile(join(root, XML), '<pluginApps><pluginApp text="Trip and Fuel">' +
    '<imageIdModel id="31" imageId="55000"/><image id="131" model="31"></image></pluginApp></pluginApps>');
  const images = {};
  for (const [first, last] of [[55000, 55998], [56000, 56082], [57000, 57028]]) {
    for (let id = first; id <= last; ++id) images[id + '.png'] = Buffer.from('89504e470d0a1a0a', 'hex');
  }
  await fs.writeFile(join(root, IMAGES), zip(images));
  await fs.writeFile(join(root, 'nbt_sport'), helper('trip-and-fuel'));
  await fs.writeFile(join(root, 'nbt_log'), logger());
  await fs.writeFile(join(root, 'nbt_trip'), helper('', DISTANCE));
  await fs.writeFile(join(root, LIBRARY), library());
  await fs.writeFile(join(root, 'symbols.txt'), 'libAppFramework.A.so app_export\nlibCoreFramework.A.so core_export\n');
  const target = join(root, 'staged');
  await stage(root, target);
  assert.deepEqual((await fs.readdir(target)).sort(), [...PAYLOAD, 'symbols.txt'].sort());
  const { providers, files } = await app.loadPayload(target, true);
  const remote = app.remote(unit);
  const install = () => app.install(remote, providers, files, quiet);
  return { root, directory: unit.path(DIRECTORY), unit, remote, install, files };
}

test('eight files in its own folder, its own two programs and no launch', async t => {
  const { directory, unit, install, files, remote } = await setup(t);
  assert.equal(app.fileCount, 8);
  assert.notEqual(DIRECTORY, PERFORMANCE);
  await install();
  assert.deepEqual((await fs.readdir(directory)).sort(), [...PAYLOAD, 'armed'].sort());
  for (const name of PAYLOAD) assert.deepEqual(await fs.readFile(join(directory, name)), files[name]);
  for (const name of ['nbt_sport', 'nbt_trip']) {
    assert.ok(unit.sent.some(c => c.startsWith("chmod 0755 '" + managedPath(name) + ".tmp'")));
  }
  assert.ok(unit.sent.every(c => !/--once|LD_LIBRARY_PATH|boost-sport|BoostSport/.test(c)));
  await assert.rejects(remote.run("rm -f '" + PERFORMANCE + "/nbt_sport'"), /outside/);
  await app.uninstall(remote, quiet);
  await assert.rejects(fs.stat(directory), { code: 'ENOENT' });
});

test('Performance files and another app\'s reader are refused before any command', async t => {
  const { unit, install, files } = await setup(t);
  const good = { ...files };
  const edited = (name, from, to) => [name, Buffer.from(good[name].toString().replace(from, to))];
  const wrong = [
    [LIBRARY, Buffer.from(good[LIBRARY].toString('latin1').replace('trip-and-fuel', 'boost-sport'), 'latin1')],
    edited(MANIFEST, '<id>223</id>', '<id>216</id>'),
    edited(XML, 'text="Trip and Fuel"', 'text="Performance"'),
    [TEXTS, zip({ 'de.txt': '100000=de\n1=Performance\n2=Boost\n' })],
    [IMAGES, zip({ '55000.png': '' })],
  ];
  for (const [name, data] of wrong) {
    files[name] = data;
    await assert.rejects(install(), /is not a Trip and Fuel file|is damaged/);
    files[name] = good[name];
  }
  files.nbt_sport = helper();
  await assert.rejects(install(), /Invalid nbt_sport: wrong helper/);
  files.nbt_sport = good.nbt_sport;
  files.nbt_trip = good.nbt_sport;
  await assert.rejects(install(), /Invalid nbt_trip: wrong helper/);
  assert.deepEqual(unit.sent, []);
});

test('logs are the app\'s own and paths match its RAM file names', async t => {
  const { root, remote, unit } = await setup(t);
  const header = await fs.readFile(join(__dirname, '../../ram_files.h'), 'utf8');
  for (const path of [LOGS.LOG, LOGS.READER]) assert.ok(header.includes('"' + path + '"'));
  assert.ok(header.includes('"/fs/ram3/boost-and-torque-reader.lock"'));
  assert.ok(header.includes(JSON.stringify(DISTANCE.slice(0, -1))));
  for (const path of [LOGS.LOG, LOGS.READER]) {
    await fs.writeFile(unit.path(path), path);
    await app.saveLogs(remote, root, quiet);
    assert.equal(await fs.readFile(join(root, path.split('/').pop()), 'utf8'), path);
  }
  await assert.rejects(remote.readLog(PERFORMANCE_LOG), /outside/);
});
