package io.github.andreyfdfd.musiclocal.playback

import io.github.andreyfdfd.musiclocal.storage.ListeningSession

internal class ListeningTracker {
    private data class Active(val session: ListeningSession, val startedElapsed: Long)
    private var current: Active? = null
    val active: Boolean get() = current != null

    fun begin(session: ListeningSession, elapsed: Long) {
        if (current == null) current = Active(session, elapsed)
    }

    fun checkpoint(now: Long, finished: Boolean): ListeningSession? {
        val active = current ?: return null
        if (finished) current = null
        val elapsed = now - active.startedElapsed
        if (elapsed <= 0) return null
        return active.session.copy(
            listenedMs = elapsed,
            endedAtMs = (active.session.startedAtMs + elapsed).takeIf { finished },
        )
    }
}
