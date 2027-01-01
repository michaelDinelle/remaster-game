// The original processor's state and the helpers the translated code uses.

#pragma once
#include <limits>
#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
typedef uint8_t u8;
typedef uint16_t u16;
typedef uint32_t u32;
typedef uint64_t u64;
typedef int8_t s8;
typedef int16_t s16;
typedef int32_t s32;
typedef int64_t s64;
typedef u16 __attribute__((aligned(1), may_alias)) u16a;
typedef u32 __attribute__((aligned(1), may_alias)) u32a;
typedef u64 __attribute__((aligned(1), may_alias)) u64a;
typedef float __attribute__((aligned(1), may_alias)) f32a;
typedef double __attribute__((aligned(1), may_alias)) f64a;

// The game's 4 GB lie here, above the range reserved for the graphics card.
#ifdef __APPLE__
#include <TargetConditionals.h>
#endif
#if TARGET_OS_IPHONE && !TARGET_OS_SIMULATOR // an app gets less there: this much of the 4 GB, below the end of what it may use
#define MB 0x300000000ull
#define MEMORY 0x40000000ull
#else
#define MB 0x10000000000ull
#define MEMORY 0x100000000ull
#endif
#define M8(a) (*(u8 *)(MB + (u32)(a)))
#define M16(a) (*(u16a *)(MB + (u32)(a)))
#define M32(a) (*(u32a *)(MB + (u32)(a)))
#define M64(a) (*(u64a *)(MB + (u32)(a)))
#define F32(a) (*(f32a *)(MB + (u32)(a)))
#define F64(a) (*(f64a *)(MB + (u32)(a)))

#include "layout.h" // CODE_LO and CODE_HI, from the translator
typedef float v4 __attribute__((vector_size(16)));
typedef s32 i4 __attribute__((vector_size(16)));
static inline v4 least(v4 a, v4 b) { i4 m = a < b; return (v4)(((i4)a & m) | ((i4)b & ~m)); }
static inline v4 most(v4 a, v4 b) { i4 m = a > b; return (v4)(((i4)a & m) | ((i4)b & ~m)); }
union Vec { // a register of MMX (the first half) or SSE
    u8 b[16];
    s8 sb[16];
    u16 w[8];
    s16 sw[8];
    u32 d[4];
    s32 sd[4];
    u64 q[2];
    s64 sq[2];
    float f[4];
    double g[2];
    v4 v;
    i4 i;
};
enum { EAX, ECX, EDX, EBX, ESP, EBP, ESI, EDI };
struct Ctx {
    u32 r[8];
    double st[8];
    u32 top;
    u16 fsw, fcw; // fsw holds only C0..C3
    u32 fsbase;
    u32 flags; // only for functions that answer with one
    u32 mxcsr = 0x1f80;
    Vec x[8], m[8];
};
typedef void (*Fn)(Ctx *);
struct CodeEntry {
    u32 a;
    Fn f;
};
struct ImportEntry {
    u32 iat;
    const char *name;
};
struct LinkEntry {
    u32 iat, to;
};
struct ExportEntry {
    const char *file, *name; // or its number
    u32 a;
};
struct Module {
    const char *name;
    u32 base, entry, size;
};
extern const CodeEntry code_table[];
extern const ImportEntry import_table[];
extern const LinkEntry link_table[];
extern const ExportEntry export_table[];
extern const Module modules[];
extern const int import_count;
extern Fn import_fn[];
void call_addr(Ctx *c, u32 addr);
[[noreturn]] void bad_insn(Ctx *c, u32 addr);
void clobbered(Ctx *c, u32 ret, u32 ebx, u32 ebp, u32 esi, u32 edi);

// An exception on its way to the function whose frame lies at `node`; it goes on at `go`.
struct Unwind {
    u32 node, go, ebp, esp;
};
static inline void guard(Ctx *c, Fn f) {
    u32 sp = c->r[ESP], go = 0, top = c->top;
    for (;;) try {
            if (go)
                call_addr(c, go);
            else
                f(c);
            return;
        } catch (const Unwind &u) {
            if (u.node >= sp) throw;
            go = u.go;
            c->r[EBP] = u.ebp;
            c->r[ESP] = u.esp;
            c->top = top;
        }
}

u64 cpu_cycles();
static inline void cpu_id(u32 &a, u32 &b, u32 &c, u32 &d) { // a plain Pentium: no MMX, so that programs which ask keep to plain code. 0x800000 in d
                                                                 // would be MMX, 0x2000000 SSE, 0x4000000 SSE2, for those that refuse to start without
    u32 leaf = a;
    a = leaf == 0 ? 1 : leaf == 1 ? 0x520 : 0;
    b = leaf ? 0 : 0x756e6547;
    c = leaf ? 0 : 0x6c65746e;
    d = leaf == 0 ? 0x49656e69 : leaf == 1 ? 0x11 : 0;
}
static inline u32 parity(u32 r) { return !__builtin_parity(r & 0xff); }
static inline void fcmp(Ctx *c, double a, double b) {
    c->fsw = (a != a || b != b) ? 0x4500 : a < b ? 0x0100 : a == b ? 0x4000 : 0;
}
static inline double fround_cw(Ctx *c, double x) {
    switch ((c->fcw >> 10) & 3) {
    case 0: return __builtin_roundeven(x);
    case 1: return floor(x);
    case 2: return ceil(x);
    default: return trunc(x);
    }
}
static inline u32 fist32(Ctx *c, double x) {
    x = fround_cw(c, x);
    return (x >= -2147483648.0 && x <= 2147483647.0) ? (u32)(s32)x : 0x80000000u;
}
static inline u16 fist16(Ctx *c, double x) {
    x = fround_cw(c, x);
    return (x >= -32768.0 && x <= 32767.0) ? (u16)(s16)x : 0x8000u;
}
static inline u64 fist64(Ctx *c, double x) {
    x = fround_cw(c, x);
    return (x >= -9223372036854775808.0 && x < 9223372036854775808.0) ? (u64)(s64)x : 0x8000000000000000ull;
}
double load80(u32 a);
void store80(u32 a, double v);

static inline void rep_movs(u32 &di, u32 &si, u32 n, u32 sz, int df) {
    if (df) {
        for (; n; n--, di -= sz, si -= sz) memmove(&M8(di), &M8(si), sz);
        return;
    }
    u32 len = n * sz;
    if (di - si >= len)
        memmove(&M8(di), &M8(si), len);
    else
        for (u32 i = 0; i < len; i += sz) memmove(&M8(di + i), &M8(si + i), sz);
    di += len;
    si += len;
}
static inline void rep_stos(u32 &di, u32 v, u32 n, u32 sz, int df) {
    for (; n; n--, di += df ? -sz : sz) memcpy(&M8(di), &v, sz);
}
template <class T> static inline T clip(s32 v) { // to the nearest that fits
    const s32 lo = std::numeric_limits<T>::min(), hi = std::numeric_limits<T>::max();
    return (T)(v < lo ? lo : v > hi ? hi : v);
}
static inline u32 ftrunc32(double x) { return x > -2147483649.0 && x < 2147483648.0 ? (u32)(s32)x : 0x80000000u; }
static inline u64 ftrunc64(double x) { return x >= -9223372036854775808.0 && x < 9223372036854775808.0 ? (u64)(s64)x : 0x8000000000000000ull; }
static inline u32 fist32m(Ctx *c, double x) { // as SSE rounds
    int how = c->mxcsr >> 13 & 3;
    return ftrunc32(how == 0 ? __builtin_roundeven(x) : how == 1 ? floor(x) : how == 2 ? ceil(x) : trunc(x));
}
static inline void fxam(Ctx *c, double x) { // what kind of number is it?
    u16 kind = x != x ? 0x0100 : isinf(x) ? 0x0500 : x == 0 ? 0x4000 : 0x0400;
    c->fsw = kind | (signbit(x) ? 0x0200 : 0);
}
static inline double fprem(Ctx *c, double a, double b, bool nearest) { // what is left, and the last bits of how often it went in
    int q = 0;
    double r = nearest ? remquo(a, b, &q) : fmod(a, b);
    if (!nearest) q = (int)((fmod(fabs(a), 8 * fabs(b)) - fabs(r)) / fabs(b) + 0.5) & 7;
    q = abs(q);
    c->fsw = (q & 4 ? 0x0100 : 0) | (q & 2 ? 0x4000 : 0) | (q & 1 ? 0x0200 : 0);
    return r;
}
static inline void fstenv(Ctx *c, u32 a, u32 t) {
    memset(&M8(a), 0, 28);
    M32(a) = c->fcw | 0xffff0000u, M32(a + 4) = c->fsw | t << 11 | 0xffff0000u, M32(a + 8) = 0xffffffffu;
}
static inline void fldenv(Ctx *c, u32 a, u32 &t) { c->fcw = M16(a), c->fsw = M16(a + 4) & 0x4700, t = M16(a + 4) >> 11 & 7; }
static inline void fsave(Ctx *c, u32 a, u32 &t) {
    fstenv(c, a, t);
    for (u32 k = 0; k < 8; k++) store80(a + 28 + 10 * k, c->st[(t + k) & 7]);
    c->fcw = 0x37f, c->fsw = 0, t = 0;
}
static inline void frstor(Ctx *c, u32 a, u32 &t) {
    fldenv(c, a, t);
    for (u32 k = 0; k < 8; k++) c->st[(t + k) & 7] = load80(a + 28 + 10 * k);
}
