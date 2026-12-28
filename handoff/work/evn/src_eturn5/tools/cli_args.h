// (1.4) the CLI's argument parsing, strict: every argument after the files is exactly "key=value" or "key@seconds=value", the
// value (and the seconds) a whole finite number with nothing after it. Anything else is an error, never a silent default: a shell
// variable holding "gain=8 master=10" unquoted reaches the CLI as ONE argument, which atof would have read as gain=8 alone.
// Kept in a header so tests/hanwell_tests.cpp checks it.
// SPDX-License-Identifier: AGPL-3.0-or-later
#pragma once
#include <cerrno>
#include <cmath>
#include <cstdlib>
#include <string>

namespace hwcli {

// a whole finite number: strtod consumes all of s (no leading or trailing space, no second token)
inline bool number(const std::string& s, double& v) {
    if (s.empty() || std::isspace((unsigned char)s[0])) return false;
    errno = 0; char* end = nullptr; v = std::strtod(s.c_str(), &end);
    return errno == 0 && end == s.c_str() + s.size() && std::isfinite(v);
}

struct Arg { std::string key; double value = 0; bool move = false; double at = 0; };

// "key=value" or "key@seconds=value"; err says what is wrong
inline bool parseArg(const std::string& a, Arg& out, std::string& err) {
    const auto eq = a.find('=');
    if (eq == std::string::npos || eq == 0) { err = "not key=value: '" + a + "'"; return false; }
    std::string k = a.substr(0, eq); const std::string v = a.substr(eq + 1);
    for (char c : k) if (std::isspace((unsigned char)c)) { err = "space in the key: '" + a + "'"; return false; }
    if (!number(v, out.value)) { err = "the value is not one whole number: '" + a + "'"; return false; }
    const auto at = k.find('@'); out.move = at != std::string::npos;
    if (out.move) {
        if (!number(k.substr(at + 1), out.at) || out.at < 0) { err = "the move's time is not one whole number of seconds: '" + a + "'"; return false; }
        k = k.substr(0, at);
    }
    if (k.empty()) { err = "empty key: '" + a + "'"; return false; }
    out.key = k; return true;
}

}  // namespace hwcli
