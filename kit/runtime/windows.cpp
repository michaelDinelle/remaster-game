// What nearly every Windows program of the nineties asks for first: files, memory, threads, the C library. windows_basics() registers it; a game's own
// layer then adds its graphics, sound and input, and replaces what it wants otherwise. The game sees its folder as C:\GAME and cannot leave it.
// Give it a copy of the game's files: it writes there, as it always did.
#include "rt.h"
#include <algorithm>
#include <dirent.h>
#include <fcntl.h>
#include <fnmatch.h>
#include <map>
#include <pthread.h>
#include <sys/stat.h>
#include <sys/time.h>
#include <unistd.h>

#define ROOT "C:\\GAME"
static std::string cwd = ROOT;
static u32 last_error;
static std::string command = "game.exe"; // what GetCommandLineA() answers, with its arguments
void command_line(const std::string &s) { command = s; }

// --- paths ---
static std::string real_path(const std::string &p) { // as it is spelled on the disk: the game does not care about capitals, an iPad does
    if (!access(p.c_str(), F_OK)) return p;
    size_t k = p.rfind('/');
    if (k == std::string::npos || p.size() <= game_dir.size()) return p;
    std::string folder = real_path(p.substr(0, k)), name = p.substr(k + 1);
    if (DIR *d = opendir(folder.c_str())) {
        while (dirent *e = readdir(d))
            if (!strcasecmp(e->d_name, name.c_str())) {
                name = e->d_name;
                break;
            }
        closedir(d);
    }
    return folder + "/" + name;
}
std::string host_path(const char *given) {
    std::string s = given;
    std::replace(s.begin(), s.end(), '/', '\\');
    if (s.size() < 2 || s[1] != ':') s = (s[0] == '\\' ? "C:" : cwd + "\\") + s;
    s = s.substr(strncasecmp(s.c_str(), ROOT, sizeof ROOT - 1) ? 2 : sizeof ROOT - 1);
    std::string o = game_dir;
    for (size_t p = 0, e; p < s.size(); p = e + 1) {
        e = std::min(s.find('\\', p), s.size());
        std::string part = s.substr(p, e - p);
        while (part.size() > 1 && part.back() == ' ') part.pop_back();
        if (part == ".." && o.size() > game_dir.size()) o.resize(o.rfind('/'));
        if (part.empty() || part == "." || part == "..") continue;
        o += "/" + part;
    }
    return real_path(o);
}
static std::string trim(std::string s) {
    while (!s.empty() && isspace((u8)s.back())) s.pop_back();
    size_t i = 0;
    while (i < s.size() && isspace((u8)s[i])) i++;
    return s.substr(i);
}
using Files = std::vector<std::pair<std::string, struct stat>>;
static Files glob_dir(const char *pattern) { // in the order of a Windows disk
    std::string p = host_path(pattern);
    size_t k = p.rfind('/');
    std::string d = p.substr(0, k), g = p.substr(k + 1);
    if (g == "*.*") g = "*";
    Files v;
    if (DIR *dir = opendir(d.c_str())) {
        while (dirent *e = readdir(dir)) {
            struct stat st;
            if (strcmp(e->d_name, ".DS_Store") && !fnmatch(g.c_str(), e->d_name, FNM_CASEFOLD) && !stat((d + "/" + e->d_name).c_str(), &st)) v.push_back({e->d_name, st});
        }
        closedir(dir);
    }
    std::sort(v.begin(), v.end(), [](auto &a, auto &b) { return strcasecmp(a.first.c_str(), b.first.c_str()) < 0; });
    return v;
}
static u64 file_time(time_t t) { return ((u64)t + 11644473600ull) * 10000000ull; }

// --- what a handle stands for ---
struct Handle {
    enum K { File, Mapping, Event, Mutex, Semaphore, Thread, Find } k;
    int fd = -1;
    bool sig = false, manual = false;
    s32 count = 0; // of a thread: how often it is suspended; of a mutex: how often its owner has it
    u32 owner = 0, fn = 0, arg = 0, code = 259;
    Files v;
    size_t i = 0;
};
static std::vector<Handle *> hs{nullptr};
static u32 add(Handle *h) {
    hs.push_back(h);
    return (u32)(hs.size() - 1) * 4 + 0x1000;
}
static Handle *get(u32 h) { return h >= 0x1000 && (h - 0x1000) / 4 < hs.size() ? hs[(h - 0x1000) / 4] : nullptr; }
struct View {
    u32 p;
    int fd;
    u32 n, off;
    bool write;
};
static std::vector<View> views;
static void nap(u32 us) {
    Unlocked u;
    usleep(us);
}
static bool ready(Handle *h) { return !h || (h->k == Handle::Mutex ? !h->count || h->owner == cur->fsbase : h->k == Handle::Semaphore ? h->count > 0 : h->sig); }
static void take(Handle *h) {
    if (!h) return;
    if (h->k == Handle::Mutex) h->count++, h->owner = cur->fsbase;
    if (h->k == Handle::Semaphore) h->count--;
    if (h->k == Handle::Event && !h->manual) h->sig = false;
}
static u32 wait_for(std::vector<Handle *> w, bool all, u32 ms) {
    for (u32 from = ticks();; nap(300)) { // ponytail: looks again and again; a condition variable if it ever matters how soon a thread wakes
        size_t n = std::count_if(w.begin(), w.end(), ready);
        if (all ? n == w.size() : n > 0)
            for (size_t i = 0; i < w.size(); i++)
                if (all || ready(w[i])) {
                    take(w[i]);
                    if (!all) return (u32)i;
                }
        if (all && n == w.size()) return 0;
        if (ms != ~0u && ticks() - from >= ms) return Unlocked(), 258; // who only asks and asks lets the others get on with it, or nobody ever answers
    }
}
static void fill_find(Handle *h, u32 d) {
    auto &[n, st] = h->v[h->i++];
    memset(S(d), 0, 320);
    M32(d) = S_ISDIR(st.st_mode) ? 0x10 : 0x20;
    for (int k = 4; k <= 20; k += 8) M64(d + k) = file_time(st.st_mtime);
    M32(d + 32) = (u32)st.st_size;
    strncpy(S(d + 44), n.c_str(), 259);
}
static void put_time(u32 p, bool local) { // SYSTEMTIME
    timeval t;
    gettimeofday(&t, 0);
    tm b = local ? *localtime(&t.tv_sec) : *gmtime(&t.tv_sec);
    int v[8] = {b.tm_year + 1900, b.tm_mon + 1, b.tm_wday, b.tm_mday, b.tm_hour, b.tm_min, b.tm_sec, (int)t.tv_usec / 1000};
    for (int i = 0; i < 8; i++) M16(p + 2 * i) = v[i];
}
static std::string profile(u32 section, u32 key, u32 otherwise, u32 file) { // one line of an .ini
    std::string r = otherwise ? S(otherwise) : "", want = "[" + std::string(S(section)) + "]";
    bool in = false;
    char l[2048];
    if (FILE *f = fopen(host_path(S(file)).c_str(), "r")) {
        while (fgets(l, sizeof l, f)) {
            std::string s = trim(l);
            size_t e = s.find('=');
            if (s[0] == '[')
                in = !strcasecmp(s.c_str(), want.c_str());
            else if (in && e != s.npos && !strcasecmp(trim(s.substr(0, e)).c_str(), S(key))) {
                r = trim(s.substr(e + 1));
                break;
            }
        }
        fclose(f);
    }
    return r;
}

// --- text with arguments ---
static std::string letters(u32 p, bool wide) {
    std::string s;
    if (!p) return "(null)";
    if (!wide) return S(p);
    for (; M16(p); p += 2) s += M16(p) < 256 ? (char)M16(p) : '?';
    return s;
}
static void put_wide(u32 to, const std::string &s) {
    for (size_t i = 0; i <= s.size(); i++) M16(to + 2 * (u32)i) = (u8)s.c_str()[i];
}
static u32 wide(const std::string &s) {
    u32 p = gmalloc((u32)s.size() * 2 + 2);
    return put_wide(p, s), p;
}
std::string gformat(const char *f, u32 ap) {
    std::string out;
    char buf[512];
    for (; *f; f++) {
        if (*f != '%') {
            out += *f;
            continue;
        }
        std::string spec = "%";
        for (f++; *f && strchr("-+ #0123456789.*", *f); f++)
            if (*f == '*')
                spec += std::to_string((s32)M32(ap)), ap += 4;
            else
                spec += *f;
        bool big = false, small = false, wide = false;
        for (; *f && strchr("lhLIw", *f); f++) {
            small |= *f == 'h', wide |= *f == 'l' || *f == 'w';
            if (!strncmp(f, "I64", 3) || !strncmp(f, "ll", 2)) big = true, f += *f == 'I' ? 2 : 1;
        }
        char t = *f;
        if (!t) break;
        if (t == '%')
            out += '%';
        else if (strchr("diuxXo", t)) {
            bool sign = t == 'd' || t == 'i';
            s64 v = big ? (s64)M64(ap) : small ? (sign ? (s64)(s16)M16(ap) : M16(ap)) : sign ? (s64)(s32)M32(ap) : M32(ap);
            ap += big ? 8 : 4;
            snprintf(buf, sizeof buf, (spec + "ll" + t).c_str(), v), out += buf;
        } else if (strchr("eEfgG", t))
            snprintf(buf, sizeof buf, (spec + t).c_str(), F64(ap)), out += buf, ap += 8;
        else if (t == 'p')
            snprintf(buf, sizeof buf, "%08X", M32(ap)), out += buf, ap += 4;
        else if (t == 'c' || t == 'C')
            snprintf(buf, sizeof buf, (spec + "c").c_str(), (int)M32(ap)), out += buf, ap += 4;
        else if (t == 's' || t == 'S') {
            std::string s;
            size_t dot = spec.find('.'), most = dot == spec.npos ? std::string::npos : strtoul(&spec[dot + 1], 0, 10);
            if (M32(ap) && !wide && t == 's' && most != std::string::npos)
                s.assign(S(M32(ap)), strnlen(S(M32(ap)), most)); // it need not end
            else
                s = letters(M32(ap), wide || t == 'S');
            ap += 4;
            std::vector<char> b(s.size() + 1024);
            snprintf(b.data(), b.size(), (spec + "s").c_str(), s.c_str());
            out += b.data();
        } else
            out += t;
    }
    return out;
}
static u32 rest(int fixed) { return cur->r[ESP] + 4 + 4 * fixed; } // the arguments behind the named ones
static int gscanf(const char *s, const char *f, u32 ap) {
    int n = 0;
    for (const char *s0 = s; *f;) {
        if (isspace((u8)*f)) {
            while (isspace((u8)*f)) f++;
            while (isspace((u8)*s)) s++;
            continue;
        }
        if (*f != '%' || f[1] == '%') {
            f += *f == '%';
            if (*s++ != *f++) return n;
            continue;
        }
        std::string spec = "%";
        bool skip = *++f == '*', small = false, large = false;
        f += skip;
        while (isdigit((u8)*f)) spec += *f++;
        for (; *f == 'l' || *f == 'h' || *f == 'L'; f++) small |= *f == 'h', large |= *f != 'h';
        char t = *f++;
        if (t == 'n') {
            M32(M32(ap)) = (u32)(s - s0), ap += 4;
            continue;
        }
        if (t == '[') {
            const char *from = f - 1;
            f += *f == '^';
            f += *f == ']';
            while (*f && *f != ']') f++;
            f += *f == ']';
            spec += std::string(from, f);
        }
        int used = 0, r;
        std::vector<char> text(strlen(s) + 256);
        s32 whole = 0;
        double real = 0;
        if (strchr("eEfgG", t))
            r = sscanf(s, (spec + "lf%n").c_str(), &real, &used);
        else if (strchr("s[c", t))
            r = sscanf(s, (spec + (t == '[' ? "" : std::string(1, t)) + "%n").c_str(), text.data(), &used);
        else
            r = sscanf(s, (spec + t + "%n").c_str(), &whole, &used);
        if (r < 1) return n ? n : *s ? 0 : -1;
        s += used;
        if (skip) continue;
        u32 d = M32(ap);
        ap += 4, n++;
        if (strchr("eEfgG", t))
            large ? (void)(F64(d) = real) : (void)(F32(d) = (float)real);
        else if (t == 'c')
            memcpy(S(d), text.data(), used);
        else if (strchr("s[", t))
            strcpy(S(d), text.data());
        else
            small ? (void)(M16(d) = whole) : (void)(M32(d) = whole);
    }
    return n;
}

// --- the C library's files: 32 bytes each in the game's memory, as it has them ---
struct GFile {
    FILE *f;
    bool text;
};
static std::vector<GFile> files;
static u32 iob;
static GFile *gf(u32 h) {
    u32 i = (h - iob) / 32;
    return h >= iob && i < files.size() && files[i].f ? &files[i] : nullptr;
}
static u32 open_file(const char *name, const char *how) {
    std::string p = host_path(name), mode;
    bool text = true;
    for (const char *q = how; *q; q++)
        if (*q == 'b')
            text = false;
        else if (*q != 't')
            mode += *q;
    struct stat st;
    FILE *f = !stat(p.c_str(), &st) && S_ISDIR(st.st_mode) ? nullptr : fopen(p.c_str(), mode.c_str());
    if (trace) logf_("fopen %s %s: %s\n", p.c_str(), how, f ? "yes" : "no");
    if (!f) return 0;
    size_t i = 3;
    while (i < files.size() && files[i].f) i++;
    if (i == 512) return fclose(f), 0;
    if (i == files.size()) files.push_back({});
    files[i] = {f, text};
    return iob + (u32)i * 32;
}
static void put_text(GFile *g, const char *s, size_t n) { // a text file has two characters at the end of a line
    for (size_t i = 0; i < n; i++) {
        if (g->text && s[i] == '\n') putc('\r', g->f);
        putc(s[i], g->f);
    }
}
static int get_letter(GFile *g) {
    int c = getc(g->f);
    if (g->text && c == '\r') {
        int d = getc(g->f);
        if (d == '\n') return d;
        ungetc(d, g->f);
    }
    return g->text && c == 26 ? EOF : c;
}

static u32 off(u32 base, const char *found, const char *s) { return found ? base + (u32)(found - s) : 0; }
static u32 module_named(const char *name) { // the base of a translated one; a made-up number for those the layer provides; else 0
    std::string n = name;
    n = n.substr(n.find_last_of("\\/") + 1);
    if (n.find('.') == n.npos) n += ".dll";
    for (const Module *m = modules; m->name; m++)
        if (const char *k = strrchr(m->name, '/'); !strcasecmp(k ? k + 1 : m->name, n.c_str())) return m->base;
    for (char &c : n) c = (char)toupper((u8)c);
    return provided(n);
}
static std::vector<u32> at_exit;
static void leave(u32 code) {
    while (!at_exit.empty()) {
        u32 f = at_exit.back();
        at_exit.pop_back();
        guest_call(f, {});
    }
    quit((int)code);
}

static u32 kind(u32 ch) { // as Windows and its C library count it
    return (isupper(ch) ? 1 : 0) | (islower(ch) ? 2 : 0) | (isdigit(ch) ? 4 : 0) | (isspace(ch) ? 8 : 0) | (ispunct(ch) ? 16 : 0) | (iscntrl(ch) ? 32 : 0) | (ch == ' ' || ch == '\t' ? 64 : 0) | (isxdigit(ch) ? 128 : 0) | (isalpha(ch) ? 256 : 0);
}
static void kernel() {
    // memory
    STD("GetProcessHeap", ()->u32 { return 1; });
    STD("HeapCreate", (u32, u32, u32)->u32 { return 1; });
    STD("HeapDestroy", (u32)->u32 { return 1; });
    STD("HeapAlloc", (u32, u32, u32 n)->u32 { return gmalloc(n); });
    STD("HeapReAlloc", (u32, u32, u32 p, u32 n)->u32 { return grealloc(p, std::max(n, 1u)); });
    STD("HeapSize", (u32, u32, u32 p)->u32 { return gsize(p); });
    STD("HeapValidate", (u32, u32, u32)->u32 { return 1; });
    STD("HeapFree", (u32, u32, u32 p)->u32 { return gfree(p), 1; });
    for (const char *n : {"GlobalAlloc", "LocalAlloc"}) STD(n, (u32, u32 n)->u32 { return gmalloc(n); });
    for (const char *n : {"GlobalFree", "LocalFree"}) STD(n, (u32 p)->u32 { return gfree(p), 0; });
    for (const char *n : {"GlobalLock", "GlobalHandle", "LocalLock"}) STD(n, (u32 p)->u32 { return p; });
    for (const char *n : {"GlobalUnlock", "LocalUnlock"}) STD(n, (u32)->u32 { return 1; });
    for (const char *n : {"GlobalSize", "LocalSize"}) STD(n, (u32 p)->u32 { return gsize(p); });
    for (const char *n : {"GlobalReAlloc", "LocalReAlloc"}) STD(n, (u32 p, u32 n, u32)->u32 { return grealloc(p, n); });
    STD("VirtualAlloc", (u32 at, u32 n, u32, u32)->u32 { return at ? at : (gmalloc(n + 0xffff) + 0xffff) & ~0xffffu; }); // ponytail: never given back
    STD("VirtualFree", (u32, u32, u32)->u32 { return 1; });
    STD("VirtualProtect", (u32, u32, u32, u32 was)->u32 { return was ? M32(was) = 0x40 : 0, 1; });
    STD("VirtualQuery", (u32 p, u32 to, u32)->u32 {
        u32 v[] = {p & ~0xfffu, p & ~0xffffu, 4, 0x1000, 0x1000, 4, 0x20000};
        return memcpy(S(to), v, 28), 28;
    });
    for (const char *n : {"IsBadReadPtr", "IsBadWritePtr", "IsBadStringPtrA"}) STD(n, (u32 p, u32)->u32 { return p < 0x10000; });
    STD("IsBadCodePtr", (u32 p)->u32 { return p < 0x10000; });
    STD("GlobalMemoryStatus", (u32 p) { // 512 MB: with more, some of them count below zero
        M32(p) = 32, M32(p + 4) = 20;
        for (int i = 8; i < 32; i += 4) M32(p + i) = 512u << 20;
    });
    // the system
    STD("GetLastError", ()->u32 { return last_error; });
    STD("SetLastError", (u32 e) { last_error = e; });
    STD("GetTickCount", ()->u32 { return ticks(); });
    STD("timeGetTime", ()->u32 { return ticks(); });
    for (const char *n : {"timeBeginPeriod", "timeEndPeriod"}) STD(n, (u32)->u32 { return 0; });
    STD("QueryPerformanceFrequency", (u32 p)->u32 { return M64(p) = 1000000, 1; });
    STD("QueryPerformanceCounter", (u32 p)->u32 { return M64(p) = now_ns() / 1000, 1; });
    STD("Sleep", (u32 ms) { nap(ms ? ms * 1000 : 1); });
    STD("GetVersion", ()->u32 { return 0x0A280105; }); // Windows XP
    STD("GetVersionExA", (u32 p)->u32 { return M32(p + 4) = 5, M32(p + 8) = 1, M32(p + 12) = 2600, M32(p + 16) = 2, M8(p + 20) = 0, 1; });
    STD("GetSystemInfo", (u32 p) {
        u32 v[] = {0, 0x1000, 0x10000, 0x7ffeffff, 1, 1, 586, 0x10000, 5};
        memcpy(S(p), v, 36);
    });
    STD("GetCommandLineA", ()->u32 {
        static u32 s = gstrdup(command.c_str());
        return s;
    });
    STD("GetCommandLineW", ()->u32 {
        static u32 s = wide(command);
        return s;
    });
    for (const char *n : {"GetStartupInfoA", "GetStartupInfoW"}) STD(n, (u32 p) { memset(S(p), 0, 68), M32(p) = 68; });
    STD("GetModuleHandleA", (u32 n)->u32 { return n ? module_named(S(n)) : modules[0].base; });
    STD("GetModuleHandleW", (u32 n)->u32 { return n ? module_named(letters(n, true).c_str()) : modules[0].base; });
    static auto load = [](const std::string &n) {
        u32 m = module_named(n.c_str());
        if (!m) logf_("there is no %s\n", n.c_str()), last_error = 126;
        return m;
    };
    STD("LoadLibraryA", (u32 n)->u32 { return load(S(n)); });
    STD("LoadLibraryW", (u32 n)->u32 { return load(letters(n, true)); });
    STD("FreeLibrary", (u32)->u32 { return 1; });
    STD("GetProcAddress", (u32 m, u32 n)->u32 {
        for (const Module *x = modules; x->name; x++)
            if (x->base == m)
                if (const char *k = strrchr(x->name, '/')) return export_addr(k ? k + 1 : x->name, n < 65536 ? std::to_string(n).c_str() : S(n));
                else return export_addr(x->name, n < 65536 ? std::to_string(n).c_str() : S(n));
        Fn f = find_fn(n < 65536 ? std::to_string(n) : S(n));
        if (!f) logf_("GetProcAddress: there is no %s\n", n < 65536 ? std::to_string(n).c_str() : S(n));
        return f ? thunk_addr(f) : 0;
    });
    static auto file_of = [](u32 m) {
        std::string s = ROOT "\\game.exe";
        for (const Module *x = modules; x->name; x++)
            if (x->base == (m ? m : modules[0].base)) s = ROOT "\\" + std::string(x->name);
        return std::replace(s.begin(), s.end(), '/', '\\'), s;
    };
    STD("GetModuleFileNameA", (u32 m, u32 to, u32 n)->u32 {
        std::string s = file_of(m);
        return s.size() < n ? strcpy(S(to), s.c_str()), (u32)s.size() : 0;
    });
    STD("GetModuleFileNameW", (u32 m, u32 to, u32 n)->u32 {
        std::string s = file_of(m);
        return s.size() < n ? put_wide(to, s), (u32)s.size() : 0;
    });
    STD("ExitProcess", (u32 c) { leave(c); });
    STD("TerminateProcess", (u32, u32 c)->u32 { leave(c); return 0; });
    STD("DebugBreak", () { fatal("DebugBreak"); });
    STD("OutputDebugStringA", (u32 s) { logf_("[debug] %s\n", trim(S(s)).c_str()); });
    STD("IsDebuggerPresent", ()->u32 { return 0; });
    STD("SetErrorMode", (u32)->u32 { return 0; });
    STD("SetUnhandledExceptionFilter", (u32)->u32 { return 0; });
    STD("UnhandledExceptionFilter", (u32)->u32 { fatal("an exception nobody handled"); });
    STD("IsProcessorFeaturePresent", (u32)->u32 { return 0; });
    STD("GetCurrentProcess", ()->u32 { return ~0u; });
    STD("GetCurrentProcessId", ()->u32 { return 77; });
    STD("GetCurrentThread", ()->u32 { return ~1u; });
    STD("GetCurrentThreadId", ()->u32 { return cur->fsbase; });
    for (const char *n : {"SetPriorityClass", "SetThreadPriority", "SetProcessAffinityMask", "SetThreadAffinityMask"}) STD(n, (u32, u32)->u32 { return 1; });
    STD("GetThreadPriority", (u32)->u32 { return 0; });
    STD("GetPriorityClass", (u32)->u32 { return 0x20; });
    STD("MulDiv", (s32 a, s32 b, s32 d)->u32 { return d ? (u32)(s32)(((s64)a * b + ((a ^ b ^ d) < 0 ? -1 : 1) * (s64)(abs(d) / 2)) / d) : ~0u; });
    STD("InterlockedIncrement", (u32 p)->u32 { return ++M32(p); });
    STD("InterlockedDecrement", (u32 p)->u32 { return --M32(p); });
    STD("InterlockedExchange", (u32 p, u32 v)->u32 { return std::swap(M32(p), v), v; });
    STD("InterlockedExchangeAdd", (u32 p, u32 v)->u32 { return (M32(p) += v) - v; });
    STD("InterlockedCompareExchange", (u32 p, u32 v, u32 if_)->u32 {
        u32 was = M32(p);
        if (was == if_) M32(p) = v;
        return was;
    });
    // what a C library inside the program asks for
    for (const char *n : {"EncodePointer", "DecodePointer"}) STD(n, (u32 p)->u32 { return p; });
    STD("HeapSetInformation", (u32, u32, u32, u32)->u32 { return 1; });
    STD("GetStdHandle", (u32 n)->u32 { return n; });
    STD("GetConsoleCP", ()->u32 { return 437; });
    STD("GetConsoleMode", (u32, u32)->u32 { return 0; });
    STD("SetConsoleCtrlHandler", (u32, u32)->u32 { return 1; });
    STD("SetStdHandle", (u32, u32)->u32 { return 1; });
    STD("GetFileType", (u32 h)->u32 { return get(h) ? 1 : 2; });
    STD("SetHandleCount", (u32 n)->u32 { return n; });
    for (const char *n : {"GetEnvironmentStrings", "GetEnvironmentStringsA", "GetEnvironmentStringsW"}) STD(n, ()->u32 { return gmalloc(4); });
    for (const char *n : {"FreeEnvironmentStringsA", "FreeEnvironmentStringsW"}) STD(n, (u32)->u32 { return 1; });
    STD("GetEnvironmentVariableA", (u32, u32, u32)->u32 { return 0; });
    STD("GetACP", ()->u32 { return 1252; });
    STD("GetOEMCP", ()->u32 { return 437; });
    STD("GetCPInfo", (u32, u32 p)->u32 { return memset(S(p), 0, 18), M32(p) = 1, M8(p + 4) = '?', 1; });
    STD("IsValidCodePage", (u32)->u32 { return 1; });
    STD("IsValidLocale", (u32, u32)->u32 { return 1; });
    STD("GetUserDefaultLCID", ()->u32 { return 0x409; });
    STD("GetSystemDefaultLangID", ()->u32 { return 0x409; });
    STD("GetUserDefaultLangID", ()->u32 { return 0x409; });
    STD("GetLocaleInfoA", (u32, u32, u32, u32)->u32 { return 0; });
    STD("MultiByteToWideChar", (u32, u32, u32 s, s32 n, u32 d, s32 room)->u32 { // ponytail: Latin letters only
        if (n < 0) n = (s32)strlen(S(s)) + 1;
        for (s32 i = 0; i < n && i < room; i++) M16(d + 2 * i) = M8(s + i);
        return room && room < n ? 0 : n;
    });
    STD("WideCharToMultiByte", (u32, u32, u32 s, s32 n, u32 d, s32 room, u32, u32)->u32 {
        if (n < 0)
            for (n = 0; M16(s + 2 * n++);) {}
        for (s32 i = 0; i < n && i < room; i++) M8(d + i) = M16(s + 2 * i) < 256 ? M16(s + 2 * i) : '?';
        return room && room < n ? 0 : n;
    });
    STD("GetStringTypeA", (u32, u32, u32 s, s32 n, u32 to)->u32 {
        if (n < 0) n = (s32)strlen(S(s)) + 1;
        for (s32 i = 0; i < n; i++) M16(to + 2 * i) = kind(M8(s + i) & 127);
        return 1;
    });
    STD("GetStringTypeW", (u32, u32 s, s32 n, u32 to)->u32 {
        for (s32 i = 0; i < n; i++) M16(to + 2 * i) = kind(M16(s + 2 * i) & 127);
        return 1;
    });
    STD("LCMapStringA", (u32, u32 how, u32 s, s32 n, u32 d, s32 room)->u32 {
        if (n < 0) n = (s32)strlen(S(s)) + 1;
        for (s32 i = 0; i < n && i < room; i++) M8(d + i) = how & 0x100 ? tolower(M8(s + i)) : how & 0x200 ? toupper(M8(s + i)) : M8(s + i);
        return n;
    });
    STD("LCMapStringW", (u32, u32 how, u32 s, s32 n, u32 d, s32 room)->u32 {
        for (s32 i = 0; i < n && i < room; i++) {
            u32 ch = M16(s + 2 * i);
            M16(d + 2 * i) = ch > 127 ? ch : how & 0x100 ? tolower(ch) : how & 0x200 ? toupper(ch) : ch;
        }
        return n;
    });
    STD("lstrlenA", (u32 s)->u32 { return s ? (u32)strlen(S(s)) : 0; });
    STD("lstrcpyA", (u32 d, u32 s)->u32 { return strcpy(S(d), S(s)), d; });
    STD("lstrcpynA", (u32 d, u32 s, u32 n)->u32 { return n ? strncpy(S(d), S(s), n - 1), M8(d + n - 1) = 0 : 0, d; });
    STD("lstrcatA", (u32 d, u32 s)->u32 { return strcat(S(d), S(s)), d; });
    STD("lstrcmpA", (u32 a, u32 b)->u32 { return strcmp(S(a), S(b)); });
    STD("lstrcmpiA", (u32 a, u32 b)->u32 { return strcasecmp(S(a), S(b)); });
    CDECL("wsprintfA", (u32 d, u32 f)->u32 {
        std::string s = gformat(S(f), rest(2));
        return strcpy(S(d), s.c_str()), (u32)s.size();
    });
    STD("wvsprintfA", (u32 d, u32 f, u32 ap)->u32 {
        std::string s = gformat(S(f), ap);
        return strcpy(S(d), s.c_str()), (u32)s.size();
    });
    // time
    STD("GetLocalTime", (u32 p) { put_time(p, true); });
    STD("GetSystemTime", (u32 p) { put_time(p, false); });
    STD("GetSystemTimeAsFileTime", (u32 p) { M64(p) = file_time(time(0)); });
    STD("GetTimeZoneInformation", (u32 p)->u32 { return memset(S(p), 0, 172), 0; });
    STD("FileTimeToLocalFileTime", (u32 a, u32 b)->u32 { return M64(b) = M64(a), 1; });
    STD("FileTimeToSystemTime", (u32 a, u32 p)->u32 {
        time_t t = (time_t)(M64(a) / 10000000ull - 11644473600ull);
        tm b = *gmtime(&t);
        int v[8] = {b.tm_year + 1900, b.tm_mon + 1, b.tm_wday, b.tm_mday, b.tm_hour, b.tm_min, b.tm_sec, 0};
        for (int i = 0; i < 8; i++) M16(p + 2 * i) = v[i];
        return 1;
    });
    STD("CompareFileTime", (u32 a, u32 b)->u32 { return M64(a) < M64(b) ? -1 : M64(a) > M64(b); });
    // files
    static auto open_handle = [](const std::string &n, u32 access_, u32 how) -> u32 {
        bool rd = access_ & 0x80000000, wr = access_ & 0x40000000;
        int fl = wr ? (rd ? O_RDWR : O_WRONLY) : O_RDONLY;
        static const int more[] = {0, O_CREAT | O_EXCL, O_CREAT | O_TRUNC, 0, O_CREAT, O_TRUNC};
        std::string p = host_path(n.c_str());
        struct stat st;
        bool there = !stat(p.c_str(), &st);
        int fd = there && S_ISDIR(st.st_mode) ? -1 : open(p.c_str(), fl | more[how < 6 ? how : 0], 0644);
        if (trace) logf_("CreateFile %s: %s\n", p.c_str(), fd < 0 ? "no" : "yes");
        last_error = fd < 0 ? (there ? 80 : 2) : there && (how == 2 || how == 4) ? 183 : 0;
        if (fd < 0) return ~0u;
        auto *h = new Handle{Handle::File};
        return h->fd = fd, add(h);
    };
    STD("CreateFileA", (u32 n, u32 access_, u32, u32, u32 how, u32, u32)->u32 { return open_handle(S(n), access_, how); });
    STD("CreateFileW", (u32 n, u32 access_, u32, u32, u32 how, u32, u32)->u32 { return open_handle(letters(n, true), access_, how); });
    STD("CloseHandle", (u32 h)->u32 {
        Handle *x = get(h);
        if (!x) return 0;
        if (x->fd >= 0) close(x->fd);
        hs[(h - 0x1000) / 4] = nullptr;
        if (x->k != Handle::Thread) delete x; // it still runs
        return 1;
    });
    STD("ReadFile", (u32 h, u32 b, u32 n, u32 r, u32)->u32 {
        Handle *x = get(h);
        ssize_t k = x ? read(x->fd, S(b), n) : -1;
        if (r) M32(r) = k < 0 ? 0 : (u32)k;
        return k >= 0;
    });
    STD("WriteFile", (u32 h, u32 b, u32 n, u32 r, u32)->u32 {
        Handle *x = get(h);
        if (!x && h >= ~11u) logf_("%.*s", (int)n, S(b)); // what it prints
        ssize_t k = x ? write(x->fd, S(b), n) : h >= ~11u ? n : -1;
        if (r) M32(r) = k < 0 ? 0 : (u32)k;
        return k == n;
    });
    STD("SetFilePointer", (u32 h, u32 o, u32 high, u32 w)->u32 {
        Handle *x = get(h);
        off_t to = x ? lseek(x->fd, high ? (s64)((u64)M32(high) << 32 | o) : (s32)o, w) : -1;
        if (high) M32(high) = (u32)((u64)to >> 32);
        return (u32)to;
    });
    STD("GetFileSize", (u32 h, u32 high)->u32 {
        Handle *x = get(h);
        struct stat st;
        if (!x || fstat(x->fd, &st)) return ~0u;
        if (high) M32(high) = (u32)((u64)st.st_size >> 32);
        return (u32)st.st_size;
    });
    STD("GetFileTime", (u32 h, u32 a, u32 b, u32 c)->u32 {
        Handle *x = get(h);
        struct stat st;
        if (!x || fstat(x->fd, &st)) return 0;
        for (u32 p : {a, b, c})
            if (p) M64(p) = file_time(st.st_mtime);
        return 1;
    });
    STD("SetFileTime", (u32, u32, u32, u32)->u32 { return 1; });
    STD("SetEndOfFile", (u32 h)->u32 {
        Handle *x = get(h);
        return x && !ftruncate(x->fd, lseek(x->fd, 0, SEEK_CUR));
    });
    STD("FlushFileBuffers", (u32)->u32 { return 1; });
    STD("CreateFileMappingA", (u32 h, u32, u32, u32, u32 n, u32)->u32 {
        Handle *x = get(h);
        auto *m = new Handle{Handle::Mapping};
        return m->fd = x ? dup(x->fd) : -1, m->arg = n, add(m);
    });
    STD("MapViewOfFile", (u32 h, u32 access_, u32, u32 o, u32 n)->u32 {
        Handle *x = get(h);
        struct stat st = {};
        if (!x || (x->fd >= 0 && fstat(x->fd, &st))) return 0;
        if (!n) n = (x->fd < 0 ? x->arg : (u32)st.st_size) - o;
        u32 p = gmalloc(n);
        if (x->fd >= 0) pread(x->fd, S(p), n, o);
        views.push_back({p, x->fd < 0 ? -1 : dup(x->fd), n, o, (access_ & 2) != 0});
        return p;
    });
    STD("UnmapViewOfFile", (u32 p)->u32 {
        auto v = std::find_if(views.begin(), views.end(), [&](View &x) { return x.p == p; });
        if (v == views.end()) return 0;
        if (v->write && v->fd >= 0) pwrite(v->fd, S(p), v->n, v->off);
        if (v->fd >= 0) close(v->fd);
        return gfree(p), views.erase(v), 1;
    });
    STD("GetFileAttributesA", (u32 n)->u32 {
        struct stat st;
        if (stat(host_path(S(n)).c_str(), &st)) return last_error = 2, ~0u;
        return S_ISDIR(st.st_mode) ? 0x10 : 0x20;
    });
    STD("SetFileAttributesA", (u32 n, u32)->u32 { return !access(host_path(S(n)).c_str(), F_OK); });
    STD("DeleteFileA", (u32 n)->u32 {
        struct stat st;
        std::string p = host_path(S(n));
        return !stat(p.c_str(), &st) && !S_ISDIR(st.st_mode) && !unlink(p.c_str());
    });
    STD("MoveFileA", (u32 a, u32 b)->u32 {
        std::string to = host_path(S(b));
        return access(to.c_str(), F_OK) && !rename(host_path(S(a)).c_str(), to.c_str());
    });
    STD("CopyFileA", (u32 a, u32 b, u32 keep)->u32 {
        std::string to = host_path(S(b));
        if (keep && !access(to.c_str(), F_OK)) return 0;
        FILE *i = fopen(host_path(S(a)).c_str(), "rb"), *o = i ? fopen(to.c_str(), "wb") : nullptr;
        bool ok = o;
        char t[65536];
        for (size_t n; ok && (n = fread(t, 1, sizeof t, i));) ok = fwrite(t, 1, n, o) == n;
        if (i) fclose(i);
        return o && !fclose(o) && ok;
    });
    STD("CreateDirectoryA", (u32 n, u32)->u32 { return !mkdir(host_path(S(n)).c_str(), 0755) || (last_error = 183, false); });
    STD("RemoveDirectoryA", (u32 n)->u32 {
        std::string p = host_path(S(n));
        return p != game_dir && !rmdir(p.c_str());
    });
    STD("GetCurrentDirectoryA", (u32 n, u32 b)->u32 { return n > cwd.size() ? strcpy(S(b), cwd.c_str()), (u32)cwd.size() : (u32)cwd.size() + 1; });
    static auto go = [](u32 p) {
        std::string h = host_path(S(p));
        struct stat st;
        if (stat(h.c_str(), &st) || !S_ISDIR(st.st_mode)) return false;
        cwd = ROOT + h.substr(game_dir.size());
        std::replace(cwd.begin(), cwd.end(), '/', '\\');
        return true;
    };
    STD("SetCurrentDirectoryA", (u32 p)->u32 { return go(p); });
    STD("GetFullPathNameA", (u32 n, u32 room, u32 to, u32 name)->u32 {
        std::string s = S(n);
        if (s.size() < 2 || s[1] != ':') s = (s[0] == '\\' ? "C:" : cwd + "\\") + s;
        if (s.size() >= room) return (u32)s.size() + 1;
        strcpy(S(to), s.c_str());
        if (name) M32(name) = to + (u32)s.rfind('\\') + 1;
        return (u32)s.size();
    });
    for (const char *n : {"GetWindowsDirectoryA", "GetSystemDirectoryA"}) STD(n, (u32 to, u32)->u32 { return strcpy(S(to), ROOT), (u32)sizeof ROOT - 1; });
    STD("GetTempPathA", (u32, u32 to)->u32 { return strcpy(S(to), ROOT "\\"), (u32)sizeof ROOT; });
    STD("FindFirstFileA", (u32 p, u32 d)->u32 {
        auto *h = new Handle{Handle::Find};
        h->v = glob_dir(S(p));
        if (h->v.empty()) return delete h, last_error = 2, ~0u;
        return fill_find(h, d), add(h);
    });
    STD("FindNextFileA", (u32 h, u32 d)->u32 {
        Handle *x = get(h);
        if (!x || x->i >= x->v.size()) return last_error = 18, 0;
        return fill_find(x, d), 1;
    });
    STD("FindClose", (u32 h)->u32 {
        Handle *x = get(h);
        return x ? delete x, hs[(h - 0x1000) / 4] = nullptr, 1 : 0;
    });
    STD("GetDriveTypeA", (u32 p)->u32 { return !p || (M8(p) | 32) == 'c' ? 3 : (M8(p) | 32) == 'd' ? 5 : 1; }); // D: is a drive for discs
    STD("GetLogicalDrives", ()->u32 { return 12; });
    STD("GetLogicalDriveStringsA", (u32 n, u32 b)->u32 { return n < 9 ? 9 : (memcpy(S(b), "C:\\\0D:\\\0", 9), 8); });
    STD("GetVolumeInformationA", (u32, u32 v, u32 vn, u32 serial, u32 most, u32 fl, u32 fs, u32 fn)->u32 { // a game may want the name of its disc here
        if (v && vn) M8(v) = 0;
        if (serial) M32(serial) = 1;
        if (most) M32(most) = 255;
        if (fl) M32(fl) = 0;
        if (fs && fn) strncpy(S(fs), "FAT32", fn);
        return 1;
    });
    STD("GetDiskFreeSpaceA", (u32, u32 a, u32 b, u32 c, u32 d)->u32 { return M32(a) = 8, M32(b) = 512, M32(c) = 262144, M32(d) = 524288, 1; }); // 1 GB of 2
    STD("GetPrivateProfileStringA", (u32 s, u32 k, u32 other, u32 to, u32 n, u32 file)->u32 {
        std::string r = s && k ? profile(s, k, other, file) : "";
        return n ? strncpy(S(to), r.c_str(), n - 1), M8(to + n - 1) = 0, (u32)strlen(S(to)) : 0;
    });
    STD("GetPrivateProfileIntA", (u32 s, u32 k, u32 other, u32 file)->u32 {
        std::string r = profile(s, k, 0, file);
        return r.empty() ? other : (u32)strtol(r.c_str(), 0, 10);
    });
    // the registry is empty: what the game looks for there is in the log
    STD("RegOpenKeyExA", (u32, u32 n, u32, u32, u32)->u32 { return logf_("registry: no %s\n", S(n)), 2; });
    STD("RegCreateKeyExA", (u32, u32 n, u32, u32, u32, u32, u32, u32, u32)->u32 { return logf_("registry: wants to make %s\n", S(n)), 5; });
    STD("RegQueryValueExA", (u32, u32 n, u32, u32, u32, u32)->u32 { return logf_("registry: no %s\n", n ? S(n) : "(value)"), 2; });
    STD("RegSetValueExA", (u32, u32, u32, u32, u32, u32)->u32 { return 0; });
    STD("RegCloseKey", (u32)->u32 { return 0; });
    // threads
    static auto thread = [](u32 fn, u32 arg, bool waits, u32 id) {
        auto *h = new Handle{Handle::Thread};
        h->fn = fn, h->arg = arg, h->count = waits;
        u32 made = add(h);
        if (id) M32(id) = made;
        pthread_attr_t a;
        pthread_attr_init(&a);
        pthread_attr_setstacksize(&a, 8 << 20);
        pthread_t t;
        pthread_create(
            &t, &a,
            [](void *p) -> void * {
                auto *h = (Handle *)p;
                for (bool go = false; !go; usleep(300)) {
                    gil_lock();
                    go = h->count <= 0;
                    gil_unlock();
                }
                h->code = run_guest_thread(h->fn, h->arg);
                h->sig = true;
                return nullptr;
            },
            h);
        pthread_detach(t);
        return made;
    };
    STD("CreateThread", (u32, u32, u32 fn, u32 arg, u32 fl, u32 id)->u32 { return thread(fn, arg, fl & 4, id); });
    CDECL("_beginthreadex", (u32, u32, u32 fn, u32 arg, u32 fl, u32 id)->u32 { return thread(fn, arg, fl & 4, id); });
    CDECL("_beginthread", (u32 fn, u32, u32 arg)->u32 { return thread(fn, arg, false, 0); });
    STD("ResumeThread", (u32 h)->u32 {
        Handle *x = get(h);
        return x && x->count ? x->count-- : 0;
    });
    STD("SuspendThread", (u32 h)->u32 { return logf_("SuspendThread %x: a running one goes on\n", h), 0; });
    STD("GetExitCodeThread", (u32 h, u32 p)->u32 {
        Handle *x = get(h);
        return x ? M32(p) = x->code, 1 : 0;
    });
    STD("CreateEventA", (u32, u32 manual, u32 on, u32)->u32 {
        auto *h = new Handle{Handle::Event};
        return h->manual = manual, h->sig = on, add(h);
    });
    STD("SetEvent", (u32 h)->u32 { return get(h) ? get(h)->sig = true : false; });
    STD("ResetEvent", (u32 h)->u32 { return get(h) ? get(h)->sig = false, 1 : 0; });
    STD("CreateMutexA", (u32, u32 mine, u32)->u32 {
        auto *h = new Handle{Handle::Mutex};
        if (mine) take(h);
        return last_error = 0, add(h);
    });
    STD("ReleaseMutex", (u32 h)->u32 {
        Handle *x = get(h);
        return x && x->count ? x->count--, 1 : 0;
    });
    STD("CreateSemaphoreA", (u32, u32 n, u32, u32)->u32 {
        auto *h = new Handle{Handle::Semaphore};
        return h->count = n, add(h);
    });
    STD("ReleaseSemaphore", (u32 h, u32 n, u32 was)->u32 {
        Handle *x = get(h);
        if (!x) return 0;
        if (was) M32(was) = x->count;
        return x->count += n, 1;
    });
    STD("WaitForSingleObject", (u32 h, u32 ms)->u32 { return wait_for({get(h)}, false, ms); });
    STD("WaitForMultipleObjects", (u32 n, u32 p, u32 all, u32 ms)->u32 {
        std::vector<Handle *> w;
        for (u32 i = 0; i < n; i++) w.push_back(get(M32(p + 4 * i)));
        return wait_for(w, all, ms);
    });
    STD("InitializeCriticalSection", (u32 p) { memset(S(p), 0, 24); });
    STD("InitializeCriticalSectionAndSpinCount", (u32 p, u32)->u32 { return memset(S(p), 0, 24), 1; });
    STD("DeleteCriticalSection", (u32){});
    STD("EnterCriticalSection", (u32 p) {
        while (M32(p + 12) && M32(p + 12) != cur->fsbase) nap(100);
        M32(p + 12) = cur->fsbase, M32(p + 8)++;
    });
    STD("TryEnterCriticalSection", (u32 p)->u32 { return M32(p + 12) && M32(p + 12) != cur->fsbase ? 0 : (M32(p + 12) = cur->fsbase, M32(p + 8)++, 1); });
    STD("LeaveCriticalSection", (u32 p) {
        if (M32(p + 8) && !--M32(p + 8)) M32(p + 12) = 0;
    });
    static u32 slots = 1;
    STD("TlsAlloc", ()->u32 { return slots < 64 ? slots++ : ~0u; }); // in the thread's own block, where some programs read them without asking
    STD("TlsFree", (u32)->u32 { return 1; });
    STD("TlsSetValue", (u32 i, u32 v)->u32 { return i < 64 ? M32(cur->fsbase + 0xe10 + 4 * i) = v, 1 : 0; });
    STD("TlsGetValue", (u32 i)->u32 { return last_error = 0, i < 64 ? M32(cur->fsbase + 0xe10 + 4 * i) : 0; });
}

static void c_library() {
    iob = gmalloc(512 * 32);
    files = {{stdin, true}, {stderr, false}, {stderr, false}};
    CDECL("__p__iob", ()->u32 { return iob; });
    CDECL("__iob_func", ()->u32 { return iob; });
    for (const char *n : {"malloc", "??2@YAPAXI@Z"}) CDECL(n, (u32 n)->u32 { return gmalloc(n); });
    for (const char *n : {"free", "??3@YAXPAX@Z"}) CDECL(n, (u32 p) { gfree(p); });
    CDECL("calloc", (u32 a, u32 b)->u32 { return gmalloc(a * b); });
    CDECL("realloc", (u32 p, u32 n)->u32 { return grealloc(p, n); });
    CDECL("_msize", (u32 p)->u32 { return gsize(p); });
    // memory and text
    CDECL("memcpy", (u32 d, u32 s, u32 n)->u32 { return memmove(S(d), S(s), n), d; });
    CDECL("memmove", (u32 d, u32 s, u32 n)->u32 { return memmove(S(d), S(s), n), d; });
    CDECL("memset", (u32 d, u32 c, u32 n)->u32 { return memset(S(d), c, n), d; });
    CDECL("memcmp", (u32 a, u32 b, u32 n)->u32 { return memcmp(S(a), S(b), n); });
    CDECL("memchr", (u32 a, u32 c, u32 n)->u32 { return off(a, (char *)memchr(S(a), c, n), S(a)); });
    CDECL("strlen", (u32 s)->u32 { return (u32)strlen(S(s)); });
    CDECL("strcpy", (u32 d, u32 s)->u32 { return strcpy(S(d), S(s)), d; });
    CDECL("strcat", (u32 d, u32 s)->u32 { return strcat(S(d), S(s)), d; });
    CDECL("strcmp", (u32 a, u32 b)->u32 { return strcmp(S(a), S(b)); });
    CDECL("strncpy", (u32 d, u32 s, u32 n)->u32 { return strncpy(S(d), S(s), n), d; });
    CDECL("strncat", (u32 d, u32 s, u32 n)->u32 { return strncat(S(d), S(s), n), d; });
    CDECL("strncmp", (u32 a, u32 b, u32 n)->u32 { return strncmp(S(a), S(b), n); });
    for (const char *n : {"_stricmp", "_strcmpi", "stricmp"}) CDECL(n, (u32 a, u32 b)->u32 { return strcasecmp(S(a), S(b)); });
    CDECL("_strnicmp", (u32 a, u32 b, u32 n)->u32 { return strncasecmp(S(a), S(b), n); });
    CDECL("strchr", (u32 a, u32 c)->u32 { return off(a, strchr(S(a), c), S(a)); });
    CDECL("strrchr", (u32 a, u32 c)->u32 { return off(a, strrchr(S(a), c), S(a)); });
    CDECL("strstr", (u32 a, u32 b)->u32 { return off(a, strstr(S(a), S(b)), S(a)); });
    CDECL("strpbrk", (u32 a, u32 b)->u32 { return off(a, strpbrk(S(a), S(b)), S(a)); });
    CDECL("strspn", (u32 a, u32 b)->u32 { return (u32)strspn(S(a), S(b)); });
    CDECL("strcspn", (u32 a, u32 b)->u32 { return (u32)strcspn(S(a), S(b)); });
    CDECL("_strdup", (u32 s)->u32 { return s ? gstrdup(S(s)) : 0; });
    CDECL("_strlwr", (u32 s)->u32 { return std::transform(S(s), S(s) + strlen(S(s)), S(s), [](u8 c) { return tolower(c); }), s; });
    CDECL("_strupr", (u32 s)->u32 { return std::transform(S(s), S(s) + strlen(S(s)), S(s), [](u8 c) { return toupper(c); }), s; });
    CDECL("_strrev", (u32 s)->u32 { return std::reverse(S(s), S(s) + strlen(S(s))), s; });
    static u32 token;
    CDECL("strtok", (u32 s, u32 d)->u32 {
        if (!s) s = token;
        if (!s) return 0;
        s += (u32)strspn(S(s), S(d));
        if (!M8(s)) return token = 0;
        u32 e = s + (u32)strcspn(S(s), S(d));
        token = M8(e) ? e + 1 : 0;
        return M8(e) = 0, s;
    });
#define LETTER(f) CDECL(#f, (u32 c)->u32 { return f((u8)c); })
    LETTER(isspace), LETTER(isalnum), LETTER(isalpha), LETTER(isdigit), LETTER(isxdigit), LETTER(islower), LETTER(isupper), LETTER(isprint), LETTER(ispunct), LETTER(iscntrl), LETTER(tolower), LETTER(toupper);
    for (const char *n : {"atoi", "atol"}) CDECL(n, (u32 s)->u32 { return (u32)strtol(S(s), 0, 10); });
    CDECL("atof", (u32 s)->double {
        const char *p = S(s);
        while (isspace((u8)*p)) p++;
        return isalpha((u8)*p) || (p[0] == '0' && (p[1] | 32) == 'x') ? 0 : strtod(p, 0);
    });
    CDECL("strtod", (u32 s, u32 e)->double {
        char *q;
        double v = strtod(S(s), &q);
        if (e) M32(e) = off(s, q, S(s));
        return v;
    });
    CDECL("strtol", (u32 s, u32 e, u32 b)->u32 {
        char *q;
        s64 v = strtoll(S(s), &q, b);
        if (e) M32(e) = off(s, q, S(s));
        return (u32)std::clamp<s64>(v, INT32_MIN, INT32_MAX);
    });
    CDECL("strtoul", (u32 s, u32 e, u32 b)->u32 {
        char *q;
        u32 v = (u32)strtoul(S(s), &q, b);
        if (e) M32(e) = off(s, q, S(s));
        return v;
    });
    for (const char *n : {"_itoa", "_ltoa"}) CDECL(n, (u32 v, u32 s, u32 r)->u32 {
        std::string t;
        bool neg = r == 10 && (s32)v < 0;
        if (neg) v = -v;
        do t += "0123456789abcdefghijklmnopqrstuvwxyz"[v % r];
        while (v /= r);
        if (neg) t += '-';
        std::reverse(t.begin(), t.end());
        return strcpy(S(s), t.c_str()), s;
    });
    CDECL("sprintf", (u32 d, u32 f)->u32 {
        std::string s = gformat(S(f), rest(2));
        return strcpy(S(d), s.c_str()), (u32)s.size();
    });
    CDECL("vsprintf", (u32 d, u32 f, u32 ap)->u32 {
        std::string s = gformat(S(f), ap);
        return strcpy(S(d), s.c_str()), (u32)s.size();
    });
    static auto cut = [](u32 d, u32 n, const std::string &s) -> u32 { // no zero at the end if it does not fit, as there
        memcpy(S(d), s.c_str(), std::min<size_t>(n, s.size() + 1));
        return s.size() > n ? ~0u : (u32)s.size();
    };
    CDECL("_snprintf", (u32 d, u32 n, u32 f)->u32 { return cut(d, n, gformat(S(f), rest(3))); });
    CDECL("_vsnprintf", (u32 d, u32 n, u32 f, u32 ap)->u32 { return cut(d, n, gformat(S(f), ap)); });
    CDECL("printf", (u32 f)->u32 { return logf_("%s", gformat(S(f), rest(1)).c_str()), 0; });
    CDECL("puts", (u32 s)->u32 { return logf_("%s\n", S(s)), 0; });
    static auto out = [](u32 h, const std::string &s) -> u32 {
        if (GFile *g = gf(h)) put_text(g, s.data(), s.size());
        return (u32)s.size();
    };
    CDECL("fprintf", (u32 h, u32 f)->u32 { return out(h, gformat(S(f), rest(2))); });
    CDECL("vfprintf", (u32 h, u32 f, u32 ap)->u32 { return out(h, gformat(S(f), ap)); });
    CDECL("fputs", (u32 s, u32 h)->u32 { return out(h, S(s)); });
    for (const char *n : {"fputc", "putc"}) CDECL(n, (u32 c, u32 h)->u32 { return out(h, std::string(1, (char)c)), (u8)c; });
    CDECL("sscanf", (u32 s, u32 f)->u32 { return gscanf(S(s), S(f), rest(2)); });
    // numbers. _CI...: the arguments lie in the processor, not on the stack
#define ONE(f) CDECL(#f, (double x)->double { return f(x); }), reg("_CI" #f, [](Ctx *c) { fpush(c, f(fpop(c))), c->r[ESP] += 4; })
#define TWO(f) CDECL(#f, (double x, double y)->double { return f(x, y); }), reg("_CI" #f, [](Ctx *c) { double y = fpop(c), x = fpop(c); fpush(c, f(x, y)), c->r[ESP] += 4; })
    ONE(floor), ONE(ceil), ONE(sqrt), ONE(sin), ONE(cos), ONE(tan), ONE(asin), ONE(acos), ONE(atan), ONE(exp), ONE(log), ONE(log10), ONE(fabs), ONE(sinh), ONE(cosh), ONE(tanh);
    TWO(pow), TWO(atan2), TWO(fmod);
    reg("_ftol", [](Ctx *c) {
        u64 v = ftrunc64(fpop(c));
        c->r[EAX] = (u32)v, c->r[EDX] = v >> 32, c->r[ESP] += 4;
    });
    CDECL("_isnan", (double x)->u32 { return x != x; });
    CDECL("_finite", (double x)->u32 { return isfinite(x); });
    CDECL("modf", (double x, u32 p)->double { return modf(x, &F64(p)); });
    CDECL("ldexp", (double x, u32 n)->double { return ldexp(x, n); });
    CDECL("frexp", (double x, u32 p)->double { return frexp(x, (int *)&M32(p)); });
    for (const char *n : {"abs", "labs"}) CDECL(n, (u32 v)->u32 { return abs((s32)v); });
    for (const char *n : {"_controlfp", "_control87"}) CDECL(n, (u32 v, u32 mask)->u32 { // how exactly, and how to round; the rest does not matter here
        if (mask & 0x300) cur->fcw = (cur->fcw & ~0xc00) | (v & 0x300) << 2;
        return 0x9001f & ~0x300 | (cur->fcw >> 2 & 0x300);
    });
    for (const char *n : {"_clearfp", "_statusfp", "_fpreset"}) CDECL(n, ()->u32 { return 0; });
    static u32 seed = 1;
    CDECL("srand", (u32 s) { seed = s; });
    CDECL("rand", ()->u32 { return seed = seed * 214013 + 2531011, seed >> 16 & 0x7fff; });
    CDECL("qsort", (u32 b, u32 n, u32 w, u32 f) { // ponytail: keeps the order of equals, which theirs does not; look here if a list comes out otherwise
        std::vector<u8> was((u8 *)S(b), (u8 *)S(b) + n * w);
        u32 t = gmalloc(n * w + 1);
        memcpy(S(t), was.data(), n * w);
        std::vector<u32> at(n);
        for (u32 i = 0; i < n; i++) at[i] = t + i * w;
        std::stable_sort(at.begin(), at.end(), [f](u32 x, u32 y) { return (s32)guest_call(f, {x, y}) < 0; });
        for (u32 i = 0; i < n; i++) memcpy(S(b + i * w), &was[at[i] - t], w);
        gfree(t);
    });
    CDECL("bsearch", (u32 k, u32 b, u32 n, u32 w, u32 f)->u32 {
        for (u32 lo = 0, hi = n; lo < hi;) {
            u32 m = (lo + hi) / 2;
            s32 r = guest_call(f, {k, b + m * w});
            if (!r) return b + m * w;
            r < 0 ? hi = m : lo = m + 1;
        }
        return 0;
    });
    // files
    CDECL("fopen", (u32 n, u32 m)->u32 { return open_file(S(n), S(m)); });
    CDECL("fclose", (u32 h)->u32 {
        GFile *g = gf(h);
        return g ? fclose(g->f), g->f = nullptr, 0 : ~0u;
    });
    CDECL("fread", (u32 d, u32 s, u32 n, u32 h)->u32 {
        GFile *g = gf(h);
        if (!g || !s) return 0;
        if (!g->text) return (u32)fread(S(d), s, n, g->f);
        u32 k = 0;
        for (int c; k < s * n && (c = get_letter(g)) != EOF; k++) M8(d + k) = c;
        return k / s;
    });
    CDECL("fwrite", (u32 d, u32 s, u32 n, u32 h)->u32 {
        GFile *g = gf(h);
        if (!g || !s) return 0;
        return g->text ? put_text(g, S(d), s * n), n : (u32)fwrite(S(d), s, n, g->f);
    });
    for (const char *n : {"fgetc", "getc"}) CDECL(n, (u32 h)->u32 { return gf(h) ? get_letter(gf(h)) : ~0u; });
    CDECL("ungetc", (u32 c, u32 h)->u32 { return gf(h) ? ungetc(c, gf(h)->f) : ~0u; });
    CDECL("fgets", (u32 d, u32 n, u32 h)->u32 {
        u32 k = 0;
        for (int c = 0; gf(h) && k + 1 < n && c != '\n' && (c = get_letter(gf(h))) != EOF; k++) M8(d + k) = c;
        return k ? M8(d + k) = 0, d : 0;
    });
    CDECL("fseek", (u32 h, u32 o, u32 w)->u32 { return gf(h) ? fseek(gf(h)->f, (s32)o, w) : ~0u; });
    CDECL("ftell", (u32 h)->u32 { return gf(h) ? (u32)ftell(gf(h)->f) : ~0u; });
    CDECL("rewind", (u32 h) { gf(h) ? rewind(gf(h)->f) : (void)0; });
    CDECL("feof", (u32 h)->u32 { return gf(h) ? feof(gf(h)->f) : 1; });
    CDECL("ferror", (u32 h)->u32 { return gf(h) ? ferror(gf(h)->f) : 1; });
    CDECL("fflush", (u32 h)->u32 { return fflush(gf(h) ? gf(h)->f : nullptr); });
    CDECL("setvbuf", (u32, u32, u32, u32)->u32 { return 0; });
    for (const char *n : {"remove", "_unlink"}) CDECL(n, (u32 n)->u32 { return remove(host_path(S(n)).c_str()); });
    CDECL("rename", (u32 a, u32 b)->u32 {
        std::string to = host_path(S(b));
        return access(to.c_str(), F_OK) ? rename(host_path(S(a)).c_str(), to.c_str()) : -1;
    });
    CDECL("_access", (u32 n, u32)->u32 { return access(host_path(S(n)).c_str(), F_OK); });
    CDECL("_chmod", (u32 n, u32)->u32 { return access(host_path(S(n)).c_str(), F_OK); });
    CDECL("_mkdir", (u32 n)->u32 { return mkdir(host_path(S(n)).c_str(), 0755); });
    CDECL("_chdir", (u32 n)->u32 {
        std::string h = host_path(S(n));
        struct stat st;
        if (stat(h.c_str(), &st) || !S_ISDIR(st.st_mode)) return ~0u;
        cwd = ROOT + h.substr(game_dir.size());
        return std::replace(cwd.begin(), cwd.end(), '/', '\\'), 0;
    });
    CDECL("_getcwd", (u32 b, u32 n)->u32 { return strcpy(S(b ? b : b = gmalloc(std::max(n, 260u))), cwd.c_str()), b; });
    static std::vector<Handle> finds;
    static auto next = [](u32 h, u32 o) -> u32 { // _finddata_t
        if (h - 1 >= finds.size() || finds[h - 1].i >= finds[h - 1].v.size()) return ~0u;
        auto &[n, st] = finds[h - 1].v[finds[h - 1].i++];
        M32(o) = S_ISDIR(st.st_mode) ? 0x10 : 0x20;
        for (int k = 4; k <= 12; k += 4) M32(o + k) = (u32)st.st_mtime;
        M32(o + 16) = (u32)st.st_size;
        return strncpy(S(o + 20), n.c_str(), 259), 0;
    };
    CDECL("_findfirst", (u32 p, u32 o)->u32 {
        finds.push_back({Handle::Find});
        finds.back().v = glob_dir(S(p));
        return next((u32)finds.size(), o) ? finds.pop_back(), ~0u : (u32)finds.size();
    });
    CDECL("_findnext", (u32 h, u32 o)->u32 { return next(h, o); });
    CDECL("_findclose", (u32)->u32 { return 0; });
    CDECL("_splitpath", (u32 p, u32 d, u32 r, u32 n, u32 x) {
        std::string s = S(p), drive = s.size() > 1 && s[1] == ':' ? s.substr(0, 2) : "";
        s = s.substr(drive.size());
        std::string folder = s.substr(0, s.find_last_of("/\\") + 1);
        s = s.substr(folder.size());
        size_t e = std::min(s.rfind('.'), s.size());
        if (d) strcpy(S(d), drive.c_str());
        if (r) strcpy(S(r), folder.c_str());
        if (n) strcpy(S(n), s.substr(0, e).c_str());
        if (x) strcpy(S(x), s.substr(e).c_str());
    });
    CDECL("_makepath", (u32 p, u32 d, u32 r, u32 n, u32 x) {
        std::string s = d && M8(d) ? std::string(1, M8(d)) + ":" : "";
        if (r && M8(r)) s += S(r), s += strchr("/\\", s.back()) ? "" : "\\";
        if (n) s += S(n);
        if (x && M8(x)) s += M8(x) == '.' ? "" : ".", s += S(x);
        strcpy(S(p), s.c_str());
    });
    CDECL("getenv", (u32)->u32 { return 0; });
    // time
    CDECL("time", (u32 p)->u32 { return p ? M32(p) = (u32)time(0) : (u32)time(0); });
    CDECL("clock", ()->u32 { return ticks(); });
    static u32 tb = gmalloc(64);
    static auto parts = [](const tm &b) {
        int v[9] = {b.tm_sec, b.tm_min, b.tm_hour, b.tm_mday, b.tm_mon, b.tm_year, b.tm_wday, b.tm_yday, b.tm_isdst};
        return memcpy(S(tb), v, 36), tb;
    };
    CDECL("localtime", (u32 p)->u32 {
        time_t t = M32(p);
        return parts(*localtime(&t));
    });
    CDECL("gmtime", (u32 p)->u32 {
        time_t t = M32(p);
        return parts(*gmtime(&t));
    });
    CDECL("ctime", (u32 p)->u32 {
        time_t t = M32(p);
        return strcpy(S(tb), ctime(&t)), tb;
    });
    CDECL("_ftime", (u32 p) {
        timeval t;
        gettimeofday(&t, 0);
        M32(p) = (u32)t.tv_sec, M16(p + 4) = t.tv_usec / 1000, M16(p + 6) = 0, M16(p + 8) = 0;
    });
    CDECL("_strdate", (u32 p)->u32 {
        time_t t = time(0);
        return strftime(S(p), 9, "%m/%d/%y", localtime(&t)), p;
    });
    CDECL("_strtime", (u32 p)->u32 {
        time_t t = time(0);
        return strftime(S(p), 9, "%H:%M:%S", localtime(&t)), p;
    });
    // beginning and end
    static u32 zero = gmalloc(64), types = gmalloc(257 * 2);
    M32(zero + 8) = gstrdup(command.c_str());
    M32(zero + 16) = types + 2, M32(zero + 20) = 1;
    for (u32 i = 0; i < 128; i++) M16(types + 2 + 2 * i) = kind(i);
    variable("_iob", iob), variable("_fmode", zero), variable("_commode", zero + 4), variable("_acmdln", zero + 8), variable("_adjust_fdiv", zero + 24);
    variable("_pctype", zero + 16), variable("__mb_cur_max", zero + 20), variable("_environ", zero + 28);
    CDECL("_isctype", (u32 c, u32 mask)->u32 { return c < 128 ? kind(c) & mask : 0; });
    CDECL("iswspace", (u32 c)->u32 { return (u16)c < 128 && isspace((u16)c); });
    CDECL("_XcptFilter", (u32, u32)->u32 { return 0; });
    CDECL("__p__fmode", ()->u32 { return zero; });
    CDECL("__p__commode", ()->u32 { return zero + 4; });
    CDECL("_errno", ()->u32 { return zero + 12; });
    CDECL("__p__acmdln", ()->u32 { return zero + 8; });
    for (const char *n : {"__set_app_type", "__setusermatherr"}) CDECL(n, (u32){});
    CDECL("__getmainargs", (u32 c, u32 v, u32 e, u32, u32)->u32 {
        u32 a = gmalloc(64 * 4), n = 0;
        for (size_t p = 0, q; p < command.size() && n < 60; p = q + 1) q = std::min(command.find(' ', p), command.size()), M32(a + 4 * n++) = gstrdup(command.substr(p, q - p).c_str());
        return M32(c) = n, M32(v) = a, M32(e) = a + 4 * n, 0;
    });
    CDECL("_initterm", (u32 a, u32 b) {
        for (; a < b; a += 4)
            if (u32 f = M32(a)) guest_call(f, {});
    });
    CDECL("_onexit", (u32 f)->u32 { return at_exit.push_back(f), f; });
    CDECL("atexit", (u32 f)->u32 { return at_exit.push_back(f), 0; });
    CDECL("__dllonexit", (u32 f, u32, u32)->u32 { return f; });
    for (const char *n : {"exit", "_cexit", "_c_exit"}) CDECL(n, (u32 c) { leave(c); });
    CDECL("_exit", (u32 c) { quit((int)c); });
    CDECL("abort", () { fatal("abort()"); });
    CDECL("_assert", (u32 what, u32 file, u32 line) { fatal("assertion: %s, %s:%d", S(what), S(file), line); });
    CDECL("signal", (u32, u32)->u32 { return 0; });
}
void windows_basics() {
    for (const char *n : {"KERNEL32.DLL", "USER32.DLL", "GDI32.DLL", "ADVAPI32.DLL", "WINMM.DLL", "MSVCRT.DLL"}) library(n); // everybody finds these
    kernel();
    c_library();
    exceptions();
}
