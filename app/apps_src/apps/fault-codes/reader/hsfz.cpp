// SPDX-License-Identifier: GPL-3.0-only
// exchange BMW HSFZ diagnostic telegrams with the local NBT server
#include "apps/fault-codes/reader/hsfz.hpp"
#include <fcntl.h>
#include <netinet/in.h>
#include <poll.h>
#include <sys/socket.h>
#include <unistd.h>

namespace faults {
namespace {

enum { kTester = 0xF4, kPort = 6801, kConnectMs = 1000, kData = 1, kAck = 2, kUnknownTarget = 0x43 };

bool ready(int fd, short events, Millis end_ms) {
    struct pollfd item = {fd, events, 0};
    for (Millis now_ms = nowMs(); now_ms >= 0 && now_ms < end_ms; now_ms = nowMs()) {
        const int count = poll(&item, 1, int(end_ms - now_ms));
        if (count > 0) return true;
        if (!count || errno != EINTR) return false;
    }
    return false;
}

size_t transfer(int fd, uint8_t* p, size_t size, Millis end_ms, bool sending) {
    size_t done = 0;
    while (done < size && ready(fd, sending ? POLLOUT : POLLIN, end_ms)) {
        const ssize_t count = sending ? write(fd, p + done, size - done) : read(fd, p + done, size - done);
        if (!count) break;
        if (count > 0) done += count;
        else if (errno != EAGAIN && errno != EWOULDBLOCK && errno != EINTR) break;
    }
    return done;
}

bool acknowledges(const uint8_t* body, size_t size, const Request& req) {
    if (size < 2 || size > req.size + 2 || body[0] != kTester || body[1] != kHead) return false;
    return std::equal(body + 2, body + size, req.bytes);
}

}

bool Hsfz::connectLocal(Millis deadline_ms) {
    const Millis due_ms = std::min(deadline_ms, nowMs() + kConnectMs);
    if (nowMs() >= due_ms) return false;
    socket_ = socket(AF_INET, SOCK_STREAM, 0);
    if (socket_ < 0 || fcntl(socket_, F_SETFL, O_NONBLOCK) < 0) return false;
    struct sockaddr_in address = sockaddr_in();
    address.sin_family = AF_INET;
    address.sin_port = htons(kPort);
    address.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    if (!connect(socket_, reinterpret_cast<struct sockaddr*>(&address), sizeof address)) return true;
    if (errno != EINPROGRESS || !ready(socket_, POLLOUT, due_ms)) return false;
    int error = 0;
    socklen_t size = sizeof error;
    return !getsockopt(socket_, SOL_SOCKET, SO_ERROR, &error, &size) && !error;
}

void Hsfz::disconnect() {
    if (socket_ >= 0) close(socket_);
    socket_ = -1;
}

Reply Hsfz::ask(const Request& req, Millis deadline_ms, Millis started_ms) {
    const bool clear = req.service() == kClear;
    const Millis send_ms = clear ? std::min(deadline_ms, started_ms + kClearSendMs + 1) : deadline_ms;
    if (clear && clearLate(started_ms, nowMs())) return Reply(kLate);
    if (socket_ < 0 && !connectLocal(send_ms)) {
        disconnect();
        return Reply(clear && clearLate(started_ms, nowMs()) ? kLate : kLink);
    }
    ReplyWindow window(nowMs(), deadline_ms);
    uint8_t frame[12] = {0, 0, 0, uint8_t(req.size + 2), 0, kData, kTester, kHead};
    std::copy(req.bytes, req.bytes + req.size, frame + 8);
    Reply reply(kLink);
    if (clear) {
        const bool writable = ready(socket_, POLLOUT, send_ms);
        if (clearLate(started_ms, nowMs())) reply.state = kLate;
        else if (writable) {
            const ssize_t sent = write(socket_, frame, req.size + 8);
            if (sent == ssize_t(req.size + 8)) {
                ReplyWindow response(nowMs(), deadline_ms);
                reply = clearReply(receive(req, response));
            } else if (sent > 0) reply.state = kUnknown;
        }
    } else if (transfer(socket_, frame, req.size + 8, window.due(), true) == req.size + 8) {
        reply = receive(req, window);
    }
    if (reply.state != kOk && reply.state != kRefused) disconnect();
    return reply;
}

Reply Hsfz::receive(const Request& req, ReplyWindow& window) {
    uint8_t header[6], body[kReplyBytes + 2];
    size_t pending_bytes = 0;
    for (;;) {
        const size_t head = transfer(socket_, header, sizeof header, window.due(), false);
        if (head != sizeof header) {
            Reply reply(head ? kIncomplete : kNoReply);
            reply.bytes = head ? head : pending_bytes;
            return reply;
        }
        const uint32_t declared = (uint32_t(be16(header)) << 16) | be16(header + 2);
        const size_t size = transfer(socket_, body, std::min<size_t>(declared, sizeof body), window.due(), false);
        const unsigned control = be16(header + 4);
        const bool complete = size == declared;
        if (control == kAck && complete && acknowledges(body, size, req)) continue;
        Reply reply(kIncomplete);
        if (size >= 2 && body[0] == kHead && body[1] == kTester) {
            if (control == kData) reply = decode(req, body + 2, size - 2, complete);
            if (control == kUnknownTarget && complete && size == 2) reply.state = kNoReply;
        }
        reply.bytes = size + sizeof header;
        if (reply.state != kPending) return reply;
        pending_bytes = reply.bytes;
        if (!window.advance(reply, nowMs())) {
            reply.state = kNoReply;
            return reply;
        }
    }
}

}
