"""Callbacks del editor: datos, seleccion y controles de la vista.

No recalcula pasos de los laboratorios; el grafo activo es otra instantanea.
"""

from dash import ALL, Input, Output, State, ctx, no_update

from components.editor_grafo_layout import (
    construir_matriz,
    estilos_grafo_editor,
    etiqueta_metrica,
    texto_ciclos_candidatos,
)
from models.contrato_grafo import (
    FORMATOS_VERTICES,
    MAX_ARISTAS,
    numero_finito,
    validar_estado_editor,
)
from models.diagnostico_editor import (
    par_desde_id_arista,
    pares_primera_violacion,
    texto_diagnostico,
)
from models.grafo_personalizado import (
    ajustar_estado,
    cantidad_valida,
    clave_peso,
    crear_estado_inicial,
    configuracion_vista_grafo,
    diagnostico_grafo,
    ejecutar_accion_matriz,
    requiere_confirmacion,
    elementos_para_vista,
    estado_de_ejemplo,
    girar_vista,
    guardar_pesos,
    nombres_vertices,
    peso_entre,
    peso_invalido,
)

CELDAS = {
    "type": "ingresar-grafo-peso",
    "i": ALL,
    "j": ALL,
    "revision": ALL,
}

CELDAS_REFLEJO = {
    "type": "ingresar-grafo-reflejo",
    "i": ALL,
    "j": ALL,
    "revision": ALL,
}


CELDAS_SELECCION = {
    "type": "ingresar-grafo-seleccion-celda",
    "i": ALL,
    "j": ALL,
    "revision": ALL,
}


def _etiqueta_vista(estado):
    if estado_de_ejemplo(estado):
        return "Ejemplo precargado"
    if not estado.get("pesos"):
        return "Matriz vacía"
    if estado.get("origen") == "aleatorio":
        return "Grafo aleatorio editado" if estado.get("editado") else "Grafo aleatorio"
    return "Grafo en edición"


def _par_seleccionado(seleccion, estado):
    if not isinstance(seleccion, dict) or len(seleccion) != 3:
        return None
    if not _celdas_validas([seleccion], estado, orden="superior"):
        return None
    return seleccion["i"], seleccion["j"]


def _estado_valido(estado):
    try:
        validar_estado_editor(estado)
    except ValueError:
        return False
    return True


def _celdas_validas(ids, estado, *, orden=None):
    """Comprobar límites, revisión y pares de los IDs dinámicos de Dash."""
    if not isinstance(ids, list) or len(ids) > (
        MAX_ARISTAS if orden else 2 * MAX_ARISTAS
    ):
        return False
    n = int(estado["cantidad"])
    revision = estado.get("revision", 0)
    pares = set()
    for dato in ids:
        if not isinstance(dato, dict) or not 3 <= len(dato) <= 4:
            return False
        i, j = dato.get("i"), dato.get("j")
        if (
            type(dato.get("revision")) is not int
            or dato["revision"] != revision
            or type(i) is not int
            or type(j) is not int
            or not (0 <= i < n and 0 <= j < n)
            or i == j
            or (orden == "superior" and i >= j)
            or (orden == "inferior" and j >= i)
            or (i, j) in pares
        ):
            return False
        pares.add((i, j))
    return True


def recoger_distancias(estado, ids, valores, *, cambiadas=(), matriz_completa=False):
    """Leer las celdas de la revisión actual, también al pulsar Aplicar."""
    validar_estado_editor(estado)
    if (
        not _celdas_validas(ids, estado, orden="superior")
        or not isinstance(valores, list)
        or len(valores) != len(ids)
    ):
        raise ValueError("La matriz visible no corresponde al editor.")
    n = int(estado["cantidad"])
    if matriz_completa and len(ids) != n * (n - 1) // 2:
        raise ValueError("La matriz visible aún no está disponible.")
    entradas = []
    for item, valor in zip(ids, valores):
        i, j = item["i"], item["j"]
        # Un marcador no se borra al editar otra celda.
        if (
            valor is None
            and estado["pesos"].get(clave_peso(i, j), 0) is None
            and item not in cambiadas
        ):
            continue
        entradas.append((i, j, valor))
    return guardar_pesos(estado, entradas)


def _clases_celdas(ids, estado, seleccion):
    par = _par_seleccionado(seleccion, estado)
    clases = []
    advertencias = pares_primera_violacion(estado)
    for dato in ids or []:
        i, j = int(dato["i"]), int(dato["j"])
        if i < j:
            clase = "gl-ig-celda-editable"
        else:
            clase = (
                "gl-ig-celda-reflejada"
                if peso_entre(estado, i, j) is not None
                else "gl-ig-celda-pendiente"
            )
        pareja = (min(i, j), max(i, j))
        if par == pareja:
            clase += " gl-ig-celda-destacada"
        if pareja in advertencias:
            clase += " gl-ig-celda-advertencia"
        clases.append(clase)
    return clases


def _texto_arista(estado, seleccion, sobre_arista=None):
    par = _par_seleccionado(seleccion, estado)
    if par is None and isinstance(sobre_arista, dict):
        par = par_desde_id_arista(sobre_arista.get("id"), int(estado["cantidad"]))
    if par is None:
        return "Selecciona una celda o arista para consultar su distancia."
    i, j = par
    nombres = nombres_vertices(estado["cantidad"], estado["formato"])
    peso = peso_entre(estado, i, j)
    texto_peso = str(peso) if peso is not None else "sin peso válido"
    return f"Arista {nombres[i]}–{nombres[j]} · peso: {texto_peso}"


def registrar_callbacks_editor_grafo(app):
    # Una sola fuente de verdad para acciones que reemplazan la matriz.
    @app.callback(
        Output("editor-grafo-estado", "data"),
        Output("ingresar-grafo-confirmacion", "is_open"),
        Output("ingresar-grafo-accion-pendiente", "data"),
        Input("ingresar-grafo-numero-vertices", "value"),
        Input("ingresar-grafo-formato", "value"),
        Input("ingresar-grafo-limpiar", "n_clicks"),
        Input("ingresar-grafo-restaurar", "n_clicks"),
        Input("ingresar-grafo-aleatorio", "n_clicks"),
        Input("ingresar-grafo-confirmar", "n_clicks"),
        Input("ingresar-grafo-cancelar", "n_clicks"),
        Input("ingresar-grafo-reorganizar", "n_clicks"),
        State("editor-grafo-estado", "data"),
        State("ingresar-grafo-accion-pendiente", "data"),
        prevent_initial_call=True,
    )
    def gestionar_editor(
        cantidad,
        formato,
        clicks_limpiar,
        clicks_restaurar,
        clicks_aleatorio,
        clicks_confirmar,
        clicks_cancelar,
        clicks_reorganizar,
        estado,
        accion_pendiente,
    ):
        estado = crear_estado_inicial() if estado is None else estado
        if not _estado_valido(estado):
            return no_update, no_update, no_update
        disparador = ctx.triggered_id

        if disparador == "ingresar-grafo-cancelar":
            return no_update, False, None

        if disparador == "ingresar-grafo-confirmar":
            if accion_pendiente not in ("limpiar", "restaurar", "aleatorio"):
                return no_update, False, None
            return ejecutar_accion_matriz(estado, accion_pendiente), False, None

        if disparador == "ingresar-grafo-reorganizar":
            if not clicks_reorganizar:
                return no_update, no_update, no_update
            return girar_vista(estado), no_update, no_update

        acciones = {
            "ingresar-grafo-limpiar": ("limpiar", clicks_limpiar),
            "ingresar-grafo-restaurar": ("restaurar", clicks_restaurar),
            "ingresar-grafo-aleatorio": ("aleatorio", clicks_aleatorio),
        }
        if disparador in acciones:
            accion, clicks = acciones[disparador]
            if not clicks:
                return no_update, no_update, no_update
            if requiere_confirmacion(estado):
                return no_update, True, accion
            return ejecutar_accion_matriz(estado, accion), False, None

        if disparador in ("ingresar-grafo-numero-vertices", "ingresar-grafo-formato"):
            if not cantidad_valida(cantidad) or formato not in FORMATOS_VERTICES:
                return no_update, no_update, no_update
            actualizado = ajustar_estado(estado, cantidad, formato)
            return (
                (actualizado, no_update, no_update)
                if actualizado != estado
                else (no_update, no_update, no_update)
            )
        return no_update, no_update, no_update

    # Revision en los ids impide que una fila vieja sobrescriba la nueva matriz.
    @app.callback(
        Output("editor-grafo-estado", "data", allow_duplicate=True),
        Input(CELDAS, "value"),
        State(CELDAS, "id"),
        State("editor-grafo-estado", "data"),
        prevent_initial_call=True,
    )
    def guardar_distancias(valores, ids, estado):
        try:
            actualizado = recoger_distancias(
                estado, ids, valores, cambiadas=ctx.triggered_prop_ids.values()
            )
        except ValueError:
            return no_update
        return actualizado if actualizado != estado else no_update

    @app.callback(
        Output("ingresar-grafo-matriz", "children"),
        Output("ingresar-grafo-vista-ejemplo", "elements"),
        Output("ingresar-grafo-vista-ejemplo", "layout"),
        Output("ingresar-grafo-info-vertices", "children"),
        Output("ingresar-grafo-info-aristas", "children"),
        Output("ingresar-grafo-info-conexo", "children"),
        Output("ingresar-grafo-info-metrico", "children"),
        Output("ingresar-grafo-estado-metrico", "className"),
        Output("ingresar-grafo-ciclos", "children"),
        Output("ingresar-grafo-grafo-aclaracion", "children"),
        Output("ingresar-grafo-diagnostico", "children"),
        Output("ingresar-grafo-diagnostico", "className"),
        Output("ingresar-grafo-revision-renderizada", "data"),
        Input("editor-grafo-estado", "data"),
        State("ingresar-grafo-revision-renderizada", "data"),
        prevent_initial_call=True,
    )
    def actualizar_vista(estado, revision_renderizada):
        try:
            info = diagnostico_grafo(estado)
        except ValueError:
            return (
                no_update,
                [],
                no_update,
                "—",
                "—",
                "—",
                "○  Métrico: Sin evaluar",
                "gl-ig-estado-metrico gl-ig-estado-pendiente",
                "—",
                "Estado inválido",
                "El estado del editor no es válido. Recarga la aplicación.",
                "gl-ig-diagnostico",
                no_update,
            )
        revision = int(estado.get("revision", 0))
        # Un cambio de peso conserva la revision: no destruir los inputs
        # porque perderian el foco. Si cambian el numero de vertices,
        # el formato o se restaura/limpia, si se reconstruye la matriz.
        reconstruir = revision != revision_renderizada
        texto_metrico, clase_metrico = etiqueta_metrica(info)
        diagnostico = texto_diagnostico(estado, info=info)
        return (
            construir_matriz(estado) if reconstruir else no_update,
            elementos_para_vista(estado),
            configuracion_vista_grafo(estado),
            str(info["cantidad"]),
            f"{info['aristas']} / {info['aristas_posibles']}",
            "Sí" if info["conexo"] else "No",
            texto_metrico,
            clase_metrico,
            texto_ciclos_candidatos(info),
            f"{_etiqueta_vista(estado)} · {info['cantidad']} vértices",
            diagnostico,
            "gl-ig-diagnostico" if diagnostico else "gl-ig-diagnostico gl-ig-oculto",
            revision if reconstruir else no_update,
        )

    # Seleccion independiente de la matriz: no se recrean los inputs al marcar.
    @app.callback(
        Output("ingresar-grafo-arista-seleccionada", "data"),
        Input(CELDAS_SELECCION, "n_clicks"),
        Input("ingresar-grafo-vista-ejemplo", "tapEdgeData"),
        Input("editor-grafo-estado", "data"),
        State(CELDAS_SELECCION, "id"),
        State("ingresar-grafo-arista-seleccionada", "data"),
        prevent_initial_call=True,
    )
    def elegir_arista(clicks_celdas, arista_tocada, estado, ids, anterior):
        if not _estado_valido(estado):
            return no_update
        disparador = ctx.triggered_id
        if disparador == "editor-grafo-estado":
            return (
                None
                if anterior and _par_seleccionado(anterior, estado) is None
                else no_update
            )
        if (
            isinstance(disparador, dict)
            and disparador.get("type") == "ingresar-grafo-seleccion-celda"
        ):
            if (
                not _celdas_validas(ids, estado)
                or not isinstance(clicks_celdas, list)
                or len(ids) != len(clicks_celdas)
            ):
                return no_update
            indice = next(
                (k for k, dato in enumerate(ids or []) if dato == disparador), None
            )
            if indice is None or not clicks_celdas or not clicks_celdas[indice]:
                return no_update
            i, j = sorted((int(disparador["i"]), int(disparador["j"])))
            return {"i": i, "j": j, "revision": int(estado.get("revision", 0))}
        if disparador == "ingresar-grafo-vista-ejemplo":
            if not isinstance(arista_tocada, dict):
                return no_update
            par = par_desde_id_arista(arista_tocada.get("id"), int(estado["cantidad"]))
            return (
                {"i": par[0], "j": par[1], "revision": int(estado.get("revision", 0))}
                if par is not None
                else no_update
            )
        return no_update

    @app.callback(
        Output("ingresar-grafo-vista-ejemplo", "stylesheet"),
        Output(CELDAS_SELECCION, "className"),
        Output("ingresar-grafo-detalle-arista", "children"),
        Input("ingresar-grafo-arista-seleccionada", "data"),
        Input("ingresar-grafo-mostrar-pesos", "value"),
        Input("ingresar-grafo-vista-ejemplo", "mouseoverEdgeData"),
        Input("editor-grafo-estado", "data"),
        State(CELDAS_SELECCION, "id"),
        prevent_initial_call=True,
    )
    def mostrar_arista(seleccion, valores_pesos, arista_sobre, estado, ids):
        if not _estado_valido(estado) or not _celdas_validas(ids, estado):
            return no_update, no_update, no_update
        par = _par_seleccionado(seleccion, estado)
        seleccion_valida = seleccion if par is not None else None
        return (
            estilos_grafo_editor(seleccion_valida, valores_pesos == ["pesos"], estado),
            _clases_celdas(ids, estado, seleccion_valida),
            _texto_arista(estado, seleccion_valida, arista_sobre),
        )

    @app.callback(
        Output("ingresar-grafo-vista-ejemplo", "zoom"),
        Input("ingresar-grafo-zoom-mas", "n_clicks"),
        Input("ingresar-grafo-zoom-menos", "n_clicks"),
        State("ingresar-grafo-vista-ejemplo", "zoom"),
        prevent_initial_call=True,
    )
    def acercar_alejar(clicks_mas, clicks_menos, zoom_actual):
        disparador = ctx.triggered_id
        zoom = 1 if zoom_actual is None else zoom_actual
        if not numero_finito(zoom) or zoom <= 0:
            return no_update
        zoom = min(3, max(0.25, zoom))
        if disparador == "ingresar-grafo-zoom-mas" and clicks_mas:
            return min(3, round(zoom * 1.25, 4))
        if disparador == "ingresar-grafo-zoom-menos" and clicks_menos:
            return max(0.25, round(zoom / 1.25, 4))
        return no_update

    @app.callback(
        Output("ingresar-grafo-vista-ejemplo", "layout", allow_duplicate=True),
        Input("ingresar-grafo-ajustar-vista", "n_clicks"),
        State("editor-grafo-estado", "data"),
        prevent_initial_call=True,
    )
    def ajustar_vista(clicks, estado):
        return (
            configuracion_vista_grafo(estado)
            if clicks and _estado_valido(estado)
            else no_update
        )

    # Reflejar pesos y corregir entradas invalidas SIN reconstruir la matriz.
    # El input permanece montado y conserva el foco mientras la persona escribe.
    @app.callback(
        Output(CELDAS_REFLEJO, "children"),
        Output(CELDAS, "className"),
        Input("editor-grafo-estado", "data"),
        State(CELDAS_REFLEJO, "id"),
        State(CELDAS, "id"),
        prevent_initial_call=True,
    )
    def actualizar_reflejos(estado, ids_reflejo, ids_entrada):
        if (
            not _estado_valido(estado)
            or not _celdas_validas(ids_reflejo, estado, orden="inferior")
            or not _celdas_validas(ids_entrada, estado, orden="superior")
        ):
            return no_update, no_update
        reflejos = []
        for dato in ids_reflejo or []:
            peso = peso_entre(estado, dato["i"], dato["j"])
            reflejos.append(str(peso) if peso is not None else "—")
        clases_entrada = []
        for dato in ids_entrada or []:
            invalida = peso_invalido(estado, dato["i"], dato["j"])
            clases_entrada.append(
                "gl-ig-celda-entrada gl-ig-celda-entrada-invalida"
                if invalida
                else "gl-ig-celda-entrada"
            )
        return reflejos, clases_entrada
