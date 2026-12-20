// SPDX-License-Identifier: GPL-3.0-only
// Performance owns a diagnostic reader and its scales in addition to the HMI files
const { sportPaths } = require('#nbt/sport-page');

const SCALES = 'scales.cfg';
const obsolete = ['sport_panel', 'sport_panel.tmp'];
const page = sportPaths('BoostSport', 'boost-sport', { settings: [SCALES], obsolete, channels: true });

module.exports = { ...page, SCALES };
