"""Test de componentes y callbacks de seleccion; se omite sin Dash."""

from types import SimpleNamespace

import pytest

pytest.importorskip("dash")
pytest.importorskip("dash_bootstrap_components")
pytest.importorskip("dash_cytoscape")

from dash import no_update

import callbacks.editor_grafo_callbacks as modulo
from components.editor_grafo_layout import (
    crear_layout_editor_grafo,
    estilos_grafo_editor,
)
from models.grafo_personalizado import crear_estado_inicial, guardar_pesos


class AppFalsa:
    def __init__(self):
        self.funciones = []

    def callback(self, *args, **kwargs):
        def registrar(funcion):
            self.funciones.append(funcion)
            return funcion

        return registrar


def recorrer(componente):
    if isinstance(componente, (list, tuple)):
        for hijo in componente:
            yield from recorrer(hijo)
    elif hasattr(componente, "to_plotly_json"):
        yield componente
        yield from recorrer(getattr(componente, "children", None))


def test_editor_no_tiene_modos_ni_chips_falsos():
    elementos = list(recorrer(crear_layout_editor_grafo()))
    ids = {str(e.id) for e in elementos if getattr(e, "id", None) is not None}
    assert "ingresar-grafo-ejemplos-cantidad" not in ids
    assert "ingresar-grafo-arista-seleccionada" in ids
    assert "ingresar-grafo-diagnostico" in ids
    assert "ingresar-grafo-mostrar-pesos" in ids
    assert "ingresar-grafo-ajustar-vista" in ids
    assert "ingresar-grafo-reorganizar" in ids
    botones = [
        e.children
        for e in elementos
        if getattr(e, "id", None) == "ingresar-grafo-aplicar"
    ]
    assert "abrir Kruskal" in botones[0]


def test_elegir_celda_destaca_arista_y_reflejo_sin_tocar_pesos(monkeypatch):
    app = AppFalsa()
    modulo.registrar_callbacks_editor_grafo(app)
    gestionar, guardar, actualizar, elegir, mostrar, zoom, ajustar, reflejos = (
        app.funciones
    )
    estado = crear_estado_inicial()
    copia_pesos = dict(estado["pesos"])
    identificador = {
        "type": "ingresar-grafo-seleccion-celda",
        "i": 0,
        "j": 1,
        "revision": 0,
    }
    otro = {"type": "ingresar-grafo-seleccion-celda", "i": 1, "j": 0, "revision": 0}
    ids = [identificador, otro]
    monkeypatch.setattr(modulo, "ctx", SimpleNamespace(triggered_id=identificador))
    seleccionado = elegir([1, 0], None, estado, ids, None)
    assert seleccionado == {"i": 0, "j": 1, "revision": 0}
    estilos, clases, detalle = mostrar(seleccionado, [], None, estado, ids)
    assert all("gl-ig-celda-destacada" in c for c in clases)
    assert "a–b" in detalle and "14" in detalle
    assert any(x["selector"] == "#arista-0-1" for x in estilos)
    assert estado["pesos"] == copia_pesos
    assert all(
        x.get("selector") != "edge" or "label" not in x["style"]
        for x in estilos_grafo_editor()
    )
    assert any(
        x["selector"] == "edge" and x["style"].get("label") == "data(peso)"
        for x in estilos_grafo_editor(mostrar_pesos=True)
    )


def test_seleccion_desde_arista_y_zoom(monkeypatch):
    app = AppFalsa()
    modulo.registrar_callbacks_editor_grafo(app)
    _, _, _, elegir, mostrar, zoom, ajustar, reflejos = app.funciones
    inicial = crear_estado_inicial()
    monkeypatch.setattr(
        modulo, "ctx", SimpleNamespace(triggered_id="ingresar-grafo-vista-ejemplo")
    )
    elegido = elegir([], {"id": "arista-0-2"}, inicial, [], None)
    assert (elegido["i"], elegido["j"]) == (0, 2)
    monkeypatch.setattr(
        modulo, "ctx", SimpleNamespace(triggered_id="ingresar-grafo-zoom-mas")
    )
    assert zoom(1, 0, 1) == 1.25
    monkeypatch.setattr(
        modulo, "ctx", SimpleNamespace(triggered_id="ingresar-grafo-zoom-menos")
    )
    assert zoom(1, 1, 1) == 0.8
    assert ajustar(1, inicial)["fit"] is True


def test_cambio_de_revision_invalida_seleccion(monkeypatch):
    app = AppFalsa()
    modulo.registrar_callbacks_editor_grafo(app)
    elegir = app.funciones[3]
    inicial = crear_estado_inicial()
    seleccionado = {"i": 0, "j": 1, "revision": 0}
    nuevo = dict(inicial, revision=1)
    monkeypatch.setattr(
        modulo, "ctx", SimpleNamespace(triggered_id="editor-grafo-estado")
    )
    assert elegir([], None, nuevo, [], seleccionado) is None
    assert elegir([], None, inicial, [], seleccionado) is no_update


def test_seleccion_normal_es_azul_y_conflicto_se_marca_naranja():
    from models.diagnostico_editor import pares_primera_violacion

    estado = crear_estado_inicial()
    seleccionado = {"i": 0, "j": 1, "revision": estado["revision"]}
    ids = [
        {"i": 0, "j": 1, "revision": 0},
        {"i": 1, "j": 0, "revision": 0},
        {"i": 0, "j": 2, "revision": 0},
    ]
    clases = modulo._clases_celdas(ids, estado, seleccionado)
    assert "gl-ig-celda-destacada" in clases[0]
    assert all("gl-ig-celda-advertencia" not in clase for clase in clases)
    estilos = estilos_grafo_editor(seleccionado, False, estado)
    arista = next(item for item in estilos if item["selector"] == "#arista-0-1")
    assert arista["style"]["line-color"] == "#1889b0"
    editado = guardar_pesos(estado, [(0, 1, 999)])
    assert (0, 1) in pares_primera_violacion(editado)
    advertidas = modulo._clases_celdas(ids, editado, seleccionado)
    assert "gl-ig-celda-advertencia" in advertidas[0]
    assert "gl-ig-celda-advertencia" in advertidas[1]
    assert "gl-ig-celda-advertencia" in advertidas[2]
    corregido = guardar_pesos(editado, [(0, 1, 14)])
    assert all(
        "gl-ig-celda-advertencia" not in c
        for c in modulo._clases_celdas(ids, corregido, seleccionado)
    )


def test_validacion_automatica_sin_recrear_inputs(monkeypatch):
    from components.editor_grafo_layout import construir_matriz

    app = AppFalsa()
    modulo.registrar_callbacks_editor_grafo(app)
    actualizar = app.funciones[2]
    reflejos = app.funciones[7]
    inicial = crear_estado_inicial()

    componentes = list(recorrer(construir_matriz(inicial)))
    campos = [
        e
        for e in componentes
        if isinstance(getattr(e, "id", None), dict)
        and e.id.get("type") == "ingresar-grafo-peso"
    ]
    assert campos and all(e.debounce is False for e in campos)

    cambiado = guardar_pesos(inicial, [(0, 1, 999)])
    resultado = actualizar(cambiado, revision_renderizada=0)
    assert resultado[0] is no_update  # matriz e inputs conservados
    assert "Métrico: No" in resultado[6]
    assert resultado[12] is no_update
    ids_reflejo = [{"i": 1, "j": 0, "revision": 0}]
    ids_entrada = [{"i": 0, "j": 1, "revision": 0}]
    assert reflejos(cambiado, ids_reflejo, ids_entrada) == (
        ["999"],
        ["gl-ig-celda-entrada"],
    )

    corregido = guardar_pesos(cambiado, [(0, 1, 14)])
    resultado = actualizar(corregido, revision_renderizada=0)
    assert resultado[0] is no_update
    assert "Métrico: Sí" in resultado[6]
    assert reflejos(corregido, ids_reflejo, ids_entrada)[0] == ["14"]


def test_cambio_tamano_si_reconstruye_matriz():
    from models.grafo_personalizado import ajustar_estado

    app = AppFalsa()
    modulo.registrar_callbacks_editor_grafo(app)
    actualizar = app.funciones[2]
    cambiado = ajustar_estado(crear_estado_inicial(), 9, "letras")
    resultado = actualizar(cambiado, revision_renderizada=0)
    assert resultado[0] is not no_update
    assert resultado[12] == 1
