---
name: repaso-personaje
description: Repasa un personaje 3D recién hecho desde hojas de fotos y profundidad (relieve en salon-3d) y lo intenta mejorar en vueltas medidas, quedándose con la mejor versión. Úsala siempre al terminar un personaje o criatura con la skill salon3d-glb (hoja de vistas + mapa de profundidad), y cuando el usuario pida "repasar", "revisar", "mejorar" o "pulir" un personaje ya hecho, aunque no diga "skill".
---

# Repaso de un personaje

Un personaje hecho desde fotos y mapa de profundidad sale bien a la primera solo en parte: la
profundidad es una sola capa (todo lo que no se ve de frente se inventa), la rejilla deja
escalones y las texturas de perfil se cuelan donde no deben. Esta skill es el bucle que se hace
**después** de terminar: medir, arreglar lo peor, volver a medir y quedarse con lo mejor.

El usuario no es programador: enséñale siempre imágenes de antes y después y dile en palabras
llanas qué ha mejorado, qué no y por qué.

## El bucle (máximo 3 vueltas)

1. **Guarda la versión de partida** antes de tocar nada: copia del `.py`, `generar_relieve.py`
   y los `.glb` a una carpeta `antes/` del scratchpad. Al final se copian también al repo en
   `<tema>/comparacion/<tema>_sin_repaso*.glb` para que el visor pueda compararlas.

2. **Mide** (con el servidor de vite en marcha en 127.0.0.1:5173):
   - **Puntos fuera del perfil** (picos, astillas, capas cruzadas):
     `python3 scripts/revisar_relieve.py datos.py profundidad.jpg P0 P1 CY` — columnas del
     perfil derecho y su eje en la hoja. Lo bueno es 0 en el cuerpo; 1–3 en hombros vale.
   - **Silueta contra la hoja**: `node scripts/siluetas.cjs modelo.glb /ruta/sil` saca frente,
     perfil derecho y espalda en blanco sobre negro; luego
     `python3 scripts/comparar_silueta.py profundidad.jpg /ruta/sil dif.png frente=x0,x1 perfil_der=x0,x1 espalda=x0,x1`
     da el acierto (IoU), lo que sobra y lo que falta por vista, y una imagen: blanco = bien,
     rojo = sobra, azul = falta. Líneas azules finas dentro del cuerpo = grietas entre piezas.
     Por encima de 0,90 de frente y 0,80 de perfil es un buen resultado.
   - **Vistas de cerca**: `node scripts/vistas_cerca.cjs modelo.glb out.png "az,alt,zoom;..."`
     (azimut y altura en grados, zoom 1 = cuerpo entero, 2,5 = pecho). Mira siempre pecho y
     costados en 0, 45, 90 y 135 grados, y piernas y brazos.
   - **Animación**: fotogramas de Walk, Attack y ElementalShot del GLB animado (ver lecciones
     de salon3d-glb: `anim_frames.cjs` con `animar-humanoide-py`). Busca piezas que se separan,
     se estiran o atraviesan.

3. **Haz la lista de defectos** y ordénala por lo que se nota a 2 m de distancia. Recetas
   que ya han funcionado:

   | Defecto | Arreglo |
   |---|---|
   | Picos o astillas que salen de lado | limitar cada nodo (y los puntos medios del borde) a la silueta del perfil en su fila: mínimo y máximo |
   | Agujeros o pinchos en partes finas (costillas, rodillas) | rellenar la profundidad de las partes finas con un desenfoque (`dep_fino`) |
   | Piernas, brazos o huesos planos como tablas | sección redonda en partes finas: grosor `sqrt(d·(2W−d))` según la distancia al borde |
   | Caja torácica maciza | separarla en capa delantera y trasera con huecos donde la foto es negra o la profundidad cae ≥38 niveles bajo su máximo local; rejilla de 2 px en esas capas |
   | Grietas entre piezas (azul en la silueta) | solapar la pieza grande unos píxeles (`binary_erosion` del hueco, 4 px) |
   | Capa trasera que asoma por delante | mantenerla detrás de la delantera + 6 cm y dentro del perfil |
   | Escalones en el contorno | ajustar los nodos del borde al contorno a 1 px (`AJ_*`) |
   | Brazo pintado en el costado | texturizar los costados del torso con los perfiles de brazos alzados (pose T) |
   | Pieza que se estira al animar | nombrarla para la regla de huesos correcta (Brazo, Carcaj, Arco…) |

4. **Arregla 1–3 defectos**, no más: así se sabe qué cambio ha hecho qué.

5. **Vuelve a medir** con las mismas vistas y números. Si un número empeora sin una razón
   buena (por ejemplo, el acierto de frente baja un poco porque ahora hay huecos de verdad
   entre las costillas), vuelve a la versión anterior de ese cambio.

6. **Para** tras 3 vueltas o cuando una vuelta no mejora nada. No pases a cambios del motor
   sin preguntar.

7. **Entrega**: exporta estático y animado, pon "sin repaso" junto al nuevo en el visor
   (`visor/index.html`, lista `MODELOS` y mapa `BLOB` del artefacto), guarda en el repo una
   imagen de antes/después y resume al usuario: qué se midió, qué cambió con números, qué
   no se hizo y por qué.

## Límites conocidos (díselos al usuario si vienen al caso)

- La **vista cenital** apenas ayuda en un bípedo: su contorno junta todas las alturas, así que
  brazos y carcaj tapan el torso. Sí sirve en cuadrúpedos.
- Las **costuras de textura** entre vistas (frente/perfil) necesitarían mezclar vistas en el
  motor (`color_map_views` elige una por triángulo).
- **Suavizar** la malla borra los huesos finos que se quieren conservar; no se aplica.
- Lo que no se ve en ninguna vista (dentro de la caja torácica, bajo el brazo) se inventa.

## Archivos

- `scripts/revisar_relieve.py` — nodos del relieve fuera de la silueta del perfil.
- `scripts/siluetas.cjs` — siluetas ortográficas de un GLB (frente, perfil derecho, espalda).
- `scripts/comparar_silueta.py` — compara esas siluetas con la hoja: acierto, sobra, falta e imagen.
- `scripts/vistas_cerca.cjs` — capturas de un GLB en los ángulos y zoom que se pidan.
- `scripts/vistas_animacion.cjs` — fotografía un GLB animado en momentos de sus animaciones
  (`"walk:0.25;kick:0.5"`), sin pasar por la app.
- Ejemplo completo: `esqueleto_arquero/` (antes en `comparacion/`, generador en
  `generar_relieve.py`, imagen `esqueleto_arquero_repaso_antes_despues.jpg`).
