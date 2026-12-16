package io.github.andreyfdfd.musiclocal.playback

import io.github.andreyfdfd.musiclocal.storage.ListeningSession
import org.junit.Assert.*
import org.junit.Test

class ListeningTrackerTest {
    @Test fun pausedRestoreAndDuplicateStopsDoNotCount() {
        val tracker = ListeningTracker()
        assertNull(tracker.checkpoint(900, finished = true))
        val session = ListeningSession("listen", "content://track/1", null, "Title", null, 10_000, 0)
        tracker.begin(session, 1000)
        val checkpoint = checkNotNull(tracker.checkpoint(2000, finished = false))
        val finished = checkNotNull(tracker.checkpoint(3500, finished = true))
        assertEquals(checkpoint.id, finished.id)
        assertEquals(2500L, finished.listenedMs)
        assertEquals(12_500L, finished.endedAtMs)
        assertNull(tracker.checkpoint(3600, finished = true))
        assertNull(ListeningTracker().checkpoint(4500, finished = false))
    }
}
