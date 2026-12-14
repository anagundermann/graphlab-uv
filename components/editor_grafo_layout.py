"""Interfaz del editor. Sin reglas matematicas ni callbacks.

Cada elemento interactivo tiene un id estable; la matriz se reconstruye solo
cuando cambian sus datos, no cuando se selecciona una arista.
"""

from dash import dcc, html
import dash_bootstrap_components as dbc
import dash_cytoscape as cyto

from components.paleta_grafos import (
    COLOR_ARISTA,
    COLOR_BORDE_VERTICE,
    COLOR_ETIQUETA_VERTICE,
    COLOR_VERTICE,
)

from models.diagnostico_editor import (
    estado_de_aplicacion,
    pares_primera_violacion,
    texto_diagnostico,
)
from models.contrato_grafo import MAX_PESO, MIN_PESO
from models.grafo_activo import impedimento_kruskal
from models.grafo_personalizado import (
    MAX_VERTICES,
    MIN_VERTICES,
    crear_estado_inicial,
    configuracion_vista_grafo,
    diagnostico_grafo,
    elementos_para_vista,
    estado_de_ejemplo,
    clave_peso,
    nombres_vertices,
    peso_entre,
    peso_invalido,
)


def _paso(numero, titulo):
    return html.Div(
        [html.Span(str(numero), className="gl-ig-paso-numero"), html.H3(titulo)],
        className="gl-ig-paso-titulo",
    )


def construir_matriz(estado):
    """Construye la matriz simetrica y celdas seleccionables por clic."""
    nombres = nombres_vertices(estado["cantidad"], estado["formato"])
    revision = int(estado.get("revision", 0))
    encabezado = html.Tr(
        [html.Th("", scope="col")] + [html.Th(v, scope="col") for v in nombres]
    )
    filas = []
    for i, u in enumerate(nombres):
        celdas = [html.Th(u, scope="row")]
        for j, v in enumerate(nombres):
            if i == j:
                celda = html.Td("—", className="gl-ig-celda-diagonal")
            else:
                peso = peso_entre(estado, i, j)
                identificador = {
                    "type": "ingresar-grafo-seleccion-celda",
                    "i": i,
                    "j": j,
                    "revision": revision,
                }
                if i < j:
                    bruto = (estado.get("pesos") or {}).get(clave_peso(i, j))
                    invalido = peso_invalido(estado, i, j)
                    celda = html.Td(
                        dcc.Input(
                            id={
                                "type": "ingresar-grafo-peso",
                                "i": i,
                                "j": j,
                                "revision": revision,
                            },
                            type="number",
                            step="any",
                            debounce=False,
                            value=bruto,
                            placeholder="Inválido" if invalido else "—",
                            className=(
                                "gl-ig-celda-entrada gl-ig-celda-entrada-invalida"
                                if invalido
                                else "gl-ig-celda-entrada"
                            ),
                        ),
                        id=identificador,
                        n_clicks=0,
                        className="gl-ig-celda-editable",
                        title=f"Arista {u}–{v} · peso entre {MIN_PESO:g} y {MAX_PESO:g}",
                    )
                else:
                    celda = html.Td(
                        html.Span(
                            str(peso) if peso is not None else "—",
                            id={
                                "type": "ingresar-grafo-reflejo",
                                "i": i,
                                "j": j,
                                "revision": revision,
                            },
                        ),
                        id=identificador,
                        n_clicks=0,
                        className=(
                            "gl-ig-celda-reflejada"
                            if peso is not None
                            else "gl-ig-celda-pendiente"
                        ),
                        title=f"Seleccionar arista {v}–{u}",
                    )
            celdas.append(celda)
        filas.append(html.Tr(celdas))
    return html.Div(
        html.Table(
            [html.Thead(encabezado), html.Tbody(filas)],
            className="gl-ig-matriz-tabla",
            style={"minWidth": f"{(len(nombres) + 1) * 49}px"},
            **{"aria-label": f"Matriz de pesos de {len(nombres)} vertices"},
        ),
        className="gl-ig-matriz-desplazamiento",
    )


def estilos_grafo_editor(seleccion=None, mostrar_pesos=False, estado=None):
    """Un solo estilo Cytoscape, con seleccion y pesos opcionales."""
    estilos = [
        {
            "selector": "node",
            "style": {
                "label": "data(label)",
                "background-color": COLOR_VERTICE,
                "color": COLOR_ETIQUETA_VERTICE,
                "font-size": 15,
                "font-weight": "bold",
                "text-halign": "center",
                "text-valign": "center",
                "width": 39,
                "height": 39,
                "border-color": COLOR_BORDE_VERTICE,
                "border-width": 2,
            },
        },
        {
            "selector": "edge",
            "style": {
                "curve-style": "straight",
                "line-color": COLOR_ARISTA,
                "width": 2,
            },
        },
    ]
    if mostrar_pesos:
        estilos.append(
            {
                "selector": "edge",
                "style": {
                    "label": "data(peso)",
                    "font-size": 9,
                    "color": "#3b6077",
                    "text-rotation": "autorotate",
                    "text-background-color": "#ffffff",
                    "text-background-opacity": 0.88,
                    "text-background-padding": "2px",
                },
            }
        )
    if estado and isinstance(seleccion, dict):
        try:
            i, j = int(seleccion["i"]), int(seleccion["j"])
            cantidad = int(estado["cantidad"])
            if 0 <= i < j < cantidad and peso_entre(estado, i, j) is not None:
                nombres = nombres_vertices(cantidad, estado["formato"])
                advertencia = (i, j) in pares_primera_violacion(estado)
                color_linea = "#d68b3c" if advertencia else "#1889b0"
                color_texto = "#8c4c13" if advertencia else "#175b79"
                fondo_texto = "#fff8ed" if advertencia else "#eff9fd"
                color_nodos = "#efb15e" if advertencia else "#61b9d3"
                estilos.extend(
                    [
                        {
                            "selector": f"#arista-{i}-{j}",
                            "style": {
                                "line-color": color_linea,
                                "width": 5,
                                "opacity": 1,
                                "z-index": 20,
                                "label": "data(peso)",
                                "font-size": 13,
                                "font-weight": "bold",
                                "color": color_texto,
                                "text-background-color": fondo_texto,
                                "text-background-opacity": 1,
                                "text-background-padding": "4px",
                            },
                        },
                        {
                            "selector": f'node[id = "{nombres[i]}"], node[id = "{nombres[j]}"]',
                            "style": {
                                "border-color": color_nodos,
                                "border-width": 4,
                            },
                        },
                    ]
                )
        except (KeyError, TypeError, ValueError):
            pass
    return estilos


def _vista_grafo(estado):
    return cyto.Cytoscape(
        id="ingresar-grafo-vista-ejemplo",
        elements=elementos_para_vista(estado),
        stylesheet=estilos_grafo_editor(),
        layout=configuracion_vista_grafo(estado),
        className="gl-ig-grafo-cytoscape",
        style={"width": "100%", "height": "100%"},
        autoungrabify=True,
        userZoomingEnabled=False,
        userPanningEnabled=False,
        minZoom=0.25,
        maxZoom=3,
    )


def etiqueta_metrica(info):
    if info["metrico"] is True:
        return "✓  Métrico: Sí", "gl-ig-estado-metrico"
    if info["metrico"] is False:
        return "!  Métrico: No", "gl-ig-estado-metrico gl-ig-estado-no-metrico"
    return "○  Métrico: Sin evaluar", "gl-ig-estado-metrico gl-ig-estado-pendiente"


def texto_ciclos_candidatos(info):
    return f"{info['ciclos']:,}".replace(",", ".")


def _etiqueta_vista(estado):
    if estado_de_ejemplo(estado):
        return "Ejemplo precargado"
    if not estado.get("pesos"):
        return "Matriz vacía"
    if estado.get("origen") == "aleatorio":
        return "Grafo aleatorio editado" if estado.get("editado") else "Grafo aleatorio"
    return "Grafo en edición"


def crear_layout_editor_grafo(estado=None):
    estado = crear_estado_inicial() if estado is None else estado
    try:
        info = diagnostico_grafo(estado)
    except ValueError:
        return html.Div(
            "El estado del editor no es válido. Recarga la aplicación para volver al ejemplo.",
            className="graphlab-aviso-grafo-activo",
            role="status",
        )
    texto_metrico, clase_metrico = etiqueta_metrica(info)
    diagnostico = texto_diagnostico(estado, info=info)
    estado_aplicacion, clase_aplicacion = estado_de_aplicacion(estado, None)
    return html.Div(
        [
            html.Div(
                [
                    html.Span("EXPERIMENTACIÓN", className="gl-ig-eyebrow"),
                    html.H2("Ingresa tu propio grafo"),
                    html.P(
                        "Define un grafo ponderado mediante su matriz de pesos "
                        "y explora cómo se comportan los algoritmos."
                    ),
                ],
                className="gl-ig-intro",
            ),
            html.Div(
                [
                    html.Section(
                        [
                            _paso(1, "Definir vértices"),
                            html.Div(
                                [
                                    html.Span("Cantidad de vértices (3–10)"),
                                    dcc.Input(
                                        type="number",
                                        id="ingresar-grafo-numero-vertices",
                                        min=MIN_VERTICES,
                                        max=MAX_VERTICES,
                                        step=1,
                                        debounce=True,
                                        value=info["cantidad"],
                                        className="gl-ig-numero-vertices",
                                    ),
                                ],
                                className="gl-ig-cantidad",
                            ),
                            # Las etiquetas son siempre letras en la interfaz.
                            # Conservamos el ID y la propiedad value para no
                            # modificar el callback existente de Dash.
                            dcc.RadioItems(
                                id="ingresar-grafo-formato",
                                options=[{"label": "Letras", "value": "letras"}],
                                value="letras",
                                style={"display": "none"},
                            ),
                            _paso(2, "Ingresar matriz de pesos"),
                            html.Div(
                                [
                                    html.Strong("Matriz simétrica"),
                                    html.Span(
                                        "La mitad inferior refleja los cambios automáticamente."
                                    ),
                                ],
                                className="gl-ig-instruccion-matriz",
                            ),
                            html.Div(
                                construir_matriz(estado), id="ingresar-grafo-matriz"
                            ),
                            html.P(
                                "Selecciona una celda para destacar su arista en el dibujo.",
                                className="gl-ig-ayuda-matriz",
                            ),
                            html.Div(
                                [
                                    html.Button(
                                        "Restaurar ejemplo",
                                        id="ingresar-grafo-restaurar",
                                        type="button",
                                        className="gl-ig-boton gl-ig-boton-secundario",
                                    ),
                                    html.Button(
                                        "Limpiar matriz",
                                        id="ingresar-grafo-limpiar",
                                        type="button",
                                        className="gl-ig-boton gl-ig-boton-secundario",
                                    ),
                                ],
                                className="gl-ig-acciones-matriz",
                            ),
                        ],
                        className="gl-ig-panel gl-ig-panel-matriz",
                    ),
                    html.Section(
                        [
                            html.Div(
                                [
                                    html.H3("Vista del grafo"),
                                    html.Span(
                                        f"{_etiqueta_vista(estado)} · {info['cantidad']} vértices",
                                        id="ingresar-grafo-grafo-aclaracion",
                                        className="gl-ig-grafo-aclaracion",
                                    ),
                                ],
                                className="gl-ig-grafo-encabezado",
                            ),
                            # Los indicadores se integran en el panel del grafo.
                            # Se conservan los IDs originales de todos los callbacks.
                            html.Div(
                                [
                                    html.Div(
                                        [
                                            html.Span("Vértices"),
                                            html.Strong(
                                                str(info["cantidad"]),
                                                id="ingresar-grafo-info-vertices",
                                            ),
                                        ],
                                        className="gl-ig-resumen-dato",
                                    ),
                                    html.Div(
                                        [
                                            html.Span("Aristas"),
                                            html.Strong(
                                                f"{info['aristas']} / {info['aristas_posibles']}",
                                                id="ingresar-grafo-info-aristas",
                                            ),
                                        ],
                                        className="gl-ig-resumen-dato",
                                    ),
                                    html.Div(
                                        [
                                            html.Span("Conexo"),
                                            html.Strong(
                                                "Sí" if info["conexo"] else "No",
                                                id="ingresar-grafo-info-conexo",
                                            ),
                                        ],
                                        className="gl-ig-resumen-dato",
                                    ),
                                    html.Div(
                                        html.Strong(
                                            texto_metrico,
                                            id="ingresar-grafo-info-metrico",
                                        ),
                                        id="ingresar-grafo-estado-metrico",
                                        className=clase_metrico,
                                    ),
                                    html.Div(
                                        [
                                            html.Span("Máx. ciclos TSP"),
                                            html.Strong(
                                                texto_ciclos_candidatos(info),
                                                id="ingresar-grafo-ciclos",
                                            ),
                                        ],
                                        className="gl-ig-resumen-dato",
                                        title=(
                                            "Máximo de ciclos candidatos del grafo completo "
                                            "simétrico: (n−1)! / 2"
                                        ),
                                    ),
                                ],
                                className="gl-ig-resumen-grid",
                            ),
                            html.Div(
                                diagnostico,
                                id="ingresar-grafo-diagnostico",
                                className=(
                                    "gl-ig-diagnostico"
                                    if diagnostico
                                    else "gl-ig-diagnostico gl-ig-oculto"
                                ),
                                role="status",
                            ),
                            html.Div(
                                _vista_grafo(estado), className="gl-ig-grafo-escena"
                            ),
                            html.Div(
                                [
                                    html.Button(
                                        "Generar aleatorio",
                                        id="ingresar-grafo-aleatorio",
                                        type="button",
                                        title="Generar nuevas posiciones y nuevos pesos",
                                        className="gl-ig-herramienta",
                                    ),
                                    html.Button(
                                        "Girar 45°",
                                        id="ingresar-grafo-reorganizar",
                                        type="button",
                                        title="Girar la disposición sin cambiar pesos ni cruces del AGM",
                                        className="gl-ig-herramienta",
                                    ),
                                    html.Button(
                                        "Ajustar vista",
                                        id="ingresar-grafo-ajustar-vista",
                                        type="button",
                                        className="gl-ig-herramienta",
                                    ),
                                    html.Button(
                                        "−",
                                        id="ingresar-grafo-zoom-menos",
                                        type="button",
                                        **{"aria-label": "Alejar grafo"},
                                        className="gl-ig-herramienta gl-ig-herramienta-icono",
                                    ),
                                    html.Button(
                                        "+",
                                        id="ingresar-grafo-zoom-mas",
                                        type="button",
                                        **{"aria-label": "Acercar grafo"},
                                        className="gl-ig-herramienta gl-ig-herramienta-icono",
                                    ),
                                    dcc.Checklist(
                                        id="ingresar-grafo-mostrar-pesos",
                                        options=[
                                            {"label": "Mostrar pesos", "value": "pesos"}
                                        ],
                                        value=[],
                                        className="gl-ig-mostrar-pesos",
                                        inputStyle={"marginRight": "5px"},
                                    ),
                                ],
                                className="gl-ig-herramientas",
                            ),
                            html.Div(
                                "Selecciona una distancia en la matriz o una arista en el grafo.",
                                id="ingresar-grafo-detalle-arista",
                                className="gl-ig-detalle-arista",
                                **{"aria-live": "polite"},
                            ),
                            html.Div(
                                [
                                    html.Div(
                                        estado_aplicacion,
                                        id="ingresar-grafo-aplicacion-estado",
                                        className=f"gl-ig-aplicacion {clase_aplicacion}",
                                        role="status",
                                    ),
                                    html.Button(
                                        "Aplicar grafo y abrir Kruskal",
                                        id="ingresar-grafo-aplicar",
                                        type="button",
                                        disabled=bool(impedimento_kruskal(info)),
                                        title="Kruskal requiere un grafo conexo con pesos válidos",
                                        className="gl-ig-boton gl-ig-boton-principal",
                                    ),
                                ],
                                className="gl-ig-acciones-final",
                            ),
                        ],
                        className="gl-ig-panel gl-ig-panel-vista",
                    ),
                ],
                className="gl-ig-distribucion",
            ),
            # Evita reconstruir los inputs cuando cambia solo un peso. Asi
            # no se pierde el foco mientras la persona escribe.
            dcc.Store(
                id="ingresar-grafo-revision-renderizada",
                data=int(estado.get("revision", 0)),
            ),
            dcc.Store(id="ingresar-grafo-accion-pendiente", data=None),
            dcc.Store(id="ingresar-grafo-arista-seleccionada", data=None),
            dbc.Modal(
                [
                    dbc.ModalHeader(dbc.ModalTitle("¿Reemplazar los datos actuales?")),
                    dbc.ModalBody(
                        "Has modificado la matriz. Esta acción reemplazará todos "
                        "sus pesos, incluidos los de vértices que ahora estén ocultos. "
                        "¿Deseas continuar?"
                    ),
                    dbc.ModalFooter(
                        [
                            dbc.Button(
                                "Cancelar",
                                id="ingresar-grafo-cancelar",
                                color="secondary",
                                outline=True,
                            ),
                            dbc.Button(
                                "Sí, continuar",
                                id="ingresar-grafo-confirmar",
                                color="primary",
                            ),
                        ]
                    ),
                ],
                id="ingresar-grafo-confirmacion",
                is_open=False,
                centered=True,
                backdrop="static",
            ),
        ],
        className="pagina-ingresar-grafo",
    )
