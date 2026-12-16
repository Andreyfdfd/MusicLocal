package io.github.andreyfdfd.musiclocal.storage

import androidx.room.Dao
import androidx.room.Entity
import androidx.room.ForeignKey
import androidx.room.Index
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.PrimaryKey
import androidx.room.Query
import androidx.room.Transaction
import io.github.andreyfdfd.musiclocal.library.LibraryPlaylist
import kotlinx.coroutines.flow.Flow

@Entity(tableName = "favorites")
internal data class Favorite(@PrimaryKey val mediaId: String, val title: String, val artist: String?)

@Entity(tableName = "playlists", indices = [Index("nameKey")])
internal data class Playlist(@PrimaryKey val id: String, val name: String, val nameKey: String)

@Entity(
    tableName = "playlist_entries",
    primaryKeys = ["playlistId", "mediaId"],
    indices = [Index(value = ["playlistId", "position"])],
    foreignKeys = [
        ForeignKey(
            entity = Playlist::class,
            parentColumns = ["id"],
            childColumns = ["playlistId"],
            onDelete = ForeignKey.CASCADE,
        ),
    ],
)
internal data class PlaylistEntry(
    val playlistId: String,
    val mediaId: String,
    val title: String,
    val artist: String?,
    val position: Long,
)

private const val PLAYLIST_SUMMARY =
    "SELECT p.id, p.name, (SELECT COUNT(*) FROM playlist_entries e WHERE e.playlistId = p.id) AS trackCount " +
        "FROM playlists p"

@Dao
internal abstract class UserLibraryDao {
    @Query("$PLAYLIST_SUMMARY ORDER BY p.nameKey, p.id")
    abstract fun playlists(): Flow<List<LibraryPlaylist>>

    @Query("$PLAYLIST_SUMMARY WHERE replace(p.nameKey, 'ё', 'е') LIKE :pattern ESCAPE '\\' ORDER BY p.nameKey, p.id")
    abstract fun searchPlaylists(pattern: String): Flow<List<LibraryPlaylist>>

    @Query("SELECT mediaId FROM favorites ORDER BY mediaId")
    abstract suspend fun portableFavorites(): List<String>

    @Query("SELECT * FROM playlists ORDER BY id")
    abstract suspend fun portablePlaylists(): List<Playlist>

    @Query("SELECT * FROM playlist_entries ORDER BY playlistId, position, mediaId")
    abstract suspend fun portableEntries(): List<PlaylistEntry>

    @Insert(onConflict = OnConflictStrategy.IGNORE)
    abstract suspend fun mergeFavorites(favorites: List<Favorite>)

    @Transaction
    open suspend fun mergePlaylist(playlist: Playlist, tracks: List<Favorite>) {
        if (!exists(playlist.id)) insertPlaylist(playlist)
        val start = nextPosition(playlist.id)
        insertEntries(tracks.mapIndexed { index, track ->
            PlaylistEntry(playlist.id, track.mediaId, track.title, track.artist, start + index)
        })
    }

    @Insert(onConflict = OnConflictStrategy.IGNORE)
    protected abstract suspend fun insertEntries(entries: List<PlaylistEntry>)

    @Query("$PLAYLIST_SUMMARY WHERE p.id = :id")
    abstract fun playlist(id: String): Flow<LibraryPlaylist?>

    @Query("SELECT EXISTS(SELECT 1 FROM favorites WHERE mediaId = :mediaId)")
    protected abstract suspend fun isFavorite(mediaId: String): Boolean

    @Insert
    protected abstract suspend fun addFavorite(favorite: Favorite)

    @Query("DELETE FROM favorites WHERE mediaId = :mediaId")
    protected abstract suspend fun removeFavorite(mediaId: String)

    @Transaction
    open suspend fun toggleFavorite(track: Favorite) {
        if (isFavorite(track.mediaId)) removeFavorite(track.mediaId) else addFavorite(track)
    }

    @Query("SELECT EXISTS(SELECT 1 FROM playlists WHERE id = :id)")
    protected abstract suspend fun exists(id: String): Boolean

    @Insert
    protected abstract suspend fun insertPlaylist(playlist: Playlist)

    @Query("UPDATE playlists SET name = :name, nameKey = :key WHERE id = :id")
    abstract suspend fun rename(id: String, name: String, key: String)

    @Query("DELETE FROM playlists WHERE id = :id")
    abstract suspend fun deletePlaylist(id: String)

    @Query("SELECT COALESCE(MAX(position) + 1, 0) FROM playlist_entries WHERE playlistId = :id")
    protected abstract suspend fun nextPosition(id: String): Long

    @Insert(onConflict = OnConflictStrategy.IGNORE)
    protected abstract suspend fun insertEntry(entry: PlaylistEntry): Long

    @Transaction
    open suspend fun create(playlist: Playlist, firstTrack: Favorite?) {
        insertPlaylist(playlist)
        if (firstTrack != null) {
            insertEntry(PlaylistEntry(playlist.id, firstTrack.mediaId, firstTrack.title, firstTrack.artist, 0))
        }
    }

    @Transaction
    open suspend fun addTrack(id: String, track: Favorite): Boolean =
        exists(id) && insertEntry(
            PlaylistEntry(id, track.mediaId, track.title, track.artist, nextPosition(id))
        ) != -1L

    @Query("DELETE FROM playlist_entries WHERE playlistId = :id AND mediaId = :mediaId")
    abstract suspend fun removeTrack(id: String, mediaId: String)

    @Query("SELECT * FROM playlist_entries WHERE playlistId = :id AND mediaId = :mediaId")
    protected abstract suspend fun entry(id: String, mediaId: String): PlaylistEntry?

    @Query("SELECT * FROM playlist_entries WHERE playlistId = :id AND position < :position ORDER BY position DESC LIMIT 1")
    protected abstract suspend fun before(id: String, position: Long): PlaylistEntry?

    @Query("SELECT * FROM playlist_entries WHERE playlistId = :id AND position > :position ORDER BY position LIMIT 1")
    protected abstract suspend fun after(id: String, position: Long): PlaylistEntry?

    @Query("UPDATE playlist_entries SET position = :position WHERE playlistId = :id AND mediaId = :mediaId")
    protected abstract suspend fun setPosition(id: String, mediaId: String, position: Long)

    @Transaction
    open suspend fun moveTrack(id: String, mediaId: String, up: Boolean) {
        val track = entry(id, mediaId) ?: return
        val neighbor = (if (up) before(id, track.position) else after(id, track.position)) ?: return
        setPosition(id, track.mediaId, neighbor.position)
        setPosition(id, neighbor.mediaId, track.position)
    }
}
