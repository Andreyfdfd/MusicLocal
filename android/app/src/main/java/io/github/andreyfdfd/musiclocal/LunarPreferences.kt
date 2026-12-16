package io.github.andreyfdfd.musiclocal

import android.content.Context
import androidx.core.content.edit
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

internal enum class MotionMode { Full, Reduced, Off }

internal class LunarPreferences(context: Context, scope: CoroutineScope) {
    private val storage = context.getSharedPreferences("lunar_settings", Context.MODE_PRIVATE)
    private val mutableMotion = MutableStateFlow<MotionMode?>(null)
    val motion = mutableMotion.asStateFlow()

    init {
        scope.launch(Dispatchers.IO) {
            val name = storage.getString("motion", null)
            mutableMotion.value = MotionMode.entries.firstOrNull { it.name == name } ?: MotionMode.Full
        }
    }

    fun setMotion(mode: MotionMode) {
        if (mutableMotion.value == null) return
        mutableMotion.value = mode
        storage.edit { putString("motion", mode.name) }
    }
}
