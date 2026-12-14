package ai.mordecai.shell.editor

import android.content.Context
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.viewinterop.AndroidView
import io.github.rosemoe.sora.text.Content
import io.github.rosemoe.sora.text.ContentListener
import io.github.rosemoe.sora.widget.CodeEditor

class MordecaiCodeEditor(context: Context) : CodeEditor(context) {
    var suppressTextCallback = false

    init {
        isWordwrap = false
        isHighlightCurrentLine = true
        setLineNumberEnabled(true)
        setTextSize(15f)
    }

    fun setTextWithoutCallback(value: String) {
        suppressTextCallback = true
        try {
            setText(value)
        } finally {
            suppressTextCallback = false
        }
    }

    fun addTextListener(onChanged: (String) -> Unit) {
        getText().addContentListener(object : ContentListener {
            override fun beforeReplace(content: Content) = Unit
            override fun afterInsert(content: Content, startLine: Int, startColumn: Int, endLine: Int, endColumn: Int, insertedContent: CharSequence) {
                if (!suppressTextCallback) onChanged(content.toString())
            }
            override fun afterDelete(content: Content, startLine: Int, startColumn: Int, endLine: Int, endColumn: Int, deletedContent: CharSequence) {
                if (!suppressTextCallback) onChanged(content.toString())
            }
        })
    }
}

@Composable
fun MordecaiEditor(
    text: String,
    modifier: Modifier = Modifier,
    onTextChanged: (String) -> Unit = {},
) {
    AndroidView(
        factory = { context -> MordecaiCodeEditor(context).apply {
            setTextWithoutCallback(text)
            addTextListener(onTextChanged)
        } },
        update = { editor ->
            if (editor.getText().toString() != text) editor.setTextWithoutCallback(text)
        },
        modifier = modifier,
    )
}
