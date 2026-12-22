package io.github.andreyfdfd.musiclocal.library

import android.Manifest
import android.content.ContentUris
import android.content.Context
import android.content.pm.PackageManager
import android.database.Cursor
import android.media.MediaMetadataRetriever
import android.os.Build
import android.os.SystemClock
import android.provider.MediaStore
import android.provider.MediaStore.Audio.Media
import android.util.Log
import androidx.core.net.toUri
import io.github.andreyfdfd.musiclocal.mix.GenreRules
import io.github.andreyfdfd.musiclocal.mix.MixCatalog
import io.github.andreyfdfd.musiclocal.recap.PortraitRules
import io.github.andreyfdfd.musiclocal.recap.calculateRecap
import io.github.andreyfdfd.musiclocal.recap.recapBounds
import java.time.Instant
import java.time.ZoneId
import io.github.andreyfdfd.musiclocal.storage.BrowseDao
import io.github.andreyfdfd.musiclocal.storage.Favorite
import io.github.andreyfdfd.musiclocal.storage.ListeningHistory
import io.github.andreyfdfd.musiclocal.storage.LocalTrack
import io.github.andreyfdfd.musiclocal.storage.Playlist
import io.github.andreyfdfd.musiclocal.storage.TrackDao
import io.github.andreyfdfd.musiclocal.storage.UserLibraryDao
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.flowOn
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import java.io.IOException
import java.util.UUID
import kotlin.coroutines.coroutineContext

internal val audioPermission: String
    get() = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
        Manifest.permission.READ_MEDIA_AUDIO
    } else {
        Manifest.permission.READ_EXTERNAL_STORAGE
    }

internal fun Context.canReadAudio() =
    checkSelfPermission(audioPermission) == PackageManager.PERMISSION_GRANTED

internal sealed interface AudioMatch {
    data object Missing : AudioMatch
    data class Unique(val track: LocalTrack) : AudioMatch
    data class Ambiguous(val candidates: List<LocalTrack>) : AudioMatch
}

internal fun classifyAudioMatches(tracks: List<LocalTrack>): AudioMatch = when (tracks.size) {
    0 -> AudioMatch.Missing
    1 -> AudioMatch.Unique(tracks.single())
    else -> AudioMatch.Ambiguous(tracks)
}

internal class AudioLibrary(
    private val context: Context,
    private val dao: TrackDao,
    private val browse: BrowseDao,
    private val userLibrary: UserLibraryDao,
    private val history: ListeningHistory,
) {
    val playlists = userLibrary.playlists()
    private val genreRules by lazy {
        context.assets.open("genre_mapping.json").bufferedReader().use { GenreRules.parse(it.readText()) }
    }
    val mixes = dao.mixTracks()
        .map { MixCatalog(genreRules, it) }
        .flowOn(Dispatchers.IO)

    private val scanLock = Mutex()
    private val resolver = context.contentResolver

    private val scannedFolders = MutableStateFlow<Set<String>>(emptySet())
    val folders = scannedFolders.asStateFlow()
    private val scanExclusions = MutableStateFlow<Set<String>>(emptySet())
    val exclusions = scanExclusions.asStateFlow()

    suspend fun refresh(rules: ScanRules) = scanLock.withLock {
        val start = SystemClock.elapsedRealtime()
        val (indexed, volumes, excluded) = withContext(Dispatchers.IO) {
            checkPermission()
            val previous = dao.snapshot().associateBy(LocalTrack::contentUri)
            val volumes = mountedVolumes()
            val excluded = mutableSetOf<String>()
            val folders = mutableSetOf<String>()
            val indexed = readMediaStore(rules, folders, excluded).mapNotNull { track ->
                ensureActive()
                if (!resolver.canOpenAudio(track.contentUri.toUri())) {
                    checkPermission()
                    excluded += track.contentUri
                    return@mapNotNull null
                }
                val cached = previous[track.contentUri]?.takeIf {
                    it.available &&
                        track.sizeBytes != null &&
                        track.modifiedSeconds != null &&
                        it.sizeBytes == track.sizeBytes &&
                        it.modifiedSeconds == track.modifiedSeconds &&
                        it.generationModified == track.generationModified
                }
                val id = cached?.portableMediaId ?: when (val identity = resolver.identifyAudio(track.contentUri.toUri())) {
                    is AudioIdentity.Identified -> identity.mediaId
                    AudioIdentity.AccessDenied -> {
                        checkPermission()
                        excluded += track.contentUri
                        return@mapNotNull null
                    }
                    AudioIdentity.Unreadable -> {
                        checkPermission()
                        if (!resolver.canOpenAudio(track.contentUri.toUri())) {
                            excluded += track.contentUri
                            return@mapNotNull null
                        }
                        null
                    }
                }
                val metadata = if (Build.VERSION.SDK_INT < Build.VERSION_CODES.R) {
                    if (cached?.legacyTagsRead == true) {
                        track.copy(albumArtist = cached.albumArtist, genre = cached.genre, legacyTagsRead = true)
                    } else {
                        readLegacyTags(track)
                    }
                } else {
                    track
                }
                metadata.copy(portableMediaId = id).withLibraryKeys()
            }
            check(mountedVolumes() == volumes) { "MediaStore volumes changed during scan" }
            scannedFolders.value = folders
            val indexedUris = indexed.mapTo(hashSetOf(), LocalTrack::contentUri)
            val missing = previous.values.filter {
                it.volumeName in volumes && it.contentUri !in indexedUris
            }.map { it.contentUri }
            Triple(indexed, volumes, excluded to missing)
        }
        checkPermission()
        check(mountedVolumes() == volumes) { "MediaStore volumes changed before reconciliation" }
        val changes = dao.reconcile(indexed, volumes, excluded.first)
        scanExclusions.value = excluded.first + excluded.second
        Log.i("MusicLocal", "Index: ${indexed.size} scanned, $changes, ${SystemClock.elapsedRealtime() - start} ms")
        changes
    }

    val recent = history.recent(5)
    val recentAlbums = browse.recentAlbums()
    suspend fun tracksInAlbum(group: LibraryGroup) = browse.albumTracks(group.key, group.qualifier).first()
    fun playingTrack(uri: String) = browse.playingTrack(uri)

    private val portraits by lazy {
        fun read(name: String) = context.assets.open(name).bufferedReader().use { it.readText() }
        PortraitRules(read("special_portraits.json"), read("artist_aliases.json"), read("portrait_rules.json"))
    }

    suspend fun firstRecapYear(): Int? = history.oldestDate()?.let {
        Instant.ofEpochMilli(it).atZone(ZoneId.systemDefault()).year
    }

    suspend fun recap(year: Int) = withContext(Dispatchers.IO) {
        val zone = ZoneId.systemDefault()
        val (start, end) = recapBounds(year, zone)
        val result = calculateRecap(history.year(start, end), history.earlier(start), zone, genreRules::classify, portraits)
        val identities = (result.tracks.take(5) + result.artists.take(5) + result.albums.take(5))
            .mapNotNull { it.artworkIdentity }.distinct()
        val artwork = buildMap {
            for (track in dao.byIdentities(identities)) {
                put(track.contentUri, track.contentUri)
                track.portableMediaId?.let { if (it !in this) put(it, track.contentUri) }
            }
        }
        result.copy(artwork = artwork)
    }

    fun observe(request: LibraryRequest): Flow<LibraryContent> {
        val sort = request.sort.name
        if (request.searching) {
            val pattern = searchPattern(request.query)
            return combine(
                browse.searchTracks(pattern, sort, searchKey(request.query).replace('ё', 'е')), browse.searchAlbums(pattern), browse.searchArtists(pattern),
                browse.searchGenres(pattern), userLibrary.searchPlaylists(pattern),
            ) { tracks, albums, artists, genres, matchingPlaylists ->
                LibraryContent(tracks, albums, artists, genres, matchingPlaylists)
            }
        }
        return when (val page = request.page) {
            is LibraryPage.Section -> when (page.section) {
                LibrarySection.Tracks -> browse.allTracks(sort).map { LibraryContent(tracks = it) }
                LibrarySection.Albums -> browse.albums().map { LibraryContent(albums = it) }
                LibrarySection.Artists -> browse.artists().map { LibraryContent(artists = it) }
                LibrarySection.Genres -> browse.genres().map { LibraryContent(genres = it) }
                LibrarySection.Favorites -> browse.favorites().map { LibraryContent(tracks = it) }
                LibrarySection.History -> history.recent(500).map { LibraryContent(tracks = it) }
                LibrarySection.Playlists -> playlists.map { LibraryContent(playlists = it) }
            }
            is LibraryPage.Group -> {
                val group = page.group
                val tracks = when (page.kind) {
                    GroupKind.Album -> browse.albumTracks(group.key, group.qualifier)
                    GroupKind.Artist -> browse.artistTracks(group.key, sort)
                    GroupKind.Genre -> browse.genreTracks(group.key, sort)
                }
                tracks.map { LibraryContent(tracks = it) }
            }
            is LibraryPage.Playlist -> combine(
                userLibrary.playlist(page.id), browse.playlistTracks(page.id)
            ) { playlist, tracks -> LibraryContent(tracks = tracks, playlist = playlist) }
        }
    }

    suspend fun toggleFavorite(track: LibraryTrack) = userLibrary.toggleFavorite(track.reference())

    suspend fun createPlaylist(name: String, firstTrack: LibraryTrack?) {
        val title = playlistName(name)
        val id = UUID.randomUUID().toString().replace("-", "")
        userLibrary.create(Playlist(id, title, searchKey(title)), firstTrack?.reference())
    }

    suspend fun renamePlaylist(id: String, name: String) {
        val title = playlistName(name)
        userLibrary.rename(id, title, searchKey(title))
    }

    suspend fun deletePlaylist(id: String) = userLibrary.deletePlaylist(id)

    suspend fun addToPlaylist(id: String, track: LibraryTrack) = userLibrary.addTrack(id, track.reference())

    suspend fun removeFromPlaylist(id: String, track: LibraryTrack) =
        userLibrary.removeTrack(id, checkNotNull(track.mediaId))

    suspend fun moveInPlaylist(id: String, track: LibraryTrack, up: Boolean) =
        userLibrary.moveTrack(id, checkNotNull(track.mediaId), up)

    private fun LibraryTrack.reference() = Favorite(checkNotNull(mediaId), title, artist)

    private fun playlistName(value: String) = value.trim().also {
        require(it.isNotBlank() && it.codePointCount(0, it.length) <= 160)
    }

    /** Multiple readable candidates remain unresolved for a future importer. */
    internal suspend fun matchPortableId(mediaId: String): AudioMatch = withContext(Dispatchers.IO) {
        if (!context.canReadAudio()) return@withContext AudioMatch.Missing
        val readable = dao.candidates(mediaId).filter {
            resolver.canOpenAudio(it.contentUri.toUri())
        }
        classifyAudioMatches(readable)
    }

    private fun checkPermission() {
        if (!context.canReadAudio()) throw SecurityException("Audio permission was revoked")
    }

    private fun mountedVolumes(): Set<String> =
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) MediaStore.getExternalVolumeNames(context)
        else setOf(MediaStore.VOLUME_EXTERNAL)

    suspend fun queueExclusions(rules: ScanRules): Set<String> = withContext(Dispatchers.IO) {
        if (!rules.smart && rules.musicFolders.isEmpty() && rules.excludedFolders.isEmpty() && rules.minimumSeconds == 0 && rules.excludedUris.isEmpty()) return@withContext emptySet()
        checkPermission()
        val excluded = mutableSetOf<String>()
        readMediaStore(rules, mutableSetOf(), excluded, metadata = false)
        excluded
    }

    @Suppress("DEPRECATION")
    private suspend fun readMediaStore(
        rules: ScanRules, folders: MutableSet<String>, excluded: MutableSet<String>, metadata: Boolean = true,
    ): List<LocalTrack> {
        val scanContext = coroutineContext
        val projection = mutableListOf(
            Media._ID, Media.DISPLAY_NAME, Media.MIME_TYPE, Media.DURATION, Media.IS_RINGTONE, Media.IS_ALARM, Media.IS_NOTIFICATION,
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) Media.RELATIVE_PATH else Media.DATA,
        )
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) projection += Media.VOLUME_NAME
        if (metadata) projection += listOf(
            Media.TITLE, Media.ARTIST, Media.SIZE, Media.DATE_MODIFIED,
            Media.ALBUM, Media.TRACK, Media.YEAR,
        )
        if (metadata && Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            projection += listOf(Media.GENERATION_MODIFIED, Media.ALBUM_ARTIST, Media.GENRE)
        }

        val cursor = checkNotNull(
            resolver.query(Media.EXTERNAL_CONTENT_URI, projection.toTypedArray(), null, null, null)
        ) { "MediaStore returned no cursor" }

        return cursor.use {
            val idColumn = it.getColumnIndexOrThrow(Media._ID)
            val titleColumn = it.getColumnIndex(Media.TITLE)
            val artistColumn = it.getColumnIndex(Media.ARTIST)
            val nameColumn = it.getColumnIndex(Media.DISPLAY_NAME)
            val mimeColumn = it.getColumnIndex(Media.MIME_TYPE)
            val sizeColumn = it.getColumnIndex(Media.SIZE)
            val modifiedColumn = it.getColumnIndex(Media.DATE_MODIFIED)
            val albumColumn = it.getColumnIndex(Media.ALBUM)
            val trackColumn = it.getColumnIndex(Media.TRACK)
            val yearColumn = it.getColumnIndex(Media.YEAR)
            val durationColumn = it.getColumnIndex(Media.DURATION)
            val albumArtistColumn = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) it.getColumnIndex(Media.ALBUM_ARTIST) else -1
            val genreColumn = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) it.getColumnIndex(Media.GENRE) else -1
            val volumeColumn = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                it.getColumnIndexOrThrow(Media.VOLUME_NAME)
            } else {
                -1
            }
            val generationColumn = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
                it.getColumnIndex(Media.GENERATION_MODIFIED)
            } else {
                -1
            }

            val relative = it.getColumnIndex(Media.RELATIVE_PATH)
            val absolute = it.getColumnIndex(Media.DATA)
            val soundFlags = listOf(Media.IS_RINGTONE, Media.IS_ALARM, Media.IS_NOTIFICATION).map(it::getColumnIndex)
            buildList {
                while (it.moveToNext()) {
                    scanContext.ensureActive()
                    val volume = if (volumeColumn >= 0) it.getString(volumeColumn) else null
                    val collection = volume?.let(Media::getContentUri) ?: Media.EXTERNAL_CONTENT_URI
                    val uri = ContentUris.withAppendedId(collection, it.getLong(idColumn))
                    val folder = scanFolder(volume, it.tag(relative), it.tag(absolute))
                    folder?.let(folders::add)
                    if (uri.toString() in rules.excludedUris || !rules.includes(folder, soundFlags.any { flag -> it.nonNegativeLong(flag) == 1L }, it.nonNegativeLong(durationColumn), it.tag(nameColumn), it.tag(mimeColumn))) {
                        excluded += uri.toString()
                        continue
                    }
                    if (!metadata) continue
                    val title = it.getString(titleColumn)?.takeIf(String::isNotBlank)
                        ?: it.getString(nameColumn)?.takeIf(String::isNotBlank)
                        ?: uri.lastPathSegment.orEmpty()
                    val artist = it.tag(artistColumn)
                    add(
                        LocalTrack(
                            contentUri = uri.toString(),
                            title = title,
                            artist = artist,
                            volumeName = volume ?: MediaStore.VOLUME_EXTERNAL,
                            sizeBytes = it.nonNegativeLong(sizeColumn),
                            modifiedSeconds = it.nonNegativeLong(modifiedColumn),
                            generationModified = it.nonNegativeLong(generationColumn),
                            album = it.tag(albumColumn),
                            albumArtist = it.tag(albumArtistColumn),
                            genre = it.tag(genreColumn),
                            durationMs = it.nonNegativeLong(durationColumn)?.takeIf { duration -> duration > 0 },
                            year = it.nonNegativeLong(yearColumn)?.takeIf { year -> year in 1..9999 }?.toInt(),
                            trackNumber = it.nonNegativeLong(trackColumn)?.toInt()?.takeIf { number -> number > 0 },
                        )
                    )
                }
            }
        }
    }

    private fun Cursor.nonNegativeLong(column: Int): Long? =
        if (column >= 0 && !isNull(column)) getLong(column).takeIf { it >= 0 } else null

    private fun Cursor.tag(column: Int): String? =
        if (column < 0) null else getString(column).knownTag()

    private fun String?.knownTag() = this?.trim()?.takeIf { it.isNotBlank() && it != "<unknown>" }

    private fun readLegacyTags(track: LocalTrack): LocalTrack {
        val retriever = MediaMetadataRetriever()
        return try {
            retriever.setDataSource(context, track.contentUri.toUri())
            track.copy(
                albumArtist = retriever.extractMetadata(MediaMetadataRetriever.METADATA_KEY_ALBUMARTIST).knownTag(),
                genre = retriever.extractMetadata(MediaMetadataRetriever.METADATA_KEY_GENRE).knownTag(),
                legacyTagsRead = true,
            )
        } catch (_: RuntimeException) {
            checkPermission()
            track
        } finally {
            try {
                retriever.release()
            } catch (_: IOException) {
                // The indexed fields remain usable if an older device cannot close the retriever cleanly.
            }
        }
    }
}
