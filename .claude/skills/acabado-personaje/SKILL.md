---
name: acabado-personaje
description: Pasos, en orden, para dejar terminado un personaje humanoide nuevo de salon-3d hecho desde una hoja de vistas (y su imagen realista) — modelo, repaso, manos, esqueleto con las articulaciones en su sitio, hombreras que siguen al brazo, animaciones y espada como en Armaduras-glb, textura mezclando vistas (costados con la pose T, un solo ojo por lado), tela que se mueve como tela, compactar, revisar y entregar con imágenes de antes y después. Úsala siempre que el usuario pida un personaje, soldado, guerrero, caballero, aldeano o humanoide nuevo, o animar, rigear, poner articulaciones, huesos, animaciones o tela a uno, aunque no diga "skill".
---

# Acabado de un personaje nuevo

Es la receta que salió del Soldado 2 (`soldado2/`), con todo lo que hubo que corregir después
para que quedara bien a la primera en el siguiente. Cada paso dice qué hacer, con qué programa
y qué mirar. El ejemplo completo de cada archivo de configuración está en `soldado2/`.

El usuario no es programador: en cada paso importante enséñale una imagen de antes y después
y dile en palabras llanas qué ha cambiado. Si pide "ver dónde están las articulaciones", la
imagen es la de `ver_huesos.cjs` con `ES=1`.

Programas: `S=.claude/skills/salon3d-glb/scripts` y `R=.claude/skills/repaso-personaje/scripts`.
Coordenadas del GLB: y arriba, z delante, **la derecha del personaje en −x**.

## 1. Modelo quieto desde la hoja

Con la skill `salon3d-glb` (hoja de vistas + profundidad → `generar_relieve.py` y script). Antes
de dar el corte de la cabeza, mira dónde acaba de verdad la barbilla en la hoja.

**Siempre, sin esperar a que lo diga el usuario: que no quede la línea alrededor de la cabeza a
la altura de la barbilla.** Es la unión de la pieza de la cabeza con la del cuerpo: cada relieve
cerraba su borde con una pared y, al suavizar, ese borde salía oscuro (la línea), y si la cabeza
bajaba en el centro para llevarse la barbilla quedaba además un escalón en la nuca. Cómo se hace
(ejemplo completo en `elfo_mago/`):
- En `generar_relieve.py`, corte **recto** (`cabeza = tronco & (rows <= FILA_CUELLO + 3)`, sin
  pasar la barbilla a la cabeza: `SIN_MENTON = True`) y la lista `COSTURA_CUELLO` con los nodos
  que comparten las dos piezas en la fila del corte.
- En el script, `relieve(..., costura=COSTURA_CUELLO)` para el cuerpo y para la cabeza (la
  función `relieve` de `elfo_mago/cabecera_elfo.py`): ahí no se pone pared.
- Compruébalo con `vistas_cerca.cjs` a 0, 90, 150 y 180° a la altura 0,87 y zoom 5, y en
  animación desde atrás (`SEGUIR=1 ALT=0.85 ZOOM=4 ... 160`): sin línea, sin escalón y sin huecos.

**Brillo del oro y la armadura: mira qué mapa hace de rugosidad.** El brillo sale de dos mapas:
metálico (qué es metal) y rugosidad (pulido = brilla, rugoso = mate). Si la hoja trae una
imagen "gris" que es **el mismo dibujo en blanco y negro**, no es rugosidad: el oro sale casi mate
y la tela oscura más brillante que el oro. Sácala del metálico y del color con
`hacer_rugosidad()` de `elfo_mago/preparar_texturas.py` (metal 0,22-0,40, gemas 0,12, piel 0,55,
cuero 0,65, tela 0,75-0,85) y ponla en `vistas_mezcla.json` con `"rug_min": 0, "rug_k": 1`. Si
el usuario da un mapa de rugosidad de verdad (soldado 2), úsalo tal cual.

## 2. Repaso

Con la skill `repaso-personaje` (siluetas, pies, picos). Máximo 3 vueltas.

## 3. Manos y arma

Las manos del relieve salen planas: hazlas piezas 3D en el script (`mano_cerrada` agarrando la
empuñadura y `mano_abierta`; ejemplo `soldado2/cabecera_soldado2.py`) y corta la mano plana de
la hoja. Si lleva espada, colócala en la mano como en Armaduras-glb (paso 6).

## 4. Exportar el animado

`ANIMAR=humanoide` en `capturar_y_exportar.cjs` (61 animaciones: 11 de la app + 50 de
Armaduras-glb con el prefijo `armadura_`). Exporta también el quieto.

## 5. Articulaciones en su sitio (siempre, no esperar a que se quejen)

Desde diciembre, el "Animar" humanoide de la app las coloca midiendo el modelo
(`computeHumanoidRig` en `src/human/animateQuadruped.ts`):
- el hombro, por el hueco entre el tronco y el brazo
- el codo, la rodilla y el tobillo, en el centro de su pieza
- con los brazos aparte, la hombrera y el costado bajo ella van con el brazo

Con el Soldado 2 sale a 1 cm de lo medido a mano. Antes las ponía por proporciones: el hombro
quedaba en la axila y las ingles, rodillas y tobillos, 3–5 cm hacia fuera.

**Mira siempre la imagen de `ver_huesos.cjs`.** Si algo cae fuera de sitio, corrígelo a mano
con los pasos de abajo. Pasa, por ejemplo, con los brazos en pose T (no hay hueco: vuelve a las
proporciones) o con piezas mal nombradas. Si el arreglo vale para todos, llévalo a la app.

1. **Míralas**: `ES=1 node $R/ver_huesos.cjs animado.glb huesos_antes.png "0,90"` (con vite en
   marcha). Es también la imagen que se enseña al usuario.
2. **Mide en la malla** con `python3 $S/piezas_malla.py animado.glb [Malla] x=a,b y=a,b pesos=1`
   (piezas sueltas con su centro, su caja y a qué huesos van pegadas):
   - **Hombro** (`RightArm`/`LeftArm`): en el centro de la **bola del hombro**, bajo la
     hombrera (soldado 2: ±0,25; 1,42). **No** en lo alto de la pieza del brazo si esta empieza
     en la axila: así el brazo gira desde la axila.
   - **Codo** (`ForeArm`) y **rodilla** (`Leg`): en el centro de la codera y de la rodillera.
   - **Ingle** (`UpLeg`): sobre el centro de la pierna (±0,145), a la altura de la cadera.
   - **Tobillo** (`Foot`): en el centro de la bota, a la altura del tobillo.
   - **Muñeca** (`Hand`): en la muñeca. Hace falta para que la espada quede bien.
3. **Muévelas**: `python3 $S/mover_huesos.py animado.glb h.glb RightArm=x,y,z LeftArm=... RightUpLeg=... RightLeg=... RightFoot=...`
   (no mueve la malla ni los hijos).
4. **Pega al brazo lo que lo sigue**: `python3 $S/repartir_pesos.py pesos.json h.glb hp.glb`.
   Ejemplo `soldado2/pesos.json`, con cuatro clases de regla:
   - **Costado del cuerpo bajo la hombrera**: reparto por x (`"eje": "x"`) con `"fundido"`. Es
     igual que antes junto al pecho y todo brazo desde unos 7 cm hacia fuera. **Sin esta regla se
     abre un agujero bajo la hombrera en pose T.**
   - **Hombrera** (`"piezas": true`): por alturas, 45 % brazo arriba y 100 % abajo.
   - **Parte alta de la pieza del brazo**: al hueso del brazo, no al antebrazo.
   - Las reglas se aplican en orden: pon primero la del costado y después la de la hombrera.
   - Nombra en el script los brazos aparte con "Brazo" y los mangos con "Mango": la app los
     reconoce por el nombre (el antebrazo "Antebrazo" no cuenta como brazo aparte).
5. **Comprueba** con `ALT=0.68 ZOOM=1.7 node $R/vistas_animacion.cjs hp.glb out.png "TPose:0.5;armadura_victory:0.5" 0`
   y lo mismo a 50°. Para las piernas: `SEGUIR=1 ALT=0.3 ZOOM=1.6 ... "armadura_kick:0.5;armadura_run:0.25;armadura_crouch:0.6;armadura_jump:0.3" 70`.
   No debe haber huecos, tiras estiradas ni piezas que se queden atrás.

## 6. Animaciones y espada como en Armaduras-glb

Después de mover los huesos, vuelve a calcular los giros de los brazos:
`IGUALAR=1 PREFIJO=armadura_ python3 $S/pasar_animaciones.py hp.glb biker.glb ig.glb 1`.
`biker.glb` es `personajes/aldeanos/biker.glb` de la rama más reciente de
`narcimarquez-eng/Armaduras-glb`. Imprime el giro de reposo de lo que lleva cada mano: con él se
orienta la espada en el script. Para comparar con la armadura de verdad, cuelga su espada con
`PIEZAS=weapon1.glb node $R/vistas_animacion.cjs ...` en idle, normal_slash, sky_breaker y
thrust_lunge. Si se cambia la espada, vuelve a exportar desde el paso 4.

Luego `python3 $S/compactar_glb.py ig.glb <tema>_animado.glb`.

## 7. Textura mezclando vistas

`python3 $S/mezclar_vistas.py vistas_mezcla.json <tema>.glb <tema>_mezcla.glb`, y lo mismo con
el animado. Con la imagen realista como 4.º argumento salen las versiones `_real`, que el
usuario prefiere como principales. Borra después los `*_textura.jpg`. Ejemplo:
`soldado2/vistas_mezcla.json`. Antes de darla por buena, revisa:

- **Costados del torso**: los pinta la pose T (`t_der`/`t_izq`). En los perfiles de brazo
  colgando pon `"cuerpo_fuera"` en la franja de filas del brazo dibujado.
- **`brazos.x_min`**: por encima de los centros de las placas de la cadera. Lístalos antes con
  `piezas_malla.py`.
- **Orejas puntiagudas, cuernos y piezas que salen de la cabeza hacia atrás**: hazlas piezas
  aparte con la silueta del perfil y quítalas del relieve de la cabeza (ejemplo
  `elfo_mago/generar_relieve.py`, `oreja(...)`). Si no, sale una en la aleta del frente y otra
  pintada en el pelo.
- **Cara**: en los perfiles, `"fuera_y"` en la franja de ojos y cejas para que no salgan dos
  ojos por lado. Mírala a 25° y 50°.
- **Espada**: `"deshacer"` + `"grosor"` para que la hoja coja su vista.
- **Para ver qué foto pinta cada zona**: `COLOR_VISTA=1`.
- **Animado movido por la app**: el "Animar" recentra con la caja y un arma larga lo desplaza.
  Compara las cajas del quieto y del animado y, si difieren, mezcla el animado con
  `DESFASE=dx,dy,dz`. Los "triángulos de espada" deben salir iguales en los dos (elfo mago: 6 cm).

## 8. Tela que se mueve como tela

Faldones, paños y capas: `python3 $S/tela_huesos.py tela.json <tema>_real_animado.glb t.glb`
y lo mismo para el de mezcla (unos 6 minutos cada uno). Ejemplo: `soldado2/tela.json`.
- Cuelga el paño de donde queda suelto, no del cinturón.
- Usa `recorte` bajo la entrepierna, choque solo con el centro (`ancho`) y `angulo_max` de 35–45°.

Va **después** de la mezcla y de mover huesos, porque choca con los huesos de la pierna. Nunca
pases su salida por `head`: si se corta antes de guardar, no se guarda. Termina con
`compactar_glb.py`.

## 9. Revisión final

`SEGUIR=1 vistas_animacion.cjs` de la versión real animada en TPose, victory, kick, run y
sky_breaker. Como mucho unos 10 fotogramas por llamada. Para un GIF, en tandas de 5.

## 10. Entrega

- **Imágenes de antes y después**, guardadas en `<tema>/`:
  - articulaciones (`ver_huesos` con `ES=1`, frente y lado, títulos ANTES/AHORA)
  - hombros en pose T y con el brazo en alto
  - lo que se haya arreglado
- **GLB**: quieto, animado, mezcla y real (quieto y animado).
- **Visor**: sube los GLB como assets, cambia sus ids en `visor/index.html` y vuelve a subir la
  página con la versión que está en vigor. Di "actualizado", no "publicado".
- **Repo**: commit, push a la rama de trabajo y a `main`.
- **Usuario**: envíale las imágenes y el GLB realista animado, y resúmele qué cambió y qué no.

## Orden en una línea

quieto → repaso → manos/arma → animado → `ver_huesos` → (solo si hace falta: `mover_huesos` → `repartir_pesos`) →
`IGUALAR` → compactar → mezcla (normal y real) → tela → compactar → revisar → entregar.
Si se vuelve a exportar el animado desde la app, hay que repetir todo lo que va detrás.
