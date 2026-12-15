package ai.mordecai.shell.backend

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import java.io.ByteArrayOutputStream
import java.io.InputStream
import java.io.OutputStream
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit

@RunWith(RobolectricTestRunner::class)
class ProcessOutputCaptureUnitTest {
    @Test
    fun drainsStdoutAndStderrConcurrentlyAndBoundsEachStream() {
        val overflow = 16_384
        val process = FakeProcess(
            stdout = RepeatingInputStream(MAX_OUTPUT_BYTES + overflow, 'o'.code.toByte()),
            stderr = RepeatingInputStream(MAX_OUTPUT_BYTES + overflow, 'e'.code.toByte()),
        )

        val result = ProcessOutputCapture.capture(process, timeoutSeconds = 5)

        assertTrue(result.ok)
        assertEquals(0, result.exitCode)
        assertEquals(MAX_OUTPUT_BYTES, result.stdout.length)
        assertEquals(MAX_OUTPUT_BYTES, result.stderr.length)
        assertEquals('o', result.stdout.first())
        assertEquals('e', result.stderr.last())
    }

    @Test(timeout = 5_000)
    fun timeoutKillsProcessAndReturnsCapturedOutput() {
        val process = FakeProcess(
            stdout = CloseReleasedInputStream("partial output".toByteArray()),
            stderr = CloseReleasedInputStream(byteArrayOf()),
            shouldTimeout = true,
        )

        val result = ProcessOutputCapture.capture(process, timeoutSeconds = 2)

        assertFalse(result.ok)
        assertEquals(null, result.exitCode)
        assertEquals("partial output", result.stdout)
        assertEquals("Command timed out", result.stderr)
        assertTrue(process.destroyed)
        assertEquals(2L, process.observedTimeoutSeconds)
    }

    private class FakeProcess(
        private val stdout: InputStream,
        private val stderr: InputStream,
        private val shouldTimeout: Boolean = false,
    ) : Process() {
        @Volatile
        private var alive = true
        @Volatile
        var destroyed = false
            private set
        var observedTimeoutSeconds: Long? = null
            private set

        override fun getOutputStream(): OutputStream = ByteArrayOutputStream()
        override fun getInputStream(): InputStream = stdout
        override fun getErrorStream(): InputStream = stderr
        override fun waitFor(): Int {
            alive = false
            return 0
        }

        override fun waitFor(timeout: Long, unit: TimeUnit): Boolean {
            if (observedTimeoutSeconds == null) observedTimeoutSeconds = unit.toSeconds(timeout)
            if (shouldTimeout && alive) return false
            alive = false
            return true
        }

        override fun exitValue(): Int {
            if (alive) throw IllegalThreadStateException("Process is still running")
            return 0
        }

        override fun destroy() {
            destroyForcibly()
        }

        override fun destroyForcibly(): Process {
            destroyed = true
            alive = false
            stdout.close()
            stderr.close()
            return this
        }

        override fun isAlive(): Boolean = alive
    }

    private class RepeatingInputStream(
        private var remaining: Int,
        private val value: Byte,
    ) : InputStream() {
        override fun read(): Int {
            if (remaining == 0) return -1
            remaining--
            return value.toInt() and 0xff
        }

        override fun read(buffer: ByteArray, offset: Int, length: Int): Int {
            if (remaining == 0) return -1
            val count = minOf(length, remaining)
            buffer.fill(value, offset, offset + count)
            remaining -= count
            return count
        }
    }

    private class CloseReleasedInputStream(private val initial: ByteArray) : InputStream() {
        private val closed = CountDownLatch(1)
        private var offset = 0

        override fun read(): Int {
            val one = ByteArray(1)
            val count = read(one, 0, 1)
            return if (count < 0) -1 else one[0].toInt() and 0xff
        }

        override fun read(buffer: ByteArray, start: Int, length: Int): Int {
            if (offset < initial.size) {
                val count = minOf(length, initial.size - offset)
                initial.copyInto(buffer, start, offset, offset + count)
                offset += count
                return count
            }
            closed.await()
            return -1
        }

        override fun close() {
            closed.countDown()
        }
    }
}
