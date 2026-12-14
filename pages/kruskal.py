"""Interfaz didactica de Kruskal: un unico estado sincroniza toda la pagina.

Los pasos del algoritmo se calculan exclusivamente en models/kruskal.py.
La pagina no modifica su orden, decisiones, componentes ni resultados.
"""

from dash import html, dcc, Input, Output, State, ctx
from dash.exceptions import PreventUpdate
import dash_bootstrap_components as dbc
import dash_cytoscape as cyto

from models.grafo_activo import (
    avance_kruskal,
    diagnosticar_instancia_activa,
    leer_paso_kruskal,
)
from components.continuacion import accion_continuar
from components.paleta_grafos import (
    COLOR_AGM,
    COLOR_ARISTA,
    COLOR_BORDE_VERTICE,
    COLOR_ETIQUETA_VERTICE,
    COLOR_VERTICE,
)
from models.grafo_data import VERTICES, POSICIONES, ARISTAS
from models.instancia_tsp import impedimento_tsp
from models.kruskal import (
    PASOS,
    ULTIMO_PASO,
    ARISTAS_ORDENADAS,
    calcular_pasos,
    ordenar_aristas,
)


PESOS_ARISTAS = {f"{u}-{v}": peso for u, v, peso in ARISTAS}
PESO_AGM = PASOS[-1]["peso_total"]
TOTAL_ARISTAS = len(ARISTAS)
ARISTAS_NECESARIAS = len(VERTICES) - 1


CONTEXTO_PREDETERMINADO = {
    "metrico": True,
    "impedimento_tsp": None,
    "vertices": VERTICES,
    "posiciones": POSICIONES,
    "aristas": ARISTAS,
    "pasos": PASOS,
    "ultimo_paso": ULTIMO_PASO,
    "aristas_ordenadas": ARISTAS_ORDENADAS,
    "pesos_aristas": PESOS_ARISTAS,
    "peso_agm": PESO_AGM,
    "total_aristas": TOTAL_ARISTAS,
    "aristas_necesarias": ARISTAS_NECESARIAS,
}


def contexto_kruskal(grafo=None):
    """Reunir los resultados del grafo activo sin alterar el ejemplo original."""
    if grafo is None:
        return CONTEXTO_PREDETERMINADO
    info = diagnosticar_instancia_activa(grafo)
    pasos = calcular_pasos(grafo)
    vertices = list(grafo["vertices"])
    aristas = [tuple(arista) for arista in grafo["aristas"]]
    return {
        "metrico": info["metrico"],
        "impedimento_tsp": impedimento_tsp(info, "Doble Árbol"),
        "vertices": vertices,
        "posiciones": grafo["posiciones"],
        "aristas": aristas,
        "pasos": pasos,
        "ultimo_paso": len(pasos) - 1,
        "aristas_ordenadas": ordenar_aristas(aristas),
        "pesos_aristas": {f"{u}-{v}": peso for u, v, peso in aristas},
        "peso_agm": pasos[-1]["peso_total"],
        "total_aristas": len(aristas),
        "aristas_necesarias": len(vertices) - 1,
    }


def construir_elementos(paso, mostrar_pendientes=True, contexto=None):
    """Dibujar las mismas posiciones en todos los pasos."""
    contexto = contexto or CONTEXTO_PREDETERMINADO
    datos = contexto["pasos"][paso]
    estados = datos["estados"]
    actual = datos["actual"]
    finalizado = paso == contexto["ultimo_paso"]

    elementos = [
        {"data": {"id": v, "label": v}, "position": contexto["posiciones"][v].copy()}
        for v in contexto["vertices"]
    ]

    for u, v, peso in contexto["aristas"]:
        arista_id = f"{u}-{v}"
        decision = estados.get(arista_id, "pendiente")

        if decision == "aceptada":
            visual = (
                "aceptada_actual"
                if arista_id == actual and not finalizado
                else "aceptada"
            )
        elif decision == "rechazada":
            visual = "rechazada_actual" if arista_id == actual else "oculta"
        else:
            visual = "pendiente" if mostrar_pendientes else "oculta"

        if finalizado and decision != "aceptada":
            visual = "oculta"

        elementos.append(
            {
                "data": {
                    "id": arista_id,
                    "source": u,
                    "target": v,
                    "peso": peso,
                    "estado": visual,
                }
            }
        )
    return elementos


ESTILO_GRAFO = [
    {
        "selector": "node",
        "style": {
            "label": "data(label)",
            "background-color": COLOR_VERTICE,
            "border-width": 2,
            "border-color": COLOR_BORDE_VERTICE,
            "color": COLOR_ETIQUETA_VERTICE,
            "text-valign": "center",
            "text-halign": "center",
            "font-size": 17,
            "font-weight": "bold",
            "width": 45,
            "height": 45,
        },
    },
    {
        "selector": "edge",
        "style": {
            "line-color": COLOR_ARISTA,
            "line-style": "dotted",
            "opacity": 1,
            "width": 2,
        },
    },
    {
        "selector": 'edge[estado = "aceptada"]',
        "style": {
            "line-color": COLOR_AGM,
            "line-style": "solid",
            "width": 5,
            "opacity": 1,
        },
    },
    {
        "selector": 'edge[estado = "aceptada_actual"]',
        "style": {
            "line-color": "#127568",
            "line-style": "solid",
            "width": 7,
            "opacity": 1,
        },
    },
    {
        "selector": 'edge[estado = "rechazada_actual"]',
        "style": {
            "line-color": "#ca5962",
            "line-style": "dashed",
            "width": 6,
            "opacity": 1,
        },
    },
    {"selector": 'edge[estado = "oculta"]', "style": {"display": "none"}},
]


def estilo_grafo_con_pesos(mostrar_pesos=False):
    """Activar etiquetas sin reconstruir elementos ni modificar el paso."""
    if not mostrar_pesos:
        return ESTILO_GRAFO

    return ESTILO_GRAFO + [
        {
            "selector": "edge",
            "style": {
                "label": "data(peso)",
                "font-size": 11,
                "font-weight": "bold",
                "color": "#2d4a5e",
                "text-background-color": "#ffffff",
                "text-background-opacity": 0.95,
                "text-background-padding": "2px",
                "text-border-width": 1,
                "text-border-color": "#d3dfe8",
                "text-border-opacity": 0.85,
                "text-rotation": "none",
            },
        },
        {
            "selector": 'edge[estado = "pendiente"]',
            "style": {
                "width": 1.5,
            },
        },
    ]


def construir_tabla(paso, contexto=None):
    """Lista completa opcional: refleja exactamente el mismo paso que el grafo."""
    contexto = contexto or CONTEXTO_PREDETERMINADO
    datos = contexto["pasos"][paso]
    filas = []
    for u, v, peso in contexto["aristas_ordenadas"]:
        arista_id = f"{u}-{v}"
        estado = datos["estados"].get(arista_id, "pendiente")
        decision = {
            "aceptada": "Aceptada",
            "rechazada": "Rechazada · ciclo",
            "pendiente": "Sin examinar",
        }[estado]
        # La fila conserva su decision, incluso cuando es la arista actual.
        # Asi la aceptada se destaca en verde y la rechazada en rojo
        # desde el mismo paso en que Kruskal toma la decision.
        clase = f"gl-kr-fila-{estado}"
        if arista_id == datos["actual"]:
            clase += " gl-kr-fila-actual"
        filas.append(
            html.Tr(
                [html.Td(f"{u}–{v}"), html.Td(str(peso)), html.Td(decision)],
                className=clase,
            )
        )

    return dbc.Table(
        [
            html.Thead(
                html.Tr([html.Th("Arista"), html.Th("Peso"), html.Th("Decisión")])
            ),
            html.Tbody(filas),
        ],
        hover=True,
        size="sm",
        className="gl-kr-tabla",
    )


def construir_arbol(paso, contexto=None):
    """Solo las aristas aceptadas, con su peso; nunca las rechazadas."""
    contexto = contexto or CONTEXTO_PREDETERMINADO
    aceptadas = contexto["pasos"][paso]["estados"]
    elementos = []
    for u, v, peso in contexto["aristas_ordenadas"]:
        if aceptadas.get(f"{u}-{v}") == "aceptada":
            elementos.append(
                html.Span(f"{u}–{v} · {peso}", className="gl-kr-arista-chip")
            )
    return elementos or [
        html.Span("Aún no se ha incorporado ninguna arista.", className="gl-kr-vacio")
    ]


def construir_componentes(paso, contexto=None):
    """Cada componente se representa como un conjunto de vertices."""
    contexto = contexto or CONTEXTO_PREDETERMINADO
    return [
        html.Span("{" + ", ".join(grupo) + "}", className="gl-kr-componente-chip")
        for grupo in contexto["pasos"][paso]["componentes"]
    ]


def datos_decision(paso, contexto=None):
    contexto = contexto or CONTEXTO_PREDETERMINADO
    if paso == 0:
        return "—", "—", "Sin examinar", "gl-kr-estado gl-kr-estado-neutro"

    arista_id = contexto["pasos"][paso]["actual"]
    estado = contexto["pasos"][paso]["estados"][arista_id]
    u, v = arista_id.split("-")
    if estado == "aceptada":
        return (
            f"{u}–{v}",
            str(contexto["pesos_aristas"][arista_id]),
            "Aceptada",
            "gl-kr-estado gl-kr-estado-aceptada",
        )
    return (
        f"{u}–{v}",
        str(contexto["pesos_aristas"][arista_id]),
        "Rechazada",
        "gl-kr-estado gl-kr-estado-rechazada",
    )


def construir_conclusion(paso, contexto=None):
    contexto = contexto or CONTEXTO_PREDETERMINADO
    if paso != contexto["ultimo_paso"]:
        return []

    restantes = contexto["total_aristas"] - contexto["ultimo_paso"]
    conclusion = html.Div(
        [
            html.H4("Árbol generador mínimo construido"),
            html.P(
                f"Se aceptaron {contexto['aristas_necesarias']} aristas que conectan los "
                f"{len(contexto['vertices'])} vértices sin formar ciclos. "
                f"Como ya tenemos |V| − 1 aristas, el algoritmo termina. "
                f"Se examinaron {contexto['ultimo_paso']} de {contexto['total_aristas']}; "
                f"las {restantes} restantes no necesitan examinarse."
            ),
            html.Div(
                [
                    html.Span(
                        f"AGM = {contexto['peso_agm']}",
                        className="gl-kr-conclusion-peso",
                    ),
                    html.Span(
                        f"{contexto['aristas_necesarias']}/{contexto['aristas_necesarias']} aceptadas"
                    ),
                    html.Span(
                        f"{contexto['ultimo_paso']}/{contexto['total_aristas']} examinadas"
                    ),
                ],
                className="gl-kr-conclusion-metricas",
            ),
            html.P(
                "El desempate por extremos fija el recorrido. "
                "Si hay varios AGM, todos tienen el mismo costo."
            )
            if len(set(contexto["pesos_aristas"].values())) < contexto["total_aristas"]
            else None,
        ],
        className="gl-kr-conclusion",
    )
    return [conclusion, accion_continuar("kruskal", motivo=contexto["impedimento_tsp"])]


def volver_al_original():
    return html.Button(
        "Volver al grafo original",
        id="kruskal-volver-original",
        n_clicks=0,
        type="button",
        className="gl-ver-codigo",
    )


def crear_pagina(paso_inicial=0, inicio_inicial="a", grafo=None, progreso=None):
    try:
        contexto = contexto_kruskal(grafo)
    except ValueError:
        return html.Div(
            ["El grafo activo no es válido. ", volver_al_original()],
            className="graphlab-aviso-grafo-activo",
            role="status",
        )
    if progreso is not None:
        paso_inicial = leer_paso_kruskal(progreso, grafo)
    paso_inicial = paso_inicial if type(paso_inicial) is int else 0
    paso_inicial = max(0, min(contexto["ultimo_paso"], paso_inicial))
    arista, peso, decision, clase_decision = datos_decision(paso_inicial, contexto)
    tipo_grafo = {
        True: "Grafo métrico",
        False: "Grafo no métrico",
        None: "Grafo incompleto",
    }[contexto["metrico"]]

    return html.Div(
        [
            html.Div(
                [
                    html.Div(
                        [
                            html.Span(
                                "ALGORITMO PASO A PASO", className="gl-kr-eyebrow"
                            ),
                            html.H2("Kruskal · Árbol generador mínimo"),
                            html.P(
                                "Examina aristas de menor a mayor peso y acepta solo las que no forman un ciclo."
                            ),
                        ]
                    ),
                    html.Div(
                        [
                            html.Span(f"{len(contexto['vertices'])} vértices"),
                            html.Span(f"{contexto['total_aristas']} aristas"),
                            html.Span(tipo_grafo),
                            volver_al_original() if grafo is not None else None,
                            html.Button(
                                "Ver código Python",
                                id={
                                    "type": "graphlab-abrir-codigo",
                                    "index": "kruskal",
                                },
                                n_clicks=0,
                                type="button",
                                className="gl-ver-codigo gl-abrir-codigo",
                            ),
                        ],
                        className="gl-kr-etiquetas",
                    ),
                ],
                className="gl-kr-intro",
            ),
            html.Div(
                [
                    html.Section(
                        [
                            html.Div(
                                [
                                    html.Div(
                                        [
                                            html.H3("Grafo ponderado"),
                                            html.P(
                                                "Las posiciones de los vértices permanecen fijas durante la ejecución."
                                            ),
                                        ]
                                    ),
                                    html.Div(
                                        [
                                            dbc.Checklist(
                                                id="kruskal-mostrar-pendientes",
                                                options=[
                                                    {
                                                        "label": "Mostrar aristas pendientes",
                                                        "value": "mostrar",
                                                    }
                                                ],
                                                value=["mostrar"],
                                                switch=True,
                                                className="gl-kr-switch",
                                            ),
                                            dbc.Checklist(
                                                id="kruskal-mostrar-pesos",
                                                options=[
                                                    {
                                                        "label": "Mostrar pesos",
                                                        "value": "mostrar",
                                                    }
                                                ],
                                                value=[],
                                                switch=True,
                                                className="gl-kr-switch",
                                            ),
                                        ],
                                        className="gl-kr-grafo-opciones",
                                    ),
                                ],
                                className="gl-kr-grafo-cabecera",
                            ),
                            html.Div(
                                [
                                    cyto.Cytoscape(
                                        id="kruskal-grafo",
                                        layout={
                                            "name": "preset",
                                            "fit": True,
                                            "padding": 35,
                                        },
                                        elements=construir_elementos(
                                            paso_inicial, contexto=contexto
                                        ),
                                        stylesheet=estilo_grafo_con_pesos(False),
                                        style={"width": "100%", "height": "100%"},
                                        className="gl-kr-grafo",
                                        autoungrabify=True,
                                        clearOnUnhover=True,
                                    ),
                                    html.Div(
                                        id="kruskal-tooltip-arista",
                                        className="gl-kr-tooltip-arista",
                                    ),
                                ],
                                className="gl-kr-grafo-marco",
                            ),
                            html.Div(
                                [
                                    html.Span(
                                        [
                                            html.I(
                                                className="gl-kr-punto gl-kr-punto-verde"
                                            ),
                                            "Aceptada",
                                        ]
                                    ),
                                    html.Span(
                                        [
                                            html.I(
                                                className="gl-kr-punto gl-kr-punto-rojo"
                                            ),
                                            "Rechazada (paso actual)",
                                        ]
                                    ),
                                    html.Span(
                                        [
                                            html.I(
                                                className="gl-kr-punto gl-kr-punto-gris"
                                            ),
                                            "Pendiente",
                                        ]
                                    ),
                                ],
                                className="gl-kr-leyenda",
                            ),
                            html.P(
                                "Pasa el cursor sobre una arista para ver su peso; también puedes tocarla.",
                                className="gl-kr-ayuda gl-kr-ayuda-hover",
                            ),
                            html.Div(
                                [
                                    html.Div(
                                        [
                                            html.Strong(
                                                f"Paso {paso_inicial} de {contexto['ultimo_paso']}",
                                                id="kruskal-contador",
                                            ),
                                            html.Div(
                                                html.Div(
                                                    id="kruskal-progreso",
                                                    className="gl-kr-progreso-valor",
                                                    style={
                                                        "width": f"{100 * paso_inicial / contexto['ultimo_paso']:.1f}%"
                                                    },
                                                ),
                                                className="gl-kr-progreso-pista",
                                            ),
                                        ],
                                        className="gl-kr-avance",
                                    ),
                                    html.Div(
                                        [
                                            dbc.Button(
                                                "← Anterior",
                                                id="kruskal-anterior",
                                                n_clicks=0,
                                                color="outline-secondary",
                                                disabled=(paso_inicial == 0),
                                            ),
                                            dbc.Button(
                                                "→ Siguiente",
                                                id="kruskal-siguiente",
                                                n_clicks=0,
                                                color="primary",
                                                disabled=(
                                                    paso_inicial
                                                    == contexto["ultimo_paso"]
                                                ),
                                            ),
                                            dbc.Button(
                                                "↻ Reiniciar",
                                                id="kruskal-reiniciar",
                                                n_clicks=0,
                                                color="outline-secondary",
                                            ),
                                        ],
                                        className="gl-kr-botones",
                                    ),
                                ],
                                className="gl-kr-controles",
                            ),
                        ],
                        className="gl-kr-tarjeta gl-kr-panel-grafo",
                    ),
                    html.Aside(
                        [
                            html.Div(
                                [
                                    html.Span(
                                        "DECISIÓN ACTUAL", className="gl-kr-eyebrow"
                                    ),
                                    html.Div(
                                        [
                                            html.Div(
                                                [
                                                    html.Span(
                                                        "Arista",
                                                        className="gl-kr-mini-etiqueta",
                                                    ),
                                                    html.Strong(
                                                        arista,
                                                        id="kruskal-arista-actual",
                                                        className="gl-kr-arista-actual",
                                                    ),
                                                ]
                                            ),
                                            html.Div(
                                                [
                                                    html.Span(
                                                        "Peso",
                                                        className="gl-kr-mini-etiqueta",
                                                    ),
                                                    html.Strong(
                                                        peso,
                                                        id="kruskal-arista-peso",
                                                        className="gl-kr-peso-arista",
                                                    ),
                                                ]
                                            ),
                                            html.Span(
                                                decision,
                                                id="kruskal-decision",
                                                className=clase_decision,
                                            ),
                                        ],
                                        className="gl-kr-decision-resumen",
                                    ),
                                    html.P(
                                        contexto["pasos"][paso_inicial]["mensaje"],
                                        id="kruskal-mensaje",
                                        className="gl-kr-mensaje",
                                        **{"aria-live": "polite"},
                                    ),
                                ],
                                className="gl-kr-bloque-decision",
                            ),
                            html.Div(
                                [
                                    html.Div(
                                        [
                                            html.Span(
                                                "Peso acumulado",
                                                className="gl-kr-mini-etiqueta",
                                            ),
                                            html.Strong(
                                                str(
                                                    contexto["pasos"][paso_inicial][
                                                        "peso_total"
                                                    ]
                                                ),
                                                id="kruskal-peso",
                                            ),
                                        ]
                                    ),
                                    html.Div(
                                        [
                                            html.Span(
                                                "Aristas del árbol",
                                                className="gl-kr-mini-etiqueta",
                                            ),
                                            html.Strong(
                                                f"{contexto['pasos'][paso_inicial]['aceptadas']}/{contexto['aristas_necesarias']}",
                                                id="kruskal-cantidad",
                                            ),
                                        ]
                                    ),
                                ],
                                className="gl-kr-metricas",
                            ),
                            html.Div(
                                [
                                    html.H4("Aristas del árbol"),
                                    html.Div(
                                        construir_arbol(paso_inicial, contexto),
                                        id="kruskal-arbol-lista",
                                        className="gl-kr-chips",
                                    ),
                                ],
                                className="gl-kr-seccion",
                            ),
                            html.Div(
                                [
                                    html.H4("Componentes conexas"),
                                    html.Div(
                                        construir_componentes(paso_inicial, contexto),
                                        id="kruskal-componentes",
                                        className="gl-kr-chips",
                                    ),
                                ],
                                className="gl-kr-seccion",
                            ),
                            html.Div(
                                construir_conclusion(paso_inicial, contexto),
                                id="kruskal-final",
                            ),
                            html.Details(
                                [
                                    html.Summary(
                                        f"Consultar las {contexto['total_aristas']} aristas ordenadas"
                                    ),
                                    html.P(
                                        "Kruskal las examina por peso creciente; no siempre necesita llegar a la última.",
                                        className="gl-kr-tabla-ayuda",
                                    ),
                                    html.Div(
                                        id="kruskal-tabla",
                                        children=construir_tabla(
                                            paso_inicial, contexto
                                        ),
                                        className="gl-kr-tabla-contenedor",
                                    ),
                                ],
                                className="gl-kr-desplegable",
                            ),
                        ],
                        className="gl-kr-tarjeta gl-kr-panel-estado",
                    ),
                ],
                className="gl-kr-distribucion",
            ),
            html.P(
                (
                    "Datos del grafo personalizado activo"
                    if grafo is not None
                    else "Datos del ejemplo: grafo completo ponderado con distancias métricas"
                ),
                className="gl-kr-nota",
            ),
        ],
        className="pagina-algoritmo pagina-kruskal",
    )


def registrar_callbacks(app):
    """Un callback central actualiza todas las vistas a partir del mismo paso."""

    @app.callback(
        Output("kruskal-paso", "data", allow_duplicate=True),
        Input("kruskal-anterior", "n_clicks"),
        Input("kruskal-siguiente", "n_clicks"),
        Input("kruskal-reiniciar", "n_clicks"),
        State("kruskal-paso", "data"),
        State("graphlab-grafo-activo", "data"),
        prevent_initial_call=True,
    )
    def mover_paso(anterior, siguiente, reiniciar, progreso, grafo):
        if not ctx.triggered[0].get("value"):
            raise PreventUpdate
        desplazamiento = {
            "kruskal-anterior": -1,
            "kruskal-siguiente": 1,
            "kruskal-reiniciar": None,
        }[ctx.triggered_id]
        try:
            contexto = contexto_kruskal(grafo)
            return avance_kruskal(
                progreso, grafo, desplazamiento, contexto["ultimo_paso"]
            )
        except ValueError as exc:
            raise PreventUpdate from exc

    @app.callback(
        Output("kruskal-grafo", "elements"),
        Output("kruskal-tabla", "children"),
        Output("kruskal-contador", "children"),
        Output("kruskal-mensaje", "children"),
        Output("kruskal-arista-actual", "children"),
        Output("kruskal-arista-peso", "children"),
        Output("kruskal-decision", "children"),
        Output("kruskal-decision", "className"),
        Output("kruskal-peso", "children"),
        Output("kruskal-cantidad", "children"),
        Output("kruskal-arbol-lista", "children"),
        Output("kruskal-componentes", "children"),
        Output("kruskal-final", "children"),
        Output("kruskal-progreso", "style"),
        Output("kruskal-anterior", "disabled"),
        Output("kruskal-siguiente", "disabled"),
        Input("kruskal-mostrar-pendientes", "value"),
        Input("kruskal-paso", "data"),
        State("graphlab-grafo-activo", "data"),
    )
    def actualizar_kruskal(mostrar, progreso, grafo):
        try:
            contexto = contexto_kruskal(grafo)
        except ValueError as exc:
            raise PreventUpdate from exc
        paso = max(0, min(contexto["ultimo_paso"], leer_paso_kruskal(progreso, grafo)))

        datos = contexto["pasos"][paso]
        arista, peso, decision, clase_decision = datos_decision(paso, contexto)
        mostrar_pendientes = "mostrar" in (mostrar or [])

        return (
            construir_elementos(paso, mostrar_pendientes, contexto),
            construir_tabla(paso, contexto),
            f"Paso {paso} de {contexto['ultimo_paso']}",
            datos["mensaje"],
            arista,
            peso,
            decision,
            clase_decision,
            str(datos["peso_total"]),
            f"{datos['aceptadas']}/{contexto['aristas_necesarias']}",
            construir_arbol(paso, contexto),
            construir_componentes(paso, contexto),
            construir_conclusion(paso, contexto),
            {"width": f"{100 * paso / contexto['ultimo_paso']:.1f}%"},
            paso == 0,
            paso == contexto["ultimo_paso"],
        )

    @app.callback(
        Output("kruskal-grafo", "stylesheet"),
        Input("kruskal-mostrar-pesos", "value"),
    )
    def alternar_pesos(mostrar):
        """Modificar solo las etiquetas; conservar paso, nodos y aristas."""
        return estilo_grafo_con_pesos("mostrar" in (mostrar or []))

    @app.callback(
        Output("kruskal-tooltip-arista", "children"),
        Output("kruskal-tooltip-arista", "className"),
        Input("kruskal-grafo", "mouseoverEdgeData"),
        Input("kruskal-grafo", "tapEdgeData"),
    )
    def mostrar_peso_al_pasar(datos_hover, datos_tap):
        """Mostrar una ficha breve al pasar el cursor o tocar una arista.

        clearOnUnhover limpia el dato de hover al retirar el cursor.
        El evento de clic permite consultar el peso en pantallas tactiles.
        """
        if "kruskal-grafo.tapEdgeData" in ctx.triggered_prop_ids:
            datos = datos_tap
        else:
            datos = datos_hover

        if not datos or datos.get("peso") is None:
            return [], "gl-kr-tooltip-arista"

        u = datos.get("source", "?")
        v = datos.get("target", "?")
        contenido = [
            html.Span("ARISTA", className="gl-kr-tooltip-titulo"),
            html.Div(
                [
                    html.Strong(f"{u}–{v}", className="gl-kr-tooltip-extremos"),
                    html.Div(
                        [
                            html.Span("Peso", className="gl-kr-tooltip-peso-label"),
                            html.Strong(
                                str(datos["peso"]), className="gl-kr-tooltip-peso-valor"
                            ),
                        ],
                        className="gl-kr-tooltip-peso",
                    ),
                ],
                className="gl-kr-tooltip-fila",
            ),
        ]
        return contenido, "gl-kr-tooltip-arista gl-kr-tooltip-visible"
