"""Generador reproducible de grafos metricos completos de hasta 10 vertices.

Los puntos se eligen sin reposicion en una cuadricula entera. Para cada par
se usa la distancia euclidiana redondeada hacia arriba. Si d es una metrica,
entonces ceil(d(x,z)) <= ceil(d(x,y)) + ceil(d(y,z)); por eso esta
construccion conserva la desigualdad triangular con pesos enteros.

Este modulo no depende de Dash ni de los grafos fijos de los laboratorios.
"""

from math import ceil, hypot
from random import Random

from models.contrato_grafo import (
    MAX_VERTICES as MAX_VERTICES_GENERADOR,
    MIN_VERTICES as MIN_VERTICES_GENERADOR,
    cantidad_valida,
)

LADO_CUADRICULA = 70


def generar_grafo_metrico(cantidad=MAX_VERTICES_GENERADOR, semilla=None):
    """Devolver pesos (0-based) y coordenadas para un grafo metrico completo.

    Con la misma semilla se obtiene el mismo grafo; sin semilla se genera
    uno nuevo en cada invocacion. Los puntos nunca coinciden.
    """
    if type(cantidad) is not int or not cantidad_valida(cantidad):
        raise ValueError("La cantidad debe ser un entero entre 3 y 10.")

    aleatorio = Random(semilla)
    lado = LADO_CUADRICULA + 1
    # Evitar nodos superpuestos en la vista previa (distancia minima 14).
    candidatos = list(range(lado * lado))
    aleatorio.shuffle(candidatos)
    puntos = []
    for candidato in candidatos:
        x, y = candidato % lado, candidato // lado
        if all(hypot(x - (p % lado), y - (p // lado)) >= 14 for p in puntos):
            puntos.append(candidato)
            if len(puntos) == cantidad:
                break
    if len(puntos) != cantidad:
        raise RuntimeError("No fue posible distribuir todos los vertices.")

    coordenadas = {
        str(i): {"x": punto % lado, "y": punto // lado}
        for i, punto in enumerate(puntos)
    }
    pesos = {}
    for i in range(cantidad):
        a = coordenadas[str(i)]
        for j in range(i + 1, cantidad):
            b = coordenadas[str(j)]
            pesos[f"{i}:{j}"] = ceil(hypot(a["x"] - b["x"], a["y"] - b["y"]))

    return {"pesos": pesos, "coordenadas": coordenadas}
