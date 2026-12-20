// SPDX-License-Identifier: GPL-3.0-only
// what makes a file the Acceleration Timer's own
const { sportIdentity } = require('#nbt/sport-identity');
const paths = require('./paths');

const page = ['<pluginApps>', 'text="Acceleration"', '<imageIdModel id="200" imageId="55600"',
  '<image id="300" model="200">', '</pluginApps>'];
const ranges = () => [[55001, 55012], [55017, 55028], [55100, 55141], [55600, 55600], [55602, 55976], [55980, 55993]];

const label = 'an Acceleration Timer';
const validateIdentity = sportIdentity(paths, { label, etch: '217', page, menu: 'Acceleration', ranges });

module.exports = { validateIdentity };
