"""GraphLab UV: laboratorio de ciclos hamiltonianos y TSP metrico."""

import dash
import dash_bootstrap_components as dbc
from dash import html, dcc, Input, Output, State, no_update
from components.conceptos import (
    crear_ventana_concepto,
    registrar_callbacks_conceptos,
)
from components.continuacion import RUTA_SIGUIENTE
from pages import (
    fundamentos,
    kruskal,
    doble_arbol,
    christofides,
    comparacion,
    visor_codigo,
    ingresar_grafo,
    biblioteca_matematica,
)
from models.analizador_codigo import NOMBRES, VISTAS_CODIGO
from models.contrato_grafo import diagnosticar_grafo
from models.grafo_data import VERTICES
from models.grafo_personalizado import crear_estado_inicial
from models.instancia_tsp import impedimento_tsp
from models.progreso_tsp import guardar_progreso, leer_candidato, leer_progreso
from callbacks.editor_grafo_callbacks import registrar_callbacks_editor_grafo
from callbacks.grafo_activo_callbacks import registrar_callbacks_grafo_activo

app = dash.Dash(
    __name__,
    external_stylesheets=[dbc.themes.BOOTSTRAP],
    suppress_callback_exceptions=True,
)
app.title = "GraphLab UV · Optimización combinatorial"
server = app.server
# Los callbacks intercambian matrices de hasta 10 vértices y estados pequeños.
server.config["MAX_CONTENT_LENGTH"] = 256 * 1024

SECCIONES = [
    ("explorador", "Introducción"),
    ("kruskal", "Kruskal · AGM"),
    ("doble_arbol", "Doble árbol · 2-TSP"),
    ("christofides", "Christofides"),
    ("comparacion", "Comparación"),
    ("codigo", "Código Python"),
    ("crear_grafo", "Crear grafo"),
    ("biblioteca", "Biblioteca matemática ↗"),
]
PAGINAS = {
    "explorador": fundamentos,
    "kruskal": kruskal,
    "doble_arbol": doble_arbol,
    "christofides": christofides,
    "comparacion": comparacion,
    "codigo": visor_codigo,
    "crear_grafo": ingresar_grafo,
    "biblioteca": biblioteca_matematica,
}


def boton_seccion(clave, etiqueta):
    es_crear_grafo = clave == "crear_grafo"
    contenido = (
        [
            html.Span("▦", className="graphlab-nav-icono", **{"aria-hidden": "true"}),
            html.Span(etiqueta),
        ]
        if es_crear_grafo
        else etiqueta
    )
    clase = "graphlab-nav-boton"
    if es_crear_grafo:
        clase += " graphlab-nav-crear-grafo"
    return html.Button(
        contenido,
        id={"type": "graphlab-nav", "index": clave},
        className=clase,
        n_clicks=0,
        type="button",
        **{"aria-label": f"Abrir sección {etiqueta}"},
    )


app.layout = html.Div(
    className="graphlab-app",
    children=[
        dcc.Store(id="graphlab-pagina", data="explorador"),
        dcc.Store(id="graphlab-biblioteca-origen", data="explorador"),
        dcc.Store(
            id="editor-grafo-estado", data=crear_estado_inicial(), storage_type="memory"
        ),
        # Instantánea independiente del borrador del editor.
        dcc.Store(id="graphlab-grafo-activo", data=None, storage_type="memory"),
        dcc.Store(id="kruskal-paso", data={"instancia": None, "paso": 0}),
        dcc.Store(
            id="graphlab-codigo-algoritmo", data="kruskal", storage_type="session"
        ),
        dcc.Store(
            id="graphlab-ejecucion",
            storage_type="memory",
            data={},
        ),
        html.Header(
            className="graphlab-encabezado",
            children=[
                html.Div(
                    [
                        html.H1("GraphLab UV", className="graphlab-titulo"),
                        html.Span(
                            "·",
                            className="graphlab-header-punto graphlab-header-punto-uv",
                            **{"aria-hidden": "true"},
                        ),
                        html.Span(
                            "Universidad de Valparaíso",
                            className="graphlab-header-universidad",
                        ),
                        html.Span(
                            "·",
                            className="graphlab-header-punto graphlab-header-punto-descripcion",
                            **{"aria-hidden": "true"},
                        ),
                        html.Span(
                            "Optimización combinatorial",
                            className="graphlab-header-descripcion",
                        ),
                    ],
                    className="graphlab-marca-lineal",
                ),
            ],
        ),
        html.Nav(
            className="graphlab-navegacion",
            children=[boton_seccion(clave, etiqueta) for clave, etiqueta in SECCIONES],
            **{"aria-label": "Navegación de algoritmos"},
        ),
        html.Main(id="contenido_pagina", className="graphlab-contenido"),
        html.Footer(
            [
                html.Span("GraphLab UV · Optimización combinatorial"),
                html.Span("Ana Gundermann · 2026"),
            ],
            className="graphlab-pie",
        ),
        crear_ventana_concepto(),
    ],
)


@app.callback(
    Output("graphlab-pagina", "data"),
    Output("graphlab-codigo-algoritmo", "data"),
    Output("graphlab-biblioteca-origen", "data"),
    Input({"type": "graphlab-nav", "index": dash.ALL}, "n_clicks"),
    Input({"type": "graphlab-abrir-codigo", "index": dash.ALL}, "n_clicks"),
    Input({"type": "graphlab-intro-biblioteca", "index": dash.ALL}, "n_clicks"),
    Input({"type": "graphlab-biblioteca-volver", "index": dash.ALL}, "n_clicks"),
    State("graphlab-pagina", "data"),
    State("graphlab-biblioteca-origen", "data"),
    prevent_initial_call=True,
)
def navegar(
    clicks,
    abrir_codigo,
    abrir_biblioteca,
    volver_biblioteca,
    pagina_actual,
    pagina_anterior,
):
    activador = dash.ctx.triggered_id
    if not dash.ctx.triggered[0].get("value"):
        return no_update, no_update, no_update

    if (
        isinstance(activador, dict)
        and activador.get("type") == "graphlab-biblioteca-volver"
    ):
        destino = (
            pagina_anterior
            if pagina_anterior in PAGINAS and pagina_anterior != "biblioteca"
            else "explorador"
        )
        return destino, no_update, no_update

    if (
        isinstance(activador, dict)
        and activador.get("type") == "graphlab-intro-biblioteca"
    ):
        origen = (
            pagina_actual
            if pagina_actual in PAGINAS and pagina_actual != "biblioteca"
            else "explorador"
        )
        return "biblioteca", no_update, origen

    if isinstance(activador, dict) and activador.get("type") == "graphlab-nav":
        pagina = activador.get("index")
        if pagina == "comenzar-recorrido":
            pagina = "kruskal"
        if pagina not in PAGINAS:
            return no_update, no_update, no_update
        if pagina == "biblioteca":
            origen = (
                pagina_actual
                if pagina_actual in PAGINAS and pagina_actual != "biblioteca"
                else pagina_anterior
            )
            return "biblioteca", no_update, origen
        return pagina, no_update, no_update

    if isinstance(activador, dict) and activador.get("type") == "graphlab-abrir-codigo":
        seleccion = activador.get("index")
        return (
            ("codigo", seleccion, no_update)
            if seleccion in VISTAS_CODIGO
            else (no_update,) * 3
        )
    return no_update, no_update, no_update


@app.callback(
    Output("graphlab-pagina", "data", allow_duplicate=True),
    Output("graphlab-ejecucion", "data", allow_duplicate=True),
    Input(
        {"type": "graphlab-continuar", "index": dash.ALL, "inicio": dash.ALL},
        "n_clicks",
    ),
    State("graphlab-pagina", "data"),
    State("graphlab-grafo-activo", "data"),
    State("graphlab-ejecucion", "data"),
    prevent_initial_call=True,
)
def continuar_laboratorio(_clicks, pagina_actual, grafo, memoria):
    activador = dash.ctx.triggered_id
    if (
        not isinstance(activador, dict)
        or activador.get("index") != pagina_actual
        or pagina_actual not in RUTA_SIGUIENTE
        or not dash.ctx.triggered[0].get("value")
    ):
        return no_update, no_update

    vertices = VERTICES
    if grafo is not None:
        try:
            info = diagnosticar_grafo(grafo, requiere_posiciones=True)
        except ValueError:
            return "crear_grafo", no_update
        if impedimento_tsp(info):
            return "crear_grafo", no_update
        vertices = grafo["vertices"]

    destino, _ = RUTA_SIGUIENTE[pagina_actual]
    inicio = activador.get("inicio")
    if inicio not in vertices:
        return destino, no_update
    _, paso = leer_progreso(memoria, destino, grafo, vertices, origen=inicio)
    candidato = (
        leer_candidato(memoria, grafo, inicio, paso)
        if destino == "christofides"
        else None
    )
    return destino, guardar_progreso(
        memoria, destino, grafo, vertices, inicio, paso, candidato=candidato
    )


@app.callback(
    Output("graphlab-codigo-algoritmo", "data", allow_duplicate=True),
    Input("codigo-algoritmo", "value"),
    prevent_initial_call=True,
)
def guardar_seleccion_codigo(algoritmo):
    return algoritmo if algoritmo in VISTAS_CODIGO else no_update


@app.callback(
    Output("graphlab-pagina", "data", allow_duplicate=True),
    Input("codigo-ir-laboratorio", "n_clicks"),
    State("codigo-algoritmo", "value"),
    prevent_initial_call=True,
)
def volver_al_laboratorio(clicks, algoritmo):
    if clicks and algoritmo in ("comparacion", "tsp_optimo"):
        return "comparacion"
    return algoritmo if clicks and algoritmo in NOMBRES else no_update


@app.callback(
    Output("contenido_pagina", "children"),
    [
        Output({"type": "graphlab-nav", "index": clave}, "className")
        for clave, _ in SECCIONES
    ],
    Input("graphlab-pagina", "data"),
    Input("graphlab-grafo-activo", "data"),
    State("graphlab-codigo-algoritmo", "data"),
    State("graphlab-ejecucion", "data"),
    State("editor-grafo-estado", "data"),
    State("kruskal-paso", "data"),
)
def mostrar_pagina(
    pagina,
    grafo_activo,
    algoritmo_seleccionado,
    memoria,
    estado_editor,
    progreso_kruskal=None,
):
    modulo = PAGINAS.get(pagina, fundamentos)
    clases = [
        "graphlab-nav-boton"
        + (" graphlab-nav-crear-grafo" if clave == "crear_grafo" else "")
        + (" activo" if pagina == clave else "")
        for clave, _ in SECCIONES
    ]
    if pagina == "codigo":
        pagina_actual = visor_codigo.crear_pagina(algoritmo_seleccionado)
    elif pagina == "crear_grafo":
        pagina_actual = ingresar_grafo.crear_pagina(estado_editor)
    elif pagina == "kruskal":
        pagina_actual = kruskal.crear_pagina(
            grafo=grafo_activo, progreso=progreso_kruskal
        )
    elif pagina in ("doble_arbol", "christofides", "comparacion"):
        try:
            pagina_actual = modulo.crear_pagina(grafo=grafo_activo, memoria=memoria)
        except ValueError as exc:
            pagina_actual = html.Div(
                [
                    html.P(str(exc)),
                    kruskal.volver_al_original() if grafo_activo is not None else None,
                ],
                className="graphlab-aviso-grafo-activo",
                role="status",
            )
    else:
        pagina_actual = modulo.crear_pagina()
    return pagina_actual, *clases


registrar_callbacks_conceptos(app)
kruskal.registrar_callbacks(app)
doble_arbol.registrar_callbacks(app)
christofides.registrar_callbacks(app)
comparacion.registrar_callbacks(app)
visor_codigo.registrar_callbacks(app)
biblioteca_matematica.registrar_callbacks(app)
registrar_callbacks_editor_grafo(app)
registrar_callbacks_grafo_activo(app)

if __name__ == "__main__":
    app.run(debug=False, port=8081)
