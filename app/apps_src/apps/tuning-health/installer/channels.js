// SPDX-License-Identifier: GPL-3.0-only
// the values Tuning Health reads, in the order of its reader table in reader/files.cpp
const { sportChannels } = require('#nbt/sport-channels');

module.exports = sportChannels(['boost_abs', 'boost_target', 'rail_actual', 'rail_target', 'lambda_actual',
  'lambda_target', 'intake_air', 'ambient'], { '12': 'MEVD172' });
