"""Perfil de lectura del articulado: qué particularidades de una fuente lee el parser.

Las leyes de la Cámara de Diputados comparten un solo formato. Cada estado
compila las suyas a su manera, y lo que hace falta para leer el PDF de uno
(un rótulo abreviado, una nota del editor entre el capítulo y su nombre) puede
estropear la lectura de otro. Por eso lo propio de una fuente no se activa con
un interruptor común: cada particularidad es un `Rasgo` con nombre, y el
perfil de cada estado (`PERFIL` en su módulo de `extractor/estatales/`) dice
cuáles lee.

Un arreglo nuevo para un estado es un rasgo nuevo que solo declara el perfil
de ese estado, o un paso de `pre_texto` escrito en su módulo. Así, por
construcción, no cambia la lectura de los demás estados ni la de las leyes
federales: `HEREDADOS` (lo que leen todos los estados desde antes de que
hubiera perfiles) no crece, y una prueba lo fija.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from enum import Enum
from typing import Callable


class Rasgo(Enum):
    """Una particularidad de los PDF de alguna fuente estatal. El comentario de
    cada rama del parser que lo consulta la describe con su ejemplo."""
    # --- limpieza de página -------------------------------------------------
    ROTULO_ABREVIADO = "rotulo-abreviado"
    NOTA_TRAS_EPIGRAFE = "nota-tras-epigrafe"
    ROTULO_SIN_PALABRA_TRAS_NOTA = "rotulo-sin-palabra-tras-nota"
    # --- texto antes de segmentar -------------------------------------------
    COMILLA_DE_DECRETO = "comilla-de-decreto"
    UNO_COMO_I = "uno-como-i"
    GLIFOS_SUELTOS = "glifos-sueltos"
    EPIGRAFE_MARGINAL = "epigrafe-marginal"
    # --- encabezados y sus nombres ------------------------------------------
    ROTULO_DE_INCISO = "rotulo-de-inciso"
    ENCABEZADO_CON_PUNTO = "encabezado-con-punto"
    NOTA_DE_DENOMINACION = "nota-de-denominacion"
    NOMBRE_DE_DOS_PARTES = "nombre-de-dos-partes"
    NOMBRE_TRAS_ENCABEZADO_CON_PUNTO = "nombre-tras-encabezado-con-punto"
    NOMBRE_PARTIDO_EN_CONJUNCION = "nombre-partido-en-conjuncion"
    NOMBRE_ENVUELTO_EN_MINUSCULA = "nombre-envuelto-en-minuscula"
    NOMBRE_CON_PUNTO = "nombre-con-punto"
    NOMBRE_DE_TITULO_CON_PUNTO = "nombre-de-titulo-con-punto"
    NOMBRE_EN_MAYUSCULAS_ENVUELTO = "nombre-en-mayusculas-envuelto"
    TITULO_SIN_ROTULO = "titulo-sin-rotulo"
    # --- epígrafes ----------------------------------------------------------
    EPIGRAFE_CON_COMAS = "epigrafe-con-comas"
    DEROGADO_FINAL_ES_TEXTO = "derogado-final-es-texto"
    EPIGRAFE_TRAS_DEROGADO = "epigrafe-tras-derogado"
    EPIGRAFE_TRAS_PARRAFO_SIN_PUNTO = "epigrafe-tras-parrafo-sin-punto"
    EPIGRAFE_MAYUSCULAS_TRAS_FRACCION_ABIERTA = "epigrafe-mayusculas-tras-fraccion-abierta"
    NOTA_ENVUELTA_NO_ES_ROTULO = "nota-envuelta-no-es-rotulo"
    EPIGRAFE_SIN_ORACIONES = "epigrafe-sin-oraciones"
    EPIGRAFE_TRAS_COMILLA_DE_CIERRE = "epigrafe-tras-comilla-de-cierre"
    EPIGRAFE_PARTIDO_TRAS_PARTICULA = "epigrafe-partido-tras-particula"
    NOTA_SIN_FECHA_NO_ES_NOTA = "nota-sin-fecha-no-es-nota"
    # --- notas dentro de un bloque de encabezado ----------------------------
    NOTA_DE_ENCABEZADO_TRAS_ARTICULO = "nota-de-encabezado-tras-articulo"
    NOTA_SIGUE_EN_BLOQUE = "nota-sigue-en-bloque"
    NOTA_DEL_EDITOR_SIGUE = "nota-del-editor-sigue"
    NOTA_DE_ENCABEZADO_PARTIDA = "nota-de-encabezado-partida"
    NOTA_DEL_EDITOR_TRAS_NOMBRE = "nota-del-editor-tras-nombre"
    # --- rótulos de artículo ------------------------------------------------
    LETRA_SIN_ARTICULO = "letra-sin-articulo"
    SIC_ES_EL_ESPERADO = "sic-es-el-esperado"
    SIC_EN_LA_LETRA = "sic-en-la-letra"
    BIS_ANTES_DE_SU_BASE = "bis-antes-de-su-base"
    CITA_DE_ESTE_CODIGO = "cita-de-este-codigo"
    ORDINAL_SIN_O = "ordinal-sin-o"
    # --- dónde empieza la ley -----------------------------------------------
    PREAMBULO_ANTES_DEL_ARTICULO_1 = "preambulo-antes-del-articulo-1"
    INTERLINEADO_DE_LA_LEY = "interlineado-de-la-ley"
    # --- limpieza de página y cortes de párrafo (Yucatán) ------------------
    NUMERO_DE_PAGINA_PARTIDO = "numero-de-pagina-partido"
    SANGRIA_TRAS_SALTO_DE_PAGINA = "sangria-tras-salto-de-pagina"
    FRACCION_ENTRE_CORCHETES = "fraccion-entre-corchetes"
    FRACCION_TRAS_CONJUNCION_CON_COMA = "fraccion-tras-conjuncion-con-coma"
    PARRAFO_SOLO_CON_ESPACIO = "parrafo-solo-con-espacio"
    RENGLON_DE_LISTA_EN_COLUMNAS = "renglon-de-lista-en-columnas"
    # --- epígrafes (Yucatán) -------------------------------------------------
    EPIGRAFE_EN_ROTULO_SUELTO = "epigrafe-en-rotulo-suelto"
    EPIGRAFE_EN_ROTULO_ENVUELTO_EN_MINUSCULA = "epigrafe-en-rotulo-envuelto-en-minuscula"
    EPIGRAFE_CON_COMAS_JUNTO_A_DEROGADO = "epigrafe-con-comas-junto-a-derogado"
    EPIGRAFE_PARTIDO_EN_MAYUSCULA = "epigrafe-partido-en-mayuscula"
    EPIGRAFE_EN_ROTULO_LARGO = "epigrafe-en-rotulo-largo"
    EPIGRAFE_EN_ROTULO_CON_PUNTO = "epigrafe-en-rotulo-con-punto"
    # El epígrafe suelto que cierra con punto ('Carrera Judicial.') con su nota
    # de epígrafe debajo ('Epígrafe reformado DO 28-08-2025') y el artículo
    # después: es el epígrafe de ese artículo, no un párrafo del anterior.
    EPIGRAFE_CON_PUNTO_ANTES_DE_SU_NOTA = "epigrafe-con-punto-antes-de-su-nota"
    FRACCION_TRAS_COMA_Y = "fraccion-tras-coma-y"
    # El artículo con letra cuyo número no tiene artículo propio ('Artículo
    # 28-A.-' tras el 27, sin un 'Artículo 28.-' en la ley): abre el número.
    LETRA_SIN_SU_BASE = "letra-sin-su-base"
    # El nombre del capítulo que envuelve a un segundo renglón en minúscula con
    # punto ('De las sesiones … mediante el uso de las' / 'tecnologías de la
    # información y la comunicación.') con su nota ('Capítulo adicionado D.O.
    # 22-07-2020') entre el nombre y el artículo.
    NOMBRE_ENVUELTO_ANTES_DE_NOTA = "nombre-envuelto-antes-de-nota"
    # Los transitorios de la ley abren con 'Artículos transitorios', en
    # minúscula y solo en su renglón (Ley de la Fiscalía General): ahí termina
    # el articulado, como con 'TRANSITORIOS'.
    TRANSITORIOS_EN_MINUSCULA = "transitorios-en-minuscula"
    # La cita de un artículo en ordinal que el renglón deja al principio
    # ('…MENCIONADAS EN EL' / 'ARTÍCULO PRIMERO DE ESTE ORDENAMIENTO, …', Ley del
    # Servicio Civil de Chiapas, 7) no es otro artículo del decreto de
    # expedición: ahí no termina el articulado.
    CITA_DE_ARTICULO_ORDINAL = "cita-de-articulo-ordinal"
    # El renglón del rótulo que abre una oración ('Artículo 11 Ter. Para la
    # atención de los delitos…, la Fiscalía General' / 'del Estado… contará
    # con…'; 'Artículo 11 Quáter. La Vicefiscalía Especializada…'): lo que sigue
    # al rótulo no es su epígrafe si empieza con artículo determinado o 'Para',
    # o si lleva un verbo en futuro. Es el primer renglón del texto.
    EPIGRAFE_EN_ROTULO_NO_ES_ORACION = "epigrafe-en-rotulo-no-es-oracion"
    # Michoacán: la nota de reforma va antes del rótulo con su epígrafe
    # ('(REFORMADO, P.O. 25 DE ABRIL DE 2017)' / 'Artículo 119. Homicidio de
    # persona menor de edad'). La nota abre el artículo, y el epígrafe, que el
    # PDF pone entre ella y el texto, queda en el texto (y en el contexto).
    EPIGRAFE_EN_ROTULO_TRAS_NOTA_ES_TEXTO = "epigrafe-en-rotulo-tras-nota-es-texto"
    # Michoacán: la sección derogada cuyo rótulo el PDF omite y deja su nota y
    # su nombre en MAYÚSCULAS ('(DEROGADA CON LOS ARTÍCULOS QUE LA INTEGRAN, P.O.
    # …)' / 'DEL CONSEJO CONSULTIVO'), con el artículo siguiente debajo: es
    # estructura, no el final del artículo anterior.
    NOMBRE_TRAS_NOTA_DE_DEROGACION = "nombre-tras-nota-de-derogacion"
    # La fracción que cierra sin puntuación ('…en las gacetas municipales para
    # que entre en vigor' / 'V. La posibilidad de considerar…'), sin el espacio
    # de un párrafo, seguida de la numeral romana que sigue a la que abrió unos
    # renglones antes ('IV. El medio en que se difundirá…'): es otra fracción.
    FRACCION_CONSECUTIVA_SIN_CIERRE = "fraccion-consecutiva-sin-cierre"
    # El artículo del decreto de expedición en minúsculas ('Artículo segundo. Se
    # expide la Ley de Procuración de Justicia Ambiental…'), tras el último
    # artículo de la ley: ahí termina el articulado, como con 'ARTÍCULO SEGUNDO'.
    ARTICULO_DE_DECRETO_EN_MINUSCULAS = "articulo-de-decreto-en-minusculas"
    # --- epígrafes (Guanajuato) ---------------------------------------------
    # El epígrafe de un renglón, sin puntuación, justo encima del artículo, en
    # una ley donde casi todo artículo lleva el suyo, aunque lleve un verbo en
    # futuro ('Normas administrativas … que se podrán emitir').
    EPIGRAFE_CON_VERBO_EN_FUTURO = "epigrafe-con-verbo-en-futuro"
    # El mismo epígrafe corto, envuelto en dos renglones o con la nota de
    # reforma del artículo entre él y el rótulo.
    EPIGRAFE_EN_FUTURO_ENVUELTO_O_ANOTADO = "epigrafe-en-futuro-envuelto-o-anotado"
    # --- encabezados derogados (Puebla) --------------------------------------
    # El nombre 'Sección derogada' (sin fecha) bajo el rótulo de un encabezado
    # derogado, con el artículo debajo: es su nombre, no una nota de reforma.
    NOMBRE_DEROGADO_DE_ENCABEZADO = "nombre-derogado-de-encabezado"
    # --- notas dentro de un bloque de encabezado (Veracruz) ------------------
    # La marca 'Se deroga' de un capítulo derogado, sin punto, y debajo la nota
    # previa completa del primer artículo ('(DEROGADO, 4 DE FEBRERO DE 2025)' /
    # 'Artículo 259-A. Se deroga'): la nota no sigue a la marca, es del artículo.
    NOTA_TRAS_DEROGA_DE_ENCABEZADO = "nota-tras-deroga-de-encabezado"
    # --- cortes de párrafo por la geometría ---------------------------------
    PARRAFO_SIN_PUNTO_AL_PIE = "parrafo-sin-punto-al-pie"
    # El párrafo que cierra su oración al pie de la página en un renglón que
    # queda muy antes del margen de una página justificada ('…quienes se
    # encargarán de verificarlo.' / 'Asimismo, serán responsables…', Ley
    # Orgánica de la Administración Pública de Chiapas, art. 14): un renglón que
    # sigue en el siguiente se habría estirado hasta el margen.
    PARRAFO_CERRADO_AL_PIE_CORTO = "parrafo-cerrado-al-pie-corto"
    # Michoacán: la última fracción de una lista (la anterior cierra con '; y,')
    # cierra con punto al pie de la página, aunque su renglón llegue al margen
    # ('XI. El colectivo a la preservación de bienes considerados como patrimonio
    # cultural.' / 'Los derechos urbanos fundamentales…', Código de Desarrollo
    # Urbano, 7 Undecies): la oración que abre la página siguiente es otro
    # párrafo, el que cierra el artículo tras la lista.
    ULTIMA_FRACCION_CERRADA_AL_PIE = "ultima-fraccion-cerrada-al-pie"
    # Michoacán: la lista de municipios y cabeceras ('Copándaro; Copándaro de
    # Galeana' / 'Cotija; Cotija de la Paz', Ley Orgánica Municipal, art. 3)
    # lleva una entrada por renglón, cada una su párrafo; la que cierra la
    # página y la que abre la siguiente también, aunque en el salto de página
    # no haya espacio entre párrafos que medir.
    ENTRADA_NOMBRE_Y_CABECERA_AL_PIE = "entrada-nombre-y-cabecera-al-pie"
    # --- tablas sin bordes (Guanajuato) -------------------------------------
    # Una fila numerada de una tabla de dos columnas sin bordes cuyas dos
    # celdas dicen lo mismo y envuelven igual ('11. Dolores Hidalgo Cuna de la
    # Dolores Hidalgo Cuna de la' / 'Independencia Nacional Independencia
    # Nacional'): sale intercalada por renglones; se lee celda por celda.
    FILA_DE_CELDAS_IGUALES_ENVUELTA = "fila-de-celdas-iguales-envuelta"
    # --- notas al pie (Puebla) ----------------------------------------------
    # La nota de reforma sin punto final que termina en su fecha ('485 Fracción
    # reformada el 05/dic/2003') está completa: el renglón que sigue ('III.-
    # Coadyuvar con…') no es parte de ella. Sin esto, la nota «abierta» se
    # comía el resto del artículo hasta el siguiente.
    NOTA_CERRADA_CON_FECHA = "nota-cerrada-con-fecha"
    # Un renglón justificado que no cierra la oración, sin sitio para la
    # palabra siguiente y con más espacio del normal debajo, sigue en el
    # siguiente también cuando éste empieza con una palabra de una letra ('…a
    # los que se destine' / 'a los internos en función…'), no solo con una de
    # dos o más.
    SIGUE_CON_PALABRA_DE_UNA_LETRA = "sigue-con-palabra-de-una-letra"
    # --- cortes de párrafo por la geometría (Chiapas) -----------------------
    # El renglón que acaba en la palabra de una cita ('…a que se refiere el
    # artículo 45, fracción' / 'LXIV de esta Ley; …') sigue en el siguiente,
    # que abre con su numeral sin el punto ni el guion de una fracción, aunque
    # el PDF deje entre ambos el espacio de un párrafo.
    CITA_PARTIDA_EN_NUMERAL = "cita-partida-en-numeral"
    # El rótulo con su epígrafe de una oración separado por '.-' ('Artículo
    # 213.- Impugnación de constancias en Trabajo a Favor de la Comunidad.'),
    # que cierra antes del margen: es su propio párrafo, como con '.'.
    ROTULO_EPIGRAFE_CON_GUION = "rotulo-epigrafe-con-guion"
    # El salto de renglón forzado a media oración, con el espacio de un párrafo
    # debajo: el renglón corto acaba en una palabra sin puntuación y el
    # siguiente sigue en minúscula ('…Solo el Centro de Comando y Control que la
    # haya compartido' / 'puede decidir sobre su actualización…', Ley del
    # Sistema Estatal de Seguridad Pública, 156): es el mismo párrafo.
    SALTO_FORZADO_A_MEDIA_ORACION = "salto-forzado-a-media-oracion"
    # --- cortes de párrafo por la geometría (Puebla) ------------------------
    # El inciso de letra con punto ('b. Por correo electrónico…') tras el
    # renglón que cierra el anterior ('a. A través de la Plataforma Nacional;
    # o', Ley de Transparencia, 82) abre su párrafo aunque el espacio entre
    # ambos (1.4 veces el interlineado) no llegue al de un párrafo.
    INCISO_DE_LETRA_TRAS_CIERRE = "inciso-de-letra-tras-cierre"
    # --- encabezados (Jalisco, Chiapas) ------------------------------------
    # El nombre de un encabezado en caja normal que cierra con punto, bajo un
    # rótulo en MAYÚSCULAS ('CAPÍTULO I' / 'Ataques a las Vías de
    # Comunicación.' / 'Artículo 125.', Código Penal de Jalisco) o bajo un
    # Título en caja normal y antes de su primer capítulo ('Título Décimo
    # Tercero' / 'De los Fondos de Ayuda Federal.' / 'Capítulo I', Ley del
    # Sistema Estatal de Seguridad Pública de Chiapas): es su nombre, no el
    # último párrafo del artículo anterior.
    NOMBRE_CON_PUNTO_ANTES_DE_ARTICULO_O_ENCABEZADO = "nombre-con-punto-antes-de-articulo-o-encabezado"
    # La marca 'Derogado' (sin punto) sola en su renglón, tras el último
    # artículo de un capítulo y justo antes del encabezado del capítulo
    # derogado que sigue ('Artículo 197. …' / 'Derogado' / 'CAPÍTULO II' /
    # 'Injurias' / 'Artículo 198. Derogado.', Código Penal de Jalisco): anota la
    # estructura, no es texto del artículo.
    DEROGADO_ANTES_DE_ENCABEZADO = "derogado-antes-de-encabezado"
    # El rótulo de un Título o Capítulo que es la cita con que termina la
    # oración del renglón anterior ('…AL POSEEDOR QUE LO SEA A' / 'TITULO DE
    # DUEÑO.' / 'ARTÍCULO 6.-'; '…CONFORME AL CAPITULO III,' / 'TITULO
    # TERCERO.', Código de Procedimientos Civiles de Chiapas): sin nombre y con
    # el artículo justo debajo, sigue en el párrafo.
    ENCABEZADO_A_MEDIA_ORACION = "encabezado-a-media-oracion"
    # El epígrafe en MAYÚSCULAS que cierra con punto, de pocas palabras o con
    # forma de rótulo ('DE LA FIJACION DE LA LITIS.', 'EXCEPCIONES
    # DILATORIAS.'), tras un fin de oración y con el artículo (o su nota de
    # reforma y el artículo) debajo (Código de Procedimientos Civiles de
    # Chiapas, todo en mayúsculas).
    EPIGRAFE_MAYUSCULAS_CON_PUNTO = "epigrafe-mayusculas-con-punto"
    # El epígrafe de una letra con punto y un nombre en caja normal, sin
    # puntuación final ('A. Testimonios', 'B. Copias Certificadas', 'C.
    # Certificaciones', Ley del Notariado de Puebla): un rótulo, aunque su
    # letra (C, D, L, M) sea también un numeral romano de fracción.
    ROTULO_DE_LETRA_CON_PUNTO = "rotulo-de-letra-con-punto"
    # El rótulo de un Título, Capítulo o Sección con ordinal de la veintena o
    # la treintena ('Capítulo Vigésimo' / 'Cumplimiento y Ejecución de
    # Sanciones…' / '(ADICIONADO, P.O. …)' / 'Artículo 320.', Código de Justicia
    # Administrativa de Michoacán): es estructura, como 'Capítulo Décimo
    # Noveno', y no texto del artículo anterior.
    ORDINAL_VIGESIMO = "ordinal-vigesimo"
    # Oaxaca: el rótulo con ordinal 'Undécimo' o 'Duodécimo' ('CAPÍTULO
    # UNDÉCIMO' / 'DE LOS ORGANISMOS DE PARTICIPACIÓN SOCIAL…' / 'ARTÍCULO
    # 52.', Ley de Ordenamiento Territorial) o el 'Título Único' en caja de
    # título ('LIBRO CUARTO' / 'DE LA ADMINISTRACIÓN INTERNA…' / 'Título Único'
    # / 'De su naturaleza…' / 'Artículo 47.', Ley Orgánica del Poder
    # Judicial), y el ordinal en minúscula ('Título primero', bajo 'LIBRO
    # OCTAVO'): es estructura, como 'CAPÍTULO DÉCIMO' o 'TÍTULO ÚNICO', y no
    # el último párrafo del artículo anterior ni el nombre del encabezado.
    ORDINAL_UNDECIMO_O_UNICO = "ordinal-undecimo-o-unico"
    # Un rótulo completo fuera del orden de la numeración, entre un artículo y
    # el que le sigue: 'ARTICULO 12.' entre el 10 y el 11 (Código Fiscal de
    # Michoacán, el PDF imprime 10, 12, 11, 13), 'Artículo 259 A.-' entre el
    # 250 y el 251 (Código Fiscal de Chiapas). Es un artículo, no una cita: su
    # rótulo cierra con punto y abre una oración tras un fin de oración o una
    # nota, el rótulo siguiente es el esperado y esa clave no vuelve a
    # aparecer como rótulo. La numeración sigue donde iba.
    ROTULO_FUERA_DE_ORDEN = "rotulo-fuera-de-orden"
    # Oaxaca: el nombre de un Capítulo que cierra con punto, justo bajo su
    # rótulo, dentro del bloque que sigue al nombre de su Título ('Titulo
    # Tercero' / 'Del Gobierno Municipal.' / 'Capítulo I' / 'De la Integración
    # e Instalación del Ayuntamiento.' / 'ARTÍCULO 29.-', Ley Orgánica
    # Municipal): es estructura, como el nombre sin punto, y el bloque entero
    # desemboca en el artículo.
    NOMBRE_CON_PUNTO_BAJO_SU_ROTULO = "nombre-con-punto-bajo-su-rotulo"
    # Oaxaca: el nombre de un encabezado derogado, justo bajo su rótulo y con
    # su nota debajo, dentro del bloque de varios encabezados que desemboca en
    # el artículo ('LIBRO TERCERO' / 'De las sucesiones. Se deroga.' / nota /
    # 'TITULO PRIMERO' / 'Disposiciones preliminares. Se deroga.' / nota /
    # 'Artículo 1184.- Se deroga.', Código Civil): es estructura, no texto del
    # artículo anterior.
    NOMBRE_DEROGADO_BAJO_SU_ROTULO = "nombre-derogado-bajo-su-rotulo"
    # Oaxaca: el nombre en caja normal de un Capítulo en MAYÚSCULAS que lleva
    # comas y cierra con punto, justo bajo su rótulo y con el artículo (o la
    # nota del capítulo y el artículo) debajo ('CAPITULO II.' / 'Conspiración,
    # sedición y otros desórdenes públicos.' / 'ARTÍCULO 146.-', Código Penal),
    # también si envuelve tras la coma en un renglón en minúscula
    # ('Inhabilitación, destitución o suspensión de cargos,' / 'empleos públicos
    # o ejercicio de profesiones o actividades técnicas.'): es estructura, no el
    # último párrafo del artículo anterior.
    NOMBRE_CON_COMAS_BAJO_SU_ROTULO = "nombre-con-comas-bajo-su-rotulo"
    # Oaxaca: la fracción derogada que es solo su numeral y la marca, sin punto
    # ('XXIII. DEROGADA', al pie de la página), seguida de un renglón que abre
    # en mayúscula ('La dirección de contraloría interna contará…', Ley
    # Orgánica del Poder Judicial, 77): cierra su párrafo, como si llevara punto.
    FRACCION_DEROGADA_SIN_PUNTO = "fraccion-derogada-sin-punto"
    # Oaxaca: el renglón con la sangría colgante de una fracción ('I. Seis
    # días, … del dictamen realizado.' / '      Cuando el contador público
    # registrado tenga su domicilio…', Código Fiscal, 156), con el interlineado
    # normal y tras un renglón que llegó al margen: sigue en la fracción, aunque
    # la anterior cierre la oración. Sin el espacio de un párrafo no abre otro.
    SANGRIA_COLGANTE_DE_FRACCION = "sangria-colgante-de-fraccion"
    # Oaxaca: una sigla sola entre paréntesis en su renglón ('Habitacional
    # residencial. 0.15 del valor diario de la Unidad de Medida y Actualización'
    # / '(UMA)', Ley de Hacienda Municipal, 36) no es una nota de reforma: se
    # ubica en la geometría como cualquier renglón, y el espacio de párrafo que
    # la sigue separa las filas de la tarifa.
    SIGLA_ENTRE_PARENTESIS_SE_UBICA = "sigla-entre-parentesis-se-ubica"
    # Oaxaca: la nota de un encabezado con su nombre que el PDF pone al final
    # del último artículo de ese encabezado, justo antes del bloque de
    # encabezado siguiente ('(Sección Séptima adicionada mediante Decreto
    # Número 1236, …)' / 'LIBRO SEGUNDO.', Código Penal, 136 Bis), o entre
    # sus notas de reforma ('Capítulo IV Bis adicionado mediante Decreto Núm.
    # 704, …' / 'Artículo reformado mediante Decreto …', Ley Orgánica
    # Municipal, 126 Unvicies): anota la estructura, no el artículo.
    NOTA_DE_ENCABEZADO_CON_NOMBRE = "nota-de-encabezado-con-nombre"
    # Oaxaca: la fracción que cierra con ';' o '; y' y llega al margen, seguida
    # de la numeral con guion de la siguiente ('…de carácter municipal; y' /
    # 'IV.- Colaborar en las actividades…', Ley Orgánica Municipal, 27): es
    # otra fracción, como con 'IV. ' (la numeral 'no cabe' solo en apariencia).
    FRACCION_GUION_TRAS_CIERRE = "fraccion-guion-tras-cierre"
    # Oaxaca: el renglón que cierra su párrafo con un guion en vez del punto
    # ('…autorizar, controlar y vigilar la utilización del suelo en sus
    # jurisdicciones territoriales-' / 'En los municipios que se rigen por sus
    # propios sistemas normativos…', Ley Orgánica Municipal, 43): acaba muy
    # antes del margen, con más espacio que entre renglones (sin llegar al de
    # un párrafo) y el siguiente abre en mayúscula. Abre otro párrafo.
    GUION_COMO_PUNTO_FINAL = "guion-como-punto-final"


@dataclass(frozen=True)
class Perfil:
    # Lee las convenciones comunes a las compilaciones estatales (rótulos de
    # `ARTICULO_ESTATAL_RE`, 'CÁPITULO', notas que siguen en otro renglón…).
    estatal: bool = False
    rasgos: frozenset[Rasgo] = frozenset()
    # Pasos propios de la fuente sobre el texto ya limpio, antes de segmentar:
    # cada uno recibe el texto y lo devuelve. Viven en el módulo del estado.
    pre_texto: tuple[Callable[[str], str], ...] = ()
    # Pasos propios de la fuente sobre las páginas ya limpias (sin encabezados
    # ni números de página), dentro de `articulado.limpiar_paginas`: cada uno
    # recibe la lista de páginas y la devuelve. A diferencia de `pre_texto`, su
    # resultado es también el texto contra el que `verificar.cobertura`
    # comprueba la extracción: sirve para reordenar renglones (una nota al pie
    # que el PDF deja a media oración), no para quitar ni cambiar texto.
    pre_paginas: tuple[Callable[[list[str]], list[str]], ...] = ()

    def __post_init__(self) -> None:
        if (self.rasgos or self.pre_texto or self.pre_paginas) and not self.estatal:
            raise ValueError("solo un perfil estatal lleva rasgos o pasos propios")
        ajenos = [r for r in self.rasgos if not isinstance(r, Rasgo)]
        if ajenos:
            raise ValueError(f"rasgos desconocidos: {ajenos}")

    def lee(self, rasgo: Rasgo) -> bool:
        return rasgo in self.rasgos

    def con(self, *rasgos: Rasgo, pre_texto: tuple[Callable[[str], str], ...] = (),
            pre_paginas: tuple[Callable[[list[str]], list[str]], ...] = ()) -> "Perfil":
        """Este perfil más unos rasgos y pasos propios."""
        return replace(self, rasgos=self.rasgos | frozenset(rasgos),
                       pre_texto=self.pre_texto + tuple(pre_texto),
                       pre_paginas=self.pre_paginas + tuple(pre_paginas))


FEDERAL = Perfil()

# Lo que el parser leía en toda ley estatal cuando un solo interruptor activaba
# todo lo estatal. Los estados publicados entonces se verificaron así, y un
# estado nuevo empieza con lo mismo. No se le agregan rasgos: uno nuevo va en
# el perfil del estado que lo necesita.
HEREDADOS = frozenset({
    Rasgo.ROTULO_ABREVIADO, Rasgo.NOTA_TRAS_EPIGRAFE, Rasgo.COMILLA_DE_DECRETO,
    Rasgo.UNO_COMO_I, Rasgo.GLIFOS_SUELTOS, Rasgo.EPIGRAFE_MARGINAL,
    Rasgo.ROTULO_DE_INCISO, Rasgo.ENCABEZADO_CON_PUNTO, Rasgo.NOTA_DE_DENOMINACION,
    Rasgo.NOMBRE_DE_DOS_PARTES, Rasgo.NOMBRE_TRAS_ENCABEZADO_CON_PUNTO,
    Rasgo.NOMBRE_PARTIDO_EN_CONJUNCION, Rasgo.NOMBRE_ENVUELTO_EN_MINUSCULA,
    Rasgo.NOMBRE_CON_PUNTO, Rasgo.NOMBRE_DE_TITULO_CON_PUNTO,
    Rasgo.NOMBRE_EN_MAYUSCULAS_ENVUELTO, Rasgo.TITULO_SIN_ROTULO,
    Rasgo.EPIGRAFE_CON_COMAS, Rasgo.DEROGADO_FINAL_ES_TEXTO, Rasgo.EPIGRAFE_TRAS_DEROGADO,
    Rasgo.EPIGRAFE_TRAS_PARRAFO_SIN_PUNTO, Rasgo.NOTA_ENVUELTA_NO_ES_ROTULO,
    Rasgo.EPIGRAFE_SIN_ORACIONES, Rasgo.NOTA_DE_ENCABEZADO_TRAS_ARTICULO,
    Rasgo.NOTA_SIGUE_EN_BLOQUE, Rasgo.NOTA_DEL_EDITOR_SIGUE,
    Rasgo.NOTA_DE_ENCABEZADO_PARTIDA, Rasgo.NOTA_DEL_EDITOR_TRAS_NOMBRE,
    Rasgo.LETRA_SIN_ARTICULO, Rasgo.SIC_ES_EL_ESPERADO, Rasgo.SIC_EN_LA_LETRA,
    Rasgo.BIS_ANTES_DE_SU_BASE, Rasgo.CITA_DE_ESTE_CODIGO, Rasgo.ORDINAL_SIN_O,
})

ESTATAL_BASE = Perfil(estatal=True, rasgos=HEREDADOS)


def de(estatal: "bool | Perfil") -> Perfil:
    """El perfil que corresponde a un interruptor `estatal` (o el perfil mismo)."""
    if isinstance(estatal, Perfil):
        return estatal
    return ESTATAL_BASE if estatal else FEDERAL
