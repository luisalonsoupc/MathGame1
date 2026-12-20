# MathGame1

Juego multijugador para móviles. Una persona crea la partida y comparte el código;
los demás se unen con su propio nombre. La sala muestra el total de jugadores y
quién sigue en línea. El creador puede iniciar cuando haya al menos dos conectados;
solo esos jugadores participarán.
La pantalla inicial muestra los códigos de las partidas que todavía no han
empezado y destaca la opción de unirse mientras haya alguna disponible.
Si aún no se ha creado ninguna partida, muestra el logotipo, el nombre y la
opción de crear una.

## Ejecutar

Con Python 3.10 o posterior, instala las dependencias con
`pip install -r requirements.txt` y ejecuta
`python MathGame1.py`. Abre la dirección mostrada por el servidor, o
`http://localhost:8080` en el mismo ordenador.

Para desplegarlo en Render, crea un **Web Service** con este repositorio,
entorno Python, comando de instalación `pip install -r requirements.txt` y
comando de inicio `python MathGame1.py`. La aplicación escucha en `0.0.0.0`
y utiliza el puerto indicado por la variable `PORT`.

Las partidas se guardan exclusivamente en la memoria del proceso: se pierden
cuando el servicio se reinicia o se vuelve a desplegar. Utiliza una sola
instancia y un solo proceso; las partidas no se comparten entre instancias.
Render puede suspender los servicios inactivos según el plan contratado.
El código permite unirse antes de empezar. La dirección personal de la página
identifica al jugador: no la compartas; comparte solo el código.
Si un jugador se desconecta, dispone de unos segundos para reconectarse; si
no vuelve, se elimina de la partida. En la sala de espera, el creador también
puede iniciar antes de que venza ese plazo: los jugadores desconectados se
excluyen de esa partida. Si el creador abandona la sala de espera, el siguiente
jugador pasa a ser el creador. Durante la partida, si solo queda un jugador,
la partida termina y se muestran sus resultados.

## Reglas aplicadas

- Al crear una partida se puede elegir un tablero cuadrado o hexagonal. El
  hexagonal tiene siete columnas con 4, 5, 5, 6, 5, 5 y 4 hexágonos; sus ocho
  puertas están en las columnas 1 (hexágonos 1 y 3), 3 (5), 4 (2 y 4),
  5 (5) y 7 (1 y 3), numeradas de arriba abajo. Secuencias, grupos y
  calaveras usan sus vecinos hexagonales, con un máximo de seis.
- La partida termina cuando todos los tableros tienen ocupadas sus casillas
  sin puerta, aunque queden puertas vacías.
- Todos juegan una vez por turno. Si no se limita el tiempo por turno, al
  terminar todos sus jugadas se avanza automáticamente al siguiente turno.
  Con límite de tiempo por turno, cada jugador debe pulsar «Continuar» antes
  del siguiente turno o de ver los resultados finales. En ese caso también se
  puede fijar una espera máxima compartida para continuar; al agotarse, se
  avanza aunque falten confirmaciones. Un jugador sin casillas libres del
  tipo de la tirada pasa, pero puede seguir colocando calaveras en tableros ajenos.
- El límite de segundos por turno es opcional. Todos los jugadores comparten
  la cuenta atrás, aunque cada uno solo ve su propio cronómetro. Este comienza
  al iniciarse el turno, después de las confirmaciones o al agotarse la espera
  para continuar. Al agotarse, el servidor juega por quienes aún no lo han
  hecho: elige al azar un número válido y una casilla válida vacía, o coloca
  una calavera en una casilla válida aleatoria del tablero asignado.
- La llave obliga a usar una puerta. El corazón permite escoger del 1 al 15,
  también cuando sale junto con la llave; en ese caso se usa una puerta.
  La calavera prevalece sobre ambos y asigna aleatoriamente a cada jugador el tablero de otra persona,
  sin mostrar su identidad; ese tablero tiene un fondo oscuro para distinguirlo.
  Si el tablero asignado no tiene casillas normales libres, ese jugador pasa.
- Los tres dados muestran puntos para los valores numéricos y su símbolo
  correspondiente cuando aparece una llave, un corazón o una calavera. Al
  salir una calavera, los otros dos dados se tachan porque no se aplican.
- Se repite una tirada normal o con llave si ningún jugador puede usarla.
- En las tiradas numéricas, cada jugador calcula un número válido y lo elige
  entre los botones del 1 al 15 antes de seleccionar una casilla. Si se
  equivoca, se coloca un número válido al azar en una casilla válida vacía,
  también elegida al azar.
- Una secuencia es un camino de números adyacentes que aumenta de uno en
  uno. Solo puntúa la secuencia más larga, con un punto por cada casilla;
  una casilla aislada no puntúa. En el tablero cuadrado la adyacencia incluye
  horizontal, vertical y diagonal; en el hexagonal incluye sus seis vecinos.
  Al finalizar se muestra la clasificación con el desglose de
  puntos y un botón para consultar el tablero de cada jugador, junto con su
  puntuación total y desglosada. En esos tableros se muestra en verde la
  secuencia puntuable y con líneas grises discontinuas las secuencias completas
  más cortas de al menos tres casillas.
- Cada valor con al menos un grupo conectado de tres o más casillas iguales
  aporta tres puntos, una sola vez por valor. Cada calavera aporta dos puntos
  si tiene un 9 adyacente, y resta dos en caso contrario. Los empates se
  anuncian como tales. Los grupos se muestran con un color distinto para cada
  número, las calaveras positivas con fondo verde y las negativas con una
  cruz roja.

Para ejecutar las pruebas: `python -m unittest test_MathGame1`.
