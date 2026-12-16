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
     (azimut en grados; alt = altura del punto mirado en **fracción** de la altura, 0 pies y
     1 cabeza: con 5 o 10 sale la imagen vacía; zoom 1 = cuerpo entero, 2,5 = pecho). Mira
     siempre pecho y costados en 0, 45, 90 y 135 grados, y piernas y brazos.
   - **Pies, siempre** (el usuario se fija en ellos y el relieve de frente los estropea):
     `"20,0.1,3.5;90,0.08,4;160,0.12,3.5"` y ponlos junto a los mismos pies recortados de la
     hoja (frente, perfil y espalda). Busca botas como bloques cuadrados, puntera sin punta o
     alta y recta, dientes de sierra en los cantos y un escalón donde empieza el pie.
   - **Animación**: fotogramas de Walk, Attack y ElementalShot del GLB animado con
     `node scripts/vistas_animacion.cjs animado.glb out.png "Walk:0.25;Walk:0.75;Attack:0.5"`
     (los nombres van con mayúscula: en minúscula salen todos los fotogramas iguales). Busca
     piezas que se separan, se estiran o atraviesan; también que pies y espinillas sigan a la
     pierna.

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
   | Brazo pintado en el costado | texturizar los costados del torso con los perfiles de brazos alzados (pose T); en `mezclar_vistas.py`, `"cuerpo_fuera"` en los perfiles de brazo colgando y comprobar que `brazos.x_min` no toma por brazo piezas del cuerpo (placas de la cadera) |
   | Dos ojos o dos cejas en cada lado de la cara (tras mezclar vistas) | los rasgos del perfil caen en la mejilla: `"fuera_y"` en los perfiles de `vistas_mezcla.json`, solo en la franja de ojos y cejas y con entrada gradual (soldado2). Mirar la cara a 25° y 50° con zoom 8 |
   | Escalón o línea bajo la barbilla | el corte cabeza/tronco pasa por encima de la punta de la barbilla: pasar a la cabeza la piel unida a la cara bajo el corte (soldado2, `menton` en `generar_relieve.py`) |
   | Brazo que se despega del hombro o antebrazo "suelto" al animar | articulaciones fuera de sitio: verlas con `ver_huesos.cjs`, moverlas con `salon3d-glb/scripts/mover_huesos.py` (hombro en la bola del hombro, no en la axila) y pegar hombrera y costado al brazo con `repartir_pesos.py`; mirar siempre `TPose:0.5` y un brazo en alto de cerca, a 0° y 50° |
   | Pies como bloques cuadrados, sin punta, cantos en sierra | espinilla y pie aparte como relieve en el plano del **perfil** (Y-Z): ancho de cada fila sacado del frente y planta en superelipse entre talón y puntera (más afilada hacia la puntera), suela plana. Si el perfil muestra los dos pies, separar el cercano del lejano por la profundidad (cercano claro, lejano oscuro). Receta completa: `soldado/generar_relieve.py` (`pie_de`) y lecciones de salon3d-glb, apartado Soldado |
   | Cortes en sierra, islas y franjas en la piel (donde cambia de vista) | `salon3d-glb/scripts/mezclar_vistas.py`: textura propia mezclando las vistas que ven cada punto, con visibilidad; los perfiles de brazo levantado con `sin_brazos` |
   | Pieza que se estira al animar | nombrarla para la regla de huesos correcta (Brazo, Carcaj, Arco…) |

4. **Arregla 1–3 defectos**, no más: así se sabe qué cambio ha hecho qué.

5. **Vuelve a medir** con las mismas vistas y números. Si un número empeora sin una razón
   buena (por ejemplo, el acierto de frente baja un poco porque ahora hay huecos de verdad
   entre las costillas), vuelve a la versión anterior de ese cambio.

6. **Para** tras 3 vueltas o cuando una vuelta no mejora nada. No pases a cambios del motor
   sin preguntar.

7. **Entrega** (en un humanoide nuevo, después sigue con la skill `acabado-personaje`): exporta estático y animado, pon "sin repaso" junto al nuevo en el visor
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
- `scripts/vistas_por_foto.cjs` — las mismas capturas, pero cada triángulo pintado del color de la
  vista de la hoja de la que saca su piel (`"u0,u1,..." ancho_atlas`: cortes del atlas). Enseña
  dónde cambia de foto la piel: los cortes en sierra, las islas sueltas y las franjas de los
  costados. Ejemplo: `soldado2/soldado2_por_que_cortes.jpg`.
- `scripts/ver_huesos.cjs` — dibuja el personaje medio transparente con sus articulaciones y
  nombres, de frente y de lado (`ES=1` en castellano, para enseñárselo al usuario). Úsalo antes de
  mover huesos y para el antes/después (ejemplo `soldado2/soldado2_articulaciones.jpg`).
- `scripts/vistas_animacion.cjs` — fotografía un GLB animado en momentos de sus animaciones
  (`"Walk:0.25;Attack:0.5"`), sin pasar por la app.
- Ejemplo de pies rehechos: `soldado/soldado_pies_antes_ahora.jpg`.
- Ejemplo completo: `esqueleto_arquero/` (antes en `comparacion/`, generador en
  `generar_relieve.py`, imagen `esqueleto_arquero_repaso_antes_despues.jpg`).
