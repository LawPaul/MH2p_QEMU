/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "qemu/osdep.h"

typedef struct {
    void *opaque;
    int32_t (*read)(void *opaque, uint32_t address, uint8_t *data, size_t size);
    int32_t (*write)(void *opaque, uint32_t address,
                     const uint8_t *data, size_t size);
} TestMemory;

typedef struct {
    TestMemory memory;
    uint32_t pc;
    uint64_t cycles;
} TestDSP;

uint32_t c64xemu_backend_abi_version(void);
void *c64xemu_backend_create(uint32_t pc, TestMemory memory);
void c64xemu_backend_destroy(void *backend);
int32_t c64xemu_backend_step(void *backend, uint32_t cycles);
int32_t c64xemu_backend_event(void *backend, uint32_t event);
uint32_t c64xemu_backend_pc(const void *backend);
uint64_t c64xemu_backend_cycles(const void *backend);
int32_t c64xemu_backend_snapshot(const void *backend, uint32_t *values,
                                 size_t count);
int32_t c64xemu_backend_cached_bytes(const void *backend, uint32_t address,
                                     uint8_t *data, size_t count);
const char *c64xemu_backend_error(const void *backend);

static bool first_step = true;

uint32_t c64xemu_backend_abi_version(void)
{
    return 4;
}

void *c64xemu_backend_create(uint32_t pc, TestMemory memory)
{
    TestDSP *s = g_new0(TestDSP, 1);

    s->pc = pc;
    s->memory = memory;
    return s;
}

void c64xemu_backend_destroy(void *backend)
{
    g_free(backend);
}

int32_t c64xemu_backend_step(void *backend, uint32_t cycles)
{
    TestDSP *s = backend;

    s->cycles += cycles;
    if (g_getenv("MH2P_TEST_DSP_SLOW_STEP")) {
        g_usleep(100 * 1000);
        return 0;
    }
    if (first_step) {
        uint8_t marker[4] = { 1, 0, 0, 0 };
        bool reset_seen = false;

        first_step = false;
        if (s->memory.write(s->memory.opaque, 0x88010000, marker, 4)) {
            return -1;
        }
        for (unsigned i = 0; i < 2000; i++) {
            if (s->memory.read(s->memory.opaque, 0x88010000, marker, 4)) {
                reset_seen = true;
                break;
            }
            g_usleep(1000);
        }
        if (!reset_seen) {
            return -1;
        }
        g_usleep(G_USEC_PER_SEC);
    }
    return 0;
}

int32_t c64xemu_backend_event(void *backend, uint32_t event)
{
    return 0;
}

uint32_t c64xemu_backend_pc(const void *backend)
{
    return ((const TestDSP *)backend)->pc;
}

uint64_t c64xemu_backend_cycles(const void *backend)
{
    return ((const TestDSP *)backend)->cycles;
}

int32_t c64xemu_backend_snapshot(const void *backend, uint32_t *values,
                                 size_t count)
{
    memset(values, 0, count * sizeof(*values));
    return 0;
}

int32_t c64xemu_backend_cached_bytes(const void *backend, uint32_t address,
                                     uint8_t *data, size_t count)
{
    return 1;
}

const char *c64xemu_backend_error(const void *backend)
{
    return "test backend error";
}
