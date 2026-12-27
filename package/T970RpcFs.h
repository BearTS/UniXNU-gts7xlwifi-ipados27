/* SPDX-License-Identifier: APSL-2.0 */
/* The files the sensor hub reads and writes over FastRPC (apps_std), served from memory.
 * The method numbers and argument layouts follow NamiOS xnu/src/bsd/dev/nami/qcom/nami_adsp.c (APSL-2.0). */
#ifndef T970_RPC_FS_H
#define T970_RPC_FS_H
#include <stddef.h>
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
#define T970_RPCFS_NODES 640u
#define T970_RPCFS_PATH 160u
#define T970_RPCFS_FILES 64u
#define T970_RPCFS_DIRS 16u
#define T970_RPCFS_MAX_FILE (4u << 20)
#define T970_RPCFS_REPLY (512u << 10)

typedef struct {
    char path[T970_RPCFS_PATH];
    uint8_t *data;
    uint32_t size, capacity;  /* capacity 0: data belongs to the pack and is copied on the first write */
    int64_t mtime;
    uint8_t used, dir;
} T970RpcNode;
typedef struct {
    void *(*alloc)(size_t);
    void (*release)(void *, size_t);
    void (*log)(const char *what, const char *name, uint32_t value);
    T970RpcNode node[T970_RPCFS_NODES];
    struct {int32_t node; uint32_t at; uint8_t read, write, append, eof;} file[T970_RPCFS_FILES];
    struct {char path[T970_RPCFS_PATH]; uint32_t next; uint8_t used;} dir[T970_RPCFS_DIRS];
    uint8_t *reply;  /* T970_RPCFS_REPLY bytes, owned by the caller */
    uint32_t calls, errors, opens, reads, writes, missing;
} T970RpcFs;

/* Reads the pack made by scripts/make-sensor-pack.py; the pack must stay in memory. Returns the number of entries or -1. */
int t970_rpcfs_load(T970RpcFs *fs, const uint8_t *pack, size_t length);
/* Serves one request from the hub. The answer goes to fs->reply; returns the result code for the hub. */
uint32_t t970_rpcfs_request(T970RpcFs *fs, uint32_t handle, uint32_t scalars, const uint8_t *raw, uint32_t length, uint32_t *out_length);
#ifdef __cplusplus
}
#endif
#endif
