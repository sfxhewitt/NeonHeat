#include "sb/Json.h"

#include <cstdint>
#include <cstdlib>
#include <cstring>

namespace sb {

namespace {
/// Deeper than any content file; keeps a damaged or hostile one from overrunning the stack.
constexpr int kMaxDepth = 96;

bool isDigit(char c) { return c >= '0' && c <= '9'; }

/// Decimal to double without the C locale. Up to 2^53 and 10^22 both parts are exact, so one multiplication or division
/// rounds correctly: that covers every number a person types into a tuning file.
double toDouble(const char* begin, const char* end) {
  static const double kPowers[] = {1e0,  1e1,  1e2,  1e3,  1e4,  1e5,  1e6,  1e7,  1e8,  1e9,  1e10, 1e11,
                                   1e12, 1e13, 1e14, 1e15, 1e16, 1e17, 1e18, 1e19, 1e20, 1e21, 1e22};
  const char* c = begin;
  const bool negative = *c == '-';
  if (negative) ++c;
  std::uint64_t mantissa = 0;
  int exponent = 0;
  bool exact = true;
  bool fraction = false;
  for (; c < end && (isDigit(*c) || *c == '.'); ++c) {
    if (*c == '.') {
      fraction = true;
      continue;
    }
    if (mantissa > (std::uint64_t{1} << 53) / 10 - 1) exact = false;
    else mantissa = mantissa * 10 + static_cast<std::uint64_t>(*c - '0');
    if (fraction) --exponent;
  }
  if (c < end) {  // e or E
    ++c;
    const bool down = *c == '-';
    if (*c == '-' || *c == '+') ++c;
    int e = 0;
    for (; c < end; ++c) e = e < 10000 ? e * 10 + (*c - '0') : e;
    exponent += down ? -e : e;
  }
  if (exact && exponent >= -22 && exponent <= 22) {
    const double m = static_cast<double>(mantissa);
    const double v = exponent < 0 ? m / kPowers[-exponent] : m * kPowers[exponent];
    return negative ? -v : v;
  }
  const std::string copy(begin, end);  // strtod wants a terminator
  return std::strtod(copy.c_str(), nullptr);
}
}  // namespace

class JsonParser {
 public:
  JsonParser(const char* text, std::size_t length) : at_(text), begin_(text), end_(text + length) {}

  bool document(Json& out) {
    if (end_ - at_ >= 3 && std::memcmp(at_, "\xEF\xBB\xBF", 3) == 0) at_ += 3;
    if (!value(out, 0)) return false;
    space();
    return at_ == end_ || fail("text after the end of the document");
  }

  std::string message() const {
    int line = 1;
    for (const char* c = begin_; c < at_; ++c) line += *c == '\n' ? 1 : 0;
    return "line " + std::to_string(line) + ": " + why_;
  }

 private:
  bool fail(const char* why) {
    if (!why_[0]) why_ = why;
    return false;
  }
  void space() {
    while (at_ < end_ && (*at_ == ' ' || *at_ == '\n' || *at_ == '\t' || *at_ == '\r')) ++at_;
  }
  bool take(char c) {
    space();
    if (at_ >= end_ || *at_ != c) return false;
    ++at_;
    return true;
  }
  bool word(const char* w) {
    const std::size_t n = std::strlen(w);
    if (static_cast<std::size_t>(end_ - at_) < n || std::memcmp(at_, w, n) != 0) return fail("not a JSON value");
    at_ += n;
    return true;
  }

  bool value(Json& out, int depth) {
    if (depth > kMaxDepth) return fail("nested too deeply");
    space();
    if (at_ >= end_) return fail("unexpected end");
    switch (*at_) {
      case '{': return object(out, depth);
      case '[': return array(out, depth);
      case '"': out.type_ = Json::Type::String; return string(out.text_);
      case 't': out.type_ = Json::Type::Bool; out.number_ = 1.0; return word("true");
      case 'f': out.type_ = Json::Type::Bool; out.number_ = 0.0; return word("false");
      case 'n': out.type_ = Json::Type::Null; return word("null");
      default: return number(out);
    }
  }

  bool object(Json& out, int depth) {
    ++at_;
    out.type_ = Json::Type::Object;
    if (take('}')) return true;
    do {
      space();
      if (at_ >= end_ || *at_ != '"') return fail("expected a key in quotes");
      out.keys_.emplace_back();
      if (!string(out.keys_.back())) return false;
      if (!take(':')) return fail("expected ':'");
      out.items_.emplace_back();
      if (!value(out.items_.back(), depth + 1)) return false;
    } while (take(','));
    return take('}') || fail("expected ',' or '}'");
  }

  bool array(Json& out, int depth) {
    ++at_;
    out.type_ = Json::Type::Array;
    if (take(']')) return true;
    do {
      out.items_.emplace_back();
      if (!value(out.items_.back(), depth + 1)) return false;
    } while (take(','));
    return take(']') || fail("expected ',' or ']'");
  }

  bool digits() {
    const char* from = at_;
    while (at_ < end_ && isDigit(*at_)) ++at_;
    return at_ > from;
  }
  bool number(Json& out) {
    const char* from = at_;
    if (at_ < end_ && *at_ == '-') ++at_;
    if (!digits()) return fail("not a JSON value");
    if (at_ < end_ && *at_ == '.') {
      ++at_;
      if (!digits()) return fail("digits missing after '.'");
    }
    if (at_ < end_ && (*at_ == 'e' || *at_ == 'E')) {
      ++at_;
      if (at_ < end_ && (*at_ == '+' || *at_ == '-')) ++at_;
      if (!digits()) return fail("digits missing in the exponent");
    }
    out.type_ = Json::Type::Number;
    out.number_ = toDouble(from, at_);
    return true;
  }

  bool hex4(unsigned& code) {
    if (end_ - at_ < 4) return fail("short \\u escape");
    code = 0;
    for (int k = 0; k < 4; ++k, ++at_) {
      const char c = *at_;
      unsigned d = 0;
      if (isDigit(c)) d = static_cast<unsigned>(c - '0');
      else if (c >= 'a' && c <= 'f') d = static_cast<unsigned>(c - 'a') + 10;
      else if (c >= 'A' && c <= 'F') d = static_cast<unsigned>(c - 'A') + 10;
      else return fail("bad \\u escape");
      code = code * 16 + d;
    }
    return true;
  }
  static void utf8(std::string& out, unsigned code) {
    const auto put = [&out](unsigned byte) { out.push_back(static_cast<char>(static_cast<unsigned char>(byte))); };
    if (code < 0x80) {
      put(code);
    } else if (code < 0x800) {
      put(0xC0 | (code >> 6));
      put(0x80 | (code & 0x3F));
    } else if (code < 0x10000) {
      put(0xE0 | (code >> 12));
      put(0x80 | ((code >> 6) & 0x3F));
      put(0x80 | (code & 0x3F));
    } else {
      put(0xF0 | (code >> 18));
      put(0x80 | ((code >> 12) & 0x3F));
      put(0x80 | ((code >> 6) & 0x3F));
      put(0x80 | (code & 0x3F));
    }
  }
  bool string(std::string& out) {
    ++at_;
    for (;;) {
      const char* from = at_;
      while (at_ < end_ && *at_ != '"' && *at_ != '\\' && static_cast<unsigned char>(*at_) >= 0x20) ++at_;
      out.append(from, at_);
      if (at_ >= end_) return fail("string without an end");
      if (*at_ == '"') {
        ++at_;
        return true;
      }
      if (*at_ != '\\') return fail("control character in a string");
      if (++at_ >= end_) return fail("string without an end");
      const char e = *at_++;
      switch (e) {
        case '"': case '\\': case '/': out.push_back(e); break;
        case 'b': out.push_back('\b'); break;
        case 'f': out.push_back('\f'); break;
        case 'n': out.push_back('\n'); break;
        case 'r': out.push_back('\r'); break;
        case 't': out.push_back('\t'); break;
        case 'u': {
          unsigned code = 0;
          if (!hex4(code)) return false;
          if (code >= 0xD800 && code < 0xDC00 && end_ - at_ >= 6 && at_[0] == '\\' && at_[1] == 'u') {
            at_ += 2;
            unsigned low = 0;
            if (!hex4(low)) return false;
            if (low < 0xDC00 || low > 0xDFFF) return fail("broken surrogate pair");
            code = 0x10000 + ((code - 0xD800) << 10) + (low - 0xDC00);
          }
          utf8(out, code);
          break;
        }
        default: return fail("unknown escape");
      }
    }
  }

  const char* at_;
  const char* begin_;
  const char* end_;
  const char* why_ = "";
};

bool Json::parse(const char* text, std::size_t length, Json& out, std::string* error) {
  out = Json();
  JsonParser parser(text, length);
  if (parser.document(out)) return true;
  out = Json();
  if (error) *error = parser.message();
  return false;
}

const std::string& Json::key(std::size_t n) const {
  static const std::string kNone;
  return n < keys_.size() ? keys_[n] : kNone;
}

const Json* Json::child(const char* name, std::size_t length) const {
  if (type_ == Type::Array) {
    if (length == 0) return nullptr;
    std::size_t n = 0;
    for (std::size_t k = 0; k < length; ++k) {
      if (!isDigit(name[k])) return nullptr;
      n = n * 10 + static_cast<std::size_t>(name[k] - '0');
      if (n >= items_.size()) return nullptr;
    }
    return &items_[n];
  }
  // From the back: of two equal keys the last one counts, as in JavaScript.
  for (std::size_t k = keys_.size(); k-- > 0;)
    if (keys_[k].size() == length && std::memcmp(keys_[k].data(), name, length) == 0) return &items_[k];
  return nullptr;
}
const Json* Json::get(const char* name) const { return child(name, std::strlen(name)); }
const Json* Json::get(std::size_t n) const { return n < items_.size() ? &items_[n] : nullptr; }

const Json* Json::at(const char* path) const {
  const Json* v = this;
  const char* c = path;
  while (v && *c) {
    if (*c == '.' || *c == '[' || *c == ']') {
      ++c;
      continue;
    }
    const std::size_t n = std::strcspn(c, ".[]");
    v = v->child(c, n);
    c += n;
  }
  return v;
}
double Json::num(const char* path, double fallback) const {
  const Json* v = at(path);
  return v ? v->asNumber(fallback) : fallback;
}
bool Json::flag(const char* path, bool fallback) const {
  const Json* v = at(path);
  return v ? v->asBool(fallback) : fallback;
}
const char* Json::str(const char* path, const char* fallback) const {
  const Json* v = at(path);
  return v ? v->asString(fallback) : fallback;
}
std::vector<double> Json::numbers(const char* path) const {
  std::vector<double> out;
  if (const Json* v = at(path)) {
    out.reserve(v->size());
    for (const Json& n : v->items()) out.push_back(n.asNumber());
  }
  return out;
}
std::size_t Json::numbers(const char* path, double* out, std::size_t count) const {
  const Json* v = at(path);
  std::size_t n = 0;
  for (; v && n < count && n < v->size(); ++n) out[n] = v->items()[n].asNumber();
  return n;
}

}  // namespace sb
