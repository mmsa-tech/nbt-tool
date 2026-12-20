// SPDX-License-Identifier: GPL-3.0-only
// the values Temperatures reads, in the order of its reader table in reader/files.cpp
const { sportChannels } = require('#nbt/sport-channels');

module.exports = sportChannels(['intake_air', 'gearbox_oil'], { '12': 'MEVD172', '18': 'GSB231' });
