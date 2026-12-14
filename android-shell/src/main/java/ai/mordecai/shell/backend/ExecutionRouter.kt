package ai.mordecai.shell.backend

import android.content.Context

enum class ExecutionTarget { STANDARD_SANDBOX, FULL_RUNTIME, PAIRED_DEVICE, CLOUD_PROVIDER }

class ExecutionRouter(
    private val androidSandbox: ExecutionBackend,
    private val managedRuntime: ExecutionBackend,
    private val pairedDevice: ExecutionBackend,
    private val cloudProvider: ExecutionBackend,
) {
    fun backendFor(target: ExecutionTarget): ExecutionBackend = when (target) {
        ExecutionTarget.STANDARD_SANDBOX -> androidSandbox
        ExecutionTarget.FULL_RUNTIME -> managedRuntime
        ExecutionTarget.PAIRED_DEVICE -> pairedDevice
        ExecutionTarget.CLOUD_PROVIDER -> cloudProvider
    }

    suspend fun execute(target: ExecutionTarget, request: CommandRequest): CommandResult =
        backendFor(target).execute(request)

    suspend fun createSession(target: ExecutionTarget, request: TerminalSessionRequest): TerminalSession =
        backendFor(target).createSession(request)

    companion object {
        fun create(context: Context, fullInstallationEnabled: Boolean, pairedBaseUrl: () -> String, backendBaseUrl: () -> String): ExecutionRouter {
            val sandbox = AndroidSandboxBackend(context)
            val managed = ManagedRuntimeBackend(backendBaseUrl)
            val paired = PairedDeviceBackend(pairedBaseUrl)
            val cloud = CloudProviderBackend(backendBaseUrl)
            val unused = fullInstallationEnabled
            return ExecutionRouter(sandbox, managed, paired, cloud)
        }
    }
}
