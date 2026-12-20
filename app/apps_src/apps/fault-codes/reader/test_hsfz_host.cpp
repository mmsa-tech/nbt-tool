// SPDX-License-Identifier: GPL-3.0-only
// HSFZ transport and clear sequence against a loopback fake server
#include "apps/fault-codes/reader/hsfz.hpp"
#include "apps/fault-codes/reader/scan.hpp"
#include <assert.h>
#include <fstream>
#include <iterator>
#include <netinet/in.h>
#include <signal.h>
#include <stdio.h>
#include <sys/socket.h>
#include <sys/wait.h>
#include <unistd.h>

using namespace faults;

namespace {

void expected(int fd, const uint8_t* request, size_t size) {
    for (size_t i = 0; i < size; ++i) {
        uint8_t byte;
        assert(read(fd, &byte, 1) == 1 && byte == request[i]);
    }
}

void transmit(int fd, const uint8_t* frame, size_t size) {
    for (size_t i = 0; i < size; ++i) assert(write(fd, frame + i, 1) == 1);
}

int listener() {
    const int fd = socket(AF_INET, SOCK_STREAM, 0);
    const int yes = 1;
    struct sockaddr_in local = sockaddr_in();
    local.sin_family = AF_INET;
    local.sin_port = htons(6801);
    local.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    assert(fd >= 0 && !setsockopt(fd, SOL_SOCKET, SO_REUSEADDR, &yes, sizeof yes));
    assert(!bind(fd, reinterpret_cast<struct sockaddr*>(&local), sizeof local) && !listen(fd, 1));
    return fd;
}

const uint8_t readRequest[] = {0, 0, 0, 5, 0, 1, 0xF4, 0x63, 0x19, 2, 0x0C};
const uint8_t pending[] = {0, 0, 0, 5, 0, 1, 0x63, 0xF4, 0x7F, 0x19, 0x78};

void transportCases(int server) {
    const uint8_t ack[] = {0, 0, 0, 5, 0, 2, 0xF4, 0x63, 0x19, 2, 0x0C};
    const uint8_t found[] = {0, 0, 0, 9, 0, 1, 0x63, 0xF4, 0x59, 2, 0xFF, 0x18, 0, 1, 0x0C};
    const uint8_t cut[] = {0, 0, 0, 13, 0, 1, 0x63, 0xF4, 0x59, 2, 0xFF, 0x14, 0, 1, 4, 0};
    const uint8_t wrong[] = {0, 0, 0, 5, 0, 1, 0x63, 0xF3, 0x59, 2, 0xFF};
    int fd = accept(server, NULL, NULL);
    assert(fd >= 0);
    expected(fd, readRequest, sizeof readRequest);
    transmit(fd, ack, sizeof ack);
    transmit(fd, pending, sizeof pending);
    transmit(fd, found, sizeof found);
    expected(fd, readRequest, sizeof readRequest);
    transmit(fd, cut, sizeof cut);
    assert(!close(fd));

    fd = accept(server, NULL, NULL);
    assert(fd >= 0);
    expected(fd, readRequest, sizeof readRequest);
    transmit(fd, wrong, sizeof wrong);
    assert(!close(fd));

    fd = accept(server, NULL, NULL);
    assert(fd >= 0);
    expected(fd, readRequest, sizeof readRequest);
    transmit(fd, pending, sizeof pending);
    sleepUntil(nowMs() + 3000);
    transmit(fd, pending, sizeof pending);
    uint8_t byte;
    assert(read(fd, &byte, 1) == 0);
    assert(!close(fd));
}

void clearCase(int server) {
    const uint8_t clear[] = {0, 0, 0, 6, 0, 1, 0xF4, 0x63, 0x14, 0xFF, 0xFF, 0xFF};
    const uint8_t refused[] = {0, 0, 0, 5, 0, 1, 0x63, 0xF4, 0x7F, 0x14, 0x21};
    const uint8_t id[] = {0, 0, 0, 5, 0, 1, 0xF4, 0x63, 0x22, 0xF1, 0x50};
    const uint8_t variant[] = {0, 0, 0, 8, 0, 1, 0x63, 0xF4, 0x62, 0xF1, 0x50, 0x00, 0xAB, 0xCD};
    const uint8_t empty[] = {0, 0, 0, 5, 0, 1, 0x63, 0xF4, 0x59, 2, 0xFF};
    const int fd = accept(server, NULL, NULL);
    assert(fd >= 0);
    expected(fd, clear, sizeof clear);
    const Millis cleared_ms = nowMs();
    transmit(fd, refused, sizeof refused);
    expected(fd, id, sizeof id);
    const Millis id_ms = nowMs();
    assert(id_ms - cleared_ms >= kSpacingMs);
    transmit(fd, variant, sizeof variant);
    expected(fd, readRequest, sizeof readRequest);
    assert(nowMs() - id_ms >= kSpacingMs);
    transmit(fd, empty, sizeof empty);
    assert(!close(fd));
}

}

int main() {
    alarm(20);
    const int server = listener();
    const pid_t child = fork();
    assert(child >= 0);
    if (!child) {
        transportCases(server);
        clearCase(server);
        _exit(0);
    }
    assert(!close(server));
    Hsfz local;
    const Millis late_ms = nowMs();
    assert(local.ask(Request(kClear), late_ms + 5000, late_ms - kClearSendMs - 1).state == kLate);
    const Request req(kRead);
    const Reply found = local.ask(req, nowMs() + 1000);
    assert(found.state == kOk && found.faults.size() == 1 && found.faults[0].code == 0x180001);
    const Reply cut = local.ask(req, nowMs() + 1000);
    assert(cut.state == kIncomplete && cut.faults.size() == 1 && cut.faults[0].code == 0x140001);
    assert(local.ask(req, nowMs() + 1000).state == kIncomplete);
    const Millis started_ms = nowMs();
    assert(local.ask(req, started_ms + 9000).state == kNoReply);
    assert(nowMs() - started_ms >= kPendingMs && nowMs() - started_ms < 7000);

    const Paths paths = {"result", "progress", "reader-trace", "must-not-open.lock"};
    Operation op;
    op.id = "17";
    op.action = "clear";
    op.target = "63";
    op.unit = kHead;
    const Millis clear_ms = nowMs();
    assert(scan(paths, op, ".", clear_ms, clear_ms + 5000) == "fault-codes 1\nop 17 clear 63\nclear 63 refused-21\n"
                                                  "unit 63 ok 0 00ABCD\nend done\n");
    std::ifstream progress(paths.progress, std::ios::binary);
    const std::string bytes((std::istreambuf_iterator<char>(progress)), std::istreambuf_iterator<char>());
    assert(bytes == "op 17 63 rereading\n" && access(paths.lock, F_OK) == -1);
    int status;
    assert(waitpid(child, &status, 0) == child && WIFEXITED(status) && !WEXITSTATUS(status));
}
