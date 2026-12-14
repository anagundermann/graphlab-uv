"""Diagnosticos breves y estado de aplicacion del editor (sin Dash).

Una violacion triangular no identifica un unico valor 'culpable': los tres
pesos de la terna pueden revisarse. Las comprobaciones usan solo los
vertices visibles y sus pesos validos.
"""

from models.contrato_grafo import MAX_PESO, MIN_PESO, validar_grafo
from models.grafo_activo import impedimento_kruskal
from models.grafo_personalizado import (
    diagnostico_grafo,
    grafo_visible,
    nombres_vertices,
    posiciones_para_vista,
)


def primera_violacion_triangular(estado):
    """Retorna un contraejemplo determinista o None si no hay matriz completa."""
    return diagnostico_grafo(estado)["violacion_triangular"]


def pares_primera_violacion(estado):
    """Aristas de la primera terna incompatible; vacio si ya es metrico.

    Ninguna de estas aristas es necesariamente la unica culpable. Resaltar
    las tres distancias explica la desigualdad sin marcar por error toda
    la matriz ni confundir un clic de seleccion con una advertencia.
    """
    violacion = primera_violacion_triangular(estado)
    if violacion is None:
        return set()
    nombres = nombres_vertices(estado["cantidad"], estado["formato"])
    indices = {nombre: indice for indice, nombre in enumerate(nombres)}
    a = indices[violacion["origen"]]
    b = indices[violacion["destino"]]
    c = indices[violacion["via"]]
    return {tuple(sorted(par)) for par in ((a, b), (a, c), (b, c))}


def texto_diagnostico(estado, *, info=None):
    """Explicar el error de entrada o la primera desigualdad que falla."""
    info = diagnostico_grafo(estado) if info is None else info
    if info["pesos_invalidos"]:
        return (
            "Corrige los pesos marcados. Deben ser números finitos "
            f"entre {MIN_PESO:g} y {MAX_PESO:g}."
        )
    v = info["violacion_triangular"]
    if v is None:
        return ""
    return (
        f"Falla la desigualdad triangular: "
        f"d({v['origen']},{v['destino']}) = {v['directa']} > "
        f"d({v['origen']},{v['via']}) + d({v['via']},{v['destino']}) "
        f"= {v['tramo_a']} + {v['tramo_b']} "
        f"= {v['tramo_a'] + v['tramo_b']}. "
        "Revisa las tres distancias señaladas en la matriz."
    )


def estado_de_aplicacion(estado_editor, grafo_activo):
    """Comparar la instantanea aplicada con el editor, sin mutar ninguno.

    Incluye posiciones: reorganizar la vista tambien requiere volver a aplicar
    si se quieren conservar esas mismas posiciones dentro de Kruskal.
    """
    info = diagnostico_grafo(estado_editor)
    impedimento = impedimento_kruskal(info)
    if impedimento:
        return impedimento, "gl-ig-aplicacion-alerta"
    if grafo_activo is None:
        return "Grafo listo · aún no aplicado a Kruskal", "gl-ig-aplicacion-pendiente"
    validar_grafo(grafo_activo, requiere_posiciones=True)

    visible = grafo_visible(estado_editor)
    if grafo_activo["vertices"] != visible["vertices"]:
        return "Cambios sin aplicar a Kruskal", "gl-ig-aplicacion-pendiente"
    pesos_aplicados = {frozenset((u, v)): p for u, v, p in grafo_activo["aristas"]}
    pesos_visibles = {frozenset((u, v)): p for u, v, p in visible["aristas"]}
    if pesos_aplicados != pesos_visibles:
        return "Cambios sin aplicar a Kruskal", "gl-ig-aplicacion-pendiente"
    if grafo_activo.get("posiciones") != posiciones_para_vista(estado_editor):
        return "Vista reorganizada · volver a aplicar", "gl-ig-aplicacion-pendiente"
    return "Grafo aplicado a Kruskal", "gl-ig-aplicacion-lista"


def par_desde_id_arista(id_arista, cantidad):
    """Convertir el id de Cytoscape en indices canonicos de matriz."""
    if not isinstance(id_arista, str) or len(id_arista) != len("arista-0-0"):
        return None
    piezas = id_arista.split("-")
    if len(piezas) != 3 or piezas[0] != "arista":
        return None
    try:
        i, j = int(piezas[1]), int(piezas[2])
    except ValueError:
        return None
    return (i, j) if 0 <= i < j < cantidad else None
