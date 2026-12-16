package io.github.andreyfdfd.musiclocal.library

import io.github.andreyfdfd.musiclocal.storage.LocalTrack
import java.text.Normalizer
import java.util.Locale

internal fun searchKey(value: String?) =
    Normalizer.normalize(value.orEmpty().trim(), Normalizer.Form.NFKC).lowercase(Locale.ROOT)

internal fun searchPattern(query: String): String =
    "%" + searchKey(query).replace('ё', 'е').replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"

internal fun LocalTrack.withLibraryKeys() = copy(
    titleKey = searchKey(title),
    artistKey = searchKey(artist),
    albumKey = searchKey(album),
    albumArtistKey = searchKey(albumArtist ?: artist),
    genreKey = searchKey(genre),
)

internal enum class LibrarySection { Tracks, Albums, Artists, Genres, Favorites, Playlists, History }
internal enum class TrackSort { Title, Artist, Album }
internal enum class GroupKind { Album, Artist, Genre }

internal data class LibraryGroup(
    val key: String,
    val qualifier: String,
    val title: String,
    val subtitle: String?,
    val trackCount: Int,
    val artworkUri: String? = null,
    val year: Int? = null,
)

internal data class LibraryTrack(
    val key: String,
    val contentUri: String?,
    val mediaId: String?,
    val title: String,
    val artist: String?,
    val album: String?,
    val favorite: Boolean,
    val listenedAtMs: Long? = null,
    val durationMs: Long? = null,
    val albumArtist: String? = null,
)

internal data class LibraryPlaylist(val id: String, val name: String, val trackCount: Int)

internal sealed interface LibraryPage {
    data class Section(val section: LibrarySection) : LibraryPage
    data class Group(val kind: GroupKind, val group: LibraryGroup) : LibraryPage
    data class Playlist(val id: String) : LibraryPage
}

internal data class LibraryRequest(
    val section: LibrarySection = LibrarySection.Tracks,
    val page: LibraryPage = LibraryPage.Section(LibrarySection.Tracks),
    val query: String = "",
    val sort: TrackSort = TrackSort.Title,
) {
    val searching: Boolean get() = page is LibraryPage.Section && query.isNotBlank()
}

internal data class LibraryContent(
    val tracks: List<LibraryTrack> = emptyList(),
    val albums: List<LibraryGroup> = emptyList(),
    val artists: List<LibraryGroup> = emptyList(),
    val genres: List<LibraryGroup> = emptyList(),
    val playlists: List<LibraryPlaylist> = emptyList(),
    val playlist: LibraryPlaylist? = null,
) {
    val isEmpty: Boolean
        get() = tracks.isEmpty() && albums.isEmpty() && artists.isEmpty() && genres.isEmpty() && playlists.isEmpty()
}
