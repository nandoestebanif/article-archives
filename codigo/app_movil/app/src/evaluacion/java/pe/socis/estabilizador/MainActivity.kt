package pe.socis.estabilizador

import android.Manifest
import android.annotation.SuppressLint
import android.content.Context
import android.content.pm.PackageManager
import android.location.Location
import android.location.LocationListener
import android.location.LocationManager
import android.os.Bundle
import android.os.Looper
import android.view.WindowManager
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.material3.MaterialTheme
import androidx.compose.foundation.layout.Column
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.zIndex
import androidx.core.content.ContextCompat
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

/** Pantallas de la app. La vivienda abierta vive en MainActivity; cada cambio se guarda al momento. */
sealed class Ir {
    data object Intro : Ir()
    data object Inicio : Ir()
    data object Ajustes : Ir()
    data class Paso(val d: Destino) : Ir()
    data object Vivienda : Ir()
    data class Editor(val idFoto: String) : Ir()
    data class Ortofoto(val volverA: Ir = Paso(Destino.INSPECTOR)) : Ir()
    data class Hallazgos(val volverA: Ir = Paso(Destino.REVISION)) : Ir()
    data object Detalle : Ir()
    data class Selector(val volverA: Ir) : Ir()
        data object Ingreso : Ir()
    data class Camara(val toma: Toma, val tipoDano: String, val parte: Boolean = false) : Ir()
    object Partes : Ir()
}

class MainActivity : ComponentActivity() {
    private lateinit var sensor: SensorEstabilidad
    private lateinit var almacen: Almacen

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        @Suppress("DEPRECATION")
        sensor = SensorEstabilidad(this) { windowManager.defaultDisplay.rotation }
        almacen = Almacen(this)
        val prefs = getSharedPreferences("socis_eval", Context.MODE_PRIVATE)
        Cliente.usuario = prefs.getString("usuario", "") ?: ""
        Cliente.contrasena = prefs.getString("contrasena", "") ?: ""
        Umbrales.nivel = runCatching { Nivel.valueOf(prefs.getString("nivel", "SUAVE")!!) }.getOrDefault(Nivel.SUAVE)

        val faltan = listOf(Manifest.permission.CAMERA, Manifest.permission.ACCESS_FINE_LOCATION)
            .filter { ContextCompat.checkSelfPermission(this, it) != PackageManager.PERMISSION_GRANTED }
        if (faltan.isNotEmpty()) registerForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) {}.launch(faltan.toTypedArray())

        setContent {
            // letra mínima legible: aunque el celular tenga la letra del sistema en "pequeña", la app no baja de 1,1×
            val dens = androidx.compose.ui.platform.LocalDensity.current
            androidx.compose.runtime.CompositionLocalProvider(androidx.compose.ui.platform.LocalDensity provides
                androidx.compose.ui.unit.Density(dens.density, maxOf(dens.fontScale, 1f) * 1.1f)) {
            MaterialTheme(colorScheme = TEMA_COLORES, shapes = TEMA_FORMAS, typography = TEMA_TIPOGRAFIA) {
                var ir by remember { mutableStateOf<Ir>(if (!prefs.getBoolean("intro_vista", false)) Ir.Intro else if ((Cliente.usuario.isBlank() || Cliente.contrasena.isBlank()) && !prefs.getBoolean("sin_conexion", false)) Ir.Ingreso else Ir.Inicio) }
                var viviendas by remember { mutableStateOf(almacen.todas()) }
                var v by remember { mutableStateOf<Vivienda?>(null, neverEqualPolicy()) }
                var servidor by remember { mutableStateOf(prefs.getString("servidor", null)?.takeIf { it.isNotBlank() && it != "192.168.1.10" } ?: Cliente.SERVIDOR_POR_DEFECTO) }
                var nivel by remember { mutableStateOf(Umbrales.nivel) }
                // ¿es administrador? Se pregunta al servidor al entrar y se recuerda para usar sin conexión
                var esAdmin by remember { mutableStateOf(prefs.getBoolean("es_admin", false)) }
                var partes by remember { mutableStateOf(listOf<String>()) }            // panorámica en la app: partes tomadas
                var unirPend by remember { mutableStateOf<List<String>?>(null) }        // partes listas para unir al volver a Fotos
                var zonaDatos by remember { mutableIntStateOf(-1) }                     // zona abierta del paso 5 (para volver a ella)
                var zonaRev by remember { mutableStateOf(-1 to 0) }                     // zona y punto abiertos del paso 4
                LaunchedEffect(ir) {
                    if (ir == Ir.Inicio && Cliente.usuario.isNotBlank()) withContext(Dispatchers.IO) { runCatching { Cliente.esAdmin(servidor) } }
                        .onSuccess { esAdmin = it; prefs.edit().putBoolean("es_admin", it).apply() }
                }

                fun cambio(f: (Vivienda) -> Unit) { v?.let { f(it); almacen.guardar(it); v = it } }
                fun ubicar() {
                    obtenerUbicacion { loc ->
                        cambio { it.lat = loc.latitude; it.lon = loc.longitude; it.precisionM = if (loc.hasAccuracy()) loc.accuracy else null }
                        Toast.makeText(this@MainActivity, "Ubicación tomada", Toast.LENGTH_SHORT).show()
                    }
                }
                fun aplicarTerreno(tr: Cliente.Terreno) {
                    cambio {
                        if (tr.pendiente != null) { it.respuestas["IV_P4_P"] = "%.0f".format(java.util.Locale.US, tr.pendiente); it.respuestas["IV_P4_FUENTE"] = limpiarTexto(tr.fuente) + (if (tr.desnivel != null) " Desnivel del terreno ≈ %.1f m (no es el Δh de la cimentación).".format(tr.desnivel) else "") }
                        it.respuestas["IV_GEO_TEXTO"] = limpiarTexto(tr.geoTexto); it.respuestas["IV_GEO_TERRENO"] = tr.geoTerreno; it.respuestas["IV_GEO_SUELO"] = tr.geoSuelo
                        // el terreno de apoyo se llena solo con el mapa; si el inspector lo cambia, la app se lo avisa
                        if (tr.geoTerreno.isNotEmpty() && it.respuestas["IV_P4_TERRENO"].isNullOrEmpty()) it.respuestas["IV_P4_TERRENO"] = tr.geoTerreno
                    }
                    toast(buildString { if (tr.pendiente != null) append("Pendiente del mapa: %.0f %%".format(tr.pendiente)); if (tr.geoTerreno.isNotEmpty()) append((if (isEmpty()) "" else " · ") + "el mapa geológico sugiere ${tr.geoTerreno}") }.ifEmpty { "El mapa no tiene datos en ese punto" })
                }
                val alcanceRaiz = rememberCoroutineScope()
                var trayendo by remember { mutableStateOf(false) }
                // pendiente y geología del servidor: con animación; en el alcance raíz para que cambiar de pantalla no corte el pedido (16-dic)
                fun traerTerreno(la: Double, lo: Double, avisarFallo: Boolean = true) {
                    alcanceRaiz.launch {
                        trayendo = true
                        val t = withContext(Dispatchers.IO) { runCatching { Cliente.terreno(servidor, la, lo) } }
                        trayendo = false
                        t.onSuccess { tr -> aplicarTerreno(tr) }.onFailure { if (avisarFallo) toast("No se pudo traer la pendiente: ${Ayudas.mensaje(it)}") }
                    }
                }
                fun ubicarGps() {
                    obtenerUbicacion { loc ->
                        cambio {
                            it.lat = loc.latitude; it.lon = loc.longitude; it.precisionM = if (loc.hasAccuracy()) loc.accuracy else null
                            it.respuestas["IV_UBIC_FUENTE"] = "gps"; it.respuestas["IV_ORTO_POLY"] = ""
                        }
                        Toast.makeText(this@MainActivity, "Ubicación del GPS tomada", Toast.LENGTH_SHORT).show()
                        traerTerreno(loc.latitude, loc.longitude)
                    }
                }
                val alVivienda = { ir = Ir.Vivienda }

                BackHandler(enabled = ir != Ir.Inicio && ir != Ir.Intro && ir != Ir.Ingreso) {
                    ir = when (ir) { is Ir.Camara -> if ((ir as Ir.Camara).parte && partes.isNotEmpty()) Ir.Partes else Ir.Paso(Destino.FOTOS); is Ir.Partes -> { partes = emptyList(); Ir.Paso(Destino.FOTOS) }; is Ir.Editor -> Ir.Paso(Destino.REVISION); is Ir.Ortofoto -> (ir as Ir.Ortofoto).volverA; is Ir.Hallazgos -> (ir as Ir.Hallazgos).volverA; is Ir.Detalle -> Ir.Vivienda; is Ir.Selector -> (ir as Ir.Selector).volverA; is Ir.Paso -> Ir.Vivienda; else -> { viviendas = almacen.todas(); Ir.Inicio } }
                }

                // Android 15 dibuja de borde a borde: se deja libre la barra de estado y la de navegación
                Box(Modifier.fillMaxSize().background(AZUL).safeDrawingPadding()) {
                if (trayendo) Cargando("Trayendo la pendiente y la geología…", nota = "Del mapa del servidor.")
                // 17-dic: recorrido guiado (Guia.kt), encima de todo; sale solo la primera vez que se llega al Inicio
                LaunchedEffect(esAdmin) { mostrarRevisionHuellas = esAdmin }          // casas «para revisar» del mapa: solo el administrador
                LaunchedEffect(ir) { if (ir == Ir.Inicio) reenviarPendientes(servidor) }
                LaunchedEffect(ir) { if (ir == Ir.Inicio && !prefs.getBoolean("guia_vista", false)) { prefs.edit().putBoolean("guia_vista", true).apply(); Guia.iniciar() } }
                val pantallaGuia = when (val q = ir) { Ir.Inicio -> "inicio"; Ir.Vivienda -> "vivienda"; is Ir.Paso -> if (q.d == Destino.REVISION && zonaRev.first >= 0) "revision_zona" else "paso_" + q.d.name; else -> "otra" }
                GuiaCapa(pantallaGuia, alTerminar = { }, modifier = Modifier.zIndex(10f))
                when (val p = ir) {
                    Ir.Intro -> PantallaIntro { prefs.edit().putBoolean("intro_vista", true).apply(); ir = if (Cliente.usuario.isBlank() && !prefs.getBoolean("sin_conexion", false)) Ir.Ingreso else Ir.Inicio }
                    Ir.Ingreso -> PantallaIngreso(servidor) { ir = Ir.Inicio }
                    Ir.Inicio -> PantallaInicio(viviendas,
                        alNueva = { val n = almacen.nueva(); n.respuestas["_USUARIO"] = Cliente.usuario; almacen.guardar(n); v = n; ir = Ir.Selector(Ir.Paso(Destino.DATOS)) },
                        alAbrir = { v = it; ir = Ir.Vivienda },
                        alAjustes = { ir = Ir.Ajustes },
                        alRenombrar = { viv, nombre -> viv.respuestas["A2"] = nombre; almacen.guardar(viv); viviendas = almacen.todas() },
                        alEliminar = { viv -> almacen.borrar(viv); viviendas = almacen.todas() },
                        alEjemplo = { val n = almacen.nueva(); n.respuestas.putAll(Ejemplo.respuestas()); n.respuestas["_USUARIO"] = Cliente.usuario; almacen.guardar(n); viviendas = almacen.todas(); v = n; ir = Ir.Vivienda },
                        usuario = Cliente.usuario, esAdmin = esAdmin, alGuia = { Guia.iniciar() })
                    Ir.Ajustes -> PantallaAjustes(servidor, nivel,
                        alServidor = { servidor = it; prefs.edit().putString("servidor", it).apply() },
                        alNivel = { nivel = it; Umbrales.nivel = it; prefs.edit().putString("nivel", it.name).apply() },
                        alIntro = { ir = Ir.Intro }, atras = { ir = Ir.Inicio },
                        alSalir = { Cliente.usuario = ""; Cliente.contrasena = ""; esAdmin = false; prefs.edit().remove("usuario").remove("contrasena").remove("sin_conexion").remove("es_admin").apply(); ir = Ir.Ingreso })
                    Ir.Vivienda -> v?.let { PantallaVivienda(it, ir = { d -> ir = Ir.Paso(d) }, alDetalle = { ir = Ir.Detalle }, atras = { viviendas = almacen.todas(); ir = Ir.Inicio }) }
                    is Ir.Camara -> v?.let { viv ->
                        PantallaCamaraToma(sensor, viv, p.toma, p.tipoDano,
                            alUsar = { f -> if (p.parte) { partes = partes + f.uri; ir = Ir.Partes } else { cambio { it.fotos.add(f) }; ir = Ir.Paso(Destino.FOTOS) } },
                            atras = { ir = if (p.parte && partes.isNotEmpty()) Ir.Partes else Ir.Paso(Destino.FOTOS) })
                    }
                    Ir.Partes -> PantallaPartes(partes, alOtra = { ir = Ir.Camara(Toma.FRENTE, "", true) },
                        alUnir = { unirPend = partes; partes = emptyList(); ir = Ir.Paso(Destino.FOTOS) },
                        alCancelar = { partes = emptyList(); ir = Ir.Paso(Destino.FOTOS) })
                    is Ir.Editor -> v?.let { viv ->
                        viv.fotos.firstOrNull { it.id == p.idFoto }?.let { foto ->
                            val alcance = rememberCoroutineScope()
                            PantallaEditor(foto, almacen.carpeta(viv),
                                alGuardar = { bytes ->
                                    alcance.launch(Dispatchers.IO) { runCatching { Cliente.corregir(servidor, "${viv.id}_${foto.id}", bytes) } }
                                },
                                atras = { ir = Ir.Paso(Destino.REVISION) })
                        }
                    }
                    is Ir.Ortofoto -> v?.let { viv ->
                        val volver = p.volverA
                        PantallaOrtofoto(viv, servidor, { k, x -> cambio { it.respuestas[k] = x } }, atras = { ir = volver }, elegirCasa = { ir = Ir.Selector(volver) },
                            alGps = { ubicarGps() }, alListo = { ir = volver })
                    }
                    Ir.Detalle -> v?.let { viv ->
                        PantallaFormulario(viv, Paso.INSPECTOR, { k, x -> cambio { it.respuestas[k] = x } }, null, alVivienda)
                    }
                    is Ir.Hallazgos -> v?.let { viv ->
                        PantallaHallazgos(viv, { k, x -> cambio { it.respuestas[k] = x } }, guardar = { cambio { } }, atras = { ir = p.volverA })
                    }
                    is Ir.Selector -> v?.let { viv ->
                        val alcanceSel = rememberCoroutineScope()
                        PantallaSelectorCasa(servidor, { la, lo ->
                            cambio {
                                it.lat = la; it.lon = lo; it.precisionM = null; it.respuestas["IV_UBIC_FUENTE"] = "ortofoto"; it.respuestas["IV_ORTO_POLY"] = ""
                                if (it.respuestas["IV_ORTO_AUTO"] == "1") listOf("IV_P3_AT", "IV_P6_MENOR", "IV_P6_MAYOR", "IV_ORTO_AUTO", "IV_P4_P", "IV_P4_FUENTE", "IV_GEO_TEXTO", "IV_GEO_TERRENO", "IV_GEO_SUELO").forEach { k -> it.respuestas.remove(k) }
                            }
                            Toast.makeText(this@MainActivity, "Casa elegida en el mapa", Toast.LENGTH_SHORT).show()
                            traerTerreno(la, lo)          // pendiente y geología: se traen solas
                            ir = Ir.Ortofoto((ir as Ir.Selector).volverA)          // en la misma vista: la casa de cerca, con tamaños
                        }, atras = { ir = (ir as Ir.Selector).volverA }, alGps = { ubicarGps(); ir = Ir.Ortofoto((ir as Ir.Selector).volverA) })
                    }
                    is Ir.Paso -> v?.let { viv ->
                        Column(Modifier.fillMaxSize()) {
                        Box(Modifier.weight(1f)) {
                        when (p.d) {
                            Destino.DATOS -> PantallaFormulario(viv, Paso.DATOS, { k, x -> cambio { it.respuestas[k] = x } }, ::ubicar, alVivienda, alElegirEnMapa = { ir = if (viv.lat == null) Ir.Selector(Ir.Paso(Destino.DATOS)) else Ir.Ortofoto(Ir.Paso(Destino.DATOS)) })
                            Destino.INSPECTOR -> {
                                // si la casa ya está ubicada y falta la pendiente, se trae sola al entrar
                                LaunchedEffect(viv.id) { val la = viv.lat; val lo = viv.lon; if (la != null && lo != null && viv.respuestas["IV_P4_P"].isNullOrEmpty()) traerTerreno(la, lo, avisarFallo = false) }
                                // daños: se marcan solos con lo que encontró el modelo (y lo que el inspector ya decidió en la foto)
                                LaunchedEffect(viv.id, Hallazgos.pendientes(viv)) { Hallazgos.aplicar(viv) { k, x -> cambio { it.respuestas[k] = x } } }
                                PantallaDatos(viv, { k, x -> cambio { it.respuestas[k] = x } }, traerPendiente = {
                                    val lat = viv.lat; val lon = viv.lon
                                    if (lat == null || lon == null) toast("Primero ubique la casa: con el GPS (paso 1) o eligiéndola en la foto aérea.")
                                    else traerTerreno(lat, lon)
                                }, verOrtofoto = { ir = if (viv.lat == null) Ir.Selector(Ir.Paso(Destino.INSPECTOR)) else Ir.Ortofoto(Ir.Paso(Destino.INSPECTOR)) }, atras = alVivienda,
                                    alHallazgos = { ir = Ir.Hallazgos(Ir.Paso(Destino.INSPECTOR)) }, zona = zonaDatos, alZona = { zonaDatos = it })
                            }
                            Destino.FOTOS -> {
                                val alcanceGal = rememberCoroutineScope()
                                var ocupado by remember { mutableStateOf<String?>(null) }
                                ocupado?.let { Cargando(it, nota = "No cierre la app.") }
                                PantallaFotos(viv, alTomar = { t, d -> ir = Ir.Camara(t, d) }, alQuitar = { f -> cambio { it.fotos.remove(f) } }, atras = alVivienda,
                                    alGaleria = { t, u ->
                                        // foto de la galería: se copia a la carpeta de la vivienda (si la borran de la galería, no se pierde)
                                        ocupado = "Trayendo la foto de la galería…"
                                        alcanceGal.launch {
                                            val r = withContext(Dispatchers.IO) { runCatching {
                                                val dest = java.io.File(almacen.carpeta(viv), "galeria_" + System.currentTimeMillis() + ".jpg")
                                                contentResolver.openInputStream(u)!!.use { ent -> dest.outputStream().use { ent.copyTo(it) } }
                                                val du = android.net.Uri.fromFile(dest)
                                                du to medirNitidez(contentResolver, du)
                                            } }
                                            r.onSuccess { (du, n) ->
                                                cambio { it.fotos.add(Foto("F" + System.currentTimeMillis(), t, du.toString(), "", 0f, 0f, 0f, true, n?.buena ?: true,
                                                    "Elegida de la galería" + (n?.takeIf { !it.buena }?.let { " · " + it.mensaje } ?: ""))) }
                                                toast("Foto agregada desde la galería")
                                            }.onFailure { toast("No se pudo usar esa foto: ${it.message}") }
                                            ocupado = null
                                        }
                                    },
                                    alPartes = { partes = emptyList(); ir = Ir.Partes },
                                    pendientes = unirPend?.map { android.net.Uri.parse(it) }, alPendientes = { unirPend = null },
                                    alUnir = { t, us ->
                                        // fachada en partes: se achican, el servidor las une y la unida queda como foto de la fachada
                                        ocupado = "Uniendo ${us.size} fotos de la fachada…"
                                        var usadasUnion = us.size
                                        var faltanUnion = emptyList<Int>()
                                        alcanceGal.launch {
                                            val r = withContext(Dispatchers.IO) { runCatching {
                                                val ladoMax = if (us.size <= 4) 2400 else 1600       // 18-dic: hasta 10 fotos sin que el envío pese demasiado
                                                val partes = us.map { u ->
                                                    val med = android.graphics.BitmapFactory.Options().apply { inJustDecodeBounds = true }
                                                    contentResolver.openInputStream(u)!!.use { android.graphics.BitmapFactory.decodeStream(it, null, med) }
                                                    var mu = 1; while (maxOf(med.outWidth, med.outHeight) / (mu * 2) >= ladoMax) mu *= 2      // se lee ya reducida (sin llenar la memoria)
                                                    val o = android.graphics.BitmapFactory.Options().apply { inSampleSize = mu }
                                                    var b = contentResolver.openInputStream(u)!!.use { android.graphics.BitmapFactory.decodeStream(it, null, o) }!!
                                                    val giro = contentResolver.openInputStream(u)?.use { androidx.exifinterface.media.ExifInterface(it).rotationDegrees } ?: 0
                                                    if (giro != 0) b = android.graphics.Bitmap.createBitmap(b, 0, 0, b.width, b.height, android.graphics.Matrix().apply { postRotate(giro.toFloat()) }, true)
                                                    val e = ladoMax.toFloat() / maxOf(b.width, b.height); if (e < 1f) b = android.graphics.Bitmap.createScaledBitmap(b, (b.width * e).toInt(), (b.height * e).toInt(), true)
                                                    val s = java.io.ByteArrayOutputStream(); b.compress(android.graphics.Bitmap.CompressFormat.JPEG, 90, s)
                                                    android.util.Base64.encodeToString(s.toByteArray(), android.util.Base64.NO_WRAP)
                                                }
                                                val res = Cliente.unir(servidor, partes)
                                                val unida = android.util.Base64.decode(res.getString("imagen"), android.util.Base64.DEFAULT)
                                                usadasUnion = res.optInt("usadas", us.size)
                                                faltanUnion = res.optJSONArray("faltan")?.let { a -> (0 until a.length()).map { a.getInt(it) } } ?: emptyList()
                                                val dest = java.io.File(almacen.carpeta(viv), "unida_" + System.currentTimeMillis() + ".jpg"); dest.writeBytes(unida)
                                                val du = android.net.Uri.fromFile(dest); du to medirNitidez(contentResolver, du)
                                            } }
                                            r.onSuccess { (du, n) ->
                                                cambio { it.fotos.add(Foto("F" + System.currentTimeMillis(), t, du.toString(), "", 0f, 0f, 0f, true, n?.buena ?: true, "Unida de ${us.size} fotos")) }
                                                toast(if (usadasUnion < us.size) "Se unieron $usadasUnion de ${us.size} fotos" + (if (faltanUnion.isNotEmpty()) " (no encajaron: " + faltanUnion.joinToString(", ") { "parte ${it + 1}" } + ")" else "") + ". Revise la imagen." else "Fachada unida: revísela antes de analizar")
                                            }.onFailure { toast(if (it.message.orEmpty().contains("ruta desconocida")) "El servidor todavía no tiene la función de unir. Use 0,5× o la panorámica del celular." else "No se pudieron unir: ${Ayudas.mensaje(it)}") }
                                            ocupado = null
                                        }
                                    })
                            }
                            Destino.ANALISIS -> PantallaAnalisis(viv, servidor, alServidor = { servidor = it; prefs.edit().putString("servidor", it).apply() },
                                analizar = { todas, avisar -> analizar(viv, servidor, todas, avisar) { cambio { } } }, atras = alVivienda)
                            Destino.REVISION -> PantallaRevision(viv, alRevisar = { k, r -> cambio { if (r == null) it.revisiones.remove(k) else it.revisiones[k] = r } }, atras = alVivienda,
                                carpeta = almacen.carpeta(viv), alEditar = { f -> ir = Ir.Editor(f.id) }, alHallazgos = { ir = Ir.Hallazgos(Ir.Paso(Destino.REVISION)) }, zona = zonaRev, alZona = { zonaRev = it }, servidor = servidor)
                            Destino.INDICE -> PantallaIndice(viv, { k, x -> cambio { it.respuestas[k] = x } }, alVivienda, alFicha = { ir = Ir.Paso(Destino.FICHA) })
                            Destino.FICHA -> {
                                // al llegar a la ficha final, la evaluación completa se manda al servidor (16-dic).
                                // 17-dic: si no se puede (sin internet, sin sesión), queda pendiente, se avisa y se reenvía sola después.
                                val alcanceMapa = rememberCoroutineScope()
                                LaunchedEffect(viv.id) {
                                    if (!viv.nombre.startsWith("EJEMPLO")) alcanceMapa.launch {
                                        marcarPendiente(viv.id)
                                        if (enviarEvaluacion(viv, servidor)) { quitarPendiente(viv.id); toast("Evaluación enviada al servidor") }
                                        else toast("No se pudo enviar la evaluación (sin internet o sin sesión). Queda guardada y se enviará sola cuando haya conexión.")
                                    }
                                }
                                PantallaFicha(viv,
                                alPdf = { runCatching { Exportar.compartir(this@MainActivity, listOf(Exportar.pdf(this@MainActivity, viv))) }.onFailure { toast("No se pudo crear el PDF: ${it.message}") } },
                                alJson = { runCatching { Exportar.compartir(this@MainActivity, listOf(Exportar.json(this@MainActivity, viv))) }.onFailure { toast("No se pudo exportar: ${it.message}") } },
                                atras = alVivienda, irA = { d -> ir = Ir.Paso(d) })
                            }
                        }
                        }
                        // 17-dic («una sola barra abajo»): dentro de una zona de los pasos 4 y 5 ya hay botones propios
                        val dentroDeZona = (p.d == Destino.REVISION && zonaRev.first >= 0) || (p.d == Destino.INSPECTOR && zonaDatos >= 0) || p.d == Destino.FICHA      // la ficha tiene sus botones (PDF)
                        if (p.d != Destino.INDICE && !dentroDeZona) BarraPasos(viv, p.d, ir = { d -> ir = Ir.Paso(d) }, alMenu = alVivienda)
                        }
                    }
                }
                }
            }
            }
        }
    }

    /** Manda una por una las fotos al servidor; guarda después de cada una. */
    private suspend fun analizar(v: Vivienda, servidor: String, todas: Boolean, avisar: (String) -> Unit, guardar: () -> Unit) {
        val fs = v.fotos.filter { it.analizable && (todas || !it.analizada) }
        val modulo = v.respuestas["B8"]?.replace(',', '.')?.toDoubleOrNull()?.div(3)
        var ok = 0
        fs.forEachIndexed { i, f ->
            avisar("Analizando ${i + 1} de ${fs.size}: ${f.toma.nombre}…")
            val err = withContext(Dispatchers.IO) { runCatching { Cliente.analizar(contentResolver, f, servidor, almacen.carpeta(v), modulo, "${v.id}") }.exceptionOrNull() }
            if (err == null) ok++ else f.error = Ayudas.mensaje(err)
            guardar()
        }
        avisar(if (fs.isEmpty()) "No había fotos pendientes." else "Listo: $ok de ${fs.size} analizadas." + if (ok < fs.size) " Revise la conexión (Wi-Fi o datos) y vuelva a analizar las pendientes." else " Sigue con el paso 4 (revisar).")
    }

    private fun toast(s: String) = Toast.makeText(this, s, Toast.LENGTH_LONG).show()

    // ---- 17-dic: envío de evaluaciones con cola de pendientes (en la prueba de campo solo 11 casas llegaron al servidor)
    private val prefsEnvio get() = getSharedPreferences("socis_eval", Context.MODE_PRIVATE)
    private fun pendientes(): Set<String> = prefsEnvio.getStringSet("pendientes_envio", emptySet()).orEmpty()
    private fun marcarPendiente(id: String) = prefsEnvio.edit().putStringSet("pendientes_envio", pendientes() + id).apply()
    private fun quitarPendiente(id: String) = prefsEnvio.edit().putStringSet("pendientes_envio", pendientes() - id).apply()

    /** Manda el resumen para el mapa + la vivienda completa (respuestas, ficha, índice). true si el servidor la guardó. */
    private suspend fun enviarEvaluacion(viv: Vivienda, servidor: String): Boolean = withContext(Dispatchers.IO) {
        if (Cliente.usuario.isBlank()) return@withContext false
        runCatching {
            val d = datosMapa(viv)
            runCatching { d.put("vivienda", org.json.JSONObject(Exportar.json(this@MainActivity, viv).readText())) }
            val r = Cliente.guardarEvaluacion(servidor, d)
            // 18-dic: solo el servidor actualizado (responde «en_mapa») guarda la ficha completa; con el antiguo se reintenta luego
            check(r.has("en_mapa")) { "el servidor todavía no guarda la ficha completa" }
        }.isSuccess
    }

    /** Al volver al inicio: reenvía las pendientes. La 1.ª vez con esta versión marca todas las casas ya hechas (recupera las del 17-dic). */
    private suspend fun reenviarPendientes(servidor: String) {
        if (!prefsEnvio.getBoolean("envio_inicial_hecho", false)) {
            val ids = almacen.todas().filter { !it.nombre.startsWith("EJEMPLO") && (it.fotos.isNotEmpty() || it.respuestas.size > 3) }.map { it.id }
            prefsEnvio.edit().putStringSet("pendientes_envio", pendientes() + ids).putBoolean("envio_inicial_hecho", true).apply()
        }
        val ids = pendientes(); if (ids.isEmpty() || Cliente.usuario.isBlank()) return
        val todas = almacen.todas().associateBy { it.id }
        var ok = 0
        for (id in ids) {
            val viv = todas[id]
            if (viv == null) { quitarPendiente(id); continue }          // la borraron del celular
            if (enviarEvaluacion(viv, servidor)) { quitarPendiente(id); ok++ }
        }
        val faltan = pendientes().size
        if (ok > 0) toast("Se enviaron $ok evaluaciones pendientes al servidor" + if (faltan > 0) " (faltan $faltan)" else "")
    }

    /** Una lectura del GPS (o de la red si no hay GPS); se deja de escuchar al recibirla o a los 30 s. */
    @SuppressLint("MissingPermission")
    private fun obtenerUbicacion(alRecibir: (Location) -> Unit) {
        if (ContextCompat.checkSelfPermission(this, Manifest.permission.ACCESS_FINE_LOCATION) != PackageManager.PERMISSION_GRANTED) {
            toast("Sin permiso de ubicación: actívalo en los ajustes del celular."); return
        }
        val lm = getSystemService(Context.LOCATION_SERVICE) as LocationManager
        val prov = listOf(LocationManager.GPS_PROVIDER, LocationManager.NETWORK_PROVIDER).filter { lm.isProviderEnabled(it) }
        if (prov.isEmpty()) { toast("La ubicación del celular está apagada."); return }
        var hecho = false
        val oyente = object : LocationListener {
            override fun onLocationChanged(l: Location) {
                if (hecho) return
                if (l.hasAccuracy() && l.accuracy > 30 && l.provider == LocationManager.GPS_PROVIDER) return   // esperar una mejor
                hecho = true; lm.removeUpdates(this); alRecibir(l)
            }
            @Deprecated("API vieja") override fun onStatusChanged(p: String?, s: Int, b: Bundle?) = Unit
            override fun onProviderEnabled(p: String) = Unit
            override fun onProviderDisabled(p: String) = Unit
        }
        prov.forEach { lm.requestLocationUpdates(it, 1000L, 0f, oyente, Looper.getMainLooper()) }
        android.os.Handler(Looper.getMainLooper()).postDelayed({
            if (!hecho) { lm.removeUpdates(oyente); prov.firstNotNullOfOrNull { lm.getLastKnownLocation(it) }?.let { hecho = true; alRecibir(it) } ?: toast("No se encontró señal de GPS. Prueba al aire libre.") }
        }, 30_000)
    }

    override fun onResume() { super.onResume(); sensor.iniciar() }
    override fun onPause() { sensor.detener(); super.onPause() }
}
