package pe.socis.estabilizador

import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

fun colorCategoria(c: String?) = when (c) {
    "BAJA" -> Color(0xFF2E9E5B); "MEDIA" -> Color(0xFFC98F00); "ALTA" -> Color(0xFFD64545); else -> Color(0xFF777777)
}

/** Lo que el modelo vio y sirve como pista para un parámetro. Es solo una pista: la clase la pone el inspector. */
private fun pistas(v: Vivienda, n: Int): List<Pair<String, String>> {
    val codigos = when (n) {
        1 -> listOf("C4" to "Muro confinado visible", "C5" to "Columna sin viga")
        7 -> listOf("D1" to "Piso blando", "D2" to "Volado", "D3" to "Discontinuidad", "A6" to "Pisos")
        10 -> listOf("D5" to "Parapeto")
        11 -> listOf("F1" to "Grietas", "F2" to "Humedad", "F3" to "Acero expuesto")
        else -> emptyList()
    }
    return codigos.mapNotNull { (c, nombre) -> Evaluar.delModelo(v, c)?.let { nombre to it.valor } }
}

/** Paso 6: un tablero con botones (¿entra en el método?, P1…P11, resumen). Cada botón abre su pregunta; ya no hay que tocar «Siguiente» 13 veces. */
@Composable
fun PantallaIndice(v: Vivienda, alCambiar: (String, String) -> Unit, atras: () -> Unit, alFicha: () -> Unit) {
    val r = v.respuestas
    val res = Indice.calcular(r)
    val total = Indice.PARAMETROS.size + 2                    // admisión + 11 + resumen (las alertas aparte se quitaron el 16-dic)
    var pagina by remember(v.id) { mutableIntStateOf(-1) }    // -1 = tablero
    androidx.activity.compose.BackHandler(enabled = pagina >= 0) { pagina = -1 }
    val scroll = rememberScrollState()
    LaunchedEffect(pagina) { scroll.scrollTo(0) }
    val color = colorCategoria(res.categoria)

    Column(Modifier.fillMaxSize().background(FONDO)) {
        Encabezado("Vulnerabilidad", when (pagina) { -1 -> "Elija un parámetro"; 0 -> "¿Entra en el método?"; total - 1 -> "Resumen"; else -> "Parámetro $pagina de 11" },
            atras = { if (pagina >= 0) pagina = -1 else atras() }) {
            Text(res.categoria ?: if (res.salida == "Fuera de alcance") "FUERA" else "Pendiente", color = Color.White, fontWeight = FontWeight.Bold, fontSize = 13.sp,
                modifier = Modifier.background(color, RoundedCornerShape(50)).padding(horizontal = 12.dp, vertical = 6.dp))
        }
        Column(Modifier.weight(1f).verticalScroll(scroll).padding(14.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            when (pagina) {
                -1 -> Tablero(r, res) { pagina = it }
                0 -> Indice.ADMISION.forEach { (k, texto) ->
                    Tarjeta {
                        Text(texto, fontSize = 16.sp, fontWeight = FontWeight.Bold)
                        Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                            listOf("Sí", "No").forEach { o ->
                                val sel = r[k] == o
                                Button(onClick = { alCambiar(k, if (sel) "" else o) }, modifier = Modifier.weight(1f).height(48.dp),
                                    colors = ButtonDefaults.buttonColors(containerColor = if (sel) AZUL else MaterialTheme.colorScheme.surfaceVariant,
                                        contentColor = if (sel) Color.White else Color(0xFF17222D))) { Text(o, fontSize = 16.sp) }
                            }
                        }
                    }
                }
                total - 1 -> Resumen(r, res) { pagina = it }
                else -> Parametro(v, Indice.PARAMETROS[pagina - 1], alCambiar)
            }
        }
        Surface(shadowElevation = 8.dp) {
            Row(Modifier.fillMaxWidth().padding(12.dp), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                if (pagina < 0) {
                    OutlinedButton(onClick = atras, modifier = Modifier.weight(1f).height(52.dp)) { Text("‹ Menú") }
                    Button(onClick = alFicha, modifier = Modifier.weight(1.5f).height(52.dp)) { Text("Ver ficha ›", fontSize = 16.sp, fontWeight = FontWeight.Bold) }
                } else {
                    OutlinedButton(onClick = { pagina = -1 }, modifier = Modifier.weight(1f).height(52.dp)) { Text("‹ Parámetros") }
                    Button(onClick = { if (pagina < total - 1) pagina++ else alFicha() }, modifier = Modifier.weight(1.5f).height(52.dp)) {
                        Text(if (pagina == total - 1) "Ver ficha ›" else "Siguiente ›", fontSize = 16.sp, fontWeight = FontWeight.Bold)
                    }
                }
            }
        }
    }
}

/** Tablero: resultado arriba y un botón por pregunta con su clase. */
@Composable
private fun Tablero(r: Map<String, String>, res: Indice.Resultado, irA: (Int) -> Unit) {
    Column(Modifier.fillMaxWidth().background(colorCategoria(res.categoria), RoundedCornerShape(18.dp)).clickable { irA(Indice.PARAMETROS.size + 1) }.padding(16.dp)) {
        Text(res.categoria?.let { "Vulnerabilidad $it" } ?: res.salida, color = Color.White, fontWeight = FontWeight.Bold, fontSize = 20.sp)
        if (res.salida != "Fuera de alcance") Text(
            if (res.pendientes.isEmpty()) "Índice %.0f de 100".format(res.ivnMin) else "Índice entre %.0f y %.0f · %d sin dato".format(res.ivnMin, res.ivnMax, res.pendientes.size),
            color = Color.White, fontSize = 14.sp)
        Text("Toque para ver el resumen", color = Color.White.copy(alpha = 0.85f), fontSize = 12.sp)
    }
    val admitida = Indice.ADMISION.all { (k, _) -> !r[k].isNullOrEmpty() }
    Boton("¿Entra en el método?", if (admitida) "respondido" else "falta responder", if (admitida) HECHO else AVISO, Modifier.fillMaxWidth(), Iconos.casa) { irA(0) }
    Indice.PARAMETROS.chunked(2).forEach { par ->
        Row(Modifier.fillMaxWidth().height(IntrinsicSize.Max), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            par.forEach { p ->
                val c = Indice.clases(r, p).let { if (it.length == 4) "" else it }
                Boton("P${p.n}. ${p.nombre}", if (c.isEmpty()) "sin dato" else "clase " + c.toList().joinToString(" o "),
                    if (c.length == 1) HECHO else if (c.isEmpty()) Color(0xFF9AA5B1) else AVISO, Modifier.weight(1f).fillMaxHeight(), Iconos.parametro(p.n)) { irA(p.n) }
            }
            if (par.size == 1) Spacer(Modifier.weight(1f))
        }
    }
}

@Composable
private fun Boton(titulo: String, estado: String, tono: Color, modifier: Modifier, icono: androidx.compose.ui.graphics.vector.ImageVector? = null, alTocar: () -> Unit) {
    Column(modifier.background(Color.White, RoundedCornerShape(14.dp)).border(1.dp, Color(0xFFD0D6DE), RoundedCornerShape(14.dp)).clickable { alTocar() }.padding(12.dp),
        verticalArrangement = Arrangement.spacedBy(6.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            icono?.let { Box(Modifier.size(32.dp).background(tono.copy(alpha = 0.15f), RoundedCornerShape(50)), contentAlignment = Alignment.Center) { Icono(it, tono, 18.dp) }; Spacer(Modifier.width(8.dp)) }
            Text(titulo, fontWeight = FontWeight.Bold, fontSize = 14.sp, color = Color(0xFF17222D))
        }
        Text(estado, fontSize = 12.sp, fontWeight = FontWeight.Bold, color = Color.White,
            modifier = Modifier.background(tono, RoundedCornerShape(50)).padding(horizontal = 10.dp, vertical = 3.dp))
    }
}

@Composable
private fun Parametro(v: Vivienda, p: Indice.Parametro, alCambiar: (String, String) -> Unit) {
    val r = v.respuestas
    val marcadas = if (Indice.aMano(r, p)) (r[p.clave] ?: "").filter { it in Indice.LETRAS } else (Reglas.automatica(r, p.n) ?: (r[p.clave] ?: "").filter { it in Indice.LETRAS })
    Row(verticalAlignment = Alignment.CenterVertically) {
        Box(Modifier.size(40.dp).background(Color(0xFFE3F0FB), RoundedCornerShape(50)), contentAlignment = Alignment.Center) { Icono(Iconos.parametro(p.n), AZUL, 22.dp) }
        Spacer(Modifier.width(10.dp))
        Text(p.nombre, fontWeight = FontWeight.Bold, fontSize = 21.sp, color = Color(0xFF17222D))
    }
    Text(p.ayuda, fontSize = 14.sp, color = Color(0xFF5C6B7A))
    val vistas = pistas(v, p.n)
    if (vistas.isNotEmpty()) Column(Modifier.fillMaxWidth().background(MaterialTheme.colorScheme.primaryContainer, RoundedCornerShape(12.dp)).padding(12.dp)) {
        Text("Lo que vio el modelo", fontSize = 12.sp, fontWeight = FontWeight.Bold, color = AZUL)
        vistas.forEach { (nombre, valor) -> Text("$nombre: $valor", fontSize = 13.sp) }
    }
    val auto = Reglas.automatica(r, p.n)
    val aMano = Indice.aMano(r, p)
    Column(Modifier.fillMaxWidth().background(Color.White, RoundedCornerShape(12.dp)).padding(12.dp)) {
        Text(if (auto == null) "Sin datos para calcularlo: llene el paso «Datos del método» o marque la clase."
            else "Calculado con sus datos: " + auto.toList().joinToString(" o ") + if (p.n == 3) Indice.p3(r)?.let { "  (α %.2f a %.2f)".format(it.alfaMin, it.alfaMax) + it.detalle().let { d -> if (d.isEmpty()) "" else "\n$d" } } ?: "" else "",
            fontSize = 13.sp, fontWeight = FontWeight.Bold, color = if (auto == null) Color.Gray else AZUL)
        if (aMano) Row(verticalAlignment = Alignment.CenterVertically) {
            Text("Usted lo cambió a mano.", fontSize = 12.sp, color = AVISO, modifier = Modifier.weight(1f))
            OutlinedButton(onClick = { alCambiar(p.clave + "_M", "") }) { Text("Volver al cálculo") }
        }
    }
    p.criterios.forEachIndexed { i, texto ->
        val letra = Indice.LETRAS[i]
        val sel = letra in marcadas
        val tono = listOf(Color(0xFF2E9E5B), Color(0xFF7BA428), Color(0xFFC98F00), Color(0xFFD64545))[i]
        Row(
            Modifier.fillMaxWidth().background(if (sel) tono.copy(alpha = 0.14f) else Color.White, RoundedCornerShape(16.dp))
                .border(if (sel) 2.dp else 1.dp, if (sel) tono else Color(0xFFDDE3EA), RoundedCornerShape(16.dp))
                .clickable { alCambiar(p.clave, Indice.LETRAS.filter { (it in marcadas) != (it == letra) }); alCambiar(p.clave + "_M", "1") }.padding(14.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Box(Modifier.size(38.dp).background(tono, RoundedCornerShape(50)), contentAlignment = Alignment.Center) {
                Text(if (sel) "✓" else "$letra", color = Color.White, fontWeight = FontWeight.Bold, fontSize = 17.sp)
            }
            Text(texto, fontSize = 14.sp, modifier = Modifier.padding(start = 12.dp))
        }
    }
    Text(if (marcadas.isEmpty()) "Sin marcar = sin dato. Si duda, marque varias." else "Marcado: ${marcadas.toList().joinToString(" o ")}", fontSize = 12.sp, color = Color.Gray)
}

@Composable
private fun Resumen(r: Map<String, String>, res: Indice.Resultado, irA: (Int) -> Unit) {
    Column(Modifier.fillMaxWidth().background(colorCategoria(res.categoria), RoundedCornerShape(20.dp)).padding(20.dp)) {
        Text(res.categoria?.let { "Vulnerabilidad $it" } ?: res.salida, color = Color.White, fontWeight = FontWeight.Bold, fontSize = 24.sp)
        if (res.salida != "Fuera de alcance") Text(
            if (res.pendientes.isEmpty()) "Índice %.1f de 100".format(res.ivnMin)
            else "Índice entre %.0f y %.0f · %d sin dato".format(res.ivnMin, res.ivnMax, res.pendientes.size), color = Color.White, fontSize = 15.sp)
        if (res.alertas.isNotEmpty()) Text("⚠ ${res.alertas.size} alerta(s): derivar", color = Color.White, fontWeight = FontWeight.Bold)
    }
    Tarjeta {
        Indice.PARAMETROS.forEach { p ->
            val c = Indice.clases(r, p).let { if (it.length == 4) "" else it }      // lo mismo que usa el índice
            Row(Modifier.fillMaxWidth().clickable { irA(p.n) }.padding(vertical = 8.dp), verticalAlignment = Alignment.CenterVertically) {
                Text("P${p.n}. ${p.nombre}", fontSize = 14.sp, modifier = Modifier.weight(1f))
                Text(if (c.isEmpty()) "sin dato" else c.toList().joinToString("/"), fontWeight = FontWeight.Bold,
                    color = if (c.length == 1) HECHO else Color.Gray, fontSize = 14.sp)
            }
        }
    }
    Text("Sirve para ordenar qué viviendas inspeccionar primero; no reemplaza la evaluación de un ingeniero. Con cortes 20/40 saldría: ${res.alterna2040 ?: "indeterminada"}.",
        fontSize = 11.sp, color = Color.Gray)
}

@Composable
private fun Numero(r: Map<String, String>, k: String, texto: String, alCambiar: (String, String) -> Unit) {
    OutlinedTextField(value = r[k] ?: "", onValueChange = { alCambiar(k, it) }, label = { Text(texto) }, singleLine = true,
        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal), modifier = Modifier.fillMaxWidth())
}

@Composable
private fun Ayuda(r: Map<String, String>, alCambiar: (String, String) -> Unit, campos: List<Pair<String, String>>, clase: String?, clave: String) {
    campos.forEach { (k, t) -> Numero(r, k, t, alCambiar) }
    if (clase != null) OutlinedButton(onClick = { alCambiar(clave, clase) }) { Text("Con estas medidas sale ${clase.toList().joinToString("/")} · usar") }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun CalculoP3(r: Map<String, String>, alCambiar: (String, String) -> Unit) {
    var abierto by remember { mutableStateOf(false) }
    val p3 = Indice.p3(r)
    OutlinedButton(onClick = { abierto = !abierto }) { Text(if (abierto) "Ocultar cálculo" else "Calcular con el croquis") }
    if (abierto) {
        Numero(r, "IV_P3_AX", "Área de muros en X (m²) = Σ largo × espesor", alCambiar)
        Numero(r, "IV_P3_AY", "Área de muros en Y (m²)", alCambiar)
        Numero(r, "IV_P3_AT", "Área techada (m²)", alCambiar)
        Numero(r, "IV_P3_N", "Número de pisos", alCambiar)
        Numero(r, "IV_P3_H", "Altura de entrepiso (m)", alCambiar)
        Text("Ladrillo del muro portante (sin marcar = no se sabe)", fontSize = 12.sp)
        FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            Indice.UNIDADES.forEach { (u, _) -> FilterChip(selected = r["IV_P3_U"] == u, onClick = { alCambiar("IV_P3_U", if (r["IV_P3_U"] == u) "" else u) }, label = { Text(u, fontSize = 12.sp) }) }
        }
        Text("Solo muros confinados de 1,20 m o más.", fontSize = 11.sp, color = Color.Gray)
    }
    if (p3 != null) OutlinedButton(onClick = { alCambiar("IV_P3", p3.clases) }) {
        Text("α = %.2f a %.2f → %s · usar".format(p3.alfaMin, p3.alfaMax, p3.clases.toList().joinToString("/")))
    }
}
