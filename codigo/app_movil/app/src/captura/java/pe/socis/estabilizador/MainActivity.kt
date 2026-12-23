package pe.socis.estabilizador

import android.Manifest
import android.content.pm.PackageManager
import android.os.Bundle
import android.view.WindowManager
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.mutableStateOf
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.core.content.ContextCompat

class MainActivity : ComponentActivity() {
    private lateinit var sensor: SensorEstabilidad
    private val permiso = mutableStateOf(false)

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        @Suppress("DEPRECATION")
        sensor = SensorEstabilidad(this) { windowManager.defaultDisplay.rotation }
        permiso.value = ContextCompat.checkSelfPermission(this, Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED
        if (!permiso.value) registerForActivityResult(ActivityResultContracts.RequestPermission()) { permiso.value = it }
            .launch(Manifest.permission.CAMERA)
        setContent {
            MaterialTheme {
                if (permiso.value) PantallaCaptura(sensor)
                else Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) { Text("La app necesita la cámara para tomar la foto de la fachada.") }
            }
        }
    }

    override fun onResume() { super.onResume(); sensor.iniciar() }
    override fun onPause() { sensor.detener(); super.onPause() }
}
