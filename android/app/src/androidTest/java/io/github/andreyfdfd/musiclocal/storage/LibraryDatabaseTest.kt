package io.github.andreyfdfd.musiclocal.storage

import android.database.sqlite.SQLiteDatabase
import android.database.sqlite.SQLiteException
import androidx.room.Room
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import io.github.andreyfdfd.musiclocal.library.withLibraryKeys
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class LibraryDatabaseTest {
    private val context = InstrumentationRegistry.getInstrumentation().targetContext
    private val primary = "external_primary"
    private val removable = "0123-4567"

    private fun track(id: Int, volume: String = primary) =
        LocalTrack("content://media/$volume/audio/media/$id", "Трек $id", null, volume)

    @Test
    fun fullScanWritesOnlyChangesAndKeepsDetachedVolumeRows() = runBlocking {
        Room.inMemoryDatabaseBuilder(context, LibraryDatabase::class.java).build().useDatabase { db ->
            val dao = db.tracks()
            val unchanged = track(1)
            val changed = track(2)
            val gone = track(3)
            val detached = track(4, removable).copy(portableMediaId = "sha256-sample-v1:" + "a".repeat(64))
            val added = track(5)
            val first = listOf(unchanged, changed, gone, detached)
            assertEquals(IndexChanges(4, 0, 0, 0), dao.reconcile(first, setOf(primary, removable)))

            val sql = db.openHelper.writableDatabase
            sql.execSQL("CREATE TABLE audit (operation TEXT, uri TEXT)")
            for ((operation, row) in listOf("INSERT" to "NEW", "UPDATE" to "NEW", "DELETE" to "OLD")) {
                sql.execSQL(
                    "CREATE TRIGGER audit_$operation AFTER $operation ON tracks " +
                        "BEGIN INSERT INTO audit VALUES ('$operation', $row.contentUri); END"
                )
            }

            val modified = changed.copy(title = "Новое название")
            val second = listOf(unchanged, modified, added)
            assertEquals(IndexChanges(1, 1, 1, 1), dao.reconcile(second, setOf(primary)))
            assertEquals(IndexChanges(0, 0, 0, 0), dao.reconcile(second, setOf(primary)))
            val writes = sql.query("SELECT operation, uri FROM audit").use {
                buildList {
                    while (it.moveToNext()) add(it.getString(0) to it.getString(1))
                }
            }
            assertEquals(
                setOf("INSERT" to added.contentUri, "UPDATE" to changed.contentUri,
                    "DELETE" to gone.contentUri, "UPDATE" to detached.contentUri),
                writes.toSet(),
            )
            assertEquals(4, writes.size)
            assertEquals(detached.copy(available = false), dao.snapshot().single { it.contentUri == detached.contentUri })
            assertEquals(second.toSet(), dao.observeAll().first().toSet())
            assertEquals(IndexChanges(0, 1, 0, 0), dao.reconcile(second + detached, setOf(primary, removable)))
            assertEquals(listOf(detached), dao.candidates(checkNotNull(detached.portableMediaId)))
        }
    }

    @Test
    fun failedTransactionKeepsThePreviousIndex() = runBlocking {
        Room.inMemoryDatabaseBuilder(context, LibraryDatabase::class.java).build().useDatabase { db ->
            val dao = db.tracks()
            val previous = track(1)
            dao.reconcile(listOf(previous), setOf(primary))
            db.openHelper.writableDatabase.execSQL(
                "CREATE TRIGGER deny_delete BEFORE DELETE ON tracks " +
                    "BEGIN SELECT RAISE(ABORT, 'fixture failure'); END"
            )
            try {
                dao.reconcile(listOf(track(2)), setOf(primary))
                fail("Expected the transaction to fail")
            } catch (_: SQLiteException) {
                assertEquals(listOf(previous), dao.snapshot())
            }
        }
    }

    @Test
    fun migratesFoundationOneDatabaseWithoutLosingRows() = runBlocking {
        val name = "test-library-migration.db"
        val path = context.getDatabasePath(name)
        path.parentFile?.mkdirs()
        try {
            val original = track(10)
            SQLiteDatabase.openOrCreateDatabase(path, null).use { db ->
                db.execSQL("CREATE TABLE tracks (contentUri TEXT NOT NULL PRIMARY KEY, title TEXT NOT NULL, artist TEXT)")
                db.execSQL("INSERT INTO tracks VALUES (?, ?, NULL)", arrayOf(original.contentUri, original.title))
                db.version = 1
            }
            Room.databaseBuilder(context, LibraryDatabase::class.java, name).build().useDatabase { db ->
                assertEquals(listOf(original.copy(volumeName = null).withLibraryKeys()), db.tracks().snapshot())
                assertTrue(db.tracks().observeAll().first().single().available)
            }
        } finally {
            context.deleteDatabase(name)
        }
    }

    private inline fun LibraryDatabase.useDatabase(block: (LibraryDatabase) -> Unit) {
        try {
            block(this)
        } finally {
            close()
        }
    }
}
