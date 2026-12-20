// SPDX-License-Identifier: GPL-3.0-only
// Trip and Fuel owns its own copy of the diagnostic reader and a program that asks the cluster for the trip distance
const { sportPaths } = require('#nbt/sport-page');

module.exports = sportPaths('TripAndFuel', 'trip-and-fuel', {
  channels: true, programs: { nbt_trip: ['/fs/ram3/trip-and-fuel-distance\0'] },
});
