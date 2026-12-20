// SPDX-License-Identifier: GPL-3.0-only
// identify the files that belong to Trip and Fuel
const { sportIdentity } = require('#nbt/sport-identity');
const paths = require('./paths');

const page = ['<pluginApps>', 'text="Trip and Fuel"', '<imageIdModel id="31" imageId="55000"',
  '<image id="131" model="31">', '</pluginApps>'];
const ranges = () => [[55000, 55998], [56000, 56082], [57000, 57028]];

const label = 'a Trip and Fuel';
const validateIdentity = sportIdentity(paths, { label, etch: '223', page, menu: 'Trip and Fuel', ranges });

module.exports = { validateIdentity };
