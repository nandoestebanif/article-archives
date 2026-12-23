package pe.socis.estabilizador

import java.net.ConnectException
import java.net.SocketTimeoutException
import java.net.UnknownHostException

/** Textos de ayuda de cada dato del método (qué es, cómo se mide, fórmula o umbral) y mensajes de error legibles. */
object Ayudas {
    val TEXTO = mapOf(
        "IV_P3_MT" to "Largo × espesor de TODOS los muros del piso, resistan o no (m²). Ej.: 42 m × 0,13 m = 5,5 m².",
        "IV_P3_AT" to "Área techada del piso, medida por fuera (m²). Puede copiarla de la ortofoto.",
        "IV_P3_N" to "Pisos de la casa contando desde el 1.º. Ej.: casa de 2 pisos = 2.",
        "IV_P3_H" to "Altura de piso a piso (m), promedio. Típico: 2,5 m.",
        "IV_P8_L" to "Mayor distancia entre dos muros transversales que sostienen un mismo muro, de eje a eje (m).",
        "IV_P8_S" to "Espesor del muro portante cuya longitud midió (cm). Ej.: l = 3 m y s = 13 cm → l/s = 23.",
        "IV_P1_SOLERA" to "¿Hay una viga de concreto sobre los muros, sin cortes, en cada piso? Mire el borde de la losa o un hueco. Si el muro está tarrajeado y no se ve, marque «No se puede observar desde afuera».",
        "IV_P1_ENC" to "Mire esquinas, cruces y extremos de muros: ¿hay columna en todos? Si en unos sí y en otros no (muros confinados solo por 2 o 3 lados), marque «En algunos». Si está tarrajeado, mire desde la azotea o un hueco; si no se ve, «No se puede observar desde afuera».",
        "IV_P1_AMARRE" to "¿Los ladrillos de un muro se traban con los del muro que cruza (dientes), o hay una grieta vertical continua en la esquina?",
        "IV_P2_J" to "Mida el grosor de la junta con regla en 5 puntos. Llena = mortero sin huecos; fuera de rango = menos de 10 mm o más de 15 mm.",
        "IV_PC_U" to "Ladrillo del piso típico, visto en un borde o vano de ese piso.",
        "IV_PU_U" to "Ladrillo del último piso, visto en un borde o vano de ese piso.",
        "IV_PC_PISO" to "Normalmente 2. Llene el piso típico solo si tiene pandereta, menos muros o muros sin confinar.",
        "IV_P4_TERRENO" to "Roca = se ve afloramiento o no se cava con pico. Si duda: «No se sabe».",
        "IV_P4_P" to "Pendiente (%) = desnivel ÷ distancia horizontal × 100, medida cuesta abajo. Ej.: sube 3 m en 10 m → 30 %. Use el nivel del celular sobre una regla, o el mapa.",
        "IV_P4_DH" to "Diferencia de cota entre el punto más alto y el más bajo donde apoya el cimiento (m). Casa plana: 0.",
        "IV_P4_CIM" to "¿Hay cimiento de concreto o piedra bajo los muros? Si no se ve, «No se puede observar desde afuera».",
        "IV_P4_EMP" to "¿Hay pirca, muro de contención o un corte del terreno que empuje la pared de la casa?",
        "IV_SUELO" to "Solo se usa para la junta mínima con la casa vecina; no cambia el índice.",
        "IV_P5_TIPO" to "Losa de concreto = techo rígido. Madera o calamina = flexible. En casa de 1 piso se califica el techo.",
        "IV_P5_CON" to "¿La losa se vació junto con la viga solera, sin juntas abiertas ni viguetas sueltas? Si no ve el apoyo: «No se puede observar desde afuera».",
        "IV_P5_DES" to "¿Hay pisos irregulares? Es decir, medios niveles o losas escalonadas: una parte del piso está más alta o más baja que otra en el mismo nivel.",
        "IV_P6_MENOR" to "Lado corto del rectángulo que encierra la casa (m). β1 = lado menor ÷ lado mayor × 100.",
        "IV_P6_MAYOR" to "Lado largo de ese rectángulo (m). Ej.: 5 × 15 m → β1 = 33 %.",
        "IV_P6_SAL" to "Es el «rincón»: cuánto se mete (o sobresale) la parte de la casa que no es rectangular, como una L o una U. Mídalo en metros desde el rectángulo que encierra la casa. β2 = c ÷ b × 100. Ej.: 1,5 m en una casa de 15 m → 10 %. Casa rectangular: 0.",
        "IV_P7_AB_A" to "Ancho de la parte del 1.er piso que no tiene muros (cochera, tienda), en metros. 0 si no hay. La app calcula el % del área.",
        "IV_P7_AB_F" to "Fondo de esa parte abierta, en metros (de la fachada hacia adentro).",
        "IV_P7_T" to "Si una parte de la casa sube más pisos que el resto (como una torre), mida cuánto sobresale en altura (T, en metros). 0 si no hay.",
        "IV_P7_HT" to "Altura total de la casa desde el terreno hasta el techo más alto (H, en metros). La app calcula T ÷ H.",
        "IV_P7_RET" to "Mida cuántos metros se mete (retiro) o sobresale (volado) un piso respecto al de abajo. Retiro y volado cuentan igual. La app lo convierte al % de área que pide el método dividiendo entre el lado menor (a). Si no hay, escriba 0.",
        "IV_P7_TORRE" to "Cuerpo alto y angosto sobre el resto (T/H). Si no hay, deje vacío.",
        "IV_P7_MAT" to "¿Material distinto entre pisos con cambio importante de rigidez (sólido abajo, pandereta arriba)?",
        "IV_P9_CUB" to "Tipo de techo. Empuja a los muros = tijerales o bóveda sin tirante que los abren hacia afuera. Empuja poco = liviana inclinada o tijeral con tirante. No empuja = losa o liviana plana.",
        "IV_P9_SOL" to "¿Hay viga de concreto en el borde de los muros, bajo la cubierta, o tirantes de amarre?",
        "IV_P10_PAR" to "Altura del parapeto desde la losa. Retirado = el borde de la losa queda al menos 1,5 veces su altura detrás. Arriostrado = con columnetas o viga de remate.",
        "IV_P10_TAN" to "Anclado = base fijada al techo con pernos, dados o topes de concreto. «Sin anclaje» = el tanque está apoyado solo por su peso (lo más común). Con el sismo puede deslizarse o volcarse, sobre todo si está vacío o a medias.",
        "IV_P10_SUE" to "¿Hay ladrillos o materiales sueltos sobre el techo, o volados añadidos que se mueven al empujarlos?",
        "IV_P11_ANCHO" to "Ancho de la grieta más grande (mm), con regla o tarjeta de fisuras. Cortes: menos de 1 / 1–2 / 2–3 / más de 3 mm. Sin grietas: 0.",
        "IV_P11_DIF" to "Solo importa si el ancho es de 1 a 2 mm: ¿hay grietas en todo el piso o son locales?",
        "IV_P11_DIAG" to "Diagonal = inclinada unos 45° en el muro; en X = dos diagonales cruzadas.",
        "IV_P11_X" to "Dos diagonales cruzadas en un muro del 1.er piso.",
        "IV_P11_ELEM" to "¿La grieta más ancha está en un muro o columna (estructura), o en tarrajeo, parapeto o tabique?",
        "IV_P11_PLOMO" to "¿Se ve inclinado a simple vista? Con plomada o nivel si duda.",
        "IV_P11_HUM" to "Superficial = mancha sin pérdida. Con pérdida = eflorescencia, ladrillo que se desmorona o tarrajeo caído en la base.",
        "IV_P11_ACE" to "Óxido superficial = acero visible con óxido y sección intacta. Pérdida de sección = varilla adelgazada o concreto desprendido en el nudo.",
        "IV_TORSION" to "Fachada abierta y fondo cerrado, o muros concentrados a un solo lado (indicio; no cambia el índice).",
        "IV_VUELCO" to "Muro alto o largo sin arriostre, tímpano o cerco. Si responde Sí, anote sus medidas abajo.",
        "IV_GOL_DESNIVEL" to "Golpeteo: si la losa de la casa vecina está a otro nivel, al sismo puede chocar contra sus columnas.",
        "IV_GOL_H" to "Altura desde el terreno hasta el punto de choque (m). Junta mínima = 0,02 × S × H, y no menos de 3 cm.",
        "IV_CC" to "Columna con altura libre reducida por un desnivel del terreno o un muro a media altura.",
    )

    fun de(d: Reglas.Dato) = d.ayuda.ifEmpty { TEXTO[d.clave].orEmpty() }

    private val TECNICO = Regex("(?i)(exception|failed|content://|java\\.|refused|timed out|timeout|unable|connect|socket|unexpected|errno|http)")

    /** Mensaje en español sencillo para el inspector; el detalle técnico no se muestra. */
    fun mensaje(t: Throwable?): String {
        val m = t?.message.orEmpty()
        return when {
            t is ConnectException || t is UnknownHostException || t is SocketTimeoutException || m.contains("connect", true) || m.contains("timeout", true) || m.contains("timed out", true) ->
                "Sin conexión con el servidor. Revise el Wi-Fi o los datos y vuelva a intentar."
            t is SecurityException || m.contains("no access to", true) || m.contains("content://") || t is java.io.FileNotFoundException ->
                "No se puede abrir esta foto. Tómela de nuevo."
            m.contains("fuera de la ortofoto", true) -> "Esa ubicación está fuera de la zona con foto aérea. Elija la casa en el mapa."
            m.isNotBlank() && !TECNICO.containsMatchIn(m) -> m.replaceFirstChar { it.uppercase() }.let { if (it.last() in ".!?") it else "$it." }
            else -> "No se pudo completar. Intente de nuevo."
        }
    }
}

/** Textos que llegan del servidor: «DTM» se dice MDT (modelo digital del terreno) y no se muestran nombres de personas. */
fun limpiarTexto(s: String): String = s.replace("DTM", "MDT").replace(Regex("\\s*\\((?:hipótesis )?de Benson\\)|\\s*de Benson|Benson"), "").trim()
