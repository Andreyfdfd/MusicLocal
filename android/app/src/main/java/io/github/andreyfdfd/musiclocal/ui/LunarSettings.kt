package io.github.andreyfdfd.musiclocal.ui

import android.content.ActivityNotFoundException
import android.content.Intent
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Checkbox
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.unit.dp
import androidx.core.net.toUri
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import io.github.andreyfdfd.musiclocal.BuildConfig
import io.github.andreyfdfd.musiclocal.LunarOptions
import io.github.andreyfdfd.musiclocal.LunarToggle
import io.github.andreyfdfd.musiclocal.MotionMode
import io.github.andreyfdfd.musiclocal.R
import io.github.andreyfdfd.musiclocal.library.LibraryViewModel
import io.github.andreyfdfd.musiclocal.updates.UpdateResult
import java.io.IOException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

@Composable
internal fun LunarSettings(
    model: LibraryViewModel,
    options: LunarOptions?,
    onRefresh: () -> Unit,
    onPermissions: () -> Unit,
    onLanguage: () -> Unit,
) {
    val context = LocalContext.current
    var folderDialog by rememberSaveable { mutableStateOf<String?>(null) }
    val folders by model.scanFolders.collectAsStateWithLifecycle()
    var showLicenses by rememberSaveable { mutableStateOf(false) }
    val profileBusy by model.profileBusy.collectAsStateWithLifecycle()
    val update by model.updateResult.collectAsStateWithLifecycle()
    val checking by model.checkingUpdate.collectAsStateWithLifecycle()
    val importDocument = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri != null) model.importProfile(uri)
    }
    val export = rememberLauncherForActivityResult(ActivityResultContracts.CreateDocument("application/json")) { uri ->
        if (uri != null) model.exportProfile(uri)
    }
    fun openLink(url: String) {
        try {
            context.startActivity(Intent(Intent.ACTION_VIEW, url.toUri()))
        } catch (_: ActivityNotFoundException) {
            android.widget.Toast.makeText(context, R.string.no_browser, android.widget.Toast.LENGTH_SHORT).show()
        }
    }
    Column(
        Modifier.fillMaxWidth().verticalScroll(rememberScrollState()).padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Text(stringResource(R.string.settings), style = MaterialTheme.typography.titleLarge)
        Text(stringResource(R.string.motion), style = MaterialTheme.typography.titleMedium)
        FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            for ((mode, label) in listOf(
                MotionMode.Full to R.string.motion_full,
                MotionMode.Reduced to R.string.motion_reduced,
                MotionMode.Off to R.string.motion_off,
            )) {
                FilterChip(
                    selected = options?.motion == mode, enabled = options != null,
                    onClick = { model.preferences.setMotion(mode) }, label = { Text(stringResource(label)) },
                )
            }
        }
        for ((toggle, label) in listOf(
            LunarToggle.Wave to R.string.settings_wave,
            LunarToggle.Stardust to R.string.settings_stardust,
            LunarToggle.CatReaction to R.string.settings_cat_reaction,
            LunarToggle.Queue to R.string.settings_queue,
            LunarToggle.Position to R.string.settings_position,
            LunarToggle.Autoplay to R.string.settings_autoplay,
            LunarToggle.Section to R.string.settings_section,
            LunarToggle.RecapAuto to R.string.recap_auto,
        )) {
            val enabled = options != null && (toggle !in listOf(LunarToggle.Position, LunarToggle.Autoplay) || options[LunarToggle.Queue])
            val on = options?.get(toggle) == true
            Row(
                Modifier.fillMaxWidth().heightIn(min = 48.dp).toggleable(value = on, enabled = enabled, role = Role.Switch) { model.preferences.set(toggle, it) },
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text(stringResource(label), modifier = Modifier.weight(1f))
                Switch(checked = on, enabled = enabled, onCheckedChange = null)
            }
        }
        TextButton(onClick = ::clearCoverCache) { Text(stringResource(R.string.settings_clear_covers)) }
        TextButton(onClick = onLanguage) { Text(stringResource(R.string.language)) }
        Text(stringResource(R.string.scan_settings), style = MaterialTheme.typography.titleMedium)
        options?.scanRules?.let { rules ->
            Row(
                Modifier.fillMaxWidth().heightIn(min = 48.dp).toggleable(rules.smart, role = Role.Switch) {
                    model.setScanRules(rules.copy(smart = it))
                },
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text(stringResource(R.string.scan_smart), Modifier.weight(1f))
                Switch(rules.smart, onCheckedChange = null)
            }
            Text(stringResource(if (rules.smart) R.string.scan_smart_hint else R.string.scan_full_hint))
            TextButton(onClick = { folderDialog = "music" }) {
                Text(stringResource(R.string.scan_music_folders, rules.musicFolders.size))
            }
            TextButton(onClick = { folderDialog = "excluded" }) {
                Text(stringResource(R.string.scan_excluded_folders, rules.excludedFolders.size))
            }
            if (rules.excludedUris.isNotEmpty()) TextButton(
                onClick = { model.setScanRules(rules.copy(excludedUris = emptySet())) },
            ) { Text(stringResource(R.string.scan_restore_tracks, rules.excludedUris.size)) }
            Text(stringResource(R.string.scan_min_duration))
            FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                for (seconds in listOf(0, 5, 10, 15, 30, 45, 60, 90, 120, 180, 240, 300)) {
                    FilterChip(selected = rules.minimumSeconds == seconds,
                        onClick = { model.setScanRules(rules.copy(minimumSeconds = seconds)) },
                        label = { Text(if (seconds == 0) stringResource(R.string.scan_duration_off) else "${seconds / 60}:${(seconds % 60).toString().padStart(2, '0')}") })
                }
            }
            folderDialog?.let { choice ->
                val music = choice == "music"
                FolderPicker(
                    if (music) R.string.scan_choose_music else R.string.scan_choose_excluded,
                    folders, if (music) rules.musicFolders else rules.excludedFolders,
                    onDismiss = { folderDialog = null },
                ) { selected ->
                    model.setScanRules(if (music) rules.copy(musicFolders = selected) else rules.copy(excludedFolders = selected))
                    folderDialog = null
                }
            }
        }
        TextButton(onClick = onRefresh) { Text(stringResource(R.string.refresh)) }
        TextButton(onClick = onPermissions) { Text(stringResource(R.string.app_permissions)) }
        TextButton(onClick = { importDocument.launch(arrayOf("application/json", "text/plain", "application/octet-stream")) }, enabled = !profileBusy) {
            Text(stringResource(R.string.profile_import))
        }
        TextButton(onClick = { export.launch("music-local-profile.json") }, enabled = !profileBusy) {
            Text(stringResource(R.string.profile_export))
        }
        Text(stringResource(R.string.updates), style = MaterialTheme.typography.titleMedium)
        TextButton(onClick = model::checkUpdates, enabled = !checking) {
            Text(stringResource(if (checking) R.string.updates_checking else R.string.updates_check))
        }
        if (!checking) when (val status = update) {
            is UpdateResult.Available -> {
                LunarCat(variant = CatVariant.Gift, motion = options?.motion, react = options?.get(LunarToggle.CatReaction) == true)
                Text(stringResource(R.string.updates_available, status.release.version))
                status.release.apkUrl?.let { url ->
                    TextButton(onClick = { openLink(url) }) { Text(stringResource(R.string.updates_download_apk)) }
                    Text("SHA-256 ${status.release.sha256}", style = MaterialTheme.typography.bodySmall)
                }
                TextButton(onClick = { openLink(status.release.url) }) {
                    Text(stringResource(R.string.updates_release))
                }
            }
            UpdateResult.Current -> Text(stringResource(R.string.updates_current))
            UpdateResult.NoAndroidRelease -> Text(stringResource(R.string.updates_no_android))
            UpdateResult.NetworkError -> Text(stringResource(R.string.updates_network))
            UpdateResult.RateLimited -> Text(stringResource(R.string.updates_rate))
            UpdateResult.InvalidResponse -> Text(stringResource(R.string.updates_invalid))
            null -> Unit
        }
        Text(stringResource(R.string.about), style = MaterialTheme.typography.titleLarge)
        Text(stringResource(R.string.license), color = LunarFlow.muted)
        Text("Andreyfdfd · Music Local ${BuildConfig.VERSION_NAME}")
        TextButton(onClick = { showLicenses = true }) { Text(stringResource(R.string.licenses)) }
        TextButton(onClick = {
            openLink("https://github.com/Andreyfdfd/MusicLocal")
        }) { Text(stringResource(R.string.open_source)) }
        TextButton(onClick = {
            openLink("https://lunar-web-lovat.vercel.app/")
        }) { Text(stringResource(R.string.lunar_website)) }
        LunarCat(Modifier.align(Alignment.CenterHorizontally), variant = CatVariant.About, motion = options?.motion, react = options?.get(LunarToggle.CatReaction) == true)
    }
    if (showLicenses) LicensesDialog { showLicenses = false }
}

@Composable
private fun LicensesDialog(onClose: () -> Unit) {
    val context = LocalContext.current.applicationContext
    val notices by produceState<String?>(null, context) {
        value = withContext(Dispatchers.IO) {
            try {
                listOf("NOTICE.txt", "Music-Local-MIT.txt", "Apache-2.0.txt").joinToString("\n\n") { name ->
                    context.assets.open("licenses/$name").bufferedReader().use { it.readText() }
                }
            } catch (_: IOException) {
                ""
            }
        }
    }
    AlertDialog(
        onDismissRequest = onClose,
        title = { Text(stringResource(R.string.licenses)) },
        text = {
            Column(Modifier.verticalScroll(rememberScrollState())) {
                Text(notices?.ifEmpty { stringResource(R.string.licenses_unavailable) } ?: stringResource(R.string.loading))
            }
        },
        confirmButton = { TextButton(onClick = onClose) { Text(stringResource(R.string.back)) } },
    )
}

@Composable
private fun FolderPicker(
    title: Int, folders: Set<String>, current: Set<String>,
    onDismiss: () -> Unit, onSave: (Set<String>) -> Unit,
) {
    var selected by rememberSaveable { mutableStateOf<List<String>>(ArrayList(current)) }
    val choices = (folders + current).sorted()
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(stringResource(title)) },
        text = {
            if (choices.isEmpty()) Text(stringResource(R.string.scan_no_folders))
            else LazyColumn(Modifier.heightIn(max = 360.dp)) {
                items(choices, key = { it }) { folder ->
                    val checked = folder in selected
                    Row(
                        Modifier.fillMaxWidth().heightIn(min = 48.dp).toggleable(checked, role = Role.Checkbox) {
                            selected = ArrayList(if (it) selected + folder else selected - folder)
                        },
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Checkbox(checked, onCheckedChange = null)
                        val path = folder.substringAfter(':').ifEmpty { "/" }
                        val volume = folder.substringBefore(':')
                        Text(if (volume.isEmpty()) path else "$path · $volume")
                    }
                }
            }
        },
        confirmButton = { TextButton(onClick = { onSave(selected.toSet()) }) { Text(stringResource(R.string.scan_apply)) } },
        dismissButton = { TextButton(onClick = onDismiss) { Text(stringResource(R.string.back)) } },
    )
}
