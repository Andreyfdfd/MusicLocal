package io.github.andreyfdfd.musiclocal.updates

import android.os.SystemClock
import java.io.ByteArrayOutputStream
import java.io.IOException
import java.net.URI
import javax.net.ssl.HttpsURLConnection
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json

private const val repository = "Andreyfdfd/MusicLocal"
private const val maxResponseBytes = 2 * 1024 * 1024
private val releaseJson = Json { ignoreUnknownKeys = true }

internal data class AndroidRelease(val version: String, val url: String, val apkUrl: String? = null, val sha256: String? = null)

internal sealed interface UpdateResult {
    data class Available(val release: AndroidRelease) : UpdateResult
    data object Current : UpdateResult
    data object NoAndroidRelease : UpdateResult
    data object NetworkError : UpdateResult
    data object RateLimited : UpdateResult
    data object InvalidResponse : UpdateResult
}

@Serializable
private data class Release(
    @SerialName("tag_name") val tag: String,
    val draft: Boolean,
    val prerelease: Boolean,
    @SerialName("published_at") val publishedAt: String?,
    val assets: List<ReleaseAsset>,
)

@Serializable
private data class ReleaseAsset(
    val name: String, val state: String, val size: Long,
    val digest: String? = null,
    @SerialName("browser_download_url") val downloadUrl: String? = null,
)

private val sha256Digest = Regex("sha256:([a-fA-F0-9]{64})")

private data class Version(val major: Int, val minor: Int, val patch: Int) : Comparable<Version> {
    override fun compareTo(other: Version): Int = compareValuesBy(this, other, Version::major, Version::minor, Version::patch)
    override fun toString(): String = "$major.$minor.$patch"

    companion object {
        private val stable = Regex("(0|[1-9][0-9]{0,8})[.](0|[1-9][0-9]{0,8})[.](0|[1-9][0-9]{0,8})")
        fun parse(text: String): Version? {
            val groups = stable.matchEntire(text)?.groupValues ?: return null
            return Version(groups[1].toInt(), groups[2].toInt(), groups[3].toInt())
        }
    }
}

internal fun readAndroidUpdates(response: String, runningVersion: String): UpdateResult {
    val current = Version.parse(runningVersion) ?: return UpdateResult.InvalidResponse
    val releases = try {
        releaseJson.decodeFromString<List<Release>>(response)
    } catch (_: IllegalArgumentException) {
        return UpdateResult.InvalidResponse
    }
    val latest = releases.mapNotNull { release ->
        if (release.draft || release.prerelease || release.publishedAt.isNullOrBlank() ||
            !release.tag.startsWith("android-v")
        ) return@mapNotNull null
        val version = Version.parse(release.tag.removePrefix("android-v")) ?: return@mapNotNull null
        val file = "MusicLocal-Android-$version.apk"
        val asset = release.assets.singleOrNull { it.name == file && it.state == "uploaded" && it.size > 0 }
            ?: return@mapNotNull null
        version to asset
    }.maxByOrNull { it.first } ?: return UpdateResult.NoAndroidRelease
    val (version, asset) = latest
    return if (version > current) {
        val expectedUrl = "https://github.com/$repository/releases/download/android-v$version/${asset.name}"
        val sha = asset.digest?.let { sha256Digest.matchEntire(it)?.groupValues?.get(1)?.lowercase() }
        val download = expectedUrl.takeIf { it == asset.downloadUrl && sha != null }
        UpdateResult.Available(AndroidRelease(version.toString(),
            "https://github.com/$repository/releases/tag/android-v$version", download, sha))
    } else {
        UpdateResult.Current
    }
}

internal class AndroidUpdates(private val runningVersion: String) {
    private var cached: Pair<Long, UpdateResult>? = null

    suspend fun check(): UpdateResult = withContext(Dispatchers.IO) {
        val now = SystemClock.elapsedRealtime()
        val previous = cached
        if (previous != null && now - previous.first < cacheLifetime(previous.second)) return@withContext previous.second
        val result = fetch()
        if (cacheLifetime(result) > 0) {
            cached = SystemClock.elapsedRealtime() to result
        }
        result
    }

    private fun cacheLifetime(result: UpdateResult): Long = when (result) {
        UpdateResult.RateLimited -> 60_000L
        is UpdateResult.Available, UpdateResult.Current, UpdateResult.NoAndroidRelease -> 15 * 60_000L
        else -> 0L
    }

    private fun fetch(): UpdateResult {
        val connection = URI("https://api.github.com/repos/$repository/releases?per_page=50").toURL()
            .openConnection() as HttpsURLConnection
        try {
            connection.connectTimeout = 7_000
            connection.readTimeout = 7_000
            connection.instanceFollowRedirects = false
            connection.setRequestProperty("Accept", "application/vnd.github+json")
            connection.setRequestProperty("X-GitHub-Api-Version", "2022-11-28")
            connection.setRequestProperty("User-Agent", "MusicLocal-Android")
            val status = connection.responseCode
            if (status == 429 || status == 403 && (
                    connection.getHeaderField("X-RateLimit-Remaining") == "0" ||
                        connection.getHeaderField("Retry-After") != null
                    )
            ) return UpdateResult.RateLimited
            if (status != 200) return UpdateResult.InvalidResponse
            val body = connection.inputStream.use { input ->
                val result = ByteArrayOutputStream()
                val block = ByteArray(8192)
                var size = input.read(block)
                while (size != -1) {
                    if (result.size() + size > maxResponseBytes) return UpdateResult.InvalidResponse
                    result.write(block, 0, size)
                    size = input.read(block)
                }
                result.toString(Charsets.UTF_8.name())
            }
            return readAndroidUpdates(body, runningVersion)
        } catch (_: IOException) {
            return UpdateResult.NetworkError
        } finally {
            connection.disconnect()
        }
    }
}
