"""Algoritmo Kruskal para grafos activos de distinto tamano y formato."""

import pytest
import networkx as nx

from models.grafo_activo import construir_grafo_activo
from models.grafo_personalizado import (
    ajustar_estado,
    crear_estado_aleatorio,
    crear_estado_inicial,
    crear_estado_vacio,
    guardar_pesos,
    posiciones_para_vista,
)
from models.kruskal import PASOS, calcular_pasos
from models.analizador_codigo import estado


@pytest.mark.parametrize("cantidad", range(3, 11))
@pytest.mark.parametrize("formato", ["letras", "numeros"])
@pytest.mark.parametrize("tipo", ["ejemplo", "aleatorio"])
def test_kruskal_coincide_con_networkx_y_es_determinista(cantidad, formato, tipo):
    estado = ajustar_estado(crear_estado_inicial(), cantidad, formato)
    if tipo == "aleatorio":
        estado = crear_estado_aleatorio(estado, semilla=123 + cantidad)
    grafo = construir_grafo_activo(estado)
    pasos = calcular_pasos(grafo)
    ultimo = pasos[-1]
    aceptadas = {
        e for e, decision in ultimo["estados"].items() if decision == "aceptada"
    }
    assert len(aceptadas) == cantidad - 1
    assert ultimo["aceptadas"] == cantidad - 1
    assert len(ultimo["componentes"]) == 1
    assert set(ultimo["componentes"][0]) == set(grafo["vertices"])
    assert calcular_pasos(grafo) == pasos

    nx_grafo = nx.Graph()
    nx_grafo.add_nodes_from(grafo["vertices"])
    nx_grafo.add_weighted_edges_from(grafo["aristas"])
    minimo = nx.minimum_spanning_tree(nx_grafo)
    assert ultimo["peso_total"] == sum(
        d["weight"] for _, _, d in minimo.edges(data=True)
    )
    assert len(pasos) <= len(grafo["aristas"]) + 1


def test_regresion_original_64_y_pasos_intactos():
    assert PASOS[-1]["peso_total"] == 64
    assert calcular_pasos() == PASOS
    assert calcular_pasos(construir_grafo_activo(crear_estado_inicial())) == PASOS


@pytest.mark.parametrize(
    "n, formato, datos, costo",
    [
        (3, "letras", [(0, 1, 2), (0, 2, 3), (1, 2, 4)], 5),
        (3, "numeros", [(0, 1, 2), (0, 2, 3), (1, 2, 8)], 5),
        (4, "letras", [(0, 1, 1), (0, 2, 1), (1, 2, 1), (2, 3, 4)], 6),
        (4, "numeros", [(0, 1, 2), (1, 2, 3), (2, 3, 4)], 9),
    ],
)
def test_grafo_conexo_y_traza_real(n, formato, datos, costo):
    borrador = ajustar_estado(crear_estado_vacio(crear_estado_inicial()), n, formato)
    borrador = guardar_pesos(borrador, datos)
    grafo = construir_grafo_activo(borrador)
    assert grafo["posiciones"] == posiciones_para_vista(borrador)
    pasos = calcular_pasos(grafo)
    nx_grafo = nx.Graph()
    nx_grafo.add_weighted_edges_from(grafo["aristas"])
    assert (
        pasos[-1]["peso_total"]
        == nx.minimum_spanning_tree(nx_grafo).size(weight="weight")
        == costo
    )
    assert pasos[-1]["aceptadas"] == n - 1
    assert estado("kruskal", 0, grafo=grafo)["total"] == len(pasos) - 1
    for indice, paso in enumerate(pasos[1:], start=1):
        dato = estado("kruskal", indice, grafo=grafo)
        u, v, peso = paso["arista"]
        decision = paso["estados"][paso["actual"]]
        assert f"{u}–{v}, peso {peso}: {decision}" in dato["aplicacion"]
        assert f"Componentes ({len(paso['componentes'])})" in dato["aplicacion"]
    assert str(costo) in dato["aplicacion"]


def test_desconectado_no_produce_agm():
    grafo = {"vertices": ["a", "b", "c"], "aristas": [["a", "b", 2]]}
    with pytest.raises(ValueError, match="no existe un AGM"):
        calcular_pasos(grafo)
