// SPDX-License-Identifier: GPL-3.0-only
// atomic RAM publication, exclusive diagnostics and bounded logging
#include "apps/fault-codes/reader/files.hpp"
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

namespace faults {
namespace {

bool writeAll(int fd, const std::string& record) {
    size_t offset = 0;
    while (offset < record.size()) {
        const ssize_t sent = write(fd, record.data() + offset, record.size() - offset);
        if (sent > 0) offset += sent;
        else if (!sent || errno != EINTR) return false;
    }
    return true;
}

bool lockFile(int fd) {
    struct flock lock;
    memset(&lock, 0, sizeof lock);
    lock.l_type = F_WRLCK;
    lock.l_whence = SEEK_SET;
    return fcntl(fd, F_SETLK, &lock) != -1;
}

}

bool publish(const char* path, const std::string& record) {
    std::string temporary = std::string(path) + ".XXXXXX";
    const int fd = mkstemp(&temporary[0]);
    if (fd < 0) return false;
    const bool written = writeAll(fd, record);
    const bool closed = close(fd) == 0;
    if (written && closed && rename(temporary.c_str(), path) == 0) return true;
    unlink(temporary.c_str());
    return false;
}

bool progress(const char* path, const Operation& op, unsigned unit, const char* step) {
    char address[3] = "-";
    if (unit) snprintf(address, sizeof address, "%02X", unit);
    return publish(path, "op " + op.id + " " + address + " " + step + "\n");
}

int lockReader(const char* path, Millis deadline_ms, bool& busy, const Operation* op, const char* progress_path) {
    busy = false;
    const int fd = open(path, O_WRONLY | O_CREAT | O_NONBLOCK, 0644);
    if (fd < 0) return -1;
    struct stat status;
    if (fstat(fd, &status) || !S_ISREG(status.st_mode)) { close(fd); return -1; }
    const bool clear = op && op->clear();
    bool contended = false;
    for (Millis now_ms = nowMs(); now_ms >= 0 && now_ms < deadline_ms; now_ms = nowMs()) {
        if (lockFile(fd)) return fd;
        if (errno == EINTR) continue;
        if (errno != EACCES && errno != EAGAIN) { contended = false; break; }
        if (clear) { busy = true; break; }
        if (!contended && op && progress_path) progress(progress_path, *op, kEngine, "waiting-lock");
        contended = true;
        sleepUntil(std::min(deadline_ms, now_ms + kLockRetryMs));
    }
    busy = busy || (contended && nowMs() >= deadline_ms);
    close(fd);
    return -1;
}

void logReply(const char* path, const Operation& op, unsigned unit, unsigned service,
              Millis start_ms, const Reply& reply) {
    char line[160];
    const Millis now_ms = nowMs();
    char routine[24];
    snprintf(routine, sizeof routine, "routine-refused-%02X", reply.nrc);
    const std::string result = reply.state == kRoutineRefused ? routine
                               : reply.state == kLink ? "link" : outcome(reply, false);
    const int length = snprintf(line, sizeof line, "%lld %s %02X %02X %lld %u %s\n", now_ms, op.id.c_str(),
                                unit, service, now_ms - start_ms, unsigned(reply.bytes), result.c_str());
    if (length <= 0 || size_t(length) >= sizeof line) return;
    const int fd = open(path, O_CREAT | O_WRONLY | O_APPEND | O_NONBLOCK, 0644);
    if (fd < 0) return;
    struct stat status;
    if (lockFile(fd) && !fstat(fd, &status) && S_ISREG(status.st_mode) &&
        (status.st_size + length <= kLogBytes || ftruncate(fd, 0) == 0))
        writeAll(fd, std::string(line, length));
    close(fd);
}

}
