package ai.mordecai.shell.update

import android.content.Context
import java.io.File
import java.nio.file.Files
import java.nio.file.StandardCopyOption
import java.util.Base64

class UpdateHistoryStore private constructor(private val file: File) {
    constructor(context: Context) : this(File(context.filesDir, "updates/update-history.json"))

    data class Entry(
        val timestampUtc: Long,
        val fromVersionCode: Long,
        val toVersionCode: Long,
        val status: String,
        val detail: String,
    )

    @Synchronized
    fun record(entry: Entry) {
        file.parentFile?.mkdirs()
        val entries = readEntries().toMutableList()
        entries.add(0, entry)
        val lines = entries.take(100).joinToString("\n") { item ->
            listOf(
                item.timestampUtc,
                item.fromVersionCode,
                item.toVersionCode,
                item.status,
                item.detail,
            ).joinToString("\u001f") { encode(it.toString()) }
        }
        val temp = File(file.absolutePath + ".tmp")
        temp.writeText(lines, Charsets.UTF_8)
        try {
            Files.move(temp.toPath(), file.toPath(), StandardCopyOption.REPLACE_EXISTING, StandardCopyOption.ATOMIC_MOVE)
        } catch (_: Exception) {
            Files.move(temp.toPath(), file.toPath(), StandardCopyOption.REPLACE_EXISTING)
        }
    }

    @Synchronized
    fun readEntries(): List<Entry> {
        if (!file.exists()) return emptyList()
        return try {
            buildList {
                file.readLines(Charsets.UTF_8).forEach { line ->
                    val fields = line.split('\u001f').map(::decode)
                    if (fields.size == 5) {
                        add(Entry(
                            timestampUtc = fields[0].toLongOrNull() ?: -1,
                            fromVersionCode = fields[1].toLongOrNull() ?: -1,
                            toVersionCode = fields[2].toLongOrNull() ?: -1,
                            status = fields[3],
                            detail = fields[4],
                        ))
                    }
                }
            }
        } catch (_: Exception) {
            emptyList()
        }
    }

    companion object {
        fun forFile(file: File): UpdateHistoryStore = UpdateHistoryStore(file)

        private fun encode(value: String): String = Base64.getEncoder().encodeToString(value.toByteArray(Charsets.UTF_8))

        private fun decode(value: String): String = try {
            Base64.getDecoder().decode(value).toString(Charsets.UTF_8)
        } catch (_: Exception) {
            ""
        }
    }
}
