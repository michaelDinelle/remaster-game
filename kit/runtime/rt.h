// Shared by everything written in place of Windows and of parts of the game.
#pragma once
#include "cpu.h"
#include <initializer_list>
#include <stdio.h>
#include <stdlib.h>
#include <string>
#include <tuple>
#include <type_traits>
#include <vector>

extern thread_local Ctx *cur; // the processor of this thread
extern bool trace;
extern std::string game_dir; // the folder with the game's files
extern std::string project;  // the folder with the configuration of the translator
u32 guest_call(u32 fn, std::initializer_list<u32> args, u32 self = 0); // returns eax; self goes into ecx
u32 thunk_addr(Fn f);                                                  // an address the game can call for our function
u32 export_addr(const char *lib, const char *name);                    // 0 if there is none
u32 gmalloc(u32 n);                                                    // zeroed
void gfree(u32 p);
u32 gsize(u32 p);
u32 grealloc(u32 p, u32 n);
u32 gstrdup(const char *s);
[[noreturn]] void fatal(const char *fmt, ...);
void logf_(const char *fmt, ...);
[[noreturn]] void quit(int code);
void reg(const char *name, Fn f);           // "CreateFileA", or "WSOCK32.DLL!17" for what has only a number
Fn find_fn(const std::string &name);        // null if nobody has written it
u32 provided(const std::string &library);   // a number for "GLIDE2X.DLL" once library() has named it, else 0
void library(const std::string &name);
void variable(const char *name, u32 address); // what a library shares may also be a variable, such as _iob
u64 now_ns();
u32 ticks();

// One thread runs the game's code at a time; waiting lets the others.
void gil_lock();
void gil_unlock();
struct Unlocked {
    Unlocked() { gil_unlock(); }
    ~Unlocked() { gil_lock(); }
};
u32 run_guest_thread(u32 fn, u32 arg);

static inline char *S(u32 a) { return a ? (char *)&M8(a) : nullptr; }
template <class T> static inline T rdarg(u32 &sp) {
    T v;
    memcpy(&v, &M8(sp), sizeof v);
    sp += sizeof v;
    return v;
}
static inline void fpush(Ctx *c, double v) {
    c->top = (c->top - 1) & 7;
    c->st[c->top] = v;
}
static inline double fpop(Ctx *c) {
    double v = c->st[c->top];
    c->top = (c->top + 1) & 7;
    return v;
}
enum Kind { CDECL_, STD_, THIS_ };
template <class R> static inline void give(Ctx *c, R r) {
    if constexpr (std::is_floating_point_v<R>)
        fpush(c, r);
    else {
        c->r[EAX] = (u32)r;
        if constexpr (sizeof(R) == 8) c->r[EDX] = (u32)((u64)r >> 32);
    }
}
template <Kind K, class R, class... A> void do_call(Ctx *c, R (*f)(A...)) {
    u32 sp = c->r[ESP] + 4;
    std::tuple<A...> a{rdarg<A>(sp)...};
    if constexpr (std::is_void_v<R>)
        std::apply(f, a);
    else
        give(c, std::apply(f, a));
    c->r[ESP] = K == CDECL_ ? c->r[ESP] + 4 : sp;
}
template <class R, class T, class... A> void do_method(Ctx *c, R (*f)(T, A...)) { // the object comes in ecx
    u32 sp = c->r[ESP] + 4;
    std::tuple<T, A...> a{(T)c->r[ECX], rdarg<A>(sp)...};
    if constexpr (std::is_void_v<R>)
        std::apply(f, a);
    else
        give(c, std::apply(f, a));
    c->r[ESP] = sp;
}
template <auto F, Kind K> void native(Ctx *c) {
    if constexpr (K == THIS_)
        do_method(c, F);
    else
        do_call<K>(c, F);
}
#define STD(name, ...) reg(name, &native<+[] __VA_ARGS__, STD_>)
#define CDECL(name, ...) reg(name, &native<+[] __VA_ARGS__, CDECL_>)
#define METHOD(...) thunk_addr(&native<+[] __VA_ARGS__, THIS_>)
#define STDCALL(...) thunk_addr(&native<+[] __VA_ARGS__, STD_>)
#define REPLACE_C(name, ...) \
    void name(Ctx *c) { do_call<CDECL_>(c, +[] __VA_ARGS__); } // the same for a plain function
#define REPLACE(name, ...) \
    void name(Ctx *c) { do_method(c, +[] __VA_ARGS__); } // for a function listed in replaced.txt

u32 com_object(std::initializer_list<u32> methods, u32 size = 64); // for DirectX: an object that begins with the address of a list of these, each a STDCALL()
                                                                   // whose first argument is the object

// base.cpp, windows.cpp, throw.cpp
void start(const std::string &folder, void (*windows)()); // windows() registers what the programs ask of Windows
void windows_basics();
void exceptions();
void command_line(const std::string &s);
std::string host_path(const char *given); // the file behind a name as the game has it
std::string gformat(const char *format, u32 arguments);
