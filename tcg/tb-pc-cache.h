/* SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef TCG_TB_PC_CACHE_H
#define TCG_TB_PC_CACHE_H

#define TB_PC_CACHE_SIZE 1024

typedef struct TBPCCacheEntry {
    uintptr_t pc;
    void *tb;
} TBPCCacheEntry;

typedef struct TBPCCache {
    TBPCCacheEntry entries[TB_PC_CACHE_SIZE];
} TBPCCache;

static inline void tb_pc_cache_clear(TBPCCache *cache)
{
    memset(cache, 0, sizeof(*cache));
}

static inline void *tb_pc_cache_get(TBPCCache *cache, uintptr_t pc)
{
    TBPCCacheEntry *entry = &cache->entries[(pc >> 2) % TB_PC_CACHE_SIZE];

    return entry->pc == pc ? entry->tb : NULL;
}

static inline void tb_pc_cache_put(TBPCCache *cache, uintptr_t pc, void *tb)
{
    TBPCCacheEntry *entry = &cache->entries[(pc >> 2) % TB_PC_CACHE_SIZE];

    entry->pc = pc;
    entry->tb = tb;
}

#endif
