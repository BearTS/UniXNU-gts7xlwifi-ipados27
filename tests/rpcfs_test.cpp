// Runs the hub's likely requests against the tablet's real files, then random bytes, under the address sanitizer.
#include "../package/T970RpcFs.h"
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>
#define CHECK(x) do {if (!(x)) {printf("FAIL line %d: %s\n", __LINE__, #x); exit(1);}} while (0)
typedef std::vector<uint8_t> B;
static T970RpcFs *fs;
static B out;
static void u32(B &b, uint32_t v) {b.insert(b.end(), (uint8_t *)&v, (uint8_t *)&v + 4);}
static uint32_t call(uint32_t m, std::vector<B> in, unsigned no, uint32_t h = 1) {
    uint32_t wire = m;
    if (m >= 31) {B p; u32(p, m); p.insert(p.end(), in[0].begin(), in[0].end()); in[0] = p; wire = 31;}
    B raw;
    for (auto &a : in) {u32(raw, (uint32_t)a.size()); if (a.size()) {while (raw.size() & 7) raw.push_back(0); raw.insert(raw.end(), a.begin(), a.end());}}
    uint32_t n = 0, rc = t970_rpcfs_request(fs, h, wire << 24 | (uint32_t)in.size() << 16 | no << 8, raw.data(), (uint32_t)raw.size(), &n);
    out.assign(fs->reply, fs->reply + n);
    return rc;
}
static B w(std::initializer_list<uint32_t> v) {B b; for (uint32_t x : v) u32(b, x); return b;}
static B s(const char *t) {return B((const uint8_t *)t, (const uint8_t *)t + strlen(t) + 1);}
static uint32_t at(size_t i) {uint32_t v; memcpy(&v, &out.at(i), 4); return v;}
static uint32_t len(const char *t) {return (uint32_t)strlen(t) + 1;}
static uint32_t opn(const char *p, const char *m, uint32_t &h) {uint32_t rc = call(0, {w({len(p), len(m)}), s(p), s(m)}, 1); if (!rc) h = at(8); return rc;}
static std::string slurp(const char *p) {
    uint32_t h; CHECK(!opn(p, "r", h)); std::string r;
    for (;;) {CHECK(!call(4, {w({h, 256})}, 2)); uint32_t n = at(8), eof = at(12); CHECK(at(16) == 256 && out.size() == 24 + 256); r.append((char *)&out[24], n); if (eof) break;}
    CHECK(!call(3, {w({h})}, 0)); return r;
}
int main(int c, char **v) {
    FILE *f = fopen(v[1], "rb"); B pack(4 << 20); pack.resize(fread(pack.data(), 1, pack.size(), f)); fclose(f); pack.shrink_to_fit();
    fs = (T970RpcFs *)calloc(1, sizeof *fs); fs->alloc = [](size_t n) {return malloc(n);}; fs->release = [](void *p, size_t) {free(p);};
    fs->reply = (uint8_t *)malloc(T970_RPCFS_REPLY);
    int n = t970_rpcfs_load(fs, pack.data(), pack.size()); CHECK(n > 200); printf("entries %d\n", n);
    CHECK(!call(0, {w({9, 256}), s("apps_std")}, 2, 0) && at(8) == 1);
    CHECK(slurp("/sys/devices/soc0/hw_platform") == "MTP\n" && slurp("/sys/class/sensors/ssc_core/ssc_hw_rev") == "6\n");
    CHECK(slurp("/vendor/etc/sensors/sns_reg_config").find("version=1") == 0);
    CHECK(slurp("/persist/sensors/registry/registry/lsm6dso_0_platform.orient") == slurp("/mnt/vendor/persist/sensors/registry/registry/lsm6dso_0_platform.orient"));
    const char *d = "/vendor/etc/sensors/config"; CHECK(!call(26, {w({len(d)}), s(d)}, 1)); B dh(out.begin() + 8, out.end()); CHECK(dh.size() == 8);
    int files = 0; for (;;) {CHECK(!call(28, {dh}, 1)); if (at(8 + 260)) break; files++; std::string p = std::string(d) + "/" + (char *)&out[12]; CHECK(slurp(p.c_str()).size() > 10);}
    printf("config files %d\n", files); CHECK(files == 52 || files > 40); CHECK(!call(27, {dh}, 0));
    const char *j = "/vendor/etc/sensors/config/kona_lsm6dso_0_0.json"; CHECK(!call(31, {w({len(j)}), s(j)}, 1));
    int64_t mt; memcpy(&mt, &out[8 + 64], 8); CHECK(out.size() == 104 && mt == 1640995200); uint64_t sz; memcpy(&sz, &out[8 + 40], 8); CHECK(sz == slurp(j).size());
    // how the hub saves a setting: write a temporary file, rename it over the old one
    const char *t = "/persist/sensors/registry/registry/tmp", *o = "/persist/sensors/registry/registry/lsm6dso_0"; uint32_t h;
    CHECK(!opn(t, "w", h)); CHECK(!call(5, {w({h, 5}), B{'h', 'e', 'l', 'l', 'o'}}, 1) && at(8) == 5); CHECK(!call(3, {w({h})}, 0));
    CHECK(!call(33, {w({len(t), len(o)}), s(t), s(o)}, 0)); CHECK(slurp(o) == "hello"); CHECK(opn(t, "r", h) == 2);
    CHECK(!opn(o, "a", h)); CHECK(!call(5, {w({h, 1}), B{'!'}}, 1)); CHECK(slurp(o) == "hello!");
    CHECK(opn("/persist/../../../etc/passwd", "r", h) == 2); CHECK(!call(24, {w({len(o)}), s(o)}, 0)); CHECK(opn(o, "r", h) == 2);
    const char *lib = "sns_bring_to_ear.so", *env = "ADSP_LIBRARY_PATH"; CHECK(!call(19, {w({len(env), 2, len(lib), 2}), s(env), s(";"), s(lib), s("r")}, 1));
    srand(1); B raw(512);
    for (int i = 0; i < 3000000; ++i) {
        for (int k = 0; k < 24; ++k) raw[k] = rand() % 3 ? 0 : (uint8_t)rand();
        raw[0] = rand() % 24; if (rand() & 1) {uint32_t x = 0x100 + rand() % 66; memcpy(&raw[8], &x, 4);}
        uint32_t nn, sc = (uint32_t)(rand() & 31) << 24 | (uint32_t)(rand() % 6) << 16 | (uint32_t)(rand() % 3) << 8;
        t970_rpcfs_request(fs, rand() & 1, sc, raw.data(), rand() % 200, &nn); CHECK(nn <= T970_RPCFS_REPLY);
    }
    printf("calls %u errors %u\nRPCFS_TEST_OK\n", fs->calls, fs->errors);
}
