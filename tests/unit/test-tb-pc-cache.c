/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "qemu/osdep.h"
#include "qemu/thread.h"
#include "../../tcg/tb-pc-cache.h"

static void test_cache(void)
{
    TBPCCache cache = {};
    int a, b;

    g_assert_null(tb_pc_cache_get(&cache, 0));
    tb_pc_cache_put(&cache, 0, &a);
    g_assert_true(tb_pc_cache_get(&cache, 0) == &a);
    tb_pc_cache_put(&cache, 4096, &b);
    g_assert_null(tb_pc_cache_get(&cache, 0));
    g_assert_true(tb_pc_cache_get(&cache, 4096) == &b);
    tb_pc_cache_put(&cache, 0, &a);
    tb_pc_cache_put(&cache, 4, &b);
    g_assert_true(tb_pc_cache_get(&cache, 0) == &a);
    g_assert_true(tb_pc_cache_get(&cache, 4) == &b);
    tb_pc_cache_clear(&cache);
    g_assert_null(tb_pc_cache_get(&cache, 0));
    g_assert_null(tb_pc_cache_get(&cache, 4));
}

typedef struct CacheStress {
    TBPCCache cache;
    QemuMutex lock;
    int values[128];
} CacheStress;

static void *cache_stress_thread(void *opaque)
{
    CacheStress *stress = opaque;

    for (unsigned i = 0; i < 50000; i++) {
        unsigned index = i % ARRAY_SIZE(stress->values);
        uintptr_t pc = index * 4;

        qemu_mutex_lock(&stress->lock);
        if (!(i % 31)) {
            tb_pc_cache_clear(&stress->cache);
        }
        tb_pc_cache_put(&stress->cache, pc, &stress->values[index]);
        g_assert_true(tb_pc_cache_get(&stress->cache, pc) ==
                      &stress->values[index]);
        qemu_mutex_unlock(&stress->lock);
    }
    return NULL;
}

static void test_cache_threads(void)
{
    CacheStress stress = {};
    QemuThread threads[4];

    qemu_mutex_init(&stress.lock);
    for (unsigned i = 0; i < ARRAY_SIZE(threads); i++) {
        qemu_thread_create(&threads[i], "tb-pc-cache", cache_stress_thread,
                           &stress, QEMU_THREAD_JOINABLE);
    }
    for (unsigned i = 0; i < ARRAY_SIZE(threads); i++) {
        qemu_thread_join(&threads[i]);
    }
    qemu_mutex_destroy(&stress.lock);
}

int main(int argc, char **argv)
{
    g_test_init(&argc, &argv, NULL);
    g_test_add_func("/tb-pc-cache/collision-and-clear", test_cache);
    g_test_add_func("/tb-pc-cache/concurrent-locked", test_cache_threads);
    return g_test_run();
}
