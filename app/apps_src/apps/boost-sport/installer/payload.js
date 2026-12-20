// SPDX-License-Identifier: GPL-3.0-only
// Performance scale settings and the native page payload
const { loadPayload: loadPage } = require('#nbt/page-payload');
const { InstallError } = require('#nbt/errors');
const { validateSportPayload } = require('#nbt/sport-page');
const { validateIdentity } = require('./identity');
const paths = require('./paths');

const scales = /^rpm=[6789]000\r?\nnm=(?:500|600|640|700|750|800|900|1000)\r?\n$/;

function validateScales(files) {
  const data = files[paths.SCALES];
  if (!Buffer.isBuffer(data) || data.length > 19 || !scales.test(data.toString('latin1'))) {
    throw new InstallError('Invalid scales.cfg. Expected supported rpm and nm values, one per line.');
  }
}

function validatePayload(files, providers) {
  validateScales(files);
  validateSportPayload(paths, files, providers, validateIdentity);
}

async function loadPayload(directory, install = false) {
  const payload = await loadPage(paths, directory, install);
  if (install) validatePayload(payload.files, payload.providers);
  return payload;
}

module.exports = { loadPayload, validateScales, validatePayload };
