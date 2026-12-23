#pragma once

// Unreal's build tool defines this per module (dllexport / dllimport). Everywhere else it is nothing.
#ifndef SLOWBURNCORE_API
#define SLOWBURNCORE_API
#endif

// Functions are exported one by one rather than whole classes: MSVC warns (C4251) about standard containers inside an
// exported class, and Unreal turns that warning into an error.
