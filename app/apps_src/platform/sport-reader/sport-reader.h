// SPDX-License-Identifier: GPL-3.0-only
// display units and the record format shared by a Sport page and its DME reader
#ifndef PLATFORM_SPORT_READER_SPORT_READER_H
#define PLATFORM_SPORT_READER_SPORT_READER_H

#define SPORT_DID_VERSION "S3 "

typedef struct {
    int rpm, kmh, nm, coolant, oil;
    unsigned valid;
} SportData;

enum SportValid {
    SPORT_RPM = 1u, SPORT_KMH = 2u, SPORT_NM = 4u, SPORT_COOLANT = 8u,
    SPORT_OIL = 16u, SPORT_ALL = 31u
};

#ifdef __cplusplus
#include "platform/picture/picture.hpp"

namespace sport {
enum { maxChannels = 16, recordBytes = 448 };
struct Channel {
    unsigned ecu, did, bytes;
};
extern const Channel channels[];
extern const unsigned channelCount;

// the table the reader asks: the built-in one unless an install wrote a channels file
inline Channel* loadedChannels() {
    static Channel table[maxChannels];
    return table;
}
inline bool& channelsLoaded() {
    static bool loaded = false;
    return loaded;
}
inline const Channel& channel(unsigned index) {
    return channelsLoaded() ? loadedChannels()[index] : channels[index];
}

// the RAM files of one app's reader, defined by that app; every app names the same lock
// table names the channels file an install may write, or is null
struct Files {
    const char *lock, *want, *did, *did_new, *table;
};
extern const Files files;
}
#endif
#endif
