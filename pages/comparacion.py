"""Comparacion educativa de dos aproximaciones al TSP metrico.

Todos los circuitos, costos y garantias numericas proceden de models/.
Esta pagina se encarga solamente de visualizar y comparar resultados.
"""

from dash import dcc, html, Input, Output, State, ctx, no_update
import dash_bootstrap_components as dbc
import dash_cytoscape as cyto
import plotly.graph_objects as go

from components.paleta_grafos import (
    COLOR_BORDE_VERTICE,
    COLOR_ETIQUETA_VERTICE,
    COLOR_VERTICE,
)
from components.selector_origen import opciones_origen
from models.comparacion import (
    REFERENCIA,
    conjunto_aristas,
    interpretar_resultados,
    preparar_comparacion,
)
from models.instancia_tsp import costos_iguales
from models.progreso_tsp import guardar_progreso, leer_progreso
from models.tsp_optimo import MENSAJE_SIN_OPTIMO, porcentaje_error


COLOR_DOBLE = "#267CA5"
COLOR_CHRISTOFIDES = "#8062B1"
COLOR_COMPARTIDA = "#A8B8C5"


def elementos_circuito(
    circuito, aristas_compartidas=None, destacar=False, *, contexto=REFERENCIA
):
    """Grafo de un circuito con metadatos para distinguir aristas y mostrar hover."""
    compartidas = aristas_compartidas or set()
    elementos = [
        {
            "data": {"id": v, "label": v},
            "position": contexto.instancia.posiciones[v].copy(),
        }
        for v in contexto.instancia.vertices
    ]
    for orden, (u, v) in enumerate(zip(circuito[:-1], circuito[1:]), start=1):
        estado = (
            "compartida"
            if destacar and frozenset((u, v)) in compartidas
            else "exclusiva"
            if destacar
            else "normal"
        )
        elementos.append(
            {
                "data": {
                    "id": f"ruta-{orden}-{u}-{v}",
                    "source": u,
                    "target": v,
                    "arista": f"{u}–{v}",
                    "peso": contexto.instancia.pesos[frozenset((u, v))],
                    "orden": orden,
                    "estado": estado,
                },
            }
        )
    return elementos


def estilo_grafo(color):
    """Sin etiquetas de peso; se consultan mediante hover o clic."""
    return [
        {
            "selector": "node",
            "style": {
                "label": "data(label)",
                "background-color": COLOR_VERTICE,
                "color": COLOR_ETIQUETA_VERTICE,
                "text-valign": "center",
                "text-halign": "center",
                "font-size": 16,
                "font-weight": "bold",
                "width": 41,
                "height": 41,
                "border-width": 2,
                "border-color": COLOR_BORDE_VERTICE,
            },
        },
        {
            "selector": "edge",
            "style": {
                "curve-style": "straight",
                "line-color": color,
                "width": 4,
                "opacity": 0.96,
                "target-arrow-shape": "triangle",
                "target-arrow-color": color,
                "arrow-scale": 0.8,
            },
        },
        {
            "selector": 'edge[estado = "compartida"]',
            "style": {
                "line-color": COLOR_COMPARTIDA,
                "target-arrow-color": COLOR_COMPARTIDA,
                "opacity": 0.85,
                "width": 3.5,
            },
        },
        {
            "selector": 'edge[estado = "exclusiva"]',
            "style": {"line-color": color, "target-arrow-color": color, "width": 4.6},
        },
    ]


def texto_circuito(circuito):
    return " → ".join(circuito)


def datos_para_vista(inicio, destacar=False, *, contexto=REFERENCIA):
    """Derivar ambas vistas del mismo origen; no modificar los circuitos."""
    if inicio not in contexto.resultados:
        inicio = contexto.instancia.vertices[0]
    datos = contexto.resultados[inicio]
    comunes = conjunto_aristas(datos["doble"]) & conjunto_aristas(datos["christofides"])
    return (
        elementos_circuito(datos["doble"], comunes, destacar, contexto=contexto),
        elementos_circuito(datos["christofides"], comunes, destacar, contexto=contexto),
    )


def resumen_diferencia(datos):
    """La diferencia se presenta con signo explicito, sin insinuar una regla universal."""
    diferencia = datos["costo_doble"] - datos["costo_christofides"]
    if costos_iguales(datos["costo_doble"], datos["costo_christofides"]):
        return "0", "Empate en costo", "empate"
    if diferencia > 0:
        return f"{diferencia:g}", "Menor costo: Christofides", "favor-christofides"
    return f"{-diferencia:g}", "Menor costo: Doble árbol", "favor-doble"


def mensaje_comparacion(datos, costo_optimo=None):
    """Presentar una interpretacion matematica sin repetir los KPI superiores."""
    lectura = interpretar_resultados(datos, costo_optimo)
    clase_titulo = "gl-cm-observacion-fuerte"
    if lectura["alcanza_optimo"]:
        clase_titulo += " gl-cm-observacion-optima"

    titulo = lectura["titulo"]
    if lectura["alcanza_optimo"]:
        titulo = [html.Span("✓ ", **{"aria-hidden": "true"}), titulo]

    return [
        html.P(titulo, className=clase_titulo),
        html.P(lectura["detalle"]),
        html.P(lectura["nota"], className="gl-cm-aclaracion"),
    ]


def tabla_costos(datos, *, contexto=REFERENCIA):
    filas = [
        (
            "Árbol mínimo de Kruskal",
            str(contexto.instancia.peso_arbol),
            str(contexto.instancia.peso_arbol),
        ),
        (
            "Aristas añadidas",
            f"{len(contexto.instancia.vertices) - 1} copias",
            f"{len(contexto.emparejamiento.mejor['parejas'])} del matching",
        ),
        (
            "Costo antes de los atajos",
            str(contexto.instancia.peso_doble),
            f"{contexto.instancia.peso_arbol} + {contexto.emparejamiento.mejor['costo']} = {contexto.emparejamiento.peso_multigrafo}",
        ),
        (
            "Cantidad de atajos",
            str(datos["atajos_doble"]),
            str(datos["atajos_christofides"]),
        ),
        (
            "Ahorro acumulado por atajos",
            str(datos["ahorro_doble"]),
            str(datos["ahorro_christofides"]),
        ),
        (
            "Costo final del circuito",
            str(datos["costo_doble"]),
            str(datos["costo_christofides"]),
        ),
        ("Garantía teórica (TSP métrico)", "≤ 2 × OPT", "≤ 1,5 × OPT"),
    ]
    if contexto.optimo is not None:
        filas.append(
            (
                "Desviación del óptimo exacto",
                porcentaje_error(datos["costo_doble"], contexto.optimo),
                porcentaje_error(datos["costo_christofides"], contexto.optimo),
            )
        )
    return dbc.Table(
        [
            html.Thead(
                html.Tr(
                    [
                        html.Th("Concepto"),
                        html.Th("Doble árbol · 2-TSP"),
                        html.Th("Christofides"),
                    ]
                )
            ),
            html.Tbody(
                [
                    html.Tr(
                        [html.Td(concepto), html.Td(doble), html.Td(chris)],
                        className="gl-cm-fila-final"
                        if concepto == "Costo final del circuito"
                        else "",
                    )
                    for concepto, doble, chris in filas
                ]
            ),
        ],
        responsive=True,
        hover=True,
        size="sm",
        className="gl-cm-tabla",
    )


def tabla_origenes(inicio, *, contexto=REFERENCIA):
    filas = []
    for origen in contexto.instancia.vertices:
        datos = contexto.resultados[origen]
        diferencia = datos["costo_doble"] - datos["costo_christofides"]
        if costos_iguales(datos["costo_doble"], datos["costo_christofides"]):
            etiqueta = "Empate"
        elif diferencia > 0:
            etiqueta = f"Christofides por {diferencia:g}"
        else:
            etiqueta = f"Doble árbol por {-diferencia:g}"
        filas.append(
            html.Tr(
                [
                    html.Td(origen),
                    html.Td(datos["costo_doble"]),
                    html.Td(datos["costo_christofides"]),
                    html.Td("Sí" if datos["mismo_ciclo"] else "No"),
                    html.Td(etiqueta),
                ],
                className="gl-cm-fila-activa" if origen == inicio else "",
            )
        )
    return dbc.Table(
        [
            html.Thead(
                html.Tr(
                    [
                        html.Th("Origen"),
                        html.Th("Doble árbol"),
                        html.Th("Christofides"),
                        html.Th("¿Mismo ciclo?"),
                        html.Th("Menor costo"),
                    ]
                )
            ),
            html.Tbody(filas),
        ],
        responsive=True,
        hover=True,
        size="sm",
        className="gl-cm-tabla",
    )


def figura_costos(inicio, *, contexto=REFERENCIA):
    """Barras con referencia al optimo exacto; clic sobre barra selecciona origen."""
    fig = go.Figure()
    for clave, nombre, color in (
        ("costo_doble", "Doble árbol", COLOR_DOBLE),
        ("costo_christofides", "Christofides", COLOR_CHRISTOFIDES),
    ):
        fig.add_trace(
            go.Bar(
                x=contexto.instancia.vertices,
                y=[contexto.resultados[v][clave] for v in contexto.instancia.vertices],
                name=nombre,
                marker={
                    "color": color,
                    "line": {
                        "color": [
                            "#1B3448" if v == inicio else color
                            for v in contexto.instancia.vertices
                        ],
                        "width": [
                            2.5 if v == inicio else 0
                            for v in contexto.instancia.vertices
                        ],
                    },
                    "opacity": [
                        1 if v == inicio else 0.72 for v in contexto.instancia.vertices
                    ],
                },
                customdata=[v for v in contexto.instancia.vertices],
                hovertemplate="Origen %{x}<br>Costo: <b>%{y}</b><extra>"
                + nombre
                + "</extra>",
            )
        )
    if contexto.optimo is not None:
        fig.add_hline(
            y=contexto.optimo,
            line_color="#788998",
            line_dash="dot",
            line_width=1.5,
            annotation_text=f"Óptimo exacto: {contexto.optimo}",
            annotation_position="top left",
            annotation_font_color="#586E80",
            annotation_font_size=11,
        )
    fig.update_layout(
        barmode="group",
        bargap=0.25,
        bargroupgap=0.08,
        height=275,
        margin=dict(l=32, r=15, t=30, b=30),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Segoe UI, Arial, sans-serif", color="#425971", size=12),
        legend=dict(orientation="h", x=0, y=1.17, xanchor="left", yanchor="top"),
        hovermode="closest",
        clickmode="event+select",
        transition=dict(duration=180),
    )
    fig.update_xaxes(
        title_text="Vértice inicial",
        type="category",
        showgrid=False,
        linecolor="#DCE5EC",
        tickfont=dict(size=12),
    )
    costos = [
        resultado[k]
        for resultado in contexto.resultados.values()
        for k in ("costo_doble", "costo_christofides")
    ]
    if contexto.optimo is not None:
        costos.append(contexto.optimo)
    minimo, maximo = min(costos), max(costos)
    margen = max((maximo - minimo) * 0.1, minimo * 0.06)
    base = max(0, minimo - margen)
    fig.update_yaxes(
        title_text=f"Costo (escala desde {base:.3g})",
        range=[base, maximo + margen],
        gridcolor="#E9EEF2",
        zeroline=False,
        tickfont=dict(size=11),
    )
    return fig


def tarjeta_grafo(titulo, id_grafo, id_ruta, id_tooltip, color, circuito, *, contexto):
    return html.Section(
        [
            html.Div(
                [
                    html.Div(
                        [
                            html.Span(
                                "CICLO HAMILTONIANO", className="gl-cm-sobretitulo"
                            ),
                            html.H3(titulo),
                        ]
                    ),
                    html.Span(
                        "Pasa el cursor sobre una arista para ver su peso",
                        className="gl-cm-instruccion",
                    ),
                ],
                className="gl-cm-grafo-titulo",
            ),
            html.Div(
                [
                    cyto.Cytoscape(
                        id=id_grafo,
                        layout={"name": "preset", "fit": True, "padding": 35},
                        elements=elementos_circuito(circuito, contexto=contexto),
                        stylesheet=estilo_grafo(color),
                        className="gl-cm-grafo",
                        style={"width": "100%", "height": "350px"},
                        autoungrabify=True,
                        clearOnUnhover=True,
                    ),
                    html.Div(id=id_tooltip, className="gl-cm-tooltip"),
                ],
                className="gl-cm-grafo-contenedor",
            ),
            html.Div(texto_circuito(circuito), id=id_ruta, className="gl-cm-recorrido"),
        ],
        className="gl-cm-tarjeta gl-cm-tarjeta-grafo",
    )


def tarjeta_kpi(etiqueta, valor, clase, id_valor, id_detalle=None, detalle=""):
    return html.Div(
        [
            html.Span(etiqueta, className="gl-cm-kpi-etiqueta"),
            html.Strong(str(valor), id=id_valor, className="gl-cm-kpi-valor"),
            html.Span(detalle, id=id_detalle, className="gl-cm-kpi-detalle")
            if id_detalle
            else html.Span(detalle, className="gl-cm-kpi-detalle"),
        ],
        className=f"gl-cm-kpi gl-cm-kpi-{clase}",
    )


def crear_pagina(*, grafo=None, memoria=None):
    contexto = REFERENCIA if grafo is None else preparar_comparacion(grafo)
    inicio, _ = leer_progreso(
        memoria, "comparacion", grafo, contexto.instancia.vertices
    )
    datos = contexto.resultados[inicio]
    diferencia, etiqueta, _ = resumen_diferencia(datos)
    return html.Div(
        [
            html.Div(
                [
                    html.Div(
                        [
                            html.Span(
                                "ANÁLISIS COMPARATIVO", className="gl-cm-sobretitulo"
                            ),
                            html.H2("Comparación de algoritmos"),
                            html.P(
                                "Dos aproximaciones al TSP métrico, sobre el mismo grafo y con el mismo origen."
                            ),
                        ]
                    ),
                    html.Div(
                        [
                            html.Button(
                                "Ver código Python",
                                id={
                                    "type": "graphlab-abrir-codigo",
                                    "index": "comparacion",
                                },
                                n_clicks=0,
                                type="button",
                                className="gl-ver-codigo gl-abrir-codigo",
                            ),
                            html.Div(
                                [
                                    html.Span(
                                        "Prueba distintos orígenes",
                                        className="gl-cm-origen-etiqueta",
                                    ),
                                    opciones_origen(
                                        "comparacion-inicio",
                                        "gl-cm-origen-opciones",
                                        contexto.instancia.vertices,
                                        inicio,
                                    ),
                                ],
                                className="gl-cm-origen",
                            ),
                            html.Div(
                                [
                                    dbc.Switch(
                                        id="comparacion-diferencias",
                                        label="Destacar diferencias",
                                        value=False,
                                        className="gl-cm-switch",
                                    ),
                                ],
                                className="gl-cm-filtro",
                            ),
                        ],
                        className="gl-cm-filtros",
                    ),
                ],
                className="gl-cm-intro",
            ),
            html.Div(
                [
                    tarjeta_kpi(
                        "Doble árbol · 2-TSP",
                        datos["costo_doble"],
                        "doble",
                        "comparacion-doble-costo",
                        detalle="Costo final",
                    ),
                    tarjeta_kpi(
                        "Christofides",
                        datos["costo_christofides"],
                        "christofides",
                        "comparacion-christofides-costo",
                        detalle="Costo final",
                    ),
                    tarjeta_kpi(
                        "Diferencia",
                        diferencia,
                        "diferencia",
                        "comparacion-diferencia",
                        "comparacion-diferencia-etiqueta",
                        etiqueta,
                    ),
                ],
                className="gl-cm-kpis",
            ),
            html.Div(
                [
                    tarjeta_grafo(
                        "Doble árbol · 2-TSP",
                        "comparacion-doble-grafo",
                        "comparacion-doble-ruta",
                        "comparacion-tooltip-doble",
                        COLOR_DOBLE,
                        datos["doble"],
                        contexto=contexto,
                    ),
                    tarjeta_grafo(
                        "Christofides",
                        "comparacion-christofides-grafo",
                        "comparacion-christofides-ruta",
                        "comparacion-tooltip-christofides",
                        COLOR_CHRISTOFIDES,
                        datos["christofides"],
                        contexto=contexto,
                    ),
                ],
                className="gl-cm-grafos",
            ),
            html.Div(
                [
                    html.Div(
                        [
                            html.Span(
                                [
                                    html.Span(
                                        "●", className="gl-cm-leyenda-compartida"
                                    ),
                                    " Arista compartida",
                                ],
                                className="gl-cm-leyenda-item",
                            ),
                            html.Span(
                                [
                                    html.Span("●", className="gl-cm-leyenda-doble"),
                                    " Exclusiva de doble árbol",
                                ],
                                className="gl-cm-leyenda-item",
                            ),
                            html.Span(
                                [
                                    html.Span(
                                        "●", className="gl-cm-leyenda-christofides"
                                    ),
                                    " Exclusiva de Christofides",
                                ],
                                className="gl-cm-leyenda-item",
                            ),
                        ],
                        id="comparacion-leyenda-diferencias",
                        className="gl-cm-leyenda-oculta",
                    ),
                    html.Section(
                        [
                            html.H3("¿Qué observamos?"),
                            html.Div(
                                mensaje_comparacion(datos, contexto.optimo),
                                id="comparacion-conclusion",
                                **{"aria-live": "polite"},
                            ),
                        ],
                        className="gl-cm-tarjeta gl-cm-conclusion",
                    ),
                ],
                className="gl-cm-bloque-conclusion",
            ),
            html.Details(
                [
                    html.Summary("Desglose de costos y construcción"),
                    html.Div(
                        tabla_costos(datos, contexto=contexto),
                        id="comparacion-costos",
                        className="gl-cm-tabla-contenedor",
                    ),
                ],
                className="gl-cm-detalles",
            ),
            html.Section(
                [
                    html.Div(
                        [
                            html.Div(
                                [
                                    html.Span(
                                        "EXPLORACIÓN DE contexto.resultados",
                                        className="gl-cm-sobretitulo",
                                    ),
                                    html.H3(
                                        "¿Qué ocurre al cambiar el vértice inicial?"
                                    ),
                                ]
                            ),
                            html.Span(
                                (
                                    f"Óptimo exacto: {contexto.optimo}"
                                    if contexto.optimo is not None
                                    else MENSAJE_SIN_OPTIMO
                                ),
                                className="gl-cm-optimo",
                            ),
                        ],
                        className="gl-cm-seccion-cabecera",
                    ),
                    html.P(
                        "Haz clic en una barra para comparar los recorridos desde ese origen.",
                        className="gl-cm-texto-secundario",
                    ),
                    dcc.Graph(
                        id="comparacion-grafico-origenes",
                        figure=figura_costos(inicio, contexto=contexto),
                        config={"displayModeBar": False, "responsive": True},
                        className="gl-cm-grafico-barras",
                        style={"height": "275px", "width": "100%"},
                    ),
                    html.P(
                        "La heurística puede construir ciclos distintos según el origen. "
                        "Cambiar el origen no modifica el TSP óptimo del grafo.",
                        className="gl-cm-texto-secundario gl-cm-nota-grafico",
                    ),
                    html.Details(
                        [
                            html.Summary("Ver tabla de todos los orígenes"),
                            html.Div(
                                tabla_origenes(inicio, contexto=contexto),
                                id="comparacion-tabla-origenes",
                                className="gl-cm-tabla-contenedor",
                            ),
                        ],
                        className="gl-cm-detalles gl-cm-detalles-interno",
                    ),
                ],
                className="gl-cm-tarjeta gl-cm-analisis",
            ),
        ],
        className="pagina-algoritmo pagina-comparacion",
    )


def contenido_hover_arista(datos):
    if not datos or datos.get("peso") is None:
        return [], "gl-cm-tooltip"
    estado = datos.get("estado", "normal")
    etiquetas = {
        "compartida": "COMPARTIDA POR AMBOS CICLOS",
        "exclusiva": "EXCLUSIVA DE ESTE CICLO",
        "normal": "ARISTA DEL CIRCUITO",
    }
    return [
        html.Span(
            etiquetas.get(estado, "ARISTA"), className="gl-cm-tooltip-sobretitulo"
        ),
        html.Div(
            [
                html.Strong(datos.get("arista", "—"), className="gl-cm-tooltip-arista"),
                html.Div(
                    [
                        html.Span("Peso", className="gl-cm-tooltip-etiqueta"),
                        html.Strong(
                            str(datos["peso"]), className="gl-cm-tooltip-valor"
                        ),
                    ],
                    className="gl-cm-tooltip-peso",
                ),
            ],
            className="gl-cm-tooltip-fila",
        ),
    ], "gl-cm-tooltip gl-cm-tooltip-visible"


def registrar_callbacks(app):
    @app.callback(
        Output("comparacion-doble-grafo", "elements"),
        Output("comparacion-christofides-grafo", "elements"),
        Output("comparacion-doble-costo", "children"),
        Output("comparacion-christofides-costo", "children"),
        Output("comparacion-diferencia", "children"),
        Output("comparacion-diferencia-etiqueta", "children"),
        Output("comparacion-doble-ruta", "children"),
        Output("comparacion-christofides-ruta", "children"),
        Output("comparacion-conclusion", "children"),
        Output("comparacion-costos", "children"),
        Output("comparacion-tabla-origenes", "children"),
        Output("comparacion-grafico-origenes", "figure"),
        Output("comparacion-leyenda-diferencias", "className"),
        Output("graphlab-ejecucion", "data", allow_duplicate=True),
        Input("comparacion-inicio", "value"),
        Input("comparacion-diferencias", "value"),
        State("graphlab-grafo-activo", "data"),
        State("graphlab-ejecucion", "data"),
        prevent_initial_call="initial_duplicate",
    )
    def actualizar_comparacion(inicio, destacar, grafo, memoria):
        contexto = REFERENCIA if grafo is None else preparar_comparacion(grafo)
        if inicio not in contexto.resultados:
            inicio = contexto.instancia.vertices[0]
        datos = contexto.resultados[inicio]
        grafo_doble, grafo_chris = datos_para_vista(
            inicio, bool(destacar), contexto=contexto
        )
        diferencia, etiqueta, _ = resumen_diferencia(datos)
        return (
            grafo_doble,
            grafo_chris,
            str(datos["costo_doble"]),
            str(datos["costo_christofides"]),
            diferencia,
            etiqueta,
            texto_circuito(datos["doble"]),
            texto_circuito(datos["christofides"]),
            mensaje_comparacion(datos, contexto.optimo),
            tabla_costos(datos, contexto=contexto),
            tabla_origenes(inicio, contexto=contexto),
            figura_costos(inicio, contexto=contexto),
            "gl-cm-leyenda" if destacar else "gl-cm-leyenda-oculta",
            guardar_progreso(
                memoria, "comparacion", grafo, contexto.instancia.vertices, inicio, 0
            )
            if ctx.triggered_id == "comparacion-inicio"
            else no_update,
        )

    @app.callback(
        Output("comparacion-inicio", "value"),
        Input("comparacion-grafico-origenes", "clickData"),
        State("comparacion-inicio", "options"),
        prevent_initial_call=True,
    )
    def elegir_origen_desde_grafico(click_data, opciones):
        if not isinstance(click_data, dict) or not click_data.get("points"):
            return no_update
        origen = click_data["points"][0].get("customdata")
        return (
            origen
            if isinstance(origen, str)
            and origen in {opcion["value"] for opcion in opciones}
            else no_update
        )

    @app.callback(
        Output("comparacion-tooltip-doble", "children"),
        Output("comparacion-tooltip-doble", "className"),
        Input("comparacion-doble-grafo", "mouseoverEdgeData"),
        Input("comparacion-doble-grafo", "tapEdgeData"),
        Input("comparacion-inicio", "value"),
        Input("comparacion-diferencias", "value"),
    )
    def hover_doble(hover, tap, _inicio, _destacar):
        activadores = ctx.triggered_prop_ids
        if "comparacion-doble-grafo.tapEdgeData" in activadores:
            return contenido_hover_arista(tap)
        if "comparacion-doble-grafo.mouseoverEdgeData" in activadores:
            return contenido_hover_arista(hover)
        return [], "gl-cm-tooltip"

    @app.callback(
        Output("comparacion-tooltip-christofides", "children"),
        Output("comparacion-tooltip-christofides", "className"),
        Input("comparacion-christofides-grafo", "mouseoverEdgeData"),
        Input("comparacion-christofides-grafo", "tapEdgeData"),
        Input("comparacion-inicio", "value"),
        Input("comparacion-diferencias", "value"),
    )
    def hover_christofides(hover, tap, _inicio, _destacar):
        activadores = ctx.triggered_prop_ids
        if "comparacion-christofides-grafo.tapEdgeData" in activadores:
            return contenido_hover_arista(tap)
        if "comparacion-christofides-grafo.mouseoverEdgeData" in activadores:
            return contenido_hover_arista(hover)
        return [], "gl-cm-tooltip"
