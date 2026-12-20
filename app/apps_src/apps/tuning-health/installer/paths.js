// SPDX-License-Identifier: GPL-3.0-only
// Tuning Health owns its own copy of the diagnostic reader in addition to the HMI files
const { sportPaths } = require('#nbt/sport-page');

module.exports = sportPaths('TuningHealth', 'tuning-health', { channels: true });
