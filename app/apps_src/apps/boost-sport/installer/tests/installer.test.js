// SPDX-License-Identifier: GPL-3.0-only
// offline tests using the Apps Manager filesystem transport
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const { tmpdir } = require('node:os');
const { join } = require('node:path');
const { test } = require('node:test');
const { FakeHeadUnit } = require('#tools/fake-head-unit');
const { elf } = require('#tools/fake-payload');
const app = require('../descriptor');
const { DIRECTORY, LIBRARY, LOGS, MANIFEST, PAYLOAD, SCALES, managedPath } = require('../paths');
const { helper, logger, zip } = require('#tools/fake-sport');
const { validateScales } = require('../payload');
const { stage } = require('../stage');
const quiet = () => {};
const IMAGES = 'BoostSport_ALL_Images.zip';
const page = join(__dirname, '../../page');
const library = (imports = ['app_export', 'core_export']) => Buffer.concat([elf(['pluginAppInfo'], imports),
  Buffer.from('BoostSport\0/fs/ram3/boost-sport-want\0_ZN3bmw9PluginApp11updateModelEjRKNS_7ImageIDE\0')]);

async function setup(t) {
  const root = await fs.mkdtemp(join(tmpdir(), 'boost-sport-'));
  t.after(() => fs.rm(root, { force: true, recursive: true }));
  const unit = new FakeHeadUnit(join(root, 'unit'));
  await unit.seed();
  const remote = app.remote(unit);
  for (const name of PAYLOAD) await fs.writeFile(join(root, name), name);
  await fs.writeFile(join(root, 'BoostSport_ALL_Texts.zip'), zip({ 'de.txt': '100000=de\n1=Performance\n2=Performance Dashboard\n' }));
  await fs.copyFile(join(page, MANIFEST), join(root, MANIFEST));
  await fs.writeFile(join(root, 'BoostSport.xml'), '<pluginApps><pluginApp text="Performance">' +
    '<imageIdModel id="31" imageId="55000"/><image id="131" model="31"></image></pluginApp></pluginApps>');
  const images = {};
  for (const [base, count] of [[55000, 37], [55040, 15], [55100, 26], [55130, 21],
    [55160, 12], [55200, 162], [55400, 162]]) {
    for (let i = 0; i < count; ++i) images[(base+i) + '.png'] = Buffer.from('89504e470d0a1a0a', 'hex');
  }
  await fs.writeFile(join(root, IMAGES), zip(images));
  await fs.writeFile(join(root, 'nbt_sport'), helper());
  await fs.writeFile(join(root, 'nbt_log'), logger());
  await fs.writeFile(join(root, SCALES), 'rpm=8000\nnm=600\n');
  await fs.writeFile(join(root, LIBRARY), library());
  await fs.writeFile(join(root, 'symbols.txt'), 'libAppFramework.A.so app_export\nlibCoreFramework.A.so core_export\n');
  const target = join(root, 'staged');
  await fs.mkdir(target);
  await fs.writeFile(join(target, 'sport_panel'), 'old');
  await stage(root, target);
  assert.deepEqual((await fs.readdir(target)).sort(), [...PAYLOAD, 'symbols.txt'].sort());
  const { providers, files } = await app.loadPayload(target, true);
  const install = () => app.install(remote, providers, files, quiet);
  const directory = unit.path(DIRECTORY);
  return { root, directory, unit, remote, install, files };
}

test('eight files, installed artwork, two executables and no reader launch', async t => {
  const { directory, unit, install, files, remote } = await setup(t);
  assert.equal(app.fileCount, 8);
  assert.equal((await app.status(remote, quiet)).installed, false);
  await install();
  assert.deepEqual((await fs.readdir(directory)).sort(), [...PAYLOAD, 'armed'].sort());
  for (const name of PAYLOAD) assert.deepEqual(await fs.readFile(join(directory, name)), files[name]);
  assert.ok(unit.sent.some(c => c.startsWith("chmod 0644 '" + managedPath(SCALES) + ".tmp'")));
  for (const name of [LIBRARY, 'nbt_sport']) {
    assert.ok(unit.sent.some(c => c.startsWith("chmod 0755 '" + managedPath(name) + ".tmp'")));
  }
  assert.ok(unit.sent.every(c => !/--once|LD_LIBRARY_PATH|boost-and-torque/.test(c)));
  await assert.rejects(remote.run("rm -f '" + managedPath('active') + "'"), /outside/);
  await assert.rejects(remote.run("cat '" + managedPath('active') + "'"), /outside/);
  await app.uninstall(remote, quiet);
  assert.ok(unit.sent.filter(command => command.startsWith('rm ')).every(command => command.includes(DIRECTORY) ||
    command === "rm -rf '" + LOGS.DISK + "'"));
  await assert.rejects(fs.stat(directory), { code: 'ENOENT' });
});

test('a replaced helper fails both staging and installation without sending commands', async t => {
  const { root, unit, install, files } = await setup(t);
  files.nbt_sport = files[LIBRARY];
  await fs.writeFile(join(root, 'nbt_sport'), files.nbt_sport);
  await assert.rejects(stage(root, join(root, 'invalid')), /Invalid nbt_sport/);
  await assert.rejects(install(), /Invalid nbt_sport/);
  files.nbt_sport = helper();
  files[LIBRARY] = library(['wrong_import']);
  await assert.rejects(install(), /symbol map mismatch/);
  assert.deepEqual(unit.sent, []);
});

test('another app\'s library and damaged descriptors are refused before any command', async t => {
  const { unit, install, files } = await setup(t);
  const good = { ...files };
  const texts = 'BoostSport_ALL_Texts.zip';
  const edited = (name, from, to) => [name, Buffer.from(good[name].toString().replace(from, to))];
  const wrong = [
    [LIBRARY, elf(['pluginAppInfo'], ['app_export', 'core_export'])],
    edited(MANIFEST, '<id>216</id>', '<id>214</id><!-- <id>216</id> -->'),
    edited(MANIFEST, 'libBoostSport.so', 'libBoostAndTorque.so'),
    ['BoostSport.xml', Buffer.from('<')],
    edited('BoostSport.xml', '<image id="131" model="31">', '<image id="131" model="32">'),
    ...[
      '<hmiAction id="2" targetModel="31"/>', '<toolbarHmiState id="10" textModel="31"/>',
      '<popupHmiState id="11" textModel="31"/>',
      '</wrong>', '<image id="131" model="31"/>', '<imageIdModel id="31" imageId="55000"/>',
      '<image id="155" model="32"/>', '<image id="155" model="31" model="31"/>',
      '<button id="101" imageModel="32"/>', '<!--' + 'x'.repeat(100000) + '-->',
      Array.from({ length: 240 }, (_, i) => '<image id="' + (500+i) + '" model="31"/>').join(''),
      Array.from({ length: 240 }, (_, i) => '<raIntModel id="' + (500+i) + '" value="0"/>').join(''),
    ].map(extra => edited('BoostSport.xml', '</pluginApp>', extra + '</pluginApp>')),
    [IMAGES, zip({})],
    [IMAGES, Buffer.alloc(900000)],
    [IMAGES, good[IMAGES].subarray(1)],
    [texts, good[texts].subarray(0, 4)],
    [texts, Buffer.concat([good[texts].subarray(0, 40), Buffer.from('x'), good[texts].subarray(41)])],
    [texts, zip({ 'de.txt': '100000=de\n1=Boost\n2=Boost (bar)\n' })],
    [texts, zip({})],
    [texts, Buffer.concat([Buffer.alloc(70000), good[texts]])],
  ];
  for (const [name, data] of wrong) {
    assert.notDeepEqual(data, good[name]);
    files[name] = data;
    await assert.rejects(install(), /is not a Performance file|is damaged/);
    files[name] = good[name];
  }
  assert.deepEqual(unit.sent, []);
});

test('a reinstall makes the new library prove its start and its first display again', async t => {
  const { directory, unit, install } = await setup(t);
  await install();
  await fs.writeFile(join(directory, 'sport_panel'), 'old');
  await fs.writeFile(join(directory, 'sport_panel.tmp'), 'old');
  await install();
  const proofs = ['proven', 'displayed', 'active'];
  for (const name of proofs) await fs.writeFile(join(directory, name), '1\n');
  // a refused install changes nothing, and one that breaks off before the files are complete keeps the proofs
  await fs.mkdir(join(directory, 'attempt.tmp'));
  await assert.rejects(install(), /Expected a regular page file/);
  await fs.rmdir(join(directory, 'attempt.tmp'));
  assert.deepEqual((await fs.readdir(directory)).sort(), [...PAYLOAD, 'armed', ...proofs].sort());
  unit.corrupt = MANIFEST;
  await assert.rejects(install(), /Read-back mismatch/);
  for (const name of proofs) assert.equal(await fs.readFile(join(directory, name), 'utf8'), '1\n');
  unit.corrupt = null;
  unit.sent.length = 0;
  await install();
  assert.deepEqual((await fs.readdir(directory)).sort(), [...PAYLOAD, 'armed'].sort());
  // the proofs go after the last payload file and before the app is armed
  const last = text => unit.sent.findLastIndex(command => command.includes(text));
  const reset = last("rm -f '" + managedPath('proven') + "'");
  assert.ok(reset > last(managedPath(MANIFEST)) && reset < last(managedPath('armed')));
});

test('failed update and uninstall retain active until a successful reinstall', async t => {
  const { directory, unit, remote, install } = await setup(t);
  await install();
  await fs.writeFile(join(directory, 'proven'), '1\n');
  assert.ok((await app.status(remote, quiet)).proven);
  const marker = join(directory, 'active');
  await fs.writeFile(marker, '1\n');
  assert.equal((await app.status(remote, quiet)).proven, false);
  for (const name of [IMAGES, SCALES, MANIFEST]) {
    unit.corrupt = name;
    await assert.rejects(install(), /Read-back mismatch/);
    await assert.rejects(fs.stat(join(directory, 'armed')), { code: 'ENOENT' });
    assert.equal(await fs.readFile(marker, 'utf8'), '1\n');
    // the cut-short update shows as Incomplete, so Reinstall and Uninstall stay available
    const cut = await app.status(remote, quiet);
    assert.equal(cut.installed, true);
    assert.equal(cut.flags.armed, false);
  }
  unit.corrupt = null;
  await app.uninstall(remote, quiet);
  assert.deepEqual(await fs.readdir(directory), ['active']);
  const state = await app.status(remote, quiet);
  assert.equal(state.installed, false);
  assert.equal(state.flags.active, true);
  for (const name of ['attempt', 'disabled']) await fs.writeFile(join(directory, name), '1\n');
  await install();
  assert.deepEqual((await fs.readdir(directory)).sort(), [...PAYLOAD, 'armed'].sort());
  await assert.rejects(remote.remove('active'), /outside/);
});

test('logs can be exported independently and paths match the app contract', async t => {
  const { root, remote, unit } = await setup(t);
  const header = await fs.readFile(join(__dirname, '../../ram_files.h'), 'utf8');
  for (const path of [LOGS.LOG, LOGS.READER]) assert.ok(header.includes('"' + path + '"'));
  await assert.rejects(app.saveLogs(remote, root, quiet), /unavailable/);
  for (const path of [LOGS.READER, LOGS.LOG]) {
    await fs.writeFile(unit.path(path), path);
    await app.saveLogs(remote, root, quiet);
    assert.equal(await fs.readFile(join(root, path.split('/').pop()), 'utf8'), path);
  }
  await assert.rejects(remote.readLog(LOGS.LOG + '.older'), /outside/);
});

test('both line endings and all supported gauge ranges are accepted', () => {
  for (const rpm of [6000, 7000, 8000, 9000]) {
    for (const nm of [500, 600, 640, 700, 750, 800, 900, 1000]) {
      for (const eol of ['\n', '\r\n']) {
        validateScales({ [SCALES]: Buffer.from('rpm=' + rpm + eol + 'nm=' + nm + eol) });
      }
    }
  }
});

test('invalid scales abort staging and installation before any transport request', async t => {
  const { root, unit, install, files } = await setup(t);
  for (const text of ['rpm=5000\nnm=800\n', 'rpm=8000\nnm=650\n', 'nm=800\nrpm=8000\n', 'rpm=8000\nnm=800',
    'rpm=8000\nnm=800\n\n', 'rpm=8000\nnm=800\n#', 'rpm=8000\nnm=800\n\0', '\xf2pm=8000\nnm=800\n']) {
    files[SCALES] = Buffer.from(text, 'latin1');
    await assert.rejects(install(), /Invalid scales\.cfg/);
  }
  await fs.writeFile(join(root, SCALES), files[SCALES]);
  await assert.rejects(stage(root, join(root, 'bad')), /Invalid scales\.cfg/);
  delete files[SCALES];
  await assert.rejects(install(), /Invalid scales\.cfg/);
  assert.deepEqual(unit.sent, []);
});

test('status reads the start proof from its marker, not from an old log', async t => {
  const { remote, unit, install, directory } = await setup(t);
  await install();
  await fs.writeFile(unit.path(LOGS.LOG), 'load: attempt recorded\r\nstartup proven\r\nfocus=0\r\n');
  assert.equal((await app.status(remote, quiet)).proven, false);
  await fs.writeFile(join(directory, 'proven'), '1\n');
  assert.ok((await app.status(remote, quiet)).proven);
  for (const name of ['disabled', 'active']) {
    await fs.writeFile(join(directory, name), '1\n');
    assert.equal((await app.status(remote, quiet)).proven, false);
    await fs.unlink(join(directory, name));
  }
  for (const name of ['active', 'displayed']) await fs.writeFile(join(directory, name), '1\n');
  assert.ok((await app.status(remote, quiet)).proven);
});
