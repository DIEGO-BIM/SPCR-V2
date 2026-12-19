"""Tablas IEC 62305-2 / IEC 62305-3 / NTC 4552 y catálogos de la aplicación.

Fuentes:
  IEC 62305-1:2010  Principios generales
  IEC 62305-2:2010  Gestión del riesgo
  IEC 62305-3:2010  Daño físico a las estructuras y peligro para las personas
  IEC 62305-4:2010  Sistemas eléctricos y electrónicos internos
  NTC 4552 (serie)  Adopción colombiana
  RETIE Art. 16 / Libro 3 (SPCR)
"""

from __future__ import annotations

PI = 3.141592653589793

# ---------------------------------------------------------------------------
# Niveles de protección (LPL) y clase de LPS — IEC 62305-1 Tabla 1 y 62305-3 Tablas 2-4
# ---------------------------------------------------------------------------
NIVELES_LPS = {
    "I": {
        "nombre": "Nivel I (clase I) — máxima protección",
        "radio_esfera_m": 20.0,
        "malla_m": 5.0,
        "espaciamiento_bajantes_m": 10.0,
        "ki": 0.08,
        "PB": 0.02,
        "PSPD": 0.01,
        "Iimp_kA": 200,
        "eta": 0.98,
        "angulos": [(2, 70), (10, 45), (20, 25)],
        "h_max_angulo_m": 20.0,
    },
    "II": {
        "nombre": "Nivel II (clase II)",
        "radio_esfera_m": 30.0,
        "malla_m": 10.0,
        "espaciamiento_bajantes_m": 10.0,
        "ki": 0.06,
        "PB": 0.05,
        "PSPD": 0.02,
        "Iimp_kA": 150,
        "eta": 0.95,
        "angulos": [(2, 80), (10, 55), (20, 35), (30, 25)],
        "h_max_angulo_m": 30.0,
    },
    "III": {
        "nombre": "Nivel III (clase III)",
        "radio_esfera_m": 45.0,
        "malla_m": 15.0,
        "espaciamiento_bajantes_m": 15.0,
        "ki": 0.04,
        "PB": 0.10,
        "PSPD": 0.03,
        "Iimp_kA": 100,
        "eta": 0.90,
        "angulos": [(2, 80), (10, 60), (20, 45), (30, 35), (45, 25)],
        "h_max_angulo_m": 45.0,
    },
    "IV": {
        "nombre": "Nivel IV (clase IV) — mínima LPS formal",
        "radio_esfera_m": 60.0,
        "malla_m": 20.0,
        "espaciamiento_bajantes_m": 20.0,
        "ki": 0.04,
        "PB": 0.20,
        "PSPD": 0.05,
        "Iimp_kA": 100,
        "eta": 0.80,
        "angulos": [(2, 85), (10, 65), (20, 55), (30, 45), (45, 35), (60, 25)],
        "h_max_angulo_m": 60.0,
    },
}

SIN_LPS = {
    "nombre": "Sin LPS",
    "radio_esfera_m": None,
    "malla_m": None,
    "espaciamiento_bajantes_m": None,
    "ki": None,
    "PB": 1.0,
    "PSPD": 1.0,
    "Iimp_kA": None,
    "eta": 0.0,
}

# Riesgo tolerable — IEC 62305-2 Tabla 4
RT = {
    "R1": 1.0e-5,  # pérdida de vidas humanas
    "R2": 1.0e-3,  # pérdida de servicio público
    "R3": 1.0e-4,  # pérdida de patrimonio cultural
    "R4": 1.0e-3,  # pérdidas económicas
}

# Factor de emplazamiento Cd — IEC 62305-2 Tabla A.2
CD_EMPLAZAMIENTO = {
    "rodeada_mas_alta": {
        "nombre": "Rodeada por objetos más altos",
        "Cd": 0.25,
        "nota": "Estructura más baja que el entorno en un radio ~3H.",
    },
    "rodeada_igual": {
        "nombre": "Rodeada por objetos de igual o menor altura",
        "Cd": 0.50,
        "nota": "Edificios vecinos de altura comparable o menor.",
    },
    "aislada": {
        "nombre": "Aislada (sin objetos a menos de 3H)",
        "Cd": 1.00,
        "nota": "Estructura aislada en terreno llano.",
    },
    "colina": {
        "nombre": "Aislada en cima de colina o promontorio",
        "Cd": 2.00,
        "nota": "Exposición máxima. Cd = 2 (IEC 62305-2 Tabla A.2).",
    },
}

# Factor ambiental Ce — IEC 62305-2 Tabla A.4
CE_AMBIENTE = {
    "rural": {"nombre": "Rural", "Ce": 1.0},
    "suburbano": {"nombre": "Suburbano", "Ce": 0.5},
    "urbano": {"nombre": "Urbano", "Ce": 0.1},
    "urbano_altos": {"nombre": "Urbano con edificios altos", "Ce": 0.01},
}

# Factor de instalación de línea Ci — IEC 62305-2 Tabla A.3
CI_LINEA = {
    "aerea": {"nombre": "Línea aérea", "Ci": 1.0},
    "subterranea": {"nombre": "Línea subterránea", "Ci": 0.5},
    "subterranea_apantallada": {"nombre": "Cable subterráneo apantallado / ducto metálico", "Ci": 0.01},
}

# Tipo de línea Ct
CT_LINEA = {
    "bt": {"nombre": "Energía de baja tensión", "Ct": 1.0},
    "mt": {"nombre": "Energía de media / alta tensión (con transformador)", "Ct": 0.2},
    "telecom": {"nombre": "Telecomunicaciones / datos", "Ct": 1.0},
}

# Tipo de piso ra — IEC 62305-2 Tabla B.2 (reducción de lesiones por toque/paso)
RA_PISO = {
    "tierra": {"nombre": "Tierra / césped / concreto desnudo", "ra": 1e-2},
    "marmol": {"nombre": "Mármol / cerámica", "ra": 1e-3},
    "asfalto": {"nombre": "Asfalto / linóleo / aislamiento > 5 kV", "ra": 1e-4},
    "grava": {"nombre": "Gravilla de alta ρ (recinto técnico)", "ra": 1e-3},
}

# Riesgo de incendio rf — IEC 62305-2 Tabla C.5
RF_INCENDIO = {
    "explosion": {"nombre": "Explosión / zona ATEX / atmósfera explosiva", "rf": 1.0},
    "alto": {"nombre": "Alto (papel, madera, textiles, plásticos)", "rf": 1e-1},
    "ordinario": {"nombre": "Ordinario (vivienda, oficinas, comercio)", "rf": 1e-2},
    "bajo": {"nombre": "Bajo (concreto, metal, poco combustible)", "rf": 1e-3},
    "ninguno": {"nombre": "Ninguno (estructura incombustible, sin contenido inflamable)", "rf": 0.0},
}

# Medidas contra incendio rp — IEC 62305-2 Tabla C.4
RP_INCENDIO = {
    "ninguna": {"nombre": "Ninguna medida específica", "rp": 1.0},
    "manual": {"nombre": "Extintores / hidrantes / brigada", "rp": 0.5},
    "automatica": {"nombre": "Detección y extinción automáticas", "rp": 0.2},
}

# Peligro especial hz — IEC 62305-2 Tabla C.6
HZ_PELIGRO = {
    "ninguno": {"nombre": "Sin peligro especial", "hz": 1.0},
    "bajo_panico": {"nombre": "Pánico bajo (vivienda, oficinas pequeñas)", "hz": 2.0},
    "panico_medio": {"nombre": "Pánico medio (teatros, iglesias, centros comerciales)", "hz": 5.0},
    "evacuacion": {"nombre": "Dificultad de evacuación (hospitales, escuelas, cárceles)", "hz": 10.0},
    "contaminacion": {"nombre": "Contaminación del entorno / riesgo biológico o químico", "hz": 20.0},
}

# Medidas adicionales PTA (lesiones) — IEC 62305-2 Tabla B.1
PTA_MEDIDAS = {
    "ninguna": {"nombre": "Ninguna medida adicional", "PTA": 1.0},
    "avisos": {"nombre": "Avisos de advertencia", "PTA": 0.1},
    "aislamiento": {"nombre": "Aislamiento eléctrico de partes expuestas (3 mm XLPE)", "PTA": 0.01},
    "restricciones": {"nombre": "Restricciones físicas / equipotencialización efectiva del suelo", "PTA": 0.01},
}

# Materiales de captación / bajantes — IEC 62305-3 Tablas 5 a 7
MATERIALES = {
    "cobre": {
        "nombre": "Cobre",
        "captacion_mm2": 50.0,
        "bajante_mm2": 50.0,
        "tierra_mm2": 50.0,
        "varilla_mm": 16.0,
        "nota": "Sección habitual 50 mm² (cinta 30×2 o 20×3, o cable 50 mm²). Mínimo normativo 16 mm² si no hay esfuerzo mecánico.",
    },
    "aluminio": {
        "nombre": "Aluminio",
        "captacion_mm2": 70.0,
        "bajante_mm2": 70.0,
        "tierra_mm2": 0.0,  # no se usa Al enterrado
        "varilla_mm": 0.0,
        "nota": "Aluminio solo en aire (no enterrado). Tierra en cobre o acero.",
    },
    "acero_galvanizado": {
        "nombre": "Acero galvanizado en caliente",
        "captacion_mm2": 50.0,
        "bajante_mm2": 50.0,
        "tierra_mm2": 80.0,
        "varilla_mm": 16.0,
        "nota": "Alma de acero Ø ≥ 8 mm en aire; electrodo de tierra ≥ 80 mm² o varilla 16 mm (RETIE 5/8\" × 2,40 m).",
    },
}

METODOS_CAPTACION = {
    "malla": {
        "nombre": "Malla en cubierta (método de la malla)",
        "nota": "Conductores en retícula del tamaño de la clase LPS, perimetral + interiores.",
    },
    "puntas": {
        "nombre": "Puntas Franklin / captores verticales (ángulo o esfera)",
        "nota": "Puntas en esquinas, aristas y puntos altos. Verificar esfera rodante.",
    },
    "mixto": {
        "nombre": "Mixto: malla + puntas en perímetro y salientes",
        "nota": "Anillo perimetral, malla de la clase y puntas en esquinas, aristas, todo el perímetro y equipos de cubierta.",
    },
    "hilos": {
        "nombre": "Hilos aéreos / catenarias",
        "nota": "Tendido por encima de la estructura (naves, tanques, depósitos) o entre torres de un estadio.",
    },
}

# Configuración de cubierta — IEC 62305-3 §5.2 / Anexo A (posición del sistema captor)
TIPOS_CUBIERTA = {
    "plana": {
        "nombre": "Terraza plana",
        "nota": "Malla en planta. H es la altura de la terraza. Conductores en el perímetro y retícula de la clase LPS.",
    },
    "un_agua": {
        "nombre": "Cubierta a un agua",
        "nota": "Un faldón. Captación en alero alto, alero bajo y bordes. La malla se mide sobre el faldón, no en planta.",
    },
    "dos_aguas": {
        "nombre": "Cubierta a dos aguas",
        "nota": "Cumbrera + dos faldones + hastiales. Si la pendiente es tendida, el ángulo desde la cumbrera no cubre el alero.",
    },
    "cuatro_aguas": {
        "nombre": "Cubierta a cuatro aguas (limatesas)",
        "nota": "Cumbrera, cuatro aleros y cuatro limatesas. La malla se tiende sobre cada faldón.",
    },
    "diente_sierra": {
        "nombre": "Diente de sierra",
        "nota": "Naves industriales: conductor en cada cumbrera y cada canalón; malla en cada diente.",
    },
    "boveda": {
        "nombre": "Bóveda / cañón",
        "nota": "Generatrices a lo largo del arco cada w (clase LPS) y aros transversales cada w.",
    },
    "estadio": {
        "nombre": "Estadio / recinto con torres de iluminación",
        "nota": (
            "Cancha a cota baja, graderías a cota intermedia y torres mucho más altas. "
            "Las torres son el sistema captor (esfera rodante IEC 62305-3 Anexo A). "
            "Si no cubren las graderías se añade malla y puntas en coronación."
        ),
    },
}

FORMAS_GRADERIA = {
    "4_lados": {"nombre": "Anillo completo (4 graderías)"},
    "2_laterales": {"nombre": "Dos laterales (a lo largo de la cancha)"},
    "2_testeros": {"nombre": "Dos testeros (detrás de las porterías)"},
    "U": {"nombre": "En U (tres lados, un testero abierto)"},
    "ninguna": {"nombre": "Solo cancha (sin graderías)"},
}

COLOCACION_TORRES = {
    "exteriores": {
        "nombre": "Exteriores al recinto (detrás de las graderías)",
        "nota": "Rectángulo fuera del recinto, típico de estadios con torres altas.",
    },
    "esquinas_recinto": {"nombre": "Esquinas del recinto (graderías)", "nota": ""},
    "centros_lados_recinto": {"nombre": "Centros de los 4 lados del recinto", "nota": ""},
    "perimetro_recinto": {"nombre": "Perímetro del recinto, N torres equiespaciadas", "nota": ""},
    "esquinas_cancha": {"nombre": "Esquinas de la cancha", "nota": ""},
    "centros_lados_cancha": {"nombre": "Centros de los 4 lados de la cancha", "nota": ""},
    "perimetro_cancha": {"nombre": "Perímetro de la cancha, N torres", "nota": ""},
    "manual": {"nombre": "Coordenadas manuales (X, Y, H)", "nota": "Una torre por línea."},
}

# Material de la cubierta — IEC 62305-3 Tabla 3 (espesor para usar la lámina como captador natural)
# t_mm: sin perforación por impacto; t_captacion_mm: si se admite perforación.
MATERIALES_CUBIERTA = {
    "concreto": {
        "nombre": "Losa de concreto / placa",
        "natural": False,
        "t_mm": None,
        "t_captacion_mm": None,
        "nota": "No es captador natural. Se instala malla o puntas sobre la placa.",
    },
    "teja": {
        "nombre": "Teja (barro, concreto, fibrocemento)",
        "natural": False,
        "t_mm": None,
        "t_captacion_mm": None,
        "nota": "Teja no metálica: captación convencional sobre el faldón, con soportes.",
    },
    "acero": {
        "nombre": "Lámina de acero / cubierta metálica",
        "natural": True,
        "t_mm": 4.0,
        "t_captacion_mm": 0.5,
        "nota": "IEC 62305-3 Tabla 3: 4 mm si no se admite perforación; 0,5 mm si se admite.",
    },
    "aluminio": {
        "nombre": "Lámina de aluminio",
        "natural": True,
        "t_mm": 7.0,
        "t_captacion_mm": 0.65,
        "nota": "IEC 62305-3 Tabla 3: 7 mm sin perforación; 0,65 mm si se admite.",
    },
    "cobre": {
        "nombre": "Lámina de cobre",
        "natural": True,
        "t_mm": 5.0,
        "t_captacion_mm": 0.5,
        "nota": "IEC 62305-3 Tabla 3: 5 mm sin perforación; 0,5 mm si se admite.",
    },
    "zinc": {
        "nombre": "Zinc / galvanizada delgada",
        "natural": True,
        "t_mm": None,
        "t_captacion_mm": 0.7,
        "nota": "Solo como captador si se admite perforación (t′ = 0,7 mm).",
    },
    "inox": {
        "nombre": "Acero inoxidable",
        "natural": True,
        "t_mm": 4.0,
        "t_captacion_mm": 0.4,
        "nota": "IEC 62305-3 Tabla 3: 4 mm sin perforación; 0,4 mm si se admite.",
    },
    "combustible": {
        "nombre": "Cubierta combustible (madera, paja, membrana)",
        "natural": False,
        "t_mm": None,
        "t_captacion_mm": None,
        "aislada": True,
        "nota": "Cubierta combustible: preferir LPS aislado y no usar la cubierta como captador.",
    },
}

# Tipos de construcción — valores por defecto IEC 62305-2 Anexos B y C
TIPOS_CONSTRUCCION = {
    "vivienda": {
        "nombre": "Vivienda unifamiliar / bifamiliar",
        "rf": "ordinario",
        "hz": "bajo_panico",
        "lf": 1e-2,
        "lo": 1e-3,
        "lo_vidas": 0.0,
        "lt": 1e-2,
        "servicio_publico": False,
        "cultural": False,
        "explosion": False,
        "lpl_minimo": None,
        "nota": "Pérdida típica de vidas lf = 10⁻². Lo (sistemas internos) no entra en R1 salvo hospitales o explosión.",
    },
    "apartamentos": {
        "nombre": "Edificio de apartamentos / condominio",
        "rf": "ordinario",
        "hz": "panico_medio",
        "lf": 2e-2,
        "lo": 1e-3,
        "lt": 1e-2,
        "servicio_publico": False,
        "cultural": False,
        "explosion": False,
        "lpl_minimo": None,
        "nota": "Pánico medio por ocupación. Verificar evacuación y bajantes por fachada.",
    },
    "oficinas": {
        "nombre": "Oficinas / comercio / mixto",
        "rf": "ordinario",
        "hz": "panico_medio",
        "lf": 2e-2,
        "lo": 1e-2,
        "lt": 1e-2,
        "servicio_publico": False,
        "cultural": False,
        "explosion": False,
        "lpl_minimo": None,
        "nota": "Sistemas internos relevantes (R2 si hay servicio al público).",
    },
    "industrial": {
        "nombre": "Nave industrial / bodega / planta",
        "rf": "alto",
        "hz": "bajo_panico",
        "lf": 2e-2,
        "lo": 1e-2,
        "lt": 1e-2,
        "servicio_publico": False,
        "cultural": False,
        "explosion": False,
        "lpl_minimo": None,
        "nota": "Incendio alto si hay combustibles. Cubiertas metálicas pueden ser captación natural si son continuas.",
    },
    "hospital": {
        "nombre": "Hospital / clínica / IPS",
        "rf": "ordinario",
        "hz": "evacuacion",
        "lf": 1e-1,
        "lo": 1e-2,
        "lo_vidas": 1e-2,
        "lt": 1e-2,
        "servicio_publico": True,
        "cultural": False,
        "explosion": False,
        "lpl_minimo": "II",
        "nota": "Evacuación difícil y servicio público. Se recomienda como mínimo LPL II y SPD coordinados. NTC 2050 Art. 517.",
    },
    "escuela": {
        "nombre": "Escuela / universidad / guardería",
        "rf": "ordinario",
        "hz": "evacuacion",
        "lf": 5e-2,
        "lo": 1e-3,
        "lt": 1e-2,
        "servicio_publico": True,
        "cultural": False,
        "explosion": False,
        "lpl_minimo": "III",
        "nota": "Dificultad de evacuación (niños). Servicio educativo.",
    },
    "iglesia": {
        "nombre": "Iglesia / templo / patrimonio cultural",
        "rf": "alto",
        "hz": "panico_medio",
        "lf": 1e-1,
        "lo": 1e-3,
        "lt": 1e-2,
        "servicio_publico": False,
        "cultural": True,
        "explosion": False,
        "lpl_minimo": "III",
        "nota": "Se evalúa R3 (patrimonio). Cubiertas y torres altas: esfera rodante obligatoria.",
    },
    "hotel": {
        "nombre": "Hotel / recinto de pública concurrencia",
        "rf": "ordinario",
        "hz": "panico_medio",
        "lf": 5e-2,
        "lo": 1e-2,
        "lt": 1e-2,
        "servicio_publico": True,
        "cultural": False,
        "explosion": False,
        "lpl_minimo": None,
        "nota": "Pánico medio y servicio al público (R1 y R2).",
    },
    "datacenter": {
        "nombre": "Centro de datos / telecomunicaciones",
        "rf": "bajo",
        "hz": "ninguno",
        "lf": 1e-2,
        "lo": 1e-1,
        "lt": 1e-2,
        "servicio_publico": True,
        "cultural": False,
        "explosion": False,
        "lpl_minimo": "II",
        "nota": "Dominan RC, RM, RW, RZ. LPS + apantallamiento espacial + SPD IEC 62305-4.",
    },
    "subestacion": {
        "nombre": "Subestación / cuarto eléctrico / planta",
        "rf": "bajo",
        "hz": "ninguno",
        "lf": 2e-2,
        "lo": 1e-2,
        "lt": 1e-2,
        "servicio_publico": True,
        "cultural": False,
        "explosion": False,
        "lpl_minimo": "II",
        "nota": "Coordinar con IEEE 80 (malla a tierra) y RETIE. El SPCR no sustituye la malla de falla.",
    },
    "explosivos": {
        "nombre": "Zona con riesgo de explosión (ATEX / combustibles)",
        "rf": "explosion",
        "hz": "contaminacion",
        "lf": 1.0,
        "lo": 1e-1,
        "lo_vidas": 1e-1,
        "lt": 1e-2,
        "servicio_publico": False,
        "cultural": False,
        "explosion": True,
        "lpl_minimo": "I",
        "nota": "IEC 62305-3 Anexo D. LPS clase I, uniones exotérmicas, sin chispas, separación y SPD.",
    },
    "torre": {
        "nombre": "Torre / chimenea / antena / mástil",
        "rf": "bajo",
        "hz": "ninguno",
        "lf": 1e-2,
        "lo": 1e-2,
        "lt": 1e-2,
        "servicio_publico": False,
        "cultural": False,
        "explosion": False,
        "lpl_minimo": "II",
        "nota": "Estructura esbelta: Cd alto, Ad ≈ πH². Captación en la cima y bajantes por la estructura.",
    },
    "tanque": {
        "nombre": "Tanque / depósito / silo",
        "rf": "alto",
        "hz": "ninguno",
        "lf": 5e-2,
        "lo": 1e-3,
        "lt": 1e-2,
        "servicio_publico": False,
        "cultural": False,
        "explosion": False,
        "lpl_minimo": "II",
        "nota": "Catenarias o malla sobre el tanque. Si hay inflamables, tratar como explosivos.",
    },
    "agricola": {
        "nombre": "Instalación agrícola / granja / invernadero",
        "rf": "alto",
        "hz": "ninguno",
        "lf": 1e-2,
        "lo": 1e-3,
        "lt": 1e-2,
        "servicio_publico": False,
        "cultural": False,
        "explosion": False,
        "lpl_minimo": None,
        "nota": "Incendio alto (heno, madera, polvo). Aislada en campo: Cd = 1 o 2.",
    },
    "parqueadero": {
        "nombre": "Parqueadero cubierto / cubierta abierta",
        "rf": "bajo",
        "hz": "bajo_panico",
        "lf": 1e-2,
        "lo": 1e-3,
        "lt": 1e-2,
        "servicio_publico": False,
        "cultural": False,
        "explosion": False,
        "lpl_minimo": None,
        "nota": "Personas en zona abierta: ra de piso y toque/paso en RA.",
    },
    "estadio": {
        "nombre": "Estadio / recinto deportivo (graderías + torres)",
        "rf": "ordinario",
        "hz": "panico_medio",
        "lf": 5e-2,
        "lo": 1e-2,
        "lt": 1e-2,
        "servicio_publico": True,
        "cultural": False,
        "explosion": False,
        "lpl_minimo": "III",
        "nota": (
            "Pública concurrencia: se evalúa R1 y R2. Las torres de iluminación, mucho más altas "
            "que la cancha y las graderías, dominan Ad y son el sistema captor (esfera rodante). "
            "La cancha es zona abierta: la norma protege las estructuras (graderías, torres, cubiertas)."
        ),
    },
}

# Densidad de descargas a tierra Ng (1/km²·año) — valores orientativos Colombia
# (mapas keraúnicos / IDEAM / práctica de diseño). El usuario puede sobreescribir.
CIUDADES_NG = {
    "personalizado": {"nombre": "Valor personalizado de Ng", "Ng": None, "Td": None},
    "bogota": {"nombre": "Bogotá D.C. / altiplano cundiboyacense", "Ng": 4.0, "Td": 40},
    "medellin": {"nombre": "Medellín / Valle de Aburrá", "Ng": 12.0, "Td": 100},
    "cali": {"nombre": "Cali / Valle del Cauca", "Ng": 15.0, "Td": 120},
    "barranquilla": {"nombre": "Barranquilla / Caribe", "Ng": 18.0, "Td": 140},
    "cartagena": {"nombre": "Cartagena", "Ng": 16.0, "Td": 130},
    "bucaramanga": {"nombre": "Bucaramanga / Santander", "Ng": 20.0, "Td": 150},
    "cucuta": {"nombre": "Cúcuta", "Ng": 22.0, "Td": 160},
    "pereira": {"nombre": "Pereira / Eje cafetero", "Ng": 14.0, "Td": 110},
    "manizales": {"nombre": "Manizales", "Ng": 10.0, "Td": 90},
    "ibague": {"nombre": "Ibagué / Tolima", "Ng": 18.0, "Td": 140},
    "villavicencio": {"nombre": "Villavicencio / Llanos", "Ng": 25.0, "Td": 180},
    "neiva": {"nombre": "Neiva / Huila", "Ng": 16.0, "Td": 130},
    "pasto": {"nombre": "Pasto / Nariño", "Ng": 6.0, "Td": 50},
    "tunja": {"nombre": "Tunja / Boyacá", "Ng": 5.0, "Td": 45},
    "monteria": {"nombre": "Montería / Córdoba", "Ng": 20.0, "Td": 150},
    "santa_marta": {"nombre": "Santa Marta", "Ng": 14.0, "Td": 110},
    "magdalena_medio": {"nombre": "Magdalena medio (alta actividad)", "Ng": 30.0, "Td": 200},
}

TIERRA_TIPO = {
    "B": {
        "nombre": "Tipo B — anillo perimetral (preferido IEC 62305-3)",
        "nota": "Conductor en anillo enterrado ≥ 0,5 m, a ≥ 1 m de la cimentación, cerrado. RETIE: Rg de referencia 10 Ω para SPCR.",
    },
    "A": {
        "nombre": "Tipo A — varillas / conductores horizontales radiales",
        "nota": "Al menos dos electrodos. Longitud mínima ℓ1 según Fig. 3 IEC 62305-3 (función de ρ y clase).",
    },
    "mixto": {
        "nombre": "Mixto — anillo tipo B + varillas en bajantes",
        "nota": "Práctica colombiana: anillo + varillas 5/8\" × 2,40 m en cada bajante, cajas de inspección.",
    },
}
