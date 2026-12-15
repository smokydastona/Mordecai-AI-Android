package ai.mordecai.shell

import android.content.Context
import android.content.Intent
import android.os.Bundle
import android.speech.RecognitionListener
import android.speech.RecognizerIntent
import android.speech.SpeechRecognizer

class WakePhraseManager(
    private val context: Context,
    private val phrase: String,
    private val onWakePhraseHeard: () -> Unit,
    private val onWakeTranscript: (String) -> Unit = {},
) {
    private var speechRecognizer: SpeechRecognizer? = null
    private var active = false
    private var generation = 0L
    private var wakeDelivered = false

    fun start() {
        if (!SpeechRecognizer.isRecognitionAvailable(context) || active) {
            return
        }
        val recognizer = SpeechRecognizer.createSpeechRecognizer(context)
        val currentGeneration = ++generation
        speechRecognizer = recognizer
        active = true
        recognizer.setRecognitionListener(listenerFor(currentGeneration))
        beginListening()
    }

    fun stop() {
        active = false
        generation++
        speechRecognizer?.stopListening()
        speechRecognizer?.cancel()
        speechRecognizer?.destroy()
        speechRecognizer = null
    }

    private fun beginListening() {
        if (!active) {
            return
        }
        wakeDelivered = false
        val intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).apply {
            putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
            putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, true)
            putExtra(RecognizerIntent.EXTRA_PREFER_OFFLINE, false)
        }
        speechRecognizer?.startListening(intent)
    }

    private fun listenerFor(expectedGeneration: Long): RecognitionListener = object : RecognitionListener {
        private fun current(): Boolean = active && generation == expectedGeneration

        private fun deliverWake(results: Bundle) {
            if (!current() || wakeDelivered) return
            val matches = results.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION).orEmpty()
            val wakeMatch = matches.firstOrNull { it.contains(phrase, ignoreCase = true) } ?: return
            wakeDelivered = true
            onWakeTranscript(wakeMatch)
            if (current()) onWakePhraseHeard()
        }

        override fun onPartialResults(partialResults: Bundle) {
            deliverWake(partialResults)
        }

        override fun onResults(results: Bundle) {
            if (!current()) return
            deliverWake(results)
            if (current()) beginListening()
        }

        override fun onError(error: Int) {
            if (current()) beginListening()
        }

        override fun onReadyForSpeech(params: Bundle) = Unit

        override fun onBeginningOfSpeech() = Unit

        override fun onRmsChanged(rmsdB: Float) = Unit

        override fun onBufferReceived(buffer: ByteArray) = Unit

        override fun onEndOfSpeech() = Unit

        override fun onEvent(eventType: Int, params: Bundle) = Unit
    }
}