package io.github.andreyfdfd.musiclocal.storage

import androidx.room.Dao
import androidx.room.Database
import androidx.room.Entity
import androidx.room.Insert
import androidx.room.PrimaryKey
import androidx.room.Query
import androidx.room.RoomDatabase
import androidx.room.Transaction
import kotlinx.coroutines.flow.Flow

@Entity(tableName = "tracks")
data class LocalTrack(
    @PrimaryKey val contentUri: String,
    val title: String,
    val artist: String?,
)

@Dao
abstract class TrackDao {
    @Query("SELECT * FROM tracks ORDER BY title COLLATE NOCASE, contentUri")
    abstract fun observeAll(): Flow<List<LocalTrack>>

    @Query("DELETE FROM tracks")
    protected abstract suspend fun deleteAll()

    @Insert
    protected abstract suspend fun insertAll(tracks: List<LocalTrack>)

    @Transaction
    open suspend fun replaceAll(tracks: List<LocalTrack>) {
        deleteAll()
        insertAll(tracks)
    }
}

@Database(entities = [LocalTrack::class], version = 1)
abstract class LibraryDatabase : RoomDatabase() {
    abstract fun tracks(): TrackDao
}
