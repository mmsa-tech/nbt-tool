// SPDX-License-Identifier: GPL-3.0-only
// launch one reader operation and publish a terminal record
#include "apps/fault-codes/ram_files.h"
#include "apps/fault-codes/reader/scan.hpp"
#include <fcntl.h>
#include <pthread.h>
#include <signal.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

namespace faults {
namespace {

const Paths paths = {RAM3_FAULTS_RESULT, RAM3_FAULTS_PROGRESS, RAM3_FAULTS_READER_LOG, RAM3_FAULTS_LOCK};

bool decimal(const char* text) {
    return *text && strspn(text, "0123456789") == strlen(text) && strlen(text) < 19;
}

// read: <folder> read <id>; clear: <folder> clear <unit> <until_ms> <id>
bool parse(int argc, char** argv, Operation& op) {
    const bool clear = argc == 6 && !strcmp(argv[2], "clear");
    if (!clear && (argc != 4 || strcmp(argv[2], "read"))) return false;
    op.id = argv[argc - 1];
    if (op.id.empty() || op.id.find_first_not_of("0123456789") != std::string::npos) return false;
    op.action = argv[2];
    op.target = clear ? argv[3] : "all";
    if (clear) {
        if (!decimal(argv[4])) return false;
        op.until_ms = strtoll(argv[4], NULL, 10);
        if (op.target.size() == 2 && op.target.find_first_not_of("0123456789abcdefABCDEF") == std::string::npos)
            op.unit = strtoul(argv[3], NULL, 16);
        else op.target = "-";
    }
    return true;
}

struct Watchdog {
    pthread_mutex_t lock;
    Millis start_ms;
    std::string timeout;
    bool published;
};

void forceExit(int) { _exit(1); }

void* watch(void* data) {
    Watchdog& watchdog = *static_cast<Watchdog*>(data);
    sleepUntil(watchdog.start_ms + kWatchdogMs - 100);
    if (!pthread_mutex_trylock(&watchdog.lock)) {
        watchdog.published = publish(paths.result, watchdog.timeout);
        pthread_mutex_unlock(&watchdog.lock);
    }
    sleepUntil(watchdog.start_ms + kWatchdogMs);
    _exit(1);
}

bool setup() {
    if (signal(SIGPIPE, SIG_IGN) == SIG_ERR || signal(SIGALRM, &forceExit) == SIG_ERR) return false;
    sigset_t alarms;
    if (sigemptyset(&alarms) || sigaddset(&alarms, SIGALRM) || pthread_sigmask(SIG_UNBLOCK, &alarms, NULL))
        return false;
    const int sink = open("/dev/null", O_WRONLY);
    if (sink < 0) return false;
    const bool quiet = dup2(sink, STDOUT_FILENO) >= 0 && dup2(sink, STDERR_FILENO) >= 0;
    if (sink > STDERR_FILENO) close(sink);
    return quiet;
}

}
}

int main(int argc, char** argv) {
    using namespace faults;
    const Millis started_ms = nowMs();
    Operation op;
    if (!parse(argc, argv, op)) return 2;
    Watchdog watchdog;
    watchdog.start_ms = started_ms;
    watchdog.timeout = op.header();
    if (op.clear() && (op.unit == kEngine || op.unit == kHead))
        watchdog.timeout += clearRecord(op.unit, Reply(kUnknown));
    watchdog.timeout += "end failed timeout\n";
    watchdog.published = false;
    pthread_t thread;
    if (watchdog.start_ms < 0 || !setup() || pthread_mutex_init(&watchdog.lock, NULL)) {
        publish(paths.result, op.header() + "end failed local\n");
        return 1;
    }
    alarm(kWatchdogMs / 1000);
    if (pthread_create(&thread, NULL, &watch, &watchdog)) {
        publish(paths.result, op.header() + "end failed local\n");
        _exit(1);
    }
    const Millis deadline_ms = watchdog.start_ms + (op.clear() ? kClearMs : kReadMs);
    // a clear goes out only before the page's deadline, and never later than the reader's own limit
    const Millis until_ms = std::min(op.clear() ? op.until_ms : started_ms + kClearSendMs, started_ms + kClearSendMs);
    const std::string record = scan(paths, op, argv[1], until_ms - kClearSendMs, deadline_ms);
    pthread_mutex_lock(&watchdog.lock);
    if (watchdog.published) _exit(1);
    const bool published = publish(paths.result, record);
    _exit(published && record.find("\nend failed ") == std::string::npos ? 0 : 1);
}
