// SPDX-License-Identifier: GPL-3.0-only
// look up exact short descriptions and optional exact index mappings
#include "apps/fault-codes/reader/texts.hpp"
#include <fcntl.h>
#include <sstream>
#include <sys/stat.h>
#include <unistd.h>

namespace faults {
namespace {

const size_t kDictionaryBytes = 16 * 1024 * 1024;
const size_t kTextBytes = 120;

std::string load(const std::string& path, Millis deadline_ms) {
    const int fd = open(path.c_str(), O_RDONLY | O_NONBLOCK);
    if (fd < 0) return "";
    struct stat status;
    std::string data;
    if (!fstat(fd, &status) && S_ISREG(status.st_mode) && status.st_size >= 0 &&
        size_t(status.st_size) <= kDictionaryBytes) {
        char block[4096];
        while (nowMs() < deadline_ms) {
            const ssize_t size = read(fd, block, sizeof block);
            if (size < 0 && errno == EINTR) continue;
            if (size == 0) { close(fd); return data; }
            if (size < 0 || data.size() + size > kDictionaryBytes) break;
            data.append(block, size);
        }
    }
    close(fd);
    return "";
}

bool hex(const std::string& token, size_t width, unsigned& value) {
    if (token.size() != width) return false;
    value = 0;
    for (size_t i = 0; i < width; ++i) {
        const char ch = token[i];
        if (ch >= '0' && ch <= '9') value = value * 16 + ch - '0';
        else if (ch >= 'A' && ch <= 'F') value = value * 16 + ch - 'A' + 10;
        else if (ch >= 'a' && ch <= 'f') value = value * 16 + ch - 'a' + 10;
        else return false;
    }
    return true;
}

bool hasUnit(const std::string& list, unsigned unit) {
    std::istringstream units(list);
    std::string token;
    while (std::getline(units, token, ',')) {
        unsigned address;
        if (hex(token, 2, address) && address == unit) return true;
    }
    return false;
}

std::string sanitize(std::string text) {
    if (!text.empty() && text[text.size() - 1] == '\r') text.resize(text.size() - 1);
    if (text.size() > kTextBytes) text.resize(kTextBytes);
    for (size_t i = 0; i < text.size(); ++i) {
        const unsigned char ch = text[i];
        if (ch < 32 || ch > 126) text[i] = ' ';
    }
    return text;
}

std::string matchingType(const std::string& data, unsigned unit, const char* variant, Millis deadline_ms) {
    if (!variant[0]) return "";
    unsigned index;
    if (!hex(variant, 6, index)) return "";
    std::istringstream lines(data);
    std::string line, result;
    while (nowMs() < deadline_ms && std::getline(lines, line)) {
        if (line.compare(0, 2, "U ")) continue;
        std::istringstream row(line);
        std::string tag, address, key, type;
        unsigned mapped;
        if (row >> tag >> address >> key >> type && hasUnit(address, unit) && hex(key, 6, mapped) && mapped == index) {
            if (!result.empty() && type != result) return "";
            result = type;
        }
    }
    return result;
}

}

Texts lookup(const std::string& path, unsigned unit, const Reply& reply, Millis deadline_ms) {
    Texts texts, indexed;
    if (reply.faults.empty()) return texts;
    const std::string data = load(path, deadline_ms);
    const std::string type = matchingType(data, unit, reply.variant, deadline_ms);
    for (size_t i = 0; i < reply.faults.size(); ++i) texts[reply.faults[i].code] = "";

    std::istringstream lines(data);
    std::string line;
    while (nowMs() < deadline_ms && std::getline(lines, line)) {
        const size_t bar = line.find('|');
        if (line.compare(0, 2, "C ") || bar == std::string::npos) continue;
        std::istringstream row(line.substr(0, bar));
        std::string tag, key, code, extra;
        unsigned value;
        if (!(row >> tag >> key >> code) || row >> extra || !hex(code, 6, value) || !texts.count(value)) continue;
        if (!type.empty() && key == type)
            indexed.insert(std::make_pair(value, sanitize(line.substr(bar + 1))));
        else if (hasUnit(key, unit) && texts[value].empty())
            texts[value] = sanitize(line.substr(bar + 1));
    }
    for (Texts::const_iterator it = indexed.begin(); it != indexed.end(); ++it) texts[it->first] = it->second;
    return texts;
}

}
