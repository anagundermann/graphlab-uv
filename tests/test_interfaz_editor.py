"""Pruebas de integración de la interfaz (requieren las dependencias de GraphLab).

Ejecutar en el entorno del proyecto con Dash, dbc y Cytoscape instalados.
No levanta servidor, pero sí construye los componentes e invoca los callbacks.
"""

from types import SimpleNamespace

import pytest

pytest.importorskip("dash")
pytest.importorskip("dash_bootstrap_components")
pytest.importorskip("dash_cytoscape")

from dash import no_update

import callbacks.editor_grafo_callbacks as modulo
from components.editor_grafo_layout import crear_layout_editor_grafo
from models.grafo_personalizado import (
    crear_estado_inicial,
    configuracion_vista_grafo,
    diagnostico_grafo,
    guardar_pesos,
)


class AplicacionFalsa:
    def __init__(self):
        self.funciones = []

    def callback(self, *args, **kwargs):
        def decorador(funcion):
            self.funciones.append(funcion)
            return funcion

        return decorador


def _componentes(componente):
    if isinstance(componente, (tuple, list)):
        for hijo in componente:
            yield from _componentes(hijo)
    elif hasattr(componente, "to_plotly_json"):
        yield componente
        yield from _componentes(getattr(componente, "children", None))


def _controlar_disparador(monkeypatch, nombre):
    monkeypatch.setattr(
        modulo, "ctx", SimpleNamespace(triggered_id=nombre, triggered_prop_ids={})
    )


def test_botones_modal_y_almacen_estan_en_layout():
    elementos = list(_componentes(crear_layout_editor_grafo(crear_estado_inicial())))
    por_id = {e.id: e for e in elementos if isinstance(getattr(e, "id", None), str)}
    assert {
        "ingresar-grafo-restaurar",
        "ingresar-grafo-aleatorio",
        "ingresar-grafo-limpiar",
        "ingresar-grafo-confirmacion",
        "ingresar-grafo-accion-pendiente",
        "ingresar-grafo-confirmar",
        "ingresar-grafo-cancelar",
    } <= por_id.keys()
    assert por_id["ingresar-grafo-confirmacion"].is_open is False
    assert por_id["ingresar-grafo-numero-vertices"].max == 10

    matriz = next(
        e
        for e in elementos
        if getattr(e, "className", None) == "gl-ig-panel gl-ig-panel-matriz"
    )
    vista = next(
        e
        for e in elementos
        if getattr(e, "className", None) == "gl-ig-panel gl-ig-panel-vista"
    )
    assert matriz.children[-1].className == "gl-ig-acciones-matriz"
    assert [boton.id for boton in matriz.children[-1].children] == [
        "ingresar-grafo-restaurar",
        "ingresar-grafo-limpiar",
    ]
    herramientas = next(
        e
        for e in vista.children
        if getattr(e, "className", None) == "gl-ig-herramientas"
    )
    assert herramientas.children[0].id == "ingresar-grafo-aleatorio"
    assert herramientas.children[1].children == "Girar 45°"
    assert vista.children[-1].className == "gl-ig-acciones-final"
    assert vista.children[-1].children[-1].id == "ingresar-grafo-aplicar"


def test_callback_tres_acciones_confirmar_cancelar(monkeypatch):
    app = AplicacionFalsa()
    modulo.registrar_callbacks_editor_grafo(app)
    assert len(app.funciones) == 8
    gestionar, guardar, actualizar, elegir, mostrar, zoom, ajustar, reflejos = (
        app.funciones
    )
    inicial = crear_estado_inicial()

    _controlar_disparador(monkeypatch, "ingresar-grafo-aleatorio")
    generado, modal, pendiente = gestionar(7, "letras", 0, 0, 1, 0, 0, 0, inicial, None)
    assert modal is False and pendiente is None
    assert diagnostico_grafo(generado)["metrico"] is True
    assert generado["origen"] == "aleatorio"

    editado = guardar_pesos(generado, [(0, 1, 999)])
    _controlar_disparador(monkeypatch, "ingresar-grafo-limpiar")
    conservar, modal, pendiente = gestionar(
        7, "letras", 1, 0, 1, 0, 0, 0, editado, None
    )
    assert conservar is no_update and modal is True and pendiente == "limpiar"

    _controlar_disparador(monkeypatch, "ingresar-grafo-cancelar")
    conservar, modal, pendiente = gestionar(
        7, "letras", 1, 0, 1, 0, 1, 0, editado, "limpiar"
    )
    assert conservar is no_update and modal is False and pendiente is None

    _controlar_disparador(monkeypatch, "ingresar-grafo-confirmar")
    borrado, modal, pendiente = gestionar(
        7, "letras", 1, 0, 1, 1, 0, 0, editado, "limpiar"
    )
    assert borrado["pesos"] == {} and modal is False and pendiente is None

    _controlar_disparador(monkeypatch, "ingresar-grafo-restaurar")
    restaurado, modal, pendiente = gestionar(
        7, "letras", 1, 1, 1, 0, 0, 0, borrado, None
    )
    assert diagnostico_grafo(restaurado)["metrico"] is True
    assert restaurado["origen"] == "ejemplo"
    assert modal is False and pendiente is None

    # Los ids de una matriz anterior no deben reescribir el estado restaurado.
    viejo = [{"i": 0, "j": 1, "revision": editado["revision"]}]
    assert guardar([999], viejo, restaurado) is no_update

    vista = actualizar(generado, inicial["revision"])
    assert len(vista) == 13
    assert "Grafo aleatorio" in vista[9]
    assert "Métrico: Sí" in vista[6]
    assert vista[2] == configuracion_vista_grafo(generado)
    assert vista[2]["fit"] is True
    assert vista[2]["positions"]
    assert vista[12] == generado["revision"]
