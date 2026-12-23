#pragma once
// A small JSON reader for the game's own content files. Works from a memory buffer, never throws, no file access.
//
//   sb::Json doc;
//   std::string why;
//   if (!sb::Json::parse(text, length, doc, &why)) { ...report why... }
//   double rate  = doc.num("dive.rollRate", 7.0);
//   double knee  = doc.num("dive.fwd.l.knee[2]");            // or "dive.fwd.l.knee.2"
//   if (const sb::Json* keys = doc.at("reload.dual"))
//     for (const sb::Json& k : keys->items()) use(k.num("t"), k.str("at"));
//
// A key that itself contains '.' or '[' cannot be written in a path: use get() for one level at a time.

#include <cstddef>
#include <string>
#include <utility>
#include <vector>

#include "sb/Api.h"

namespace sb {

class Json {
 public:
  enum class Type { Null, Bool, Number, String, Array, Object };

  Json() = default;

  /// Reads one document. On failure returns false, leaves `out` null and says what is wrong and on which line.
  SLOWBURNCORE_API static bool parse(const char* text, std::size_t length, Json& out, std::string* error = nullptr);

  Type type() const { return type_; }
  bool isNull() const { return type_ == Type::Null; }
  bool isNumber() const { return type_ == Type::Number; }
  bool isString() const { return type_ == Type::String; }
  bool isArray() const { return type_ == Type::Array; }
  bool isObject() const { return type_ == Type::Object; }

  /// This value itself, or the fallback when it is of another type.
  double asNumber(double fallback = 0.0) const { return type_ == Type::Number ? number_ : fallback; }
  bool asBool(bool fallback = false) const { return type_ == Type::Bool ? number_ != 0.0 : fallback; }
  const char* asString(const char* fallback = "") const { return type_ == Type::String ? text_.c_str() : fallback; }

  /// Members of an array, or the values of an object in file order (see key()).
  const std::vector<Json>& items() const { return items_; }
  std::size_t size() const { return items_.size(); }
  /// Name of the n-th member of an object; empty for anything else.
  SLOWBURNCORE_API const std::string& key(std::size_t n) const;

  /// Direct child by name or by position, or null.
  SLOWBURNCORE_API const Json* get(const char* name) const;
  SLOWBURNCORE_API const Json* get(std::size_t n) const;

  /// Descendant by path, or null when any step is missing. The empty path is this value.
  SLOWBURNCORE_API const Json* at(const char* path) const;
  SLOWBURNCORE_API double num(const char* path, double fallback = 0.0) const;
  SLOWBURNCORE_API bool flag(const char* path, bool fallback = false) const;
  SLOWBURNCORE_API const char* str(const char* path, const char* fallback = "") const;
  /// The array of numbers at `path`; empty if there is none. Members that are not numbers read as 0.
  SLOWBURNCORE_API std::vector<double> numbers(const char* path) const;
  /// Copies up to `count` numbers of the array at `path` and returns how many there were to copy.
  SLOWBURNCORE_API std::size_t numbers(const char* path, double* out, std::size_t count) const;

 private:
  friend class JsonParser;
  const Json* child(const char* name, std::size_t length) const;

  Type type_ = Type::Null;
  double number_ = 0.0;
  std::string text_;
  std::vector<std::string> keys_;
  std::vector<Json> items_;
};

}  // namespace sb
