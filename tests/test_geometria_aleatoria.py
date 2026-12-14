"""Geometria real del generador, original intacto y AGM visual sin cruces."""

from copy import deepcopy
from itertools import combinations
from math import hypot

import pytest

from models.distribucion_agm import (
    ajustar_geometria_sin_cruces,
    aristas_del_agm,
    cruces_del_agm,
    posiciones_desde_coordenadas,
)
from models.grafo_activo import construir_grafo_activo
from models.grafo_data import POSICIONES, VERTICES
from models.grafo_personalizado import (
    ajustar_estado,
    crear_estado_aleatorio,
    crear_estado_inicial,
    guardar_pesos,
    posiciones_para_vista,
    restaurar_ejemplo,
)


def test_original_siete_conserva_las_posiciones_historicas():
    estado = crear_estado_inicial()
    assert posiciones_para_vista(estado) == POSICIONES
    assert construir_grafo_activo(estado)["posiciones"] == POSICIONES
    activo = construir_grafo_activo(estado)
    assert not cruces_del_agm(
        POSICIONES, aristas_del_agm(activo["vertices"], activo["aristas"])
    )


@pytest.mark.parametrize("formato", ["letras", "numeros"])
def test_restaurar_siete_tras_aleatorio_recupera_geometria_original(formato):
    base = ajustar_estado(crear_estado_inicial(), 9, formato)
    generado = crear_estado_aleatorio(base, semilla=123)
    cambiado = ajustar_estado(generado, 7, formato)
    restaurado = restaurar_ejemplo(cambiado)
    esperadas = {
        (VERTICES[i] if formato == "letras" else str(i + 1)): dict(POSICIONES[v])
        for i, v in enumerate(VERTICES)
    }
    assert posiciones_para_vista(restaurado) == esperadas
    assert construir_grafo_activo(restaurado)["posiciones"] == esperadas


@pytest.mark.parametrize("cantidad", [7, 8, 9, 10])
@pytest.mark.parametrize("semilla", [0, 1, 7, 42, 2026, 2027, 98765])
def test_aleatorio_mantiene_geometria_y_agm_sin_cruces(cantidad, semilla):
    estado = crear_estado_aleatorio(
        ajustar_estado(crear_estado_inicial(), cantidad, "letras"),
        semilla=semilla,
    )
    pesos_originales = deepcopy(estado["pesos"])
    coordenadas_originales = deepcopy(estado["coordenadas"])
    posiciones = posiciones_para_vista(estado)
    activo = construir_grafo_activo(estado)
    arbol = aristas_del_agm(activo["vertices"], activo["aristas"])
    assert not cruces_del_agm(posiciones, arbol)
    assert activo["posiciones"] == posiciones
    assert estado["pesos"] == pesos_originales
    assert estado["coordenadas"] == coordenadas_originales

    # Cuando no hay cruces, las distancias visuales conservan las proporciones
    # geometricas originales: no se intercambian solo etiquetas en un circulo.
    naturales = posiciones_desde_coordenadas(activo["vertices"], coordenadas_originales)
    if not cruces_del_agm(naturales, arbol):
        assert posiciones == naturales
        primeros = activo["vertices"][:3]
        a, b, c = primeros

        def distancia(p, q, puntos):
            return hypot(
                puntos[p]["x"] - puntos[q]["x"], puntos[p]["y"] - puntos[q]["y"]
            )

        # Cuatro decimales de redondeo causan diferencias muy pequenas.
        origen = {
            v: coordenadas_originales[str(i)] for i, v in enumerate(activo["vertices"])
        }
        ratio_original = distancia(a, b, origen) / distancia(a, c, origen)
        ratio_vista = distancia(a, b, posiciones) / distancia(a, c, posiciones)
        assert ratio_vista == pytest.approx(ratio_original, rel=1e-4)


def test_distintas_semillas_no_son_el_mismo_circulo_reetiquetado():
    base = ajustar_estado(crear_estado_inicial(), 9, "letras")
    p1 = posiciones_para_vista(crear_estado_aleatorio(base, semilla=2026))
    p2 = posiciones_para_vista(crear_estado_aleatorio(base, semilla=2027))
    # Un simple intercambio de etiquetas deja el MISMO conjunto de puntos.
    puntos1 = {(p["x"], p["y"]) for p in p1.values()}
    puntos2 = {(p["x"], p["y"]) for p in p2.values()}
    assert puntos1 != puntos2
    assert len(puntos1) == len(puntos2) == 9


def test_un_cruce_real_desencadena_ajuste_sin_alterar_aristas():
    vertices = ["a", "b", "c", "d"]
    aristas = [
        ("a", "b", 1),
        ("c", "d", 1),
        ("b", "c", 2),
        ("a", "c", 4),
        ("a", "d", 4),
        ("b", "d", 4),
    ]
    posiciones = {
        "a": {"x": 100, "y": 100},
        "b": {"x": 500, "y": 420},
        "c": {"x": 100, "y": 420},
        "d": {"x": 500, "y": 100},
    }
    arbol = aristas_del_agm(vertices, aristas)
    assert cruces_del_agm(posiciones, arbol)
    original = deepcopy(posiciones)
    ajustado = ajustar_geometria_sin_cruces(vertices, aristas, posiciones)
    assert not cruces_del_agm(ajustado, arbol)
    assert posiciones == original
    assert aristas_del_agm(vertices, aristas) == arbol


def test_al_editar_pesos_aleatorios_se_revisa_el_agm_sin_mover_datos():
    estado = crear_estado_aleatorio(crear_estado_inicial(), semilla=42)
    editado = guardar_pesos(estado, [(0, 1, 999)])
    assert editado["coordenadas"] == estado["coordenadas"]
    posiciones = posiciones_para_vista(editado)
    vertices = list("abcdefg")
    aristas = [
        (vertices[i], vertices[j], editado["pesos"][f"{i}:{j}"])
        for i in range(7)
        for j in range(i + 1, 7)
    ]
    assert not cruces_del_agm(posiciones, aristas_del_agm(vertices, aristas))
