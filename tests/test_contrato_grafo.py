from math import inf, nan

import pytest

from models.contrato_grafo import (
    MAX_PESO,
    MIN_PESO,
    diagnosticar_grafo,
    validar_estado_editor,
    validar_grafo,
)
from models.diagnostico_editor import texto_diagnostico
from models.grafo_activo import construir_grafo_activo
from models.grafo_personalizado import (
    ajustar_estado,
    crear_estado_inicial,
    diagnostico_grafo,
    guardar_pesos,
    peso_entre,
)


@pytest.mark.parametrize(
    "aristas, esperado",
    [
        ([("a", "b", 2), ("a", "c", 3), ("b", "c", 4)], (True, True, True)),
        ([("a", "b", 2), ("a", "c", 7), ("b", "c", 3)], (True, True, False)),
        ([("a", "b", 2), ("a", "c", 3)], (True, False, None)),
        ([("a", "b", 2)], (False, False, None)),
    ],
)
def test_propiedades_separadas(aristas, esperado):
    info = diagnosticar_grafo({"vertices": ["a", "b", "c"], "aristas": aristas})
    assert (info["conexo"], info["completo"], info["metrico"]) == esperado


@pytest.mark.parametrize(
    "cambio",
    [
        {"vertices": ["a", "a", "c"]},
        {"vertices": ["a", "b"]},
        {"vertices": [str(i) for i in range(11)]},
        {"vertices": ["a", [], "c"]},
        {"aristas": [("a", "b", 2), ("b", "a", 4)]},
        {"aristas": [("a", "d", 2)]},
        {"aristas": [("a", [], 2)]},
        {"aristas": [("a", "a", 2)]},
        {"aristas": [("a", "b", 2)] * 4},
        {"aristas": [("a", "b", 2)] * 46},
        {"aristas": [("a", "b")]},
        {"aristas": "a-b"},
        {"cantidad": 4},
        {"posiciones": {"a": {"x": 0, "y": 0}}},
        {"posiciones": dict.fromkeys("abc", {"x": inf, "y": 0})},
        {"posiciones": dict.fromkeys("abc", {"x": 10**1000, "y": 0})},
        {"posiciones": dict.fromkeys("abc", {"x": "1", "y": 0})},
    ],
)
def test_grafo_malformado(cambio):
    grafo = {"vertices": ["a", "b", "c"], "aristas": [], **cambio}
    with pytest.raises(ValueError):
        validar_grafo(grafo)


@pytest.mark.parametrize("valor", [-1, 0, True, nan, inf, -inf, "abc", 1e-13, 1e308])
def test_peso_invalido_inhabilita_arista_sin_conservar_el_peso_previo(valor):
    with pytest.raises(ValueError, match="peso"):
        validar_grafo({"vertices": ["a", "b", "c"], "aristas": [("a", "b", valor)]})
    inicial = ajustar_estado(crear_estado_inicial(), 3, "letras")
    editado = guardar_pesos(inicial, [(0, 1, valor)])
    assert peso_entre(inicial, 0, 1) == 14
    assert peso_entre(editado, 0, 1) is None
    assert diagnostico_grafo(editado)["pesos_invalidos"] == 1
    assert "Corrige los pesos" in texto_diagnostico(editado)
    with pytest.raises(ValueError):
        construir_grafo_activo(editado)
    vaciado = guardar_pesos(editado, [(0, 1, None)])
    assert diagnostico_grafo(vaciado)["pesos_invalidos"] == 0
    assert peso_entre(vaciado, 0, 1) is None
    corregido = guardar_pesos(editado, [(0, 1, 14)])
    assert peso_entre(corregido, 0, 1) == 14
    assert diagnostico_grafo(corregido)["pesos_invalidos"] == 0


@pytest.mark.parametrize(
    "pesos, metrica",
    [
        ((MIN_PESO, MIN_PESO, 9e-10), False),
        ((MAX_PESO, MAX_PESO, MAX_PESO), True),
        ((0.1, 0.2, 0.3000001), False),
        ((MIN_PESO, MIN_PESO, 2 * MIN_PESO), True),
    ],
)
def test_metricidad_en_distintas_escalas(pesos, metrica):
    estado = ajustar_estado(crear_estado_inicial(), 3, "letras")
    estado = guardar_pesos(
        estado, [(0, 1, pesos[0]), (1, 2, pesos[1]), (0, 2, pesos[2])]
    )
    info = diagnostico_grafo(estado)
    assert info["metrico"] is metrica
    if metrica:
        assert construir_grafo_activo(estado)["cantidad"] == 3
    else:
        assert info["violacion_triangular"]["directa"] == pesos[2]
        assert " > " in texto_diagnostico(estado)
        assert construir_grafo_activo(estado)["cantidad"] == 3


def test_tolerancia_para_redondeo_binario():
    assert 0.1 + 0.7 < 0.8
    grafo = {
        "vertices": ["a", "b", "c"],
        "aristas": [("a", "b", 0.1), ("b", "c", 0.7), ("a", "c", 0.8)],
    }
    assert diagnosticar_grafo(grafo)["metrico"] is True


def test_tres_pesos_extremos_se_rechazan_sin_desbordamiento():
    estado = ajustar_estado(crear_estado_inicial(), 3, "letras")
    estado = guardar_pesos(estado, [(0, 1, 1e308), (1, 2, 1e308), (0, 2, 1e308)])
    info = diagnostico_grafo(estado)
    assert (info["pesos_invalidos"], info["aristas"], info["metrico"]) == (3, 0, None)
    with pytest.raises(ValueError):
        construir_grafo_activo(estado)


@pytest.mark.parametrize(
    "cambio",
    [
        {"cantidad": 10**9},
        {"cantidad": "7"},
        {"revision": -1},
        {"rotacion_grados": 46},
        {"pesos": []},
        {"pesos": {"0:10": 4}},
        {"pesos": {"0:0": 4}},
        {"pesos": {"1:0": 4}},
        {"pesos": {"0:1": {"peso": 2}}},
        {"pesos": {"0:1": nan}},
        {"pesos": dict.fromkeys(map(str, range(46)), 1)},
        {"coordenadas": dict.fromkeys(map(str, range(10)), {"x": 0, "y": inf})},
    ],
)
def test_borrador_del_navegador_invalido(cambio):
    estado = {**crear_estado_inicial(), **cambio}
    with pytest.raises(ValueError):
        validar_estado_editor(estado)
    with pytest.raises(ValueError):
        construir_grafo_activo(estado)
