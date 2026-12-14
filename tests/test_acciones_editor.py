"""Acciones de restaurar, generar, limpiar y proteccion de cambios del usuario."""

import pytest

from models.grafo_personalizado import (
    ajustar_estado,
    crear_estado_inicial,
    diagnostico_grafo,
    ejecutar_accion_matriz,
    guardar_pesos,
    peso_entre,
    posiciones_para_vista,
    requiere_confirmacion,
    restaurar_ejemplo,
)
from models.grafos_ejemplo import pesos_ejemplo_editor


@pytest.mark.parametrize("n", range(3, 11))
def test_restaurar_ejemplo_del_tamano_seleccionado(n):
    original = ajustar_estado(crear_estado_inicial(), n, "numeros")
    cambiado = guardar_pesos(original, [(0, 1, 999)])
    restaurado = restaurar_ejemplo(cambiado)
    assert restaurado["cantidad"] == n
    assert restaurado["formato"] == "numeros"
    assert restaurado["pesos"] == pesos_ejemplo_editor()
    assert restaurado["revision"] > cambiado["revision"]
    assert not requiere_confirmacion(restaurado)
    assert diagnostico_grafo(restaurado)["metrico"] is True


@pytest.mark.parametrize("n", range(3, 11))
def test_aleatorio_genera_metrica_que_se_conserva_al_cambiar_tamano(n):
    inicio = ajustar_estado(crear_estado_inicial(), n, "letras")
    nuevo = ejecutar_accion_matriz(inicio, "aleatorio", semilla=2026)
    assert nuevo["cantidad"] == n
    assert nuevo["origen"] == "aleatorio"
    assert not requiere_confirmacion(nuevo)
    assert len(nuevo["pesos"]) == 45
    assert diagnostico_grafo(nuevo)["metrico"] is True
    ampliado = ajustar_estado(nuevo, 10, "letras")
    assert ampliado["pesos"] == nuevo["pesos"]
    assert diagnostico_grafo(ampliado)["aristas"] == 45
    assert diagnostico_grafo(ampliado)["metrico"] is True
    # El dibujo utiliza las coordenadas originales, con una escala uniforme.
    assert len(posiciones_para_vista(nuevo)) == n
    assert len({tuple(p.values()) for p in posiciones_para_vista(nuevo).values()}) == n


def test_limpiar_editar_restaurar_sin_f5_y_preservar_formato():
    original = ajustar_estado(crear_estado_inicial(), 9, "numeros")
    vacio = ejecutar_accion_matriz(original, "limpiar")
    assert vacio["pesos"] == {}
    assert diagnostico_grafo(vacio)["metrico"] is None
    assert not requiere_confirmacion(vacio)
    editado = guardar_pesos(vacio, [(1, 7, 66), (1, 8, 77)])
    assert requiere_confirmacion(editado)
    restaurado = ejecutar_accion_matriz(editado, "restaurar")
    assert restaurado["pesos"] == pesos_ejemplo_editor()
    assert restaurado["cantidad"] == 9 and restaurado["formato"] == "numeros"
    assert restaurado["revision"] > vacio["revision"]
    assert not requiere_confirmacion(restaurado)


def test_confirmacion_solo_tras_cambio_real():
    original = crear_estado_inicial()
    assert not requiere_confirmacion(original)
    solo_tamano = ajustar_estado(original, 10, "letras")
    assert not requiere_confirmacion(solo_tamano)
    igual = guardar_pesos(original, [(0, 1, 14)])
    assert igual == original
    assert not requiere_confirmacion(igual)
    editado = guardar_pesos(original, [(0, 1, 15)])
    assert requiere_confirmacion(editado)
    sigue_editado = ajustar_estado(editado, 3, "letras")
    assert requiere_confirmacion(sigue_editado)
    generado = ejecutar_accion_matriz(editado, "aleatorio", semilla=2)
    assert not requiere_confirmacion(generado)
    despues_edicion = guardar_pesos(generado, [(0, 1, 1000)])
    assert requiere_confirmacion(despues_edicion)
    assert diagnostico_grafo(despues_edicion)["metrico"] is False


def test_limpieza_elimina_tambien_las_aristas_ocultas():
    inicial = ejecutar_accion_matriz(crear_estado_inicial(), "aleatorio", semilla=8)
    reducido = ajustar_estado(inicial, 3, "letras")
    vacio = ejecutar_accion_matriz(reducido, "limpiar")
    ampliado = ajustar_estado(vacio, 10, "letras")
    assert ampliado["pesos"] == {}
    assert ampliado["coordenadas"] is None
    assert peso_entre(ampliado, 8, 9) is None


def test_generacion_determinista_y_reemplaza_todos_los_pesos():
    base = crear_estado_inicial()
    g1 = ejecutar_accion_matriz(base, "aleatorio", semilla=10)
    g2 = ejecutar_accion_matriz(g1, "aleatorio", semilla=11)
    assert g1["pesos"] != g2["pesos"]
    assert g2["revision"] > g1["revision"]
    assert len(g2["pesos"]) == 45


def test_accion_desconocida_levanta_error():
    with pytest.raises(ValueError):
        ejecutar_accion_matriz(crear_estado_inicial(), "inventada")
