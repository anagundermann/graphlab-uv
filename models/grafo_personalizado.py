"""Datos y reglas puras del editor de grafos de GraphLab UV.

Independiente de Dash: la interfaz solo consume los diccionarios que devuelve.
Los pesos usan indices de vertices (0:1), no nombres; permite renombrar
vertices sin perder los pesos. Esta etapa NO modifica el grafo global.
"""

from itertools import combinations
from math import cos, factorial, pi, sin
from models.contrato_grafo import (
    FORMATOS_VERTICES,
    MAX_ARISTAS,
    MAX_VERTICES,
    MIN_VERTICES,
    cantidad_valida,
    diagnosticar_grafo,
    numero_finito,
    peso_valido,
    validar_estado_editor,
)

from models.grafo_data import VERTICES, POSICIONES
from models.distribucion_agm import (
    ajustar_geometria_sin_cruces,
    posiciones_circulares,
    posiciones_desde_coordenadas,
    posiciones_para_agm,
)
from models.grafos_ejemplo import pesos_ejemplo_editor
from models.generador_grafos_metricos import generar_grafo_metrico

FORMATO_PREDETERMINADO = "letras"


def clave_peso(i, j):
    """Clave estable para una arista no dirigida."""
    if i == j:
        raise ValueError("Una arista necesita dos vertices distintos.")
    a, b = sorted((int(i), int(j)))
    return f"{a}:{b}"


def nombres_vertices(cantidad, formato=FORMATO_PREDETERMINADO):
    if not cantidad_valida(cantidad):
        raise ValueError("La cantidad de vertices debe estar entre 3 y 10.")
    if formato not in FORMATOS_VERTICES:
        raise ValueError("Formato de vertices desconocido.")
    n = int(cantidad)
    return (
        [chr(ord("a") + i) for i in range(n)]
        if formato == "letras"
        else [str(i + 1) for i in range(n)]
    )


def crear_estado_inicial():
    """Abre con siete vertices y un ejemplo metrico completo hasta diez."""
    return {
        "cantidad": len(VERTICES),
        "formato": FORMATO_PREDETERMINADO,
        "pesos": pesos_ejemplo_editor(),
        "revision": 0,
        "origen": "ejemplo",
        "editado": False,
        "coordenadas": None,
        "rotacion_grados": 0,
    }


def crear_estado_vacio(estado):
    """Limpiar TODOS los pesos, incluso de vertices temporalmente ocultos."""
    original = _estado_validado(estado)
    return {
        "cantidad": int(original.get("cantidad", len(VERTICES))),
        "formato": original.get("formato", FORMATO_PREDETERMINADO),
        "pesos": {},
        "revision": int(original.get("revision", 0)) + 1,
        "origen": "vacio",
        "editado": False,
        "coordenadas": None,
        "rotacion_grados": 0,
    }


def restaurar_ejemplo(estado):
    """Recuperar el mismo ejemplo metrico en todas las dimensiones 3-10."""
    original = _estado_validado(estado)
    return {
        "cantidad": int(original.get("cantidad", len(VERTICES))),
        "formato": original.get("formato", FORMATO_PREDETERMINADO),
        "pesos": pesos_ejemplo_editor(),
        "revision": int(original.get("revision", 0)) + 1,
        "origen": "ejemplo",
        "editado": False,
        "coordenadas": None,
        "rotacion_grados": 0,
    }


def crear_estado_aleatorio(estado, semilla=None):
    """Generar 10 puntos metricos y mostrar el tamano actual como submatriz.

    Al aumentar o reducir vertices no se cambian ni se pierden pesos.
    """
    original = _estado_validado(estado)
    generado = generar_grafo_metrico(MAX_VERTICES, semilla=semilla)
    return {
        "cantidad": int(original.get("cantidad", len(VERTICES))),
        "formato": original.get("formato", FORMATO_PREDETERMINADO),
        "pesos": generado["pesos"],
        "revision": int(original.get("revision", 0)) + 1,
        "origen": "aleatorio",
        "editado": False,
        "coordenadas": generado["coordenadas"],
        "rotacion_grados": 0,
    }


def requiere_confirmacion(estado):
    """Pedir confirmacion antes de reemplazar entradas que edito la persona."""
    if estado is None:
        return False
    validar_estado_editor(estado)
    if "editado" in estado:
        return bool(estado["editado"])
    # Compatibilidad con estados creados antes de introducir el campo editado.
    return bool(estado.get("pesos")) and not estado_de_ejemplo(estado)


def ejecutar_accion_matriz(estado, accion, semilla=None):
    """Despachar las tres acciones desde una sola fuente de verdad."""
    if accion == "limpiar":
        return crear_estado_vacio(estado)
    if accion == "restaurar":
        return restaurar_ejemplo(estado)
    if accion == "aleatorio":
        return crear_estado_aleatorio(estado, semilla=semilla)
    raise ValueError("Accion de matriz desconocida.")


def ajustar_estado(estado, cantidad, formato):
    """Cambiar vista sin borrar valores de vertices temporalmente ocultos."""
    if not cantidad_valida(cantidad):
        raise ValueError("Selecciona una cantidad entera de 3 a 10 vertices.")
    if formato not in FORMATOS_VERTICES:
        raise ValueError("Selecciona letras o numeros.")
    original = _estado_validado(estado)
    cambio = int(cantidad) != original.get("cantidad") or formato != original.get(
        "formato"
    )
    return {
        "cantidad": int(cantidad),
        "formato": formato,
        "pesos": dict(original.get("pesos") or {}),
        "origen": original.get("origen", "ejemplo"),
        "editado": bool(original.get("editado", requiere_confirmacion(original))),
        "coordenadas": original.get("coordenadas"),
        "rotacion_grados": int(original.get("rotacion_grados", 0)),
        # Los inputs antiguos no pueden reescribir el nuevo tamano al regenerar la matriz.
        "revision": int(original.get("revision", 0)) + (1 if cambio else 0),
    }


def _estado_validado(estado):
    if estado is None:
        return crear_estado_inicial()
    validar_estado_editor(estado)
    return estado


def guardar_pesos(estado, entradas):
    """Aplicar las celdas visibles, distinguiendo vacío de entrada inválida."""
    validar_estado_editor(estado)
    if not isinstance(entradas, (list, tuple)) or len(entradas) > MAX_ARISTAS:
        raise ValueError("La actualización contiene demasiadas celdas o no es válida.")
    pesos = dict(estado["pesos"])
    n = int(estado["cantidad"])
    for entrada in entradas:
        if not isinstance(entrada, (list, tuple)) or len(entrada) != 3:
            raise ValueError(
                "Cada entrada de la matriz debe tener dos índices y un valor."
            )
        i, j, valor = entrada
        if type(i) is not int or type(j) is not int:
            raise ValueError("Los índices de la matriz deben ser enteros.")
        if not (0 <= i < j < n):
            continue
        clave = clave_peso(i, j)
        if valor is None or valor == "":
            pesos.pop(clave, None)
        elif peso_valido(valor):
            pesos[clave] = int(valor) if valor == int(valor) else valor
        else:
            # Se conserva para mostrarlo solo si es un número serializable.
            # Una clave con None marca una entrada inválida sin un valor mostrable.
            pesos[clave] = valor if numero_finito(valor) else None
    if pesos == estado["pesos"]:
        return estado
    return {**estado, "pesos": pesos, "editado": True}


def estado_de_ejemplo(estado):
    """El ejemplo se reconoce independientemente del numero visible."""
    return (estado.get("pesos") or {}) == pesos_ejemplo_editor()


def peso_entre(estado, i, j):
    """Consultar una celda de un borrador validado."""
    if i == j:
        return 0
    bruto = (estado.get("pesos") or {}).get(clave_peso(i, j))
    return bruto if peso_valido(bruto) else None


def peso_invalido(estado, i, j):
    pesos = estado["pesos"]
    clave = clave_peso(i, j)
    return clave in pesos and not peso_valido(pesos[clave])


def ciclos_distintos(cantidad):
    """TSP simetrico: ciclos iguales modulo origen y sentido."""
    if not cantidad_valida(cantidad):
        raise ValueError("Cantidad de vertices fuera de rango.")
    return factorial(int(cantidad) - 1) // 2


def grafo_visible(estado):
    """Proyectar solo las aristas válidas entre los vértices visibles."""
    validar_estado_editor(estado)
    vertices = nombres_vertices(estado["cantidad"], estado["formato"])
    aristas = []
    for i, j in combinations(range(len(vertices)), 2):
        peso = peso_entre(estado, i, j)
        if peso is not None:
            aristas.append([vertices[i], vertices[j], peso])
    return {"vertices": vertices, "aristas": aristas}


def diagnostico_grafo(estado):
    """Diagnosticar el grafo visible y señalar las entradas inválidas del borrador."""
    info = diagnosticar_grafo(grafo_visible(estado))
    n = info["cantidad"]
    info["pesos_invalidos"] = sum(
        peso_invalido(estado, i, j) for i, j in combinations(range(n), 2)
    )
    info["ciclos"] = ciclos_distintos(n)
    return info


def girar_vista(estado):
    """Girar 45 grados la disposicion visual, sin tocar los pesos ni el AGM.

    Una rotacion rigida conserva cruces/no cruces. El usuario decide si desea
    aplicar esta nueva vista al laboratorio Kruskal.
    """
    validar_estado_editor(estado)
    actualizado = dict(estado)
    actualizado["rotacion_grados"] = (int(estado.get("rotacion_grados", 0)) + 45) % 360
    return actualizado


def _rotar_posiciones(estado, posiciones):
    grados = int(estado.get("rotacion_grados", 0)) % 360
    if not grados:
        return posiciones
    puntos = list(posiciones.values())
    centro_x = (min(p["x"] for p in puntos) + max(p["x"] for p in puntos)) / 2
    centro_y = (min(p["y"] for p in puntos) + max(p["y"] for p in puntos)) / 2
    angulo = grados * pi / 180
    c, s = cos(angulo), sin(angulo)
    return {
        vertice: {
            "x": round(centro_x + (p["x"] - centro_x) * c - (p["y"] - centro_y) * s, 2),
            "y": round(centro_y + (p["x"] - centro_x) * s + (p["y"] - centro_y) * c, 2),
        }
        for vertice, p in posiciones.items()
    }


def posiciones_para_vista(estado):
    """Elegir disposicion segun el origen real del grafo.

    * Ejemplo original de 7: se conserva EXACTAMENTE su dibujo historico.
    * Aleatorio: se respetan las coordenadas geometricas generadas. Solo se
      ajustan si el AGM actual presentara un cruce entre sus aristas.
    * Otros ejemplos/matrices completas: orden planar calculado desde el AGM.
    * Matrices incompletas: circulo convencional, sin fingir un AGM final.

    Los nodos permanecen inmoviles durante los pasos de Kruskal porque
    el grafo activo almacena una copia de estas posiciones.
    """
    validar_estado_editor(estado)
    n = int(estado["cantidad"])
    nombres = nombres_vertices(n, estado["formato"])

    # Unico caso historico intocable: el ejemplo original de GraphLab UV.
    # Remapear por indice si el usuario elige etiquetas numericas.
    if n == 7 and estado_de_ejemplo(estado):
        return _rotar_posiciones(
            estado,
            {nombre: dict(POSICIONES[VERTICES[i]]) for i, nombre in enumerate(nombres)},
        )

    aristas = []
    for i, u in enumerate(nombres):
        for j in range(i + 1, n):
            peso = peso_entre(estado, i, j)
            if peso is None:
                return _rotar_posiciones(estado, posiciones_circulares(nombres))
            aristas.append((u, nombres[j], peso))

    # El generador ya almacena posiciones. Usarlas, NO cambiar simplemente
    # las etiquetas en un circulo con radio fijo.
    if estado.get("origen") == "aleatorio" and estado.get("coordenadas"):
        try:
            geometricas = posiciones_desde_coordenadas(nombres, estado["coordenadas"])
        except (ValueError, KeyError, TypeError, OverflowError):
            geometricas = None
        if geometricas is not None:
            return _rotar_posiciones(
                estado, ajustar_geometria_sin_cruces(nombres, aristas, geometricas)
            )

    return _rotar_posiciones(estado, posiciones_para_agm(nombres, aristas))


def configuracion_vista_grafo(estado):
    """Reajustar la camara de Cytoscape al cambiar las posiciones.

    'positions' forma parte del layout preset. Al emitirlo nuevamente
    junto con 'elements' se recalcula el ajuste automatico de la vista.
    """
    return {
        "name": "preset",
        "fit": True,
        "padding": 24,
        "positions": posiciones_para_vista(estado),
    }


def elementos_para_vista(estado):
    """Elementos JSON puros para Cytoscape. Nunca inventar aristas sin peso."""
    posiciones = posiciones_para_vista(estado)
    nombres = nombres_vertices(estado["cantidad"], estado["formato"])
    elementos = [
        {"data": {"id": nombre, "label": nombre}, "position": posiciones[nombre]}
        for nombre in nombres
    ]
    for i, u in enumerate(nombres):
        for j in range(i + 1, len(nombres)):
            v = nombres[j]
            peso = peso_entre(estado, i, j)
            if peso is not None:
                elementos.append(
                    {
                        "data": {
                            "id": f"arista-{i}-{j}",
                            "source": u,
                            "target": v,
                            "peso": peso,
                        }
                    }
                )
    return elementos
