# Plan de FMSIM, simulador de fútbol

Documento común para Claude y ChatGPT. Si algo lo contradice, se le pregunta a Sebastian.

## Reglas de oro

1. **La física manda.** Nada se decide por dado ni se corrige a mano.
2. **La pelota es libre.** Nunca se pega, se imanta ni se mueve por código. Solo recibe fuerzas.
3. **Cero ayudas artificiales.** El jugador se mueve solo con la fuerza de sus articulaciones.
4. **Cero clipping visible.** Se mide en cada versión; hoy el límite es 5 mm entre jugadores.
5. **Las reglas del fútbol valen desde el inicio**, también en el entrenamiento.
6. **Sinceridad.** Lo que no se midió se dice. Nada se da por resuelto sin prueba.
7. **La gráfica va después.** Low poly y simple; la simulación corre sin dibujar.

## Decisiones tomadas

- Física: MuJoCo. Jolt queda como alternativa si no alcanza el rendimiento.
- Visual: visor de MuJoCo ahora, Godot 4 cuando los jugadores se muevan.
- Movimiento: entrenado con IA, usando capturas de movimiento como modelo.
- Táctica: programada, con visión y tiempo de reacción limitados.
- El partido se simula en vivo en la PC de Sebastian.
- Atributos de 1 a 99: 1 es el profesional más bajo, 50 el promedio y 99 el más alto. En esta etapa, todos en 50.
- Uso personal por ahora. Si se vende, se reentrena con capturas licenciadas.

## Pasos

| Paso | Qué incluye | Se aprueba si | Estado |
|---|---|---|---|
| 1. Pelota y cancha | Aire, efecto, pique, rodada, arcos, laboratorio | Coincide con datos reales | **Primera versión lista** |
| 1b. Reglamento base | Líneas, goles, laterales, córners, saques, reloj, árbitro automático | Detecta bien cada caso | **Primera versión lista.** Faltan faltas, manos, tarjetas y offside |
| 2. Cuerpo | Masas, articulaciones, choques, rendimiento con 22 | Tiempo real en la PC, sin clipping | **Prototipo listo. Medido en la PC: repartidos 1,3 a 1,5 x con control; los 22 chocando con control, justo en 1,0 x (no alcanza siempre)** |
| 3. Moverse | Correr, frenar, girar, caer, levantarse. Requiere alquilar GPU | Se mueve natural sin ayudas | **Versión provisoria, escrita a mano (sin IA): camina, trota, frena y gira sin ayudas.** Falta: correr de verdad (hoy llega a 2,5 m/s), moverse natural, caer y levantarse. La versión entrenada sigue pendiente |
| 4. Técnica | Conducir, controlar, pasar, patear, cabecear, con ambos pies | Lo logra solo por contacto | **Empezado: va a la pelota y patea hacia un objetivo con cualquiera de los dos pies, solo por contacto.** No regula la fuerza, no controla ni conduce |
| 5. Duelos y arquero | 1v1 con faltas y laterales, quite, carga, atajadas | Los choques se ven reales | Pendiente |
| 6. Equipo | 3v3, 5v5, 11v11, offside, posiciones | Juegan a ganar | Pendiente |
| 7. Partido completo | 90 minutos, tarjetas, cansancio | Estadísticas de fútbol real | Pendiente |

Antes de pagar GPU en el paso 3 hay que: medir los 22 en la PC, comparar con Jolt si no alcanza, y ver si un modelo público de movimiento sirve como base.

## Movimiento provisorio (hasta entrenar con IA)

- El jugador se mueve con un controlador escrito a mano (`fmsim/gait.py`): solo fuerza en sus articulaciones, sin empujes ni equilibrio de regalo.
- Sus números (cuánto levanta la pierna, dónde apoya, etc.) los encontró una búsqueda automática que prueba miles de variantes en la simulación. No es una red neuronal ni usa GPU.
- Sirve para ver jugadores moviéndose y para probar reglamento y técnica. No reemplaza la decisión de entrenar con capturas de movimiento: se ve rígido y es lento.

## Excepciones provisorias (pendientes de eliminar)

- **Colocar la pelota para reanudar.** Los jugadores todavía no van a buscar la pelota para reanudar, así que con el juego detenido el código pone la pelota en su lugar. Está en una sola función (`fmsim/restart.py`, `place_dead_ball`) y falla si la pelota está en juego. Se elimina cuando los jugadores puedan ir a buscarla (paso 3 o 4).
- **Experimentos de laboratorio** que empujan o lanzan por código: ver B1, B2 y B3 en `BUGS.md`.

## A decidir por Sebastian

- Presupuesto máximo de GPU.
- En la etapa 2, cómo se simulan los otros partidos de la liga: motor completo acelerado o modelo estadístico.
