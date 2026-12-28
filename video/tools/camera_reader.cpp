// Test reader for the Relay Camera's shared frames: runs the camera's own SharedFrames.cpp (the
// code the media source uses) in this process, asks for 1280x720 and checks what the engine
// publishes. Build: see camera_reader.sh. Usage: camera_reader.exe [seconds]
#include "pch.h"
#include "SharedFrames.h"
#include <cstdio>
#include <cstdlib>
#include <vector>

void DebugWrite(LPCWSTR) {}

int main(int argc, char** argv)
{
    using namespace relaycam;
    const double secs = argc > 1 ? atof(argv[1]) : 6.0;
    const uint32_t w = 1280, h = 720;
    SharedFrames frames;
    if (FAILED(frames.Open())) { printf("could not open the mapping\n"); return 1; }
    // The same mapping again, to read the header the way the engine left it.
    HANDLE map = OpenFileMappingW(FILE_MAP_READ, FALSE, kLocalMappingName);
    const Header* hdr = map ? static_cast<const Header*>(MapViewOfFile(map, FILE_MAP_READ, 0, 0, 0)) : nullptr;
    if (hdr == nullptr) { printf("could not view the mapping\n"); return 1; }
    printf("ready: magic %08x version %u header %u slots %u slot size %u max %ux%u\n", hdr->magic, hdr->version,
           hdr->headerSize, hdr->slotCount, hdr->slotSize, hdr->maxWidth, hdr->maxHeight);
    fflush(stdout);
    std::vector<BYTE> pic(size_t(w) * h * 3 / 2);
    int real = 0, calls = 0, good = 0;
    BYTE center = 0, corner = 0, uv = 0, sideUv = 0;
    uint64_t lastFrame = 0;
    bool frameUp = true;
    const ULONGLONG until = GetTickCount64() + ULONGLONG(secs * 1000);
    while (GetTickCount64() < until)
    {
        frames.SetActive(w, h, kFps);
        calls++;
        if (getenv("READER_DEBUG") && hdr->frameCounter != 0)
        {
            const Slot& d = hdr->slots[hdr->latestSlot % kSlotCount];
            printf("debug: counter %llu slot %u seq %u %ux%u pitch %u fmt %08x tick %llu now %llu\n", (unsigned long long)hdr->frameCounter,
                   hdr->latestSlot, d.seq, d.width, d.height, d.pitch, d.format, (unsigned long long)d.writeTick, (unsigned long long)GetTickCount64());
            fflush(stdout);
        }
        if (frames.CopyFrame(pic.data(), w, DWORD(pic.size()), w, h))
        {
            real++;
            center = pic[size_t(h / 2) * w + w / 2];
            corner = pic[size_t(h / 2) * w + 10];
            uv = pic[size_t(w) * h + size_t(h / 4) * w + w / 2];
            sideUv = pic[size_t(w) * h + size_t(h / 4) * w + 10];
            if (center >= 198 && center <= 202 && corner >= 15 && corner <= 17 && uv >= 127 && uv <= 129 && sideUv >= 127 && sideUv <= 129) good++;
            uint32_t slot = hdr->latestSlot;
            uint64_t f = hdr->slots[slot < kSlotCount ? slot : 0].frame;
            if (f < lastFrame) frameUp = false;
            lastFrame = f;
        }
        Sleep(1000 / kFps);
    }
    uint32_t slot = hdr->latestSlot;
    const Slot& s = hdr->slots[slot < kSlotCount ? slot : 0];
    printf("calls %d, real frames %d, good %d; center luma %u, side luma %u, chroma %u, side chroma %u\n", calls, real, good, center, corner, uv, sideUv);
    printf("header: counter %llu, latest slot %u, writer pid %u\n", (unsigned long long)hdr->frameCounter, slot, hdr->writerPid);
    printf("slot: seq %u (even %d), %ux%u pitch %u format %08x frame %llu, frames rising %d\n", s.seq, (s.seq & 1) == 0,
           s.width, s.height, s.pitch, s.format, (unsigned long long)s.frame, frameUp);
    const bool nv12 = s.format == kFourccNV12 && (s.seq & 1) == 0;
    UnmapViewOfFile(hdr);
    CloseHandle(map);
    frames.Close();
    return real > 0 && good == real && frameUp && nv12 ? 0 : 1;
}
