package io.github.andreyfdfd.musiclocal.updates

import org.junit.Assert.assertEquals
import org.junit.Test

class AndroidUpdatesTest {
    private fun release(tag: String, name: String, draft: Boolean = false, pre: Boolean = false) = """
        {"tag_name":"$tag","draft":$draft,"prerelease":$pre,"published_at":"2026-01-01",
        "assets":[{"name":"$name","state":"uploaded","size":1000}]}
    """.trimIndent()

    @Test
    fun filtersUnrelatedReleasesAndComparesVersionComponents() {
        val response = listOf(
            release("android-v1.9.9", "MusicLocal-Android-1.9.9.apk"),
            release("v99.0.0", "MusicLocal-Android-99.0.0.apk"),
            release("android-v99.0.0", "MusicLocal-Android-99.0.0.apk", draft = true),
            release("android-v98.0.0", "MusicLocal-Android-98.0.0.apk", pre = true),
            release("android-v97.0.0", "other.apk"),
            release("android-v1.10.0", "MusicLocal-Android-1.10.0.apk"),
        ).joinToString(",", "[", "]")
        val version = AndroidRelease("1.10.0", "https://github.com/Andreyfdfd/MusicLocal/releases/tag/android-v1.10.0")
        assertEquals(UpdateResult.Available(version), readAndroidUpdates(response, "1.9.9"))
        assertEquals(UpdateResult.Current, readAndroidUpdates(response, "1.10.0"))
    }

    @Test
    fun directDownloadRequiresGithubUrlAndWellFormedDigest() {
        val url = "https://github.com/Andreyfdfd/MusicLocal/releases/download/android-v1.3.2/MusicLocal-Android-1.3.2.apk"
        val digest = "a".repeat(64)
        fun result(download: String, sha: String): AndroidRelease {
            val response = release("android-v1.3.2", "MusicLocal-Android-1.3.2.apk")
                .replace("\"size\":1000", "\"size\":1000,\"browser_download_url\":\"$download\",\"digest\":\"$sha\"")
            return (readAndroidUpdates("[$response]", "1.3.1") as UpdateResult.Available).release
        }
        assertEquals(url, result(url, "sha256:$digest").apkUrl)
        assertEquals(digest, result(url, "sha256:$digest").sha256)
        assertEquals(null, result("https://example.org/file.apk", "sha256:$digest").apkUrl)
        assertEquals(null, result(url, "sha256:bad").apkUrl)
    }

    @Test
    fun distinguishesEmptyAndMalformedResponses() {
        assertEquals(UpdateResult.NoAndroidRelease, readAndroidUpdates("[]", "1.3.0"))
        assertEquals(UpdateResult.InvalidResponse, readAndroidUpdates("[{}]", "1.3.0"))
    }
}
