---
name: salon3d-glb
description: >-
  Crear modelos 3D y archivos .glb con la app salon-3d (CelShade Studio 3D) escribiendo un script
  Python tipo Blender (bpy) que la app ejecuta en el navegador, revisando capturas y exportando el
  GLB en modo Completo. Úsala siempre que el usuario pida hacer, dibujar, modelar o recrear algo en
  3D (un edificio, monumento, plaza, muelle, objeto, mueble, comida, personaje, orco, puesto de
  mercado, mazmorra, escena) o un "archivo .glb" nuevo, aunque no diga "skill" ni "script". También
  cuando quiera texturizar, optimizar o reducir triángulos de un GLB, o sacar monstruos de
  Enemigo-rpg en sus calidades. Make sure to use this skill for any request to build a 3D model or
  GLB in salon-3d, even if phrased casually ("hazme un vaso de café", "haz el muelle del tinto").
---

# Crear un GLB con salon-3d

salon-3d es una app React + three.js (repo `narcimarquez-eng/salon-3d`, Vite) con un motor que
interpreta un subconjunto de Python de Blender (`src/utils/blenderPythonEngine.ts`). Un modelo es
un script `.py` dentro de una carpeta propia del repo; la app lo ejecuta, lo muestra y lo exporta
a `.glb`. Este flujo ya ha dado el Ayuntamiento de Moguer, 5 puestos de mercado, dos orcos, la
Plaza de España, la Ermita de Montemayor, un vaso de café con leche y el Muelle del Tinto.

El usuario escribe en español y no es programador: háblale claro, enséñale capturas y entrégale
el GLB. Lo que más valora es que el modelo se parezca de verdad a lo que pidió.

## Flujo para un modelo nuevo

1. **Documéntate si es algo real.** Para un edificio, monumento o lugar real, busca medidas,
   partes y materiales en fuentes fiables (fichas BIC del BOJA, Wikipedia, webs oficiales) antes
   de modelar. Apunta en la cabecera del script qué sale de las fuentes y qué es aproximado, y
   díselo al usuario. Si no encuentras datos, dilo en vez de inventarlos. Si el usuario manda
   fotos, úsalas como referencia principal.

2. **Escribe el script** en `<tema>/<tema>.py` (por ejemplo `muelle_tinto/muelle_tinto_huelva.py`)
   partiendo de `assets/plantilla_modelo.py`, que trae la cabecera y las funciones de ayuda
   (material, caja, cilindro, cono, esfera, aro, tirantes en diagonal). Antes de escribir, lee
   `references/motor_python.md`: el motor no es Python completo y hay reglas que, si se rompen,
   hacen fallar el script o dejan piezas mal giradas.

3. **Ejecútalo en la app y mira el resultado** con `scripts/capturar_y_exportar.cjs` (cómo
   arrancar el servidor y usarlo: más abajo). Saca la vista general y 3–6 vistas cercanas
   colocando la cámara en metros del script. Mira las capturas con atención: cada vuelta suele
   descubrir algo (piezas giradas al revés, colores lavados, texturas estiradas, escala).
   `references/lecciones.md` recoge los fallos que ya han pasado y cómo se arreglaron.
   **En personajes y criaturas, mira siempre los pies de cerca** (frente, lado y detrás) junto
   a los de la hoja antes de entregar: es donde el relieve de frente falla más (botas como
   bloques, sin punta). Cómo revisarlos y arreglarlos: skill `repaso-personaje`.
   **Después, mezcla las vistas** con `scripts/mezclar_vistas.py` sobre el GLB quieto y el
   animado: sin ese paso la piel sale con cortes en sierra donde cambia de vista.

4. **Repite** hasta que se parezca. Dos o tres vueltas es lo normal. Si el usuario pidió
   "inténtalo varias veces", hazlo de verdad y enséñale la evolución.

5. **Exporta el GLB** (el mismo script lo hace con el tercer argumento) a `<tema>/<tema>.glb` y
   revísalo con `scripts/inspeccionar_glb.py`: triángulos, piezas, peso, imágenes y que los
   cristales salgan con `alphaMode BLEND`.

6. **Personajes desde hojas de fotos: haz el repaso.** Al terminar uno, sigue la skill
   `repaso-personaje`: mide silueta y picos, arregla lo peor en hasta 3 vueltas y quédate con la
   mejor versión, con antes y después para el usuario.

7. **Sube y entrega.** Commit con el `.py` y el `.glb`, push a la rama de trabajo y publica (ver
   "Ramas"). Envía al usuario 2–4 capturas y el GLB con la herramienta de enviar archivos, y
   resume: qué tiene el modelo, triángulos y MB, qué es aproximado y qué podría mejorar con fotos.

## Ejecutar la app y capturar

El servidor de desarrollo se cae cuando termina el comando que lo lanzó: arráncalo como tarea en
segundo plano (`run_in_background`, timeout largo) y espera a que responda.

```bash
cd /home/user/salon-3d && npx vite --port 5173 --host 127.0.0.1
```
```bash
until curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:5173/ | grep -q 200; do sleep 1; done
```

Luego (Playwright y Chromium ya están instalados; no los reinstales):

```bash
node .claude/skills/salon3d-glb/scripts/capturar_y_exportar.cjs <tema>/<tema>.py /ruta/salida/v1 [<tema>/<tema>.glb]
```

- Imprime si el script falló (línea y motivo), los triángulos y el tiempo, y guarda
  `v1_overview.png` (3/4), `v1_front.png` (desde -Y del script), `v1_side.png` (desde +X) y
  `v1_top.png`, todas encuadradas al modelo entero.
- Vistas propias en metros del script con las variables de entorno `REFS` y `VISTAS` (dos piezas
  de referencia con su centro conocido sirven para pasar de metros del script a la escena de la
  app, que normaliza el tamaño). Ejemplo en la cabecera del script de captura.
- `python3 .claude/skills/salon3d-glb/scripts/hoja_contactos.py salida.png v1_*.png` junta varias
  capturas en una para revisarlas de un vistazo.
- Las capturas usan swiftshader (sin GPU): los FPS que mide solo sirven para comparar, no como
  rendimiento real.
- Con `?visor-api=1` la app expone `window.celshadeViewer`: `frameModel(margen, dir)`,
  `setCameraPose(pos, target)`, `worldPosOf(prefijo)`, `materialOf(prefijo)` (material real de
  las mallas, útil si algo sale opaco o del color equivocado) y `captureDataUrl()`.

## Pipeline Fase 1–3 (`salon3d_cli.py`, Pyodide+WASM y MPFB2 CC0)

- La app expone también de forma directa `window.salon3d` (`version: "3.0-phase3"`) con soporte
  para scripts Pyodide+NumPy (`import salon`, `srgb`, `hex_color`), booleanas y SDF con
  `manifold-3d` WASM, unwrap `xatlas-wasm`, Voxel Heat Skinning, Baker PBR (BVH AO + ORM +
  Normal Map), dispersión Poisson-disk (`salon.scatter`), humanos paramétricos **MakeHuman / MPFB2 CC0**
  (`salon.make_human` o panel **Humano → MakeHuman (MPFB2)** con rigs `'salon'` 19h + 11 clips,
  `'mixamo'` 52h, `'game_engine'` 53h y 6 morph targets faciales) y validación geométrica automática.
- CLI unificado headless:
  ```bash
  python3 scripts/salon3d_cli.py --auto-server --script modelo.py --runtime pyodide --shading pbr \
    --unwrap-uv --bake-pbr --validate --quality-json calidad.json --views hero,front,side \
    --out-prefix salida/v1 --export-glb salida/modelo.glb
  ```
- Para humanos MPFB2 directos desde CLI (sin script ni Blender instalado):
  ```bash
  python3 scripts/salon3d_cli.py --auto-server --make-human athletic_female --rig mixamo \
    --shading pbr --validate --views hero,front --out-prefix salida/h1 --export-glb salida/humano.glb
  ```
- Si se pasa `--compare-ref ref.png --compare-view front`, calcula la IoU de silueta en disco,
  y con `--fail-on-quality` devuelve código de salida 2 ante mallas flotantes (`FLOATING_MESH`),
  normales invertidas (`INVERTED_NORMALS`) o coordenadas `NaN`.
- Recompilación de assets CC0 MPFB2 (`public/mpfb/`): `python3 scripts/build_mpfb_assets.py`.

## Ramas y publicación

- Trabaja en la rama de desarrollo de la sesión (hasta ahora `claude/eager-galileo-l27y51`).
- La web publicada (GitHub Pages, `https://narcimarquez-eng.github.io/salon-3d/`) se compila desde
  `claude/wizardly-thompson-ixy39w`; el usuario también quiere `main` al día. Tras cada commit,
  si son ancestros de HEAD, avanza ambas con `git push origin HEAD:<rama>` (sin forzar).
- GitHub a veces devuelve "Internal Server Error" al hacer push: reintenta con esperas de 2, 4, 8
  y 16 s. Comprueba que la web se actualiza buscando un texto nuevo en su bundle JS.

## Presupuesto y rendimiento

- Ojo: la exportación de la app (Completo y Minimum) sale con una pieza y un material por objeto
  (970 en el muelle de Riotinto) y las cajas con bisel sin UV. Para un juego, pásala después por
  `scripts/optimizar_juego.mjs`: junta los materiales iguales, deja una malla por material
  (12 llamadas de dibujo), rehace las UV en proyección de caja a densidad fija, quita la
  transmisión (en three.js obliga a una pasada de render extra) y pasa las texturas a JPEG.
  Necesita `npm i @gltf-transform/cli@4 sharp` en una carpeta aparte, desde la que se ejecuta:
  `node optimizar_juego.mjs completo.glb juego.glb [uv_por_metro]`. Los nombres de material los
  saca de una tabla de colores del script (la del muelle): cámbiala para otro modelo.
  Después, `npx gltf-transform meshopt juego.glb juego_web.glb` reduce a la mitad para web.
  Usa pocos materiales y compártelos.
- Referencias: objetos sueltos 5–15 k triángulos; edificios 15–40 k; escenas grandes (plaza,
  muelle de 500 m) 40–80 k y 2–4 MB. Para juego en navegador eso va bien.
- Escenas muy grandes (mazmorras de miles de m²): divídelas en sectores exportados por separado
  para que el juego dibuje solo lo cercano, y usa luces emisivas en vez de muchas luces reales.
- Cilindros con 8–12 lados para piezas repetidas; 32–48 solo en objetos protagonistas y cercanos.

## Humanos desde fotos (panel "Humano desde imágenes")

Para un **personaje humano a partir de fotos** no se escribe un script: se usa el panel
"Humano desde imágenes", que trae el motor portado de la app Vortex3D
(`narcimarquez-eng/3d-con-imagenes`). Se le dan una foto de frente (obligatoria) y, si se
tienen, la de espalda y los mapas de capas pintados; saca la silueta, le ajusta un cuerpo
humano cerrado con profundidad por partes, le busca la cara, le pone botas, un esqueleto de
19 huesos con cuatro animaciones y la textura de la propia foto.

- Las fotos deben ser de **cuerpo entero, en pose A y con fondo liso**. El motor trabaja a
  256 px por vista: ese es el techo del detalle.
- **Dale la vista de perfil siempre que la tengas.** Sin ella el grosor del cuerpo sale de
  proporciones humanas fijas y el personaje queda plano; con ella se mide fila a fila en el
  dibujo. En el orco de `humano/orco_perfil/` el fondo pasó de 0,26 a 0,35 veces la altura,
  que es lo que mide el dibujo (0,32). Da igual el perfil izquierdo o el derecho: solo se mide
  su anchura. Píntale también su mapa de capas: el pelo y los pinchos se descuentan de la
  medida (si no, una melena hace que la cabeza salga como una pelota).
- **Para una criatura horizontal (cuadrúpedo, dragón, montura) dale la VISTA SUPERIOR.**
  Frente y perfil miden los dos en función de la altura: el frente da ancho(Y) y el perfil
  profundidad(Y). En un bípedo basta, porque cada franja de altura es una sola parte del
  cuerpo. En un cuadrúpedo no: a la altura de la barriga el perfil contiene hocico, pecho,
  cadera y cola a la vez, y el frente solo aporta **un** ancho para toda esa franja, así que
  el morro sale tan ancho como el pecho y la cola tan gruesa como el torso. La vista cenital
  es el tercer plano y da ancho(Z): hocico estrecho, hombros anchos, caderas, cola que se
  afila y la separación real entre las patas.
- **Formato de hoja**: la app detecta sola 2, 3, 4 o 5 columnas y si hay una segunda fila con
  los mapas de capas. Con 5 columnas el orden es **frente, perfil izquierdo (mirando a la
  derecha), perfil derecho (mirando a la izquierda), espalda y cenital**. Deja un hueco de
  fondo liso entre columnas y entre las dos filas: los cortes se buscan ahí.
- **Colores del mapa de capas** (`src/human/layerMap.ts`): planos y saturados, **sin contorno
  negro y sin sombreado** — el negro y los grises claros significan "no tocar", así que una
  línea de tinta alrededor de cada placa deja sus bordes sin clasificar. Verde = piel/cuerpo,
  rojo = armadura, azul = tela, amarillo = pelo, magenta = pinchos, cian = huecos, marrón o
  gris medio = cuero/correas.
- **Patas y rabos unidos por hilos** (casilla "Separar patas y rabos unidos por hilos"): corta
  los hilos finos (cuerdas, pelos sueltos, cadenas, sombras) que unen dos partes en cada
  silueta **antes** de rellenar huecos; si no, el hilo encierra el hueco y sale una membrana
  entre la mano y el muslo o entre las patas. Una raya dentro del dibujo (la boca, bigotes)
  no se corta: solo cuenta si al cortarla queda abierta al fondo de fuera. Después dice
  cuántas patas y rabos ve (de frente en un bípedo, en el perfil en un cuadrúpedo) y los
  marca en la imagen de detección. **No cambia cómo se crea el molde.** Código en
  `limbParts.ts` y en `prepareView` (`imagePrep.ts`).
- **Cara desde la foto de frente** (botones Ojos y cejas, Nariz, Boca, Orejas, Toda la cara):
  busca la cara en la foto de frente y pinta las partes elegidas, sacadas de la foto original
  a más resolución, en el hueco libre más grande del atlas. Los triángulos de la cara se
  eligen por su posición 3D (los que se ven desde delante), así que sirve también en los
  cuadrúpedos, cuya cabeza se texturiza con los perfiles y salía sin ojos ni boca de frente.
  El fondo del parche reproduce la textura que esos triángulos ya tenían, para que no haya
  costura. "Nuca sin cara" quita los ojos y la boca de la nuca cuando no hay foto de espalda.
  No toca la forma de la cabeza. Código en `faceTexture.ts` y `limbFaceExtras.ts`, que llaman
  `App.handleBuildHuman` (el camino que usa el panel) y `buildHumanFromImages`.
- Código en `src/human/`: `imagePrep.ts` (recorte, silueta, relieve, atlas),
  `humanBodyTemplate.ts` y `humanRig.ts` (copiados de Vortex3D, no los cambies sin mirar
  allí), `buildHuman.ts` (orquesta y monta el material), `sheetSlicer.ts` (parte la hoja),
  `maskRefine.ts` (recorte del contorno de tinta y promediado de los dos perfiles) y
  `exportHuman.ts` (exporta el .glb conservando esqueleto, animaciones y mapas).
- El personaje se monta con su material PBR de foto y la app cambia sola a "📐 PBR Base" con
  el suavizado de normales a 0. Lleva `userData.photoHuman`, que hace que las texturas de
  procedimiento, el contorno de tinta y el suavizado de normales lo dejen en paz.
- **Para el .glb usa el botón del propio panel.** El exportador general reconstruye cada
  malla y dejaría al personaje sin esqueleto.
- Si las fotos vienen en **una hoja de varios paneles**, el panel la parte solo (arrastra la
  hoja entera): aísla cada figura por componentes conexas, así que una cola o un ala que cruce
  la línea de corte no se trocea. Los scripts de la skill `personaje-3d-desde-imagenes` del
  repo 3d-con-imagenes (`split_sheet.py`, `separar_hoja8.py`, `limpiar_paneles.py`) siguen
  valiendo para partirla a mano.
- Ejemplos: `humano/orco/` (cuatro paneles, sin perfil) y `humano/orco_perfil/` (ocho paneles,
  con perfil: es el bueno).
- Prueba de punta a punta (con el servidor en marcha):
  `node .claude/skills/salon3d-glb/scripts/probar_humano.cjs frente.png salida/v1 [espalda.png] [salida.glb]`
  (`ANIM=walk` deja puesta una animación, `SIN_RIG=1` construye sin esqueleto,
  `CAPAS_FRENTE` y `CAPAS_ESPALDA` cargan los mapas pintados, y `METAL`, `NORMALES`,
  `PROFUNDIDAD`, `RELIEVE`, `CAPAS`, `CARA`, `FILAS` y `PERFIL_FUERZA` mueven los deslizadores;
  `PERFIL` y `CAPAS_PERFIL` cargan la vista de perfil).
- Referencias de peso: unos 35.000 vértices, 68.000 triángulos y 3,4 MB con esqueleto y
  cuatro animaciones. Para meterlo en un juego, pásalo luego por "Optimizar GLB por zonas",
  que conserva huesos y animaciones.

## Animaciones de personajes

**Para un personaje humanoide nuevo, sigue la skill `acabado-personaje`**: el orden completo
(articulaciones en su sitio, hombreras, animaciones y espada, mezcla de vistas, tela, entrega).

"Animar" humanoide (también `ANIMAR=humanoide` al exportar) pone 61 clips: los 11 de la app y
las 50 de Armaduras-glb con el prefijo `armadura_` (espada, daga, lanza, hacha, voltereta,
victoria, correr...). Detalles y cómo actualizarlas: `references/lecciones.md`, "Las 50
animaciones de armaduras, dentro de la app".

## Otras tareas con GLB en la app

- **Texturizar u optimizar un GLB importado** (también monstruos): panel "Optimizar GLB por
  zonas", que aparece al cargar un .glb. Conserva esqueletos y animaciones (el botón normal "GLB
  Ligero" los pierde), recomprime imágenes, compacta huesos y puede reducir triángulos (100–10 %)
  con un error común para todo el modelo, que no aplana cuernos ni colas. Código en
  `src/utils/glbZoneOptimizer.ts` y `src/components/GlbZonesPanel.tsx`.
- **Monstruos de Enemigo-rpg**: panel "Monstruos de Enemigo-rpg" (282 monstruos, calidades
  completo/high/medium/low/minimum) con texturas recomendadas automáticas (pelaje, plumas, quitina,
  hueso, roca, corteza) y descarga en lote a carpeta o ZIP. Para navegador: Low para enemigos
  normales (~15 k triángulos, ~1,1 MB), Medium para jefes, Minimum para hordas. El generador se
  copia con `node scripts/sync-enemigos.mjs`. Código en `src/enemigos/`.
- Detalles de estas piezas y de sus pruebas: `references/lecciones.md`.

## Archivos de esta skill

- `assets/plantilla_modelo.py` — plantilla con cabecera, luz y funciones de ayuda.
- `references/motor_python.md` — qué entiende el motor (operaciones, materiales, texturas,
  rotaciones) y qué no. Léelo antes de escribir un script.
- `references/lecciones.md` — fallos ya vistos y sus arreglos, modelo a modelo.
- `scripts/capturar_y_exportar.cjs` — ejecuta un script en la app, captura vistas y exporta el GLB.
- `scripts/inspeccionar_glb.py` — resumen de un GLB (triángulos, piezas, materiales, transparencias).
- `scripts/hoja_contactos.py` — junta capturas en una sola imagen.
- `scripts/aligerar_glb.py` — pasa las imágenes PNG del GLB a paleta de 256 colores (conserva el
  alfa) y opcionalmente las reduce; úsalo tras exportar modelos con texturas de imagen.
- Modelos de más de 2–3 m en metros reales: lanza la captura con `VISTA_ZOOM=5` (la vista de la
  app pone la cámara a distancia fija y quedaría dentro del modelo).
- `scripts/preparar_hoja_fotos.py` — prepara una hoja de vistas para proyectarla como piel
  (`mat.color_map_views`). Ejemplos: `tiburon_patas/`, `monstruo_cuadrupedo/`, `pony/`.
- `scripts/optimizar_juego_draco.mjs` — junta por material, pasa PNG a JPEG de 512 px y, con un
  tercer argumento `1`, comprime con Draco (personajes y criaturas hechos desde hojas de vistas).
- `scripts/aligerar_animado.mjs` — reduce triángulos de un .glb animado (del panel en Completo) sin
  bajar la textura; con `draco`, también lo comprime. Ejemplo: `lobo/panel/`.
- `scripts/panel_cuadrupedo.cjs` — hoja de vistas al panel en modo Cuadrúpedo, 5 capturas y .glb;
  `scripts/ver_glb_animado.cjs` — fotogramas de las animaciones de un .glb.
- `capturar_y_exportar.cjs` con `ANIMAR=cuadrupedo` exporta el modelo del script ya animado.
- `scripts/pasar_animaciones.py` — pasa las animaciones de Armaduras-glb (repo
  `narcimarquez-eng/Armaduras-glb`) a un personaje animado como humanoide. **Coge la versión
  más reciente de todas las ramas**, no solo `main`: los aldeanos de la rama de noviembre
  (`personajes/aldeanos/*.glb`) traen 50 animaciones; las piezas de `main`, 14.
- `scripts/mover_huesos.py` — mueve huesos de un GLB animado sin mover la malla: pone hombro,
  codo, ingle, rodilla y tobillo donde giran de verdad (verlos antes con
  `repaso-personaje/scripts/ver_huesos.cjs`).
- `scripts/repartir_pesos.py` — cambia a qué huesos va pegada una zona de la malla, por alturas o
  hacia el brazo, con fundido para que no haya costura (hombrera y costado que siguen al brazo;
  ejemplo `soldado2/pesos.json`). Después, volver a pasar las animaciones.
- Cuadrúpedo con hoja de vistas **y mapa de profundidad**: volumen tallado con las siluetas y
  las profundidades (ejemplo y generador: `ciervo_felino/generar_forma.py`; lecciones).
- `scripts/png_a_jpg_glb.py` — pasa a JPEG las imágenes PNG opacas de un GLB.
- `scripts/pintar_por_partes.py` — parte la malla según qué fotos ven cada triángulo sin nada
  delante, para que la proyección no repita ojos, patas o brazaletes (ejemplo: `tortuga_rino/`).
- `scripts/mezclar_vistas.py` — **úsalo siempre al terminar un modelo hecho desde una hoja de
  vistas** (personajes, criaturas): rehace la piel del GLB exportado (quieto y animado) en una
  textura propia mezclando en cada punto las vistas que lo ven, con prueba de visibilidad. Quita
  los cortes en sierra, las islas y las franjas de los costados que deja `color_map_views` (una
  vista por triángulo). Configuración en JSON con las mismas vistas del script; ejemplo y
  resultados en `soldado2/` (`vistas_mezcla.json`, `soldado2_mezcla_antes_despues.jpg`).
- `scripts/tela_huesos.py` — paños, faldones y capas que se mueven como tela: añade huesos al paño
  y graba en cada animación su movimiento simulado (ejemplo `soldado2/tela.json`).
- `scripts/piezas_malla.py` — lista las piezas sueltas de una malla con su centro, su caja y sus
  huesos: para medir dónde van las articulaciones y qué piezas son hombrera, brazo o cadera.
- `scripts/compactar_glb.py` — quita datos sueltos de un GLB sin perder `EXT_materials_bump`.
- `scripts/atlas_vistas.py` — junta solo las vistas usadas en una textura pequeña (1024 px,
  ~120 KB) para modelos de juego. Ejemplo: `lobo_acorazado/`.
