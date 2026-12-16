package io.github.andreyfdfd.musiclocal.storage

import androidx.room.Dao
import androidx.room.Query
import io.github.andreyfdfd.musiclocal.library.LibraryGroup
import io.github.andreyfdfd.musiclocal.library.LibraryTrack
import kotlinx.coroutines.flow.Flow

private const val TRACKS =
    "SELECT t.contentUri AS `key`, t.contentUri, t.portableMediaId AS mediaId, t.title, t.artist, t.album, t.durationMs, t.albumArtist, " +
        "(f.mediaId IS NOT NULL) AS favorite, NULL AS listenedAtMs FROM tracks t LEFT JOIN favorites f ON f.mediaId = t.portableMediaId " +
        "WHERE t.available = 1"
private const val ORDER_COLUMNS =
    "CASE :sort WHEN 'Artist' THEN t.artistKey WHEN 'Album' THEN t.albumKey ELSE t.titleKey END, " +
        "CASE WHEN :sort = 'Album' THEN t.albumArtistKey ELSE '' END, " +
        "CASE WHEN :sort = 'Album' THEN t.trackNumber ELSE NULL END, t.titleKey, t.contentUri"
private const val ORDER = " ORDER BY " + ORDER_COLUMNS
private const val TRACK_SEARCH =
    " AND (replace(t.titleKey, 'ё', 'е') LIKE :pattern ESCAPE '\\' OR replace(t.artistKey, 'ё', 'е') LIKE :pattern ESCAPE '\\' " +
        "OR replace(t.albumKey, 'ё', 'е') LIKE :pattern ESCAPE '\\')"
private const val ALBUMS =
    "SELECT albumKey AS `key`, albumArtistKey AS qualifier, MIN(album) AS title, " +
        "MIN(COALESCE(albumArtist, artist)) AS subtitle, COUNT(*) AS trackCount, " +
        "MIN(contentUri) AS artworkUri, MIN(year) AS year " +
        "FROM tracks WHERE available = 1 AND albumKey <> ''"
private const val ARTISTS =
    "SELECT artistKey AS `key`, '' AS qualifier, MIN(artist) AS title, NULL AS subtitle, COUNT(*) AS trackCount, NULL AS artworkUri, NULL AS year " +
        "FROM tracks WHERE available = 1 AND artistKey <> ''"
private const val ALBUM_ORDER = " GROUP BY albumKey, albumArtistKey ORDER BY albumKey, albumArtistKey"
private const val GENRES =
    "SELECT genreKey AS `key`, '' AS qualifier, MIN(genre) AS title, NULL AS subtitle, COUNT(*) AS trackCount, NULL AS artworkUri, NULL AS year " +
        "FROM tracks WHERE available = 1 AND genreKey <> ''"
private const val GENRE_ORDER = " GROUP BY genreKey ORDER BY genreKey"
private const val ARTIST_ORDER = " GROUP BY artistKey ORDER BY artistKey"
private const val REPRESENTATIVE =
    " LEFT JOIN tracks t ON t.contentUri = (SELECT a.contentUri FROM tracks a " +
        "WHERE a.available = 1 AND a.portableMediaId = s.mediaId ORDER BY a.contentUri LIMIT 1)"
private const val SAVED_TRACK =
    "SELECT s.mediaId AS `key`, t.contentUri, s.mediaId, COALESCE(t.title, s.title) AS title, " +
        "CASE WHEN t.contentUri IS NULL THEN s.artist ELSE t.artist END AS artist, t.album, t.durationMs, t.albumArtist, "

@Dao
internal interface BrowseDao {
    @Query("$TRACKS AND t.contentUri = :uri LIMIT 1")
    fun playingTrack(uri: String): Flow<LibraryTrack?>

    @Query("$TRACKS$ORDER")
    fun allTracks(sort: String): Flow<List<LibraryTrack>>

    @Query("$TRACKS$TRACK_SEARCH ORDER BY CASE WHEN replace(t.titleKey, 'ё', 'е') = :exact THEN 0 " +
        "WHEN replace(t.artistKey, 'ё', 'е') = :exact OR replace(t.albumKey, 'ё', 'е') = :exact THEN 1 ELSE 2 END, $ORDER_COLUMNS")
    fun searchTracks(pattern: String, sort: String, exact: String = ""): Flow<List<LibraryTrack>>

    @Query("$ALBUMS$ALBUM_ORDER")
    fun albums(): Flow<List<LibraryGroup>>

    @Query("$ALBUMS GROUP BY albumKey, albumArtistKey ORDER BY MAX(modifiedSeconds) DESC, albumKey, albumArtistKey LIMIT 6")
    fun recentAlbums(): Flow<List<LibraryGroup>>

    @Query("$ALBUMS AND (replace(albumKey, 'ё', 'е') LIKE :pattern ESCAPE '\\' OR replace(albumArtistKey, 'ё', 'е') LIKE :pattern ESCAPE '\\')$ALBUM_ORDER")
    fun searchAlbums(pattern: String): Flow<List<LibraryGroup>>

    @Query("$ARTISTS$ARTIST_ORDER")
    fun artists(): Flow<List<LibraryGroup>>

    @Query("$ARTISTS AND replace(artistKey, 'ё', 'е') LIKE :pattern ESCAPE '\\'$ARTIST_ORDER")
    fun searchArtists(pattern: String): Flow<List<LibraryGroup>>

    @Query("$GENRES$GENRE_ORDER")
    fun genres(): Flow<List<LibraryGroup>>

    @Query("$GENRES AND replace(genreKey, 'ё', 'е') LIKE :pattern ESCAPE '\\'$GENRE_ORDER")
    fun searchGenres(pattern: String): Flow<List<LibraryGroup>>

    @Query("""
        $TRACKS AND t.albumKey = :key AND t.albumArtistKey = :qualifier
        ORDER BY t.trackNumber IS NULL, t.trackNumber, t.titleKey, t.contentUri
    """)
    fun albumTracks(key: String, qualifier: String): Flow<List<LibraryTrack>>

    @Query("$TRACKS AND t.artistKey = :key$ORDER")
    fun artistTracks(key: String, sort: String): Flow<List<LibraryTrack>>

    @Query("$TRACKS AND t.genreKey = :key$ORDER")
    fun genreTracks(key: String, sort: String): Flow<List<LibraryTrack>>

    @Query("${SAVED_TRACK}1 AS favorite, NULL AS listenedAtMs FROM favorites s$REPRESENTATIVE ORDER BY COALESCE(t.titleKey, lower(s.title)), s.mediaId")
    fun favorites(): Flow<List<LibraryTrack>>

    @Query("""
        ${SAVED_TRACK}(f.mediaId IS NOT NULL) AS favorite, NULL AS listenedAtMs FROM playlist_entries s
        $REPRESENTATIVE LEFT JOIN favorites f ON f.mediaId = s.mediaId
        WHERE s.playlistId = :id ORDER BY s.position, s.mediaId
    """)
    fun playlistTracks(id: String): Flow<List<LibraryTrack>>
}
