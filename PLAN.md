# Plan de FMClaude, simulador de fútbol

Documento común para Claude y ChatGPT. Si algo lo contradice, se le pregunta a Sebastian.

## Reglas de oro

1. **La física manda.** Nada se decide por dado ni se corrige a mano.
2. **La pelota es libre.** Nunca se pega, se imanta ni se mueve por código. Solo recibe fuerzas.
3. **Ayudas mínimas y declaradas.** El cuerpo del jugador se mueve como un todo, empujado con fuerzas limitadas a lo que puede un futbolista (acelerar, frenar, doblar, girar). Las piernas y los brazos siguen siendo segmentos reales movidos por sus articulaciones. La pelota solo se mueve por contacto real. Cada ayuda se anota en este documento. (Cambiada el 25/12/2026 por decisión de Sebastian; antes era "cero ayudas".)
4. **Cero clipping visible.** Se mide en cada versión; hoy el límite es 5 mm entre jugadores.
5. **Las reglas del fútbol valen desde el inicio**, también en el entrenamiento.
6. **Sinceridad.** Lo que no se midió se dice. Nada se da por resuelto sin prueba.
7. **La gráfica va después.** Low poly y simple; la simulación corre sin dibujar.

## Decisiones tomadas

- Física: MuJoCo. Jolt queda como alternativa si no alcanza el rendimiento.
- Visual: visor de MuJoCo ahora, Godot 4 cuando los jugadores se muevan.
- Movimiento: jugador simplificado (`fmclaude/athlete.py`), sin IA y sin GPU alquilada. Decidido el 25/12/2026.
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
| 3. Moverse | Correr, frenar, girar, caer, levantarse | Se mueve natural y dentro de límites humanos | **Jugador simplificado listo: camina, trota y corre (hasta 7,5 m/s), frena y gira.** Los botines agarran el pasto y el pie apoyado casi no patina (0,1 a 0,6 m/s; antes hasta 2,8). Falta: caídas y levantarse (no se caen nunca). 22 jugadores moviéndose: cerca de 1,1 x del tiempo real (10 % más lento que antes) |
| 4. Técnica | Conducir, controlar, pasar, patear, cabecear, con ambos pies | Lo logra solo por contacto | **Empezado: va a la pelota, patea y pasa con cualquiera de los dos pies, por contacto real y regulando la fuerza. Los pases van rasantes y el que recibe amortigua la pelota.** Falta: tiro fuerte y controlado (hoy sale bien hasta 12 m/s; más fuerte sale irregular, porque el botín roza el pasto), elegir la altura, pase de primera, conducir, cabecear |
| 5. Duelos y arquero | 1v1 con faltas y laterales, quite, carga, atajadas | Los choques se ven reales | Pendiente |
| 6. Equipo | 3v3, 5v5, 11v11, offside, posiciones | Juegan a ganar | Pendiente |
| 7. Partido completo | 90 minutos, tarjetas, cansancio | Estadísticas de fútbol real | Pendiente |

No se alquila GPU (decisión de Sebastian, 25/12/2026). Todo corre en su PC.

## Jugador simplificado (ayudas declaradas)

- **Empuje del suelo.** Cuatro motores mueven la cadera (adelante, al costado, arriba y giro). Completan el empuje de los pies contra el piso: motores más botines, sumados, respetan el tope. Tienen tope: acelerar 6 m/s², frenar 6 m/s², doblar 5,5 m/s², velocidad máxima 7,5 m/s (menos de costado y hacia atrás). Son primeras estimaciones, sin fuente verificada.
- **No se caen.** La cadera queda siempre derecha. Las caídas y los tropiezos habrá que modelarlos aparte.
- **Botines con agarre (desde 0.5.4).** Los botines agarran el pasto de verdad. Las piernas siguen un patrón de pasos calculado y cada pie queda clavado donde cae. Las piernas cargan la mitad del peso; la otra mitad la sostiene el motor de la cadera.
- **Lo que sigue siendo física pura:** la pelota, el aire, los piques, los choques entre cuerpos y la patada (la pierna golpea la pelota de verdad, con el mismo tope de fuerza en cada articulación).
- El jugador anterior, que se equilibra solo (`fmclaude/gait.py`, `fmclaude/player.py`), queda guardado en los experimentos 15 a 17.

## Excepciones provisorias (pendientes de eliminar)

- **Colocar la pelota para reanudar.** Los jugadores todavía no van a buscar la pelota para reanudar, así que con el juego detenido el código pone la pelota en su lugar. Está en una sola función (`fmclaude/restart.py`, `place_dead_ball`) y falla si la pelota está en juego. Se elimina cuando los jugadores puedan ir a buscarla (paso 3 o 4).
- **Experimentos de laboratorio** que empujan o lanzan por código: ver B1, B2 y B3 en `BUGS.md`.

## A decidir por Sebastian

- En la etapa 2, cómo se simulan los otros partidos de la liga: motor completo acelerado o modelo estadístico.
