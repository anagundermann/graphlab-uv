"""Datos compartidos por los laboratorios de TSP métrico."""

from dataclasses import dataclass
from math import fsum, ulp

from models.contrato_grafo import diagnosticar_grafo
from models.grafo_data import ARISTAS, POSICIONES, VERTICES
from models.kruskal import PASOS, calcular_pasos

GRAFO_ORIGINAL = {"vertices": VERTICES, "aristas": ARISTAS, "posiciones": POSICIONES}


def sumar_pesos(pesos):
    pesos = tuple(pesos)
    return sum(pesos) if all(type(peso) is int for peso in pesos) else fsum(pesos)


def costos_iguales(a, b):
    if type(a) is int and type(b) is int:
        return a == b
    # Acumula el margen de redondeo de las comparaciones del contrato en un recorrido.
    return abs(a - b) <= 64 * ulp(max(abs(a), abs(b)))


def escalar_pesos_exactos(pesos):
    """Expresar pesos binarios con un denominador común, sin redondear sumas."""
    razones = {clave: peso.as_integer_ratio() for clave, peso in pesos.items()}
    denominador = max((divisor for _, divisor in razones.values()), default=1)
    enteros = {
        clave: numerador * (denominador // divisor)
        for clave, (numerador, divisor) in razones.items()
    }
    return enteros, denominador


@dataclass(frozen=True)
class InstanciaTSP:
    vertices: tuple
    posiciones: dict
    pesos: dict
    aristas_arbol: tuple
    datos_arbol: dict
    peso_arbol: int | float
    grados_arbol: dict

    @property
    def peso_doble(self):
        return 2 * self.peso_arbol

    def costo_camino(self, camino):
        return sumar_pesos(
            self.pesos[frozenset(par)] for par in zip(camino, camino[1:])
        )


def impedimento_tsp(info, laboratorio="Este laboratorio"):
    if not info["conexo"]:
        return f"El grafo está desconectado. {laboratorio} requiere un grafo métrico completo."
    if not info["completo"]:
        return f"{laboratorio} requiere un grafo completo."
    if not info["metrico"]:
        return (
            f"{laboratorio} requiere que los pesos cumplan la desigualdad triangular."
        )
    return None


def preparar_instancia(grafo=None):
    datos = GRAFO_ORIGINAL if grafo is None else grafo
    info = diagnosticar_grafo(datos, requiere_posiciones=True)
    motivo = impedimento_tsp(info)
    if motivo:
        raise ValueError(motivo)
    pasos = PASOS if grafo is None else calcular_pasos(datos)
    arbol = tuple(
        paso["arista"]
        for paso in pasos[1:]
        if paso["estados"][paso["actual"]] == "aceptada"
    )
    return InstanciaTSP(
        vertices=tuple(datos["vertices"]),
        posiciones=datos["posiciones"],
        pesos={frozenset((u, v)): peso for u, v, peso in datos["aristas"]},
        aristas_arbol=arbol,
        datos_arbol={frozenset((u, v)): (u, v, peso) for u, v, peso in arbol},
        peso_arbol=sumar_pesos(peso for _, _, peso in arbol),
        grados_arbol={
            v: sum(v in (u, w) for u, w, _ in arbol) for v in datos["vertices"]
        },
    )
