// SPDX-License-Identifier: GPL-3.0-only
// managed files for the fault memory page and its reader
const { pagePaths } = require('#nbt/page-paths');

const READER = 'nbt_faults';
const TEXTS = 'dtc-texts.txt';
const DATABASE = 'faults.db';
const page = pagePaths('FaultCodes', 'fault-codes', { programs: [READER], data: [TEXTS, DATABASE] });
// an installation proves its start once
const PROOFS = ['proven', 'proven.tmp'];
page.FLAGS.push('proven');
page.MANAGED.push(...PROOFS);

module.exports = { ...page, PROOFS, READER, TEXTS };
