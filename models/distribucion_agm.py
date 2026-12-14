"""Distribucion circular del grafo que evita cruces en su AGM.

Este modulo solo prepara geometria para Cytoscape. El AGM se obtiene del
modelo matematico de Kruskal, sin recalcular pesos ni modificar las aristas.

En un arbol, un recorrido DFS agrupa consecutivamente los vertices de cada
subarbol. Colocarlos en ese orden sobre una circunferencia (o elipse convexa)
permite dibujar las aristas del arbol como segmentos sin cruces interiores.
"""

from itertools import combinations
from math import cos, isfinite, pi, sin

from models.kruskal import calcular_pasos


CENTRO = (400, 175)
RADIOS = (260, 170)


def posiciones_circulares(vertices, orden=None):
    """Posiciones deterministas: mismo orden de entrada, misma geometria."""
    vertices = list(vertices)
    orden = list(orden) if orden is not None else list(vertices)
    if len(orden) != len(vertices) or set(orden) != set(vertices):
        raise ValueError("El orden debe contener todos los vertices una sola vez.")
    n = len(orden)
    return {
        nombre: {
            "x": round(CENTRO[0] + RADIOS[0] * cos(-pi / 2 + 2 * pi * i / n), 2),
            "y": round(CENTRO[1] + RADIOS[1] * sin(-pi / 2 + 2 * pi * i / n), 2),
        }
        for i, nombre in enumerate(orden)
    }


def aristas_del_agm(vertices, aristas):
    """Extraer las aristas aceptadas usando exactamente Kruskal del proyecto."""
    vertices = list(vertices)
    aristas = [tuple(arista) for arista in aristas]
    pasos = calcular_pasos({"vertices": vertices, "aristas": aristas})
    aceptadas = pasos[-1]["estados"]
    resultado = [
        (u, v, peso)
        for u, v, peso in aristas
        if aceptadas.get(f"{u}-{v}") == "aceptada"
    ]
    if len(resultado) != len(vertices) - 1:
        raise ValueError("No se pudo construir el AGM esperado.")
    return resultado


def orden_circular_agm(vertices, aristas):
    """Recorrido DFS del AGM, estable frente a empates y cambios de etiquetas.

    Los subarboles quedan en bloques consecutivos del perimetro: ninguna
    pareja de aristas disjuntas del AGM alterna sus extremos en el circulo.
    """
    vertices = list(vertices)
    indice = {vertice: i for i, vertice in enumerate(vertices)}
    vecinos = {v: [] for v in vertices}
    for u, v, _ in aristas_del_agm(vertices, aristas):
        vecinos[u].append(v)
        vecinos[v].append(u)
    for vertice in vertices:
        vecinos[vertice].sort(key=indice.__getitem__)

    orden = []
    visitados = set()

    def recorrer(vertice):
        visitados.add(vertice)
        orden.append(vertice)
        for vecino in vecinos[vertice]:
            if vecino not in visitados:
                recorrer(vecino)

    recorrer(vertices[0])
    if len(orden) != len(vertices):
        raise ValueError("El AGM no conecta todos los vertices.")
    return orden


def posiciones_para_agm(vertices, aristas):
    """Organizar sin cruces el AGM; incluye todas las posiciones, no las aristas."""
    return posiciones_circulares(vertices, orden_circular_agm(vertices, aristas))


# ---------------------------------------------------------------------------
# Disposicion geometrica para grafos aleatorios
# ---------------------------------------------------------------------------


def posiciones_desde_coordenadas(vertices, coordenadas):
    """Conservar la geometria del generador, ampliandola para Cytoscape.

    Las coordenadas del generador son datos *geometricos*: los pesos se
    calcularon a partir de esas ubicaciones. No se reemplazan por un circulo.
    Una escala uniforme conserva orientaciones, formas y cruces/no cruces.
    """
    vertices = list(vertices)
    if not isinstance(coordenadas, dict) or len(vertices) < 2:
        raise ValueError("Se requieren coordenadas para todos los vertices.")
    puntos = {}
    for i, vertice in enumerate(vertices):
        dato = coordenadas.get(str(i))
        if not isinstance(dato, dict):
            raise ValueError("Faltan coordenadas de un vertice.")
        x = float(dato["x"])
        y = float(dato["y"])
        if not (isfinite(x) and isfinite(y)):
            raise ValueError("Las coordenadas deben ser finitas.")
        puntos[vertice] = (x, y)

    xs = [p[0] for p in puntos.values()]
    ys = [p[1] for p in puntos.values()]
    ancho = max(xs) - min(xs)
    alto = max(ys) - min(ys)
    if max(ancho, alto) == 0:
        raise ValueError("Los vertices no pueden coincidir.")

    # Escala ISOTROPICA: la forma de los puntos no se deforma.
    # Cytoscape aplicara fit y padding al mostrar las posiciones.
    escala = min(
        570 / ancho if ancho else float("inf"), 305 / alto if alto else float("inf")
    )
    centro_x = (max(xs) + min(xs)) / 2
    centro_y = (max(ys) + min(ys)) / 2
    return {
        vertice: {
            "x": round(400 + (x - centro_x) * escala, 4),
            "y": round(180 + (y - centro_y) * escala, 4),
        }
        for vertice, (x, y) in puntos.items()
    }


def cruces_del_agm(posiciones, aristas_agm):
    """Encontrar cruces interiores entre aristas DISJUNTAS del mismo AGM."""
    cruces = []

    def orientacion(a, b, c):
        return (b["x"] - a["x"]) * (c["y"] - a["y"]) - (b["y"] - a["y"]) * (
            c["x"] - a["x"]
        )

    for (u, v, _), (a, b, _) in combinations(aristas_agm, 2):
        if len({u, v, a, b}) != 4:
            continue
        p, q, r, s = (posiciones[n] for n in (u, v, a, b))
        o1, o2 = orientacion(p, q, r), orientacion(p, q, s)
        o3, o4 = orientacion(r, s, p), orientacion(r, s, q)
        if o1 * o2 < -1e-7 and o3 * o4 < -1e-7:
            cruces.append(((u, v), (a, b)))
    return cruces


def ajustar_geometria_sin_cruces(vertices, aristas, posiciones_base):
    """Conservar la forma aleatoria siempre que el AGM no se cruce.

    Un AGM de distancias euclidianas suele ser planar. El redondeo de los
    pesos o las ediciones manuales pueden alterar esa propiedad. En tal caso
    se hace la MENOR transicion gradual que consiga eliminar todos los cruces,
    tomando como destino seguro una distribucion planar por DFS. No se cambian
    los pesos, el AGM ni las coordenadas originales almacenadas en el estado.
    """
    arbol = aristas_del_agm(vertices, aristas)
    if not cruces_del_agm(posiciones_base, arbol):
        return posiciones_base
    destino = posiciones_para_agm(vertices, aristas)
    for paso in range(1, 101):
        proporcion = paso / 100
        candidatas = {
            vertice: {
                "x": round(
                    (1 - proporcion) * posiciones_base[vertice]["x"]
                    + proporcion * destino[vertice]["x"],
                    4,
                ),
                "y": round(
                    (1 - proporcion) * posiciones_base[vertice]["y"]
                    + proporcion * destino[vertice]["y"],
                    4,
                ),
            }
            for vertice in vertices
        }
        if not cruces_del_agm(candidatas, arbol):
            return candidatas
    return destino
