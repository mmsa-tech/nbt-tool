// SPDX-License-Identifier: GPL-3.0-only
// identify Tuning Health files before installation
const { sportIdentity } = require('#nbt/sport-identity');
const paths = require('./paths');

const page = ['<pluginApps>', 'text="Health"', '<imageIdModel id="31" imageId="55000"',
  '<image id="131" model="31">', '</pluginApps>'];
const ranges = () => [[55000, 55537], [55600, 55603]];

const label = 'a Tuning Health';
const validateIdentity = sportIdentity(paths, { label, etch: '226', page, menu: 'Health', ranges });

module.exports = { validateIdentity };
