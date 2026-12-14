package ai.mordecai.shell.ui

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class ComposeArchitectureUnitTest {
    @Test
    fun allPrimaryDestinationsHaveValidRoutes() {
        val routes = setOf("home", "chat", "code", "terminal", "projects", "files", "git", "models", "providers", "agents", "devices", "tools", "plugins", "tasks", "history", "diagnostics", "settings")
        assertEquals(routes, AppDestinations.all.map { it.route }.toSet())
        assertTrue(AppDestinations.isValidRoute("chat"))
        assertTrue(AppDestinations.isValidRoute("settings"))
    }

    @Test
    fun unknownAndBlankNavigationDestinationsAreRejected() {
        assertFalse(AppDestinations.isValidRoute(null))
        assertFalse(AppDestinations.isValidRoute(""))
        assertFalse(AppDestinations.isValidRoute("unknown-screen"))
        assertEquals(null, AppDestinations.fromRoute("unknown-screen"))
    }

    @Test
    fun emptyUiStateStartsInLoadingAndHasNoPlaceholderData() {
        val state = AppUiState()
        assertTrue(state.loading)
        assertEquals(null, state.error)
        assertTrue(state.chatMessages.isEmpty())
        assertEquals("", state.chatDraft)
        assertEquals("", state.codeActionOutput)
    }

    @Test
    fun loadingErrorAndEmptyStatesRemainExplicit() {
        val loading = AppUiState(loading = true)
        val error = AppUiState(loading = false, error = "Backend unavailable")
        val empty = AppUiState(loading = false, chatMessages = emptyList())

        assertTrue(loading.loading)
        assertFalse(error.loading)
        assertEquals("Backend unavailable", error.error)
        assertTrue(empty.chatMessages.isEmpty())
    }

    @Test
    fun everyDestinationRemainsReachableThroughNavigationInventory() {
        assertTrue(AppDestinations.all.isNotEmpty())
        assertEquals(AppDestinations.all.size, AppDestinations.all.map { it.route }.distinct().size)
        assertTrue(AppDestinations.all.none { it.label.isBlank() })
        assertTrue(AppDestinations.all.contains(AppDestinations.Settings))
        assertTrue(AppDestinations.all.contains(AppDestinations.Plugins))
    }
}
