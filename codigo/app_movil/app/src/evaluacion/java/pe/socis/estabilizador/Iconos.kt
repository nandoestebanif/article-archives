package pe.socis.estabilizador

import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.Icon
import androidx.compose.foundation.layout.size
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp

/** Íconos de la app (Material, paquete extendido 1.7.6, sin internet). Un solo lugar para cambiarlos. */
object Iconos {
    val atras: ImageVector get() = Icons.AutoMirrored.Filled.ArrowBack
    val listo get() = Icons.Filled.Check
    val ajustes get() = Icons.Filled.Settings
    val nueva get() = Icons.Filled.Add
    val casa get() = Icons.Filled.Home
    val editar get() = Icons.Filled.Edit
    val borrar get() = Icons.Filled.Delete
    val gps get() = Icons.Filled.MyLocation
    val mapa get() = Icons.Filled.Map
    val galeria get() = Icons.Filled.PhotoLibrary

    fun paso(d: Destino): ImageVector = when (d) {
        Destino.DATOS -> Icons.Filled.Home
        Destino.FOTOS -> Icons.Filled.PhotoCamera
        Destino.INSPECTOR -> Icons.Filled.FactCheck
        Destino.ANALISIS -> Icons.Filled.AutoAwesome
        Destino.REVISION -> Icons.Filled.Visibility
        Destino.INDICE -> Icons.Filled.Speed
        Destino.FICHA -> Icons.Filled.Description
        else -> Icons.Filled.Circle
    }

    /** Zonas del paso 3 (por el comienzo del título). */
    fun zona(titulo: String): ImageVector = when {
        titulo.startsWith("Planta del 1") -> Icons.Filled.GridView
        titulo.startsWith("Pisos superiores") -> Icons.Filled.Layers
        titulo.startsWith("Material") -> Icons.Filled.ViewModule
        titulo.startsWith("Terreno") -> Icons.Filled.Terrain
        titulo.startsWith("Entrepiso") -> Icons.Filled.Roofing
        titulo.startsWith("Configuración") -> Icons.Filled.Straighten
        titulo.startsWith("Parapetos") -> Icons.Filled.WaterDrop
        titulo.startsWith("Daños") -> Icons.Filled.ReportProblem
        else -> Icons.Filled.Info
    }

    /** Los 11 parámetros del método. */
    fun parametro(n: Int): ImageVector = when (n) {
        1 -> Icons.Filled.ViewColumn      // confinamiento (columnas y vigas)
        2 -> Icons.Filled.ViewModule      // material de los muros
        3 -> Icons.Filled.Shield          // resistencia
        4 -> Icons.Filled.Terrain         // terreno
        5 -> Icons.Filled.Layers          // entrepiso
        6 -> Icons.Filled.CropSquare      // forma en planta
        7 -> Icons.Filled.Apartment       // forma en elevación
        8 -> Icons.Filled.ViewWeek        // muros transversales
        9 -> Icons.Filled.Roofing         // techo
        10 -> Icons.Filled.WaterDrop      // parapetos y tanques
        11 -> Icons.Filled.ReportProblem  // daños
        else -> Icons.Filled.Info
    }

    /** Fases de la revisión del paso 5. */
    fun fase(titulo: String): ImageVector = when (titulo) {
        "Elementos" -> Icons.Filled.ViewColumn
        "Irregularidades" -> Icons.Filled.Apartment
        else -> Icons.Filled.ReportProblem
    }
}



@Composable
fun Icono(v: ImageVector, color: Color = Color.Unspecified, tam: Dp = 22.dp, modifier: Modifier = Modifier) {
    Icon(v, contentDescription = null, tint = if (color == Color.Unspecified) androidx.compose.material3.LocalContentColor.current else color, modifier = modifier.size(tam))
}
