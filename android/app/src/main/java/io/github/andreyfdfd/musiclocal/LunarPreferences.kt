package io.github.andreyfdfd.musiclocal

import android.content.Context
import io.github.andreyfdfd.musiclocal.library.ScanRules
import androidx.core.content.edit
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import kotlinx.serialization.json.Json

internal enum class MotionMode { Full, Reduced, Off }

internal enum class LunarToggle(val key: String, val default: Boolean) {
    Wave("wave", true),
    Stardust("stardust", true),
    CatReaction("cat_reaction", true),
    Queue("restore_queue", true),
    Position("restore_position", true),
    Section("restore_section", false),
    Autoplay("autoplay", false),
    RecapAuto("recap_auto", false),
}

internal data class LunarOptions(
    val motion: MotionMode = MotionMode.Full,
    private val enabled: Set<LunarToggle> = LunarToggle.entries.filter { it.default }.toSet(),
    val lastSection: String? = null,
    val recentQueries: List<String> = emptyList(),
    val scanRules: ScanRules = ScanRules(),
) {
    operator fun get(toggle: LunarToggle) = toggle in enabled

    fun withToggle(toggle: LunarToggle, on: Boolean) =
        copy(enabled = if (on) enabled + toggle else enabled - toggle)
}

internal class LunarPreferences(context: Context, scope: CoroutineScope) {
    private val storage = context.getSharedPreferences("lunar_settings", Context.MODE_PRIVATE)
    private val mutableOptions = MutableStateFlow<LunarOptions?>(null)
    val options = mutableOptions.asStateFlow()

    init {
        scope.launch(Dispatchers.IO) {
            val motion = storage.getString("motion", null)
            mutableOptions.value = LunarOptions(
                MotionMode.entries.firstOrNull { it.name == motion } ?: MotionMode.Full,
                LunarToggle.entries.filter { storage.getBoolean(it.key, it.default) }.toSet(),
                storage.getString("last_section", null),
                try {
                    Json.decodeFromString<List<String>>(storage.getString("recent_queries", "[]") ?: "[]").take(8)
                } catch (_: IllegalArgumentException) {
                    emptyList()
                },
                ScanRules(
                    storage.getBoolean("smart_scan", true),
                    storage.getStringSet("music_folders", emptySet()).orEmpty().toSet(),
                    storage.getStringSet("excluded_folders", emptySet()).orEmpty().toSet(),
                    storage.getInt("minimum_seconds", 0).coerceIn(0, 300),
                    storage.getStringSet("excluded_uris", emptySet()).orEmpty().toSet(),
                ),
            )
        }
    }

    fun setScanRules(rules: ScanRules) {
        val current = mutableOptions.value ?: return
        storage.edit {
            putBoolean("smart_scan", rules.smart)
            putStringSet("music_folders", rules.musicFolders)
            putStringSet("excluded_folders", rules.excludedFolders)
            putInt("minimum_seconds", rules.minimumSeconds)
            putStringSet("excluded_uris", rules.excludedUris)
        }
        mutableOptions.value = current.copy(scanRules = rules)
    }

    fun setMotion(mode: MotionMode) {
        val current = mutableOptions.value ?: return
        mutableOptions.value = current.copy(motion = mode)
        storage.edit { putString("motion", mode.name) }
    }

    fun set(toggle: LunarToggle, on: Boolean) {
        val current = mutableOptions.value ?: return
        mutableOptions.value = current.withToggle(toggle, on)
        storage.edit { putBoolean(toggle.key, on) }
    }

    fun rememberSearch(query: String) {
        val current = mutableOptions.value ?: return
        val term = query.trim().take(200).takeIf { it.isNotBlank() } ?: return
        saveSearches(current, (listOf(term) + current.recentQueries.filterNot { it.equals(term, ignoreCase = true) }).take(8))
    }

    fun clearSearchHistory() {
        val current = mutableOptions.value ?: return
        saveSearches(current, emptyList())
    }

    private fun saveSearches(current: LunarOptions, queries: List<String>) {
        if (queries == current.recentQueries) return
        mutableOptions.value = current.copy(recentQueries = queries)
        storage.edit { putString("recent_queries", Json.encodeToString(queries)) }
    }

    fun rememberSection(section: String) {
        val current = mutableOptions.value ?: return
        if (!current[LunarToggle.Section] || current.lastSection == section) return
        mutableOptions.value = current.copy(lastSection = section)
        storage.edit { putString("last_section", section) }
    }
}
