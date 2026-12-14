// Optional receive-only adapter for the mbelib-neo 2.2 D-STAR API.
// Build only against an independently obtained, approved library.
#include <mbelib-neo/mbelib.h>
#include <cstdint>
#ifdef _WIN32
#define EXPORT extern "C" __declspec(dllexport)
#else
#define EXPORT extern "C" __attribute__((visibility("default")))
#endif

static thread_local mbe_parms cur, prev, enhanced;
EXPORT void d75_reset() {
    cur = {}; prev = {}; enhanced = {};
    mbe_initMbeParms(&cur, &prev, &enhanced);
}

EXPORT int d75_decode(const std::uint8_t *bytes, std::uint8_t *pcm) {
    if (!bytes || !pcm) return -1;
    char matrix[4][24]{}, bits[49]{};
    short samples[160]{};
    mbe_process_result result{};
    if (mbe_decodeDStarDVData(bytes, matrix) < 0) return -2;
    if (mbe_processAmbe3600x2400Frame(samples, &result, matrix, bits,
                                      &cur, &prev, &enhanced) < 0) return -3;
    // Stable little-endian PCM ABI on every supported host.
    for (int i = 0; i < 160; ++i) {
        auto sample = static_cast<std::uint16_t>(samples[i]);
        pcm[2*i] = static_cast<std::uint8_t>(sample & 255);
        pcm[2*i+1] = static_cast<std::uint8_t>(sample >> 8);
    }
    return 0;
}
