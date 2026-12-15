package io.github.andreyfdfd.musiclocal.storage

import androidx.room.migration.AutoMigrationSpec
import androidx.sqlite.db.SupportSQLiteDatabase
import io.github.andreyfdfd.musiclocal.library.searchKey

class NormalizeLibraryMigration : AutoMigrationSpec {
    override fun onPostMigrate(db: SupportSQLiteDatabase) {
        db.compileStatement("UPDATE tracks SET titleKey = ?, artistKey = ?, albumArtistKey = ? WHERE contentUri = ?")
            .use { update ->
                db.query("SELECT contentUri, title, artist FROM tracks").use { rows ->
                    while (rows.moveToNext()) {
                        val artist = searchKey(rows.getString(2))
                        update.bindString(1, searchKey(rows.getString(1)))
                        update.bindString(2, artist)
                        update.bindString(3, artist)
                        update.bindString(4, rows.getString(0))
                        update.executeUpdateDelete()
                    }
                }
            }
    }
}
