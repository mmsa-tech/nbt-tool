// SPDX-License-Identifier: GPL-3.0-only
// launching and reaping the diagnostic child without blocking iDrive
#include "apps/fault-codes/page/reader.hpp"
#include "apps/fault-codes/page/runtime_paths.hpp"
#include <signal.h>
#include <spawn.h>
#include <string.h>
#include <sys/wait.h>

namespace faults {
static pid_t launch(const Operation& operation) {
    char id[24], until[24];
    snprintf(id, sizeof id, "%llu", static_cast<unsigned long long>(operation.id));
    snprintf(until, sizeof until, "%llu", static_cast<unsigned long long>(operation.until));
    const bool clear = operation.kind == clear_memory;
    char code[4];
    const char* args[] = {reader_path, app_dir, clear ? "clear" : operation.kind == search_memory ? "search" : "read",
                          clear ? addressCode(int(operation.address), code) : id, clear ? until : 0, clear ? id : 0, 0};
    const char* env[] = {"LD_LIBRARY_PATH=/opt/sys/lib:/lib:/usr/lib:/boot/lib", "PATH=/bin:/usr/bin:/boot/bin", 0};
    struct inheritance inherit;
    memset(&inherit, 0, sizeof inherit);
    inherit.flags = SPAWN_SETGROUP | SPAWN_SETSIGDEF | SPAWN_SETSIGMASK;
    inherit.pgroup = SPAWN_NEWPGROUP;
    sigfillset(&inherit.sigdefault);
    sigemptyset(&inherit.sigmask);
    const int fds[] = {SPAWN_FDCLOSED, SPAWN_FDCLOSED, SPAWN_FDCLOSED};
    return spawn(reader_path, 3, fds, &inherit, const_cast<char**>(args), const_cast<char**>(env));
}

Reader::Reader(uint64_t seed) : operation(), result(), child_(0), started_(0), expired_(false) {
    operation.id = (seed ^ unsigned(getpid())) & 0x3fffffff;
}

static bool discard(const char* path) {
    return unlink(path) == 0 || errno == ENOENT;
}

bool Reader::start(Kind kind, Unit unit, unsigned address, uint64_t now, uint64_t until) {
    if (running() || !now || !discard(RAM3_FAULTS_RESULT) || !discard(RAM3_FAULTS_PROGRESS)) return false;
    if (kind == clear_memory && until <= now) return false;
    ++operation.id;
    operation.kind = kind;
    operation.unit = unit;
    operation.address = kind == clear_memory ? address : 0;
    operation.until = until;
    child_ = launch(operation);
    started_ = now;
    expired_ = false;
    return running();
}

// once the clear's last moment to go out has passed it went out or never will, and the reader's answer counts
void Reader::revoke(uint64_t now) {
    if (running() && operation.kind == clear_memory && now <= operation.until + 50) kill(child_, SIGKILL);
}

ReaderEvent Reader::poll(uint64_t now) {
    if (!running()) return unchanged;
    const pid_t status = waitpid(child_, 0, WNOHANG);
    if (status < 0 && errno != ECHILD) return unchanged;
    if (status != 0) child_ = 0;
    if (expired_) return unchanged;
    // a search asks every address of the list, a unit that is not there waits out its timeout
    if (now >= started_ && now - started_ >= 300000) {
        expired_ = true;
        return timed_out;
    }
    if (running()) return unchanged;
    FILE* file = fopen(RAM3_FAULTS_RESULT, "r");
    if (!file) return invalid_result;
    const bool complete = parseResult(file, operation, result);
    fclose(file);
    return complete ? result_ready : invalid_result;
}

bool Reader::progress(Progress& out) const {
    if (!running() || expired_) return false;
    FILE* file = fopen(RAM3_FAULTS_PROGRESS, "r");
    if (!file) return false;
    const bool valid = parseProgress(file, operation.id, out);
    fclose(file);
    return valid && (operation.kind != clear_memory || out.address < 0 || out.address == int(operation.address));
}
}
