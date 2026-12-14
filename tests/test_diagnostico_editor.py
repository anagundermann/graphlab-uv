"""Diagnosticos breves y estado de aplicacion del editor (sin Dash).

Una violacion triangular no identifica un unico valor 'culpable': los tres
pesos de la terna pueden revisarse. Las comprobaciones usan solo los
vertices visibles y sus pesos validos.
"""

from models.grafo_personalizado import (
    diagnostico_grafo,
    nombres_vertices,
    peso_entre,
    posiciones_para_vista,
)


def primera_violacion_triangular(estado):
    """Retorna un contraejemplo determinista o None si no hay matriz completa."""
    info = diagnostico_grafo(estado)
    if info["metrico"] is not False:
        return None
    n = info["cantidad"]
    nombres = nombres_vertices(n, estado["formato"])
    for i in range(n):
        for j in range(i + 1, n):
            for k in range(n):
                if k in (i, j):
                    continue
                directa = peso_entre(estado, i, j)
                tramo_a = peso_entre(estado, i, k)
                tramo_b = peso_entre(estado, k, j)
                if directa > tramo_a + tramo_b + 1e-9:
                    return {
                        "origen": nombres[i],
                        "destino": nombres[j],
                        "via": nombres[k],
                        "directa": directa,
                        "tramo_a": tramo_a,
                        "tramo_b": tramo_b,
                    }
    return None


def texto_diagnostico(estado):
    """Mensaje corto para mostrar solo si existe incumplimiento."""
    violacion = primera_violacion_triangular(estado)
    if violacion is None:
        return ""
    v = violacion
    return (
        f"Ejemplo: d({v['origen']},{v['destino']}) = {v['directa']} > "
        f"d({v['origen']},{v['via']}) + d({v['via']},{v['destino']}) "
        f"= {v['tramo_a']} + {v['tramo_b']} = {v['tramo_a'] + v['tramo_b']:g}. "
        "Revisa las tres distancias involucradas."
    )


def estado_de_aplicacion(estado_editor, grafo_activo):
    """Comparar la instantanea aplicada con el editor, sin mutar ninguno.

    Incluye posiciones: reorganizar la vista tambien requiere volver a aplicar
    si se quieren conservar esas mismas posiciones dentro de Kruskal.
    """
    if not isinstance(estado_editor, dict):
        return "Editor no disponible", "gl-ig-aplicacion-pendiente"
    info = diagnostico_grafo(estado_editor)
    if info["metrico"] is None:
        return "Matriz incompleta · no se puede aplicar", "gl-ig-aplicacion-pendiente"
    if info["metrico"] is False:
        return "Revisa las distancias · grafo no métrico", "gl-ig-aplicacion-alerta"
    if not isinstance(grafo_activo, dict):
        return "Grafo listo · aún no aplicado a Kruskal", "gl-ig-aplicacion-pendiente"

    nombres = nombres_vertices(info["cantidad"], estado_editor["formato"])
    if grafo_activo.get("vertices") != nombres:
        return "Cambios sin aplicar a Kruskal", "gl-ig-aplicacion-pendiente"
    pesos_aplicados = {
        frozenset((u, v)): float(p) for u, v, p in grafo_activo.get("aristas", [])
    }
    for i, u in enumerate(nombres):
        for j in range(i + 1, len(nombres)):
            v = nombres[j]
            if pesos_aplicados.get(frozenset((u, v))) != float(
                peso_entre(estado_editor, i, j)
            ):
                return "Cambios sin aplicar a Kruskal", "gl-ig-aplicacion-pendiente"
    if grafo_activo.get("posiciones") != posiciones_para_vista(estado_editor):
        return "Vista reorganizada · volver a aplicar", "gl-ig-aplicacion-pendiente"
    return "Grafo aplicado a Kruskal", "gl-ig-aplicacion-lista"


def par_desde_id_arista(id_arista, cantidad):
    """Convertir el id de Cytoscape en indices canonicos de matriz."""
    if not isinstance(id_arista, str):
        return None
    piezas = id_arista.split("-")
    if len(piezas) != 3 or piezas[0] != "arista":
        return None
    try:
        i, j = int(piezas[1]), int(piezas[2])
    except ValueError:
        return None
    return (i, j) if 0 <= i < j < cantidad else None


"""Pruebas del estado visual y del diagnostico; no requieren Dash."""

import pytest

from models.diagnostico_editor import (
    estado_de_aplicacion,
    par_desde_id_arista,
    primera_violacion_triangular,
    pares_primera_violacion,
    texto_diagnostico,
)
from models.grafo_activo import construir_grafo_activo
from models.grafo_personalizado import (
    ajustar_estado,
    crear_estado_inicial,
    crear_estado_vacio,
    girar_vista,
    guardar_pesos,
    posiciones_para_vista,
)
from models.grafo_data import VERTICES, POSICIONES


def test_ejemplo_y_aleatorio_validos_no_muestran_violaciones():
    estado = crear_estado_inicial()
    assert primera_violacion_triangular(estado) is None
    assert texto_diagnostico(estado) == ""


def test_viola_triangulo_y_muestra_una_desigualdad_concreta():
    estado = guardar_pesos(crear_estado_inicial(), [(0, 1, 999)])
    contraejemplo = primera_violacion_triangular(estado)
    assert contraejemplo is not None
    assert (
        contraejemplo["directa"] > contraejemplo["tramo_a"] + contraejemplo["tramo_b"]
    )
    texto = texto_diagnostico(estado)
    assert "Falla la desigualdad triangular" in texto
    assert "d(a,b) = 999 > d(a,c) + d(c,b) = 10 + 9 = 19" in texto
    assert "Revisa las tres distancias" in texto


def test_incompleta_no_finge_desigualdades():
    assert (
        primera_violacion_triangular(crear_estado_vacio(crear_estado_inicial())) is None
    )


def test_aplicado_vs_cambios_sin_aplicar():
    original = crear_estado_inicial()
    activo = construir_grafo_activo(original)
    assert "aún no aplicado" in estado_de_aplicacion(original, None)[0]
    assert "aplicado a Kruskal" in estado_de_aplicacion(original, activo)[0]
    cambiado = guardar_pesos(original, [(0, 1, 15)])
    assert (
        "Revisa" in estado_de_aplicacion(cambiado, activo)[0]
        or "Cambios" in estado_de_aplicacion(cambiado, activo)[0]
    )
    otro_tamano = ajustar_estado(original, 9, "letras")
    assert "Cambios sin aplicar" in estado_de_aplicacion(otro_tamano, activo)[0]
    vacio = crear_estado_vacio(original)
    assert "No existe un AGM" in estado_de_aplicacion(vacio, activo)[0]
    incompleto = guardar_pesos(original, [(0, 1, None)])
    assert "Cambios sin aplicar" in estado_de_aplicacion(incompleto, activo)[0]


def test_giro_no_cambia_el_original_hasta_que_se_pide():
    estado = crear_estado_inicial()
    assert posiciones_para_vista(estado) == POSICIONES
    editado = girar_vista(estado)
    assert editado["rotacion_grados"] == 45
    assert editado["pesos"] == estado["pesos"]
    assert posiciones_para_vista(editado) != POSICIONES
    assert (
        "volver a aplicar"
        in estado_de_aplicacion(editado, construir_grafo_activo(estado))[0]
    )
    for _ in range(7):
        editado = girar_vista(editado)
    assert editado["rotacion_grados"] == 0
    assert posiciones_para_vista(editado) == POSICIONES


@pytest.mark.parametrize("n", range(3, 11))
def test_cambiar_cantidad_preserva_estado_y_no_altera_datos(n):
    original = crear_estado_inicial()
    cambiado = ajustar_estado(original, n, "letras")
    assert cambiado["pesos"] == original["pesos"]
    assert len(posiciones_para_vista(cambiado)) == n


@pytest.mark.parametrize(
    "texto, esperado",
    [
        ("arista-0-1", (0, 1)),
        ("arista-1-9", (1, 9)),
        ("arista-1-1", None),
        ("arista-9-1", None),
        ("arista-1-12", None),
        ("nodo-1", None),
        (None, None),
    ],
)
def test_identificadores_de_aristas(texto, esperado):
    assert par_desde_id_arista(texto, 10) == esperado


def test_marca_solo_terna_incompatible_y_desaparece_al_corregir():
    original = crear_estado_inicial()
    assert pares_primera_violacion(original) == set()
    editado = guardar_pesos(original, [(0, 1, 999)])
    assert pares_primera_violacion(editado) == {(0, 1), (0, 2), (1, 2)}
    corregido = guardar_pesos(editado, [(0, 1, 14)])
    assert pares_primera_violacion(corregido) == set()
