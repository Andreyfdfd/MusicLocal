package io.github.andreyfdfd.musiclocal

import android.content.Intent
import android.content.ActivityNotFoundException
import android.database.ContentObserver
import android.os.Handler
import android.os.Looper
import android.provider.MediaStore
import android.os.Build
import android.net.Uri
import android.os.Bundle
import android.provider.Settings
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.viewModels
import io.github.andreyfdfd.musiclocal.library.LibraryViewModel
import io.github.andreyfdfd.musiclocal.library.audioPermission
import io.github.andreyfdfd.musiclocal.library.canReadAudio
import io.github.andreyfdfd.musiclocal.ui.LunarFlowTheme
import io.github.andreyfdfd.musiclocal.ui.MusicHome

class MainActivity : ComponentActivity() {
    private val model by viewModels<LibraryViewModel>()
    private val mediaHandler = Handler(Looper.getMainLooper())
    private val refreshMedia = Runnable { if (observingMedia) model.refresh() }
    private var observingMedia = false
    private var activityVisible = false
    private val mediaObserver = object : ContentObserver(mediaHandler) {
        override fun onChange(selfChange: Boolean) {
            if (!observingMedia) return
            mediaHandler.removeCallbacks(refreshMedia)
            mediaHandler.postDelayed(refreshMedia, 1200L)
        }
    }

    private fun observeMedia() {
        if (!activityVisible || observingMedia || !canReadAudio()) return
        try {
            contentResolver.registerContentObserver(MediaStore.Audio.Media.EXTERNAL_CONTENT_URI, true, mediaObserver)
            observingMedia = true
        } catch (_: SecurityException) {
            // Permission may have changed between the check and registration.
        }
    }

    private val requestAudio = registerForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
        if (granted) {
            model.playback.requestRestore()
            observeMedia()
        }
        model.refresh()
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge(SystemBarStyle.dark(0), SystemBarStyle.dark(0))
        setContent {
            LunarFlowTheme {
                MusicHome(model, { requestAudio.launch(audioPermission) }, ::openSettings, ::openLanguageSettings)
            }
        }
    }

    override fun onResume() {
        super.onResume()
        observeMedia()
        model.playback.connect()
        model.refresh()
    }

    override fun onStart() {
        super.onStart()
        activityVisible = true
        model.playback.setVisible(true)
    }

    override fun onStop() {
        activityVisible = false
        if (observingMedia) {
            contentResolver.unregisterContentObserver(mediaObserver)
            observingMedia = false
        }
        mediaHandler.removeCallbacks(refreshMedia)
        model.playback.setVisible(false)
        super.onStop()
    }

    private fun openLanguageSettings() {
        val intent = if (Build.VERSION.SDK_INT >= 33) {
            Intent(Settings.ACTION_APP_LOCALE_SETTINGS, Uri.fromParts("package", packageName, null))
        } else {
            Intent(Settings.ACTION_LOCALE_SETTINGS)
        }
        try {
            startActivity(intent)
        } catch (_: ActivityNotFoundException) {
            startActivity(Intent(Settings.ACTION_LOCALE_SETTINGS))
        }
    }

    private fun openSettings() {
        val uri = Uri.fromParts("package", packageName, null)
        startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, uri))
    }
}
