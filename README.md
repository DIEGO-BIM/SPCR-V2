# Appi eléctrico — riesgo y apantallamiento IEC 62305

Aplicación **local** para el análisis de riesgo por rayo (**IEC 62305-2 / NTC 4552-2**) y el diseño del sistema de protección contra rayos / apantallamiento (**IEC 62305-3 / NTC 4552-3**), con memoria de cálculo en Word.

## Cómo arrancar

1. Desde el **escritorio**: doble clic en el icono **Appi electrico**.
2. O en esta carpeta: `AppiElectrico.exe` o `lanzar.bat`.
3. Se abre **http://127.0.0.1:5001**

Si el acceso directo no aparece, ejecute `crear_acceso_escritorio.bat`.

## Guardar y abrir

Pulse **Guardar proyecto**. Se descarga `{nombre-del-proyecto}.spcr` (cálculo + memoria Word) y una copia queda en `reports\`. **Abrir proyecto** restaura los datos y el resultado.

## Datos que debe introducir

- Proyecto, cliente, dirección y ciudad
- Tipo de construcción (vivienda, hospital, industrial, explosivos, torre, etc.)
- Dimensiones L, W, H (en tejado inclinada, H es la cota de **alero**)
- **Modo estadio / recinto**: cancha (plantilla FIFA 105 × 68 m), graderías (4 lados, laterales, testeros o U) con altura de frente y de coronación, y **N torres de iluminación** mucho más altas que la cancha, colocadas en el recinto, en la cancha o **exteriores**
- **Configuración de cubierta** (modo edificio): terraza plana, un agua, dos aguas, cuatro aguas (limatesas), diente de sierra o bóveda. Pendiente en °, % o cota de cumbrera; voladizo; faldones asimétricos; flecha de bóveda; número de dientes
- Material de cubierta y, si es lámina metálica, espesor (IEC 62305-3 Tabla 3) para usarla como captador natural
- Salientes sobre la cubierta (chimeneas, equipos)
- Densidad de rayos Ng o ciudad (tabla Colombia)
- Emplazamiento y ambiente
- Piso, incendio, pánico, ocupación
- Longitud y tipo de acometidas de energía y telecom
- Método de captación, material, ρ del terreno, altura de puntas

## Qué calcula

1. Áreas Ad, Am y número de eventos Nd, Nm, Nl, Ni
2. Componentes RA…RZ y riesgos R1–R4 frente a RT
3. Nivel de protección LPL I–IV (o «sin LPS»)
4. Esfera rodante, malla, ángulo, bajantes, anillo tipo B, varillas, distancia de separación s
5. En cubiertas no planas: malla **sobre el faldón**, conductores de cumbrera / alero / hastial / limatesa, chequeo de si el ángulo cubre el alero, cuantificación desarrollada
5b. En estadio: esfera rodante de las torres sobre cancha y graderías (% de cobertura), malla complementaria en coronación si las torres no cubren las gradas, bajantes por el fuste de cada torre y en fachada de graderías
6. Cuantificación de materiales
7. Memoria Word y archivo `.spcr` reabrable con el nombre del proyecto
8. Plano **DXF** (AutoCAD): planta de captación, bajantes, puntas, alzado del tejado y rótulo. Unidades en metros; capas `SPCR-*`
9. Modelo **AutoCAD 3D** (DXF): incidencia de las esferas rodantes sobre el edificio, superficie protegida en verde al **20 % de opacidad**, superficie expuesta en rojo y esferas recortadas (sin excedente ni volumen interior). Capa `SPCR-PROT`. En AutoCAD: `ORBITA` / `3DORBITA`
10. Modelo **IFC2x3** (Revit / visores BIM): volumen, cubierta, puntas, bajantes, cajas, anillo, varillas y **esferas rodantes** (mismas porciones que el AutoCAD 3D, hasta el piso)

**Plano AutoCAD:** pulse **Plano AutoCAD (DXF)** tras completar el proyecto. Se descarga `Plano_SPCR_{nombre}.dxf` (copia en `reports\`). Ábralo en AutoCAD e insértelo / superpóngalo al plano de cubierta (origen en una esquina, metros).

**AutoCAD 3D (esferas):** pulse **AutoCAD 3D (esferas)** y ábralo en **AutoCAD 2024** (no hace falta una versión anterior). Es el mismo DXF R12 que el plano 2D. Origen (0,0,0) = vértice del edificio. Si se ve en alambre: comando `SHADE` o estilo Conceptual. Capa `SPCR-PROT` verde = protegida (Transparencia 80 en capas = opacidad 20 %). Capa `SPCR-EXPUESTO` rojo = expuesta.

**Modelo BIM (IFC):** pulse **Modelo BIM (IFC)** para un archivo IFC2x3 en metros (origen = esquina de planta). Incluye volumen del edificio, faldones, puntas, bajantes, cajas, anillo, varillas y las **esferas rodantes recortadas** (capa `SPCR-ESFERA`, hasta el piso) con el área de contacto en el suelo (`SPCR-PISO`). Ábralo en Revit (*Insertar → IFC*), Navisworks, BIM Vision o BlenderBIM.

Esta herramienta no sustituye la firma de un ingeniero electricista con matrícula profesional ni la inspección RETIE.
