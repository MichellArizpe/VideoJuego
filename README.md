# Bruma Cero

Aventura de plataformas y rescate en una estacion orbital. Recorre cinco sectores, elimina centinelas, recupera suministros y activa la consola para llegar al portal. Los mapas se guardan como archivos TMX compatibles con Tiled.

## Ejecutar

Requiere Python 3.10 o posterior.

```powershell
python -m pip install -r requirements.txt
python main.py
```

La primera ejecucion crea el atlas de tiles y los efectos y pistas ambientales WAV en `assets/`. Para comprobar los cinco mapas y las vistas principales sin abrir una ventana:

```powershell
python main.py --self-test
```

## Controles

- `A` / `D` mover y `W` saltar (configurable a flechas en Configuracion).
- El personaje permanece quieto hasta que pulses un control; el salto solo ocurre al pulsar `W` o `↑`.
- `X` o `F` disparar; `E` recoger objetos, activar la consola o usar el portal.
- El salto es opcional y solo ayuda a subir a las plataformas; el camino principal se completa caminando.
- Al pulsar JUGAR aparece una guia. Durante la partida, el indicador superior explica el objetivo actual y señala su direccion.
- La partida inicia en dificultad Cadete; Explorador y Veterano siguen disponibles en Configuracion.
- Usa los botones en pantalla para abrir la mochila, pausar, volver al menu o regresar de una pantalla.
- `Tab` tambien abre la mochila; flechas seleccionan objetos; `Enter` usa y `Q` descarta.
- No necesitas `Esc` para navegar. `O` tambien abre la configuracion desde la pausa.
- En menus, flechas para navegar y `Enter` para confirmar.

## Requisitos integrados

- Cinco mapas TMX amplios, con plataformas, transiciones y camara con seguimiento.
- Hojas PNG de sprites con cinco cuadros por estado del jugador (quieto, caminar, salto, disparo y daño), y cinco cuadros para cada tipo de enemigo.
- Enemigos caminantes, exploradores y drones, con patrulla, persecución y aviso arcade al detectar al jugador.
- Colisiones, disparo, salud, vidas, reinicio, victoria y derrota.
- Estadisticas de puntaje, tiempo, sector, salud, vidas y hostiles; tablero visible al pausar y al terminar.
- Musica chiptune de fondo apagada por defecto, con opcion para activarla; los efectos de 8 bits siguen sonando.
- Objetos recogibles: botiquines, municion, llaves y celdas; inventario para usar o descartar.
- Interruptor, puerta y plataforma movil como mecanismos interactivos.
- Tutorial inicial, camara de seguimiento y configuracion de volumen, resolucion, dificultad y controles.

## Entrega

El proyecto queda listo para inicializarse como repositorio Git y registrar avances en commits. La demostracion puede hacerse ejecutando `python main.py`.