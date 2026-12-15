package ai.mordecai.shell

import android.content.Context
import android.content.Intent
import android.os.Bundle
import android.speech.RecognitionListener
import android.speech.RecognizerIntent
import android.speech.SpeechRecognizer

class SpeechCommandProcessor(
    private val context: Context,
    private val onCommandHeard: (String) -> Unit,
    private val onFailure: (String) -> Unit,
    private val onTranscript: (String) -> Unit = {},
) {
    private var speechRecognizer: SpeechRecognizer? = null
    private var active = false
    private var generation = 0L

    fun startListening() {
        if (!SpeechRecognizer.isRecognitionAvailable(context) || active) {
            onFailure("Speech recognition is unavailable on this device.")
            return
        }
        val recognizer = SpeechRecognizer.createSpeechRecognizer(context)
        val currentGeneration = ++generation
        speechRecognizer = recognizer
        active = true
        recognizer.setRecognitionListener(listenerFor(currentGeneration))
        val intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).apply {
            putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
            putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, true)
            putExtra(RecognizerIntent.EXTRA_PREFER_OFFLINE, false)
            putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 1)
        }
        speechRecognizer?.startListening(intent)
    }

    fun stop() {
        active = false
        generation++
        speechRecognizer?.stopListening()
        speechRecognizer?.cancel()
        speechRecognizer?.destroy()
        speechRecognizer = null
    }

    private fun listenerFor(expectedGeneration: Long): RecognitionListener = object : RecognitionListener {
        private fun current(): Boolean = active && generation == expectedGeneration

        override fun onResults(results: Bundle) {
            if (!current()) return
            val match = results.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION).orEmpty().firstOrNull()?.trim()
            stop()
            if (match.isNullOrBlank()) {
                onFailure("No command was heard.")
            } else {
                onCommandHeard(match)
            }
        }

        override fun onError(error: Int) {
            if (!current()) return
            stop()
            onFailure("Speech recognition error: $error")
        }

        override fun onReadyForSpeech(params: Bundle) = Unit

        override fun onBeginningOfSpeech() = Unit

        override fun onRmsChanged(rmsdB: Float) = Unit

        override fun onBufferReceived(buffer: ByteArray) = Unit

        override fun onEndOfSpeech() = Unit

        override fun onPartialResults(partialResults: Bundle) {
            if (!current()) return
            val match = partialResults.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION).orEmpty().firstOrNull()?.trim()
            if (!match.isNullOrBlank()) {
                onTranscript(match)
            }
        }

        override fun onEvent(eventType: Int, params: Bundle) = Unit
    }
}