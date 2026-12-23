package pe.socis.estabilizador

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

/**
 * 17-dic: ficha final con SEMÁFORO («más visual»): arriba el resultado grande con la foto y una barra del índice;
 * luego un semáforo por parámetro (A verde · B verde claro · C naranja · D rojo; con rango, todos sus colores),
 * «por qué sale así» (los 3 que más pesan), el resumen de la foto por zona y lo que falta. El detalle, plegado.
 */
val COLOR_CLASE_IV = mapOf('A' to Color(0xFF2E9E5B), 'B' to Color(0xFF8BC34A), 'C' to Color(0xFFF08C00), 'D' to Color(0xFFD64545))

@Composable
fun PantallaFicha(v: Vivienda, alPdf: () -> Unit, alJson: () -> Unit, atras: () -> Unit, irA: ((Destino) -> Unit)? = null) {
    val ficha = Evaluar.ficha(v)
    val pend = Evaluar.pendientesRevision(v)
    val iv = Indice.calcular(v.respuestas)
    var confirmarPdf by remember { mutableStateOf(false) }
    var detalle by remember { mutableStateOf(false) }
    if (confirmarPdf) AlertDialog(onDismissRequest = { confirmarPdf = false }, title = { Text("La ficha está incompleta") },
        text = { Text("Faltan $pend valores por revisar o el índice todavía no se puede calcular. El PDF saldrá incompleto. ¿Compartir igual?") },
        confirmButton = { TextButton(onClick = { confirmarPdf = false; alPdf() }) { Text("Compartir igual") } },
        dismissButton = { TextButton(onClick = { confirmarPdf = false }) { Text("Volver a revisar") } })
    Column(Modifier.fillMaxSize().background(FONDO)) {
        Encabezado("Ficha de evaluación", v.nombre, atras)
        LazyColumn(Modifier.weight(1f), contentPadding = PaddingValues(12.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            // 1. resultado grande
            item { Resultado(v, iv) }
            // 2. semáforo de los 11 parámetros
            item { SemaforoParametros(v, iv) }
            // 3. por qué sale así
            if (iv.salida != "Fuera de alcance") item { PorQue(v) }
            // 4. resumen de la foto por zona
            item { ResumenZonas(ficha) }
            // 5. lo que falta
            val faltan = pasosDe(v).filter { !it.hecho && it.destino != Destino.FICHA }
            if (faltan.isNotEmpty() || iv.pendientes.isNotEmpty()) item {
                Tarjeta {
                    Text("¿Qué falta?", fontWeight = FontWeight.Bold, fontSize = 17.sp, color = AZUL)
                    faltan.forEach { p ->
                        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                            Icono(Iconos.paso(p.destino), AVISO, 20.dp)
                            Column(Modifier.weight(1f).padding(start = 8.dp)) {
                                Text(p.corto, fontWeight = FontWeight.SemiBold, fontSize = 14.sp)
                                Text(p.estado, fontSize = 12.sp, color = Color(0xFF5C6B7A))
                            }
                            if (irA != null && p.habilitado) OutlinedButton(onClick = { irA(p.destino) }) { Text("Ir ›") }
                        }
                    }
                    if (iv.pendientes.isNotEmpty()) {
                        Text("Parámetros sin dato: " + iv.pendientes.joinToString(", ") { "P${it.n}" }, fontSize = 13.sp, color = Color(0xFF8A4B00))
                        if (irA != null) OutlinedButton(onClick = { irA(Destino.INSPECTOR) }) { Text("Completar en Datos del método ›") }
                    }
                }
            }
            // 6. ficha completa, plegada
            item {
                OutlinedButton(onClick = { detalle = !detalle }, modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp)) {
                    Text(if (detalle) "▲ Ocultar la ficha completa" else "▼ Ver la ficha completa (todos los datos)")
                }
            }
            if (detalle) Bloque.entries.forEach { b ->
                val filas = ficha[b] ?: return@forEach
                item(key = b.name) {
                    Tarjeta {
                        Text(b.titulo, fontWeight = FontWeight.Bold, color = AZUL)
                        filas.forEach { f ->
                            HorizontalDivider(color = FONDO)
                            Row(verticalAlignment = Alignment.Top) {
                                Column(Modifier.weight(1f)) {
                                    Text(f.item.nombre, fontWeight = FontWeight.Bold, fontSize = 13.sp)
                                    Text(f.valor.valor, fontSize = 13.sp)
                                    Text(listOf(f.item.norma, f.origen).filter { it.isNotEmpty() }.joinToString(" · "), fontSize = 12.sp, color = Color(0xFF5C6B7A))
                                }
                                if (f.valor.estado != "info") {
                                    if (f.origen.contains("sin revisar") && f.valor.estado == "ok") Etiqueta("nd", "Sin revisar")
                                    else Etiqueta(f.valor.estado, Estados.etiqueta(f.item.codigo, f.valor.estado))
                                }
                            }
                        }
                        if (b == Bloque.VALIDACION) Evaluar.validacion(v).forEach { Text(it, fontSize = 12.sp, color = AZUL) }
                    }
                }
            }
            item { Text("Tamizaje preliminar de vulnerabilidad sísmica. No reemplaza la evaluación de un ingeniero.", fontSize = 11.sp, color = Color.Gray, modifier = Modifier.padding(horizontal = 4.dp)) }
        }
        Row(Modifier.fillMaxWidth().padding(12.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Button(onClick = { if (pend > 0 || iv.categoria == null) confirmarPdf = true else alPdf() }, modifier = Modifier.weight(1f).heightIn(min = 48.dp).objetivoGuia("pdf")) { Text("Compartir PDF") }
            OutlinedButton(onClick = alJson, modifier = Modifier.weight(1f).heightIn(min = 48.dp)) { Text("Exportar datos") }
        }
    }
}

/** Foto de la fachada con el resultado grande y la barra del índice (0–100 con BAJA · MEDIA · ALTA). */
@Composable
private fun Resultado(v: Vivienda, iv: Indice.Resultado) {
    val col = colorCategoria(iv.categoria)
    Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(16.dp)).background(Color.White)) {
        val foto = v.fachada ?: v.fotos.firstOrNull { it.analizada }
        val bmp = remember(foto?.id) { foto?.let { fotoBase(it) } }
        if (bmp != null) androidx.compose.foundation.Image(bmp.asImageBitmapSeguro(), "Fachada", Modifier.fillMaxWidth().heightIn(max = 220.dp),
            contentScale = androidx.compose.ui.layout.ContentScale.Crop)
        Column(Modifier.fillMaxWidth().background(col.copy(alpha = 0.12f)).padding(16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Text("VULNERABILIDAD SÍSMICA", fontSize = 12.sp, fontWeight = FontWeight.Bold, color = Color(0xFF44505C), letterSpacing = 1.sp)
            Text(iv.categoria ?: iv.salida.uppercase(), fontSize = 34.sp, fontWeight = FontWeight.Bold, color = col)
            if (iv.salida != "Fuera de alcance") {
                Text(if (iv.ivnMax - iv.ivnMin < 0.5) "Índice %.0f de 100".format(iv.ivnMin) else "Índice entre %.0f y %.0f de 100".format(iv.ivnMin, iv.ivnMax),
                    fontSize = 15.sp, color = Color(0xFF17222D))
                BarraIndice(iv.ivnMin, iv.ivnMax)
                if (iv.categoria == null) Text("Con los datos que faltan, puede salir más de una categoría.", fontSize = 13.sp, color = Color(0xFF8A4B00))
            }
            iv.alertas.forEach { Text("⚠ $it", fontSize = 13.sp, fontWeight = FontWeight.SemiBold, color = colorCategoria("ALTA")) }
        }
    }
}

private fun android.graphics.Bitmap.asImageBitmapSeguro() = this.asImageBitmap()

/** Barra 0–100 con las tres zonas y el índice (un punto, o un tramo si es rango). */
@Composable
private fun BarraIndice(lo: Double, hi: Double) {
    Column {
        Canvas(Modifier.fillMaxWidth().height(28.dp)) {
            val w = size.width; val y = size.height / 2; val alto = 12.dp.toPx()
            fun x(v: Double) = (v.coerceIn(0.0, 100.0) / 100 * w).toFloat()
            drawRoundRect(colorCategoria("BAJA"), Offset(0f, y - alto / 2), Size(x(Indice.CORTE_MEDIA), alto), androidx.compose.ui.geometry.CornerRadius(alto / 2))
            drawRect(colorCategoria("MEDIA"), Offset(x(Indice.CORTE_MEDIA), y - alto / 2), Size(x(Indice.CORTE_ALTA) - x(Indice.CORTE_MEDIA), alto))
            drawRoundRect(colorCategoria("ALTA"), Offset(x(Indice.CORTE_ALTA), y - alto / 2), Size(w - x(Indice.CORTE_ALTA), alto), androidx.compose.ui.geometry.CornerRadius(alto / 2))
            if (hi - lo >= 0.5) drawRect(Color(0xFF17222D).copy(alpha = 0.35f), Offset(x(lo), y - alto), Size(x(hi) - x(lo), alto * 2))
            listOf(lo, hi).distinct().forEach { v -> drawCircle(Color.White, alto * 0.9f, Offset(x(v), y)); drawCircle(Color(0xFF17222D), alto * 0.6f, Offset(x(v), y)) }
        }
        Row(Modifier.fillMaxWidth()) {
            Text("BAJA", fontSize = 11.sp, color = colorCategoria("BAJA"), modifier = Modifier.weight(Indice.CORTE_MEDIA.toFloat()))
            Text("MEDIA", fontSize = 11.sp, color = colorCategoria("MEDIA"), modifier = Modifier.weight((Indice.CORTE_ALTA - Indice.CORTE_MEDIA).toFloat()))
            Text("ALTA", fontSize = 11.sp, color = colorCategoria("ALTA"), modifier = Modifier.weight((100 - Indice.CORTE_ALTA).toFloat()), textAlign = TextAlign.End)
        }
    }
}

/** Círculo de semáforo de una clase o de un rango de clases (varios colores en gajos). */
@Composable
private fun Luz(clases: String, tam: androidx.compose.ui.unit.Dp = 30.dp) {
    Box(Modifier.size(tam), contentAlignment = Alignment.Center) {
        Canvas(Modifier.fillMaxSize()) {
            val c = clases.filter { it in COLOR_CLASE_IV }
            if (c.isEmpty()) { drawCircle(Color(0xFFBDBDBD)); return@Canvas }
            val paso = 360f / c.length
            c.forEachIndexed { i, l -> drawArc(COLOR_CLASE_IV.getValue(l), -90f + i * paso, paso, useCenter = true) }
        }
        Text(if (clases.length == 1) clases else "", color = Color.White, fontWeight = FontWeight.Bold, fontSize = 14.sp)
    }
}

@Composable
private fun SemaforoParametros(v: Vivienda, iv: Indice.Resultado) {
    val r = v.respuestas
    Tarjeta {
        Text("Semáforo de los 11 parámetros", fontWeight = FontWeight.Bold, fontSize = 17.sp)
        Row(horizontalArrangement = Arrangement.spacedBy(10.dp), verticalAlignment = Alignment.CenterVertically) {
            Text("mejor", fontSize = 12.sp, color = Color(0xFF5C6B7A))
            "ABCD".forEach { l -> Luz("$l", 22.dp) }
            Text("peor", fontSize = 12.sp, color = Color(0xFF5C6B7A))
        }
        Text("Gris: sin dato. Varios colores: todavía no se sabe la clase exacta (falta algún dato).", fontSize = 11.sp, color = Color(0xFF5C6B7A))
        Indice.PARAMETROS.forEach { p ->
            val c = Indice.clases(r, p)
            val sinDato = iv.pendientes.any { it.n == p.n }
            Row(Modifier.fillMaxWidth().padding(vertical = 2.dp), verticalAlignment = Alignment.CenterVertically) {
                Luz(if (sinDato) "" else c)
                Column(Modifier.weight(1f).padding(start = 10.dp)) {
                    Text("P${p.n} · ${p.nombre}", fontSize = 14.sp, fontWeight = FontWeight.SemiBold)
                    Text(when { sinDato -> "sin dato"; c.length == 1 -> "clase $c"; else -> "entre ${c.first()} y ${c.last()}" } + " · peso %.2f".format(p.peso).replace('.', ','),
                        fontSize = 12.sp, color = Color(0xFF5C6B7A))
                }
            }
        }
    }
}

/** Los 3 parámetros que más suman al índice (peor clase posible × peso). */
@Composable
private fun PorQue(v: Vivienda) {
    val r = v.respuestas
    val aporte = Indice.PARAMETROS.map { p -> val c = Indice.clases(r, p); p to c.maxOf { p.k[Indice.LETRAS.indexOf(it)] * p.peso } }
        .filter { it.second > 0 }.sortedByDescending { it.second }.take(3)
    if (aporte.isEmpty()) return
    Tarjeta {
        Text("Por qué sale así", fontWeight = FontWeight.Bold, fontSize = 17.sp)
        Text("Lo que más pesa en el índice:", fontSize = 13.sp, color = Color(0xFF44505C))
        aporte.forEachIndexed { i, (p, _) ->
            val c = Indice.clases(r, p)
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text("${i + 1}.", fontWeight = FontWeight.Bold, modifier = Modifier.width(22.dp))
                Luz(c, 22.dp)
                Text("  P${p.n} ${p.nombre} (${if (c.length == 1) c else "${c.first()}–${c.last()}"})", fontSize = 14.sp)
            }
        }
    }
}

/** Lo que salió de la foto, por zona: cuántos no cumplen, cuántos dudosos y cuántos bien. Se abre para ver cuáles. */
@Composable
private fun ResumenZonas(ficha: Map<Bloque, List<Fila>>) {
    Tarjeta {
        Text("Lo que se vio en la casa", fontWeight = FontWeight.Bold, fontSize = 17.sp)
        listOf(Bloque.ELEMENTOS to "Elementos y confinamiento", Bloque.IRREGULARIDADES to "Irregularidades", Bloque.PATOLOGIAS to "Daños").forEach { (b, nombre) ->
            val filas = ficha[b].orEmpty().filter { it.valor.estado in setOf("ok", "revisar", "problema") }
            if (filas.isEmpty()) return@forEach
            var abierto by remember(b) { mutableStateOf(false) }
            val mal = filas.count { it.valor.estado == "problema" }; val duda = filas.count { it.valor.estado == "revisar" }; val bien = filas.count { it.valor.estado == "ok" }
            Column(Modifier.fillMaxWidth().border(1.dp, Color(0xFFDDE3EA), RoundedCornerShape(12.dp)).clickable { abierto = !abierto }.padding(10.dp),
                verticalArrangement = Arrangement.spacedBy(6.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Box(Modifier.size(14.dp).clip(CircleShape).background(if (mal > 0) ROJO else if (duda > 0) AMBAR else VERDE))
                    Text("  $nombre", fontWeight = FontWeight.SemiBold, fontSize = 15.sp, modifier = Modifier.weight(1f))
                    Text(if (abierto) "▲" else "▼", color = Color(0xFF8A97A5))
                }
                Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    if (mal > 0) Etiqueta("problema", if (b == Bloque.ELEMENTOS) "$mal no cumple" else "$mal sí hay")
                    if (duda > 0) Etiqueta("revisar", "$duda dudoso${if (duda > 1) "s" else ""}")
                    if (bien > 0) Etiqueta("ok", if (b == Bloque.ELEMENTOS) "$bien cumple${if (bien > 1) "n" else ""}" else "$bien no hay")
                }
                if (abierto) filas.sortedBy { Estados.orden.indexOf(it.valor.estado) }.forEach { f ->
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Box(Modifier.size(10.dp).clip(CircleShape).background(colorEstado(f.valor.estado)))
                        Text("  ${f.item.nombre}: ${f.valor.valor.replace('\n', ' ')}", fontSize = 13.sp)
                    }
                }
            }
        }
    }
}
