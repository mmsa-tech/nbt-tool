// SPDX-License-Identifier: GPL-3.0-only
// host tests for lock ownership, exact text matching and RAM record bytes
#include "apps/fault-codes/reader/files.hpp"
#include "apps/fault-codes/reader/texts.hpp"
#include <assert.h>
#include <fstream>
#include <iterator>
#include <string.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <unistd.h>

using namespace faults;

namespace {

std::string bytes(const char* path) {
    std::ifstream input(path, std::ios::binary);
    return std::string(std::istreambuf_iterator<char>(input), std::istreambuf_iterator<char>());
}

Operation reading() {
    Operation op;
    op.id = "005";
    op.action = "read";
    op.target = "all";
    return op;
}

void lockBusy() {
    bool busy = true;
    const int fd = lockReader("reader.lock", nowMs() + 100, busy);
    assert(fd >= 0 && !busy);
    const pid_t child = fork();
    assert(child >= 0);
    if (!child) {
        close(fd);
        const Millis started_ms = nowMs();
        const Operation op = reading();
        assert(lockReader("reader.lock", started_ms + 550, busy, &op, "progress") < 0 && busy);
        assert(nowMs() - started_ms >= 550);
        assert(bytes("progress") == "op 005 12 waiting-lock\n");
        Operation clear = op;
        clear.action = "clear";
        const Millis clear_ms = nowMs();
        assert(lockReader("reader.lock", clear_ms + 2000, busy, &clear) < 0 && busy);
        assert(nowMs() - clear_ms < kLockRetryMs);
        _exit(0);
    }
    int result;
    assert(waitpid(child, &result, 0) == child && WIFEXITED(result) && !WEXITSTATUS(result));
    assert(!close(fd));
    const int next = lockReader("reader.lock", nowMs() + 100, busy);
    assert(next >= 0 && !busy && !close(next));
    assert(!access("reader.lock", F_OK));
}

void lockReleased() {
    bool busy = true;
    const int fd = lockReader("reader.lock", nowMs() + 100, busy);
    assert(fd >= 0);
    unlink("progress");
    const pid_t child = fork();
    assert(child >= 0);
    if (!child) {
        close(fd);
        const Operation op = reading();
        const int next = lockReader("reader.lock", nowMs() + 3000, busy, &op, "progress");
        assert(next >= 0 && !busy);
        _exit(0);
    }
    const Millis deadline_ms = nowMs() + 2000;
    while (access("progress", F_OK) && nowMs() < deadline_ms) usleep(1000);
    assert(bytes("progress") == "op 005 12 waiting-lock\n");
    assert(!close(fd));
    int status;
    assert(waitpid(child, &status, 0) == child && WIFEXITED(status) && !WEXITSTATUS(status));
}

void exactTexts(const char* source) {
    const uint8_t list[] = {0x59, 2, 0xFF, 0x18, 0, 1, 0xAD, 0x00, 0, 2, 0x2C};
    Reply reply = decode(Request(kRead), list, sizeof list, true);
    assert(lookup(source, kEngine, reply, nowMs() + 1000)[0x180001] == "Catalytic converter not cleaning well enough");
    assert(lookup(source, kHead, reply, nowMs() + 1000)[0x180001].empty());

    const std::string dictionary = "U 12 00ABCD dmeA\r\nU 12 00ABCE dmeB\r\n"
        "C 63 180001|wrong unit\r\nC 12,13 180001|shared\r\n"
        "C dmeA 180001|A\t" + std::string(130, 'x') + "\r\nC dmeB 000002|B\r\n";
    assert(publish("dtc-texts.txt", dictionary));
    const char* indices[] = {"00ABCD", "00ABCE", "00ABCF"};
    for (unsigned i = 0; i < 3; ++i) {
        std::copy(indices[i], indices[i] + 7, reply.variant);
        const Texts texts = lookup("dtc-texts.txt", kEngine, reply, nowMs() + 1000);
        assert(texts.at(0x180001) == (i ? "shared" : "A " + std::string(118, 'x')));
        assert(texts.at(2) == (i == 1 ? "B" : ""));
    }
    assert(!unlink("dtc-texts.txt"));
}

void records() {
    Operation op = reading();
    assert(progress("progress", op, 0, "identifying"));
    assert(bytes("progress") == "op 005 - identifying\n");
    assert(progress("progress", op, kHead, "reading"));
    assert(bytes("progress") == "op 005 63 reading\n");
    const uint8_t list[] = {0x59, 2, 0xFF, 0x18, 0, 1, 0xAD, 0};
    Reply reply = decode(Request(kRead), list, sizeof list, true);
    reply.total += 64;
    memcpy(reply.variant, "00ABCD", sizeof reply.variant);
    const std::string result = op.header() + unitRecord(kEngine, reply, ".", nowMs() + 1000) +
                               unitRecord(kHead, Reply(kNoReply), ".", nowMs() + 1000) + "end done\n";
    assert(publish("result", result));
    assert(bytes("result") == "fault-codes 1\nop 005 read all\nunit 12 incomplete 1 00ABCD\n"
                              "fault 12 180001 AD \nmore 12 64\nunit 63 no-reply 0 -\nend done\n");
    assert(clearRecord(kEngine, Reply(kOk)) == "clear 12 cleared\n");
    assert(clearRecord(kHead, negative(0x33, 3, kRefused)) == "clear 63 refused-33\n");
    assert(clearRecord(kEngine, negative(0x22, 5, kRoutineRefused)) == "clear 12 blocked-routine-22\n");
    assert(clearRecord(kEngine, Reply(kBusy)) == "clear 12 blocked-busy\n");
    assert(clearRecord(kHead, Reply()) == "clear 63 unknown\n");
    assert(clearRecord(kHead, Reply(kLate)) == "clear 63 blocked-late\n");

    assert(publish("log", std::string(kLogBytes, 'x')));
    logReply("log", op, kEngine, kRead, nowMs(), negative(0x31, 5, kRoutineRefused));
    const std::string log = bytes("log");
    assert(log.size() < kLogBytes && log.find(" 005 12 19 ") != std::string::npos);
    assert(log.find(" 5 routine-refused-31\n") != std::string::npos);
}

}

int main(int argc, char** argv) {
    assert(argc == 2);
    lockBusy();
    lockReleased();
    exactTexts(argv[1]);
    records();
}
