// Just what SharedFrames.cpp needs, without the media source's other headers.
#pragma once
#include <windows.h>
#include <sddl.h>
#include <cstdint>
#include <initializer_list>
#include "RelayCamera.h"
void DebugWrite(LPCWSTR text);
#define DEBUG_MSG(msg, ...) {}
#define RETURN_LAST_ERROR_IF_NULL(p) do { if ((p) == nullptr) return HRESULT_FROM_WIN32(GetLastError()); } while (0)
