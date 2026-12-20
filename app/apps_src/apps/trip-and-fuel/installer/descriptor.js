// SPDX-License-Identifier: GPL-3.0-only
// Apps Manager entry point for the Trip and Fuel page
const { sportDescriptor } = require('#nbt/sport-status');
const { loadPayload, validatePayload } = require('./payload');
const paths = require('./paths');
const { fallbackChannels } = require('#nbt/sport-channels');

module.exports = sportDescriptor(paths, loadPayload, validatePayload, fallbackChannels());
