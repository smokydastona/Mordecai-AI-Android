package ai.mordecai.shell.runtime

import android.content.Context
import java.io.File

class RuntimeMigrationManager(
    private val storage: RuntimeStorage,
    private val installer: RuntimeInstaller,
) {
    data class MigrationPlan(
        val fromVersion: String?,
        val toVersion: String,
        val requiresReinstall: Boolean,
        val steps: List<String>,
    )

    data class MigrationResult(
        val success: Boolean,
        val fromVersion: String?,
        val toVersion: String,
        val detail: String,
    )

    fun planMigration(fromVersion: String?, toVersion: String): MigrationPlan {
        val steps = mutableListOf<String>()
        var requiresReinstall = false

        if (fromVersion == null || fromVersion == toVersion) {
            steps.add("No migration required; target version already active or no previous version")
            return MigrationPlan(fromVersion, toVersion, false, steps)
        }

        val previousDir = storage.previousVersionDirectory(fromVersion)
        if (!previousDir.exists()) {
            steps.add("Previous version not preserved; fresh installation required")
            requiresReinstall = true
        } else {
            steps.add("Previous version $fromVersion preserved; rollback available")
        }

        val targetDir = storage.versionDirectory(toVersion)
        if (targetDir.exists()) {
            steps.add("Target version $toVersion already staged; activating directly")
        } else {
            steps.add("Target version $toVersion not staged; download and installation required")
            requiresReinstall = true
        }

        steps.add("Verify checksums and signatures for $toVersion")
        steps.add("Extract to app-private staging directory")
        steps.add("Activate target version with rollback point at $fromVersion")
        steps.add("Run backend health check")
        steps.add("Update active version marker")

        return MigrationPlan(fromVersion, toVersion, requiresReinstall, steps)
    }

    fun executeMigration(plan: MigrationPlan, startBackend: () -> Boolean): MigrationResult {
        storage.recordDiagnostics("migration: ${plan.fromVersion ?: "none"} -> ${plan.toVersion}")

        if (!plan.requiresReinstall && plan.toVersion != plan.fromVersion) {
            val targetDir = storage.versionDirectory(plan.toVersion)
            if (targetDir.exists()) {
                val switchResult = storage.switchActive(targetDir, plan.toVersion)
                if (switchResult is RuntimeStorage.ActiveSwitch.Active) {
                    val health = RuntimeSupervisor("http://127.0.0.1:8000/health", storage).checkHealth()
                    return MigrationResult(
                        success = health.reachable,
                        fromVersion = plan.fromVersion,
                        toVersion = plan.toVersion,
                        detail = if (health.reachable) "migration succeeded; backend healthy" else "migration activated but backend unhealthy",
                    )
                } else {
                    return MigrationResult(false, plan.fromVersion, plan.toVersion, "activation failed: ${(switchResult as RuntimeStorage.ActiveSwitch.Failed).reason}")
                }
            }
        }

        return MigrationResult(
            false,
            plan.fromVersion,
            plan.toVersion,
            "migration requires reinstall; use RuntimeInstaller to download and install ${
                plan.toVersion
            }",
        )
    }

    fun preserveCurrentVersion(): String? {
        val current = storage.activeVersion()
        if (current == null) return null
        val activeDir = storage.active
        val previousDir = storage.previousVersionDirectory(current)
        previousDir.deleteRecursively()
        previousDir.mkdirs()
        activeDir.listFiles()?.forEach { file ->
            val target = File(previousDir, file.name)
            if (file.isDirectory) {
                file.copyRecursively(target, overwrite = true)
            } else {
                file.copyTo(target, overwrite = true)
            }
        }
        storage.recordDiagnostics("preserved version $current for rollback")
        return current
    }

    companion object {
        fun create(context: Context, storage: RuntimeStorage, installer: RuntimeInstaller): RuntimeMigrationManager =
            RuntimeMigrationManager(storage, installer)
    }
}
