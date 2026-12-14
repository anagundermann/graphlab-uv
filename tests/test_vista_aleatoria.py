"""Comprobar que la vista llena mejor el panel sin tocar los pesos."""

from models.grafo_personalizado import (
    ajustar_estado,
    configuracion_vista_grafo,
    crear_estado_aleatorio,
    crear_estado_inicial,
    diagnostico_grafo,
    elementos_para_vista,
    posiciones_para_vista,
)


def test_vista_aleatoria_ampliada_conserva_metrica():
    base = crear_estado_inicial()
    generado = crear_estado_aleatorio(base, semilla=2026)
    posiciones = posiciones_para_vista(generado)
    xs = [p["x"] for p in posiciones.values()]
    ys = [p["y"] for p in posiciones.values()]
    # La altura de la nube ahora aprovecha el panel disponible.
    assert max(ys) - min(ys) >= 300
    assert max(ys) - min(ys) <= 360.01
    assert max(xs) - min(xs) <= 660.01
    assert diagnostico_grafo(generado)["metrico"] is True


def test_layout_preset_cambia_con_nuevo_grafo_y_con_tamano():
    base = crear_estado_inicial()
    uno = crear_estado_aleatorio(base, semilla=2026)
    dos = crear_estado_aleatorio(base, semilla=2027)
    layout_uno = configuracion_vista_grafo(uno)
    layout_dos = configuracion_vista_grafo(dos)
    assert layout_uno["name"] == "preset"
    assert layout_uno["fit"] and layout_uno["padding"] == 24
    assert layout_uno["positions"] != layout_dos["positions"]
    for estado in [uno, dos, ajustar_estado(uno, 10, "letras")]:
        layout = configuracion_vista_grafo(estado)
        elementos = elementos_para_vista(estado)
        nodos = [e for e in elementos if "source" not in e["data"]]
        assert layout["positions"] == {n["data"]["id"]: n["position"] for n in nodos}


def test_ejemplo_original_conserva_datos_y_posiciones():
    from models.grafo_activo import construir_grafo_activo
    from models.grafo_data import ARISTAS, POSICIONES, VERTICES

    base = crear_estado_inicial()
    ejemplo = configuracion_vista_grafo(base)
    assert ejemplo["fit"] is True
    assert ejemplo["positions"] == POSICIONES
    assert set(ejemplo["positions"]) == set(VERTICES)
    assert construir_grafo_activo(base)["posiciones"] == POSICIONES
    assert [tuple(e) for e in construir_grafo_activo(base)["aristas"]] == ARISTAS
