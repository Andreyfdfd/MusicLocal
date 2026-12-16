package io.github.andreyfdfd.musiclocal.ui

import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.hasClickAction
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.junit4.v2.createAndroidComposeRule
import androidx.compose.ui.test.onLast
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.test.ext.junit.runners.AndroidJUnit4
import io.github.andreyfdfd.musiclocal.MainActivity
import io.github.andreyfdfd.musiclocal.R
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class LunarNavigationTest {
    @get:Rule val compose = createAndroidComposeRule<MainActivity>()

    @Test
    fun opensSearchCollectionAndSettingsFromThePersistentNavigation() {
        open(R.string.search)
        compose.onNodeWithText(label(R.string.search_library)).assertIsDisplayed()

        open(R.string.collection)
        compose.onNodeWithText(label(R.string.albums)).assertIsDisplayed()

        open(R.string.settings)
        compose.onNodeWithText(label(R.string.motion)).assertIsDisplayed()

        open(R.string.home)
        compose.onNodeWithText(label(R.string.lunar_mix)).assertIsDisplayed()
    }

    private fun label(id: Int) = compose.activity.getString(id)

    private fun open(id: Int) {
        compose.onAllNodes(hasText(label(id)) and hasClickAction()).onLast().performClick()
    }
}
