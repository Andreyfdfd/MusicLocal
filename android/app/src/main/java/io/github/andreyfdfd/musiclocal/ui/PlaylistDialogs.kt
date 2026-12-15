package io.github.andreyfdfd.musiclocal.ui

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import io.github.andreyfdfd.musiclocal.R
import io.github.andreyfdfd.musiclocal.library.LibraryViewModel
import io.github.andreyfdfd.musiclocal.library.PlaylistDialog

@Composable
internal fun PlaylistDialogs(model: LibraryViewModel) {
    val dialog by model.dialog.collectAsStateWithLifecycle()
    val close = { model.showDialog(null) }
    when (val active = dialog) {
        null -> Unit
        is PlaylistDialog.Edit -> PlaylistNameDialog(active, close, model::savePlaylist)
        is PlaylistDialog.Delete -> AlertDialog(
            onDismissRequest = close,
            title = { Text(stringResource(R.string.delete_playlist)) },
            text = { Text(stringResource(R.string.confirm_delete_playlist, active.playlist.name)) },
            confirmButton = {
                TextButton(onClick = { model.deletePlaylist(active.playlist) }) {
                    Text(stringResource(R.string.delete), color = LunarFlow.danger)
                }
            },
            dismissButton = { TextButton(onClick = close) { Text(stringResource(R.string.cancel)) } },
        )
        is PlaylistDialog.Pick -> {
            val playlists by model.playlists.collectAsStateWithLifecycle()
            AlertDialog(
                onDismissRequest = close,
                title = { Text(stringResource(R.string.add_to_playlist)) },
                text = {
                    Column {
                        Text(active.track.title, style = MaterialTheme.typography.bodyMedium, color = LunarFlow.muted)
                        if (playlists.isEmpty()) {
                            Text(stringResource(R.string.playlists_empty), modifier = Modifier.padding(top = 12.dp))
                        } else {
                            LazyColumn(Modifier.fillMaxWidth().heightIn(max = 300.dp).padding(top = 8.dp)) {
                                items(playlists, key = { it.id }, contentType = { "playlist-choice" }) { playlist ->
                                    Text(
                                        playlist.name,
                                        modifier = Modifier.fillMaxWidth()
                                            .clickable(role = Role.Button) { model.addToPlaylist(playlist, active.track) }
                                            .heightIn(min = 48.dp).padding(vertical = 12.dp),
                                    )
                                }
                            }
                        }
                    }
                },
                confirmButton = {
                    TextButton(onClick = { model.showDialog(PlaylistDialog.Edit(firstTrack = active.track)) }) {
                        Text(stringResource(R.string.create_playlist))
                    }
                },
                dismissButton = { TextButton(onClick = close) { Text(stringResource(R.string.cancel)) } },
            )
        }
    }
}

@Composable
private fun PlaylistNameDialog(
    edit: PlaylistDialog.Edit,
    close: () -> Unit,
    save: (PlaylistDialog.Edit, String) -> Unit,
) {
    var name by rememberSaveable(edit.playlist?.id, edit.firstTrack?.key) {
        mutableStateOf(edit.playlist?.name.orEmpty())
    }
    val tooLong = name.trim().let { it.codePointCount(0, it.length) > 160 }
    val headline = if (edit.playlist == null) R.string.create_playlist else R.string.rename_playlist
    AlertDialog(
        onDismissRequest = close,
        title = { Text(stringResource(headline)) },
        text = {
            OutlinedTextField(
                name, { name = it }, modifier = Modifier.fillMaxWidth(),
                label = { Text(stringResource(R.string.playlist_name)) },
                singleLine = true,
                isError = tooLong,
                keyboardOptions = KeyboardOptions(imeAction = ImeAction.Done),
                supportingText = if (tooLong) {
                    { Text(stringResource(R.string.playlist_name_limit)) }
                } else null,
            )
        },
        confirmButton = {
            TextButton(onClick = { save(edit, name) }, enabled = name.isNotBlank() && !tooLong) {
                Text(stringResource(R.string.save))
            }
        },
        dismissButton = { TextButton(onClick = close) { Text(stringResource(R.string.cancel)) } },
    )
}
