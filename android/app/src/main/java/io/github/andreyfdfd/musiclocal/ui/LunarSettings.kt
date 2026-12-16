package io.github.andreyfdfd.musiclocal.ui

import android.content.ActivityNotFoundException
import android.content.Intent
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.net.toUri
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.compose.runtime.getValue
import io.github.andreyfdfd.musiclocal.BuildConfig
import io.github.andreyfdfd.musiclocal.library.LibraryViewModel
import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import io.github.andreyfdfd.musiclocal.MotionMode
import io.github.andreyfdfd.musiclocal.R

@Composable
internal fun LunarSettings(
    model: LibraryViewModel,
    motion: MotionMode?,
    onMotion: (MotionMode) -> Unit,
    onRefresh: () -> Unit,
    onPermissions: () -> Unit,
    onLanguage: () -> Unit,
) {
    val context = LocalContext.current
    val profileBusy by model.profileBusy.collectAsStateWithLifecycle()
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
                    selected = motion == mode, enabled = motion != null,
                    onClick = { onMotion(mode) }, label = { Text(stringResource(label)) },
                )
            }
        }
        TextButton(onClick = onLanguage) { Text(stringResource(R.string.language)) }
        TextButton(onClick = onRefresh) { Text(stringResource(R.string.refresh)) }
        TextButton(onClick = onPermissions) { Text(stringResource(R.string.app_permissions)) }
        TextButton(onClick = { importDocument.launch(arrayOf("application/json", "text/plain", "application/octet-stream")) }, enabled = !profileBusy) {
            Text(stringResource(R.string.profile_import))
        }
        TextButton(onClick = { export.launch("music-local-profile.json") }, enabled = !profileBusy) {
            Text(stringResource(R.string.profile_export))
        }
        Text(stringResource(R.string.about), style = MaterialTheme.typography.titleLarge)
        Text(stringResource(R.string.license), color = LunarFlow.muted)
        Text("Andreyfdfd · Music Local ${BuildConfig.VERSION_NAME}")
        TextButton(onClick = {
            openLink("https://github.com/Andreyfdfd/MusicLocal")
        }) { Text(stringResource(R.string.open_source)) }
        TextButton(onClick = {
            openLink("https://lunar-web-lovat.vercel.app/")
        }) { Text(stringResource(R.string.lunar_website)) }
        LunarCat(Modifier.align(Alignment.CenterHorizontally))
    }
}

@Composable
internal fun LunarCat(modifier: Modifier = Modifier) {
    Image(
        painter = painterResource(R.drawable.lunar_cat),
        contentDescription = null,
        modifier = modifier.fillMaxWidth().height(132.dp),
    )
}
