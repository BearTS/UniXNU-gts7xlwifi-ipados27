// SPDX-License-Identifier: APSL-2.0
// See T970RpcFs.h. Everything the hub sends is checked against the buffer it came in; nothing here touches iPadOS's own files.
#include "T970RpcFs.h"
#include <string.h>

enum {ErrNoEntry = 2, ErrAccess = 13, ErrExists = 17, ErrInvalid = 22, ErrNoSpace = 28, ErrNotEmpty = 66,
      AeeNoMemory = 2, AeeBadParm = 14, AeeUnsupported = 20, AeeTooSmall = 38, AeeNoSuch = 39, AeeNoHandles = 45};
enum {kHandle = 0x100, kMaxArgs = 8};
typedef struct {const uint8_t *p; uint32_t n;} Slice;

static uint32_t rd32(const void *p) {uint32_t v; memcpy(&v, p, 4); return v;}
static uint64_t rd64(const void *p) {uint64_t v; memcpy(&v, p, 8); return v;}
static void note(T970RpcFs *fs, const char *what, const char *name, uint32_t value) {if (fs->log) fs->log(what, name, value);}
static const char *text(const Slice *s) {return s->n && s->p && s->p[s->n - 1] == 0 && strlen((const char *)s->p) == s->n - 1 ? (const char *)s->p : 0;}

// Collapses "//", "." and "..", then maps the two names Android has for each of the vendor and persist trees to one.
static int canonical(const char *in, char *out)
{
    char c[T970_RPCFS_PATH];
    size_t n = 0;
    if (!in || *in != '/') return -1;
    while (*in) {
        while (*in == '/') in++;
        const char *s = in;
        while (*in && *in != '/') in++;
        const size_t len = (size_t)(in - s);
        if (!len || (len == 1 && s[0] == '.')) continue;
        if (len == 2 && s[0] == '.' && s[1] == '.') {
            while (n && c[n - 1] != '/') n--;
            if (n) n--;
            continue;
        }
        if (n + len + 2 > sizeof c) return -1;
        c[n++] = '/';
        memcpy(c + n, s, len);
        n += len;
    }
    c[n] = 0;
    const char *head = "", *rest = c;
    if (!strncmp(c, "/system/vendor", 14) && (c[14] == '/' || !c[14])) rest = c + 7;
    else if (!strncmp(c, "/persist", 8) && (c[8] == '/' || !c[8])) head = "/mnt/vendor";
    if (strlen(head) + strlen(rest) + 1 > T970_RPCFS_PATH) return -1;
    memcpy(out, head, strlen(head));
    memcpy(out + strlen(head), rest, strlen(rest) + 1);
    return 0;
}
static int find(const T970RpcFs *fs, const char *path)
{
    for (unsigned i = 0; i < T970_RPCFS_NODES; ++i)
        if (fs->node[i].used && !strcmp(fs->node[i].path, path)) return (int)i;
    return -1;
}
static int parent_ok(const T970RpcFs *fs, const char *path)
{
    char up[T970_RPCFS_PATH];
    size_t n = strlen(path);
    while (n && path[n - 1] != '/') n--;
    if (n <= 1) return 1;
    memcpy(up, path, n - 1);
    up[n - 1] = 0;
    const int i = find(fs, up);
    return i >= 0 && fs->node[i].dir;
}
static int add(T970RpcFs *fs, const char *path, int dir, int64_t mtime)
{
    for (unsigned i = 0; i < T970_RPCFS_NODES; ++i) {
        T970RpcNode *k = &fs->node[i];
        if (k->used) continue;
        memset(k, 0, sizeof *k);
        memcpy(k->path, path, strlen(path) + 1);
        k->used = 1; k->dir = dir != 0; k->mtime = mtime;
        return (int)i;
    }
    return -1;
}
static void drop(T970RpcFs *fs, int i)
{
    T970RpcNode *k = &fs->node[i];
    if (k->capacity) fs->release(k->data, k->capacity);
    memset(k, 0, sizeof *k);
    for (unsigned f = 0; f < T970_RPCFS_FILES; ++f) if (fs->file[f].node == i) fs->file[f].node = -1;
}
static int grow(T970RpcFs *fs, T970RpcNode *k, uint32_t need)
{
    if (need <= k->capacity) return 0;
    if (need > T970_RPCFS_MAX_FILE) return -1;
    uint32_t cap = k->capacity ? k->capacity : 1024;
    while (cap < need || cap < k->size) cap *= 2;
    uint8_t *to = fs->alloc(cap);
    if (!to) return -1;
    if (k->size) memcpy(to, k->data, k->size);
    memset(to + k->size, 0, cap - k->size);
    if (k->capacity) fs->release(k->data, k->capacity);
    k->data = to;
    k->capacity = cap;
    return 0;
}

// Pack: "T970RFS1", u32 count, then per entry u16 path length, u16 directory, u32 size, s64 mtime, path, data, padded to 8.
int t970_rpcfs_load(T970RpcFs *fs, const uint8_t *pack, size_t length)
{
    for (unsigned f = 0; f < T970_RPCFS_FILES; ++f) fs->file[f].node = -1;
    if (length < 16 || memcmp(pack, "T970RFS1", 8)) return -1;
    const uint32_t count = rd32(pack + 8);
    size_t at = 16;
    for (uint32_t i = 0; i < count; ++i) {
        if (length - at < 16) return -1;
        const uint32_t names = rd32(pack + at), size = rd32(pack + at + 4), plen = names & 0xffff;
        const int64_t mtime = (int64_t)rd64(pack + at + 8);
        at += 16;
        if (!plen || plen >= T970_RPCFS_PATH || length - at < plen || length - at - plen < size) return -1;
        char path[T970_RPCFS_PATH];
        memcpy(path, pack + at, plen);
        path[plen] = 0;
        const int k = add(fs, path, (int)(names >> 16), mtime);
        if (k < 0) return -1;
        fs->node[k].data = (uint8_t *)(uintptr_t)(pack + at + plen);
        fs->node[k].size = size;
        at = (at + plen + size + 7) & ~(size_t)7;
        if (at > length) at = length;
    }
    return (int)count;
}

// One output argument: u32 length, then the bytes at the next multiple of 8.
static int put(T970RpcFs *fs, uint32_t *at, const void *data, uint32_t n)
{
    uint32_t a = *at;
    if (n > T970_RPCFS_REPLY - 16 || a > T970_RPCFS_REPLY - 16 - n) return -1;
    memcpy(fs->reply + a, &n, 4);
    a += 4;
    if (n) {
        while (a & 7) fs->reply[a++] = 0;
        if (data) memcpy(fs->reply + a, data, n); else memset(fs->reply + a, 0, n);
        a += n;
    }
    *at = a;
    return 0;
}
static uint32_t put1(T970RpcFs *fs, uint32_t *at, const void *data, uint32_t n) {return put(fs, at, data, n) ? AeeNoMemory : 0;}

static uint32_t open_file(T970RpcFs *fs, const char *name, const char *mode, uint32_t *handle)
{
    char path[T970_RPCFS_PATH];
    const int plus = strchr(mode, '+') != 0, m = mode[0];
    if (m != 'r' && m != 'w' && m != 'a') return AeeBadParm;
    if (canonical(name, path)) return ErrNoEntry;
    int k = find(fs, path);
    if (k >= 0 && fs->node[k].dir) return 21;
    if (k < 0) {
        if (m == 'r') {fs->missing++; note(fs, "missing", name, 0); return ErrNoEntry;}
        if (!parent_ok(fs, path)) return ErrNoEntry;
        if ((k = add(fs, path, 0, 1640995200)) < 0) return ErrNoSpace;
    }
    for (unsigned f = 0; f < T970_RPCFS_FILES; ++f) {
        if (fs->file[f].node >= 0) continue;
        fs->file[f].node = k; fs->file[f].at = 0; fs->file[f].eof = 0;
        fs->file[f].read = m == 'r' || plus;
        fs->file[f].write = m != 'r' || plus;
        fs->file[f].append = m == 'a';
        if (m == 'w') fs->node[k].size = 0;
        fs->opens++;
        *handle = kHandle + f;
        return 0;
    }
    return AeeNoHandles;
}
static int file_of(const T970RpcFs *fs, uint32_t h)
{
    return h >= kHandle && h < kHandle + T970_RPCFS_FILES && fs->file[h - kHandle].node >= 0 ? (int)(h - kHandle) : -1;
}

static uint32_t apps_std(T970RpcFs *fs, uint32_t method, const uint8_t *prim, uint32_t pn, const Slice *in, unsigned ni, unsigned no, uint32_t *out)
{
    static const char *const dirs[] = {"/vendor/dsp/sdsp", "/vendor/lib/rfsa/adsp", "/vendor/dsp", 0};
    char path[T970_RPCFS_PATH], other[T970_RPCFS_PATH];
    uint32_t h = 0, rc;
    int f = pn >= 4 ? file_of(fs, rd32(prim)) : -1;
    T970RpcNode *k = f >= 0 ? &fs->node[fs->file[f].node] : 0;
#define WANT(i, o, bytes) if (ni != (i) || no != (o) || pn < (bytes)) return AeeBadParm
#define WANT_FILE(i, o, bytes) WANT(i, o, bytes); if (!k) return AeeBadParm
    switch (method) {
    case 0: case 1: {  // fopen(name, mode), freopen(handle, name, mode)
        WANT(3, 1, method ? 12u : 8u);
        const char *name = text(&in[1]), *mode = text(&in[2]);
        if (!name || !mode) return AeeBadParm;
        if (method && f >= 0) fs->file[f].node = -1;
        rc = open_file(fs, name, mode, &h);
        return rc ? rc : put1(fs, out, &h, 4);
    }
    case 2: case 23: WANT_FILE(1, 0, 4); return 0;  // fflush, fsync
    case 3: WANT_FILE(1, 0, 4); fs->file[f].node = -1; return 0;
    case 4: {  // fread(handle, capacity) -> {read, eof}, buffer
        WANT_FILE(1, 2, 8);
        const uint32_t cap = rd32(prim + 4), at = fs->file[f].at;
        if (!fs->file[f].read || cap > T970_RPCFS_REPLY - 64) return AeeBadParm;
        const uint32_t left = at < k->size ? k->size - at : 0, n = left < cap ? left : cap;
        const uint32_t head[2] = {n, n < cap};
        if (put(fs, out, head, 8) || put(fs, out, 0, cap)) return AeeNoMemory;
        if (n) memcpy(fs->reply + *out - cap, k->data + at, n);
        fs->file[f].at = at + n;
        fs->file[f].eof = n < cap;
        fs->reads++;
        return 0;
    }
    case 5: {  // fwrite(handle, buffer) -> {written, eof}
        WANT_FILE(2, 1, 8);
        const uint32_t n = in[1].n;
        uint32_t at = fs->file[f].append ? k->size : fs->file[f].at;
        if (!fs->file[f].write || n != rd32(prim + 4)) return AeeBadParm;
        if (n > T970_RPCFS_MAX_FILE || at > T970_RPCFS_MAX_FILE - n || grow(fs, k, at + n)) return ErrNoSpace;
        if (at > k->size) memset(k->data + k->size, 0, at - k->size);
        if (n) memcpy(k->data + at, in[1].p, n);
        at += n;
        if (at > k->size) k->size = at;
        fs->file[f].at = at;
        fs->writes++;
        const uint32_t head[2] = {n, 0};
        return put1(fs, out, head, 8);
    }
    case 8: WANT_FILE(1, 1, 4); return put1(fs, out, &fs->file[f].at, 4);
    case 9: {  // fseek(handle, offset, whence)
        WANT_FILE(1, 0, 12);
        const uint32_t whence = rd32(prim + 8);
        const int64_t base = whence == 0 ? 0 : whence == 1 ? fs->file[f].at : k->size, to = base + (int32_t)rd32(prim + 4);
        if (whence > 2 || to < 0 || to > T970_RPCFS_MAX_FILE) return ErrInvalid;
        fs->file[f].at = (uint32_t)to;
        fs->file[f].eof = 0;
        return 0;
    }
    case 10: {WANT_FILE(1, 1, 4); const uint64_t size = k->size; return put1(fs, out, &size, 8);}
    case 11: WANT_FILE(1, 0, 4); fs->file[f].at = 0; fs->file[f].eof = 0; return 0;
    case 12: {WANT_FILE(1, 1, 4); const uint32_t eof = fs->file[f].eof; return put1(fs, out, &eof, 4);}
    case 15: WANT(2, 0, 4); if (text(&in[1])) note(fs, "says", text(&in[1]), 0); return 0;
    case 16: {  // getenv(name) -> length, value
        WANT(2, 2, 8);
        static const char value[] = "/vendor/dsp/sdsp;/vendor/lib/rfsa/adsp;/vendor/dsp";
        const char *name = text(&in[1]);
        const uint32_t cap = rd32(prim + 4), n = sizeof value;
        if (!name) return AeeBadParm;
        if (strcmp(name, "ADSP_LIBRARY_PATH") && strcmp(name, "DSP_LIBRARY_PATH")) return AeeNoSuch;
        if (cap < n) return AeeTooSmall;
        if (put(fs, out, &n, 4) || put(fs, out, 0, cap)) return AeeNoMemory;
        memcpy(fs->reply + *out - cap, value, n);
        return 0;
    }
    case 19: {  // fopen_with_env(variable, delimiter, name, mode)
        WANT(5, 1, 16);
        const char *name = text(&in[3]), *mode = text(&in[4]);
        if (!name || !mode) return AeeBadParm;
        if (name[0] == '/') rc = open_file(fs, name, mode, &h);
        else {
            rc = ErrNoEntry;
            for (unsigned i = 0; rc && dirs[i]; ++i) {
                const size_t a = strlen(dirs[i]), b = strlen(name);
                if (a + b + 2 > sizeof other) return AeeBadParm;
                memcpy(other, dirs[i], a); other[a] = '/'; memcpy(other + a + 1, name, b + 1);
                rc = open_file(fs, other, mode, &h);
            }
        }
        return rc ? rc : put1(fs, out, &h, 4);
    }
    case 22: {  // fileExists(name) -> u8
        WANT(2, 1, 4);
        const char *name = text(&in[1]);
        if (!name) return AeeBadParm;
        const uint8_t yes = !canonical(name, path) && find(fs, path) >= 0;
        return put1(fs, out, &yes, 1);
    }
    case 24: case 30: {  // fremove, rmdir
        WANT(2, 0, 4);
        const char *name = text(&in[1]);
        if (!name) return AeeBadParm;
        const int i = canonical(name, path) ? -1 : find(fs, path);
        if (i < 0) return ErrNoEntry;
        if (fs->node[i].dir != (method == 30)) return ErrInvalid;
        if (method == 30) {
            const size_t n = strlen(path);
            for (unsigned j = 0; j < T970_RPCFS_NODES; ++j)
                if (fs->node[j].used && !strncmp(fs->node[j].path, path, n) && fs->node[j].path[n] == '/') return ErrNotEmpty;
        }
        drop(fs, i);
        return 0;
    }
    case 26: {  // opendir(name) -> u64
        WANT(2, 1, 4);
        const char *name = text(&in[1]);
        if (!name) return AeeBadParm;
        const int i = canonical(name, path) ? -1 : find(fs, path);
        if (i < 0 || !fs->node[i].dir) {fs->missing++; note(fs, "no directory", name, 0); return ErrNoEntry;}
        for (unsigned d = 0; d < T970_RPCFS_DIRS; ++d) {
            if (fs->dir[d].used) continue;
            fs->dir[d].used = 1; fs->dir[d].next = 0;
            memcpy(fs->dir[d].path, path, strlen(path) + 1);
            const uint64_t handle = kHandle + d;
            return put1(fs, out, &handle, 8);
        }
        return AeeNoHandles;
    }
    case 27: case 28: {  // closedir, readdir -> {inode, name[256], eof}
        WANT(1, method == 28 ? 1u : 0u, 8);
        const uint64_t handle = rd64(prim);
        if (handle < kHandle || handle >= kHandle + T970_RPCFS_DIRS || !fs->dir[handle - kHandle].used) return AeeBadParm;
        const unsigned d = (unsigned)(handle - kHandle);
        if (method == 27) {fs->dir[d].used = 0; return 0;}
        struct {uint32_t inode; char name[256]; uint32_t eof;} entry;
        memset(&entry, 0, sizeof entry);
        entry.eof = 1;
        const size_t n = strlen(fs->dir[d].path);
        while (entry.eof && fs->dir[d].next < T970_RPCFS_NODES) {
            const unsigned j = fs->dir[d].next++;
            const char *p = fs->node[j].path;
            if (!fs->node[j].used || strncmp(p, fs->dir[d].path, n) || p[n] != '/' || strchr(p + n + 1, '/')) continue;
            entry.inode = j + 1;
            memcpy(entry.name, p + n + 1, strlen(p + n + 1) + 1);
            entry.eof = 0;
        }
        return put1(fs, out, &entry, sizeof entry);
    }
    case 29: {  // mkdir(name, mode)
        WANT(2, 0, 8);
        const char *name = text(&in[1]);
        if (!name || canonical(name, path)) return AeeBadParm;
        const int i = find(fs, path);
        if (i >= 0) return fs->node[i].dir ? 0 : ErrExists;
        if (!parent_ok(fs, path)) return ErrNoEntry;
        return add(fs, path, 1, 1640995200) < 0 ? ErrNoSpace : 0;
    }
    case 31: {  // stat(name) -> 96 bytes
        WANT(2, 1, 4);
        const char *name = text(&in[1]);
        if (!name) return AeeBadParm;
        const int i = canonical(name, path) ? -1 : find(fs, path);
        if (i < 0) {fs->missing++; note(fs, "no stat", name, 0); return ErrNoEntry;}
        struct {uint64_t tsz, dev, ino; uint32_t mode, nlink; uint64_t rdev, size; int64_t time[6];} st;
        _Static_assert(sizeof st == 96, "stat layout");
        memset(&st, 0, sizeof st);
        st.dev = 1; st.ino = (uint64_t)i + 1; st.nlink = 1; st.size = fs->node[i].size;
        st.mode = fs->node[i].dir ? 0040755u : 0100644u;
        st.time[0] = st.time[2] = st.time[4] = fs->node[i].mtime;
        return put1(fs, out, &st, sizeof st);
    }
    case 32: {  // ftrunc(handle, length)
        WANT_FILE(1, 0, 8);
        const uint32_t n = rd32(prim + 4);
        if (!fs->file[f].write) return AeeBadParm;
        if (grow(fs, k, n)) return ErrNoSpace;
        if (n > k->size) memset(k->data + k->size, 0, n - k->size);
        k->size = n;
        return 0;
    }
    case 33: {  // frename(from, to)
        WANT(3, 0, 8);
        const char *a = text(&in[1]), *b = text(&in[2]);
        if (!a || !b || canonical(a, path) || canonical(b, other)) return AeeBadParm;
        const int i = find(fs, path), j = find(fs, other);
        if (i < 0 || !parent_ok(fs, other)) return ErrNoEntry;
        if (fs->node[i].dir) return ErrInvalid;
        if (i == j) return 0;
        if (j >= 0) {if (fs->node[j].dir) return ErrExists; drop(fs, j);}
        memcpy(fs->node[i].path, other, strlen(other) + 1);
        return 0;
    }
    default:
        note(fs, "unknown method", "apps_std", method);
        return AeeUnsupported;
    }
}

static uint32_t local_control(T970RpcFs *fs, uint32_t method, const Slice *in, unsigned ni, unsigned no, uint32_t *out)
{
    if (method > 1) return AeeUnsupported;
    if (ni != (method ? 1u : 2u) || no != 2 || in[0].n < 8) return AeeBadParm;
    const uint32_t cap = rd32(in[0].p + 4);
    if (method) {const uint32_t zero = 0; return put(fs, out, &zero, 4) || put(fs, out, 0, cap) ? AeeNoMemory : 0;}
    const char *name = text(&in[1]);
    if (!name) return AeeBadParm;
    uint32_t result[2] = {0, 0};
    if (!strcmp(name, "apps_std")) result[0] = 1;
    else if (strcmp(name, "remotectl")) {note(fs, "unknown interface", name, 0); return (uint32_t)-5;}
    return put(fs, out, result, 8) || put(fs, out, 0, cap) ? AeeNoMemory : 0;
}

uint32_t t970_rpcfs_request(T970RpcFs *fs, uint32_t handle, uint32_t scalars, const uint8_t *raw, uint32_t length, uint32_t *out_length)
{
    const unsigned ni = (scalars >> 16) & 0xff, no = (scalars >> 8) & 0xff;
    uint32_t method = (scalars >> 24) & 31, rc = AeeBadParm;
    Slice in[kMaxArgs];
    uint32_t at = 0;
    *out_length = 0;
    fs->calls++;
    if ((scalars & 0xff) || ni > kMaxArgs || no > kMaxArgs) goto done;
    for (unsigned i = 0; i < ni; ++i) {
        if (length - at < 4) goto done;
        const uint32_t n = rd32(raw + at);
        at += 4;
        in[i].p = 0; in[i].n = n;
        if (!n) continue;
        if (length < ((at + 7) & ~7u)) goto done;
        at = (at + 7) & ~7u;
        if (n > length - at) goto done;
        in[i].p = raw + at;
        at += n;
    }
    const uint8_t *prim = ni ? in[0].p : 0;
    uint32_t pn = ni ? in[0].n : 0;
    if (method == 31) {  // methods past 30 carry their number in the first word
        if (pn < 4) goto done;
        method = rd32(prim);
        prim += 4; pn -= 4;
    }
    if (handle == 0) rc = local_control(fs, method, in, ni, no, out_length);
    else if (handle == 1) rc = apps_std(fs, method, prim, pn, in, ni, no, out_length);
    else {note(fs, "unknown handle", "", handle); rc = AeeUnsupported;}
done:
    if (rc) {
        *out_length = 0;
        if (rc != ErrNoEntry) {fs->errors++; note(fs, "failed", "method", method << 16 | (rc & 0xffff));}
    }
    return rc;
}
