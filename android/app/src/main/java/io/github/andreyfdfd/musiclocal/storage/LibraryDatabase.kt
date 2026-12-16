package io.github.andreyfdfd.musiclocal.storage

import io.github.andreyfdfd.musiclocal.mix.MixSourceTrack
import androidx.room.AutoMigration
import androidx.room.ColumnInfo
import androidx.room.Dao
import androidx.room.Database
import androidx.room.Delete
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey
import androidx.room.Query
import androidx.room.RoomDatabase
import androidx.room.Transaction
import androidx.room.Upsert
import kotlinx.coroutines.flow.Flow

@Entity(
    tableName = "tracks",
    indices = [
        Index("portableMediaId"),
        Index(value = ["available", "titleKey"]),
        Index(value = ["available", "albumKey", "albumArtistKey"]),
        Index(value = ["available", "artistKey"]),
        Index(value = ["available", "genreKey"]),
    ],
)
data class LocalTrack(
    @PrimaryKey val contentUri: String,
    val title: String,
    val artist: String?,
    val volumeName: String? = null,
    val sizeBytes: Long? = null,
    val modifiedSeconds: Long? = null,
    val generationModified: Long? = null,
    val portableMediaId: String? = null,
    @ColumnInfo(defaultValue = "1") val available: Boolean = true,
    val album: String? = null,
    val albumArtist: String? = null,
    val genre: String? = null,
    val trackNumber: Int? = null,
    val durationMs: Long? = null,
    val year: Int? = null,
    @ColumnInfo(defaultValue = "0") val legacyTagsRead: Boolean = false,
    @ColumnInfo(defaultValue = "''") val titleKey: String = "",
    @ColumnInfo(defaultValue = "''") val artistKey: String = "",
    @ColumnInfo(defaultValue = "''") val albumKey: String = "",
    @ColumnInfo(defaultValue = "''") val albumArtistKey: String = "",
    @ColumnInfo(defaultValue = "''") val genreKey: String = "",
)

data class IndexChanges(val added: Int, val updated: Int, val removed: Int, val unavailable: Int)

@Dao
abstract class TrackDao {
    @Query("""
        SELECT contentUri, title, artist, portableMediaId, genre FROM tracks
        WHERE available = 1 ORDER BY contentUri
    """)
    internal abstract fun mixTracks(): Flow<List<MixSourceTrack>>

    @Query("SELECT * FROM tracks WHERE available = 1 ORDER BY title COLLATE NOCASE, contentUri")
    abstract fun observeAll(): Flow<List<LocalTrack>>

    @Query("SELECT * FROM tracks")
    abstract suspend fun snapshot(): List<LocalTrack>

    @Query("SELECT * FROM tracks WHERE available = 1 AND portableMediaId = :mediaId ORDER BY contentUri")
    abstract suspend fun candidates(mediaId: String): List<LocalTrack>

    @Query("""
        SELECT * FROM tracks WHERE available = 1 AND (portableMediaId IN (:identities) OR contentUri IN (:identities))
        ORDER BY contentUri
    """)
    abstract suspend fun byIdentities(identities: List<String>): List<LocalTrack>

    @Upsert
    protected abstract suspend fun upsert(tracks: List<LocalTrack>)

    @Delete
    protected abstract suspend fun delete(tracks: List<LocalTrack>)

    /** Called after the scan completes and its mounted volumes are checked. */
    @Transaction
    open suspend fun reconcile(
        incoming: List<LocalTrack>, scannedVolumes: Set<String>, excludedUris: Set<String> = emptySet(),
    ): IndexChanges {
        val previous = snapshot().associateBy(LocalTrack::contentUri)
        val current = incoming.associateBy(LocalTrack::contentUri)
        val added = current.values.filter { it.contentUri !in previous }
        val updated = current.values.filter { track ->
            previous[track.contentUri]?.let { it != track } == true
        }
        val missing = previous.values.filter { it.contentUri !in current }
        val removed = missing.filter { it.volumeName in scannedVolumes && it.contentUri !in excludedUris }
        val unavailable = missing.filter { it.available && (it.volumeName !in scannedVolumes || it.contentUri in excludedUris) }
            .map { it.copy(available = false) }

        if (added.isNotEmpty() || updated.isNotEmpty() || unavailable.isNotEmpty()) {
            upsert(added + updated + unavailable)
        }
        if (removed.isNotEmpty()) delete(removed)
        return IndexChanges(added.size, updated.size, removed.size, unavailable.size)
    }
}

@Database(
    entities = [LocalTrack::class, Favorite::class, Playlist::class, PlaylistEntry::class, ListeningSession::class],
    version = 6,
    autoMigrations = [
        AutoMigration(from = 1, to = 2),
        AutoMigration(from = 2, to = 3, spec = NormalizeLibraryMigration::class),
        AutoMigration(from = 3, to = 4),
        AutoMigration(from = 4, to = 5),
        AutoMigration(from = 5, to = 6),
    ],
)
abstract class LibraryDatabase : RoomDatabase() {
    abstract fun tracks(): TrackDao
    internal abstract fun browse(): BrowseDao
    internal abstract fun userLibrary(): UserLibraryDao
    internal abstract fun history(): ListeningHistory
}
