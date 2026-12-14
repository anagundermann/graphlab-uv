from dataclasses import replace
import json
from itertools import combinations, permutations
from math import isclose

import networkx as nx
import pytest

from models import christofides, comparacion, doble_arbol
from models.analizador_codigo import estado
from models.grafo_activo import construir_grafo_activo
from models.grafo_personalizado import (
    ajustar_estado,
    crear_estado_aleatorio,
    crear_estado_inicial,
)
from models.instancia_tsp import preparar_instancia
from models.progreso_tsp import guardar_progreso, leer_candidato, leer_progreso
from models.tsp_optimo import costo_circuito, obtener_optimo_exacto, resolver_tsp_exacto
from pages import christofides as pagina_christofides
from pages import comparacion as pagina_comparacion
from pages import doble_arbol as pagina_doble
from pages import kruskal as pagina_kruskal


def crear_grafo(n, peso):
    vertices = [str(i + 1) for i in range(n)]
    return {
        "vertices": vertices,
        "aristas": [
            [vertices[i], vertices[j], peso(i, j)] for i, j in combinations(range(n), 2)
        ],
        "posiciones": {
            v: {"x": 40 + i * 23, "y": 50 + (i * 83) % 137}
            for i, v in enumerate(vertices)
        },
    }


def triangulo():
    return crear_grafo(3, lambda i, j: i + j + 1)


def posiciones(elementos):
    return {e["data"]["id"]: e["position"] for e in elementos if "position" in e}


@pytest.mark.parametrize(
    "n, impares, opciones", [(3, 2, 1), (4, 4, 3), (6, 6, 15), (10, 10, 945)]
)
def test_estrellas_metricas_con_empates_y_distintos_impares(n, impares, opciones):
    grafo = crear_grafo(n, lambda i, j: 1 if i == 0 else 2)
    instancia = preparar_instancia(grafo)
    pareja = christofides.preparar_emparejamiento(instancia)
    assert len(pareja.impares) == impares
    assert len(pareja.opciones) == opciones
    assert len(pareja.indices_minimos) == opciones
    assert all(grado % 2 == 0 for grado in pareja.grados_multi.values())

    auxiliar = nx.Graph()
    auxiliar.add_weighted_edges_from(pareja.aristas_auxiliar)
    matching = nx.min_weight_matching(auxiliar)
    assert pareja.mejor["costo"] == sum(auxiliar[u][v]["weight"] for u, v in matching)

    red = nx.Graph()
    red.add_weighted_edges_from(grafo["aristas"])
    assert (
        instancia.peso_arbol
        == nx.minimum_spanning_tree(red).size(weight="weight")
        == n - 1
    )
    optimo, ruta = obtener_optimo_exacto(grafo)
    assert optimo == 2 * (n - 1) == costo_circuito(ruta, grafo)
    for origen in (grafo["vertices"][0], grafo["vertices"][-1]):
        datos = comparacion.datos_comparacion(origen, pareja)
        for nombre, factor in (("doble", 2), ("christofides", 1.5)):
            circuito = datos[nombre]
            assert circuito[0] == circuito[-1] == origen
            assert len(circuito) == n + 1
            assert set(circuito[:-1]) == set(grafo["vertices"])
            assert (
                optimo
                <= costo_circuito(circuito, grafo)
                == datos[f"costo_{nombre}"]
                <= factor * optimo
            )


@pytest.mark.parametrize("n", [5, 7, 10])
def test_instancias_generadas_preservan_geometria_en_todas_las_etapas(n):
    borrador = ajustar_estado(crear_estado_inicial(), n, "letras")
    grafo = construir_grafo_activo(crear_estado_aleatorio(borrador, semilla=12 + n))
    origen = grafo["vertices"][-1]
    contexto = comparacion.preparar_comparacion(grafo)
    optimo, ruta = obtener_optimo_exacto(grafo)
    assert optimo == costo_circuito(ruta, grafo)
    if n <= 7:
        inicio, *otros = grafo["vertices"]
        pesos = contexto.instancia.pesos
        assert optimo == min(
            sum(
                pesos[frozenset(par)] for par in zip((inicio, *orden), (*orden, inicio))
            )
            for orden in permutations(otros)
        )
    for modelo, pagina in (
        (doble_arbol, pagina_doble),
        (christofides, pagina_christofides),
    ):
        datos = modelo.obtener_datos(origen, grafo)
        for paso in range(len(datos["pasos"])):
            assert (
                posiciones(pagina.construir_elementos(paso, datos))
                == grafo["posiciones"]
            )
            panel = (
                pagina.crear_panel_estado
                if modelo is doble_arbol
                else pagina.panel_estado
            )
            assert panel(paso, datos)
    assert all(
        posiciones(vista) == grafo["posiciones"]
        for vista in pagina_comparacion.datos_para_vista(
            origen, True, contexto=contexto
        )
    )


def test_triangulo_y_comparacion_sin_optimo():
    grafo = triangulo()
    contexto = comparacion.preparar_comparacion(grafo)
    assert contexto.instancia.peso_arbol == 5
    assert contexto.optimo == 9
    assert obtener_optimo_exacto(grafo, presupuesto=0) == (None, None)
    assert resolver_tsp_exacto(grafo, presupuesto=0)[0] == "presupuesto"
    assert "Costo óptimo 9" in estado("tsp_optimo", grafo=grafo)["aplicacion"]
    assert "Christofides: 9" in estado("comparacion", grafo=grafo)["aplicacion"]
    sin_optimo = replace(contexto, optimo=None)
    assert "Desviación" not in str(
        pagina_comparacion.tabla_costos(contexto.resultados["1"], contexto=sin_optimo)
    )
    assert not pagina_comparacion.figura_costos("1", contexto=sin_optimo).layout.shapes
    figura = pagina_comparacion.figura_costos("1", contexto=contexto)
    assert figura.layout.yaxis.range[0] < 9 < figura.layout.yaxis.range[1]
    assert figura.layout.shapes[0].y0 == 9


def test_precision_y_dominio_distinto_del_tsp_exacto():
    grafo = crear_grafo(3, lambda i, j: [0.1, 0.7, 0.8][i + j - 1])
    assert isclose(comparacion.preparar_comparacion(grafo).optimo, 1.6)
    grafo["aristas"][-1][-1] = 1.1
    optimo, ruta = obtener_optimo_exacto(grafo)
    assert isclose(optimo, 1.9) and optimo == costo_circuito(ruta, grafo)
    with pytest.raises(ValueError, match="desigualdad triangular"):
        preparar_instancia(grafo)
    grafo["aristas"].pop()
    assert obtener_optimo_exacto(grafo) == (None, None)
    assert (
        "no tiene un ciclo hamiltoniano"
        in estado("tsp_optimo", grafo=grafo)["aplicacion"]
    )
    with pytest.raises(ValueError, match="completo"):
        preparar_instancia(grafo)
    grafo["aristas"].pop()
    with pytest.raises(ValueError, match="desconectado"):
        preparar_instancia(grafo)


def test_progreso_por_origen_y_vista_previa():
    grafo = crear_grafo(4, lambda i, j: 1 if i == 0 else 2)
    vertices = grafo["vertices"]
    memoria = guardar_progreso({}, "christofides", grafo, vertices, "1", 3, candidato=2)
    memoria = guardar_progreso(memoria, "christofides", grafo, vertices, "2", 5)
    assert leer_progreso(memoria, "christofides", grafo, vertices) == ("2", 5)
    assert leer_progreso(memoria, "christofides", grafo, vertices, origen="1") == (
        "1",
        3,
    )
    assert leer_candidato(memoria, grafo, "1", 3) == 2
    assert (
        "Alternativa 3 de 3"
        in estado("christofides", 3, "1", grafo=grafo, candidato=2)["aplicacion"]
    )
    grafo["posiciones"]["1"]["x"] += 1
    assert leer_progreso(memoria, "christofides", grafo, vertices) == ("1", 0)
    assert leer_candidato(memoria, grafo, "1", 3) is None


def test_navegacion_monta_la_instancia_y_ofrece_recuperacion_si_no_es_apta():
    from app import mostrar_pagina
    from plotly.utils import PlotlyJSONEncoder

    grafo = triangulo()
    for modulo, identificador in (
        ("doble_arbol", "doble-grafo"),
        ("christofides", "christofides-grafo"),
        ("comparacion", "comparacion-doble-grafo"),
    ):
        vista, *_ = mostrar_pagina(modulo, grafo, "kruskal", {}, None)
        contenido = json.dumps(vista, cls=PlotlyJSONEncoder, ensure_ascii=False)
        assert identificador in contenido
        assert "Esta sección usa el ejemplo original" not in contenido
        incompatibilidad, *_ = mostrar_pagina(
            modulo, {**grafo, "aristas": grafo["aristas"][:-1]}, "kruskal", {}, None
        )
        assert incompatibilidad.role == "status"
        assert "requiere un grafo completo" in incompatibilidad.children[0].children
        assert incompatibilidad.children[1].id == "kruskal-volver-original"


def propiedad(identificador, nombre, valor):
    return {"id": identificador, "property": nombre, "value": valor}


@pytest.mark.parametrize("grafo", [None, crear_grafo(9, lambda i, j: 1 + j - i)])
def test_continuaciones_siguen_a_la_conclusion_solo_al_terminar(grafo):
    from plotly.utils import PlotlyJSONEncoder

    vertices = preparar_instancia(grafo).vertices
    contexto = pagina_kruskal.contexto_kruskal(grafo)
    ultimo = contexto["ultimo_paso"]
    assert not pagina_kruskal.construir_conclusion(ultimo - 1, contexto)
    conclusion, accion = pagina_kruskal.construir_conclusion(ultimo, contexto)
    assert conclusion.className == "gl-kr-conclusion"
    assert accion.children[-1].children == "Continuar a Doble Árbol →"

    for modelo, pagina, panel, prefijo, destino in (
        (
            doble_arbol,
            pagina_doble,
            pagina_doble.crear_panel_estado,
            "gl-da",
            "Continuar a Christofides →",
        ),
        (
            christofides,
            pagina_christofides,
            pagina_christofides.panel_estado,
            "gl-ch",
            "Comparar algoritmos →",
        ),
    ):
        inicio = vertices[-1]
        datos = modelo.obtener_datos(inicio, grafo)
        ultimo = len(datos["pasos"]) - 1
        layout = json.dumps(
            pagina.crear_pagina(inicio_inicial=inicio, grafo=grafo),
            cls=PlotlyJSONEncoder,
            ensure_ascii=False,
        )
        assert f'"{len(vertices)} vértices"' in layout
        assert f'"{len(vertices) - 1} / {len(vertices) - 1}"' in layout
        assert f"{prefijo}-tarjeta {prefijo}-decision" in layout
        assert "Vértice inicial" in layout and "Tu decisión" not in layout
        for paso, aristas in ((ultimo, len(vertices) - 1), (ultimo - 1, len(vertices))):
            assert all(
                getattr(c, "className", None) != "graphlab-continuacion"
                for c in panel(paso, datos, animacion=aristas)
            )
        conclusion, accion = panel(ultimo, datos, animacion=len(vertices))[-2:]
        assert conclusion.className == f"{prefijo}-conclusion"
        assert accion.children[-1].children == destino
        assert accion.children[-1].id["inicio"] == inicio
        if modelo is christofides:
            assert "multigrafo euleriano" in conclusion.children[1].children
            assert "emparejamiento mínimo" in conclusion.children[1].children
            assert "3/2 del óptimo" in conclusion.children[2].children


def test_callback_http_continuacion_conserva_instancia_y_origen():
    from app import app

    grafo = crear_grafo(4, lambda i, j: 1 if i == 0 else 2)
    vertices = grafo["vertices"]
    cliente = app.server.test_client()
    clave = next(
        clave
        for clave, registro in app.callback_map.items()
        if any('"type":"graphlab-continuar"' in i["id"] for i in registro["inputs"])
    )

    def continuar(pagina, instancia, memoria, origen="", clics=1):
        boton = {"type": "graphlab-continuar", "index": pagina, "inicio": origen}
        respuesta = cliente.post(
            "/_dash-update-component",
            json={
                "output": clave,
                "outputs": [
                    {"id": ident, "property": "data"}
                    for ident in ("graphlab-pagina", "graphlab-ejecucion")
                ],
                "changedPropIds": [
                    json.dumps(boton, sort_keys=True, separators=(",", ":"))
                    + ".n_clicks"
                ],
                "inputs": [[propiedad(boton, "n_clicks", clics)]],
                "state": [
                    propiedad("graphlab-pagina", "data", pagina),
                    propiedad("graphlab-grafo-activo", "data", instancia),
                    propiedad("graphlab-ejecucion", "data", memoria),
                ],
            },
        )
        assert respuesta.status_code == 200, respuesta.get_data(as_text=True)
        datos = respuesta.get_json()["response"]
        assert "graphlab-grafo-activo" not in datos
        return datos

    assert continuar("kruskal", grafo, {}, clics=0) == {}
    assert continuar("kruskal", grafo, {}) == {
        "graphlab-pagina": {"data": "doble_arbol"}
    }
    memoria = guardar_progreso({}, "christofides", grafo, vertices, "4", 3, candidato=2)
    memoria = guardar_progreso(memoria, "christofides", grafo, vertices, "1", 5)
    datos = continuar("doble_arbol", grafo, memoria, "4")
    assert datos["graphlab-pagina"]["data"] == "christofides"
    memoria = datos["graphlab-ejecucion"]["data"]
    assert leer_progreso(memoria, "christofides", grafo, vertices) == ("4", 3)
    assert leer_candidato(memoria, grafo, "4", 3) == 2
    datos = continuar("christofides", grafo, memoria, "4")
    assert datos["graphlab-pagina"]["data"] == "comparacion"
    assert leer_progreso(
        datos["graphlab-ejecucion"]["data"], "comparacion", grafo, vertices
    ) == ("4", 0)

    for instancia, razon in (
        ({**grafo, "aristas": grafo["aristas"][:-1]}, "grafo completo"),
        (
            {**grafo, "aristas": grafo["aristas"][:-1] + [["3", "4", 9]]},
            "desigualdad triangular",
        ),
    ):
        contexto = pagina_kruskal.contexto_kruskal(instancia)
        _, accion = pagina_kruskal.construir_conclusion(
            contexto["ultimo_paso"], contexto
        )
        assert razon in accion.children[0].children
        assert accion.children[1].children == "Editar grafo"
        assert continuar("kruskal", instancia, {}) == {
            "graphlab-pagina": {"data": "crear_grafo"}
        }


def enviar(cliente, salida, disparador, entradas, estados, *, opciones=()):
    from app import app

    clave, registro = next(
        (clave, registro)
        for clave, registro in app.callback_map.items()
        if clave == salida
        or clave.startswith(f"..{salida}...")
        or (
            clave.startswith(f"..{salida}@")
            and any(
                entrada["id"] == disparador.rsplit(".", 1)[0]
                for entrada in registro["inputs"]
            )
        )
    )
    multiple = isinstance(registro["output"], list)
    salidas = []
    for componente in registro["output"] if multiple else [registro["output"]]:
        ident, nombre = componente.component_id, componente.component_property
        if isinstance(ident, dict) and ident.get("type") == "christofides-opcion":
            salidas.append([{"id": opcion, "property": nombre} for opcion in opciones])
        else:
            salidas.append({"id": ident, "property": nombre})
    cuerpo = {
        "output": clave,
        "outputs": salidas if multiple else salidas[0],
        "inputs": entradas,
        "state": estados,
        "changedPropIds": [disparador],
    }
    respuesta = cliente.post("/_dash-update-component", json=cuerpo)
    assert respuesta.status_code == 200, respuesta.get_data(as_text=True)
    return respuesta.get_json()["response"]


def visor(cliente, algoritmo, memoria, grafo):
    return enviar(
        cliente,
        "codigo-lineas.children",
        "codigo-algoritmo.value",
        [
            propiedad("codigo-algoritmo", "value", algoritmo),
            propiedad("graphlab-ejecucion", "data", memoria),
            propiedad("kruskal-paso", "data", None),
        ],
        [propiedad("graphlab-grafo-activo", "data", grafo)],
    )


def test_callbacks_http_doble_visor_comparacion_y_dos_clientes():
    from app import server

    grafo = triangulo()
    cliente, otro = server.test_client(), server.test_client()
    controles = [
        propiedad("doble-anterior", "n_clicks", 0),
        propiedad("doble-siguiente", "n_clicks", 1),
        propiedad("doble-reiniciar", "n_clicks", 0),
        propiedad("doble-reproducir", "n_clicks", 0),
        propiedad("doble-inicio", "value", "3"),
        propiedad("doble-intervalo", "n_intervals", 0),
    ]

    def doble(disparador, memoria, paso=0, origen_previo="3"):
        return enviar(
            cliente,
            "doble-paso.data",
            disparador,
            controles,
            [
                propiedad("doble-paso", "data", paso),
                propiedad("doble-animacion", "data", 0),
                propiedad("doble-origen-previo", "data", origen_previo),
                propiedad("graphlab-grafo-activo", "data", grafo),
                propiedad("graphlab-ejecucion", "data", memoria),
            ],
        )

    respuesta = doble("doble-siguiente.n_clicks", {})
    assert respuesta["doble-paso"]["data"] == 1
    assert posiciones(respuesta["doble-grafo"]["elements"]) == grafo["posiciones"]
    memoria = respuesta["graphlab-ejecucion"]["data"]
    codigo = visor(cliente, "doble_arbol", memoria, grafo)
    assert "Paso 1" in codigo["codigo-contador"]["children"]
    assert "Origen 3" in codigo["codigo-contador"]["children"]
    assert "4 travesías" in json.dumps(codigo["codigo-aplicacion"], ensure_ascii=False)
    codigo_otro = visor(otro, "doble_arbol", {}, None)
    assert "Paso 0" in codigo_otro["codigo-contador"]["children"]
    assert "64" in json.dumps(codigo_otro["codigo-aplicacion"], ensure_ascii=False)
    assert (
        "Origen g"
        in visor(otro, "comparacion", {}, None)["codigo-contador"]["children"]
    )

    avance = enviar(
        cliente,
        "graphlab-ejecucion.data",
        "codigo-siguiente.n_clicks",
        [
            propiedad(f"codigo-{c}", "n_clicks", int(c == "siguiente"))
            for c in ("anterior", "siguiente", "reiniciar")
        ],
        [
            propiedad("codigo-algoritmo", "value", "doble_arbol"),
            propiedad("graphlab-ejecucion", "data", memoria),
            propiedad("kruskal-paso", "data", None),
            propiedad("graphlab-grafo-activo", "data", grafo),
        ],
    )
    memoria = avance["graphlab-ejecucion"]["data"]
    assert (
        "Paso 2"
        in visor(cliente, "doble_arbol", memoria, grafo)["codigo-contador"]["children"]
    )
    controles[4]["value"] = "2"
    origen_2 = doble("doble-inicio.value", memoria, paso=2)
    assert origen_2["doble-paso"]["data"] == 0
    controles[4]["value"] = "3"
    assert (
        doble(
            "doble-inicio.value",
            origen_2["graphlab-ejecucion"]["data"],
            origen_previo="2",
        )["doble-paso"]["data"]
        == 2
    )

    comparado = enviar(
        cliente,
        "comparacion-doble-grafo.elements",
        "comparacion-inicio.value",
        [
            propiedad("comparacion-inicio", "value", "2"),
            propiedad("comparacion-diferencias", "value", True),
        ],
        [
            propiedad("graphlab-grafo-activo", "data", grafo),
            propiedad("graphlab-ejecucion", "data", memoria),
        ],
    )
    assert comparado["comparacion-doble-costo"]["children"] == "9"
    assert comparado["comparacion-christofides-costo"]["children"] == "9"
    assert (
        posiciones(comparado["comparacion-christofides-grafo"]["elements"])
        == grafo["posiciones"]
    )
    assert (
        comparado["comparacion-grafico-origenes"]["figure"]["layout"]["shapes"][0]["y0"]
        == 9
    )
    memoria = comparado["graphlab-ejecucion"]["data"]
    assert (
        "Origen 2"
        in visor(cliente, "comparacion", memoria, grafo)["codigo-contador"]["children"]
    )
    assert "Costo óptimo 9" in json.dumps(
        visor(cliente, "tsp_optimo", memoria, grafo), ensure_ascii=False
    )


@pytest.mark.parametrize("n", [3, 4, 10])
def test_callback_http_christofides_alternativas_dinamicas(n):
    from app import server

    grafo = crear_grafo(n, lambda i, j: 1 if i == 0 else 2)
    origen = grafo["vertices"][0]
    emparejamiento = christofides.preparar_emparejamiento(preparar_instancia(grafo))
    opciones = [
        {"type": "christofides-opcion", "indice": i}
        for i in range(len(emparejamiento.opciones))
    ]
    elegida = opciones[-1]
    disparador = (
        json.dumps(elegida, sort_keys=True, separators=(",", ":")) + ".n_clicks"
    )
    cliente = server.test_client()
    clic = enviar(
        cliente,
        "christofides-opcion-elegida.data",
        disparador,
        [
            [
                propiedad(opcion, "n_clicks", int(opcion == elegida))
                for opcion in opciones
            ]
        ],
        [],
    )["christofides-opcion-elegida"]["data"]
    clases = enviar(
        cliente,
        '{"indice":["ALL"],"type":"christofides-opcion"}.className',
        "christofides-candidato.data",
        [propiedad("christofides-candidato", "data", len(opciones) - 1)],
        [[propiedad(opcion, "id", opcion) for opcion in opciones]],
        opciones=opciones,
    )
    id_elegida = json.dumps(elegida, sort_keys=True, separators=(",", ":"))
    assert "gl-ch-opcion-activa" in clases[id_elegida]["className"]
    respuesta = enviar(
        cliente,
        "christofides-paso.data",
        "christofides-opcion-elegida.data",
        [
            propiedad("christofides-anterior", "n_clicks", 0),
            propiedad("christofides-siguiente", "n_clicks", 0),
            propiedad("christofides-reiniciar", "n_clicks", 0),
            propiedad("christofides-reproducir", "n_clicks", 0),
            propiedad("christofides-inicio", "value", origen),
            propiedad("christofides-intervalo", "n_intervals", 0),
            propiedad("christofides-opcion-elegida", "data", clic),
        ],
        [
            propiedad("christofides-paso", "data", 3),
            propiedad("christofides-animacion", "data", 0),
            propiedad("christofides-candidato", "data", 0),
            propiedad("christofides-origen-previo", "data", origen),
            propiedad("graphlab-grafo-activo", "data", grafo),
            propiedad("graphlab-ejecucion", "data", {}),
        ],
        opciones=opciones,
    )
    assert respuesta["christofides-paso"]["data"] == 3
    assert (
        respuesta.get("christofides-candidato", {"data": 0})["data"]
        == len(opciones) - 1
    )
    assert (
        posiciones(respuesta["christofides-grafo"]["elements"]) == grafo["posiciones"]
    )
    memoria = respuesta["graphlab-ejecucion"]["data"]
    traza = visor(cliente, "christofides", memoria, grafo)
    assert f"Alternativa {len(opciones)} de {len(opciones)}" in json.dumps(
        traza["codigo-aplicacion"], ensure_ascii=False
    )
