package ai.mordecai.shell.terminal

import android.content.Context
import android.view.KeyEvent
import android.view.MotionEvent
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.viewinterop.AndroidView
import com.termux.terminal.TerminalSession
import com.termux.terminal.TerminalSessionClient
import com.termux.view.TerminalView
import com.termux.view.TerminalViewClient
import java.io.File
import java.util.UUID

class MordecaiTerminalSessionClient : TerminalSessionClient {
    override fun onTextChanged(session: TerminalSession) = Unit
    override fun onTitleChanged(session: TerminalSession) = Unit
    override fun onSessionFinished(session: TerminalSession) = Unit
    override fun onCopyTextToClipboard(session: TerminalSession, text: String) = Unit
    override fun onPasteTextFromClipboard(session: TerminalSession) = Unit
    override fun onBell(session: TerminalSession) = Unit
    override fun onColorsChanged(session: TerminalSession) = Unit
    override fun onTerminalCursorStateChange(state: Boolean) = Unit
    override fun getTerminalCursorStyle(): Int? = null
    override fun logError(tag: String, message: String) = Unit
    override fun logWarn(tag: String, message: String) = Unit
    override fun logInfo(tag: String, message: String) = Unit
    override fun logDebug(tag: String, message: String) = Unit
    override fun logVerbose(tag: String, message: String) = Unit
    override fun logStackTraceWithMessage(tag: String, message: String, exception: Exception) = Unit
    override fun logStackTrace(tag: String, exception: Exception) = Unit
}

class MordecaiTerminalViewClient : TerminalViewClient {
    override fun onScale(scale: Float): Float = scale
    override fun onSingleTapUp(e: MotionEvent) = Unit
    override fun shouldBackButtonBeMappedToEscape(): Boolean = false
    override fun shouldEnforceCharBasedInput(): Boolean = false
    override fun shouldUseCtrlSpaceWorkaround(): Boolean = false
    override fun isTerminalViewSelected(): Boolean = true
    override fun copyModeChanged(copyMode: Boolean) = Unit
    override fun onKeyDown(keyCode: Int, e: KeyEvent, session: TerminalSession): Boolean = false
    override fun onKeyUp(keyCode: Int, e: KeyEvent): Boolean = false
    override fun onLongPress(e: MotionEvent): Boolean = false
    override fun readControlKey(): Boolean = false
    override fun readAltKey(): Boolean = false
    override fun readShiftKey(): Boolean = false
    override fun readFnKey(): Boolean = false
    override fun onCodePoint(codePoint: Int, ctrlDown: Boolean, session: TerminalSession): Boolean {
        session.writeCodePoint(ctrlDown, codePoint)
        return true
    }
    override fun onEmulatorSet() = Unit
    override fun logError(tag: String, message: String) = Unit
    override fun logWarn(tag: String, message: String) = Unit
    override fun logInfo(tag: String, message: String) = Unit
    override fun logDebug(tag: String, message: String) = Unit
    override fun logVerbose(tag: String, message: String) = Unit
    override fun logStackTraceWithMessage(tag: String, message: String, exception: Exception) = Unit
    override fun logStackTrace(tag: String, exception: Exception) = Unit
}

@Composable
fun MordecaiTerminal(
    modifier: Modifier = Modifier,
    workingDirectory: File,
) {
    val context = LocalContext.current
    val sessionClient = remember { MordecaiTerminalSessionClient() }
    val viewClient = remember { MordecaiTerminalViewClient() }
    val session = remember(workingDirectory.absolutePath) {
        workingDirectory.mkdirs()
        val shell = if (File("/system/bin/sh").canExecute()) "/system/bin/sh" else "/bin/sh"
        TerminalSession(
            shell,
            workingDirectory.absolutePath,
            arrayOf(shell, "-i"),
            arrayOf("HOME=${context.filesDir.absolutePath}", "TERM=xterm-256color", "LANG=C.UTF-8"),
            null,
            sessionClient,
        )
    }

    // Do NOT finish session on disposal - preserve it for future reuse.
    // The session will be cleaned up explicitly when the app exits or user requests it.
    DisposableEffect(Unit) { onDispose { /* intentionally not calling session.finishIfRunning() to preserve session */ } }

    AndroidView(
        factory = { viewContext -> TerminalView(viewContext, null).apply {
            setTerminalViewClient(viewClient)
            setTextSize(12)
            attachSession(session)
        } },
        update = { view ->
            if (view.currentSession !== session) view.attachSession(session)
            view.updateSize()
        },
        modifier = modifier,
    )
}
