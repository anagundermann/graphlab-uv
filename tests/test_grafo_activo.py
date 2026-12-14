"""Pruebas del puente editor -> grafo activo, independientes de Dash."""

from copy import deepcopy

import pytest

from models.grafo_activo import construir_grafo_activo
from models.grafo_personalizado import (
    ajustar_estado,
    crear_estado_aleatorio,
    crear_estado_inicial,
    crear_estado_vacio,
    guardar_pesos,
)
from models.grafo_data import ARISTAS, VERTICES


@pytest.mark.parametrize("cantidad", range(3, 11))
@pytest.mark.parametrize("formato", ["letras", "numeros"])
def test_ejemplos_se_activan_con_aristas_y_nombres_correctos(cantidad, formato):
    estado = ajustar_estado(crear_estado_inicial(), cantidad, formato)
    activo = construir_grafo_activo(estado)
    assert len(activo["vertices"]) == cantidad
    assert len(activo["aristas"]) == cantidad * (cantidad - 1) // 2
    assert len(activo["posiciones"]) == cantidad
    assert activo["tipo"] == "personalizado"
    assert activo["vertices"][0] == ("a" if formato == "letras" else "1")
    assert all(peso > 0 for _, _, peso in activo["aristas"])


def test_ejemplo_de_siete_preserva_pesos_originales():
    activo = construir_grafo_activo(crear_estado_inicial())
    assert activo["vertices"] == VERTICES
    assert [tuple(a) for a in activo["aristas"]] == ARISTAS


@pytest.mark.parametrize("cantidad", range(3, 11))
def test_aleatorio_se_activa_y_es_completo(cantidad):
    estado = ajustar_estado(crear_estado_inicial(), cantidad, "letras")
    activo = construir_grafo_activo(crear_estado_aleatorio(estado, semilla=123))
    assert len(activo["aristas"]) == cantidad * (cantidad - 1) // 2
    assert activo["origen"] == "aleatorio"


def test_la_activacion_es_una_instantanea_independiente():
    estado = crear_estado_inicial()
    activo = construir_grafo_activo(estado)
    copia = deepcopy(activo)
    cambiado = guardar_pesos(estado, [(0, 1, 999)])
    assert cambiado["pesos"] != estado["pesos"]
    assert activo == copia
    assert activo["aristas"][0][2] == 14


def test_no_activa_matriz_vacia_y_admite_grafo_conexo_no_metrico():
    with pytest.raises(ValueError, match="desconectado"):
        construir_grafo_activo(crear_estado_vacio(crear_estado_inicial()))
    cambiado = guardar_pesos(crear_estado_inicial(), [(0, 1, 999)])
    assert construir_grafo_activo(cambiado)["aristas"][0][2] == 999


def test_no_acepta_estado_faltante():
    with pytest.raises(ValueError):
        construir_grafo_activo(None)
