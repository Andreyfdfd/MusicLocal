package io.github.andreyfdfd.musiclocal.mix

import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json
import java.text.Normalizer
import java.util.Locale

@Serializable
internal data class GenreCategory(val id: String, val label: String, val aliases: List<String>)

internal class GenreRules private constructor(val categories: List<GenreCategory>) {
    private val aliases = buildMap {
        categories.forEachIndexed { priority, category ->
            category.aliases.forEach { putIfAbsent(normalize(it), priority) }
        }
    }
    private val maxWords = aliases.keys.maxOf { it.count { char -> char == ' ' } + 1 }

    fun classify(genre: String?): String {
        val normalized = normalize(genre.orEmpty())
        aliases[normalized]?.let { return categories[it].id }
        val words = normalized.split(' ')
        var best = categories.size
        for (start in words.indices) {
            val phrase = StringBuilder()
            for (end in start until minOf(start + maxWords, words.size)) {
                if (end > start) phrase.append(' ')
                phrase.append(words[end])
                val hit = aliases[phrase.toString()] ?: continue
                if (hit == 0) return categories[0].id
                best = minOf(hit, best)
            }
        }
        return categories.getOrNull(best)?.id ?: "other"
    }

    companion object {
        @Serializable
        private data class Mapping(val version: Int, val categories: List<GenreCategory>)

        private val separators = Regex("[^\\p{L}\\p{N}]+")

        private fun normalize(value: String): String =
            Normalizer.normalize(value, Normalizer.Form.NFKC)
                .lowercase(Locale.ROOT).replace('ё', 'е').replace(separators, " ").trim()

        fun parse(json: String): GenreRules {
            val mapping = Json.decodeFromString<Mapping>(json)
            require(mapping.version == 1) { "Unsupported Lunar Mix genre mapping" }
            return GenreRules(mapping.categories)
        }
    }
}
