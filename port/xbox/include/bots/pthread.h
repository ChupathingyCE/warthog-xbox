/*
PTHREAD.H (the bots')

What the multiplayer bots (the game's mpbots.c, --xbox-bots) use of POSIX
threads, on a console that runs their path searches in the tick: no thread
is made (pthread_create fails, so mpbots_helper_start runs every search in
the tick, as with HALO_MPBOT_THREAD=0 on the desktop), and with one thread
the locks have nothing to wait for.
*/

#ifndef __HALO_XBOX_BOTS_PTHREAD_H
#define __HALO_XBOX_BOTS_PTHREAD_H

typedef unsigned long pthread_t;
typedef int pthread_attr_t;
typedef int pthread_mutex_t;
typedef int pthread_cond_t;

#define PTHREAD_MUTEX_INITIALIZER 0
#define PTHREAD_COND_INITIALIZER 0

static __inline int pthread_mutex_lock(pthread_mutex_t *mutex) { (void)mutex; return 0; }
static __inline int pthread_mutex_unlock(pthread_mutex_t *mutex) { (void)mutex; return 0; }
static __inline int pthread_cond_wait(pthread_cond_t *wake, pthread_mutex_t *mutex) { (void)wake; (void)mutex; return 0; }
static __inline int pthread_cond_signal(pthread_cond_t *wake) { (void)wake; return 0; }
static __inline int pthread_attr_init(pthread_attr_t *attributes) { *attributes = 0; return 0; }
static __inline int pthread_attr_destroy(pthread_attr_t *attributes) { (void)attributes; return 0; }
static __inline int pthread_attr_setstacksize(pthread_attr_t *attributes, unsigned long size)
{
	(void)attributes;
	(void)size;
	return 0;
}
/* (never made: the searches run in the tick) */
static __inline int pthread_create(pthread_t *thread, const pthread_attr_t *attributes, void *(*start)(void *),
	void *argument)
{
	(void)thread;
	(void)attributes;
	(void)start;
	(void)argument;
	return 1;
}

#endif
