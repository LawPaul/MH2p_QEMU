/* SPDX-License-Identifier: GPL-2.0-or-later */

#include "qemu/osdep.h"
#include "qemu/aio.h"
#include "qemu/timer.h"
#include "qemu/thread.h"
#include "qapi/error.h"
#include "system/cpu-timers.h"

static int64_t virtual_time;
static int main_notifications;

int64_t cpu_get_clock(void)
{
    return qatomic_read(&virtual_time);
}

static void notify(void *opaque, QEMUClockType type)
{
    int *count = opaque;

    g_assert_cmpint(type, ==, QEMU_CLOCK_VIRTUAL);
    qatomic_inc(count);
}

static void notify_main(void *opaque, QEMUClockType type)
{
    g_assert_null(opaque);
    g_assert_cmpint(type, ==, QEMU_CLOCK_VIRTUAL);
    qatomic_inc(&main_notifications);
}

static void fire(void *opaque)
{
    int *count = opaque;

    (*count)++;
}

static void test_deadlines(void)
{
    QEMUTimerListGroup due = {}, future = {}, empty = {};
    QEMUTimer due_timer, future_timer;
    int due_notifications = 0, future_notifications = 0, empty_notifications = 0;
    int due_fired = 0, future_fired = 0;

    timerlistgroup_init(&due, notify, &due_notifications);
    timerlistgroup_init(&future, notify, &future_notifications);
    timerlistgroup_init(&empty, notify, &empty_notifications);
    timer_init_full(&due_timer, &due, QEMU_CLOCK_VIRTUAL, SCALE_NS, 0,
                    fire, &due_fired);
    timer_init_full(&future_timer, &future, QEMU_CLOCK_VIRTUAL, SCALE_NS, 0,
                    fire, &future_fired);

    virtual_time = 100;
    timer_mod_ns(&due_timer, 100);
    timer_mod_ns(&future_timer, 200);
    due_notifications = future_notifications = empty_notifications = 0;
    main_notifications = 0;

    qemu_clock_notify_expired(QEMU_CLOCK_VIRTUAL);
    g_assert_cmpint(main_notifications, ==, 1);
    g_assert_cmpint(due_notifications, ==, 1);
    g_assert_cmpint(future_notifications, ==, 0);
    g_assert_cmpint(empty_notifications, ==, 0);
    g_assert_true(timerlist_run_timers(due.tl[QEMU_CLOCK_VIRTUAL]));
    g_assert_cmpint(due_fired, ==, 1);

    timer_mod_ns(&future_timer, 150);
    g_assert_cmpint(future_notifications, ==, 1);
    future_notifications = 0;
    qemu_clock_notify_expired(QEMU_CLOCK_VIRTUAL);
    g_assert_cmpint(future_notifications, ==, 0);

    qemu_clock_enable(QEMU_CLOCK_VIRTUAL, false);
    virtual_time = 200;
    future_notifications = 0;
    qemu_clock_notify_expired(QEMU_CLOCK_VIRTUAL);
    g_assert_cmpint(future_notifications, ==, 0);
    qemu_clock_enable(QEMU_CLOCK_VIRTUAL, true);
    g_assert_cmpint(future_notifications, ==, 1);
    g_assert_cmpint(due_notifications, ==, 2);
    due_notifications = 0;
    future_notifications = 0;

    qemu_clock_notify_expired(QEMU_CLOCK_VIRTUAL);
    g_assert_cmpint(due_notifications, ==, 0);
    g_assert_cmpint(future_notifications, ==, 1);
    g_assert_true(timerlist_run_timers(future.tl[QEMU_CLOCK_VIRTUAL]));
    g_assert_cmpint(future_fired, ==, 1);

    timerlistgroup_deinit(&due);
    timerlistgroup_deinit(&future);
    timerlistgroup_deinit(&empty);
}

typedef struct RearmState {
    QEMUTimer timer;
    int notifications;
} RearmState;

static void *rearm_thread(void *opaque)
{
    RearmState *state = opaque;
    int i;

    for (i = 0; i < 20000; i++) {
        timer_del(&state->timer);
        timer_mod_ns(&state->timer, 100);
    }
    return NULL;
}

static void test_concurrent_rearm(void)
{
    QEMUTimerListGroup group = {};
    RearmState state = {};
    QemuThread thread;
    int fired = 0;
    int i;

    virtual_time = 100;
    timerlistgroup_init(&group, notify, &state.notifications);
    timer_init_full(&state.timer, &group, QEMU_CLOCK_VIRTUAL, SCALE_NS, 0,
                    fire, &fired);
    qemu_thread_create(&thread, "timer-rearm", rearm_thread, &state,
                       QEMU_THREAD_JOINABLE);
    for (i = 0; i < 20000; i++) {
        qemu_clock_notify_expired(QEMU_CLOCK_VIRTUAL);
    }
    qemu_thread_join(&thread);

    g_assert_cmpint(qatomic_read(&state.notifications), >=, 20000);
    g_assert_true(timerlist_run_timers(group.tl[QEMU_CLOCK_VIRTUAL]));
    g_assert_cmpint(fired, ==, 1);
    timerlistgroup_deinit(&group);
}

typedef struct AioWakeState {
    AioContext *ctx;
    QemuSemaphore started;
    QemuSemaphore fired;
    int done;
} AioWakeState;

static void aio_timer_fired(void *opaque)
{
    AioWakeState *state = opaque;

    qatomic_set(&state->done, 1);
    qemu_sem_post(&state->fired);
}

static void *aio_poll_thread(void *opaque)
{
    AioWakeState *state = opaque;

    qemu_set_current_aio_context(state->ctx);
    qemu_sem_post(&state->started);
    while (!qatomic_read(&state->done)) {
        aio_poll(state->ctx, true);
    }
    return NULL;
}

static void test_aio_wakeup(void)
{
    AioWakeState state = {};
    QEMUTimer *timer;
    QemuThread thread;

    qatomic_set(&virtual_time, 100);
    state.ctx = aio_context_new(&error_fatal);
    qemu_sem_init(&state.started, 0);
    qemu_sem_init(&state.fired, 0);
    timer = aio_timer_new(state.ctx, QEMU_CLOCK_VIRTUAL, SCALE_NS,
                          aio_timer_fired, &state);
    timer_mod_ns(timer, 30 * NANOSECONDS_PER_SECOND);
    qemu_thread_create(&thread, "timer-aio", aio_poll_thread, &state,
                       QEMU_THREAD_JOINABLE);
    g_assert_cmpint(qemu_sem_timedwait(&state.started, 5000), ==, 0);
    g_assert_cmpint(qemu_sem_timedwait(&state.fired, 50), !=, 0);

    qatomic_set(&virtual_time, 30 * NANOSECONDS_PER_SECOND);
    qemu_clock_notify_expired(QEMU_CLOCK_VIRTUAL);
    g_assert_cmpint(qemu_sem_timedwait(&state.fired, 5000), ==, 0);
    qemu_thread_join(&thread);

    qatomic_set(&state.done, 0);
    qatomic_set(&virtual_time, 100);
    timer_mod_ns(timer, 30 * NANOSECONDS_PER_SECOND);
    qemu_thread_create(&thread, "timer-aio", aio_poll_thread, &state,
                       QEMU_THREAD_JOINABLE);
    g_assert_cmpint(qemu_sem_timedwait(&state.started, 5000), ==, 0);
    g_assert_cmpint(qemu_sem_timedwait(&state.fired, 50), !=, 0);
    timer_mod_ns(timer, 100);
    g_assert_cmpint(qemu_sem_timedwait(&state.fired, 5000), ==, 0);
    qemu_thread_join(&thread);

    timer_free(timer);
    aio_context_unref(state.ctx);
    qemu_sem_destroy(&state.started);
    qemu_sem_destroy(&state.fired);
}

int main(int argc, char **argv)
{
    g_test_init(&argc, &argv, NULL);
    qemu_init_clocks(notify_main);
    qemu_clock_enable(QEMU_CLOCK_VIRTUAL, true);
    g_test_add_func("/timer-notify/deadlines", test_deadlines);
    g_test_add_func("/timer-notify/concurrent-rearm", test_concurrent_rearm);
    g_test_add_func("/timer-notify/aio-wakeup", test_aio_wakeup);
    return g_test_run();
}
