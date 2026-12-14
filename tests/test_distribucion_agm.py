"""Comprobar que el AGM conserva la matematica y no tiene cruces visuales."""

from itertools import combinations

import pytest

from models.distribucion_agm import (
    aristas_del_agm,
    orden_circular_agm,
    posiciones_circulares,
)
from models.grafo_activo import construir_grafo_activo
from models.grafo_personalizado import (
    ajustar_estado,
    crear_estado_aleatorio,
    crear_estado_inicial,
    crear_estado_vacio,
    diagnostico_grafo,
    guardar_pesos,
    posiciones_para_vista,
)
from models.kruskal import calcular_pasos


def _cruza(p, q, r, s):
    """Solo cruces interiores entre segmentos con extremos distintos."""

    def orientacion(a, b, c):
        return (b["x"] - a["x"]) * (c["y"] - a["y"]) - (b["y"] - a["y"]) * (
            c["x"] - a["x"]
        )

    return (
        orientacion(p, q, r) * orientacion(p, q, s) < -1e-7
        and orientacion(r, s, p) * orientacion(r, s, q) < -1e-7
    )


def verificar_agm_sin_cruces(estado):
    activo = construir_grafo_activo(estado)
    posiciones = posiciones_para_vista(estado)
    assert posiciones == activo["posiciones"]
    assert set(posiciones) == set(activo["vertices"])
    arbol = aristas_del_agm(activo["vertices"], activo["aristas"])
    assert len(arbol) == len(activo["vertices"]) - 1
    assert sum(p for _, _, p in arbol) == calcular_pasos(activo)[-1]["peso_total"]
    for (u, v, _), (r, s, _) in combinations(arbol, 2):
        if len({u, v, r, s}) == 4:
            assert not _cruza(
                posiciones[u], posiciones[v], posiciones[r], posiciones[s]
            ), (len(activo["vertices"]), (u, v), (r, s))
    return arbol


@pytest.mark.parametrize("cantidad", range(3, 11))
@pytest.mark.parametrize("formato", ["letras", "numeros"])
def test_ejemplos_sin_cruces_y_con_mismos_pesos(cantidad, formato):
    estado = ajustar_estado(crear_estado_inicial(), cantidad, formato)
    grafo = verificar_agm_sin_cruces(estado)
    assert diagnostico_grafo(estado)["metrico"] is True
    assert len(grafo) == cantidad - 1


@pytest.mark.parametrize("cantidad", range(3, 11))
def test_aleatorios_sin_cruces_para_multiples_semillas(cantidad):
    inicial = ajustar_estado(crear_estado_inicial(), cantidad, "letras")
    for semilla in (0, 1, 7, 42, 2026, 2027, 98765):
        estado = crear_estado_aleatorio(inicial, semilla=semilla)
        verificar_agm_sin_cruces(estado)
        assert estado["coordenadas"] is not None


def test_orden_esperado_del_ejemplo_y_costo_original():
    base = crear_estado_inicial()
    grafo = construir_grafo_activo(base)
    assert orden_circular_agm(grafo["vertices"], grafo["aristas"]) == [
        "a",
        "c",
        "b",
        "d",
        "e",
        "g",
        "f",
    ]
    assert sum(p for _, _, p in verificar_agm_sin_cruces(base)) == 64
    nueve = ajustar_estado(base, 9, "letras")
    grafo_nueve = construir_grafo_activo(nueve)
    assert orden_circular_agm(grafo_nueve["vertices"], grafo_nueve["aristas"]) == [
        "a",
        "c",
        "b",
        "i",
        "d",
        "e",
        "g",
        "f",
        "h",
    ]
    assert sum(p for _, _, p in verificar_agm_sin_cruces(nueve)) == 79


def test_matriz_incompleta_mantiene_circulo_convencional():
    estado = ajustar_estado(crear_estado_vacio(crear_estado_inicial()), 9, "letras")
    vertices = [chr(ord("a") + i) for i in range(9)]
    assert posiciones_para_vista(estado) == posiciones_circulares(vertices)
    parcial = guardar_pesos(estado, [(0, 1, 10), (1, 2, 8)])
    assert posiciones_para_vista(parcial) == posiciones_circulares(vertices)
    assert diagnostico_grafo(parcial)["metrico"] is None


def test_matriz_manual_completa_organiza_automaticamente_y_no_mueve_los_pesos():
    base = ajustar_estado(crear_estado_vacio(crear_estado_inicial()), 5, "letras")
    # Metrica de puntos sobre una linea: |i-j| + 1.
    datos = [(i, j, abs(i - j) + 1) for i in range(5) for j in range(i + 1, 5)]
    completo = guardar_pesos(base, datos)
    copia_pesos = dict(completo["pesos"])
    verificar_agm_sin_cruces(completo)
    assert completo["pesos"] == copia_pesos
    assert diagnostico_grafo(completo)["metrico"] is True


def test_matriz_completa_no_metrica_tambien_puede_mostrar_agm():
    # La desigualdad triangular no es necesaria para encontrar un AGM.
    editado = guardar_pesos(crear_estado_inicial(), [(0, 1, 999)])
    assert diagnostico_grafo(editado)["metrico"] is False
    vertices = [chr(ord("a") + i) for i in range(7)]
    aristas = [
        (vertices[i], vertices[j], editado["pesos"][f"{i}:{j}"])
        for i in range(7)
        for j in range(i + 1, 7)
    ]
    posiciones = posiciones_para_vista(editado)
    agm = aristas_del_agm(vertices, aristas)
    for (u, v, _), (r, s, _) in combinations(agm, 2):
        if len({u, v, r, s}) == 4:
            assert not _cruza(
                posiciones[u], posiciones[v], posiciones[r], posiciones[s]
            )


def test_grafo_activo_guarda_coordenadas_independientes_de_la_edicion():
    base = crear_estado_inicial()
    activo = construir_grafo_activo(base)
    coordenadas = {nombre: dict(p) for nombre, p in activo["posiciones"].items()}
    cambiado = guardar_pesos(base, [(0, 1, 999)])
    assert activo["posiciones"] == coordenadas
    assert cambiado["pesos"] != base["pesos"]
    assert activo["posiciones"] == posiciones_para_vista(base)


def test_reordenamiento_de_etiquetas_no_pierde_el_agm():
    estado = ajustar_estado(
        crear_estado_aleatorio(crear_estado_inicial(), semilla=10), 10, "numeros"
    )
    verificar_agm_sin_cruces(estado)
    assert set(posiciones_para_vista(estado)) == {str(i) for i in range(1, 11)}
