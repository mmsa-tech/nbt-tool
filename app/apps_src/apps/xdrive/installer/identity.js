// SPDX-License-Identifier: GPL-3.0-only
// distinguish the xDrive status page from other Sport pages
const { sportIdentity } = require('#nbt/sport-identity');
const paths = require('./paths');

const page = ['<pluginApps>', 'text="xDrive"', '<imageIdModel id="200" imageId="55000"',
  '<image id="300" model="200">', '</pluginApps>'];
const ranges = () => [[55000, 55053]];
const validateIdentity = sportIdentity(paths, { label: 'an xDrive', etch: '227', page, menu: 'xDrive', ranges });

module.exports = { validateIdentity };
