"""Estructura Dash y callbacks del grafo activo; requiere dependencias UI."""

from itertools import combinations
import json

import pytest

pytest.importorskip("dash")
pytest.importorskip("dash_bootstrap_components")
pytest.importorskip("dash_cytoscape")

from dash import no_update

import callbacks.grafo_activo_callbacks as modulo
from components.editor_grafo_layout import crear_layout_editor_grafo
from models.grafo_personalizado import (
    ajustar_estado,
    crear_estado_inicial,
    crear_estado_vacio,
    guardar_pesos,
)
from models.grafo_activo import avance_kruskal, construir_grafo_activo
from pages import kruskal


class AplicacionFalsa:
    def __init__(self):
        self.funciones = []

    def callback(self, *args, **kwargs):
        def decorador(funcion):
            self.funciones.append(funcion)
            return funcion

        return decorador


def recorrer(c):
    if isinstance(c, (list, tuple)):
        for h in c:
            yield from recorrer(h)
    elif hasattr(c, "to_plotly_json"):
        yield c
        yield from recorrer(getattr(c, "children", None))


def test_boton_habilitado_con_conexo_y_bloqueado_con_desconectado():
    inicial = crear_estado_inicial()
    componentes = list(recorrer(crear_layout_editor_grafo(inicial)))
    boton = next(
        c for c in componentes if getattr(c, "id", None) == "ingresar-grafo-aplicar"
    )
    assert boton.disabled is False
    componentes = list(recorrer(crear_layout_editor_grafo(crear_estado_vacio(inicial))))
    boton = next(
        c for c in componentes if getattr(c, "id", None) == "ingresar-grafo-aplicar"
    )
    assert boton.disabled is True


def test_callback_activa_desde_celdas_vigentes_y_restaura_sin_tocar_el_editor():
    app = AplicacionFalsa()
    modulo.registrar_callbacks_grafo_activo(app)
    validar, _, activar, restaurar = app.funciones
    inicial = crear_estado_inicial()
    assert validar(inicial) is False
    assert validar(crear_estado_vacio(inicial)) is True

    ids = [{"i": i, "j": j, "revision": 0} for i, j in combinations(range(7), 2)]
    valores = [inicial["pesos"][f"{dato['i']}:{dato['j']}"] for dato in ids]
    valores[0] = 2
    grafo, pagina, progreso, actualizado, memoria = activar(
        1, inicial, ids, valores, None
    )
    assert memoria == {}
    assert grafo["aristas"][0] == ["a", "b", 2]
    assert actualizado["pesos"]["0:1"] == 2
    assert inicial["pesos"]["0:1"] == 14
    assert pagina == "kruskal"
    assert progreso == avance_kruskal(None, grafo, None, 0)
    assert activar(2, actualizado, ids, valores, grafo) == (
        no_update,
        "kruskal",
        no_update,
        no_update,
        no_update,
    )
    assert activar(3, inicial, ids[:-1], valores[:-1], grafo) == (no_update,) * 5
    valores[0] = -2
    invalidado = activar(4, inicial, ids, valores, grafo)
    assert invalidado[:3] == (no_update,) * 3
    assert invalidado[3]["pesos"]["0:1"] == -2
    assert restaurar(1, grafo) == (None, {"instancia": None, "paso": 0}, {})


def test_pagina_kruskal_realiza_calculos_del_grafo_nuevo():
    grafo = construir_grafo_activo(crear_estado_inicial())
    contexto = kruskal.contexto_kruskal(grafo)
    assert contexto["peso_agm"] == 64
    componentes = list(recorrer(kruskal.crear_pagina(grafo=grafo)))
    grafo_visual = next(
        c for c in componentes if getattr(c, "id", None) == "kruskal-grafo"
    )
    assert len(grafo_visual.elements) == 28
    assert any(
        "Datos del grafo personalizado" in str(c.children)
        for c in componentes
        if getattr(c, "className", None) == "gl-kr-nota"
    )


def test_kruskal_informa_si_el_almacen_activo_es_invalido():
    grafo = construir_grafo_activo(crear_estado_inicial())
    grafo["aristas"][0][0] = "inexistente"
    aviso = kruskal.crear_pagina(grafo=grafo)
    assert aviso.role == "status"
    assert "grafo activo no es válido" in str(aviso.children)


def test_callback_dash_admite_la_matriz_de_45_celdas_y_limita_el_cuerpo():
    from app import app, server

    estado = ajustar_estado(crear_estado_inicial(), 10, "letras")
    ids = [
        {"type": "ingresar-grafo-peso", "i": i, "j": j, "revision": estado["revision"]}
        for i, j in combinations(range(10), 2)
    ]
    callback_id = next(
        key for key in app.callback_map if key.startswith("editor-grafo-estado.data@")
    )
    inputs = [
        {
            "id": dato,
            "property": "value",
            "value": estado["pesos"][f"{dato['i']}:{dato['j']}"],
        }
        for dato in ids
    ]
    inputs[0]["value"] = 1e308
    cambiado = json.dumps(ids[0], sort_keys=True, separators=(",", ":")) + ".value"
    solicitud = {
        "output": callback_id,
        "outputs": {"id": "editor-grafo-estado", "property": "data"},
        "inputs": [inputs],
        "state": [
            [{"id": dato, "property": "id", "value": dato} for dato in ids],
            {"id": "editor-grafo-estado", "property": "data", "value": estado},
        ],
        "changedPropIds": [cambiado],
    }
    cliente = server.test_client()
    respuesta = cliente.post("/_dash-update-component", json=solicitud)
    assert respuesta.status_code == 200
    editado = respuesta.get_json()["response"]["editor-grafo-estado"]["data"]
    assert editado["pesos"]["0:1"] == 1e308
    assert estado["pesos"]["0:1"] == 14
    assert server.config["MAX_CONTENT_LENGTH"] == 256 * 1024
    grande = cliente.post(
        "/_dash-update-component",
        json={**solicitud, "relleno": " " * server.config["MAX_CONTENT_LENGTH"]},
    )
    assert grande.status_code == 413


def test_continuidad_kruskal_y_visor_en_dos_clientes_dash():
    from app import app, server
    from models.grafo_data import POSICIONES

    cliente, otro_cliente = server.test_client(), server.test_client()

    def propiedad(identificador, nombre, valor):
        return {"id": identificador, "property": nombre, "value": valor}

    def solicitar(
        salida, accion, entradas, estados=(), *, cliente_http=cliente, patron=None
    ):
        clave, callback = next(
            (clave, registro)
            for clave, registro in app.callback_map.items()
            if any(
                str(item) == salida
                for item in (
                    registro["output"]
                    if isinstance(registro["output"], list)
                    else [registro["output"]]
                )
            )
            and any(
                entrada["id"] == (patron or accion.split(".")[0])
                for entrada in registro["inputs"]
            )
        )
        multiple = isinstance(callback["output"], list)
        outputs = callback["output"] if multiple else [callback["output"]]
        objetos = [
            {"id": item.component_id, "property": item.component_property}
            for item in outputs
        ]
        respuesta = cliente_http.post(
            "/_dash-update-component",
            json={
                "output": clave,
                "outputs": objetos if multiple else objetos[0],
                "inputs": entradas,
                "state": estados,
                "changedPropIds": [accion],
            },
        )
        assert respuesta.status_code == 200, respuesta.get_data(as_text=True)
        return respuesta.get_json()["response"]

    def elementos(componente, id_grafo):
        props = componente.get("props", {}) if isinstance(componente, dict) else {}
        if props.get("id") == id_grafo:
            return props["elements"]
        hijos = props.get(
            "children", componente if isinstance(componente, list) else []
        )
        if not isinstance(hijos, list):
            hijos = [hijos]
        for hijo in hijos:
            encontrados = elementos(hijo, id_grafo)
            if encontrados is not None:
                return encontrados
        return None

    def cargar_pagina(pagina, activo, progreso, borrador, *, cliente_http=cliente):
        return solicitar(
            "contenido_pagina.children",
            "graphlab-pagina.data",
            [
                propiedad("graphlab-pagina", "data", pagina),
                propiedad("graphlab-grafo-activo", "data", activo),
            ],
            [
                propiedad("graphlab-codigo-algoritmo", "data", "kruskal"),
                propiedad("graphlab-ejecucion", "data", {}),
                propiedad("editor-grafo-estado", "data", borrador),
                propiedad("kruskal-paso", "data", progreso),
            ],
            cliente_http=cliente_http,
        )["contenido_pagina"]["children"]

    borrador = ajustar_estado(crear_estado_inicial(), 3, "letras")
    ids = [
        {
            "type": "ingresar-grafo-peso",
            "i": i,
            "j": j,
            "revision": borrador["revision"],
        }
        for i, j in combinations(range(3), 2)
    ]
    aplicado = solicitar(
        "graphlab-grafo-activo.data",
        "ingresar-grafo-aplicar.n_clicks",
        [propiedad("ingresar-grafo-aplicar", "n_clicks", 1)],
        [
            propiedad("editor-grafo-estado", "data", borrador),
            [propiedad(id_celda, "id", id_celda) for id_celda in ids],
            [
                propiedad(id_celda, "value", peso)
                for id_celda, peso in zip(ids, [2, 3, 8])
            ],
            propiedad("graphlab-grafo-activo", "data", None),
        ],
    )
    activo = aplicado["graphlab-grafo-activo"]["data"]
    assert activo["aristas"] == [["a", "b", 2], ["a", "c", 3], ["b", "c", 8]]
    assert aplicado["graphlab-pagina"]["data"] == "kruskal"
    progreso = aplicado["kruskal-paso"]["data"]
    assert progreso["paso"] == 0

    def avance(origen, progreso):
        prefijo = "codigo" if origen == "codigo" else "kruskal"
        estados = []
        if origen == "codigo":
            estados.extend(
                [
                    propiedad("codigo-algoritmo", "value", "kruskal"),
                    propiedad("graphlab-ejecucion", "data", {}),
                ]
            )
        estados.extend(
            [
                propiedad("kruskal-paso", "data", progreso),
                propiedad("graphlab-grafo-activo", "data", activo),
            ]
        )
        return solicitar(
            "kruskal-paso.data",
            f"{prefijo}-siguiente.n_clicks",
            [
                propiedad(f"{prefijo}-{accion}", "n_clicks", n)
                for accion, n in (("anterior", 0), ("siguiente", 1), ("reiniciar", 0))
            ],
            estados,
        )["kruskal-paso"]["data"]

    progreso = avance("laboratorio", progreso)
    abrir = {"type": "graphlab-abrir-codigo", "index": "kruskal"}
    navegacion = solicitar(
        "graphlab-biblioteca-origen.data",
        json.dumps(abrir, sort_keys=True, separators=(",", ":")) + ".n_clicks",
        [[], [propiedad(abrir, "n_clicks", 1)], [], []],
        [
            propiedad("graphlab-pagina", "data", "kruskal"),
            propiedad("graphlab-biblioteca-origen", "data", "explorador"),
        ],
        patron='{"index":["ALL"],"type":"graphlab-abrir-codigo"}',
    )
    assert navegacion["graphlab-pagina"]["data"] == "codigo"
    assert navegacion["graphlab-codigo-algoritmo"]["data"] == "kruskal"
    visor = solicitar(
        "codigo-lineas.children",
        "kruskal-paso.data",
        [
            propiedad("codigo-algoritmo", "value", "kruskal"),
            propiedad("graphlab-ejecucion", "data", {}),
            propiedad("kruskal-paso", "data", progreso),
        ],
        [propiedad("graphlab-grafo-activo", "data", activo)],
    )
    assert "Paso 1 de 2" in visor["codigo-contador"]["children"]
    assert "a–b, peso 2" in json.dumps(visor["codigo-aplicacion"], ensure_ascii=False)
    assert "def calcular_pasos(" in visor["codigo-copiar"]["content"]
    progreso = avance("codigo", progreso)
    volver = solicitar(
        "graphlab-pagina.data",
        "codigo-ir-laboratorio.n_clicks",
        [propiedad("codigo-ir-laboratorio", "n_clicks", 1)],
        [propiedad("codigo-algoritmo", "value", "kruskal")],
    )
    assert volver["graphlab-pagina"]["data"] == "kruskal"
    borrador_editado = guardar_pesos(
        aplicado["editor-grafo-estado"]["data"], [(0, 1, 6)]
    )
    pagina = cargar_pagina("kruskal", activo, progreso, borrador_editado)
    assert "AGM = 5" in json.dumps(pagina, ensure_ascii=False)
    assert {
        e["data"]["id"]: e["position"]
        for e in elementos(pagina, "kruskal-grafo")
        if "position" in e
    } == activo["posiciones"]
    assert "desigualdad triangular" in json.dumps(
        cargar_pagina("comparacion", activo, progreso, borrador_editado),
        ensure_ascii=False,
    )

    layout_otro = otro_cliente.get("/_dash-layout").get_json()["props"]["children"]
    almacenes = {
        c["props"]["id"]: c["props"]["data"]
        for c in layout_otro
        if c["type"] == "Store"
    }
    assert almacenes["graphlab-grafo-activo"] is None
    assert almacenes["kruskal-paso"] == {"instancia": None, "paso": 0}
    pagina_otro = cargar_pagina(
        "kruskal",
        None,
        almacenes["kruskal-paso"],
        almacenes["editor-grafo-estado"],
        cliente_http=otro_cliente,
    )
    assert {
        e["data"]["id"]: e["position"]
        for e in elementos(pagina_otro, "kruskal-grafo")
        if "position" in e
    } == POSICIONES

    original = solicitar(
        "graphlab-grafo-activo.data",
        "kruskal-volver-original.n_clicks",
        [propiedad("kruskal-volver-original", "n_clicks", 1)],
        [propiedad("graphlab-grafo-activo", "data", activo)],
    )
    assert original["graphlab-grafo-activo"]["data"] is None
    assert original["kruskal-paso"]["data"] == {"instancia": None, "paso": 0}
    assert "editor-grafo-estado" not in original


def test_cambiar_geometria_no_reutiliza_un_paso_de_otra_instancia():
    from models.grafo_activo import leer_paso_kruskal
    from models.grafo_personalizado import girar_vista

    borrador = crear_estado_inicial()
    grafo = construir_grafo_activo(borrador)
    progreso = avance_kruskal(None, grafo, 1, 10)
    assert leer_paso_kruskal(progreso, grafo) == 1
    rotado = construir_grafo_activo(girar_vista(borrador))
    assert rotado["aristas"] == grafo["aristas"]
    assert rotado["posiciones"] != grafo["posiciones"]
    assert leer_paso_kruskal(progreso, rotado) == 0
