"""Pruebas del generador metrico independiente de Dash."""

from itertools import permutations
from math import hypot

import pytest

from models.generador_grafos_metricos import generar_grafo_metrico


@pytest.mark.parametrize("n", range(3, 11))
@pytest.mark.parametrize("semilla", [0, 1, 22, 2026, 98765])
def test_grafo_generado_es_completo_positivo_y_metrico(n, semilla):
    resultado = generar_grafo_metrico(n, semilla=semilla)
    pesos, coordenadas = resultado["pesos"], resultado["coordenadas"]
    assert len(pesos) == n * (n - 1) // 2
    assert len(coordenadas) == n
    assert all(isinstance(v, int) and 1 <= v <= 99 for v in pesos.values())
    assert len({(p["x"], p["y"]) for p in coordenadas.values()}) == n
    for i, j, k in permutations(range(n), 3):

        def d(a, b):
            return pesos[f"{min(a, b)}:{max(a, b)}"]

        assert d(i, k) <= d(i, j) + d(j, k)


@pytest.mark.parametrize("n", range(3, 11))
def test_posiciones_no_se_superponen_en_la_cuadricula(n):
    puntos = list(generar_grafo_metrico(n, semilla=42)["coordenadas"].values())
    for i, a in enumerate(puntos):
        for b in puntos[i + 1 :]:
            assert hypot(a["x"] - b["x"], a["y"] - b["y"]) >= 14


def test_semilla_reproducible_y_distintos_ejemplos():
    primero = generar_grafo_metrico(10, semilla=17)
    assert primero == generar_grafo_metrico(10, semilla=17)
    assert primero["pesos"] != generar_grafo_metrico(10, semilla=18)["pesos"]


@pytest.mark.parametrize("cantidad", [2, 11, True, 3.0, "7", None])
def test_limites_del_generador(cantidad):
    with pytest.raises(ValueError):
        generar_grafo_metrico(cantidad)
