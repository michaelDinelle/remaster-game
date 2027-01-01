// C++ exceptions, the way Microsoft's compilers up to Visual C++ 6 and its near successors lay them out.
#include "rt.h"

static thread_local u32 thrown, thrown_info; // what is being handled now, for a plain "throw;"

static void funclet(Ctx *c, u32 fn, u32 ebp, u32 *result = nullptr) { // a piece of a function, on that function's frame
    u32 save[8];
    memcpy(save, c->r, sizeof save);
    c->r[EBP] = ebp;
    c->r[ESP] -= 4;
    M32(c->r[ESP]) = 0xDEAD;
    call_addr(c, fn);
    if (result) *result = c->r[EAX];
    memcpy(c->r, save, sizeof save);
}
static u32 frame_info(u32 node) { // 0 for handlers of another kind
    u32 h = M32(node + 4);
    if (h < CODE_LO || h >= CODE_HI || M8(h) != 0xb8) return 0;
    u32 f = M32(h + 1);
    return M32(f) >> 8 == 0x199305 ? f : 0;
}
static void unwind(Ctx *c, u32 node, s32 to) { // run the destructors between two states
    u32 f = frame_info(node);
    if (!f) return;
    while ((s32)M32(node + 8) > to && M32(node + 8) != 0xffffffff) {
        u32 e = M32(f + 8) + 8 * M32(node + 8);
        M32(node + 8) = M32(e);
        if (u32 a = M32(e + 4)) funclet(c, a, node + 12);
    }
}
static bool fits(u32 type, u32 info) { // 0: does not fit
    if (!type || !M8(type + 8)) return true;
    u32 list = M32(info + 12);
    for (u32 i = 0; i < M32(list); i++)
        if (u32 t = M32(M32(list + 4 + 4 * i) + 4); t == type || !strcmp(S(t + 8), S(type + 8))) return true;
    return false;
}

static const char *type_of(u32 info) { return S(M32(M32(M32(info + 12) + 4) + 4) + 8); }

static void raise(Ctx *c) {
    u32 object = M32(c->r[ESP] + 4), info = M32(c->r[ESP] + 8);
    if (!info) object = thrown, info = thrown_info;
    if (!info) fatal("\"throw;\" with nothing to throw");
    if (trace) logf_("throw %s from %#x\n", type_of(info), M32(c->r[ESP]));
    for (u32 node = M32(c->fsbase); node != 0xffffffff; node = M32(node)) {
        u32 f = frame_info(node);
        if (!f) continue;
        s32 state = M32(node + 8);
        for (u32 t = M32(f + 16), end = t + 20 * M32(f + 12); t < end; t += 20) {
            if (state < (s32)M32(t) || state > (s32)M32(t + 4)) continue;
            for (u32 h = M32(t + 16), last = h + 16 * M32(t + 12); h < last; h += 16) {
                if (!fits(M32(h + 4), info)) continue;
                for (u32 n = M32(c->fsbase); n != node; n = M32(n)) unwind(c, n, -1);
                M32(c->fsbase) = node;
                unwind(c, node, M32(t));
                M32(node + 8) = M32(t + 4) + 1;
                u32 ebp = node + 12;
                if (s32 at = M32(h + 8); at && M32(h + 4)) M32(ebp + at) = M32(h) & 8 ? object : M32(object);
                u32 was = thrown, was_info = thrown_info, go;
                thrown = object, thrown_info = info;
                funclet(c, M32(h + 12), ebp, &go);
                thrown = was, thrown_info = was_info;
                throw Unwind{node, go, ebp, M32(node - 4)};
            }
        }
    }
    fatal("nobody caught: %s", type_of(info));
}
// setjmp and longjmp: what must be as it was then, and where to go on
static void set_jump(Ctx *c) {
    u32 sp = c->r[ESP], b = M32(sp + 4);
    u32 v[] = {c->r[EBP], c->r[EBX], c->r[EDI], c->r[ESI], sp + 4, M32(sp), M32(c->fsbase)};
    memcpy(&M8(b), v, sizeof v);
    c->r[EAX] = 0, c->r[ESP] = sp + 4;
}
static void long_jump(Ctx *c) {
    u32 b = M32(c->r[ESP] + 4), v = M32(c->r[ESP] + 8);
    c->r[EBX] = M32(b + 4), c->r[EDI] = M32(b + 8), c->r[ESI] = M32(b + 12), c->r[EAX] = v ? v : 1;
    M32(c->fsbase) = M32(b + 24);
    throw Unwind{M32(b + 16), M32(b + 20), M32(b), M32(b + 16)};
}

// --- what type is it? ---
static u32 type_name(u32 td) { // type_info::name(): "class Outer::Inner", cached in the descriptor like the original
    if (M32(td + 4)) return M32(td + 4);
    std::string m = S(td + 8), r = m;
    if (m.size() > 6 && m[0] == '.' && m[1] == '?' && m[2] == 'A' && m.find('$') == std::string::npos) {
        std::string body = m.substr(4, m.size() - 6), q;
        size_t p = 0;
        while (p <= body.size()) {
            size_t e = body.find('@', p);
            if (e == std::string::npos) e = body.size();
            std::string part = body.substr(p, e - p);
            q = q.empty() ? part : part + "::" + q;
            p = e + 1;
        }
        r = (m[3] == 'U' ? "struct " : "class ") + q;
    }
    return M32(td + 4) = gstrdup(r.c_str());
}
static u32 dyn_cast(u32 p, u32, u32, u32 dst, u32) {
    if (!p) return 0;
    u32 col = M32(M32(p) - 4), chd = M32(col + 16), base = p - M32(col + 4), n = M32(chd + 8), arr = M32(chd + 12);
    for (u32 i = 0; i < n; i++) {
        u32 b = M32(arr + 4 * i);
        if (M32(b) != dst && strcmp(S(M32(b) + 8), S(dst + 8))) continue;
        s32 pd = M32(b + 12);
        u32 r = base + M32(b + 8);
        if (pd >= 0) r += pd + M32(M32(base + pd) + M32(b + 16));
        return r;
    }
    return 0;
}

void exceptions() {
    for (const char *n : {"_setjmp3", "_setjmp"}) reg(n, set_jump);
    reg("longjmp", long_jump);
    CDECL("__RTtypeid", (u32 p)->u32 { return M32(M32(M32(p) - 4) + 12); });
    CDECL("__RTDynamicCast", (u32 a, u32 b, u32 s, u32 d, u32 r)->u32 { return dyn_cast(a, b, s, d, r); });
    reg("?name@type_info@@QBEPBDXZ", &native<+[](u32 self)->u32 { return type_name(self); }, THIS_>);
    reg("??8type_info@@QBEHABV0@@Z", &native<+[](u32 self, u32 other)->u32 { return !strcmp(S(self + 8), S(other + 8)); }, THIS_>);
    reg("_CxxThrowException", raise);
    CDECL("__CxxFrameHandler", (u32) -> u32 { fatal("exception handler called"); });
    CDECL("_except_handler3", (u32) -> u32 { fatal("exception handler called"); });
    CDECL("?terminate@@YAXXZ", ()->void { fatal("terminate()"); });
    reg("??1type_info@@UAE@XZ", &native<+[](u32) {}, THIS_>);
    CDECL("_purecall", ()->u32 { fatal("a function that does not exist was called"); });
}
