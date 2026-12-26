// SPDX-License-Identifier: GPL-3.0-only
// installed folder, guard markers and logs
#ifndef APPS_CLUSTER_TEMPERATURES_PAGE_PATHS_HPP
#define APPS_CLUSTER_TEMPERATURES_PAGE_PATHS_HPP
#include "apps/cluster-temperatures/ram_files.h"
#include "platform/idrive/page_runtime.hpp"
#include "platform/session-log/session-log.hpp"

namespace dials_page {
#define DIALS_HOME "/var/opt/hmi/data/rw/Plugins/ClusterTemps"
const char program_path[] = DIALS_HOME "/nbt_dials";
// there while the temperatures are switched on; written only when the button is pressed
const char on_path[] = DIALS_HOME "/on";
const char on_tmp[] = DIALS_HOME "/on.tmp";
const char proven_path[] = DIALS_HOME "/proven";
const char proven_tmp[] = DIALS_HOME "/proven.tmp";
const page_guard::Paths guard_paths = {
    DIALS_HOME, DIALS_HOME "/armed", DIALS_HOME "/attempt", DIALS_HOME "/attempt.tmp",
    DIALS_HOME "/disabled", DIALS_HOME "/disabled.tmp", RAM3_CLUSTER_PAGE_LOG ".loaded",
    "/fs/usb0/disable_aacp.txt", "/fs/usb1/disable_aacp.txt"
};
const session_log::Paths log_paths = {
    DIALS_HOME "/nbt_log", "/nbt-log-cluster-temperatures", DIALS_HOME, RAM3_CLUSTER_PAGE_LOG,
    RAM3_CLUSTER_READER_LOG, SESSION_LOG_FOLDER "cluster-temperatures"
};
#undef DIALS_HOME
inline void log(const char* message) { session_log::say(log_paths.page_log, message); }
inline bool proven() { return access(proven_path, F_OK) == 0; }
inline bool allow() {
    const char* decision;
    const bool allowed = proven() ? page_guard::allow_proven(guard_paths, decision) :
                                    page_guard::allow(guard_paths, decision);
    log(decision);
    return allowed;
}
inline void prove() {
    if (!page_guard::mark(guard_paths.directory, proven_path, proven_tmp)) log("proof: mark write failed");
    log(page_guard::prove(guard_paths) ? "proof: attempt removed" : "proof: unlink failed");
}
}
#endif
