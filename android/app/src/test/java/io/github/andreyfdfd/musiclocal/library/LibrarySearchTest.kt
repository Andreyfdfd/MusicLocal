package io.github.andreyfdfd.musiclocal.library

import org.junit.Assert.assertEquals
import org.junit.Test

class LibrarySearchTest {
    @Test
    fun normalizesCyrillicAndCompatibilityCharacters() {
        assertEquals("ёлка 123", searchKey("  ЁЛКА １２３ "))
    }

    @Test
    fun foldsYoOnlyForMatching() {
        assertEquals(searchPattern("Елка"), searchPattern("Ёлка"))
    }

    @Test
    fun treatsSqlWildcardCharactersAsLiteralSearchText() {
        assertEquals("%100\\%\\_\\\\%", searchPattern("100%_\\"))
    }
}
