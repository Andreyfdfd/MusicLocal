package io.github.andreyfdfd.musiclocal.storage

import androidx.room.Dao
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey
import androidx.room.Query
import androidx.room.Upsert
import io.github.andreyfdfd.musiclocal.library.LibraryTrack
import kotlinx.coroutines.flow.Flow
import io.github.andreyfdfd.musiclocal.recap.RecapRow
import io.github.andreyfdfd.musiclocal.recap.RecapIdentity

@Entity(tableName = "listening_sessions", indices = [Index("startedAtMs")])
internal data class ListeningSession(
    @PrimaryKey val id: String,
    val contentUri: String,
    val mediaId: String?,
    val title: String,
    val artist: String?,
    val startedAtMs: Long,
    val listenedMs: Long,
    val albumArtist: String? = null,
    val album: String? = null,
    val endedAtMs: Long? = null,
    val completed: Boolean? = null,
)

@Dao
internal interface ListeningHistory {
    @Upsert
    suspend fun save(session: ListeningSession)

    @Query("SELECT * FROM listening_sessions WHERE id = :id")
    suspend fun find(id: String): ListeningSession?

    @Query("SELECT * FROM listening_sessions WHERE mediaId IS NOT NULL ORDER BY startedAtMs, id")
    suspend fun portableSessions(): List<ListeningSession>

    @Query("""
        SELECT COALESCE(s.mediaId, s.contentUri) AS identity, s.title, s.artist,
            COALESCE(s.albumArtist, t.albumArtist) AS albumArtist, COALESCE(s.album, t.album) AS album,
            t.genre, s.startedAtMs, s.listenedMs
        FROM listening_sessions s
        LEFT JOIN tracks t ON t.contentUri = CASE WHEN s.mediaId IS NULL THEN s.contentUri ELSE
            (SELECT local.contentUri FROM tracks local WHERE local.portableMediaId = s.mediaId
                ORDER BY local.available DESC, local.contentUri LIMIT 1) END
        WHERE s.startedAtMs >= :start AND s.startedAtMs < :end AND s.listenedMs > 0
        ORDER BY s.startedAtMs, s.id
    """)
    suspend fun year(start: Long, end: Long): List<RecapRow>

    @Query("""
        SELECT DISTINCT COALESCE(mediaId, contentUri) AS identity, artist FROM listening_sessions
        WHERE startedAtMs > 0 AND startedAtMs < :start AND listenedMs > 0
    """)
    suspend fun earlier(start: Long): List<RecapIdentity>

    @Query("SELECT MIN(startedAtMs) FROM listening_sessions WHERE listenedMs > 0")
    suspend fun oldestDate(): Long?

    @Query("""
        WITH eligible AS (
            SELECT id, startedAtMs,
                CASE WHEN NULLIF(mediaId, '') IS NULL THEN 'uri:' || contentUri ELSE 'id:' || mediaId END AS identity
            FROM listening_sessions WHERE listenedMs > 0
        ), latest AS (
            SELECT identity, MAX(startedAtMs) AS newest FROM eligible GROUP BY identity
        ), selected AS (
            SELECT MAX(e.id) AS id, e.identity, e.startedAtMs FROM eligible e
            JOIN latest l ON e.identity = l.identity AND e.startedAtMs = l.newest
            GROUP BY e.identity, e.startedAtMs
            ORDER BY e.startedAtMs DESC, e.identity LIMIT :limit
        )
        SELECT latestSession.identity AS `key`, t.contentUri, s.mediaId, COALESCE(t.title, s.title) AS title,
               COALESCE(t.artist, s.artist) AS artist, COALESCE(t.album, s.album) AS album, t.durationMs, COALESCE(t.albumArtist, s.albumArtist) AS albumArtist,
               (f.mediaId IS NOT NULL) AS favorite, s.startedAtMs AS listenedAtMs
        FROM selected latestSession JOIN listening_sessions s ON s.id = latestSession.id
        LEFT JOIN tracks t ON t.contentUri = CASE WHEN NULLIF(s.mediaId, '') IS NULL THEN
            (SELECT uri.contentUri FROM tracks uri WHERE uri.contentUri = s.contentUri AND uri.available = 1)
        ELSE
            (SELECT same.contentUri FROM tracks same WHERE same.portableMediaId = s.mediaId AND same.available = 1
             ORDER BY same.contentUri LIMIT 1)
        END
        LEFT JOIN favorites f ON f.mediaId = s.mediaId
        ORDER BY s.startedAtMs DESC, latestSession.identity
    """)
    fun recent(limit: Int): Flow<List<LibraryTrack>>
}
