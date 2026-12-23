#pragma once

// Unreal's build tool defines this per module (dllexport / dllimport). Everywhere else it is nothing.
#ifndef SLOWBURNCORE_API
#define SLOWBURNCORE_API
#elif defined(_MSC_VER)
// The build tool's words for it are only given a meaning by the engine's own headers, which these files do not include.
#ifndef DLLEXPORT
#define DLLEXPORT __declspec(dllexport)
#endif
#ifndef DLLIMPORT
#define DLLIMPORT __declspec(dllimport)
#endif
#endif

// Functions are exported one by one rather than whole classes: MSVC warns (C4251) about standard containers inside an
// exported class, and Unreal turns that warning into an error.
