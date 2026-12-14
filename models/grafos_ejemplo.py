"""Ejemplo metrico reproducible de 3 a 10 vertices para el editor.

El grafo original de siete vertices es un subgrafo inducido inalterado.
Se agregan h, i y j como hojas unidas a vertices originales a traves
de una longitud positiva. La distancia extendida es la distancia del
ancla de origen al ancla de destino mas las longitudes de las ramas.

Esta construccion preserva la desigualdad triangular del grafo original
sin aproximar ni recalcular sus veintiun pesos.
"""

from models.grafo_data import PESOS_NUMERICOS

CANTIDAD_EJEMPLO = 10
CANTIDAD_ORIGINAL = 7

# Nuevo vertice (numero 1-based): (vertice original de anclaje, distancia a ese vertice).
ANCLAJES_NUEVOS = {
    8: (4, 7),  # h se une a d con costo 7
    9: (2, 8),  # i se une a b con costo 8
    10: (6, 6),  # j se une a f con costo 6
}


def _ancla_y_rama(numero):
    if 1 <= numero <= CANTIDAD_ORIGINAL:
        return numero, 0
    return ANCLAJES_NUEVOS[numero]


def distancia_ejemplo(u, v):
    """Distancia metrica en el grafo de 10 (indices 1-based)."""
    if not (1 <= u <= CANTIDAD_EJEMPLO and 1 <= v <= CANTIDAD_EJEMPLO):
        raise ValueError("Los indices deben estar entre 1 y 10.")
    if u == v:
        return 0
    if u <= CANTIDAD_ORIGINAL and v <= CANTIDAD_ORIGINAL:
        return PESOS_NUMERICOS[tuple(sorted((u, v)))]

    ancla_u, rama_u = _ancla_y_rama(u)
    ancla_v, rama_v = _ancla_y_rama(v)
    distancia_entre_anclas = (
        0 if ancla_u == ancla_v else PESOS_NUMERICOS[tuple(sorted((ancla_u, ancla_v)))]
    )
    return rama_u + distancia_entre_anclas + rama_v


# Claves de indices 1-based; deliberadamente independientes del estado de Dash.
PESOS_EJEMPLO_10 = {
    (u, v): distancia_ejemplo(u, v)
    for u in range(1, CANTIDAD_EJEMPLO + 1)
    for v in range(u + 1, CANTIDAD_EJEMPLO + 1)
}


def pesos_ejemplo_editor():
    """Copia mutable en formato de claves 0-based usado por el editor."""
    return {f"{u - 1}:{v - 1}": peso for (u, v), peso in PESOS_EJEMPLO_10.items()}
