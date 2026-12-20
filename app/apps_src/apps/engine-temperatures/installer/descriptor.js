// SPDX-License-Identifier: GPL-3.0-only
// Apps Manager entry point for the Temperatures page
const { sportDescriptor } = require('#nbt/sport-status');
const { loadPayload, validatePayload } = require('./payload');
const paths = require('./paths');
const channels = require('./channels');

module.exports = sportDescriptor(paths, loadPayload, validatePayload, channels);
