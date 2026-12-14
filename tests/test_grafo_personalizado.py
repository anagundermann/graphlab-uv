"""Ejecutar desde el repositorio: python -m pytest tests/test_grafo_personalizado.py -q"""

from itertools import permutations

import pytest

from models.grafo_data import PESOS_NUMERICOS
from models.grafos_ejemplo import PESOS_EJEMPLO_10, distancia_ejemplo
from models.grafo_personalizado import (
    MAX_VERTICES,
    MIN_VERTICES,
    ajustar_estado,
    cantidad_valida,
    ciclos_distintos,
    clave_peso,
    crear_estado_inicial,
    crear_estado_vacio,
    diagnostico_grafo,
    elementos_para_vista,
    estado_de_ejemplo,
    guardar_pesos,
    nombres_vertices,
    peso_entre,
)


def test_limites_y_ciclos():
    assert (MIN_VERTICES, MAX_VERTICES) == (3, 10)
    assert [ciclos_distintos(n) for n in (3, 7, 8, 9, 10)] == [
        1,
        360,
        2520,
        20160,
        181440,
    ]
    for invalido in (2, 11, None, 3.5, "abc", True):
        assert not cantidad_valida(invalido)


def test_ejemplo_original_no_cambia():
    assert len(PESOS_EJEMPLO_10) == 45
    for (u, v), peso in PESOS_NUMERICOS.items():
        assert PESOS_EJEMPLO_10[u, v] == peso
    estado = crear_estado_inicial()
    info = diagnostico_grafo(estado)
    assert (info["cantidad"], info["aristas"], info["aristas_posibles"]) == (7, 21, 21)
    assert info["conexo"] and info["metrico"] is True
    assert peso_entre(estado, 0, 1) == 14
    assert peso_entre(estado, 2, 3) == 6
    assert len(elementos_para_vista(estado)) == 28
    assert estado_de_ejemplo(estado)


def test_extension_metrica_todas_las_ternas():
    assert distancia_ejemplo(4, 8) == 7
    assert distancia_ejemplo(2, 9) == 8
    assert distancia_ejemplo(6, 10) == 6
    for a, b, c in permutations(range(1, 11), 3):
        ab = distancia_ejemplo(a, b)
        bc = distancia_ejemplo(b, c)
        ac = distancia_ejemplo(a, c)
        assert ac <= ab + bc, (a, b, c)


@pytest.mark.parametrize("n", range(3, 11))
def test_todos_los_tamanos_tienen_matriz_completa_y_metrica(n):
    estado = ajustar_estado(crear_estado_inicial(), n, "letras")
    info = diagnostico_grafo(estado)
    assert info["aristas"] == info["aristas_posibles"] == n * (n - 1) // 2
    assert info["conexo"] and info["metrico"] is True
    nombres = nombres_vertices(n)
    elementos = elementos_para_vista(estado)
    assert len([e for e in elementos if "source" not in e["data"]]) == n
    assert len([e for e in elementos if "source" in e["data"]]) == n * (n - 1) // 2
    assert len(nombres) == n


def test_etiquetas_y_valores_ocultos_se_conservan():
    original = crear_estado_inicial()
    numeros = ajustar_estado(original, 10, "numeros")
    assert nombres_vertices(10, "numeros") == [str(i) for i in range(1, 11)]
    assert peso_entre(numeros, 0, 1) == peso_entre(original, 0, 1)
    assert elementos_para_vista(numeros)[0]["data"]["label"] == "1"
    editado = guardar_pesos(numeros, [(8, 9, 37)])
    reducido = ajustar_estado(editado, 4, "letras")
    restaurado = ajustar_estado(reducido, 10, "letras")
    assert peso_entre(restaurado, 8, 9) == 37
    assert restaurado["pesos"] == editado["pesos"]
    assert restaurado["revision"] > original["revision"]


def test_edicion_refleja_el_peso_y_valida_metricidad():
    inicial = crear_estado_inicial()
    editado = guardar_pesos(inicial, [(0, 1, 15)])
    assert peso_entre(editado, 0, 1) == 15
    assert peso_entre(editado, 1, 0) == 15
    assert not estado_de_ejemplo(editado)
    assert guardar_pesos(editado, [(0, 1, 15)]) == editado
    no_metrico = guardar_pesos(editado, [(0, 1, 999)])
    assert diagnostico_grafo(no_metrico)["metrico"] is False


def test_limpiar_no_resucita_pesos_al_ampliar():
    lleno = ajustar_estado(crear_estado_inicial(), 10, "letras")
    vacio = crear_estado_vacio(ajustar_estado(lleno, 7, "letras"))
    assert vacio["pesos"] == {}
    assert vacio["revision"] > lleno["revision"]
    diez = ajustar_estado(vacio, 10, "letras")
    assert diagnostico_grafo(diez)["aristas"] == 0
    assert diagnostico_grafo(diez)["metrico"] is None
    assert not diagnostico_grafo(diez)["conexo"]
    assert peso_entre(diez, 8, 9) is None


def test_borrar_celda_invalida_y_rango():
    estado = ajustar_estado(crear_estado_inicial(), 3, "letras")
    estado = guardar_pesos(estado, [(0, 1, -3)])
    assert peso_entre(estado, 0, 1) is None
    assert diagnostico_grafo(estado)["aristas"] == 2
    estado = guardar_pesos(estado, [(0, 1, None)])
    assert clave_peso(0, 1) not in estado["pesos"]
    assert diagnostico_grafo(estado)["aristas"] == 2
    estado2 = guardar_pesos(estado, [(2, 9, 12)])
    assert estado2 == estado


def test_desde_cero_no_se_agregan_valores_de_ejemplo():
    estado = crear_estado_vacio(ajustar_estado(crear_estado_inicial(), 3, "letras"))
    estado = guardar_pesos(estado, [(0, 1, 3), (0, 2, 4), (1, 2, 5)])
    assert diagnostico_grafo(estado)["metrico"] is True
    assert diagnostico_grafo(estado)["aristas"] == 3
    ampliado = ajustar_estado(estado, 10, "letras")
    assert diagnostico_grafo(ampliado)["aristas"] == 3
    assert diagnostico_grafo(ampliado)["metrico"] is None
