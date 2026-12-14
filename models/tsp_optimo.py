"""TSP exacto por Held–Karp, con presupuesto y caché acotados."""

from functools import lru_cache

from models.contrato_grafo import diagnosticar_grafo, validar_grafo
from models.instancia_tsp import GRAFO_ORIGINAL, escalar_pesos_exactos, sumar_pesos

MAX_ESTADOS = 2304
MAX_TRANSICIONES = 9225  # Incluye hasta nueve cierres hacia el origen.
MENSAJE_SIN_OPTIMO = "Óptimo exacto no calculado"


def costo_circuito(circuito, grafo=None):
    datos = GRAFO_ORIGINAL if grafo is None else grafo
    validar_grafo(datos)
    pesos = {frozenset((u, v)): peso for u, v, peso in datos["aristas"]}
    return sumar_pesos(pesos[frozenset(par)] for par in zip(circuito, circuito[1:]))


@lru_cache(maxsize=64)
def _held_karp(matriz):
    """Cada estado conserva el menor costo al visitar una máscara y su predecesor."""
    n = len(matriz)
    enteros, denominador = escalar_pesos_exactos(
        {
            (i, j): peso
            for i, fila in enumerate(matriz)
            for j, peso in enumerate(fila)
            if i < j and peso is not None
        }
    )
    pesos = [[enteros.get((min(i, j), max(i, j))) for j in range(n)] for i in range(n)]
    ultimo_mask = (1 << (n - 1)) - 1
    dp = {}
    for ultimo in range(1, n):
        if pesos[0][ultimo] is not None:
            dp[1 << (ultimo - 1), ultimo] = pesos[0][ultimo], 0

    for mascara in range(1, ultimo_mask + 1):
        for ultimo in range(1, n):
            bit = 1 << (ultimo - 1)
            if not mascara & bit or mascara == bit:
                continue
            anterior = mascara ^ bit
            mejor = min(
                (
                    (dp[anterior, previo][0] + pesos[previo][ultimo], previo)
                    for previo in range(1, n)
                    if (anterior, previo) in dp and pesos[previo][ultimo] is not None
                ),
                default=None,
            )
            if mejor is not None:
                dp[mascara, ultimo] = mejor

    final = min(
        (
            (dp[ultimo_mask, v][0] + pesos[v][0], v)
            for v in range(1, n)
            if (ultimo_mask, v) in dp and pesos[v][0] is not None
        ),
        default=None,
    )
    if final is None:
        return None, None
    costo, ultimo = final
    camino = [0]
    mascara = ultimo_mask
    while ultimo:
        camino.append(ultimo)
        previo = dp[mascara, ultimo][1]
        mascara ^= 1 << (ultimo - 1)
        ultimo = previo
    camino.append(0)
    cociente, resto = divmod(costo, denominador)
    return (costo / denominador if resto else cociente), tuple(reversed(camino))


def resolver_tsp_exacto(grafo=None, *, presupuesto=MAX_TRANSICIONES):
    """Distinguir un óptimo, la ausencia de ciclo y un cálculo fuera del presupuesto."""
    datos = GRAFO_ORIGINAL if grafo is None else grafo
    validar_grafo(datos)
    vertices = datos["vertices"]
    m = len(vertices) - 1
    estados = m * 2 ** (m - 1)
    transiciones = m * (m - 1) * 2 ** (m - 2) + m
    if estados > MAX_ESTADOS or transiciones > min(presupuesto, MAX_TRANSICIONES):
        return "presupuesto", None, None
    indice = {v: i for i, v in enumerate(vertices)}
    matriz = [
        [0 if i == j else None for j in range(len(vertices))]
        for i in range(len(vertices))
    ]
    for u, v, peso in datos["aristas"]:
        i, j = indice[u], indice[v]
        matriz[i][j] = matriz[j][i] = peso
    costo, camino = _held_karp(tuple(map(tuple, matriz)))
    if camino is None:
        return "sin_ciclo", None, None
    return "optimo", costo, [vertices[i] for i in camino]


def obtener_optimo_exacto(grafo=None, *, presupuesto=MAX_TRANSICIONES):
    _, costo, camino = resolver_tsp_exacto(grafo, presupuesto=presupuesto)
    return costo, camino


def es_metrico():
    return diagnosticar_grafo(GRAFO_ORIGINAL)["metrico"] is True


COSTO_OPTIMO, CIRCUITO_OPTIMO = obtener_optimo_exacto()
METRICO = es_metrico()


def porcentaje_error(valor, optimo):
    if optimo is None or optimo <= 0:
        return "No disponible"
    return f"{max(0, 100 * (valor - optimo) / optimo):.2f}".replace(".", ",") + " %"
