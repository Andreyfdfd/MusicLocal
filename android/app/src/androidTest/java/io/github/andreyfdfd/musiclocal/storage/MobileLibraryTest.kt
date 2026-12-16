package io.github.andreyfdfd.musiclocal.storage

import android.database.sqlite.SQLiteDatabase
import android.os.SystemClock
import android.util.Log
import androidx.room.Room
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import io.github.andreyfdfd.musiclocal.library.searchPattern
import io.github.andreyfdfd.musiclocal.library.withLibraryKeys
import io.github.andreyfdfd.musiclocal.mix.ALL_MUSIC
import io.github.andreyfdfd.musiclocal.mix.GenreRules
import io.github.andreyfdfd.musiclocal.mix.MixCatalog
import io.github.andreyfdfd.musiclocal.playback.mediaItem
import io.github.andreyfdfd.musiclocal.profile.ProfileReader
import io.github.andreyfdfd.musiclocal.profile.ProfileTransfer
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withContext
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class MobileLibraryTest {
    private val instrumentation = InstrumentationRegistry.getInstrumentation()
    private val context = instrumentation.targetContext
    private val volume = "external_primary"

    @Test
    fun migratesVersionTwoAndKeepsIdsAndNormalizedSearch() = runBlocking {
        val name = "test-mobile-library-v2.db"
        val path = context.getDatabasePath(name)
        path.parentFile?.mkdirs()
        try {
            val schema = instrumentation.context.assets
                .open("io.github.andreyfdfd.musiclocal.storage.LibraryDatabase/2.json")
                .bufferedReader().use { Json.parseToJsonElement(it.readText()).jsonObject }
            val model = schema.getValue("database").jsonObject
            val entity = model.getValue("entities").jsonArray.single().jsonObject
            val create = entity.getValue("createSql").jsonPrimitive.content.replace("\${TABLE_NAME}", "tracks")
            val original = song(1, "Ёлка")
            SQLiteDatabase.openOrCreateDatabase(path, null).use { db ->
                db.execSQL(create)
                db.execSQL("CREATE INDEX index_tracks_portableMediaId ON tracks (portableMediaId)")
                model.getValue("setupQueries").jsonArray.forEach { db.execSQL(it.jsonPrimitive.content) }
                db.execSQL(
                    "INSERT INTO tracks (contentUri, title, artist, volumeName, portableMediaId) VALUES (?, ?, ?, ?, ?)",
                    arrayOf(original.contentUri, original.title, original.artist, volume, original.portableMediaId),
                )
                db.version = 2
            }
            val db = Room.databaseBuilder(context, LibraryDatabase::class.java, name).build()
            try {
                val tracks = db.browse().searchTracks(searchPattern("ЕЛК"), "Title").first()
                assertEquals(original.portableMediaId, tracks.single().mediaId)
                assertEquals(original.contentUri, tracks.single().contentUri)
                assertTrue(db.userLibrary().playlists().first().isEmpty())
            } finally {
                db.close()
            }
        } finally {
            context.deleteDatabase(name)
        }
    }

    @Test
    fun duplicateUrisShareSavedTracksAndReindexingPreservesUserDataAndOrder() = withDatabase { db ->
        val first = song(1, "Оригинал")
        val duplicate = first.copy(contentUri = song(2, "Копия").contentUri)
        val second = song(3, "Следом")
        val third = song(4, "Последний")
        val tracks = db.tracks()
        val user = db.userLibrary()
        val browse = db.browse()
        fun LocalTrack.ref() = Favorite(checkNotNull(portableMediaId), title, artist)
        tracks.reconcile(listOf(first, duplicate, second, third), setOf(volume))
        val playlist = Playlist("first", "Вечер", "вечер")
        user.toggleFavorite(first.ref())
        user.create(playlist, first.ref())
        assertEquals(false, user.addTrack(playlist.id, duplicate.ref()))
        assertTrue(user.addTrack(playlist.id, second.ref()))
        assertTrue(user.addTrack(playlist.id, third.ref()))
        assertEquals(listOf(first, second, third).map(LocalTrack::portableMediaId),
            browse.playlistTracks(playlist.id).first().map { it.mediaId })

        user.moveTrack(playlist.id, third.ref().mediaId, true)
        user.removeTrack(playlist.id, second.ref().mediaId)
        user.rename(playlist.id, "Утро", "утро")
        assertEquals("Утро", user.playlists().first().single().name)
        assertEquals(listOf(first.ref().mediaId, third.ref().mediaId),
            browse.playlistTracks(playlist.id).first().map { it.mediaId })

        tracks.reconcile(listOf(duplicate, third), setOf(volume))
        assertEquals(duplicate.contentUri, browse.favorites().first().single().contentUri)
        assertEquals(listOf(duplicate.contentUri, third.contentUri),
            browse.playlistTracks(playlist.id).first().map { it.contentUri })
        tracks.reconcile(emptyList(), setOf(volume))
        assertNull(browse.favorites().first().single().contentUri)
        assertEquals(2, user.playlist(playlist.id).first()?.trackCount)
        assertEquals(listOf(null, null), browse.playlistTracks(playlist.id).first().map { it.contentUri })
        user.deletePlaylist(playlist.id)
        assertTrue(browse.playlistTracks(playlist.id).first().isEmpty())
        assertEquals(first.ref().mediaId, browse.favorites().first().single().mediaId)
    }

    @Test
    fun checkpointsReplaceTheSameListeningSessionAndKeepMissingTracks() = withDatabase { db ->
        val track = song(1, "History track")
        db.tracks().reconcile(listOf(track), setOf(volume))
        val session = ListeningSession(
            "session", track.contentUri, track.portableMediaId, track.title, track.artist, 1_000, 0,
        )
        val history = db.history()
        history.save(session)
        assertTrue(history.recent(5).first().isEmpty())
        history.save(session.copy(listenedMs = 3_000))
        history.save(session.copy(listenedMs = 6_000))
        assertEquals(track.contentUri, history.recent(5).first().single().contentUri)
        db.tracks().reconcile(emptyList(), setOf(volume))
        val entry = history.recent(5).first().single()
        assertEquals(track.title, entry.title)
        assertNull(entry.contentUri)
    }

    @Test
    fun mergesWindowsProfileWithoutDuplicatingOrReplacingLocalEdits() = withDatabase { db ->
        val fixture = instrumentation.context.assets.open("windows-profile-v1.json")
            .bufferedReader().use { ProfileReader.read(it.readText()) }
        val transfer = ProfileTransfer(db, context.contentResolver)
        transfer.merge(fixture, "Unavailable")
        val playlist = fixture.playlists.single()
        db.userLibrary().rename(playlist.id, "Local name", "local name")
        val ids = playlist.tracks.map { it.mediaId }.reversed()
        db.userLibrary().moveTrack(playlist.id, ids.first(), true)
        transfer.merge(fixture, "Unavailable")

        val exported = ProfileReader.read(ProfileReader.write(transfer.snapshot("Unknown artist", "Unknown album")))
        assertEquals(fixture.favorites.sorted(), exported.favorites)
        assertEquals("Local name", exported.playlists.single().name)
        assertEquals(ids, exported.playlists.single().tracks.map { it.mediaId })
        assertEquals(fixture.history, exported.history)
    }

    @Test
    fun searchesTitlesAlbumsArtistsAndOrdersAlbumTracksByTrackNumber() = withDatabase { db ->
        val first = song(1, "Ёлка 100%_снег", artist = "Яна", number = 2)
        val second = song(2, "Ёлка 100АБснег", artist = "Борис", number = 1)
        db.tracks().reconcile(listOf(first, second), setOf(volume))
        val repo = db.browse()
        assertEquals(first.title, repo.searchTracks(searchPattern("ЁЛКА 100%_"), "Title").first().single().title)
        assertEquals("Яна", repo.searchArtists(searchPattern("ЯНА")).first().single().title)
        assertEquals("Ночной альбом", repo.searchAlbums(searchPattern("НОЧНОЙ")).first().single().title)
        val album = repo.albums().first().single()
        assertEquals(listOf(second.title, first.title), repo.albumTracks(album.key, album.qualifier).first().map { it.title })
        assertEquals(listOf(second.title, first.title), repo.allTracks("Artist").first().map { it.title })
        assertEquals("Электроника", repo.genres().first().single().title)
        assertEquals(2, repo.genreTracks("электроника", "Title").first().size)
    }

    @Test
    fun benchmarks7608SyntheticTracks() = benchmarkCatalog(7_608)

    @Test
    fun benchmarks15000SyntheticTracks() = benchmarkCatalog(15_000)

    private fun benchmarkCatalog(count: Int) = withDatabase { db ->
        val genres = listOf("Power Metal", "Folk Metal", "Jazz", "Punk Rock", "Classical", "OST",
            "Hip-Hop", "Indie Rock", "Pop", "Synthpop", "Фолк", "Транс", "Ambient", "Рок", "House", "Unknown")
        val songs = List(count) { index ->
            song(
                index, "Трек ${index.toString().padStart(4, '0')}", artist = "Исполнитель ${index % 127}",
                album = "Альбом ${index % 507}", genre = genres[index % genres.size], number = index % 20 + 1,
            )
        }
        val index = db.tracks()
        val browse = db.browse()
        val initial = elapsedMs { assertEquals(count, index.reconcile(songs, setOf(volume)).added) }
        val repeat = elapsedMs {
            assertEquals(IndexChanges(0, 0, 0, 0), index.reconcile(songs, setOf(volume)))
        }
        val listing = elapsedMs { assertEquals(count, browse.allTracks("Title").first().size) }
        val grouped = elapsedMs { assertEquals(507, browse.albums().first().size) }
        val search = elapsedMs {
            assertEquals(100, browse.searchTracks(searchPattern("трек 07"), "Title").first().size)
        }
        Log.i("MusicLocalBench", "$count tracks, 507 albums, 127 artists, 16 genres: insert=$initial ms, " +
            "unchanged reconcile=$repeat ms, list=$listing ms, albums=$grouped ms, search=$search ms")
        val rules = context.assets.open("genre_mapping.json").bufferedReader().use { GenreRules.parse(it.readText()) }
        val sources = index.mixTracks().first()
        withContext(Dispatchers.Default) {
            val groupingStart = SystemClock.elapsedRealtimeNanos()
            val catalog = MixCatalog(rules, sources)
            val groupingMs = (SystemClock.elapsedRealtimeNanos() - groupingStart) / 1_000_000.0
            val cycleStart = SystemClock.elapsedRealtimeNanos()
            val items = catalog.cycle(ALL_MUSIC).map { it.mediaItem(ALL_MUSIC) }
            val cycleMs = (SystemClock.elapsedRealtimeNanos() - cycleStart) / 1_000_000.0
            assertEquals(count, items.size)
            assertEquals(count, catalog.options.first().count)
            assertTrue(catalog.options.first { it.id == "metal" }.count > 0)
            Log.i("MusicLocalBench", "Lunar Mix $count tracks: grouping=$groupingMs ms, cycle and items=$cycleMs ms")
        }
    }

    private fun song(
        id: Int,
        title: String,
        artist: String = "Исполнитель",
        album: String = "Ночной альбом",
        genre: String = "Электроника",
        number: Int = 1,
    ) = LocalTrack(
        contentUri = "content://media/$volume/audio/media/$id",
        title = title,
        artist = artist,
        volumeName = volume,
        portableMediaId = "sha256-sample-v1:" + id.toString(16).padStart(64, '0'),
        album = album,
        albumArtist = "Коллектив",
        genre = genre,
        trackNumber = number,
    ).withLibraryKeys()

    private fun withDatabase(block: suspend (LibraryDatabase) -> Unit) = runBlocking {
        val db = Room.inMemoryDatabaseBuilder(context, LibraryDatabase::class.java).build()
        try {
            block(db)
        } finally {
            db.close()
        }
    }

    private suspend fun elapsedMs(block: suspend () -> Unit): Long {
        val start = SystemClock.elapsedRealtime()
        block()
        return SystemClock.elapsedRealtime() - start
    }
}
