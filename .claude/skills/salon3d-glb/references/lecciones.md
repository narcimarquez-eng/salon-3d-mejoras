# Lecciones de los modelos ya hechos

Fallos reales que aparecieron al revisar capturas, y cómo se arreglaron. Antes de dar un modelo
por bueno, comprueba que no repite ninguno.

## Contenido
1. Problemas de aspecto (colores, transparencia, texturas)
2. Problemas de geometría (giros, escala, juntas)
3. Problemas del motor Python
4. Problemas al capturar y exportar
5. GLB importados, optimización y monstruos
6. Modelos de referencia en el repo

## 1. Aspecto

- **Colores lavados** (vaso de café, 2026-11): un café con leche salía como leche. El motor trata
  el color como lineal y la luz del visor aclara más; se arregló bajando los valores a lineal
  (`(0.22, 0.095, 0.032)` para el cuerpo del café, `(0.035, 0.013, 0.005)` para café solo).
- **Hierro rosado** (muelle del tinto): `(0.10, 0.035, 0.022)` con metálico 0.35 se veía salmón.
  Un hierro oscuro de óxido es `(0.042, 0.013, 0.008)` con metálico 0.2.
- **Cristal blanco y opaco**: dos causas. (1) `Transmission Weight` no se ve bien en el visor;
  usa `Alpha`. (2) Un fallo de la app borraba la transparencia de todos los objetos de los
  scripts cuando no había textura global; ya está arreglado (cada malla guarda `baseAlpha` y
  `baseTransmission`). Si vuelve a pasar, comprueba el material con
  `celshadeViewer.materialOf('Prefijo')` (`?visor-api=1`).
- **Agua de piscina**: la textura `ocean_deep` dibuja celdas de cáusticas; para una ría, color
  liso verde turbio `(0.03, 0.045, 0.035)` con rugosidad baja.
- **Madera que parece arena**: la veta de `wood_oak` se estira en tablas de 20 m. En tableros
  largos, color liso.
- **Texturas por nombre**: antes la app ponía texturas según el nombre del material; ya no. Si
  quieres una textura, pon `mat.texture = "..."` de forma explícita.
- **Pelaje que parece plástico** (monstruos de Enemigo-rpg): el color venía del brillo "sheen"
  sobre una base casi negra; al poner la textura de pelaje se aclara la base con su mismo tono.

## 2. Geometría

- **Tejado en valle** (ermita): el faldón derecho tenía `ry = -θ`. Correcto: derecho `+θ`,
  izquierdo `-θ` (función `tejado_dos_aguas` de la plantilla).
- **Diagonales mal giradas**: usa siempre la función `viga(a, b)`; calcula inclinación y rumbo
  con el convenio de signos correcto.
- **Juntas en curvas** (muelle): las piezas entre dos puntos de una curva dejan cuñas en el lado
  exterior; alarga cada pieza 0,5–1 m.
- **Modelo diminuto en la vista general**: el suelo o el agua eran mucho más grandes que el
  modelo. Ajústalos al tamaño del modelo.
- **Partes finas que desaparecen al reducir triángulos**: ver sección 5.

## 3. Motor Python

- `for (x, y, z) in [...]` falla: recorre una lista e indexa.
- Una expresión condicional en una línea hizo fallar la ermita v1: usa `if` normal.
- Variable sin definir (`m_correa` en el orco): el error dice la línea; revisa nombres.
- El mensaje de error aparece en la consola del estudio como "Fallo en Línea N" y el script de
  captura lo imprime.

## 4. Capturar y exportar

- El servidor de Vite se apaga con el comando que lo lanzó: arráncalo en segundo plano.
- Un servidor de archivos estáticos (`python3 -m http.server`) debe escuchar solo en
  `--bind 127.0.0.1`; si no, el sistema de permisos lo bloquea.
- La primera carga de un módulo nuevo puede recargar la página (Vite optimiza dependencias):
  si Playwright dice "Execution context was destroyed", espera unos segundos y repite.
- El estudio Python tapa la vista: el script de captura lo cierra con Escape.
- El botón de modo (EEVEE) vuelve al de la sesión al cerrar el estudio; no hace falta tocarlo.
- Todos los GLB exportados llevan como nodo raíz "Golem_Enemigo_LowPoly" (herencia del modelo de
  demostración). No cambia nada visual; pendiente de arreglar si el usuario lo pide.

## 5. GLB importados, optimización y monstruos

- El botón "GLB Ligero" de la app reconstruye el modelo y **pierde esqueletos y animaciones**.
  Para monstruos o personajes animados usa el panel "Optimizar GLB por zonas", que solo reescribe
  lo que cambia del archivo original.
- Reducción de triángulos: el optimizador usa meshoptimizer con un mismo error máximo para todo
  el modelo (búsqueda binaria). Con un porcentaje igual por pieza, los cuernos del dragón se
  aplanaban hasta desaparecer.
- Para monstruos de Enemigo-rpg, mejor usar su calidad propia (Low ~15 k triángulos) que reducir
  la High al 25 %: Low quita los mechones de pelo sueltos y la textura de pelaje hace el resto.
- El validador oficial (`npx gltf-transform validate`) marca `EXT_materials_bump` como extensión
  no soportada y los colores de vértice > 1 de Enemigo-rpg: vienen del original, no son errores
  nuevos.
- Los 282 monstruos se generan sin errores: Low 46 s y 333 MB en total; Medium 70 s y 558 MB.

## 6. Humanos desde fotos (puerto del motor de Vortex3D)

- **`userData` se cuela entera en el .glb.** GLTFExporter serializa `userData` de cada objeto
  como `extras`. El visor cuelga ahí las posiciones originales y la pila de deshacer, así que
  el primer personaje exportado pesó **103 MB** (86 MB solo de JSON) en vez de 3,4. El
  exportador del panel vacía `userData` en la copia que exporta, nunca en la escena.
- **`prepareGeometryNormals` separa la geometría por caras** (`toNonIndexed`), lo que
  multiplica por seis los vértices. Los personajes de foto (y cualquier malla con esqueleto)
  se lo saltan: sus normales ya vienen medidas de la imagen.
- **Las texturas de procedimiento pisaban el material de la foto.** El efecto que aplica los
  presets de textura escribe `map`, `normalMap`, `roughnessMap` y `bumpScale` sobre
  `userData.originalMaterial`, y con el preset "ninguna" los dejaba a null: el .glb salía sin
  mapa de normales. Se arregló con la marca `userData.photoHuman`.
- **`SkeletonUtils.clone` comparte la geometría con la escena**: si el exportador le borra un
  atributo, se lo borra al modelo que se está viendo. Hay que clonar la geometría antes.
- **El contorno de tinta** (malla invertida) no se crea en mallas con esqueleto (se quedaría
  quieto al animar) y se quita del .glb.
- Qué **no** se portó del motor original: el solucionador de Poisson, las formas preset y la
  tira lateral de unión. El relieve que recibe el molde es el mapa de brillo normalizado;
  `addPhotoDetail` ya le aplica un paso alto, así que la parte de baja frecuencia que ponía
  Poisson se descartaba igual. Efecto medible: con el mismo personaje de prueba, el recorte
  del puerto conserva las espinillas que la app original se comía (allí el relieve suavizado
  bajaba del umbral de "zona plana"); el resto de la salida coincide pieza a pieza
  (cuerpo + 2 botas, 19 huesos, las mismas 4 animaciones).
- **Vista de perfil (añadida aquí, no está en Vortex3D):** el molde repartía la profundidad con
  proporciones fijas (hombros 0,8 · pecho 0,74 · cintura 0,64 · cadera 0,7 del ancho) y los
  personajes anchos salían planos. Ahora, si hay dibujo de perfil, se mide su anchura fila a
  fila y se escala la profundidad del cuerpo a esa altura; la forma de la sección no cambia.
  Las dos vistas se alinean por la altura de la figura, así que da igual a qué tamaño esté
  dibujado cada panel. Dos trampas: de perfil la melena y los cuernos tapan el cuerpo y lo
  hacen medir el doble (la cabeza salía como una pelota), por eso se descuentan las clases
  "pelo" y "pinchos" del mapa de capas del perfil; y el factor se limita a [0,5 · 2,2] por fila
  para que una fila rara no deforme el cuerpo.
- Los valores de metal y normales de Vortex3D (1,0 y 1,5) salen de plástico brillante con las
  luces de salon-3d, que no tiene mapa de entorno. Por defecto van a 0,45 y 0,6, y los
  deslizadores llegan al valor original.

## 7. Modelos de referencia en el repo

Mira el script más parecido antes de empezar uno nuevo:

| Carpeta | Qué enseña |
|---|---|
| `cafe/` | Objeto pequeño a escala 1 = 10 cm, cristal con Alpha, líquido por capas, colores lineales |
| `muelle_tinto/` | Estructura larga con trazado curvo `punto(s)`, celosías con diagonales, muchas piezas repetidas, datos del BOJA |
| `ermita_montemayor/` | Edificio a partir de fotos del usuario, tejado a dos aguas, torre octogonal |
| `plaza_espana/` | Conjunto grande semicircular, arcos con cajas escalonadas, solo giros en Z |
| `iglesia_granada/` | Texturas sacadas de las fotos del usuario, UV propias, torre por cuerpos, cúpula |
| `ayuntamiento/` | Fachada con texturas CC0 (`mat.color_map`) y optimización del GLB |
| `puestos/` | Props ligeros de estilo Lineage 2 (pocos lados, materiales compartidos) |
| `orco/` | Personaje con manos, pies y armadura hecho con primitivas |


## Naranjo (naranjo/)

- Árbol con follaje de imagen: atlas propio de 1024 px recortado de las hojas de sprites del usuario
  (fondo magenta quitado con `naranjo/atlas/recortar.py` y empaquetado con `empaquetar.py`), 188
  tarjetas recortadas por alfa + núcleo verde oscuro + tronco de tubos con la corteza en una franja
  del mismo atlas. 1.422 triángulos, 3 materiales, 1 imagen, ~0,45 MB.
- La cámara del visor se coloca a distancia fija (3,8 u) al pulsar Frente/Perfil: un modelo en metros
  reales de 4 m queda con la cámara dentro. `VISTA_ZOOM=5` en el script de captura aleja después.
- Rayas borrosas en el borde de la copa = tarjetas vistas de canto (se confirmó pintando el GLB con
  filtrado anisótropo). Arreglo: sesgar las normales ±35–55° sobre la vertical y limitar las casi
  horizontales. La app ahora carga las imágenes externas con `anisotropy = 8`.
- Al principio la imagen salía dos veces en el GLB (2,2 MB): cada material la cargaba por su cuenta.
  Ahora se comparte por URL.
- El exportador guarda PNG de 32 bits: `scripts/aligerar_glb.py` la pasa a paleta de 256 colores
  conservando el alfa (1.030 KB -> 320 KB).
- v4 (lo que pidió el usuario y funciona mucho mejor): montar el árbol POR NIVELES con piezas de sus
  láminas: tronco en Y con raíz (3 planos cruzados), ramas madre y ramillas (2 planos cruzados a lo
  largo de cada rama), matojos grandes en las puntas de las ramas, capa interior, matojos medianos y
  ramitas pequeñas por fuera con el tallo hacia dentro. Ya no hace falta tubo 3D ni franja de
  corteza: un solo material con recorte. 852 triángulos, ~0,4 MB. Si hay láminas con troncos y
  ramas, úsalas para la estructura antes que inventar la base con primitivas.
## Platero (estatua de bronce de Moguer, `platero/`)

- **Animales y formas orgánicas**: mejor tubos de sección elíptica con `from_pydata` que sigan el
  contorno de la foto de perfil (función `tubo` del script, con curva Catmull-Rom) que cajas y
  esferas. Cada extremo del tubo lleva tapa: mete los extremos dentro del cuerpo o asoman discos.
- **Textura sacada de las fotos del usuario**: recorte, quitar el degradado de luz (dividir por un
  desenfoque grande), hacerla repetible en dos pasadas (horizontal y luego vertical; las dos a la
  vez dejan una cruz) y sacar normal y rugosidad de la luminosidad (`platero/hacer_textura_bronce.py`).
  Se añade a `src/utils/textureLibrary.ts` y a `public/textures/`.
- Con `mat.color_map` la app pone el color base en blanco: **el tinte va en la imagen**, no en
  `Base Color`.
- La app exporta caras planas: para piezas orgánicas, `SUAVE=1` en `optimizar_juego.mjs`.
- El visor de la app sale en negro en las capturas sin GPU con este modelo: revisa el GLB en un
  visor three.js aparte.
- **Platero por el panel cuadrúpedo**: el molde confundía el pecho de un burro visto de frente
  con alas (cuello estrecho = "núcleo") y salía una losa en lo alto. Ahora `hasWings` exige que
  lo que sobresale pase del doble del ancho de los cascos. Para depurar el molde, un
  `console.log` en `buildProfileDriven3DMoldGeometry` leído desde Playwright (`page.on('console')`)
  enseña `hasWings`, `fCoreTop`, `sBodyTop`, etc. Para quitar el fondo de fotos reales, rembg
  (`isnet-general-use`) funciona muy bien (`platero/hoja_cuadrupedo/quitar_fondo.py`).
## 8. Texturas sacadas de las fotos del usuario (Iglesia de la Granada, 2026-11)

- **Recortes enderezados**: `iglesia_granada/hacer_texturas.py` endereza cada trozo de foto con
  una homografía (4 esquinas -> rectángulo, `Image.PERSPECTIVE`) y lo guarda en
  `public/assets/<tema>/`. Para que el script los use por nombre (`mat.color_map = "ig_..."`) se
  añaden al catálogo `BUILTIN_COLOR_MAP_TEXTURES` de `src/utils/textureLibrary.ts`.
- **Pegar la foto entera en una cara**: malla propia con `from_pydata` y UV por esquina
  (`mesh.uv_layers.new()` y `capa.data[k].uv`); la app respeta esas UV y no proyecta en caja.
  Esquinas en orden antihorario visto desde fuera; la UV (0,0) es abajo a la izquierda de la
  foto. Una silueta (hastial) se hace con tiras verticales entre el suelo y un perfil de puntos.
- **Fotos nocturnas**: equilibrar hacia luz de día y pintar el cielo de los bordes del color del
  muro, o la silueta sale con un ribete azul.
- **`cal_blanca` en muros de 50 m** sale como mármol con manchas grises: mejor color liso.
- **Modelos grandes (> 35 m)**: la app los reduce a 3 unidades y la cámara normal no los
  encuadra bien. `capturar_y_exportar.cjs` usa ahora `?visor-api=1` (`window.celshadeViewer`,
  añadido de nuevo en `App.tsx`) para encuadrar y para las `VISTAS` en metros. El GLB exportado
  también sale a esa escala (~3 unidades de ancho).
- **GLB pesado**: el exportador guarda las fotos en PNG y un material por pieza (7,4 MB, 206
  materiales). `iglesia_granada/aligerar_glb.py` las pasa a JPG y une materiales idénticos
  (1,4 MB, 23 materiales) sin tocar la geometría.
- **Enderezar en metros, no en píxeles** (segunda vuelta de la iglesia): en `TEXTURAS_METRICAS`
  de `hacer_texturas.py` se dan 4 puntos de la foto con su posición real en la pared (X, Z en
  metros) y se recorta el rectángulo de pared que se quiera a N px/m. Con una foto casi frontal,
  las cornisas y ventanas salen a nivel y la puerta cayó en X = 0 sin forzarla (comprobación de
  que las medidas son buenas). La silueta del hastial se mide sobre esa foto enderezada.
- **La foto deja ver más alto de lo que parece**: en la cara de la torre el borde superior de
  la foto estaba a ~29,5 m, no a 17; se comprobó con dos detalles (ventana y balcón) que salen
  en otra foto. Si se pone mal, las ventanas no coinciden entre caras.
- **Vista cenital de Google Earth** (con su barra de escala) para la planta: aquí dio la cruz
  latina, el crucero, la cabecera y la sacristía. Sus texturas son borrosas: solo para medidas.
- **Toda textura nueva se registra en el catálogo** (`IGLESIA_GRANADA_TEXTURAS`): si no, la
  pieza sale blanca sin aviso.
- **Cuerpos de torre: dibujar, no fotografiar** (tercera vuelta de la iglesia): las fotos de la
  torre estaban tomadas desde abajo y en ángulo; enderezadas y repetidas en las 4 caras, las
  cornisas y filetes no casaban en las esquinas y las pilastras salían cortadas. Se dibujan a
  regla en `iglesia_granada/dibujar_torre.py` (metros a 100 px/m, simétricas, colores de las
  fotos) y en la caña solo se pegan los detalles de foto (balcones, reloj, azulejo) igualados
  al color del muro y a alturas comunes entre caras.
- **Muros largos: también a regla** (cuarta vuelta): la foto del muro de la plaza, tomada en
  diagonal, dejaba el friso y las impostas inclinados y las pilastras torcidas a lo largo de
  50 m. `iglesia_granada/dibujar_muros.py` dibuja muros laterales, cuerpo alto (en paños de 6 m
  que se repiten sin costura) y teja árabe sin costuras; de la foto solo se pega la portada,
  y como es simétrica, su mitad tapada por una farola se rehace en espejo.
- **Enderezar con rectas, no con esquinas sueltas** (portada norte): cuatro esquinas tomadas a
  ojo dejaron las columnas inclinadas. Lo que funcionó: seguir fila a fila un canto vertical
  largo a cada lado (pilastras del muro) buscando el píxel más oscuro, ajustar una recta a
  cada uno (aquí con pendientes distintas: -0,108 y -0,055, la foto tenía perspectiva y
  cizalla) y cortarlas con dos horizontales (suelo y cornisa). Las 4 intersecciones son los
  puntos de la homografía.
## 8. Vegetación con tarjetas y fotos del usuario (pino pilonero, 2026-11)

- **Recorte por alpha (hojas, hierba, acículas)**: `mat.blend_method = 'CLIP'` y
  `mat.alpha_threshold = 0.5` con una imagen PNG con transparencia enlazada por
  `ShaderNodeTexImage`. Antes el motor guardaba `blend_method` sin usarlo; ahora pone
  `alphaTest`, doble cara, quita el contorno de tinta (dibujaba el rectángulo entero) y el GLB
  sale con `alphaMode MASK` + `doubleSided`. Ejemplo: `pino/pino_pilonero.py`.
- **Imágenes propias**: guárdalas en `public/<tema>/` y cárgalas con ruta relativa
  (`bpy.data.images.load("pino/corteza.jpg")`), que funciona en local y en GitHub Pages.
- **Fotos del usuario a resolución real**: las subidas llegan a 4096 px aunque se vean
  reducidas; mide el tamaño con PIL antes de recortar por coordenadas.
- **Cielo azul a alpha**: `azul = B - (R+G)/2`; cielo ≈ +80, acículas ≈ -100. Alpha =
  `clip((15 - azul)/25)` y bajar el azul de los bordes (`B = min(B, 0.85·G)`) para que no
  quede halo. Rellena el color bajo alpha 0 con el verde medio (evita bordes azules al filtrar).
- **Tubos curvos con UV propias** (tronco y ramas): `from_pydata` con anillos de `lados + 1`
  vértices (costura duplicada), marco por transporte paralelo, y
  `mesh.uv_layers.new().data.foreach_set("uv", lista_plana)` en el orden de las caras
  (4 UV por cuadrilátero). Todas las ramas en una malla = un draw call.
- **Modelos de 0,08–35 m no se reescalan** y los botones Frente/Perfil tienen la cámara fija
  para ~3 m: el script de captura usa ahora `window.celshadeViewer.frameModel(margen, dir)`
  (`?visor-api=1`, de nuevo en `App.tsx`) para encuadrar cualquier tamaño, y acepta
  `CAMARAS='[{"nombre":..,"pos":[..],"target":[..]}]'` en coordenadas de la escena (Y arriba).
- El material de imagen sale con metálico 0,2 si no se pone `Metallic` = 0.
- **Copa que parece "un montón de papeles"**: normales propias hacia fuera del elipsoide de la
  copa con `mesh.normals_split_custom_set(lista_por_esquina)` (nuevo en el motor: protege las
  normales de los recálculos de la app y llegan al GLB). Con doble cara la cara trasera se
  ilumina al revés, así que cada tarjeta lleva sus dos caras modeladas con la misma normal y el
  material `use_backface_culling = True` (con recorte alpha eso deja una sola cara visible).
- **Sombra horneada por vértice**: `col = mesh.color_attributes.new(name=..., type='FLOAT_COLOR',
  domain='CORNER')` y `col.data.foreach_set("color", [r, g, b, a, ...])` (nuevo en el motor;
  sale como COLOR_0 en el GLB). Interior y panza ~0,35-0,5, fuera 0,9.
- **Atlas con el fondo de cuadros pintado** (JPG de "transparencia" falsa): alpha por luminancia
  y saturación (el gris del fondo es claro y sin color), fuera las líneas moradas de la rejilla,
  componentes conexas para quitar números, y "desmezclar" el gris de los bordes. El atlas venía
  verde muy oscuro: aclararlo ×1,3 y apagar los reflejos; si no, la copa sale pálida a distancia.
- **Borde claro alrededor de cada tarjeta a distancia**: el color de relleno bajo alpha 0 se
  cuela en los mipmaps. Rellénalo con el verde de la pieza oscurecido (×0,55).
- **El GLB guarda todas las imágenes en PNG RGBA** (8,7 MB el pino). `pino/optimizar_glb.py`
  las recomprime: opacas a JPEG y las de recorte a PNG con paleta y alpha 0/1 (3,3 MB).
- Penachos todos hacia arriba = cojín de púas: abrirlos en abanico con más componente lateral
  y algo de azar en la inclinación.
- **Palmera** (`palmera/palmera_datilera.py`, 2026-11): cada hoja es una tira a lo largo de un
  nervio que cae con la gravedad (`s·d0 - caida·s²`), doblada en V (dos mitades con un pliegue
  de 18–30°) y con la celda del atlas con el tallo abajo y el nervio centrado (centro de masas
  del recorte). Las hojas se colocan en espiral de 137,5°; jóvenes arriba, viejas abajo.
  Atlas sobre fondo gris liso: alpha = max(saturación, luminancia sobre el fondo), quedarse con
  la componente mayor (tras dilatar 3 px para unir foliolos sueltos). 3.768 triángulos, 1,9 MB.
- `capturar_y_exportar.cjs` acepta `MARGEN=1.15` para el encuadre automático (modelos altos y
  estrechos salían cortados por arriba con 1,05).
- **Pinsapo** (`pinsapo/pinsapo.py`, 2026-11): abeto en pisos (verticilos) de 4–6 ramas girados
  entre sí; el largo de rama sigue un cono algo abombado. Ramitas a lo largo de cada rama: dos
  casi planas hacia los lados y una que sube de canto (si todas son planas, de lado se ve solo la
  madera). Ramas oscurecidas con color por vértice en la madera (0,42) y tronco en sombra por
  encima del primer piso. Rejilla del atlas gris oscura como las acículas: se repinta con los
  píxeles vecinos en sus posiciones conocidas antes de recortar. 19.216 triángulos, 3,7 MB.
- **El GLB no unía piezas por material** (pinsapo de Navidad: 264 piezas, una por bola y luz).
  Los botones "Completo" (barra superior y panel Python) llaman a `handleExportGLB` →
  `exportHumanToGLBBytes`, que no unía nada; `mergeMeshesByMaterial` no lo llamaba nadie.
  Ahora `handleExportGLB` une por material una copia de la escena cuando no hay esqueleto
  (17 piezas). Las mallas unidas se llaman `<material>_<n>piezas`.
- Bolas de metal puro (`Metallic` 1) salen negras en el visor y en motores sin mapa de entorno:
  metálico 0,45–0,75 con barniz.
- **Texto en un cartel**: el motor no tiene `text_add`; se dibuja la imagen con PIL
  (`pinsapo/generar_cartel.py`) y se pone en un quad con UV delante de la tabla. Ojo con los
  postes: van detrás de la tabla o tapan las letras.
- **Liquidámbar** (`liquidambar/liquidambar.py`, 2026-11): ramilletes de pie (3–4 tarjetas
  cruzadas) en la punta de cada rama y secundaria; desde arriba quedaban huecos porque las
  tarjetas de pie se ven de canto: una tarjeta tumbada por ramillete y un remate inclinado
  alrededor de la cima. Color por altura (rojos arriba, naranjas y amarillos abajo).
  Bordes blanquecinos de las hojas (mezcla con el fondo claro): sustituir 2 px del borde por el
  color medio de alrededor. 9.232 triángulos, 1,9 MB.
- Al insertar código buscando un texto, comprueba que no aparece antes en la cabecera: un bloque
  acabó en los comentarios del principio y el script falló en la línea 16.
- **Motas blancas/rosas dentro del follaje** (liquidámbar): en los huecos pequeños entre hojas el
  fondo claro se mezclaba con el rojo y quedaba un rosa claro con mucha saturación, que contaba
  como hoja. Con el atlas sobre **magenta** (sin rejilla): alpha = (130 − (min(R,B) − G)) / 80, y
  fuera el rosa claro (B − G > 18 y luminancia > 115; ninguna hoja ni corteza lo cumple). No
  "restes" el fondo en los bordes (con el JPEG da tonos claros): los píxeles no macizos toman el
  color de la hoja maciza vecina, y lo transparente el color medio de alrededor, antes de reducir.
  Dos versiones del atlas (verde y magenta) no sirven para "triangulation matting" si no coinciden
  píxel a píxel (estas, generadas aparte, difieren ~30 niveles en la corteza).
- **Flores en el trigo**: atlas "flores" generado con `PraderaAtlasLib.crearAtlasCanvas` de Creador-de-mundos (Playwright → `escena_liquidambar/flores.png`). Las cabezas del atlas son pequeñas y de lejos desaparecen: motas del color de la flor dominante en el suelo del campo (mismo ruido en JS y GLSL) para que se lea florido.
- **Escena HTML con vuelo de dron** (`escena_liquidambar/`, 2026-11): plantilla three.js + GLB y
  texturas en base64 (`construir.py`) para que se abra con doble clic. Cielo, nubes FBM, sombras de
  nubes en el suelo y el filtro "Zelda" copiados de Creador-de-mundos-Rpg (`visor-mundo.html`,
  `js/terreno.js`, `js/pradera-atlas.js`), inyectados con `onBeforeCompile`. Tarjetas de doble cara
  en three.js: anular el volteo de la normal en la cara trasera (`normal = normalize(vNormal)`) o la
  mitad de las matas salen negras. Para atravesar la copa, buscar la recta por dentro (a menos de
  2,5 m del tronco) más alejada de la madera; una búsqueda libre acaba rodeando el árbol.
  Para probar sin red: Playwright con `page.route` sirviendo three desde `node_modules`.
- **Eucalipto** (`eucalipto/eucalipto.py`, 2026-11): tiras de corteza del atlas (celdas 10-11) como tarjetas colgando pegadas al tronco, con la normal hacia fuera del tronco (parámetro `nfija` de `tarjeta`), en el paso de corteza rugosa a lisa: tapan el borde del manguito. dos cortezas = dos mallas; tras crear la
  primera se vacían las listas globales (`M_VERTS = []`...) y `tubo` sigue llenando las nuevas (el
  motor lo admite). La base rugosa es un "manguito" algo más ancho que el fuste (si no, el fuste
  asoma entre la corteza). Corteza en tiras verticales: el fundido normal deja un corte horizontal
  al repetir; mezclarla con ella misma desplazada media altura (peso sin² que es 0 en el borde).
  Las vistas propias (`CAMARAS`) van en metros cuando el modelo mide 0,08–35 m (no se reescala).
- **Eucalipto gigante a escala de una foto** (2026-11): la persona al pie da la escala (≈1,7 m →
  árbol de 40 m, tronco de 3 m). Con más de 35 m la app reescala el modelo y las vistas en metros
  (`CAMARAS`) dejan de valer: usa `RELATIVAS` (fracciones de la caja del modelo) en el script de
  captura. Copa frondosa sin que parezca un bloque: mechones repartidos por la capa exterior de la
  cúpula (espiral de Fibonacci) y huecos donde una suma de senos es baja; tarjetas de ramas de
  pie más pequeñas (si no, hojas de 60 cm y parece una encina). En Python del motor no uses
  `largo` como variable: tapa la función `largo()` de los ayudantes.
- `pino/optimizar_glb.py` también une vértices repetidos con índices (el exportador deja cada
  triángulo con sus 3 vértices): eucalipto 135.504 → 92.552 vértices, 7,0 → 5,5 MB.

## Piña verde de pino piñonero (pina/pina_verde.py)
- Escamas en relieve (rombo con pirámide redondeada) colocadas en la espiral del ángulo áureo; las
  esquinas de cada rombo son la media de la escama y sus vecinos en la espiral (5/8/13/21 escamas
  más allá, se eligen los dos más cercanos). Cerca de los polos la espiral se deforma: allí se
  ponen tapas con la roseta de la vista de arriba de la foto.
- Texturas recortando escamas sueltas de la propia foto: el rombo de la escama ocupa la celda con
  sus esquinas en el centro de cada lado; UV de la rejilla (p, q) -> (0.5 + 0.5(p - q), 0.5(p + q)).
- **El operador `**` del motor dio NaN** (`(a - b) ** 2 + c ** 2` dentro de `math.sqrt`): todas las
  escamas salieron en (0,0,0) sin ningún error. Usa `x * x` o `math.pow`. Para encontrar fallos así:
  ejecutar el script en CPython con `sys.modules['bpy'] = MagicMock()` y comparar con el GLB exportado.
## Tiburón con patas (desde una hoja de vistas)

- Las imágenes de `mat.color_map` no se cargaban (la biblioteca de texturas estaba vacía): ahora
  se precargan las que nombra el script, también con el nombre en una variable (`HOJA = "..."`).
- El visor usa el material EEVEE (o Cycles/Cel) según el modo, no el PBR base: un mapa de imagen
  hay que ponérselo a todos o sale blanco.
- Patas: mídelas en la hoja. Hechas el doble de gruesas que en la foto cogían el fondo y salían
  con rayas claras. Para unirlas al cuerpo sin que parezcan clavadas, el tubo nace estrecho muy
  dentro del cuerpo y se abre al cruzar la piel; con la misma foto en cuerpo y patas no hay
  salto de color.
- Proyección: con todas las vistas al mismo peso, la costura perfil/cenital salía en dientes de
  sierra a media altura del costado; peso 1.7 al perfil la sube al lomo.

## Monstruo y poni (mismo método que el tiburón)

- Cuerpo de una sola pieza del hocico a la grupa (cabeza, cuello y tronco): en el perfil cada
  columna tiene una sola parte del cuerpo, así que basta una tabla [px, arriba, abajo] y otra de
  medio ancho en la cenital. Patas, cola, orejas y púas aparte.
- Hoja con dos perfiles mirando al mismo lado: se usa uno (el que enseña la cola) con lado 0,
  que lo pone en los dos costados (el otro sale volteado).
- Manchas blancas en crin, cola y tupé: eran los huecos claros entre pelos, que el preparador
  tomaba por figura. Con umbral 150 cuentan como fondo y se rellenan con el color de al lado.
- La cola o la barriga que llegan justo al borde de la silueta cogen el fondo: mételas unos
  píxeles dentro (la barriga del monstruo, 8 px; la cola del poni iba 20 px desplazada).

## Animar como cuadrúpedo (`src/human/animateQuadruped.ts`)

- Junta las piezas en el mundo, pone los pies en el suelo, coloca el esqueleto de
  `creatureRig.ts` (cabeza hacia +Z de three, es decir -Y del script) y genera los clips de
  `creatureAnimations.ts`.
- Fallo visto: la malla salía estirada en reposo porque `new THREE.Skeleton(bones)` calcula la
  pose de reposo al crearse, antes de colocar los huesos, y `bind(skeleton, matriz)` no la
  recalcula. Hay que llamar a `skeleton.calculateInverses()` tras `updateMatrixWorld`.
- Las piezas con el mismo material se juntan en una sola malla: el monstruo pasó de 52 mallas
  (y 52 esqueletos en el .glb) a 2.

## Dragón (hoja de 2 filas, alas abiertas)

- Cada vista de la hoja estaba a una escala distinta (frente más cerca, espalda más lejos):
  mídela cruzando cabeza, patas y cola entre vistas, no des por hecho la misma escala.
- Cenital con la cabeza arriba en la foto: vista `"zr"` (horizontal = X, vertical = Y).
- Alas: contorno sacado de la cenital (borde de delante y de detrás por columna), levantadas
  hacia fuera y con los dedos caídos hacia atrás. Su piel es solo la cenital (en el perfil
  están plegadas, no coinciden).
- Animar con alas: el esqueleto no las veía porque medía el tronco con las alas incluidas.
  Ahora las piezas con "Ala"/"Wing" en el nombre no cuentan para el ancho del tronco (llama
  así a las alas). En el suelo las alas se quedan abiertas: plegarlas con los ángulos de los
  dragones de la app enrollaba la membrana.

## Lobo acorazado: modelos ligeros para juegos

- La hoja entera como textura pesaba 2-4 MB y además el exportador guardaba las fotos como PNG.
  Ahora: `preparar_hoja_fotos.py` y luego `atlas_vistas.py` (solo las 4 vistas, cenital girada,
  1024 px, ~120 KB); las imágenes .jpg se exportan como JPEG.
- Las normales de las mallas con foto no se compartían (el motor las recalculaba al final del
  script en triángulos sueltos): salían facetadas y el .glb no podía unir vértices. Arreglado:
  el motor respeta `normalesFijas` y el exportador une los vértices iguales. Lobo: 0,51 MB
  quieto y 0,86 MB animado (antes 1,0 y 2,1 MB).
- Los niveles High/Medium/Low bajan la textura a 384/256/128 px: con un atlas de 4 fotos se
  ve borroso. Para estos modelos usa Completo (ya es ligero).
- "Animar como cuadrúpedo" solo pone alas si hay piezas llamadas Ala/Wing: las hombreras
  anchas del lobo se tomaban por alas.
- Barniz (Coat) en la piel de foto deja puntitos blancos de brillo: déjalo a 0.

## Arquero esqueleto (humanoide para juego)

- Cuerpo hecho de tubos verticales (cabeza, costillas, falda) y tubos por los huesos de
  brazos y piernas, todos medidos en frente (x) y perfil (y). Piel: atlas de 4 vistas en una
  fila (`atlas_vistas.py ... 5000`), 200 KB.
- Arco: tubo por la línea central de su vista en la hoja, con su propia vista "x". Se llama
  AR_Arco: "Animar → Humanoide" lo pone rígido en la mano derecha (como lo sujetan las
  animaciones de arquero). Evita "arma"/"arco" en otros nombres (Armadura lo contiene).
- Esqueleto humanoide por proporciones (cadera 0,5 H, hombros 0,79 H...) y por la forma
  (pies = lo más bajo de cada lado; manos = lo más alejado a cada lado). Resultado: 0,54 MB
  animado con 3.000 triángulos.

## Arquero: disparo, flecha y pose inclinada

- Personaje inclinado al cargar el .glb animado: se exportó con una animación en marcha (la
  última, Death) y los clips que no tocan la cadera la dejaban como estaba. Ahora la
  exportación pone el esqueleto en reposo (`skeleton.pose()`) y cada clip lleva pista de
  todos los huesos (`fillMissingBoneTracks`). Re-exportados todos los animados.
- El Attack de arquero de Enemigo-rpg no vale para este esqueleto (la mano que tensa se iba
  arriba y afuera): `createBowShotClip` lo resuelve por objetivos con IK de dos huesos
  (arco al frente a la altura del hombro, cuerda a la cara con el codo alto).
- Arco con hueso propio (Bow, hijo de la mano derecha) cuyo giro se calcula para seguir recto
  respecto al cuerpo; flecha con hueso propio (Arrow, hijo de la cadera) montada entre la mano
  que tensa y el arco, que sale recta hacia delante y desaparece hasta el siguiente disparo.
- Dedos: cuatro falanges y pulgar por mano, cinco dedos por pie (tubos finos con la foto).

## Coche solar de madera (desde fotos reales, no una hoja de vistas)

- Fotos con perspectiva: no se proyectan enteras. Medidas de la vista de lado y texturas por
  recortes (madera repetida con color_map_scale, cara con ojos y lateral de la cabeza como
  calcomanías finas delante de la pieza de madera, llanta con máscara circular).
- Neumático: goma negra con tacos; la foto de la llanta solo en un disco fino por fuera (en el
  cilindro entero, la banda de rodadura salía con rayas plateadas).
- Botón "Juego" (pestaña Blender Python): junta las piezas que comparten material y quita el
  suelo. Coche: de 146 piezas a 13 y de 0,51 a 0,32 MB.

## Blender de verdad (módulo bpy 5.3, sin ventana)

- Instalación: `python3 -m venv <dir> && <dir>/bin/pip install bpy==5.3.0` (paquete oficial de
  la Blender Foundation; ~1 GB). Renderiza con Cycles en CPU (unos 5-8 s por vista a 700 px).
- `scripts/salon3d_blender.py script.py prefijo [--glb out.glb] [--juego]`: ejecuta un script
  de la app en Blender. Traduce color_map / color_map_views / color_map_scale (UV por cara con
  la misma regla que la app), ignora render.set_* y texture, suaviza por ángulo, renderiza
  frente/lado/espalda/3/4 y exporta (con --juego: sin suelo, una malla, Draco y JPEG).
- `scripts/blender_animar.py script.py animado_de_la_app.glb out.glb prefijo --rigidas
  "OR_Baston:RightHand"`: mismo esqueleto y animaciones que la app, pero con pesos
  automáticos de Blender (calor). En modelos hechos de piezas el calor falla en muchas (14-40 %
  de vértices): esas piezas, y las pequeñas o de manos y pies, van enteras a su hueso.
- Trampas vistas: bmesh solo se puede importar después de bpy; el importador glTF añade una
  esfera para dibujar huesos (no medirla); los huesos importados apuntan hacia donde quiere
  Blender (el tramo real va del inicio del hueso al inicio de su hijo); las anotaciones
  "# ..." al final de `mat.color_map_scale = ...` rompían la traducción.
- Resultado: misma forma y piel que en la app; luz y sombras mejores; .glb un 20 % más ligero
  (Draco). Con pesos automáticos el tronco y los hombros se doblan algo más suaves, pero en
  modelos de piezas no hay gran diferencia frente a la app.
- Arreglo en la app de paso: el esqueleto humanoide tomaba como mano el punto más alejado
  (un pincho del brazal, o la pierna). Ahora: el punto más lejano al hombro por fuera del
  ancho de las piernas.

## Draco en la app

- three.js lee Draco pero no lo escribe: `src/utils/dracoCompress.ts` comprime el .glb ya
  exportado con glTF-Transform + el codificador oficial `draco3d` (wasm; el archivo "nodejs"
  funciona en el navegador con `locateFile`). Conserva huesos, animaciones y texturas.
- El visor abre .glb con Draco (DRACOLoader con el decodificador en public/draco).
- Gana mucho en geometría (coche 0,53 → 0,20 MB) y poco cuando manda la textura (orco
  animado 0,87 → 0,65 MB): para eso, bajar la textura (High/Medium) o un atlas más pequeño.

## Retexturizar un modelo del panel de fotos (titán)

- El panel da buena forma, pero los costados salen estirados y la foto de perfil al 100 %
  hace franjas. `scripts/repiel_panel.cjs entrada.glb /textures/atlas.jpg '<cfg>' salida.glb`
  conserva forma, esqueleto y animaciones y le pone la piel con la regla de las vistas
  (cfg: escala del atlas, pesos, rectángulos de cada vista en la hoja y su origen en el atlas;
  ejemplo en el commit del titán). Los brazos (fuera de `medioTronco`) y las filas `tapadas`
  (donde la mano tapa el muslo en el perfil) nunca usan el perfil.
- Caras de canto cogen la línea de tinta del contorno: preparar la hoja con
  `preparar_hoja_fotos.py ... 50 0 150 7` (quitar 7 px de borde) y usar ese atlas.
- Bulto en los muslos: en la foto de perfil las manos tapan el muslo y el panel lo toma como
  grosor de la pierna. `scripts/quitar_bulto_perfil.cjs` lo aplana por anillos (no por
  franjas de altura fijas: con franjas vacías salen ondas horizontales).
- (Ver corrección abajo) La animación Walk del panel estiraba la entrepierna en el paso largo.
- Corrección: el estirón de la entrepierna no eran los pesos sino el hueso de la mano
  izquierda puesto en la rodilla. Con brazos en A, al acabarse la mano la cadena del brazo
  (humanRig.ts) saltaba a la pierna de ese lado; ahora rechaza saltos de más de 0,04·alto.
  Para comprobar un rig: posiciones de los huesos en reposo, deben ser simétricas.

## Cabaña de troncos espectacular (cabana_espectacular/)

- capturar_y_exportar.cjs ya no encuadra con la interfaz actual (los botones de vista no
  responden y la cámara queda pegada al modelo). Para exportar: `scripts/exportar_glb.cjs`
  (pulsa el botón por código). Para ver el modelo, renderiza el .glb con three.js aparte.
- La exportación Completo deja una pieza y un material por objeto (644): para juegos usa
  "Juego" y después dedup + flatten + join + weld (glTF-Transform) y texturas PNG a JPEG de
  512 px: 3,4 MB -> 1,2 MB (0,29 MB con Draco) con los mismos triángulos.
- En el motor, `(k + f) % 2` falla (paréntesis seguido de %): guarda la suma en una variable.
- Faldones con cumbrera a lo largo de X: giro en X; +ángulo levanta el lado +Y.

## Texturas fotográficas del usuario y cabaña con patio (cabana_patio/)

- 50 texturas de 512 px recortadas de cinco láminas, en `public/textures/`: `suelo_piedras_t01..t10`,
  `tejado_t01..t10`, `madera_cabana_t01..t10`, `piedra_pared_t01..t10`, `agua_t01..t10`. Se usan con
  `mat.color_map = "tejado_t03"` y `mat.color_map_scale = metros por repetición`; color base
  blanco (1, 1, 1) para no oscurecer la foto. Agua: `alfa` 0,2-0,8 y `barniz` 1.
- La exportación "Juego" quita las piezas que se llaman "Suelo": el suelo de un patio debe
  llamarse de otra forma (`CP_Empedrado`).
- `scripts/optimizar_juego_draco.mjs` hace la limpieza final (juntar por material, JPEG, Draco opcional).

## Lobo gris (las dos maneras: script con fotos y panel de cuadrúpedo)

- Script (`lobo/lobo.py`): cuerpo de una pieza con perfil arriba/abajo y medio ancho de la
  cenital (cenital a 0,95 de la escala del perfil), orejas, cola y patas en tubo. Los dos
  perfiles de la hoja eran la misma foto en espejo: basta una vista "x" con lado 0.
- Dientes claros en la costura del lomo (perfil/cenital): es el pelo ralo del borde de la foto,
  con el blanco del fondo entre pelos. Quitar más borde (`quitar_borde=7`) emborrona hocico y
  patas. Lo que funciona: el cuerpo 6 px por dentro de la silueta (`MARGEN_PX`), así la costura
  cae en pelo tupido.
- El exportador pasaba toda foto a PNG (el atlas JPG de 145 KB salía en 1 MB): `exportHuman.ts`
  ahora conserva `userData.mimeType` al copiar la textura. Lobo: 0,34 MB quieto, 0,73 animado.
- `capturar_y_exportar.cjs` con `ANIMAR=cuadrupedo` pone esqueleto y 11 animaciones y baja el
  .glb con "Bajar GLB" (tras animar, la app cambia de pestaña).
- Panel: la cara de la foto de frente salía pegada en la grupa. `sideProfileContoursByRow`
  decidía hacia dónde mira el perfil con reglas de persona (lo que sobresale arriba = espalda);
  en un cuadrúpedo es la cabeza. Con Cuadrúpedo o vista cenital ahora el frente es el lado de
  las filas más altas de la silueta. Platero sale igual que antes.
- Panel: 125.000 triángulos y 7 MB en Completo; High/Medium/Low bajan la textura y queda
  borroso. `scripts/aligerar_animado.mjs entrada.glb salida.glb 0.2 [draco]` reduce triángulos
  conservando la foto, el esqueleto y las animaciones (1,26 MB; 0,36 MB con Draco).
- En el visor, `frameModel(m, dir)` usa ejes de three.js (Y arriba): lado [1,0.2,0],
  frente del panel [0,0.15,1].

### Lobo gris: la cabeza "muy rara" del script

- **Una boca abierta pintada sobre un tubo cerrado no funciona.** La foto de perfil trae la
  boca abierta; proyectada sobre una cabeza maciza se veía como una mancha, con el ojo de
  perfil asomando encima del hocico. Arreglo: piezas aparte con su propia tabla de perfil
  (`pieza(nombre, px0, px1, mat, TABLA, ancho, margen)`): hocico (mandíbula superior),
  mandíbula inferior, boca oscura de color liso entre las dos y colmillos en cono.
- El cuerpo se afila dentro del hocico (empieza en px 440) para que no asome por encima.
- En el material de la cabeza baja el peso de la vista de frente (0,55): si no, la frente
  coge la foto frontal y deja una costura al lado del ojo.
- El rig de cuadrúpedo mueve las piezas nuevas con la cabeza sin tocar nada (Walk y Bite
  comprobados).
- **Orejas fuera de sitio: `obj.scale` en una malla hecha con `from_pydata` escala desde el
  origen del mundo**, no desde la pieza. Con `scale = (1, 0.6, 1)` las orejas se iban 17 cm
  hacia el cuello. Para aplastar una pieza así, hazlo en los vértices. Las orejas buenas
  son un cono elíptico propio (`oreja()`), medido en el perfil (oreja cercana) y en el frente,
  con el frente hundido en cuenco y la punta redondeada.

## Oso de las espinas (`oso/oso.py`, script con fotos)

- Misma receta que el lobo (perfil + cenital + frente/espalda, piezas aparte para hocico,
  mandíbula, boca y colmillos), más pinchos de hueso (`pincho()`: tubo curvado con la base
  hundida en la piel; `borde_x()` da la x de la superficie del tronco a una altura para
  apoyarlos) y garras.
- **Mide las patas y el tronco sobre la máscara de la silueta, no a ojo en la rejilla.** En una
  rejilla a 2x leí las patas de delante 50 px corridas; tocaban el fondo de la foto y salían
  con rombos grises (el color estirado de `preparar_hoja_fotos.py`). Un bucle por filas que
  imprime los tramos de la máscara (`(765 - suma RGB) > 150`) da los bordes exactos.
- Cenital con las patas abiertas como alfombra: solo vale para el ancho del cuerpo y la cabeza.
- De frente el oso es más ancho que en la cenital (1,3x en el tronco, igual en la cabeza): el
  tronco se ensancha con `kx(px)` y la cenital se proyecta con la misma escala (`KX_CEN`); si
  no, los bordes del lomo cogen el fondo.
- El motor no acepta `-x ** y` (menos delante de una potencia): usa `0.0 - math.pow(x, y)`.
- 13.172 triángulos, 0,62 MB quieto; 1,12 MB animado con las 11 animaciones de cuadrúpedo.

## Carnero de las espinas (`carnero/carnero.py`, script con fotos)

- Misma receta que el oso. Lo nuevo son los **cuernos en espiral**: centro de la espiral en el
  perfil, radio en cada ángulo (`ESPIRAL`), grosor a lo largo (`GROSOR`), anillos con
  `sin(u·2π·24)` para las estrías y la x abriéndose hacia fuera (`0,06 + 0,30·(1-(1-u)²)`).
- **Mide la espiral en una ampliación a 4x**: la primera vez la centré a ojo en la rejilla a 2x
  y el aro salía grande, con el cuerno fuera de la foto (manchas claras del fondo estirado).
- Textura de los cuernos: **solo la vista de perfil**. Como la espiral está medida ahí, toda la
  superficie cae sobre el cuerno de la foto; con frente y cenital salían rayas, porque en esas
  fotos el cuerno está en otro sitio.
- Las dos patas traseras están en sitios distintos del perfil (una adelantada y otra
  atrasada): cada lado se pone en la suya y la proyección del perfil acierta en las dos.
- 15.836 triángulos, 0,71 MB quieto; 1,25 MB animado con las 11 animaciones de cuadrúpedo.

## Conejo de las espinas (`conejo/`)

- Misma receta que el oso y el carnero: hoja de 5 vistas → atlas (`conejo_espinas_atlas.jpg`),
  cuerpo con `pieza()` desde PERFIL y CENITAL, hocico, mandíbula, boca oscura, colmillos,
  pinchos curvos y garras aparte.
- **El motor no junta listas con `+`**: `verts = frente + atras` deja la lista vacía y la oreja
  no aparecía. Hay que añadir con bucles (`for v in frente: verts.append(v)`).
- Orejas largas como **hoja**: se mide la oreja del perfil fila a fila (columna delantera y
  trasera) y se da un ancho lateral por fila (OREJA_X); se crean la cara de delante, la de
  detrás y los bordes. Material con perfil, frente (peso 1.2) y espalda.
- Las patas de atrás van en tres tramos (cadera→rodilla→corvejón→pie largo) para que salgan
  las patas de salto.
- Pendiente: los bordes rotos de las orejas no se modelan y los pinchos salen algo más claros.

## Ñu de las astas (`nu/`)

- Misma receta que el carnero (perfil, cenital, frente y espalda proyectados; ESC 0,003,
  K_CEN 0,92). Astas ramificadas como tubos: una viga y tres candiles medidos a la vez en el
  frente (ancho y alto), el perfil (largo) y la cenital (puntas que se curvan hacia atrás).
  Color liso muy oscuro (0,09): con la luz de la app un marrón medio sale casi beige.
- La crin y la cola son láminas (`aleta3d`) con solo la foto del perfil. Una barba en lámina
  bajo el cuello se veía como una repisa clara: mejor dejar la piel del propio cuello.
- **Con mucho pelo colgando (barba, crin) baja el contorno por dentro de los mechones**: el
  fondo blanco entre los pelos se proyecta como dientes de sierra en la piel.
- **Animar con astas o cuernos altos**: el esqueleto de cuadrúpedo pone el vientre al 44 % de
  la altura total, y las astas lo subían hasta el pecho, que se unía a las patas delanteras y
  se estiraba como una cuña al andar. Ahora `animateQuadruped.ts` mide la altura sin las
  piezas que se llaman cuerno/asta/candil/horn/antler (`topY` en `computeCreatureRig`): pon
  esos nombres a las piezas.
- Las rayas de la piel, vistas muy de lado donde cambia la proyección, pueden parecer
  dientes; si no son blancas, son la propia textura estirada.

## Orco del hacha (`orco_hacha/`)

- Humanoide con la receta del orco chamán: cabeza y tronco como tubos con [fila, medio ancho
  del frente, medio fondo del perfil, centro en el perfil], brazos, puños, piernas con botas y
  la piel del frente, el perfil y la espalda. 4.900 triángulos, 0,37 MB.
- La hoja tenía dos perfiles distintos (uno tapado por el escudo, otro por el brazo y el
  hacha en horizontal). La postura sale del frente y la espalda; el perfil menos tapado se usa
  con peso 0,5 en el tronco, y el otro perfil solo para la cara del escudo.
- **Escudo redondo girado**: superficie de revolución [radio, altura] (umbo, tablas, aro)
  sobre un plano con normal (cos 28°, -sin 28°, 0), que es lo que mide la elipse del frente.
  La cara se proyecta con una vista "x" cuyos rangos llevan el círculo de la foto al disco
  (en horizontal, el radio por cos 28°).
- **El antebrazo atravesaba el escudo** y en el centro salía la piel verde y el puño: aparta
  el escudo del brazo (aquí 0,09 m hacia fuera) hasta que el brazo quede detrás del dorso.
- Hacha: mango como tubo y hoja como `aleta3d` con su contorno medido en el frente a 4x,
  con la vista de frente para las dos caras (lado 0).
- "OR_Hacha" y "OR_Escudo" se reconocen como armas al animar como humanoide: van rígidos con
  su mano. Animar como humanoide tarda más de 5 minutos con la captura: lánzalo en segundo
  plano con un tiempo largo.
- Segunda vuelta (el usuario: "las manos salieron mal y la cabeza es muy ancha"):
  - La cabeza se había puesto a ojo con 36-41 px de medio ancho; medida fila a fila en la
    silueta del frente (sin orejas) son 21-31 px. **Mide siempre la cabeza en la máscara.**
  - Las manos eran bolas y el mango del hacha pasaba por fuera del puño. Ahora `puno()` hace
    una palma y cuatro dedos que rodean el mango (arcos alrededor de su eje) y el pulgar
    cruzado, y el brazo baja en diagonal hasta el puño medido a 4x (118, 365).
  - El motor no admite diccionarios con claves negativas (`{-1: ...}`): falla con
    "Unexpected token '-'". Usa variables o listas.

## Orco chamán desde mapa de profundidad (`orco_chaman_profundidad/`)

- Con hoja de fotos + mapa de profundidad alineado (Depth Anything o similar), el cuerpo se
  hace como **relieve cerrado**: rejilla cada 5 px de la silueta de frente; superficie
  delantera desde el gris del frente y trasera desde el gris de la espalda en el píxel espejo
  (`CB - (px - CX)`). El generador (`generar_relieve.py`, numpy + scipy) escribe filas
  compactas `[fila, col0, n, n delante (mm), n detrás (mm)]` y el script monta la malla con
  bucles (triángulos, y paredes en las aristas de contorno, que son las que solo usa un
  triángulo). Unos 20 k triángulos, sale muy parecido de frente a la primera.
- Gris → metros: ajuste lineal contra la silueta del perfil (delante y detrás por separado) y
  corrección fila a fila con el perfil (mediana + media móvil, límite ±6 cm).
- La profundidad de la espalda falla en partes delgadas apartadas del cuerpo (la mano con la
  vara): el gris del píxel espejo es del cuerpo y la mano salía de 40 cm de grueso. Limita el
  grueso a ~1,25 × el ancho local (máximo de la distancia al borde en una ventana de 31 px).
- El motor no recorre un dict con `for k in d`: guarda las claves en una lista aparte.
- Una vara fina no sale bien como relieve (cuchilla a dientes de sierra): hazla tubo por su
  eje medido en frente (X) y perfil (Y); solo la calavera y plumas como relieve cada 3 px.
- La mano que agarra la vara: se lleva poco a poco (desde la muñeca) a la Y de la vara.
- Los bordes del relieve vistos de lado tiran del color estirado de la hoja: algunas rayas.
- Segunda vuelta (rayas y mano):
  - Las "rayas" de los bordes eran sobre todo **pinchos de geometría**: en el contorno el gris
    de la profundidad se funde con el negro del fondo y esos nodos salían disparados hacia
    atrás. Arreglo: tomar la profundidad del borde de los píxeles interiores (media con la
    máscara erosionada 3 px) y, en una segunda pasada, poner cada nodo de contorno en el
    plano medio (mediana) de sus vecinos interiores.
  - Cerrar el relieve en el contorno (grosor casi 0 en los nodos de borde, canto redondeado
    de 14 px hacia dentro): sin paredes gruesas, que de lado cogían la foto de frente estirada.
  - Mano que agarra la vara: quitarla del relieve y hacer un puño de verdad (`puno` de
    `orco_hacha`: palma hacia la muñeca, cuatro dedos rodeando la vara y pulgar encima).

## Orco arquero desde mapa de profundidad (`orco_arquero/`)

- Mismo método que el chamán, con la calibración gris → metros calculada dentro de
  `generar_relieve.py` (ajuste lineal contra el perfil en cada hoja: los números cambian de
  una hoja a otra, no se pueden copiar). Ejes de la hoja con el truco del espejo: CB por
  máximo solape de la espalda reflejada con el frente; CY1 igual entre los dos perfiles.
- El arco venía suelto al lado del personaje: se pone en la mano DERECHA (la app espera el arco ahí: hueso "Bow", disparo y flecha propios; plano Y-Z, cuerda
  atrás) como relieve fino en su plano (`relieve_arco`, cada 3 px, grueso por inflado de la
  silueta) con la foto del arco proyectada por el eje X, y la mano abierta se cambia por un
  puño (`puno`) sobre el agarre. Escalado a 0,85 para que no toque el suelo.
- Brazos y carcaj sin deformarse al disparar (segunda vuelta):
  - Los pesos de la piel salen solo de la distancia a los huesos, así que separar la malla no
    basta. `animateQuadruped.ts` (humanoide) entiende ahora dos clases de pieza por nombre:
    "Brazo"/"Arm" sigue solo a los huesos de su brazo (el lado se elige por cercanía) y el
    resto del cuerpo deja de seguir Arm/ForeArm/Hand de ese lado; "Carcaj"/"Quiver"/
    "Mochila"/"Backpack" va rígido con Chest. Esas piezas no se juntan con el cuerpo aunque
    compartan material.
  - Todo lo que cuelga del brazo separado tiene que llevar "Brazo" en el nombre (el puño:
    "OR_Brazo_D_Mano"); si no, se queda pegado al pecho.
  - Corte del relieve: diagonal de la axila a la hombrera, con la hombrera en el tronco (si va
    con el brazo, al tensar se levanta como una hoja) y 8 px de solape. Los nodos del corte
    se marcan como borde contra la máscara completa (`rejilla(..., completa=cuerpo)`), así
    que no se adelgazan.
  - El carcaj se borra de la profundidad de la espalda (banda alrededor de su eje, rellena con
    un desenfoque normalizado del cuerpo de alrededor) y se hace como tubo con flechas y
    plumas, con la foto de la espalda proyectada.

## Esqueleto guerrero desde mapa de profundidad (`esqueleto_guerrero/`)

- Tercer personaje con el mismo método (generador copiado del arquero cambiando ejes, cortes de
  los brazos y la pieza suelta). Unos 17 k triángulos y una tarde de trabajo menos.
- Espada suelta en la hoja: a la mano derecha como relieve plano en el plano Y-Z
  (`relieve_espada`), vertical y a 0,68 para que la punta no toque el suelo. No se puede
  inclinar girando el objeto: la foto se proyecta con la posición en el mundo y se torcería.
- Un arma que no es arco ("Espada") va rígida a la mano más cercana; el puño, con "Brazo"
  en el nombre, sigue al brazo separado.

### Esqueleto guerrero, segunda vuelta: borde a 1 px, rejilla de 3 px y cuello
- El borde escalonado del yelmo salía de la rejilla de 5 px. Trabajar a 1 px en todo el cuerpo
  serían ~80.000 nodos (unos 320.000 triángulos y un script de varios MB): no compensa. Lo que
  funciona: rejilla de 3 px (40 k triángulos) y **los nodos del borde se mueven al contorno
  exacto de la foto** (`distance_transform_edt(completa, return_indices=True)` da el píxel de
  fondo más cercano; el nodo va hasta 0,5 px antes, como mucho 0,9·paso). Se guardan aparte como
  `AJ_* = [[fila, col, dx, dz]]` en décimas de píxel y `relieve()` los suma al crear los vértices.
- En la foto hay hueco real entre la mandíbula y el peto: un tubo "ES_Cuello" por dentro, del
  yelmo al peto y por detrás de la mandíbula, lo tapa de lado, de espalda y al moverse.
- Versión ligera (`esqueleto_guerrero_ligero.py`, mismo generador con `PASO = 4`): 24 k
  triángulos, 0,87 MB estático y 1,46 MB animado; el borde sigue al píxel exacto.
- Visor: `esqueleto_guerrero/visor.html` (three.js 0.147 UMD desde jsDelivr, GLTFLoader y
  OrbitControls) carga los GLB de su carpeta por ruta relativa; se publica como artefacto con
  `publish_files` (index.html + los .glb). Para probarlo en local: `python3 -m http.server`.

### Esqueleto arquero (hoja de 7 vistas + profundidad + rugosidad + metálico)
- Hoja: frente, arco, perfil izq., perfil der., arco, espalda, cenital, arco de canto, y dos
  perfiles más con los brazos alzados hacia delante. **El tronco toma sus costados de esos
  perfiles con los brazos alzados** (el brazo ya no sale pintado en las costillas ni la mano
  en la falda) y los brazos, que van aparte, de los perfiles normales: dos materiales.
  `COSTADOS_SIN_BRAZO` en el script cambia entre las dos formas (la de antes está en
  `esqueleto_arquero/comparacion/`).
- Rugosidad y metálico: `textureLibrary.loadLooseSet` carga ahora también
  `public/textures/<id>_mr.jpg` (G = rugosidad, B = metálico, como glTF) junto a la foto, con
  el mismo encuadre; la app lo pone como roughnessMap y metalnessMap y el GLB lo exporta como
  `metallicRoughnessTexture`. El atlas MR se hace con el mismo vistas_atlas.json.
- Silueta desde la profundidad (fondo negro), no desde la foto: el cráneo es casi blanco y se
  perdía con el umbral de "no blanco".
- Costillas y dedos: tan finos que al erosionar no queda interior y su borde cogía la
  profundidad de otra pieza (picos de 15 cm hacia delante). Arreglo: media gaussiana de la
  silueta para piezas finas y **cada nodo limitado a la silueta del perfil en su fila**
  (`EXT`, también para los nodos del borde).
- Visor común en `visor/index.html` (dos peanas, animación a la vez, rugosidad y metálico
  on/off, RoomEnvironment para que el metal refleje). Publicado como artefacto con los GLB
  subidos como assets (`/_blob/...`); en local usa las rutas del repo.

## Repaso del esqueleto arquero (skill repaso-personaje)

- Medir antes de tocar: siluetas ortográficas del GLB contra la hoja (IoU por vista) y nodos
  fuera del perfil. Antes: frente 0,914, perfil 0,807, espalda 0,889.
- Caja torácica hueca: capa delantera y trasera separadas, con huecos donde la foto es negra o
  la profundidad cae ≥38 niveles bajo su máximo local (filtro 13 px). En rejilla de 2 px; a
  3 px las costillas salían como astillas.
- La capa trasera tenía 27 nodos asomando por delante: se fuerza detrás de la delantera + 6 cm
  y dentro del perfil. El tronco solapa la jaula 4 px para que no haya grieta.
- Partes finas (piernas, huesos) con sección redonda en vez de grosor plano.
- Después: frente 0,909 (baja un poco por los huecos reales), perfil 0,816, espalda 0,885;
  0 nodos fuera del perfil en el cuerpo.
- La exportación estática junta las mallas ("Grupo_0_22piezas"): para comparar siluetas se
  busca el mejor desplazamiento en X en vez de ocultar piezas por nombre.

### Robot alado (hoja de 7 vistas + profundidad + rugosidad + metálico, con repaso)

- Misma hoja que el arquero (mismos ejes de frente y espalda: CX 258, CB 1269), con cenital en
  vez del arco. La cenital no se usa en un bípedo.
- **Alas y mochila a la espalda, separadas por la profundidad**: de frente asoman detrás de los
  brazos mucho más hondas que el cuerpo (gris < 128 frente a 150–190) y de espaldas están mucho
  más cerca (> 183 frente a ~160). Con eso salen dos máscaras limpias: la de frente se quita del
  cuerpo (así los brazos quedan separados del tronco) y la de espalda da la pieza "RA_Mochila"
  (rígida con el pecho por su nombre; "Alas" lo tomaría por ala). La espalda debajo se rellena
  con el cuerpo de alrededor y en esas filas el perfil no limita la espalda del cuerpo
  (incluye las alas): se interpola entre arriba y abajo.
- Repaso en 3 vueltas (skill repaso-personaje): perfil 0,892 → 0,912. La mochila se alarga hasta
  la espalda (quedaba un hueco de perfil entre cuerpo y alas); las botas toman su largo del
  perfil (la profundidad de frente no ve punta y talón); los nodos del borde de las alas se
  limitan al perfil (salían 8 puntas finas).
- Queda: la punta de la capa que cuelga por el costado solo sale en los perfiles; el extremo
  del ala del casco apunta hacia atrás como una cuchilla fina.
- Si la exportación con `ANIMAR` falla con "0 Tris" y no encuentra el botón de animar, la app
  no llegó a ejecutar el script a tiempo: se repite y sale bien.

### Animaciones de Armaduras-glb en el robot alado

- Las piezas de Armaduras-glb no llevan esqueleto: animan una cadena de nodos (Pelvis, Torso,
  Neck, Head, Shoulder/Elbow/Wrist, Hip/Knee/Ankle) con giros en reposo en hombros y piernas.
  `scripts/pasar_animaciones.py` pasa el giro **en el mundo respecto al reposo** de cada
  articulación al hueso equivalente del humanoide de la app (sus huesos no tienen giro en
  reposo) y escala la subida de la pelvis por el largo de pierna. Los dos miran a +Z.
- Versión: `main` (26 nov) tenía 14 animaciones; la rama `ccr-063f7737-0xseqy` (28 nov,
  aldeanos) tiene 50 con espada, daga, lanza, hacha, voltereta y tiro aéreo. Mirar siempre
  todas las ramas (`git ls-remote`) antes de dar una versión por la última.
- Las de armas se mueven como si el personaje llevara el arma, pero el robot no lleva ninguna.
- El personaje de las armaduras es estrecho de hombros: en un personaje con capa, hombreras o
  bolsas en el cinturón los brazos se meten en el tronco en reposo y al andar. `abrir=20`
  (grados, girando el brazo entero en su pose de reposo) los saca; `sin_abrir=run` deja correr
  como viene, que ya cuadraba. 12° se queda corto y 28° se ve abierto de más.
- Al alzar el brazo (puñetazo, victoria, ElementalShot) se abría un hueco en el hombro: la parte
  alta del brazo está en el cuerpo, bajo la capa, y el hueso del brazo del "Animar" estaba 20 cm
  más arriba y 10 cm más dentro que donde empieza la pieza, así que la pieza giraba alrededor de
  un punto lejano. Arreglo: `scripts/mover_huesos.py animado.glb salida.glb LeftArm=x,y,z
  RightArm=x,y,z` pone el hueso en lo alto de la pieza del brazo (medido en el GLB: centro de sus
  vértices más altos, 2–3 cm por debajo); el codo y la mano no se mueven y la piel se ajusta.
  Se hace sobre el GLB animado de la app y luego se pasan las animaciones de armaduras. Ojo: si
  se vuelve a exportar desde la app, hay que repetirlo.

### Las 50 animaciones de armaduras, dentro de la app

- Desde diciembre, "Animar" humanoide de la app pone **61 clips**: los 11 suyos (Idle, Walk,
  Attack...) y los 50 de Armaduras-glb con el prefijo `armadura_` (armadura_idle,
  armadura_spin_slash, armadura_sword_sky_breaker, armadura_backflip...). Código:
  `src/human/armorClips.ts` + datos `src/human/armorClips.json` (0,66 MB), enganchado al final
  de `createHumanAnimationClips` (parámetro `conArmaduras`, por defecto sí).
- Los datos salen de `scripts/armaduras_a_app.py` con un aldeano de la rama
  `ccr-063f7737-0xseqy` de Armaduras-glb (`personajes/aldeanos/biker.glb`): el mismo cálculo
  que `pasar_animaciones.py` (giro en el mundo respecto al reposo, menos el del padre). Como los
  huesos de la app no giran en reposo, ese giro sirve para cualquier personaje; la cadera se
  escala por el largo de pierna de cada uno. Comprobado contra `pasar_animaciones.py` sobre el
  soldado 2: mismos giros (1-|q·q| < 1e-4) y cadera a 0,2 mm.
- Ya no hace falta `pasar_animaciones.py` para un personaje nuevo, salvo para abrir los brazos
  (`abrir=20`, personajes con capa u hombreras anchas). `mover_huesos.py` sigue haciendo falta
  después de exportar. El GLB animado pesa ~1 MB más.
- Si Armaduras-glb saca animaciones nuevas, volver a ejecutar `armaduras_a_app.py` con el GLB
  más reciente (mirar todas las ramas con `git ls-remote`).

## Ciervo felino: cuadrúpedo desde hoja de 5 vistas + profundidad (`ciervo_felino/`)

- **Método nuevo para cuadrúpedos con mapa de profundidad: volumen tallado** (`generar_forma.py`).
  El relieve de frente/espalda de los humanoides no sirve (el frente solo ve pecho y cabeza).
  Rejilla de vóxeles de 2 px: intersección de siluetas (frente y espalda en x-z, perfil en y-z,
  cenital en x-y), luego se quita lo que queda delante de la superficie que dice cada mapa de
  profundidad. Marching cubes (scikit-image), suavizado de Taubin y reducción con
  fast-simplification (`pip install scikit-image trimesh fast-simplification`). El script del
  modelo lleva la malla como listas de vértices (mm) y caras: 39 k triángulos = 1 MB de .py.
- Calibrar el gris: el perfil, con pares (gris del borde del lomo → x = 0) y (gris más claro de
  la columna → medio ancho de la cenital); el frente, con el gris más claro de cada fila → la y
  más adelantada del perfil en esa fila. La profundidad de la cenital no casaba (correlación
  negativa): solo su silueta. Frente y espalda se reajustan contra el volumen ya tallado.
- **Los dos perfiles de la hoja eran el mismo dibujo en espejo**: tallar con los dos dejaba las
  patas traseras rotas (cada perfil pone las patas lejanas en otro sitio). Se talla solo con un
  perfil y el lado derecho es el espejo del izquierdo.
- Las patas del otro lado salen oscuras en la profundidad del perfil (gris < 140 contra > 165 de
  las cercanas): en esos píxeles se vacía el costado cercano. La cola está en el plano medio
  (gris intermedio, 140-163): ahí el medio ancho se limita a 18 px; si no, la intersección de
  siluetas la convierte en una tabla tan ancha como las caderas.
- Fantasmas de la intersección: lo que asoma entre las patas en el frente (la borla de la cola)
  crea una tira entre las patas. Se quita a mano (|x| < 20 px bajo la barriga).
- Patas cuadradas: cada corte horizontal se redondea con la elipse inscrita en su caja (por
  tramos en x y en y); superelipse de grado 4 en la barriga.
- La cenital estaba a otra escala (0,77) y con la cola recta: solo recorta por encima de la
  fila 400 y nunca las astas (marcadas con el mapa metálico).
- Repaso: el IoU sin reescalar (proyectar la malla en píxeles de la hoja) es más fiable que
  `siluetas.cjs` para un cuadrúpedo (encuadra por la altura y lo desplaza todo). Las puntas de
  las astas salían 10 px cortas: marching cubes a nivel 0,33 en las astas. Frente 0,896 → 0,909,
  perfil 0,862 → 0,871 (falta sobre todo la pata trasera lejana, que la simetría no puede
  poner), espalda 0,902 → 0,917.
- `capturar_y_exportar.cjs`: pegar un script de 1 MB en el editor tarda más de 30 s; `fill`
  tiene ahora 240 s de margen.

## Tortuga-rinoceronte: hoja de 6 vistas con la de abajo (`tortuga_rino/`)

- Mismo volumen tallado que el ciervo felino (`tortuga_rino/generar_forma.py`), más la vista
  de abajo. **En la vista de abajo las patas están dibujadas abiertas hacia fuera** (otra
  postura): su silueta y su profundidad vaciaban las patas. Solo se usa para la cara inferior
  del caparazón y la barriga (píxeles sin patas, gris < 200, y por encima de la fila 435) y,
  con poco peso (0,5), para la piel de lo que mira al suelo (el peto de tortuga).
- La cenital y la de abajo dibujan la cabeza en otra perspectiva: sus siluetas solo recortan
  detrás de la columna 480, y nunca el cuerno ni los cristales (turquesa en la foto).
- **Mide la línea de la barriga**: la tomé en la fila 445 y la barriga real baja a la 476; entre
  las dos quedaba una lámina ancha y las patas despegadas del cuerpo.
- El gris del perfil se oscurece hacia la grupa: ajuste con un término en y
  (x = a·gris + c·y + b). Aun así los muslos traseros no casan: el perfil solo talla por encima
  de la fila 440 y por debajo se redondea (superelipse de grado 4 y elipse en las patas).
- La cola sale oscura como una pata lejana pero está en el plano medio: se excluye del tallado
  del perfil y de la regla de patas lejanas.
- Siluetas (IoU sin reescalar): frente 0,962, perfil 0,930, espalda 0,954. Repaso: manchas
  claras en los costados de las patas por las vistas de frente y de abajo; perfil a 1,7,
  frente y espalda a 1,0, abajo a 0,5.

### Piel por partes según lo que ve cada foto (`scripts/pintar_por_partes.py`)

- **Problema**: `mat.color_map_views` proyecta cada foto a través de todo el modelo, sin saber
  qué está tapado. La foto de frente pinta las patas delanteras y, atravesándolas, también las
  traseras; con perfil a `lado 0` cada pata recibe también la de enfrente. Salían brazaletes,
  ojos o garras repetidos ("cosas dobles").
- **Arreglo**: `partes(V, F, VISTAS, frontal=..., relleno=...)` hace un z-buffer de la malla en
  cada vista (en píxeles del atlas, con los mismos números que las vistas del script) y agrupa
  los triángulos según qué fotos los ven sin nada delante. Cada grupo es una pieza con su
  material y solo esas vistas. Ejemplo y montaje: `tortuga_rino/escribir_script.py`.
- Hace falta **suavizar** la visibilidad entre triángulos vecinos (6 vueltas): sin eso salían
  motas sueltas con otra foto.
- `frontal`: una foto que ve la superficie muy de canto la estira; por debajo de ese coseno
  cuenta menos (frente y espalda 0,5; perfil y cenital 0,4; abajo 0,7, porque en la de abajo
  las patas están abiertas y pintaba rayas en sus costados).
- `relleno`: lo que no ve ninguna foto (cara interior de las patas) se pinta con todas las
  vistas, como antes. Rellenarlo solo con el perfil o solo con la de abajo dejaba rayas.
- Las piezas llevan la **normal de cada vértice calculada con el cuerpo entero**
  (`mesh.normals_split_custom_set_from_vertices`, con la malla, no con `obj.data`), así las
  costuras entre partes no se notan al sombrear.
- El motor no entiende `in` con diccionarios (`if a not in d`): renumera los vértices de cada
  parte en Python al generar el script.
- Scripts de más de 1 MB: `TIEMPO_PEGAR=900000` en `capturar_y_exportar.cjs` (pegar el texto
  y que se active el botón tarda minutos si hay otra captura en marcha a la vez).
- Pintar las partes con colores planos para depurarlas engaña: la app repite colores entre
  materiales; comprueba las etiquetas en Python.
- Resultado en la tortuga: un brazalete por pata en vez de dos; quedan manchas claras en la
  cara interior de las patas (ninguna foto la ve).
- Animación automática de cuadrúpedo en la tortuga: Correr, Atacar y Sentarse estiran la piel
  bajo la barriga (patas muy cortas bajo un caparazón grande). Pasa igual con una sola pieza:
  no es por las partes, es el reparto de pesos por cercanía.

### Solo la pata cercana en frente y espalda (tortuga y ciervo)

- **Problema**: en la vista de frente asoman las patas traseras por los lados de las
  delanteras (y en la de espalda, las delanteras). La silueta de frente/espalda las sumaba y
  cada pata salía más ancha (en la tortuga, parecido con la pata real 0,70 de frente y 0,67 de
  espalda).
- **Arreglo**: a la altura de las patas, la silueta de frente y de espalda se toma solo con el
  gris cercano del mapa de profundidad (la pata lejana sale más oscura): `fb_sil` en
  `tortuga_rino/generar_forma.py` y `ciervo_felino/generar_forma.py` (`SOLO_CERCANAS`).
  Tortuga: 0,99 de frente y 0,93 de espalda.
- **El corte cambia en cada vista**: mira el histograma de grises de las filas de las patas y
  corta en el hueco. Tortuga: 100 en frente y espalda. Ciervo: 110 de frente y 160 de espalda
  (de espalda la pata lejana tiene un gris medio, 100-160).
- La cola cuelga entre las patas pero está detrás: se queda porque detrás del centro se usa la
  silueta de espalda, donde es clara.
- En el perfil ya se hacía (regla de patas lejanas): ahora empieza más arriba (fila 440 en la
  tortuga), que quedaban trozos del muslo lejano bajo la barriga.
- No hace falta pedir a la IA de imágenes que quite las patas lejanas: rompería el acuerdo
  entre vistas. Ayuda pedir que en el perfil las patas cercanas y lejanas no se tapen.

## Tronco con muñones desde 5 vistas sin profundidad (`tronco/`)

- La hoja traía frente, costado, otro costado, espalda y arriba; la espalda y el otro costado
  eran el **espejo exacto** del frente y del costado (compruébalo comparando las siluetas):
  solo hay dos siluetas independientes.
- Cuerpo: un anillo elíptico por altura (ancho y centro en x del frente, en y del costado);
  el borde del tronco es la mediana móvil del borde (61 filas), así los muñones no lo ensanchan.
- Muñones: lo que sobresale de esa mediana, como conos con grosor, largo e inclinación de la
  foto. El grosor se mide donde empieza a sobresalir (> 1,5 px), no solo en la punta (salían
  finos). Uno del frente y otro del costado a la misma altura son el mismo, en diagonal.
- Tapas con el disco de madera de la vista de arriba (une los anillos con un cierre antes de
  medirlo: las líneas oscuras lo partían) y en materiales aparte, para que la vista de arriba
  no pinte los muñones.
- 13.330 triángulos, 0,72 MB. Escala supuesta (2,5 m): la hoja no trae medidas.
- **Costuras a 45 grados** (dos fotos distintas mezcladas): `tronco/corteza.py` desenrolla la
  corteza en una sola imagen (u = ángulo del anillo, v = altura) y la pone con UV propias
  (`ShaderNodeTexImage`, como el pino). Cada foto da su cuarto con el aplastamiento corregido
  (el punto del anillo se busca con el borde y centro de su fila), el tono se iguala (media y
  contraste del centro de cada foto) y la costura va por las grietas: en cada fila, entre 25 y
  65 grados, donde las dos fotos se parecen y la corteza es oscura, con una línea continua
  (programación dinámica) y fundido de 3 px. Rellena antes el fondo blanco con el color más
  cercano (salía una mancha blanca junto a un muñón). La columna de la vuelta se repite con
  u = 1 y las normales vienen del tronco cerrado.
- La exportación guarda esa textura como PNG (1 MB): `scripts/png_a_jpg_glb.py` la pasa a JPEG.

## Toyota Auris 2007 negro desde una foto (`coche_auris/generar_e150.py`)

- Carrocería de coche: un "loft" de secciones a lo largo del coche (suelo, costado, costado
  de cristal, techo con corona), con las líneas de techo, suelo, cintura y anchura en planta
  como curvas PCHIP con medidas reales. Estaciones repartidas por longitud de curva (más en
  morro y zaga) y anillo cerrado en un punto en las puntas.
- Pasos de rueda: se quitan las caras dentro del círculo y los vértices del borde se llevan
  al círculo (arriba en radial, abajo en horizontal: si no, salen picos bajo el parachoques);
  forro negro detrás.
- Faros, pilotos, rejillas, matrículas y cristales delantero y trasero: piezas finas pegadas
  a la superficie (5–8 mm por fuera), dibujadas en (u, z) con u = distancia sobre la
  carrocería desde el centro. El contorno a cada altura se saca con
  `trimesh.intersections.mesh_plane` (cortar la estación más cercana da escalones y la
  pintura asoma en rayas). Normales propias de cada pieza, no las de la carrocería.
- No pongas piezas pegadas donde la superficie se acuesta (borde del capó): el corte
  horizontal se arruga. El frontal del coche tiene que ser casi vertical hasta el capó.
- Pintar zonas sobre los triángulos de la carrocería deja bordes dentados; sirve solo para
  bordes que siguen la malla (ventanillas laterales, juntas de puertas).
- `repaso-personaje/scripts/ver_coche.cjs`: vistas con elevación y zoom según la medida
  mayor (`az,alt,zoom,elev`), para objetos alargados.

## Soldado: hoja de 7 vistas con albedo, profundidad, rugosidad, metálico y normales (`soldado/`)

- Hoja de 2576 x 644 con los mismos ejes que la del robot alado (CX 258, CB 1269): frente,
  espada, perfil izquierdo (mira a la izquierda), perfil derecho (mira a la derecha), espalda,
  cenital y dos perfiles con un brazo levantado, **los dos mirando a la derecha** (uno con el
  brazo hacia atrás y otro hacia delante). El costado izquierdo del tronco usa el espejo del
  primero: vista "x" lado +1 con `h = -(px - centro) * E`.
- Centros medidos con el truco del espejo: CX y CB por la silueta reflejada del frente; los
  perfiles con brazo levantado contra el perfil derecho solo en las filas 230–470 (y quitando
  la espada que cae dentro de sus columnas).
- Generador del robot sin alas (`generar_relieve.py`) + espada y puño del esqueleto guerrero.
  `preparar_texturas.py` hace el atlas de cada mapa recortando las mismas columnas (filas
  20–630) y cambia el contorno de tinta (2 px) por el color de dentro.
- **Cabeza aparte** ("SO_Cabeza", filas hasta la barbilla) con los perfiles normales: con los
  perfiles de brazo levantado la cabeza no está en el mismo sitio y salían manchas de piel en
  el pelo y un hueco oscuro en la nariz (sus caras de canto cogían el pelo).
- Rugosidad: la del mapa deja la armadura como un espejo con RoomEnvironment; se sube el mínimo
  (`90 + 0,65·G`) para un acero satinado.
- **Albedo frente a imagen real**: el albedo es lo correcto para iluminar (no lleva luces
  pintadas), pero este albedo es plano y claro: la armadura sale blanquecina. Con la imagen real
  sale más parecida a la hoja (sombras y filos pintados). Se entregan las dos.
- Las normales de la hoja no se usan: cada vista las da respecto a su cámara y la app proyecta
  la foto por vistas (no hay espacio tangente común); la forma ya sale de la profundidad.
- Siluetas: frente 0,967, perfil 0,929, espalda 0,947 a la primera. 46 k triángulos, 1,7 MB
  quieto y 2,2 MB animado (11 animaciones; la espada va rígida con la mano).
- **Pies mal (corregido)**: con el relieve de frente los escarpes salían como un bloque cuadrado
  de la puntera al talón, con dientes de sierra y sin punta. Arreglo: **espinilla y pie aparte**
  ("SO_Pie_D", "SO_Pie_I", desde bajo la rodilla, fila 503; el tronco llega a la 512) como
  relieve en el plano **Y-Z del perfil** (`relieve(..., pie=True)`: columna del perfil -> Y, los
  valores son X). En cada fila el ancho sale del frente y la planta es una superelipse entre
  talón y puntera (exponente 2,6 hacia el talón, 1,7 hacia la puntera, más afilada), con el canto
  de arriba redondeado y la suela plana. Material con los perfiles normales (no los de brazo
  levantado).
- **En el perfil se ven los dos pies** (el de atrás asoma por encima del de delante): juntarlos
  da una puntera alta y vertical. El pie cercano es claro en la profundidad (~170) y el lejano
  oscuro (~90): umbral 125. Cada pierna sale de su perfil (la izquierda del perfil izquierdo,
  volteado a columnas del derecho). La silueta de perfil baja un poco (0,929 -> 0,923) porque la
  hoja cuenta también el pie de atrás; a la vista se parece mucho más.

## Soldado 2: hoja de 4096 x 1024 con fondo transparente (`soldado2/`)

- Mismo soldado en una hoja más grande (cada figura 915 px de alto en vez de ~580): color de la
  imagen, profundidad, rugosidad y metálico, **sin albedo ni normales**. Los mapas traen de fondo
  una textura de piedra: **la silueta sale de la transparencia** (alfa > 128), no de la
  profundidad. Las cuatro imágenes coinciden al píxel (IoU 0,99 entre sus alfas).
- Los dos perfiles con brazo levantado miran ahora **uno a cada lado** (izquierdo con el brazo
  izquierdo delante, derecho con el derecho): ya no hace falta el espejo. Centros sacados
  encajando su silueta de piernas (filas 650–990) con el perfil normal (IoU 0,98–0,99), y la
  suma CYD + CYI por el espejo del perfil izquierdo sobre el derecho.
- Todos los parámetros en píxeles del generador del soldado se escalaron ×1,58 (filtros, radios,
  FINO, R, solapes) y la rejilla pasa a 4 px (8 mm, algo más fina que los 3 px = 9,6 mm del
  primero). Los índices de columnas espejo hay que redondearlos a entero (CX y CB con ,5).
- Resultado a la primera: siluetas 0,959 / 0,919 / 0,939, 63 k triángulos, 2,7 MB quieto y
  3,4 MB animado. La cara, los grabados y los filos dorados salen mucho más nítidos; la textura
  pesa más (atlas de 2287 x 940).
- **Cortes en sierra (por qué)**: `color_map_views` da a cada triángulo UNA vista según su
  normal. Donde la superficie gira, vecinos cogen vistas distintas: frontera en escalera de la
  rejilla, islas sueltas (bultos que miran a otro lado) y franjas en costados casi verticales; y
  las dos fotos nunca casan en la línea. `repaso-personaje/scripts/vistas_por_foto.cjs` pinta cada
  triángulo del color de su vista (ver `soldado2/soldado2_por_que_cortes.jpg`).
- **Arreglo: mezclar las vistas** (`scripts/mezclar_vistas.py`), sin tocar la app: xatlas
  despliega la malla, cada texel se proyecta en todas las vistas y se mezcla con peso
  `peso·max(0,n·d)^4·visible·lejos_del_contorno`. La visibilidad es un z-buffer de la propia malla
  por vista (mínimo en 5×5 px y 1,5 cm de margen): el costado tapado por el brazo en el perfil no
  coge el brazo. Los perfiles con brazo levantado llevan `sin_brazos` (en esas fotos el brazo no
  cuelga: no lo pintan ni lo usan para tapar; brazos = piezas sueltas con el centro a > 0,2 m del
  eje). La espada solo con su vista (se reconoce por sus UV viejas). Lo que ninguna vista ve (un
  25 %: cantos del relieve, caras interiores de brazos y piernas) toma el color de la superficie
  vista más cercana en 3D. 20 s por GLB; atlas de 2048 px: 3,6 MB quieto y 4,7 MB animado.
- La imagen realista que manda el usuario (2576 x 644) es la misma hoja que la de 4096 (encaja al
  escalar ×1,59): sirve de color alternativo con la misma forma y los mismos mapas.
- **Línea al lado de la barbilla (arreglado; ahora se hace mejor con la costura sin pared, ver "Elfo mago")**: el corte de la cabeza (fila 205) pasaba por
  encima de la punta de la barbilla (que baja hasta la fila 214), así que esa punta quedaba en el
  relieve del tronco, plana y adelantada, como un escalón. Arreglo en `generar_relieve.py`: la
  zona de piel unida a la cara por debajo del corte (color de piel, componente conexa que pasa por
  el centro de la fila del corte, +3 px de margen) pasa entera a la cabeza y sale del tronco.
  **En cada personaje con cabeza aparte, mirar dónde acaba de verdad la barbilla en la hoja antes
  de fijar la fila del corte.**
- **Brazo suelto del antebrazo (arreglado)**: el hueso del brazo del "Animar" estaba en
  (±0,185; 1,46) y la pieza del brazo empieza en 1,23 (bajo la hombrera): giraba desde 22 cm
  más arriba y se despegaba (en T salía separado del hombro; en reposo el antebrazo parecía
  suelto). `mover_huesos.py animado.glb salida.glb RightArm=-0.293,1.215,-0.001
  LeftArm=0.288,1.215,-0.008` (centro de los vértices más altos de cada pieza, 1 cm por debajo).
  Hay que repetirlo **cada vez que se exporta** el animado, antes de `mezclar_vistas.py`.
- Picos de la hombrera junto al cuello pintados de piel: los perfiles ven ahí la cara (en el
  dibujo de perfil la hombrera no llega tan arriba). `mezclar_vistas.py` admite ahora en cada
  vista `"fuera": [[|X| mín, |X| máx, fila mín, fila máx]]`; en los perfiles del soldado 2,
  `[[0.15, 9, 180, 240]]`. Ejemplo: `soldado2/soldado2_barbilla_brazos.jpg`.
- **Dos ojos y dos cejas en cada lado** (mezcla de vistas): el perfil dibuja su ojo, su ceja y su
  boca unos centímetros detrás de donde el frente pone los suyos, y en la mejilla se mezclaban los
  dos. Arreglo: en los perfiles, `"fuera_y": [[-0.08, 104, 180, 0.04, 12]]` (no pintan por
  delante de Y = -0,08 m, con entrada gradual de 4 cm hacia atrás y 12 filas arriba y abajo),
  solo en la franja de ojos y cejas. Medido en la hoja: la piel del perfil va de Y -0,13 (nariz)
  a 0 (oreja); el ojo cae hacia -0,11. Si se quita el perfil de toda la mejilla, en la imagen
  realista sale una banda oscura (el frente tiene los lados de la cara en sombra): por eso solo
  la franja de los ojos. Ejemplo: `soldado2/soldado2_cara_ojos.jpg`.
- **Manos rehechas y espada como en Armaduras-glb** (`soldado2/soldado2_manos_espada.jpg`): las
  manos del relieve eran planas (la izquierda, un recorte de la hoja; la derecha, un puño que
  agarraba la espada colgando). Ahora son piezas 3D del script (`cabecera_soldado2.py`:
  `mano_cerrada` con muñequera, dorso, cuatro dedos en arco alrededor de la empuñadura y pulgar;
  `mano_abierta` con tres falanges por dedo) y la mano plana se corta de la hoja
  (`generar_relieve.py`, `cuerpo[556:665, 560:640] = False`). El motor no entiende listas por
  comprensión ni `**`: hay que escribir los bucles y usar `math.pow`.
- **Cómo comparar con la armadura de verdad**: `PIEZAS=piezas/weapon/1.glb node
  vistas_animacion.cjs biker.glb salida.png "idle:0.5;normal_slash:0.3" 70` cuelga la espada de su
  hueso (`Wrist_R`; hoja hacia +Z local, guarda en X, plano hacia el codo, empuñadura en
  (0,04; -0,07; 0)). Ojo: el `ref.glb` viejo era el soldado, no la armadura; mirar siempre la
  referencia real. En reposo la espada de la armadura apunta al frente; en `normal_slash`, arriba.
- **Llevar la espada igual**: `IGUALAR=1 PREFIJO=armadura_ pasar_animaciones.py personaje.glb
  biker.glb salida.glb 1` imprime el giro de reposo de lo que lleva cada mano. Con él se sacan los
  ejes de la mano (`MD_EX/EY/EZ`) y el giro de la espada (`ESP_M`, alrededor de la empuñadura
  `C0 -> ESP_C1`) en el script. Hay que mover antes los huesos con `mover_huesos.py` (también
  `RightHand`/`LeftHand` a la muñeca), porque el giro depende del codo: con el codo viejo salía 5°
  distinto. Orden: exportar quieto, exportar animado, `mover_huesos`, `IGUALAR`, mezclar.
- **Espada girada y mezcla de vistas**: la app proyecta por posición, así que la espada girada
  sale con la vista equivocada y sus UV viejas ya no la delatan (solo 971 de 8318 triángulos).
  `mezclar_vistas.py` con `"deshacer"` reconoce ahora la espada por piezas: devuelve cada pieza a
  su sitio de la hoja y es espada si el 90 % cae en la silueta de la vista de la espada y a menos
  de 3 cm de su plano (`"grosor"`). Sin esto la hoja salía marrón (color del guante más cercano).
- **Datos sobrantes**: con `conservar=1` y PREFIJO, las animaciones viejas se quitan de la lista
  pero no del buffer (+0,8 MB). `scripts/compactar_glb.py entrada.glb salida.glb` los quita y
  conserva `EXT_materials_bump` (`gltf-transform prune` lo pierde).
- La caja que centra el esqueleto del "Animar" (`animateQuadruped.ts`) se mide ahora sin las
  armas: la espada hacia delante movía el centro y el esqueleto quedaba 30 cm detrás del cuerpo.
- **Dos brazos en cada lado (costado del torso con el brazo dibujado)** (`soldado2/soldado2_costado_pose_t.jpg`):
  la regla de pintar el costado con los perfiles de brazos alzados (pose T) existía en
  `repaso-personaje`, pero la mezcla no la cumplía por dos motivos:
  1. El perfil con el brazo colgando seguía pintando el costado allí donde el brazo 3D no lo tapa
     (el brazo 3D no cae justo donde el dibujado). Ahora cada perfil de brazo colgando lleva
     `"cuerpo_fuera": [[285, 660, -0.14, 0.26, 8]]` (filas de la hoja donde están el brazo y la
     mano dibujados, franja en Y y 8 filas de fundido): ahí solo pinta los brazos, y el cuerpo lo
     pintan `t_der`/`t_izq`, frente y espalda.
  2. Las placas de la cadera son piezas sueltas con el centro a 0,20–0,21 m del eje y contaban como
     brazo (`x_min` 0,2): el perfil les pintaba la mano colgando. Con `"brazos": {"x_min": 0.225}`
     ya son cuerpo (los brazos de verdad están a 0,24 m o más; las hombreras, a 0,32, siguen como
     brazo y las pinta el perfil, que es donde están dibujadas).
  Para ver qué foto pinta cada zona: `COLOR_VISTA=1 mezclar_vistas.py ...` (un color por vista) y
  un render quitando las piezas `SO_Brazo*`; `ZONA=z_min,z_max` imprime los pesos vista a vista.
  Antes de fijar `x_min`, listar los centros de las piezas sueltas del cuerpo.
- **Tela que se mueve como tela** (`scripts/tela_huesos.py`, ejemplo `soldado2/tela.json`,
  `soldado2/soldado2_tela.gif`): el paño de la entrepierna iba pegado a los muslos (40 % a cada
  uno) y se estiraba como goma entre las piernas. El programa añade cadenas de huesos que cuelgan
  de Hips, pasa a ellas los vértices del paño (con fundido arriba y a los lados) y simula cada
  animación (partículas con gravedad, inercia, muelle hacia su sitio, choque con los muslos, límite
  de giro y un plano que no deja meterse en el cuerpo). Graba los giros como pistas de la
  animación: el GLB lo lleva dentro. Tarda unos 2 minutos para 61 animaciones.
  Lo que se aprendió ajustándolo:
  - **No colgar el paño del cinturón**: por encima de la entrepierna va pegado a la cadera, y si
    gira desde ahí estira la falda de los lados en picos. Colgarlo desde donde queda suelto (0,80).
  - **Bajo la entrepierna, solo el paño suelto** (`"recorte": [[0.62, 0.068]]`): con el fundido en
    x entraban las caras interiores de los muslos y en la patada salían picos largos.
  - **Choque solo con el centro** (`"ancho": 0.04`) y **límite de giro** (`"angulo_max"` 35–45°):
    si el muslo coge el paño entero, al subir la rodilla lo pone horizontal.
  - Hacerlo **al final** (después de `mezclar_vistas.py`): la mezcla conserva pesos y animaciones,
    pero si se rehace desde el animado sin tela hay que volver a pasar `tela_huesos.py`.
  - Para verlo: `SEGUIR=1 vistas_animacion.cjs` (la cámara sigue la cadera) y **como mucho unos 10
    fotogramas por llamada**: con 20 en fila (12 000 px) el lienzo pasa del máximo del navegador y
    los fotogramas salen descuadrados.
- **Articulaciones en su sitio** (`soldado2/soldado2_articulaciones.jpg`, `soldado2_hombros.jpg`):
  el usuario pidió ver dónde estaban. Con `ver_huesos.cjs` se vio que el hombro estaba en la
  axila (y = 1,215; se había puesto "en lo alto de la pieza del brazo", que empieza ahí), las
  ingles, rodillas y tobillos 3–5 cm hacia fuera y la rodilla 3 cm baja. Se midieron en la malla:
  bola del hombro bajo la hombrera (±0,25; 1,42), centro de la pierna ±0,145–0,15, rodillera en
  0,53, centro de la bota (±0,178; 0,10; −0,04). `mover_huesos.py` los puso ahí.
  - Al subir el hombro, la hombrera tenía que seguir al brazo (iba 73 % a la clavícula): con
    `repartir_pesos.py` pasó a RightArm por alturas (arriba 45 %, abajo 100 %).
  - **Primer intento con hueco**: en pose T se abría un agujero bajo la hombrera porque la parte
    del cuerpo que queda debajo (el casco del torso llega hasta x = −0,37) seguía en la clavícula.
    Se arregló repartiéndola **por x** (`"eje": "x"`) con fundido: igual que antes en x = −0,20 y
    todo brazo desde −0,27. Sin costura en TPose ni con el brazo en alto, a 0° y a 50°.
  - Después: volver a pasar las animaciones (`IGUALAR=1`), la mezcla y la tela, en ese orden. La
    tela usa las cápsulas de los huesos de la pierna, así que también se rehace.
- **Pasado a la app** ("Animar" humanoide, `computeHumanoidRig` y `pegarAlBrazo` en
  `animateQuadruped.ts`). Hombro: se sube desde la cadera buscando el hueco entre tronco y brazo;
  donde se cierra está la axila. y = 0,35·axila + 0,65·(lo más alto sobre la columna del brazo),
  y x = mitad entre el borde del tronco y el centro del brazo. Codo, rodilla y tobillo: centro de
  los vértices de ese lado en su franja de altura (rodilla a 0,285 H, tobillo a 0,055 H). Con los
  brazos aparte, el cuerpo por fuera del tronco y por encima de la axila pasa al brazo con
  fundido (por encima del hombro, repartido con la clavícula). Soldado 2 desde la app: hombro
  (±0,245; 1,424), rodilla (0,158; 0,527), tobillo (0,182; 0,102); sin huecos en TPose ni en
  victory. Probado también con el esqueleto arquero (igual o mejor) y el orco guerrero.
- **Orco guerrero**: el mango del hacha ("Or_Mango") no contaba como arma y medía las piernas
  0,66 m de ancho. Con eso, los antebrazos y brazaletes (que cuelgan junto al muslo) iban pegados
  a la pierna y en TPose se quedaban abajo. Ahora "mango|empuñadura|hilt" son armas, y lo que
  queda por fuera de las piernas, por encima de 0,3 H, pasa del peso de la pierna al hueso del
  brazo más cercano.

## Soldado: versión principal

- El usuario eligió como principal la versión con el color de la **imagen realista**:
  `soldado/soldado.py|.glb|_animado.glb` (atlas `soldado_foto_atlas`). La del albedo queda como
  `soldado_albedo.*`. `escribir_script.py` genera las dos.
- Los dos animados llevan los huesos del brazo movidos a lo alto de su pieza (`mover_huesos.py
  ... RightArm=-0.285,1.205,-0.036 LeftArm=0.283,1.207,-0.025`), como el Soldado 2.

## Elfo mago (`elfo_mago/`, diciembre)

Hecho de punta a punta con la skill `acabado-personaje`. Hoja de 4096 x 1024 con fondo
transparente (color, profundidad, gris como rugosidad y metálico) y bastón dibujado aparte.
- **Bastón en vez de espada**: mismo montaje que la espada del soldado 2 (puño `mano_cerrada`,
  giro `ESP_M` sacado de `IGUALAR`), pero 40° hacia arriba desde la dirección de la hoja y con el
  cristal al frente: columnas de `ESP_M` = [EY2, -EX, D], con D = cos40·EZ + sin40·EY y
  EY2 = cos40·EY - sin40·EZ. Bastón redondo: grosor `sqrt(d(2W-d))` en el relieve.
- `preparar_texturas.py` borra de la hoja los bastones dibujados junto a las vistas en pose T
  (si no, los costados del cuerpo cogen trozos de bastón): hojas `*_limpia.png`.
- **El "Animar" de la app recentra el modelo con la caja** y un arma larga la mueve: el elfo
  animado quedó 6 cm hacia delante (z +0,0595) respecto al quieto. `mezclar_vistas.py` proyectaba
  la textura 6 cm corrida y no encontraba el bastón (0 triángulos). Ahora admite
  `DESFASE=dx,dy,dz` (resta del animado lo que lo movió la app; se saca comparando las cajas de
  los dos GLB). **Mírala siempre antes de mezclar el animado**: si "triángulos de espada" no es
  igual en el quieto y en el animado, falta el desfase.
- **Túnica larga y tela**: solo el faldón de delante (±0,10 m) como tela. El panel ancho de la
  espalda como tela estiraba el bajo de la túnica en una lámina plana al dar patadas o correr
  (el borde de abajo une la cara de delante y la de detrás del relieve, y los lados siguen a las
  piernas): se probó con ±0,19, ±0,15 y ±0,07 m y en todos salía. Se deja siguiendo a las piernas.
- Queda: las paredes del relieve entre el abrigo abierto y las piernas salen con rayas doradas
  estiradas vistas de lado (propio del relieve).
- **Dos orejas por lado (arreglado)**: las orejas puntiagudas salían en el frente como aletas
  planas, a la profundidad del frente, y los perfiles las dibujan 6–9 cm más atrás, encima del
  pelo: se veía la oreja 3D y otra pintada en el pelo. Arreglo en `generar_relieve.py`: la piel
  de las orejas que sobresale del pelo en el frente se quita de la cabeza, y cada oreja se hace
  aparte (`OREJA_I_*`, `OREJA_D_*`; `malla("EL_Oreja_I", ...)`): una placa de 5 mm con la silueta
  de su perfil (Y = columna del perfil, z = fila), abierta hacia fuera con x = 0,10 m en la base
  (dentro del pelo) y 0,16 m en la punta (lo que mide en el frente). Rejilla de 1 px y el contorno
  suavizado (si no, sale en escalera). El perfil la tapa y ya no pinta el pelo de detrás.
  Ejemplo: `elfo_mago/elfo_mago_orejas_antes_ahora.jpg`. **Vale para cualquier oreja, cuerno o
  pieza que sobresalga del frente y vaya hacia atrás en el perfil.**
- **Línea alrededor de la cabeza a la altura de la barbilla (arreglado; hacerlo SIEMPRE)**: la
  pieza de la cabeza y la del cuerpo se tocan en la fila del corte (205), y `relieve()` cerraba
  el borde de cada una con una pared entre la cara de delante y la de detrás. Al suavizar las
  normales, la última fila de cada pieza cogía la normal de la pared (hacia abajo / hacia
  arriba) y salía una raya oscura que daba la vuelta a la cabeza, muy visible en el pelo de la
  nuca. Además, el arreglo de la barbilla del soldado 2 (pasar la barbilla a la cabeza) hacía
  bajar la cabeza en el centro y dejaba un escalón en la nuca. Arreglo: corte recto
  (`SIN_MENTON = True`) y `relieve(..., costura=COSTURA_CUELLO)`, que no pone pared entre los
  nodos que tienen las dos piezas. Las dos superficies siguen una en la otra (misma profundidad,
  mismo peso al animar) y la barbilla sale bien aunque quede en el cuerpo, porque ya no hay
  pared que la aplaste. Probado en victory, run, normal_slash, crouch y jump: sin huecos.
  Imagen: `elfo_mago/elfo_mago_linea_cuello_antes_ahora.jpg`. Solo vale para costuras entre
  piezas que no se separan al animar (cabeza/cuerpo); en brazos o piernas aparte se vería el hueco.
- **Oro y armadura sin brillo (arreglado)**: la hoja del elfo trae "gris.png", que es el dibujo en
  blanco y negro, no un mapa de rugosidad. Usado como rugosidad (90 + 0,65·gris) daba oro 0,69
  (casi mate) y tela azul 0,58 (más brillante que el oro). Ahora `hacer_rugosidad()` en
  `elfo_mago/preparar_texturas.py` la saca del mapa metálico y del color: metal pulido 0,22-0,40
  (más rugoso en las líneas oscuras), gemas 0,12, piel 0,55, cuero 0,65, tela blanca y pelo 0,75,
  tela de color 0,85. La plata del pecho y las hombreras da reflejos y las gemas brillan.
  Imagen: `elfo_mago/elfo_mago_brillo_antes_ahora.jpg`. Para ver el brillo hace falta luz de
  entorno (el visor y los scripts de captura usan `RoomEnvironment`).

## Puente de piedra (escenario desde hoja de 6 vistas con profundidad) — `puente/`

- Para un **escenario o edificio** (no un personaje) con lateral, extremos, planta y vista de abajo
  no hace falta relieve ni la app: `puente/construir_puente.py` talla un bloque de vóxeles con las
  **siluetas** (lateral = arcos y huecos de la balaustrada; extremo = paso bajo la torre; planta =
  tajamares) como distancia con signo, rebaja la parte de arriba con la **profundidad de la planta**
  y saca la malla con marching cubes + `fast_simplification` (~90 k triángulos). 10 s.
- Las vistas de la hoja **no tienen la misma proporción entre sí** (el tablero mide 208 px en la
  planta y 221 en el extremo; los tajamares 346 y 292): se casan por tramos, no con una escala.
- La profundidad de 8 bits es ruidosa (el adoquinado da ±18 px de altura) y la de la planta no
  sigue la subida del puente: la calzada se hace **paralela al pasamanos del lateral** (42 px por
  debajo), no con la profundidad.
- `puente/texturizar_puente.py`: atlas con xatlas y 6 vistas mezcladas (coseno³ + z-buffer con
  puntos de la malla). Lo que ninguna vista ve (cara interior de los pretiles, paredes del paso)
  coge la vista que mejor le da aunque esté tapada: la piedra de ese sitio por fuera. Aristas vivas
  con `trimesh.graph.smooth_shade(angle=38°)`.
- Lo que cuelga en el aire (faroles) no sale tallando: se modela aparte y se **tapa su dibujo** en
  las vistas donde está pegado a una pared (extremos) y en la planta (si no, sale pintado en la
  pared y como mancha azul en el suelo). Cristales azules de la hoja → textura emisiva.
- `puente/ver_puente.cjs` fotografía un GLB quieto desde varios ángulos ("az:el:zoom").

## Hombrera del león (pieza de armadura desde hoja de 6 vistas + normales) — `hombrera/`

- Misma técnica que el puente, pero la pieza es redondeada y hueca:
  `hombrera/construir_hombrera.py` añade la **profundidad de frente, espalda y lado** (la superficie
  no puede estar más cerca de quien mira que lo que dice) y el **hueco con pared de grosor fijo**
  (14 px) en la planta oscura de la vista de abajo. Hacer el hueco con la profundidad de abajo
  atravesaba las paredes.
- Calibración de la profundidad por fila: lo más cercano de la fila va al borde que da la silueta de
  la otra vista, y el contorno de la vista a media profundidad. **Suavizar los anclajes a lo alto**
  (si no, franjas) y **limitar lo que rebaja** (35 % del fondo; 18 % el lado, que es el más
  incoherente). Profundidad muy suavizada (gaussiana 4): la forma grande sale de ahí y el detalle,
  de las normales.
- **Mapa de normales** (`texturizar_hombrera.py`): la normal de cada vista (R derecha, G arriba,
  B hacia quien mira) se pasa al mundo, se mezcla como el color y se pasa al espacio tangente de la
  malla (+X = +u, +Y = -v, convención glTF; three.js lo lee bien sin atributo TANGENT). Da el relieve
  del león y de las runas sin triángulos.
- **Elegir la foto con las normales de una copia muy alisada** (Taubin 60 vueltas): con las de la
  malla con bultos cada trocito cogía una foto distinta (parches y dos leones a tres cuartos).
  `P = 6` y el lateral no pinta la zona delantera del león (como `fuera_y` en las caras).
- Límites vistos: la 3.ª vista de la hoja era el frente en espejo, no el otro lado (se usa el lado
  en espejo) y la planta está dibujada medio de frente (pinta el león arriba: peso 0,5). De frente
  y de espalda queda muy bien; los costados, peor.
- **Por relieve** (`hombrera/construir_relieve.py`, como los personajes): silueta del frente +
  profundidad del frente delante y de la espalda (en espejo) detrás; el lateral solo da el grosor
  y el centro de cada altura. Bordes redondeados: media pieza ≤ 1,3 × su distancia al contorno.
  Sale **mejor de frente y de espalda** (cuernos finos y separados, contorno limpio, sin bultos);
  los costados, parecidos. Maciza: el hueco con pared fija agujereaba las láminas, más finas en
  relieve, y desde abajo ya se ve el hueco pintado. Para piezas que se ven sobre todo desde fuera,
  mejor por relieve; tallar con siluetas, para cosas de bloque (puentes, torres).

## Caballero con la hombrera del león (diciembre)

- Para poner una pieza hecha desde hoja (la hombrera) en un personaje de Armaduras-glb:
  `hombrera/componer_caballero.cjs` (con vite en marcha). Carga `biker.glb` (cuerpo, esqueleto
  y 50 animaciones, mallas rígidas colgadas de los huesos, sin piel), cuelga las piezas del
  catálogo del hueso con el nombre del padre de cada malla, como la app de Armaduras, y añade
  la hombrera con `attach` al hueso `UpperArm_L` y en espejo (geometría con z invertida y
  triángulos dados la vuelta) a `UpperArm_R`. Exporta con GLTFExporter y las animaciones.
- Orientación: la cara de la hoja ("frente", +z de la pieza) mira hacia fuera (±x); el lado de
  la hoja queda hacia delante. Se inclina un 60 % de lo que baja el brazo en reposo (INCL).
- Tamaño bueno con el set Soberano: ESCALA 0,9 (≈ 28 × 41 × 26 cm), POS 0,11,0,04,0. Con
  menos tamaño queda dentro de la coraza (la del Soberano llega a x ±0,23).
- Elige una coraza sin mallas en `UpperArm_*` (la 22 del Soberano), si no, se pisan.
- GLTFExporter duplica imágenes y pasa la geometría cuantizada a float: junta las repetidas con
  `hombrera/quitar_imagenes_repetidas.py` (14 → 12,4 MB).

## Peto del león y humano MakeHuman (diciembre)

- Humano MakeHuman sin el CLI de Python (no tiene playwright de Python): `peto/hacer_humano.cjs`
  llama a `window.salon3d.createHuman(params)` y a `exportGLB({preset:'completo'})`. Usa
  `rigType: 'salon'` (19 huesos sin giro en reposo y 11 animaciones): así se le pueden pasar las 50
  de Armaduras con `IGUALAR=1 PREFIJO=armadura_ pasar_animaciones.py humano.glb biker.glb sal.glb 1`.
  El rig `mixamo` sale sin animaciones y `pasar_animaciones.py` no lo entiende.
- Peto por relieve (`peto/construir_peto.py`): como la hombrera, pero el lateral de esta hoja mira a
  la izquierda (delante = izquierda) y su agujero de la sisa se vacía AXILA px desde el costado.
  Con `CAP` 2,2 el tronco sale lleno en los costados (con 1,3 salía como una lente y el pecho del
  humano lo atravesaba).
- Textura: los laterales no pintan la zona del león del pecho (salía un segundo león de perfil) y el
  interior de las sisas va oscuro, como forro.
- Vestir (`peto/vestir_humano.cjs`): el peto va con piel; cada vértice copia los pesos del vértice
  del cuerpo más cercano, solo de Hips, Spine, Chest, Neck y hombros: se dobla con la cintura sin
  estirarse con los brazos. Escala buena para el atleta de 1,98 m: ancho 1,2, alto 1,067, fondo
  1,12 sobre el GLB del peto (hecho a 0,00075 m/px), abajo en y 1,09. Hombreras rígidas en
  LeftArm/RightArm: 0,92, 3 cm fuera, 5,5 cm arriba.

## Guantelete del león (diciembre)

- `guantelete/construir_guantelete.py` y `texturizar_guantelete.py`: copias del peto. El grosor sale
  del lateral del meñique (el del pulgar lleva el ala delante y engordaba el puño); ese lateral
  del pulgar se alinea por el borde de la palma. La hoja es de la mano DERECHA (dorso al frente,
  pulgar a la derecha de la imagen); la izquierda es la misma en espejo.
- La muñeca está donde empieza el cuero de la palma en la vista de la palma (fila 510), no en la
  banda de runas del dorso: con la fila 620 salía el doble de grande.
- En `peto/vestir_humano.cjs` (5.º argumento): con piel de antebrazo y mano. Se orienta midiendo
  la mano del humano EN LA POSE DE UNIÓN de la piel (de `boneInverses`, no la pose actual):
  dedos = de la muñeca al centro de la mano, dorso = perpendicular a la palma hacia fuera.
  La mano desnuda se quita (triángulos con más de 0,5 de peso de la mano): sus dedos asomaban.
- `guantelete/reducir_texturas.py` baja las imágenes a 1024 px (19,8 → 14,1 MB el personaje entero).

## Personaje de Armaduras-glb con solo la cota y las piezas del león (`cota/`)

- **Sacar un personaje "desnudo con cota" de Armaduras-glb**: `cota/exportar_cota.cjs` abre el
  Wardrobe Studio (`public/assets/aistudio/Parametric_Character_Outfitter___Wardrobe_Studio__10__fc55dc6c.html`
  de la rama más reciente de Armaduras-glb) sirviéndolo desde el propio node, sin vite. Pone todas
  las ranuras en su botón 0 («Sin …»), el arma con `#btn-unequip-weapon` (en `#slot-weapon` el
  botón 0 es una espada, no «Sin arma»), la capa interna (`#slot-underlayer`) en el índice pedido
  (2 = Cota de Malla Europea 4 en 1; 6, 8 y 9 son otras cotas) y exporta con «GLB ligero»
  (`#btn-export-light-char-glb`, 50 animaciones). `CUERPO=hombre` (`#human-archetype-select`) y
  `PELO=corto_guerrero` (`#hair-cut-buttons`): si no, el estudio sale al azar (salió una mujer de
  melena).
- **Piezas rígidas** con `cota/vestir_armaduras.cjs`: peto en `Torso`, hombreras en `UpperArm_L/R`
  y guanteletes en `Wrist_L/R`, que sustituyen a las mallas de la mano (`Wrist_*`).
- El pecho del cuerpo del estudio es abultado: el peto ajustado a la caja del torso quedaba hundido
  hasta el león (solo se veía la tripa). Hace falta fondo ×1,4 de la caja del torso y 1,5 cm hacia
  delante. Medidas finales: `PETO=1.05,0.58,1.4,-0.26,0.015` (ancho y fondo, veces los del torso;
  alto, m; borde de abajo respecto a la pelvis, m; adelante, m). Hombreras `0.9,0.11,0.04,0` y
  guantelete con escala 1,37 por la mano de 0,197 m.
- Texturas a 1024 px con `guantelete/reducir_texturas.py`: de 19,8 a 14 MB.
- **La cota del estudio hincha el pecho y las piernas como un globo** (las mallas son las mismas que
  las del cuerpo desnudo, con los vértices empujados hacia fuera; con cualquier tipo de cuerpo). Para
  una cota ceñida: exporta dos veces, con la capa 0 (`sin_malla.glb`, piel) y con la 2
  (`cota_studio.glb`). Después `COTA_DE=cota_studio.glb node cota/vestir_armaduras.cjs sin_malla.glb ...`
  le pone el material de anillas a las mallas de piel de cuello, tronco, brazos y piernas y quita el
  bañador. Con el cuerpo de verdad, el peto pide fondo ×1,15 (no ×1,4).
- **Hombreras en su sitio**: `HOMBRERA=0.9,0.09,-0.03,0` (3 cm por debajo de la bola del hombro). Con
  +0,04 quedaban por encima de la línea de los hombros.
- **Musleras** (`muslera/`, hoja de 6 vistas como el peto): la pared que dibuja la hoja es muy gruesa
  (agujero de 127 px en una pieza de 480). Al vaciarla se agujereaba y, ajustada al hueco, cada
  muslera medía 50 cm de ancho, como una falda. Por eso se hace **maciza** (el muslo queda dentro y
  las bocas de arriba y abajo se pintan oscuras) y se ajusta por fuera: `HUECO=0.144,0.114` (medio
  ancho y medio fondo del cuerpo de la pieza, sin el ala) y `MUSLERA=1.25,0.85,-0.05,0,0.025`
  (1,25 veces el muslo, 85 % de cadera a rodilla, 5 cm bajo la cadera, 2,5 cm hacia fuera). Va rígida
  en `Thigh_L/R`, con el eje de la cadera a `Knee_L/R`. Es la izquierda (el ala a la derecha del
  frente); la derecha va en espejo.
- **"Las piezas quedan pequeñas"**: la armadura tiene que verse más grande que el cuerpo, no ceñida.
  Ajustarla a la medida justa del torso, del hombro o del muslo deja un caballero escuálido. Tamaños
  buenos en el hombre de 2 m del estudio (son los de por defecto de `vestir_armaduras.cjs`):
  `PETO=1.18,0.64,1.3,-0.30,0.02` (de 1,12 a 1,76 m), `HOMBRERA=1.15,0.11,-0.02,0`, guantelete
  `extra=1.2` y `MUSLERA=1.5,0.95,-0.03,0,0.05,1.6` (1,5 veces el ancho del muslo y 1,6 el fondo).
  Con un 15 % más (hombreras 1,35, musleras 1,7) ya es un armario y las musleras chocan entre las
  piernas.

## Humano MakeHuman con las manos en alto (diciembre)

- **Fallo**: el humano MakeHuman de la app iba siempre con las manos por delante y en alto
  (Reposo, Andar, Atacar, Pose A…). La malla de MakeHuman viene con el antebrazo doblado
  unos 45° hacia delante en reposo (la muñeca 20 cm por delante del codo), y los clips de la
  app suponen el brazo recto.
- **Arreglo en la app** (`src/human/humanRig.ts`, `createHumanAnimationClips`): si el antebrazo
  forma más de 12° con el brazo, cada clip le añade el giro que lo alinea con el brazo. Vale
  para todo humano nuevo hecho en la app. Los GLB antiguos (`peto/humano_makehuman.glb`, etc.)
  siguen con los clips viejos: hay que volver a sacarlos.
- La app ya exporta 61 clips (11 propios + 50 `armadura_`): no hace falta `pasar_animaciones`.
- **Vestirlo** con `peto/vestir_humano.cjs humano.glb salida.glb peto.glb hombrera.glb guantelete.glb muslera.glb`:
  - `COTA_DE=cota_studio.glb` pone la cota de malla en todo el cuerpo menos la cabeza
    (`COTA_REP`, repeticiones de la textura, 30 por defecto).
  - `PETO_CAJA=1.4,0.62,1.35,-0.02,0.02` (ancho, alto m, fondo, bajo respecto a la ingle,
    adelante) ajusta el peto a la caja del pecho.
  - Valores usados: `HOMBRERA=1.0,0.09,-0.02,0`, `GUANTE=...,0.95` (con 1.2 salen enormes) y
    `MUSLERA=1.5,0.86,0.08,0,0.05,1.6` (ya es el de `vestir_humano.cjs`). En MakeHuman la
    articulación de la cadera queda baja: con `arriba=-0,03` las musleras se veían caídas y quedaba
    un hueco de 10 cm entre el peto y ellas (el usuario lo vio). Súbelas hasta que las alas toquen
    el peto; la rodilla queda libre para una rodillera.
- **Capturas con vite**: tras arrancarlo, abre la página una vez y espera (la primera carga
  tarda más de 30 s). Nunca dos trabajos de captura a la vez: el `pkill` de uno tumba el vite
  del otro.

## La armadura tiene que rodear su parte del cuerpo: que no asome la malla (diciembre)

- **Fallo** (el usuario lo vio en el móvil): el muslo, la nalga y el costado atravesaban las
  musleras y el peto, y la cota de malla salía por encima de la pieza, con trozos de oro flotando.
  Las piezas se ajustan midiendo el cuerpo en un punto (el muslo al 35 %), pero el cuerpo es más
  gordo en otras alturas, sobre todo arriba del muslo, y las musleras subidas llegan a la nalga.
- **Regla**: cualquier pieza debe dejar su parte del cuerpo dentro. Revísalo siempre de cerca y
  desde abajo y detrás (`ver_puente.cjs` con `DIST=0.55` y elevación -35, y `vistas_animacion.cjs`
  con `ZOOM=3`), no solo de cuerpo entero.
- **Arreglo**: `python3 cota/encerrar_cuerpo.py vestido.glb salida.glb` después de vestir y compactar:
  1. Ensancha la pieza, como mucho 1,25 veces, donde el muslo o el brazo son más gordos que ella.
     Con 1,5 y mirando también la ingle, las musleras se juntaban como una falda.
  2. Mete dentro el cuerpo que aún asome, hasta 1,5 cm bajo la cara de fuera, con un 70 % como
     mínimo de su distancia al eje. Solo mueve los puntos que van al 60 % con los huesos de la
     pieza. Al peto no le cuentes la cadera, o se hunde la nalga.
  3. Pone en sombra (COLOR_0) la cara de dentro y los bordes pegados al cuerpo, que al meter el
     cuerpo se ven y tienen la textura clara y estirada.
- Queda: alguna franja clara bajo el borde del peto, que es la textura de su canto.

## Musleras como la imagen de referencia: largas, con el león sobre la rodilla (diciembre)

- El usuario pidió el león en la rodilla y mandó una imagen de referencia. En ella la muslera es larga,
  del muslo a debajo de la rodilla: arriba la banda de runas, el león justo encima de la rodilla, la gema
  sobre la rodilla y, debajo, las runas y las placas en punta tapando la rodilla y el principio de la
  espinilla. Es estrecha y va pegada a la pierna.
- Una sola pieza rígida no puede tapar la rodilla: se clavaría al doblarla. Se parte la hoja en dos con
  `python3 rodilla/hojas_rodilla.py` (corte en la fila 605, bajo la gema). Cada trozo se construye con
  `muslera/construir_muslera.py` y `texturizar_muslera.py`, que ahora aceptan otra hoja (`FOTOS`,
  `SALIDA`, `MALLA`), sin la tapa oscura (`SIN_HUECO`), sin vistas (`PESO_ARRIBA=0`…), la franja del león
  de perfil (`LEON_Z`), el nombre (`NOMBRE`) y quitar trozos sueltos (`MIN_CARAS=400`):
  - `rodilla/muslera_larga_leon.glb`, en UpLeg: `MUSLERA=1.5,0.83,-0.04,0,0.03,1.5` (de 0,98 a 0,58 m).
  - `rodilla/espinillera_leon.glb`, en Leg (8.º argumento de `vestir_humano.cjs`):
    `ESPINILLA=2.0,0.5,0.03,0,0.02,1.9` (de la rodilla a media espinilla).
- Vigila el estirado: el alto que da `largo` frente al ancho que da `holgura`. Con 1,8 veces el león
  salía alargado y con 2,1 la espinillera; por debajo de 1,4 se ve bien.
- Primero probé el león suelto como rodillera (placa delante de la rótula): quedaba pequeño y no se
  parecía a la imagen.

### Que la cota no pise ninguna pieza (cota/encerrar_cuerpo.py, 2.ª vuelta)

- **Para ver dónde asoma el cuerpo, píntalo de rosa** (material emisivo magenta en "Body") y saca vistas
  de cerca y en movimiento. Con la textura de anillas no se distingue bien de las piezas grises.
- Elegir los puntos del cuerpo **por los huesos de la pieza** dejaba fuera lo que más asoma: la nalga
  y la ingle van con la cadera (Hips), no con el muslo. Ahora se toma **cualquier punto** de esa zona
  salvo los de otras partes (la otra pierna, el tronco, la cabeza) y solo si está a menos de 8 cm
  por fuera de la pieza (`ASOMA`).
- Lo que cuelga **sobre el borde de arriba** (la nalga sobre la muslera) se mete en un cono que sale
  de ese borde, en cada columna y hasta 10 cm por encima, para que no tape la pieza.
- Al repartir el encogido a los vecinos, un punto suelto sin vecinos se iba encogiendo hasta 1/16 y
  las cuentas engañaban: la media solo cuenta si hay vecinos. Encogido limitado a 0,35.
- Se quitan los triángulos del cuerpo que quedan del todo bajo una pieza (dejando 1 franja bajo el borde).
- Hueco en la rodilla entre muslera y espinillera: sube la espinillera (`ESPINILLA=2.0,0.5,0.07,0,0.02,1.9`)
  para que solape 4 cm con la muslera.
- Lo que sigue viéndose de cota (cadera entre peto y musleras, brazo, corva) es cota al aire, no pisa
  ninguna pieza: para taparla haría falta el faldón de la imagen de referencia.

### Mapa de normales desde la hoja de normales (elfo mago)

- Si el usuario tiene la **hoja de normales** (misma disposición que la de color; R derecha, G arriba,
  B hacia quien mira), úsala: `NORMALES=fotos/normales.png` en `mezclar_vistas.py` hace un mapa de
  normales con las mismas vistas y pesos que el color. Comprueba antes que encaja con la hoja de color
  (silueta, desplazamiento 0) y el convenio (R mayor en el lado derecho de la figura, G mayor arriba).
- Solo se toma el **detalle fino** de cada vista (normal menos su versión borrosa, 6 px de la hoja) y
  se suma a la normal de la malla con `FUERZA`: la forma gruesa ya la da el relieve, y la normal
  completa de la hoja no coincide con la malla. Fuerza 1,5 se nota poco; 3 marca bien adornos, pliegues,
  pelo y cara sin estropear nada.
- Espacio tangente: el de three.js sin tangentes (derecha = hacia donde crece u, arriba = hacia donde
  DECRECE v de glTF).
- Para un GLB ya terminado (con tela, huesos movidos...) `MANTENER_UV=1`: usa sus UV, deja su color y
  solo añade el mapa. En el animado hace falta `DESFASE` (diferencia de cajas con el quieto; elfo:
  `0.0001,-0.003,0.0595`). Unos 25 s por GLB; +1 MB.
- Prueba exagerada pedida por el usuario: `FUERZA=6 SIGMA_NORMALES=12` (inclinación media 41°): pliegues
  grandes y adornos muy marcados; la cara se oscurece algo en mejillas y sienes. Sigma mayor = coge
  también el relieve mediano (pliegues), no solo el fino.

### Guerrero león (hoja de 8 vistas de 4096 px, con normales)

- Hoja de 8 paneles: frente, perfil izq (mira a la izquierda), perfil der, espalda, arriba, abajo y los
  dos perfiles con el brazo en alto (`t_izq`, `t_der`). Se usaron las 6 de lado; arriba/abajo no.
- Mismo método que el elfo (`generar_relieve.py` → cabecera + datos + final), sin bastón y con las dos
  `mano_abierta` (ejes con `ejes_mano(muñeca, punta, lado)`, datos `MANO_D`/`MANO_I` del relieve).
- **Hombreras grandes que son parte del tronco** (GL_Cuerpo): el "Animar" las dejaba en el tronco y
  en pose T se abría un ala de cota entre tronco y brazo. `guerrero_leon/hombreras_pesos.py` pasa al
  brazo lo que está a más de 0,17 m del eje y por encima de 1,20 m (fundido de 9 cm hacia fuera y
  6 cm hacia arriba; abajo 100 % brazo, arriba 35 % brazo y el resto al hombro). Va al final,
  sobre el animado ya compactado (`python3 hombreras_pesos.py animado.glb salida.glb`).
- `DESFASE` del animado: `0.0009,-0.0009,-0.0595` (la app lo centra en z).
- **Normales en la cara**: con esta hoja (detalle fuerte; fuerza 6 = 54° de media) la cara salía con
  manchas oscuras en las mejillas incluso a fuerza 2,5, y sin el mapa salía bien: en una cara pequeña
  de la hoja el "detalle" incluye la curva de la mejilla, que la malla ya tiene. Se quita con la caja
  `"normales_sin": "x0,x1,y0,y1,z0,z1"` (m del script) en la franja de la cara. Fuerza final 3,5,
  sigma 10. La espalda metálica sale algo plateada con normales (refleja más cielo); es el metal.
- **Imagen realista con otra disposición** (5 paneles: frente, 3/4, perfil, 3/4 espalda, espalda):
  `guerrero_leon/real_a_hoja.py` la pasa a la disposición de la hoja (`fotos/real_hoja.png`): escala y
  centra cada panel por la silueta y ajusta el detalle con flujo óptico (DIS de OpenCV,
  `pip install opencv-python-headless`), suavizado; el perfil izquierdo es el derecho en espejo y las
  vistas T se quedan con la hoja con el color llevado al de la foto. Luego es el 4.º argumento de
  `mezclar_vistas.py` (versiones `_real`). Las dos imágenes salían del mismo diseño: siluetas a pocos
  px y el león del peto y la cara caen en su sitio. La foto tenía 1270 px de alto contra 993: más detalle.
- **Oro brillante**: `scripts/oro_brillante.py entrada.glb salida.glb [mascara.png]` busca el oro por
  el tono (32-60°, saturado; la piel queda fuera) y lo pone más dorado, metálico 1 y rugosidad 0,22.
  Va al final, sobre cada GLB de mezcla (+0,5 MB).
- **Cuello, clavículas, hombros y cabeza** (el "Animar" los dejó mal con el cuello alto de la armadura):
  clavículas por encima del cuello a la altura de la barbilla, hombros encima de la hombrera y la
  cabeza 3 cm atrasada. Se movieron con `mover_huesos.py` antes de `IGUALAR`: Neck 0,1.545,-0.015
  (base del cuello), Head 0,1.600,-0.010 (lo alto del cuello, bajo la oreja), Shoulder ±0.045,1.525
  (debajo del cuello), Arm ±0.265,1.485,0 (bola del hombro, en el eje del brazo). Para decidirlo
  ayuda pintar los huesos sobre la hoja (frente y perfil) en vez de sobre el modelo.

### Guerrero león: cabeza con más detalle desde una hoja solo de cabeza (`guerrero_leon/cabeza/`)

- Hoja de cabeza con 6 vistas (frente, perfil izq., perfil der., espalda, arriba y abajo en perspectiva) y sus
  mapas (profundidad, color, normales, metálico, gris). Se usan las 4 ortográficas; arriba/abajo no.
- **Forma** (`generar_cabeza.py`): casco visual de las 4 siluetas y tallado con la profundidad. La profundidad
  de estas hojas es **relativa**: solo el frente se ajusta lineal (4–6 px). En espalda y perfiles hay que
  **anclar cada fila**: el gris más cercano de la fila va al extremo de la silueta de la otra vista, y de ahí
  la pendiente del frente. Suaviza los anclajes en vertical (si no, bandas) y redondea la mitad de atrás con
  una superelipse solo donde la cabeza es ancha (>60 px), o desaparecen las puntas de la corona.
  La rejilla debe cubrir la punta de la corona (se cortó la primera vez). Marching cubes + `fast_simplification`.
- **Textura**: `malla_a_glb.py` (con texturas de relleno, que `mezclar_vistas` las necesita) →
  `mezclar_vistas.py vistas_cabeza.json` con `NORMALES=fotos/normales.webp FUERZA=2.5` → `oro_brillante.py`.
- **Ponerla** (`poner_cabeza.py`): quita los triángulos del cuerpo sobre el cuello (y>1,588) dentro de la
  elipse de la cabeza y añade la nueva como otra primitiva con su material; en el animado, pesos Head/Neck
  fundidos entre 1,572 y 1,602 y `DESFASE` del animado. Escala: la que da el ajuste de siluetas (0,25 de la
  hoja del cuerpo); la barbilla, a la fila de la barbilla del cuerpo. La gola se deja la del cuerpo (corte en la
  fila 700 de la hoja de cabeza).
- Resultado: cara, pelo y corona de la hoja de cabeza (60 k triángulos) en lugar de la cabeza de relieve.
- **Rayas horizontales en la cara y los lados de la cabeza** (las vio el usuario): no eran de la
  textura ni del render (una esfera por el mismo camino sale lisa). Eran de la talla:
  1. el **ancla de cada fila** (el punto más cercano de la fila: oreja, pelo, corona) sube y baja unos px
     cada 20–30 filas, y eso mueve toda la superficie de esa altura → banda horizontal de lado a lado.
     Se alisa el ancla a lo alto con sigma 35 filas (`SIG_ANCLA`) y los bordes de la superelipse con 15;
  2. el gris de 8 bits (~3,4 px de fondo por nivel) con grano de piel y mechones: se rehacen las mesetas
     como rampas (`desescalonar.py`) y se talla con la forma alisada (sigma 6) más la mitad de lo fino;
  3. se talla con un campo de distancia con signo (px, continuo) en lugar de vóxeles sí/no.
  Para encontrarlo: pintar el X de la superficie (con decimales) a lo alto y ver qué vista lo fija.
- **Oreja pintada en el pico de la hombrera** (la vio el usuario): el pico alto de la hombrera
  (|x| 0,25–0,37, y 1,62–1,71) en el dibujo de perfil no está donde está en 3D: en ese sitio el perfil
  muestra la oreja, y el perfil se la pintaba. No es la vista que uno supone: con `COLOR_VISTA=1` y la
  cámara pegada al pico se ve cuál es. Arreglo: `"fuera": [[0.24, 0.38, 80, 168]]` en los dos perfiles;
  el pico lo pintan frente y espalda (dorado). Hay que rehacer las 4 mezclas, el oro y la cabeza.
