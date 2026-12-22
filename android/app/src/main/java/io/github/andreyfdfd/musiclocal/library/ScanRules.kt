package io.github.andreyfdfd.musiclocal.library

import java.util.Locale

internal data class ScanRules(
    val smart: Boolean = true,
    val musicFolders: Set<String> = emptySet(),
    val excludedFolders: Set<String> = emptySet(),
    val minimumSeconds: Int = 0,
    val excludedUris: Set<String> = emptySet(),
) {
    fun includes(folder: String?, systemSound: Boolean, durationMs: Long? = null, displayName: String? = null, mimeType: String? = null): Boolean {
        if (excludedFolders.any { folder.isWithin(it) }) return false
        if (minimumSeconds > 0 && durationMs != null && durationMs > 0 && durationMs < minimumSeconds * 1000L) return false
        val selected = musicFolders.any { folder.isWithin(it) }
        if (musicFolders.isNotEmpty() && !selected) return false
        if (!smart) return true
        if (systemSound && !selected) return false
        if (displayName != null && recordingName.containsMatchIn(displayName)) return false
        val parts = folder.orEmpty().substringAfter(':').split('/')
        val normalizedParts = parts.map { it.replace(separators, "") }
        val messenger = normalizedParts.any { it in messengerSources }
        val voiceFormat = mimeType?.lowercase(Locale.ROOT) in setOf("audio/ogg", "audio/opus", "audio/amr", "audio/amr-wb", "audio/3gpp") ||
            displayName?.substringAfterLast('.', "")?.lowercase(Locale.ROOT) in setOf("ogg", "oga", "opus", "amr")
        if (messenger && voiceFormat && displayName?.substringBeforeLast('.')?.matches(voiceFileName) == true) return false
        val vkSource = normalizedParts.any { it in vkSources }
        if (vkSource && normalizedParts.any { it in vkNonMusic }) return false
        if (selected && !messenger && !vkSource) return true
        return parts.none { part -> part.replace(separators, "") in nonMusic } &&
            parts.zipWithNext().none { (first, second) ->
                first == "android" && second in setOf("data", "obb")
            }
    }

    private fun String?.isWithin(parent: String) =
        this != null && (this == parent || startsWith("$parent/"))

    companion object {
        private val recordingName = Regex("""^(?:record|recording|screen[_ -]?record(?:ing)?|voice[_ -]?record(?:ing)?)[_ -]+\d{4}[-_.]?\d{2}[-_.]?\d{2}(?:[^\p{L}]|$)""", RegexOption.IGNORE_CASE)
        private val separators = Regex("[^\\p{L}\\p{N}]")
        private val messengerSources = setOf("telegram", "ayugram", "orgtelegrammessenger", "comayugram", "xyznextaloneayugram", "whatsapp", "comwhatsapp", "comwhatsappw4b")
        private val voiceFileName = Regex("""(?:-?\d+(?:[_-]\d+)*|(?:voice|audio)[_-]\d+(?:[_-]\d+)*)""", RegexOption.IGNORE_CASE)
        private val vkSources = setOf("vk", "vkontakte", "comvkontakteandroid", "vkvideo", "comvkvideo", "вконтакте", "вквидео")
        private val vkNonMusic = setOf("video", "videos", "videocache", "videoaudio", "extractedaudio", "temp", "tmp", "voice", "voicemessages", "видео")
        private val nonMusic = setOf(
            "call", "calls", "callrecord", "callrecords", "callrecording", "callrecordings",
            "callrecorder", "phonerecord", "phonerecordings", "phonerecorder",
            "record", "recorder", "recordings", "recording", "soundrecord",
            "soundrecorder", "soundrecordings", "voicerecord", "voicerecorder",
            "voicerecordings", "voice", "voicenotes", "voicemessages",
            "telegramvoicenotes", "telegramvoice", "whatsappvoice",
            "записидиктофона", "аудиозаписидиктофона",
            "whatsappvoicenotes", "whatsappaudio", "sent", "cache", "audiocache",
            "ringtones", "ringtone", "alarms", "alarm", "notifications", "notification",
            "systemsounds", "ui", "записизвонков", "диктофон", "голосовыесообщения",
        )
    }
}

internal fun scanFolder(volume: String?, relativePath: String?, absolutePath: String?): String? {
    val directory = relativePath ?: absolutePath?.substringBeforeLast('/', "") ?: return null
    val normalized = directory.replace('\\', '/').split('/').map { it.trim() }
        .filter(String::isNotEmpty).joinToString("/").lowercase(Locale.ROOT)
    return "${volume.orEmpty().lowercase(Locale.ROOT)}:$normalized"
}
