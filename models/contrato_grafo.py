"""Contrato de grafos simples no dirigidos y de los datos del editor."""

from itertools import combinations
from math import ulp
from sys import float_info

MIN_VERTICES = 3
MAX_VERTICES = 10
MAX_ARISTAS = MAX_VERTICES * (MAX_VERTICES - 1) // 2
MIN_PESO = 1e-12
MAX_PESO = 10**12
MAX_COORDENADA = 10**6
TOLERANCIA_TRIANGULAR_ULP = 4
FORMATOS_VERTICES = ("letras", "numeros")
ORIGENES = ("ejemplo", "vacio", "aleatorio", "edicion")
CLAVES_MATRIZ = frozenset(f"{i}:{j}" for i, j in combinations(range(MAX_VERTICES), 2))
CAMPOS_EDITOR = {
    "cantidad",
    "formato",
    "pesos",
    "revision",
    "origen",
    "editado",
    "coordenadas",
    "rotacion_grados",
}
CAMPOS_GRAFO = {"vertices", "aristas", "posiciones", "cantidad", "tipo", "origen"}


def cantidad_valida(cantidad):
    return (
        type(cantidad) in (int, float)
        and MIN_VERTICES <= cantidad <= MAX_VERTICES
        and cantidad == int(cantidad)
    )


def numero_finito(valor):
    return type(valor) in (int, float) and -float_info.max <= valor <= float_info.max


def peso_valido(peso):
    # Los límites también excluyen NaN e infinitos sin convertir enteros grandes.
    return type(peso) in (int, float) and MIN_PESO <= peso <= MAX_PESO


def _validar_posiciones(posiciones, identificadores):
    if (
        not isinstance(posiciones, dict)
        or len(posiciones) != len(identificadores)
        or posiciones.keys() != identificadores
    ):
        raise ValueError("Se requiere una posición por vértice.")
    for punto in posiciones.values():
        if not isinstance(punto, dict) or len(punto) != 2 or punto.keys() != {"x", "y"}:
            raise ValueError("Cada posición debe contener coordenadas x e y.")
        if any(
            type(valor) not in (int, float)
            or not -MAX_COORDENADA <= valor <= MAX_COORDENADA
            for valor in punto.values()
        ):
            raise ValueError(
                "Las coordenadas deben ser numéricas, finitas y estar dentro del rango."
            )


def validar_grafo(grafo, *, requiere_posiciones=False):
    """Validar estructura y dominio de pesos, sin exigir hipótesis de TSP o AGM."""
    if (
        not isinstance(grafo, dict)
        or len(grafo) > len(CAMPOS_GRAFO)
        or not grafo.keys() <= CAMPOS_GRAFO
    ):
        raise ValueError("La estructura del grafo no es válida.")
    vertices, aristas = grafo.get("vertices"), grafo.get("aristas")
    if not isinstance(vertices, (list, tuple)) or not cantidad_valida(len(vertices)):
        raise ValueError("El grafo debe tener entre 3 y 10 vértices.")
    if any(
        not isinstance(v, str)
        or not 1 <= len(v) <= 32
        or not all(c.isalnum() or c == "_" for c in v)
        for v in vertices
    ):
        raise ValueError(
            "Usa identificadores de hasta 32 letras, números o guiones bajos."
        )
    identificadores = set(vertices)
    cantidad = len(vertices)
    if len(identificadores) != cantidad:
        raise ValueError("Los identificadores de vértices deben ser únicos.")
    if "cantidad" in grafo and (
        type(grafo["cantidad"]) is not int or grafo["cantidad"] != cantidad
    ):
        raise ValueError("La cantidad declarada no coincide con los vértices.")
    if grafo.get("tipo", "personalizado") != "personalizado" or (
        grafo.get("origen", "edicion") not in ORIGENES
    ):
        raise ValueError("Los metadatos del grafo no son válidos.")
    if requiere_posiciones or "posiciones" in grafo:
        _validar_posiciones(grafo.get("posiciones"), identificadores)
    if (
        not isinstance(aristas, (list, tuple))
        or len(aristas) > cantidad * (cantidad - 1) // 2
    ):
        raise ValueError(
            "La cantidad de aristas excede el máximo para esos vértices o no es válida."
        )
    pares = set()
    for arista in aristas:
        if not isinstance(arista, (list, tuple)) or len(arista) != 3:
            raise ValueError("Cada arista debe contener dos extremos y un peso.")
        u, v, peso = arista
        if not all(
            isinstance(extremo, str) and len(extremo) <= 32 for extremo in (u, v)
        ):
            raise ValueError(
                "Los extremos de una arista deben ser identificadores válidos."
            )
        if u == v or u not in identificadores or v not in identificadores:
            raise ValueError("Cada arista debe unir dos vértices distintos del grafo.")
        par = frozenset((u, v))
        if par in pares:
            raise ValueError("El grafo contiene una arista duplicada.")
        if not peso_valido(peso):
            raise ValueError(
                f"El peso de cada arista debe estar entre {MIN_PESO:g} y {MAX_PESO:g}."
            )
        pares.add(par)


def validar_estado_editor(estado):
    """Validar el borrador, incluidas las celdas ocultas de la matriz de 10."""
    if (
        not isinstance(estado, dict)
        or len(estado) > len(CAMPOS_EDITOR)
        or not estado.keys() <= CAMPOS_EDITOR
        or not cantidad_valida(estado.get("cantidad"))
        or estado.get("formato") not in FORMATOS_VERTICES
    ):
        raise ValueError("El estado del editor tiene una estructura inválida.")
    revision = estado.get("revision", 0)
    rotacion = estado.get("rotacion_grados", 0)
    if (
        type(revision) is not int
        or not 0 <= revision < 2**53
        or type(rotacion) is not int
        or not 0 <= rotacion < 360
        or rotacion % 45
        or type(estado.get("editado", False)) is not bool
        or estado.get("origen", "edicion") not in ORIGENES
    ):
        raise ValueError("Los metadatos del editor no son válidos.")
    pesos = estado.get("pesos")
    if (
        not isinstance(pesos, dict)
        or len(pesos) > MAX_ARISTAS
        or not pesos.keys() <= CLAVES_MATRIZ
        or any(
            valor is not None and not numero_finito(valor) for valor in pesos.values()
        )
    ):
        raise ValueError("La matriz de pesos tiene una estructura inválida.")
    coordenadas = estado.get("coordenadas")
    if coordenadas is not None:
        _validar_posiciones(coordenadas, {str(i) for i in range(MAX_VERTICES)})


def diagnosticar_grafo(grafo, *, requiere_posiciones=False):
    """Evaluar conectividad, completitud y desigualdad triangular por separado."""
    validar_grafo(grafo, requiere_posiciones=requiere_posiciones)
    vertices = grafo["vertices"]
    aristas = grafo["aristas"]
    vecinos = {v: {} for v in vertices}
    for u, v, peso in aristas:
        vecinos[u][v] = vecinos[v][u] = peso

    visitados = {vertices[0]}
    pendientes = [vertices[0]]
    while pendientes:
        for vecino in vecinos[pendientes.pop()]:
            if vecino not in visitados:
                visitados.add(vecino)
                pendientes.append(vecino)

    cantidad = len(vertices)
    posibles = cantidad * (cantidad - 1) // 2
    completo = len(aristas) == posibles
    violacion = _primera_violacion(vertices, vecinos) if completo else None
    return {
        "cantidad": cantidad,
        "aristas": len(aristas),
        "aristas_posibles": posibles,
        "conexo": len(visitados) == cantidad,
        "completo": completo,
        "metrico": violacion is None if completo else None,
        "violacion_triangular": violacion,
    }


def _primera_violacion(vertices, vecinos):
    for u, v in combinations(vertices, 2):
        directa = vecinos[u][v]
        for via in vertices:
            if via in (u, v):
                continue
            tramo_a, tramo_b = vecinos[u][via], vecinos[via][v]
            suma = tramo_a + tramo_b
            # Para pesos enteros la desigualdad se evalúa con aritmética exacta.
            tolerancia = (
                0
                if type(directa) is int and type(suma) is int
                else TOLERANCIA_TRIANGULAR_ULP * ulp(max(directa, suma))
            )
            if directa - suma > tolerancia:
                return {
                    "origen": u,
                    "destino": v,
                    "via": via,
                    "directa": directa,
                    "tramo_a": tramo_a,
                    "tramo_b": tramo_b,
                }
    return None
