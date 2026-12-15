package ai.mordecai.shell.ui

import java.io.File
import java.nio.file.Paths

internal object WorkspaceFileResolver {
    fun resolve(workspaceRoot: File, relativePath: String): File {
        if (relativePath.isBlank()) {
            throw SecurityException("A workspace-relative file path is required")
        }

        val requestedPath = Paths.get(relativePath)
        if (requestedPath.isAbsolute) {
            throw SecurityException("Absolute paths are not allowed")
        }

        val root = workspaceRoot.canonicalFile.toPath()
        val normalized = root.resolve(requestedPath).normalize()
        requireWithin(root, normalized)

        val canonical = normalized.toFile().canonicalFile.toPath()
        requireWithin(root, canonical)
        return canonical.toFile()
    }

    private fun requireWithin(root: java.nio.file.Path, candidate: java.nio.file.Path) {
        if (candidate == root || !candidate.startsWith(root)) {
            throw SecurityException("Path escapes workspace")
        }
    }
}
