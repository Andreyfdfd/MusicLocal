package io.github.andreyfdfd.musiclocal.ui

import android.app.Activity
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.provider.DocumentsContract
import android.provider.MediaStore
import android.widget.Toast
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.IntentSenderRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.*
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import io.github.andreyfdfd.musiclocal.R
import io.github.andreyfdfd.musiclocal.library.LibraryTrack
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

@Composable
internal fun TrackFileActions(track: LibraryTrack, action: String?, close: () -> Unit, changed: () -> Unit) {
    val context = LocalContext.current
    val uri = Uri.parse(track.contentUri ?: return)
    val launcher = rememberLauncherForActivityResult(ActivityResultContracts.StartIntentSenderForResult()) {
        if (it.resultCode == Activity.RESULT_OK) changed()
    }
    var path by remember(uri, action) { mutableStateOf<String?>(null) }
    LaunchedEffect(uri, action) {
        if (action != null) path = withContext(Dispatchers.IO) {
            runCatching {
                context.contentResolver.query(uri, arrayOf(MediaStore.MediaColumns.DATA), null, null, null)?.use {
                    if (it.moveToFirst()) it.getString(0) else null
                }
            }.getOrNull()
        }
    }
    if (action == "location") AlertDialog(
        onDismissRequest = close,
        title = { Text(stringResource(R.string.file_location)) },
        text = { Text(path ?: track.title) },
        confirmButton = {
            TextButton(enabled = path != null, onClick = {
                val file = path ?: return@TextButton
                val parent = file.substringBeforeLast('/')
                val prefix = "/storage/emulated/0/"
                val doc = if (parent.startsWith(prefix)) "primary:" + parent.removePrefix(prefix) else null
                val opened = doc != null && runCatching {
                    val folder = DocumentsContract.buildDocumentUri("com.android.externalstorage.documents", doc)
                    context.startActivity(Intent(Intent.ACTION_VIEW).setDataAndType(folder, DocumentsContract.Document.MIME_TYPE_DIR).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION))
                }.isSuccess
                if (!opened) {
                    (context.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager).setPrimaryClip(ClipData.newPlainText("Path", file))
                    Toast.makeText(context, R.string.file_path_copied, Toast.LENGTH_LONG).show()
                }
                close()
            }) { Text(stringResource(R.string.file_open_folder)) }
        },
        dismissButton = { TextButton(onClick = close) { Text(stringResource(android.R.string.cancel)) } },
    )
    if (action == "delete") AlertDialog(
        onDismissRequest = close,
        title = { Text(stringResource(R.string.file_delete)) },
        text = { Text(track.title + "\n" + (path ?: "") + "\n\n" + stringResource(R.string.file_delete_warning)) },
        confirmButton = { TextButton(onClick = {
            if (android.os.Build.VERSION.SDK_INT >= 30 && uri.scheme == "content" && uri.authority == "media") {
                runCatching {
                    val request = MediaStore.createDeleteRequest(context.contentResolver, listOf(uri))
                    launcher.launch(IntentSenderRequest.Builder(request.intentSender).build())
                }.onFailure { Toast.makeText(context, R.string.file_delete_error, Toast.LENGTH_LONG).show() }
            }
            close()
        }) { Text(stringResource(R.string.file_continue)) } },
        dismissButton = { TextButton(onClick = close) { Text(stringResource(android.R.string.cancel)) } },
    )
}
