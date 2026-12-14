"""Activar en GraphLab el grafo validado en el editor.

Es un compromiso explicito: el grafo activo no cambia al editar la matriz.
En esta etapa solo Kruskal consume el grafo activo.
"""

from dash import Input, Output, State, no_update

from callbacks.editor_grafo_callbacks import CELDAS, recoger_distancias
from models.grafo_activo import (
    avance_kruskal,
    construir_grafo_activo,
    firma_instancia,
    impedimento_kruskal,
)
from models.diagnostico_editor import estado_de_aplicacion
from models.grafo_personalizado import diagnostico_grafo


def registrar_callbacks_grafo_activo(app):
    @app.callback(
        Output("ingresar-grafo-aplicar", "disabled"),
        Input("editor-grafo-estado", "data"),
    )
    def validar_activacion(estado):
        try:
            return bool(impedimento_kruskal(diagnostico_grafo(estado)))
        except ValueError:
            return True

    @app.callback(
        Output("ingresar-grafo-aplicacion-estado", "children"),
        Output("ingresar-grafo-aplicacion-estado", "className"),
        Input("editor-grafo-estado", "data"),
        Input("graphlab-grafo-activo", "data"),
    )
    def actualizar_estado_aplicacion(estado, grafo_activo):
        try:
            texto, clase = estado_de_aplicacion(estado, grafo_activo)
        except ValueError:
            texto, clase = "El estado del grafo no es válido", "gl-ig-aplicacion-alerta"
        return texto, f"gl-ig-aplicacion {clase}"

    @app.callback(
        Output("graphlab-grafo-activo", "data"),
        Output("graphlab-pagina", "data", allow_duplicate=True),
        Output("kruskal-paso", "data", allow_duplicate=True),
        Output("editor-grafo-estado", "data", allow_duplicate=True),
        Output("graphlab-ejecucion", "data", allow_duplicate=True),
        Input("ingresar-grafo-aplicar", "n_clicks"),
        State("editor-grafo-estado", "data"),
        State(CELDAS, "id"),
        State(CELDAS, "value"),
        State("graphlab-grafo-activo", "data"),
        prevent_initial_call=True,
    )
    def activar_y_abrir_kruskal(clicks, estado_editor, ids, valores, actual):
        if not clicks:
            return (no_update,) * 5
        try:
            borrador = recoger_distancias(
                estado_editor, ids, valores, matriz_completa=True
            )
        except ValueError:
            return (no_update,) * 5
        editor = borrador if borrador != estado_editor else no_update
        try:
            grafo = construir_grafo_activo(borrador)
        except ValueError:
            return no_update, no_update, no_update, editor, no_update
        try:
            misma_instancia = firma_instancia(actual) == firma_instancia(grafo)
        except ValueError:
            misma_instancia = False
        if misma_instancia:
            return no_update, "kruskal", no_update, editor, no_update
        return grafo, "kruskal", avance_kruskal(None, grafo, None, 0), editor, {}

    @app.callback(
        Output("graphlab-grafo-activo", "data", allow_duplicate=True),
        Output("kruskal-paso", "data", allow_duplicate=True),
        Output("graphlab-ejecucion", "data", allow_duplicate=True),
        Input("kruskal-volver-original", "n_clicks"),
        State("graphlab-grafo-activo", "data"),
        prevent_initial_call=True,
    )
    def volver_original(clicks, grafo):
        if not clicks or grafo is None:
            return no_update, no_update, no_update
        return None, avance_kruskal(None, None, None, 0), {}
