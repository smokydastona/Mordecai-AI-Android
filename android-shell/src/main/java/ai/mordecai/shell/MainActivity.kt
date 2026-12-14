package ai.mordecai.shell

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.material3.MaterialTheme
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.lifecycleScope
import ai.mordecai.shell.backend.ShellBackendClient
import ai.mordecai.shell.coordinator.ShellCoordinator
import ai.mordecai.shell.ui.AppViewModel
import ai.mordecai.shell.ui.HttpShellRepository
import ai.mordecai.shell.ui.MordecaiApp
import kotlinx.coroutines.launch

class MainActivity : ComponentActivity() {
    private lateinit var shellCoordinator: ShellCoordinator

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        shellCoordinator = ShellCoordinator.get(this)

        val repository = HttpShellRepository(ShellBackendClient(shellCoordinator::currentBackendUrl))
        val viewModel = ViewModelProvider(
            this,
            AppViewModel.factory(application, shellCoordinator, repository),
        )[AppViewModel::class.java]

        setContent {
            MaterialTheme {
                MordecaiApp(viewModel)
            }
        }

        lifecycleScope.launch {
            shellCoordinator.performStartup()
        }
    }

    override fun onResume() {
        super.onResume()
        lifecycleScope.launch {
            shellCoordinator.performStartup()
        }
    }

}