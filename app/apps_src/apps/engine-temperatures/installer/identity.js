// SPDX-License-Identifier: GPL-3.0-only
// identity checks for the Temperatures payload
const { sportIdentity } = require('#nbt/sport-identity');
const paths = require('./paths');

const page = ['<pluginApps>', 'text="Temperatures"', '<imageIdModel id="200" imageId="55000"',
  '<image id="300" model="200">', '</pluginApps>'];
const ranges = () => [[55000, 55354]];

const label = 'a Temperatures';
const validateIdentity = sportIdentity(paths, { label, etch: '225', page, menu: 'Temperatures', ranges });

module.exports = { validateIdentity };
