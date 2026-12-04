# Aldeanos del Valle de Montemayor

Tres personajes de pie para el juego de aventura del repositorio `Mundos-nuevos`
(plantilla «Aventura · Valle de Montemayor»). No llevan esqueleto: son vecinos que
están quietos en su sitio y con los que se habla, así que un modelo estático basta
y pesa una décima parte que uno animado.

| Script | Quién es | Dónde está en el juego | Qué recado lleva |
|---|---|---|---|
| `curro_alcalde.py` | Curro, el alcalde | La plaza de Montemayor | Pide 6 caracolas de la orilla del lago |
| `rosario_molinera.py` | Rosario, la del molino | El mirador, junto al molino | Da la cometa (planeador) |
| `ermitano.py` | El Ermitaño | La cumbre, junto a la ermita | Pide la campana de la isla |

## Convenios que comparten

- `# COORD_MODE: Z_UP`. Pies en **Z = 0**, la cara mira a **Y negativo**, X es el ancho.
- Altura total ~1,72 m (el juego los reescala con `alturaObjetivo`, pero las proporciones
  entre las piezas son las que mandan).
- Un prefijo por personaje (`Cu_`, `Ro_`, `Er_`) para localizar las piezas en el GLB.
- Colores en **lineal** (el visor los pasa a sRGB y además los aclara): la piel clara es
  `(0.50, 0.30, 0.20)`, no `(0.85, 0.68, 0.55)`.
- Pocos materiales y compartidos: cada material es una pieza al exportar.
- Sin suelo ni peana: en el juego se apoyan en el terreno.
