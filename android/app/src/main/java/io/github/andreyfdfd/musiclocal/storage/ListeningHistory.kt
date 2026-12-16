package io.github.andreyfdfd.musiclocal.storage

import androidx.room.Dao
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey
import androidx.room.Query
import androidx.room.Upsert
import io.github.andreyfdfd.musiclocal.library.LibraryTrack
import kotlinx.coroutines.flow.Flow

@Entity(tableName = "listening_sessions", indices = [Index("startedAtMs")])
internal data class ListeningSession(
    @PrimaryKey val id: String,
    val contentUri: String,
    val mediaId: String?,
    val title: String,
    val artist: String?,
    val startedAtMs: Long,
    val listenedMs: Long,
)

@Dao
internal interface ListeningHistory {
    @Upsert
    suspend fun save(session: ListeningSession)

    @Query("""
        SELECT s.id AS `key`, t.contentUri, s.mediaId, COALESCE(t.title, s.title) AS title,
               COALESCE(t.artist, s.artist) AS artist, t.album,
               (f.mediaId IS NOT NULL) AS favorite, s.startedAtMs AS listenedAtMs
        FROM listening_sessions s
        LEFT JOIN tracks t ON t.contentUri = CASE WHEN s.mediaId IS NULL THEN
            (SELECT uri.contentUri FROM tracks uri WHERE uri.contentUri = s.contentUri AND uri.available = 1)
        ELSE
            (SELECT same.contentUri FROM tracks same WHERE same.portableMediaId = s.mediaId AND same.available = 1
             ORDER BY same.contentUri LIMIT 1)
        END
        LEFT JOIN favorites f ON f.mediaId = s.mediaId
        WHERE s.listenedMs > 0
        ORDER BY s.startedAtMs DESC, s.id LIMIT :limit
    """)
    fun recent(limit: Int): Flow<List<LibraryTrack>>
}
