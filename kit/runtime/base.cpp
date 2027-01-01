// Puts the translated programs into the game's memory, connects them, and runs them. What they ask of Windows is registered with STD() and
// CDECL() (rt.h). Whatever is missing stops the program with its name: write that, and nothing that has not been asked for.
#include "rt.h"
#include <algorithm>
#include <condition_variable>
#include <execinfo.h>
#include <map>
#include <mutex>
#include <signal.h>
#include <stdarg.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <thread>
#include <time.h>
#include <unistd.h>

thread_local Ctx *cur;
bool trace;
std::string game_dir, project = ".";

static Fn *code_map;
#define THUNKS 0xFE000000u
static std::vector<Fn> thunks;
static std::map<Fn, u32> thunk_of;

void logf_(const char *fmt, ...) {
    va_list a;
    va_start(a, fmt);
    vfprintf(stderr, fmt, a);
    va_end(a);
}
void quit(int code) {
    fflush(nullptr);
    _exit(code);
}
static void backtrace_guest() {
    void *at[64];
    int n = backtrace(at, 64);
    char **line = backtrace_symbols(at, n);
    for (int i = 2; i < n; i++) {
        char name[64];
        const char *hex = strstr(line[i], "0x");
        if (hex && sscanf(hex, "%*s %63s", name) == 1) fprintf(stderr, "%s ", name);
    }
    fprintf(stderr, "\n");
    if (!cur) return;
    static const char *r[] = {"eax", "ecx", "edx", "ebx", "esp", "ebp", "esi", "edi"};
    for (int i = 0; i < 8; i++) fprintf(stderr, "%s=%08x ", r[i], cur->r[i]);
    fprintf(stderr, "\n");
}
void fatal(const char *fmt, ...) {
    va_list a;
    va_start(a, fmt);
    fprintf(stderr, "FATAL: ");
    vfprintf(stderr, fmt, a);
    fprintf(stderr, "\n");
    va_end(a);
    backtrace_guest();
    quit(3);
}
static void on_crash(int sig, siginfo_t *si, void *) {
    signal(sig, SIG_DFL);
    fprintf(stderr, "crash: signal %d, game address %#llx\n", sig, (unsigned long long)si->si_addr - MB);
    backtrace_guest();
    quit(4);
}
void bad_insn(Ctx *c, u32 addr) { fatal("untranslated or invalid instruction at %#x", addr); }
void clobbered(Ctx *c, u32 ret, u32 b, u32 p, u32 s, u32 d) {
    logf_("call before %x changed registers: ebx %x>%x ebp %x>%x esi %x>%x edi %x>%x\n", ret, b, c->r[3], p, c->r[5], s,
          c->r[6], d, c->r[7]);
}
void call_addr(Ctx *c, u32 a) {
    if (a - CODE_LO < CODE_HI - CODE_LO) {
        if (Fn f = code_map[a - CODE_LO]) return f(c);
    } else if (a >= THUNKS && (a - THUNKS) / 16 < thunks.size())
        return thunks[(a - THUNKS) / 16](c);
    if (a >= CODE_LO && a < CODE_HI) { // the translator had not seen that somebody goes there: it will, the next time
        std::string list = project + "/found.txt";
        if (FILE *f = fopen(list.c_str(), "a")) fprintf(f, "%#x\n", a), fclose(f);
        fatal("nobody had found the function at %#x (returning to %#x). It is in %s now: translate again", a, M32(c->r[ESP]), list.c_str());
    }
    fatal("call to unknown address %#x, returning to %#x", a, M32(c->r[ESP]));
}
u32 thunk_addr(Fn f) {
    auto it = thunk_of.find(f);
    if (it != thunk_of.end()) return it->second;
    thunks.push_back(f);
    return thunk_of[f] = THUNKS + (u32)(thunks.size() - 1) * 16;
}
u32 guest_call(u32 fn, std::initializer_list<u32> args, u32 self) {
    Ctx *c = cur;
    u32 save[8];
    memcpy(save, c->r, sizeof save);
    c->r[ESP] -= 4 * (u32)args.size();
    u32 p = c->r[ESP];
    for (u32 v : args) M32(p) = v, p += 4;
    c->r[ESP] -= 4;
    M32(c->r[ESP]) = 0xDEAD;
    if (self) c->r[ECX] = self;
    call_addr(c, fn);
    u32 r = c->r[EAX];
    memcpy(c->r, save, sizeof save);
    return r;
}

// --- what the programs ask of Windows ---
static std::map<std::string, Fn> &registry() {
    static std::map<std::string, Fn> m;
    return m;
}
void reg(const char *name, Fn f) { registry()[name] = f; }
Fn find_fn(const std::string &name) {
    auto f = registry().find(name);
    return f == registry().end() ? nullptr : f->second;
}
static std::map<std::string, u32> variables;
void variable(const char *name, u32 address) { variables[name] = address; }
static std::vector<std::string> given;
void library(const std::string &name) { given.push_back(name); }
u32 provided(const std::string &name) {
    auto i = std::find(given.begin(), given.end(), name);
    return i == given.end() ? 0 : 0x70000000 + (u32)(i - given.begin()) * 0x10000;
}
u32 com_object(std::initializer_list<u32> methods, u32 size) {
    u32 list = gmalloc((u32)methods.size() * 4), o = gmalloc(size), p = list;
    for (u32 m : methods) M32(p) = m, p += 4;
    return M32(o) = list, o;
}
enum { MOST = 2048 };
static Fn real_fn[MOST];
template <int I> static void traced(Ctx *c) {
    u32 sp = c->r[ESP];
    if (!real_fn[I]) fatal("not written yet: %s (from %#x)", import_table[I].name, M32(sp));
    logf_("%s(%x,%x,%x,%x) from %x\n", import_table[I].name, M32(sp + 4), M32(sp + 8), M32(sp + 12), M32(sp + 16), M32(sp));
    real_fn[I](c);
    logf_("  = %x\n", c->r[EAX]);
}
template <int... I> static void fill_traced(Fn *t, std::integer_sequence<int, I...>) { ((t[I] = traced<I>), ...); }

// --- memory: size classes, four per doubling; blocks are reused, never returned ---
static u32 heap_top = 0x20000000;
static u32 free_list[128];
static std::mutex heap_mx;
static int size_class(u32 &n) {
    n = (n + 15) & ~15u;
    if (n < 64) n = 64;
    int e = 31 - __builtin_clz(n);
    u32 q = 1u << (e - 2), k = (n - (1u << e) + q - 1) / q;
    n = (1u << e) + k * q;
    return e * 4 + k;
}
u32 gmalloc(u32 want) {
    std::lock_guard l(heap_mx);
    if (want > 0x40000000) return 0;
    u32 n = want;
    int k = size_class(n);
    u32 p = free_list[k];
    if (p)
        free_list[k] = M32(p);
    else {
        p = heap_top + 16;
        if (p + n > 0xF0000000u || p + n < p) fatal("out of memory for the game");
        heap_top += n + 16;
    }
    M32(p - 16) = want;
    M32(p - 12) = k;
    M32(p - 8) = 0xA110C8ED;
    memset(&M8(p), 0, n);
    return p;
}
void gfree(u32 p) {
    if (!p) return;
    std::lock_guard l(heap_mx);
    if (M32(p - 8) != 0xA110C8ED) return logf_("bad free %x\n", p);
    int k = M32(p - 12);
    M32(p - 8) = 0;
    M32(p) = free_list[k];
    free_list[k] = p;
}
u32 gsize(u32 p) { return M32(p - 16); }
u32 gstrdup(const char *s) {
    u32 p = gmalloc((u32)strlen(s) + 1);
    return strcpy(S(p), s), p;
}
u32 grealloc(u32 p, u32 n) {
    if (!p) return n ? gmalloc(n) : 0;
    if (!n) return gfree(p), 0;
    u32 room = n;
    if (size_class(room) == (int)M32(p - 12)) return M32(p - 16) = n, p;
    u32 q = gmalloc(n);
    memcpy(&M8(q), &M8(p), std::min(n, gsize(p)));
    gfree(p);
    return q;
}

// --- threads take turns ---
static std::mutex gm;
static std::condition_variable gcv;
static u64 next_ticket, serving;
void gil_lock() {
    std::unique_lock l(gm);
    u64 t = next_ticket++;
    gcv.wait(l, [&] { return serving == t; });
}
void gil_unlock() {
    {
        std::lock_guard l(gm);
        serving++;
    }
    gcv.notify_all();
}
static void setup_thread(Ctx &c) {
    u32 size = 0x400000, st = gmalloc(size), tib = gmalloc(4096);
    c = {};
    c.fcw = 0x27f;
    c.fsbase = tib;
    c.r[ESP] = st + size - 256;
    M32(tib) = 0xffffffff;
    M32(tib + 4) = st + size;
    M32(tib + 8) = st;
    M32(tib + 0x18) = tib;
    cur = &c;
    u32 own = M32(tib + 0x2c) = gmalloc(256), n = 0; // variables each thread has for itself, program after program
    for (const Module *m = modules; m->name; m++) {
        u32 pe = m->base + M32(m->base + 0x3c), d = M32(pe + 24 + 96 + 72);
        if (!d) continue;
        u32 from = M32(m->base + d), size = M32(m->base + d + 4) - from, p = gmalloc(size + M32(m->base + d + 16));
        memcpy(&M8(p), &M8(from), size);
        M32(M32(m->base + d + 8)) = n;
        M32(own + 4 * n++) = p;
    }
}
u32 run_guest_thread(u32 fn, u32 arg) { // on a new thread of ours; returns what it returned
    Ctx c;
    gil_lock();
    setup_thread(c);
    u32 r = guest_call(fn, {arg});
    gil_unlock();
    cur = nullptr;
    return r;
}
u64 now_ns() { return clock_gettime_nsec_np(CLOCK_UPTIME_RAW); }
u64 cpu_cycles() { return now_ns(); } // a processor of exactly 1000 MHz
u32 ticks() { return (u32)(now_ns() / 1000000); }
double load80(u32 a) {
    u64 m = M64(a);
    u16 se = M16(a + 8);
    int e = se & 0x7fff;
    double v = e == 0x7fff ? (m << 1 ? NAN : INFINITY) : !m ? 0 : ldexp((double)m, e - 16383 - 63);
    return se & 0x8000 ? -v : v;
}
void store80(u32 a, double v) {
    int e = 0;
    if (!isfinite(v)) return M64(a) = isnan(v) ? 3ull << 62 : 1ull << 63, M16(a + 8) = signbit(v) ? 0xffff : 0x7fff, (void)0;
    double m = frexp(fabs(v), &e);
    M64(a) = v ? (u64)ldexp(m, 64) : 0;
    M16(a + 8) = (v ? e - 1 + 16383 : 0) | (signbit(v) ? 0x8000 : 0);
}

// --- libraries ---
static void load_image(const Module &m) {
    std::string path = game_dir + "/" + m.name;
    FILE *f = fopen(path.c_str(), "rb");
    if (!f) fatal("cannot open %s", path.c_str());
    std::vector<u8> d;
    for (int c; (c = getc(f)) != EOF;) d.push_back((u8)c);
    fclose(f);
    auto r32 = [&](u32 o) {
        u32 v;
        memcpy(&v, &d[o], 4);
        return v;
    };
    u32 pe = r32(0x3c), sections = r32(pe + 6) & 0xffff, opt = r32(pe + 20) & 0xffff;
    memcpy(&M8(m.base), d.data(), 0x400);
    for (u32 i = 0; i < sections; i++) {
        u32 h = pe + 24 + opt + i * 40;
        u32 from = r32(h + 20), n = r32(h + 16);
        if (from < d.size()) memcpy(&M8(m.base + r32(h + 12)), &d[from], std::min<size_t>(n, d.size() - from));
    }
    u32 delta = m.base - r32(pe + 24 + 28);
    for (u32 b = m.base + r32(pe + 24 + 96 + 40), end = b + r32(pe + 24 + 96 + 44); delta && b + 8 <= end && M32(b + 4) >= 8; b += M32(b + 4))
        for (u32 e = b + 8; e < b + M32(b + 4); e += 2)
            if (M16(e) >> 12 == 3) M32(m.base + M32(b) + (M16(e) & 0xfff)) += delta;
}
u32 export_addr(const char *file, const char *name) {
    for (const ExportEntry *e = export_table; e->a; e++)
        if (!strcasecmp(e->file, file) && !strcmp(e->name, name)) return e->a;
    return 0;
}
// FOLDER: where the game's files are. Afterwards guest_call() runs whatever one wants, for instance modules[0].entry, which is how a program begins.
void start(const std::string &folder, void (*windows)()) {
    setvbuf(stderr, nullptr, _IOLBF, 0);
    game_dir = folder;
    trace = getenv("TRACE");
    void *at = mmap((void *)MB, MEMORY, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANON | MAP_NORESERVE, -1, 0);
    if (at != (void *)MB || mprotect(at, 0x10000, PROT_NONE)) fatal("no memory for the game");
    static char room[1 << 18];
    stack_t alt = {room, sizeof room, 0};
    sigaltstack(&alt, 0);
    struct sigaction sa = {};
    sa.sa_sigaction = on_crash;
    sa.sa_flags = SA_SIGINFO | SA_ONSTACK;
    for (int s : {SIGSEGV, SIGBUS, SIGILL, SIGTRAP, SIGFPE, SIGABRT}) sigaction(s, &sa, 0);
    for (const Module *m = modules; m->name; m++) load_image(*m);
    code_map = (Fn *)calloc(CODE_HI - CODE_LO, sizeof(Fn));
    for (const CodeEntry *e = code_table; e->a; e++) code_map[e->a - CODE_LO] = e->f;
    for (const LinkEntry *l = link_table; l->iat; l++) M32(l->iat) = l->to;
    if (windows) windows();
    static Fn tr[MOST];
    fill_traced(tr, std::make_integer_sequence<int, MOST>());
    if (import_count > MOST) fatal("%d imports", import_count);
    for (int i = 0; i < import_count; i++) {
        Fn f = find_fn(import_table[i].name);
        real_fn[i] = f ? f : find_fn(strchr(import_table[i].name, '!') + 1);
        import_fn[i] = trace || !real_fn[i] ? tr[i] : real_fn[i];
        M32(import_table[i].iat) = thunk_addr(import_fn[i]);
    }
    std::string missing;
    for (int i = 0; i < import_count; i++)
        if (auto v = variables.find(strchr(import_table[i].name, '!') + 1); v != variables.end())
            M32(import_table[i].iat) = v->second;
        else if (!real_fn[i]) missing += std::string("\n  ") + import_table[i].name;
    if (!missing.empty()) logf_("nobody has written these yet, and it stops if it needs one:%s\n", missing.c_str());
    static Ctx c;
    gil_lock();
    setup_thread(c);
    for (const Module *m = modules; m->name; m++) // libraries first, as Windows does
        if (m != modules && m->entry) guest_call(m->entry, {m->base, 1, 1});
}
