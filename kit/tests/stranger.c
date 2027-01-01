// An ordinary Windows program of the nineties, with everything such a program does before it draws anything. It checks itself and prints what is wrong.
typedef unsigned u32;
typedef unsigned short u16;
#define W(r) __declspec(dllimport) r __stdcall
#define C(r) __declspec(dllimport) r __cdecl
W(void *) CreateFileA(const char *, u32, u32, void *, u32, u32, void *); W(int) ReadFile(void *, void *, u32, u32 *, void *); W(int) WriteFile(void *, const void *, u32, u32 *, void *);
W(u32) SetFilePointer(void *, int, int *, u32); W(u32) GetFileSize(void *, u32 *); W(int) CloseHandle(void *); W(int) DeleteFileA(const char *); W(int) CreateDirectoryA(const char *, void *);
W(int) RemoveDirectoryA(const char *); W(int) SetCurrentDirectoryA(const char *); W(u32) GetCurrentDirectoryA(u32, char *); W(void *) FindFirstFileA(const char *, void *); W(int) FindNextFileA(void *, void *);
W(int) FindClose(void *); W(u32) GetPrivateProfileStringA(const char *, const char *, const char *, char *, u32, const char *); W(void *) CreateFileMappingA(void *, void *, u32, u32, u32, const char *);
W(void *) MapViewOfFile(void *, u32, u32, u32, u32); W(int) UnmapViewOfFile(void *); W(void *) CreateThread(void *, u32, u32(__stdcall *)(void *), void *, u32, u32 *); W(u32) WaitForSingleObject(void *, u32);
W(u32) WaitForMultipleObjects(u32, void **, int, u32); W(void *) CreateEventA(void *, int, int, const char *); W(int) SetEvent(void *); W(void) EnterCriticalSection(void *); W(void) LeaveCriticalSection(void *);
W(void) InitializeCriticalSection(void *); W(u32) TlsAlloc(void); W(int) TlsSetValue(u32, void *); W(void *) TlsGetValue(u32); W(void) Sleep(u32); W(u32) GetTickCount(void); W(void) ExitProcess(u32);
W(void *) LoadLibraryA(const char *); W(void *) GetProcAddress(void *, const char *); W(void *) GetModuleHandleA(const char *); W(u32) GetLastError(void); W(int) GetExitCodeThread(void *, u32 *);
W(int) RegOpenKeyExA(void *, const char *, u32, u32, void **); W(int) lstrcmpiA(const char *, const char *); W(void *) VirtualAlloc(void *, u32, u32, u32); W(int) MulDiv(int, int, int);
C(int) printf(const char *, ...); C(int) sprintf(char *, const char *, ...); C(int) _snprintf(char *, u32, const char *, ...); C(int) sscanf(const char *, const char *, ...); C(void *) fopen(const char *, const char *);
C(int) fclose(void *); C(u32) fwrite(const void *, u32, u32, void *); C(u32) fread(void *, u32, u32, void *); C(int) fprintf(void *, const char *, ...); C(char *) fgets(char *, int, void *); C(int) fseek(void *, int, int);
C(int) ftell(void *); C(void *) malloc(u32); C(void *) realloc(void *, u32); C(void) free(void *); C(void) qsort(void *, u32, u32, int(__cdecl *)(const void *, const void *)); C(char *) strtok(char *, const char *);
C(int) strcmp(const char *, const char *); C(u32) strlen(const char *); C(double) atof(const char *); C(double) pow(double, double); C(int) rand(void); C(void) srand(u32); C(char *) _itoa(int, char *, int); C(int) remove(const char *);
C(int) feof(void *); C(int) memcmp(const void *, const void *, u32); C(void) _splitpath(const char *, char *, char *, char *, char *); C(void *) bsearch(const void *, const void *, u32, u32, int(__cdecl *)(const void *, const void *));

__declspec(dllimport) struct { int x[8]; } _iob[]; __declspec(dllimport) u16 *_pctype; __declspec(dllimport) char *_acmdln;

static int wrong, done;
#define check(x) ((x) ? done++ : (wrong++, printf("wrong: %s (line %d)\n", #x, __LINE__)))
static int by_name(const void *a, const void *b) { return strcmp(*(char **)a, *(char **)b); }
static int by_value(const void *a, const void *b) { return *(int *)a - *(int *)b; }
static int back(int k) { // a table entered at its end
    int r;
    asm volatile("negl %%ecx\n\tjmp *8f(,%%ecx,4)\n\t.long 1f,2f,3f\n8:\t.long 4f\n1:\tmovl $3,%0\n\tjmp 5f\n2:\tmovl $2,%0\n\tjmp 5f\n3:\tmovl $1,%0\n\tjmp 5f\n4:\tmovl $0,%0\n5:" : "=r"(r) : "c"(k) : "cc");
    return r;
}
static int from_one(int k) { // and one without an entry for 0
    int r;
    asm volatile("jmp *9f-4(,%%ecx,4)\n\t.long 0x8d24ff\n9:\t.long 1f,2f\n1:\tmovl $10,%0\n\tjmp 5f\n2:\tmovl $20,%0\n5:" : "=r"(r) : "c"(k) : "cc");
    return r;
}
C(int) _setjmp3(int *, int, ...) __attribute__((returns_twice)); C(void) longjmp(int *, int) __attribute__((noreturn));
static int place[16], deep;
static void dive(int n) { if (n) dive(n - 1), deep++; else longjmp(place, 7); }
__attribute__((noinline)) static int there_and_back(int a) {
    volatile int kept = a * 3;
    int r = _setjmp3(place, 0);
    if (r == 7) return kept + r;
    dive(5);
    return -1;
}
static u32 lock[6], total, slot;
static void *go, *said;
static u32 __stdcall worker(void *arg) {
    TlsSetValue(slot, arg);
    WaitForSingleObject(go, ~0u);
    for (int i = 0; i < 2000; i++) {
        EnterCriticalSection(lock);
        u32 was = total;
        if (i % 500 == 0) Sleep(0);
        total = was + 1;
        LeaveCriticalSection(lock);
    }
    SetEvent(said);
    return TlsGetValue(slot) == arg ? 40 + (u32)arg : 0;
}
int _fltused;
int __stdcall start(void) {
    char b[300], c[300];
    u32 n;
    // text
    sprintf(b, "%5d|%-5s|%05.2f|%x|%X|%c|%%|%.3s|%u|%+d|%e|%g", -42, "ab", 3.14159, 255, 255, 'q', "candle", 4000000000u, 7, 12345.678, 0.0001);
    check(!strcmp(b, "  -42|ab   |03.14|ff|FF|q|%|can|4000000000|+7|1.234568e+04|0.0001") || (printf("%s\n", b), 0));
    check(_snprintf(b, 4, "%s", "garlic") == -1 && !memcmp(b, "garl", 4));
    int x, y; float f; char w[20];
    check(sscanf("12 0x1f 2.5 lace;", "%d %x %f %[a-z]", &x, &y, &f, w) == 4 && x == 12 && y == 31 && f == 2.5f && !strcmp(w, "lace"));
    char list[] = "one, two,,three";
    check(!strcmp(strtok(list, ", "), "one") && !strcmp(strtok(0, ", "), "two") && !strcmp(strtok(0, ", "), "three") && !strtok(0, ", "));
    check(atof("  2.5e3x") == 2500 && pow(2, 0.5) > 1.4142 && pow(2, 0.5) < 1.4143 && !strcmp(_itoa(-255, b, 10), "-255") && !strcmp(_itoa(255, b, 16), "ff"));
    check(fprintf(&_iob[2], "%s", "") == 0 && _pctype['A'] == 0x181 && _pctype['z'] == 0x102 && !strcmp(_acmdln, "game.exe"));
    srand(1);
    check(rand() == 41 && rand() == 18467 && rand() == 6334);
    check(MulDiv(7, 3, 2) == 11 && MulDiv(-7, 3, 2) == -11 && !lstrcmpiA("VelVet", "vELvET"));
    char *names[] = {"velvet", "bat", "candle", "lace"}; int numbers[] = {9, -3, 7, 0, 7, 2}, seven = 7;
    qsort(names, 4, 4, by_name), qsort(numbers, 6, 4, by_value);
    check(!strcmp(names[0], "bat") && !strcmp(names[3], "velvet") && numbers[0] == -3 && numbers[5] == 9 && *(int *)bsearch(&seven, numbers, 6, 4, by_value) == 7);
    _splitpath("C:\\dir\\sub\\file.ext", b, c, b + 10, b + 50);
    check(!strcmp(b, "C:") && !strcmp(c, "\\dir\\sub\\") && !strcmp(b + 10, "file") && !strcmp(b + 50, ".ext"));
    for (x = 0; x < 4; x++) check(back(x) == x);
    check(there_and_back(5) == 22 && !deep && there_and_back(1) == 10);
    check(from_one(1) == 10 && from_one(2) == 20);
    // memory
    char *p = malloc(10);
    for (int i = 0; i < 10; i++) p[i] = (char)i;
    p = realloc(p, 100000);
    check(p[9] == 9 && VirtualAlloc(0, 70000, 0x3000, 4) && !((u32)VirtualAlloc(0, 70000, 0x3000, 4) & 0xffff));
    free(p);
    // files, whatever the capitals
    check(CreateDirectoryA("Saves", 0) && SetCurrentDirectoryA("saves") && GetCurrentDirectoryA(300, b) && b[1] == ':');
    void *h = CreateFileA("Game1.SAV", 0xC0000000, 0, 0, 2, 0x80, 0);
    check(h != (void *)-1 && WriteFile(h, "moonlight", 9, &n, 0) && n == 9 && SetFilePointer(h, -5, 0, 1) == 4 && ReadFile(h, b, 50, &n, 0) && n == 5 && !memcmp(b, "light", 5) && GetFileSize(h, 0) == 9);
    void *m = CreateFileMappingA(h, 0, 2, 0, 0, 0), *v = MapViewOfFile(m, 4, 0, 0, 0);
    check(v && !memcmp(v, "moon", 4) && UnmapViewOfFile(v) && CloseHandle(m) && CloseHandle(h));
    h = CreateFileA("..\\SAVES\\game1.sav", 0x80000000, 1, 0, 3, 0, 0);
    check(h != (void *)-1 && CloseHandle(h) && CreateFileA("nothing.here", 0x80000000, 1, 0, 3, 0, 0) == (void *)-1 && GetLastError() == 2);
    void *t = fopen("notes.txt", "w");
    fprintf(t, "[Night]\nmoon = full\nbats=13\n");
    fclose(t), t = fopen("notes.txt", "rb");
    fseek(t, 0, 2);
    check(ftell(t) == 31); // two characters at the end of a line
    fclose(t), t = fopen("NOTES.TXT", "r");
    check(fgets(b, 300, t) && !strcmp(b, "[Night]\n") && fread(b, 1, 300, t) == 20 && feof(t) && !fclose(t));
    check(GetPrivateProfileStringA("night", "Moon", "", b, 300, ".\\notes.txt") == 4 && !strcmp(b, "full") && GetPrivateProfileStringA("night", "sun", "never", b, 300, ".\\notes.txt") == 5);
    char found[320];
    h = FindFirstFileA("*.*", found);
    check(h != (void *)-1);
    for (n = 1; FindNextFileA(h, found); n++) {}
    check(n >= 2 && FindClose(h) && FindFirstFileA("*.xyz", found) == (void *)-1);
    check(DeleteFileA("game1.sav") && !remove("notes.txt") && SetCurrentDirectoryA("..") && RemoveDirectoryA("SAVES"));
    // threads
    void *th[4];
    InitializeCriticalSection(lock), slot = TlsAlloc(), go = CreateEventA(0, 1, 0, 0), said = CreateEventA(0, 0, 0, 0);
    for (int i = 0; i < 4; i++) th[i] = CreateThread(0, 0, worker, (void *)(i + 1), 0, &n);
    check(WaitForSingleObject(said, 20) == 258);
    SetEvent(go);
    check(WaitForMultipleObjects(4, th, 1, 10000) == 0 && total == 8000 && GetExitCodeThread(th[2], &n) && n == 43 && WaitForSingleObject(said, 0) == 0);
    n = GetTickCount(), Sleep(30);
    check(GetTickCount() - n >= 29 && GetTickCount() - n < 200);
    // what is not there
    void *k;
    check(!LoadLibraryA("glide9x.dll") && RegOpenKeyExA((void *)0x80000002, "Software\\Nobody", 0, 1, &k) && GetModuleHandleA(0) && GetModuleHandleA("kernel32") && GetProcAddress(GetModuleHandleA("KERNEL32.DLL"), "Sleep") && !GetProcAddress(GetModuleHandleA("kernel32"), "NobodyWroteThis"));
    printf("%d right, %d wrong\n", done, wrong);
    ExitProcess(wrong);
    return 0;
}
