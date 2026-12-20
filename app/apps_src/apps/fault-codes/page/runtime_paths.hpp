// SPDX-License-Identifier: GPL-3.0-only
// installed folder, guard markers and page log
#ifndef APPS_FAULT_CODES_PAGE_RUNTIME_PATHS_HPP
#define APPS_FAULT_CODES_PAGE_RUNTIME_PATHS_HPP

#include "apps/fault-codes/ram_files.h"
#include "platform/idrive/page_runtime.hpp"
#include "platform/session-log/session-log.hpp"
#include <sys/stat.h>

namespace faults {
#define FAULTS_HOME "/var/opt/hmi/data/rw/Plugins/FaultCodes"
const char app_dir[] = FAULTS_HOME;
const char reader_path[] = FAULTS_HOME "/nbt_faults";
const page_guard::Paths guard_paths = {
    FAULTS_HOME, FAULTS_HOME "/armed", FAULTS_HOME "/attempt", FAULTS_HOME "/attempt.tmp",
    FAULTS_HOME "/disabled", FAULTS_HOME "/disabled.tmp", RAM3_FAULTS_PAGE_LOG ".loaded",
    "/fs/usb0/disable_aacp.txt", "/fs/usb1/disable_aacp.txt"
};
#ifndef FAULTS_LIBRARY
#define FAULTS_LIBRARY FAULTS_HOME "/libFaultCodes.so"
#endif
const char library_path[] = FAULTS_LIBRARY;
const char proven_path[] = FAULTS_HOME "/proven";
const char proven_tmp[] = FAULTS_HOME "/proven.tmp";
const session_log::Paths log_paths = {
    FAULTS_HOME "/nbt_log", "/nbt-log-fault-codes", FAULTS_HOME, RAM3_FAULTS_PAGE_LOG, RAM3_FAULTS_READER_LOG,
    SESSION_LOG_FOLDER "fault-codes"
};
#undef FAULTS_HOME

inline void log(const char* message) { session_log::say(log_paths.page_log, message); }

inline bool proven() { return access(proven_path, F_OK) == 0; }

// the library file this page was loaded from: a page that keeps running after a reinstall leaves the new one's proofs
struct Library {
    struct stat file;
    bool known;
};
inline Library library() {
    Library now;
    now.known = stat(library_path, &now.file) == 0;
    return now;
}
inline Library& loaded() {
    static Library origin = library();
    return origin;
}
// unknown when either lookup failed: that says nothing about a reinstall
enum Owner { ours, replaced, unknown };
inline Owner owner() {
    const Library origin = loaded(), now = library();
    if (!origin.known || !now.known) return unknown;
    const bool equal = origin.file.st_dev == now.file.st_dev && origin.file.st_ino == now.file.st_ino &&
                       origin.file.st_mtime == now.file.st_mtime && origin.file.st_size == now.file.st_size;
    return equal ? ours : replaced;
}
inline bool stillLoaded() { return owner() == ours; }

// An installation proves its start once, so a later short drive leaves no attempt behind.
inline bool allow() {
    const char* decision;
    const bool allowed = proven() ? page_guard::allow_proven(guard_paths, decision) :
                                    page_guard::allow(guard_paths, decision);
    log(decision);
    return allowed;
}

// false when the library cannot be looked at now, so the page asks again later
inline bool prove() {
    const Owner who = owner();
    if (who == unknown) return false;
    if (who == replaced) {
        log("proof: skipped, the installed library is not the one loaded");
        return true;
    }
    // the proof comes before its attempt goes, so a power cut between the two leaves the proof
    if (!page_guard::mark(guard_paths.directory, proven_path, proven_tmp)) log("proof: mark write failed");
    log(page_guard::prove(guard_paths) ? "proof: attempt removed" : "proof: unlink failed");
    return true;
}
}
#endif
