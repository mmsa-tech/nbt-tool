// SPDX-License-Identifier: GPL-3.0-only
// what makes a file Performance's own
const { sportIdentity } = require('#nbt/sport-identity');
const paths = require('./paths');

const page = ['<pluginApps>', 'text="Performance"', '<imageIdModel id="31" imageId="55000"',
  '<image id="131" model="31">', '</pluginApps>'];
// an installation from before the shared tracks keeps its own image ranges
const ranges = description => description.includes('<imageIdModel id="52" imageId="55300"')
  ? [[55000, 55056], [55100, 55140], [55160, 55171], [55200, 55298], [55300, 55330], [55400, 55484], [55500, 55525]]
  : [[55000, 55036], [55040, 55054], [55100, 55125], [55130, 55150],
     [55160, 55171], [55200, 55361], [55400, 55561]];

const label = 'a Performance';
const validateIdentity = sportIdentity(paths, { label, etch: '216', page, menu: 'Performance', ranges });

module.exports = { validateIdentity };
