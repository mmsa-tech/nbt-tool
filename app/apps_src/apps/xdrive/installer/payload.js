// SPDX-License-Identifier: GPL-3.0-only
// xDrive package checks for staging and installation
const { loadPayload: loadPage } = require('#nbt/page-payload');
const { validateSportPayload } = require('#nbt/sport-page');
const { validateIdentity } = require('./identity');
const paths = require('./paths');

const validatePayload = (files, providers) => validateSportPayload(paths, files, providers, validateIdentity);

async function loadPayload(directory, install = false) {
  const payload = await loadPage(paths, directory, install);
  if (install) validatePayload(payload.files, payload.providers);
  return payload;
}

module.exports = { loadPayload, validatePayload };
