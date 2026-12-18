package ai.mordecai.shell.runtime

import ai.mordecai.shell.BuildConfig
import android.content.Context
import java.util.concurrent.CopyOnWriteArrayList
import java.util.concurrent.atomic.AtomicBoolean

enum class AndroidRuntimeState {
    NOT_INSTALLED,
    CHECKING_DEVICE,
    CHECKING_STORAGE,
    DOWNLOADING,
    VERIFYING,
    INSTALLING,
    CONFIGURING,
    STARTING,
    HEALTH_CHECK,
    READY,
    FAILED,
    RECOVERING,
}

class AndroidRuntimeManager(
    private val storage: RuntimeStorage,
    private val compatibility: RuntimeCompatibility,
    private val installer: RuntimeInstaller,
    private val supervisor: RuntimeSupervisor,
) {
    enum class State {
        NOT_INSTALLED,
        CHECKING_DEVICE,
        CHECKING_STORAGE,
        DOWNLOADING,
        VERIFYING,
        INSTALLING,
        CONFIGURING,
        STARTING,
        HEALTH_CHECK,
        READY,
        FAILED,
        RECOVERING,
    }

    data class Snapshot(
        val state: State,
        val progress: Int,
        val detail: String,
        val activeVersion: String?,
    )

    interface Listener {
        fun onRuntimeState(snapshot: Snapshot)
    }

    interface TermuxProvisionActions {
        fun install(): Boolean
        fun healthCheck(): Boolean
        fun start(): Boolean
        fun stop()
    }

    private var snapshot = Snapshot(State.NOT_INSTALLED, 0, "Runtime not provisioned", storage.activeVersion())
    private val listeners = CopyOnWriteArrayList<Listener>()
    private val cancellation = AtomicBoolean(false)
    private var retryAction: (() -> Unit)? = null

    fun snapshot(): Snapshot = snapshot

    fun addListener(listener: Listener) {
        listeners.add(listener)
        listener.onRuntimeState(snapshot)
    }

    fun removeListener(listener: Listener) = listeners.remove(listener)

    fun transition(state: State, progress: Int, detail: String) {
        require(canTransition(snapshot.state, state)) { "invalid runtime state transition: ${snapshot.state} -> $state" }
        snapshot = Snapshot(state, progress.coerceIn(0, 100), detail, storage.activeVersion())
        persistSnapshot()
        listeners.forEach { it.onRuntimeState(snapshot) }
    }

    fun provisionNative(
        version: String,
        archiveUrl: String,
        sha256: String,
        archiveSize: Long = -1,
        signature: ByteArray? = null,
    ) {
        cancellation.set(false)
        retryAction = { provisionNative(version, archiveUrl, sha256, archiveSize, signature) }
        transition(State.CHECKING_DEVICE, 5, "Checking Android runtime compatibility")
        if (cancelled()) return
        transition(State.CHECKING_STORAGE, 10, "Checking app-private storage")
        if (cancelled()) return

        val result = installer.install(
            version = version,
            archiveUrl = archiveUrl,
            expectedSha256 = sha256,
            archiveSize = archiveSize,
            signature = signature,
            listener = object : RuntimeInstaller.ProgressListener {
                override fun report(state: State, progress: Int, detail: String) {
                    if (!cancelled()) transition(state, progress, detail)
                }
            },
        )
        when (result) {
            is RuntimeInstaller.Result.Cancelled -> transition(State.FAILED, snapshot.progress, "Runtime provisioning cancelled")
            is RuntimeInstaller.Result.Blocked -> transition(State.FAILED, snapshot.progress, result.reason)
            is RuntimeInstaller.Result.Failed -> transition(State.FAILED, snapshot.progress, result.reason)
            is RuntimeInstaller.Result.Installed -> {
                transition(State.HEALTH_CHECK, 96, "Checking installed runtime health")
                if (cancelled()) {
                    transition(State.FAILED, snapshot.progress, "Runtime provisioning cancelled")
                    return
                }
                val health = supervisor.checkHealth()
                if (cancelled()) {
                    transition(State.FAILED, snapshot.progress, "Runtime provisioning cancelled")
                    return
                }
                if (health.reachable) {
                    transition(State.READY, 100, "Runtime ready: ${result.version}")
                } else {
                    transition(State.FAILED, 96, "Installed runtime health check failed: ${health.detail}")
                }
            }
        }
    }

    fun provisionTermux(actions: TermuxProvisionActions) {
        cancellation.set(false)
        retryAction = { provisionTermux(actions) }
        transition(State.CHECKING_DEVICE, 5, "Checking Termux compatibility")
        val report = compatibility.report()
        if (!report.termuxAvailable) {
            transition(State.FAILED, 5, "Termux is not installed")
            return
        }
        transition(State.CHECKING_STORAGE, 10, "Checking app-private runtime state")
        val storageCheck = storage.checkStorage(1_500_000_000)
        if (!storageCheck.ok) {
            transition(State.FAILED, 10, storageCheck.detail)
            return
        }
        transition(State.CONFIGURING, 65, "Preserving Termux fallback configuration")
        if (cancelled()) {
            transition(State.FAILED, snapshot.progress, "Runtime provisioning cancelled")
            return
        }
        if (!actions.install()) {
            transition(State.FAILED, 65, "Termux runtime install action failed")
            return
        }
        if (cancelled()) {
            transition(State.FAILED, snapshot.progress, "Runtime provisioning cancelled")
            return
        }
        transition(State.STARTING, 80, "Starting Termux runtime")
        if (!actions.start()) {
            transition(State.FAILED, 80, "Termux runtime start action failed")
            return
        }
        if (cancelled()) {
            transition(State.FAILED, snapshot.progress, "Runtime provisioning cancelled")
            return
        }
        transition(State.HEALTH_CHECK, 95, "Checking Termux runtime health")
        if (cancelled()) {
            transition(State.FAILED, snapshot.progress, "Runtime provisioning cancelled")
            return
        }
        val health = actions.healthCheck()
        if (cancelled()) {
            transition(State.FAILED, snapshot.progress, "Runtime provisioning cancelled")
            return
        }
        if (health) {
            transition(State.READY, 100, "Termux runtime ready")
        } else {
            transition(State.FAILED, 95, "Termux runtime health check failed")
        }
    }

    fun cancel() {
        cancellation.set(true)
        installer.cancel()
        transition(State.FAILED, snapshot.progress, "Runtime provisioning cancelled")
    }

    fun retry() {
        cancellation.set(false)
        transition(State.RECOVERING, 2, "Retrying runtime provisioning")
        retryAction?.invoke()
    }

    fun recover(startAction: () -> Boolean, stopAction: () -> Unit = {}) {
        transition(State.RECOVERING, 3, "Recovering runtime process")
        val recovered = supervisor.recover(startAction, stopAction)
        if (cancelled()) {
            transition(State.FAILED, snapshot.progress, "Runtime recovery cancelled")
            return
        }
        if (recovered) transition(State.READY, 100, "Recovery process healthy")
        else transition(State.FAILED, snapshot.progress, "Runtime recovery failed")
    }

    fun recordFailure(detail: String) {
        storage.recordDiagnostics(detail)
        transition(State.FAILED, snapshot.progress, detail)
    }

    fun rollbackPrevious(): Boolean {
        val restored = storage.rollbackActive()
        if (restored) {
            transition(State.RECOVERING, 30, "Previous runtime version restored")
            if (cancelled()) {
                transition(State.FAILED, snapshot.progress, "Runtime rollback cancelled")
                return false
            }
            val health = supervisor.checkHealth()
            if (cancelled()) {
                transition(State.FAILED, snapshot.progress, "Runtime rollback cancelled")
                return false
            }
            if (health.reachable) transition(State.READY, 100, "Previous runtime health recovered")
            else transition(State.FAILED, 95, "Previous runtime rollback failed health check: ${health.detail}")
        }
        return restored
    }

    fun cancelled(): Boolean = cancellation.get()

    fun persistSnapshot() {
        storage.initialize()
        storage.stateFile.writeText(
            "{\"state\":\"${snapshot.state}\",\"progress\":${snapshot.progress},\"detail\":${jsonString(snapshot.detail)},\"activeVersion\":${jsonString(snapshot.activeVersion)}}",
        )
    }

    private fun jsonString(value: String?): String = if (value == null) "null" else "\"${value.replace("\\", "\\\\").replace("\"", "\\\"").replace("\n", "\\n")}\""

    companion object {
        fun create(context: Context, healthUrl: String = "http://127.0.0.1:8000/health"): AndroidRuntimeManager {
            val storage = RuntimeStorage.fromContext(context)
        val compatibility = RuntimeCompatibility.create(context, nativeBackendAvailable = false)
        val installer = RuntimeInstaller(
            storage,
            compatibility,
            signatureVerifier = Ed25519RuntimeSignatureVerifier.createFromBase64(
                BuildConfig.RELEASE_ED25519_PUBLIC_KEY_BASE64
            ),
        )
        val supervisor = RuntimeSupervisor(healthUrl, storage)
        return AndroidRuntimeManager(storage, compatibility, installer, supervisor)
        }

        fun canTransition(from: State, to: State): Boolean {
            if (from == to) return true
            return when (from) {
                State.NOT_INSTALLED -> to in setOf(State.CHECKING_DEVICE, State.CHECKING_STORAGE, State.FAILED)
                State.CHECKING_DEVICE -> to in setOf(State.CHECKING_STORAGE, State.FAILED, State.RECOVERING)
                State.CHECKING_STORAGE -> to in setOf(State.DOWNLOADING, State.CONFIGURING, State.FAILED, State.RECOVERING)
                State.DOWNLOADING -> to in setOf(State.VERIFYING, State.FAILED, State.RECOVERING)
                State.VERIFYING -> to in setOf(State.INSTALLING, State.FAILED, State.RECOVERING)
                State.INSTALLING -> to in setOf(State.CONFIGURING, State.FAILED, State.RECOVERING)
                State.CONFIGURING -> to in setOf(State.STARTING, State.FAILED, State.RECOVERING)
                State.STARTING -> to in setOf(State.HEALTH_CHECK, State.FAILED, State.RECOVERING)
                State.HEALTH_CHECK -> to in setOf(State.READY, State.FAILED, State.RECOVERING)
                State.READY -> to in setOf(State.HEALTH_CHECK, State.RECOVERING, State.CHECKING_DEVICE, State.FAILED)
                State.FAILED -> to in setOf(State.RECOVERING, State.CHECKING_DEVICE, State.CHECKING_STORAGE)
                State.RECOVERING -> to in setOf(State.CHECKING_DEVICE, State.CHECKING_STORAGE, State.HEALTH_CHECK, State.READY, State.FAILED, State.STARTING)
            }
        }

    }
}
