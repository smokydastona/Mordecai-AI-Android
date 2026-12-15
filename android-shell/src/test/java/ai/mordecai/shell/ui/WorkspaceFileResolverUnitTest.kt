package ai.mordecai.shell.ui

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.Assume.assumeNoException
import org.junit.rules.TemporaryFolder
import java.io.File
import java.io.IOException
import java.nio.file.Files

class WorkspaceFileResolverUnitTest {
    @get:Rule
    val temporary = TemporaryFolder()

    @Test
    fun resolvesNormalizedRelativeFilesInsideWorkspace() {
        val workspace = temporary.newFolder("workspace")

        val resolved = WorkspaceFileResolver.resolve(workspace, "src/../README.md")

        assertEquals(File(workspace, "README.md").canonicalFile, resolved)
    }

    @Test
    fun rejectsParentTraversalAndSiblingPrefixPaths() {
        val workspace = temporary.newFolder("workspace")
        val sibling = File(workspace.parentFile, "${workspace.name}-outside").apply { mkdirs() }

        assertRejected(workspace, "../outside/secret.txt")
        assertRejected(workspace, "../${sibling.name}/secret.txt")
    }

    @Test
    fun rejectsAbsolutePathsAndWorkspaceRootAsFileTarget() {
        val workspace = temporary.newFolder("workspace")

        assertRejected(workspace, File(temporary.root, "outside.txt").absolutePath)
        assertRejected(workspace, ".")
        assertRejected(workspace, " ")
    }

    @Test
    fun rejectsSymlinkThatResolvesOutsideWorkspace() {
        val workspace = temporary.newFolder("workspace")
        val outside = temporary.newFolder("outside")
        val link = File(workspace, "external")
        try {
            Files.createSymbolicLink(link.toPath(), outside.toPath())
        } catch (error: IOException) {
            assumeNoException(error)
        } catch (error: UnsupportedOperationException) {
            assumeNoException(error)
        } catch (error: SecurityException) {
            assumeNoException(error)
        }

        assertRejected(workspace, "external/secret.txt")
    }

    private fun assertRejected(workspace: File, path: String) {
        try {
            WorkspaceFileResolver.resolve(workspace, path)
            throw AssertionError("Expected workspace path to be rejected: $path")
        } catch (error: SecurityException) {
            assertTrue(error.message?.isNotBlank() == true)
        }
    }
}
