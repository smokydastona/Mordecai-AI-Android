package ai.mordecai.shell

import android.content.Intent
import android.content.pm.ResolveInfo
import android.os.Bundle
import android.os.Looper
import android.speech.RecognitionService
import android.speech.SpeechRecognizer
import org.junit.Assert.assertEquals
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.Shadows.shadowOf
import org.robolectric.shadows.ShadowSpeechRecognizer

@RunWith(RobolectricTestRunner::class)
class SpeechCommandProcessorUnitTest {
    @Before
    fun enableRecognition() {
        val context = RuntimeEnvironment.getApplication()
        shadowOf(context.packageManager).addResolveInfoForIntent(
            Intent(RecognitionService.SERVICE_INTERFACE),
            ResolveInfo(),
        )
    }

    private fun transcript(text: String): Bundle = Bundle().apply {
        putStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION, arrayListOf(text))
    }

    @Test
    fun stoppedRecognizerCannotDeliverOrInterruptNewSession() {
        val commands = mutableListOf<String>()
        val partials = mutableListOf<String>()
        val failures = mutableListOf<String>()
        val processor = SpeechCommandProcessor(
            RuntimeEnvironment.getApplication(), commands::add, failures::add, partials::add,
        )
        processor.startListening()
        shadowOf(Looper.getMainLooper()).idle()
        val first = shadowOf(ShadowSpeechRecognizer.getLatestSpeechRecognizer())
        processor.stop()
        processor.startListening()
        shadowOf(Looper.getMainLooper()).idle()
        val second = shadowOf(ShadowSpeechRecognizer.getLatestSpeechRecognizer())

        first.triggerOnPartialResults(transcript("stale partial"))
        first.triggerOnResults(transcript("stale command"))
        first.triggerOnError(SpeechRecognizer.ERROR_CLIENT)
        second.triggerOnPartialResults(transcript("new partial"))
        second.triggerOnResults(transcript("new command"))

        assertEquals(listOf("new partial"), partials)
        assertEquals(listOf("new command"), commands)
        assertEquals(emptyList<String>(), failures)
    }

    @Test
    fun repeatedResultsAfterCompletionAreIgnored() {
        val commands = mutableListOf<String>()
        val failures = mutableListOf<String>()
        val processor = SpeechCommandProcessor(
            RuntimeEnvironment.getApplication(), commands::add, failures::add,
        )
        processor.startListening()
        shadowOf(Looper.getMainLooper()).idle()
        val recognizer = shadowOf(ShadowSpeechRecognizer.getLatestSpeechRecognizer())
        recognizer.triggerOnResults(transcript("first"))
        recognizer.triggerOnResults(transcript("duplicate"))
        recognizer.triggerOnError(SpeechRecognizer.ERROR_CLIENT)

        assertEquals(listOf("first"), commands)
        assertEquals(emptyList<String>(), failures)
    }

    @Test
    fun resultCallbackCanStartAnotherRecognition() {
        val commands = mutableListOf<String>()
        lateinit var processor: SpeechCommandProcessor
        processor = SpeechCommandProcessor(
            RuntimeEnvironment.getApplication(),
            onCommandHeard = {
                commands.add(it)
                if (commands.size == 1) processor.startListening()
            },
            onFailure = { throw AssertionError(it) },
        )
        processor.startListening()
        shadowOf(Looper.getMainLooper()).idle()
        val first = shadowOf(ShadowSpeechRecognizer.getLatestSpeechRecognizer())
        first.triggerOnResults(transcript("first"))
        shadowOf(Looper.getMainLooper()).idle()
        val second = shadowOf(ShadowSpeechRecognizer.getLatestSpeechRecognizer())
        second.triggerOnResults(transcript("second"))
        assertEquals(listOf("first", "second"), commands)
    }

    @Test
    fun wakePhraseIsDeliveredOnlyOncePerRecognition() {
        var wakes = 0
        val manager = WakePhraseManager(
            RuntimeEnvironment.getApplication(), "mordecai", { wakes++ },
        )
        manager.start()
        shadowOf(Looper.getMainLooper()).idle()
        val recognizer = shadowOf(ShadowSpeechRecognizer.getLatestSpeechRecognizer())
        recognizer.triggerOnPartialResults(transcript("hey mordecai"))
        recognizer.triggerOnPartialResults(transcript("hey mordecai"))
        recognizer.triggerOnResults(transcript("hey mordecai"))
        assertEquals(1, wakes)
        recognizer.triggerOnResults(transcript("hey mordecai"))
        assertEquals(2, wakes)
        manager.stop()
    }

    @Test
    fun stoppedWakeRecognizerCannotDeliverAfterReplacement() {
        var wakes = 0
        val manager = WakePhraseManager(
            RuntimeEnvironment.getApplication(), "mordecai", { wakes++ },
        )
        manager.start()
        shadowOf(Looper.getMainLooper()).idle()
        val first = shadowOf(ShadowSpeechRecognizer.getLatestSpeechRecognizer())
        manager.stop()
        manager.start()
        shadowOf(Looper.getMainLooper()).idle()
        val second = shadowOf(ShadowSpeechRecognizer.getLatestSpeechRecognizer())
        first.triggerOnPartialResults(transcript("mordecai"))
        first.triggerOnResults(transcript("mordecai"))
        second.triggerOnPartialResults(transcript("mordecai"))
        assertEquals(1, wakes)
        manager.stop()
    }

    @Test
    fun stoppingFromWakeTranscriptPreventsWakeDelivery() {
        var wakes = 0
        lateinit var manager: WakePhraseManager
        manager = WakePhraseManager(
            RuntimeEnvironment.getApplication(), "mordecai", { wakes++ },
            onWakeTranscript = { manager.stop() },
        )
        manager.start()
        shadowOf(Looper.getMainLooper()).idle()
        val recognizer = shadowOf(ShadowSpeechRecognizer.getLatestSpeechRecognizer())
        recognizer.triggerOnResults(transcript("mordecai"))
        assertEquals(0, wakes)
    }
}
