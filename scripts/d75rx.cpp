// Optional local decoder adapter. Build separately against an approved
// mbelib-neo installation with D-STAR unpacking support, never auto-downloaded.
#include <mbelib-neo/mbelib.h>
#include <cstdint>
#include <type_traits>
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

template<class F>
static void unpack(F fn, uint8_t *bytes, char matrix[4][24]) {
    if constexpr (std::is_invocable_v<F, uint8_t*, char (*)[24]>)
        fn(bytes, matrix);
    else
        fn(matrix, bytes);
}

EXPORT int d75_decode(uint8_t *bytes, int16_t *pcm) {
    char matrix[4][24]{}, bits[49]{}, report[256]{};
    int errors = 0, corrected = 0;
    unpack(mbe_decodeDStarDVData, bytes, matrix);
    mbe_processAmbe3600x2400Frame(pcm, &errors, &corrected, report, matrix,
                                  bits, &cur, &prev, &enhanced, 3);
    return 0;
}
