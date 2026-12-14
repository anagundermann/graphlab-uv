"""Puente de datos entre el editor y los laboratorios de GraphLab UV.

No contiene callbacks ni depende de Dash. El editor es mutable; la instantanea
activa se calcula y guarda aparte para que las ediciones posteriores no la alteren.
"""

from hashlib import sha256
from json import dumps

from models.contrato_grafo import diagnosticar_grafo, validar_grafo
from models.grafo_personalizado import (
    diagnostico_grafo,
    grafo_visible,
    posiciones_para_vista,
)


def impedimento_kruskal(info):
    """Motivo que impide estudiar el AGM con el borrador actual."""
    if info.get("pesos_invalidos"):
        return "Corrige los pesos inválidos antes de aplicar."
    if not info["conexo"]:
        return "El grafo está desconectado. No existe un AGM."
    return None


def construir_grafo_activo(estado_editor):
    """Validar y congelar en JSON el grafo visible que eligio el usuario.

    Se incorporan las aristas visibles y la geometría que se está estudiando.
    """
    grafo = grafo_visible(estado_editor)
    diagnostico = diagnostico_grafo(estado_editor)
    impedimento = impedimento_kruskal(diagnostico)
    if impedimento:
        raise ValueError(impedimento)
    activo = {
        **grafo,
        "tipo": "personalizado",
        "posiciones": posiciones_para_vista(estado_editor),
        "origen": estado_editor.get("origen", "edicion"),
        "cantidad": diagnostico["cantidad"],
    }
    validar_grafo(activo, requiere_posiciones=True)
    return activo


def diagnosticar_instancia_activa(grafo):
    info = diagnosticar_grafo(grafo, requiere_posiciones=True)
    impedimento = impedimento_kruskal(info)
    if impedimento:
        raise ValueError(impedimento)
    return info


def firma_instancia(grafo):
    """Identificar la instancia visible, incluida su disposición espacial."""
    if grafo is None:
        return None
    validar_grafo(grafo, requiere_posiciones=True)
    visible = {
        "vertices": grafo["vertices"],
        "aristas": [(u, v, float(peso)) for u, v, peso in grafo["aristas"]],
        "posiciones": {
            v: (float(posicion["x"]), float(posicion["y"]))
            for v, posicion in grafo["posiciones"].items()
        },
    }
    return sha256(
        dumps(visible, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def leer_paso_kruskal(progreso, grafo):
    """Iniciar en cero si el paso pertenece a otra instancia."""
    if not isinstance(progreso, dict) or progreso.get("instancia") != firma_instancia(
        grafo
    ):
        return 0
    paso = progreso.get("paso")
    return paso if type(paso) is int else 0


def avance_kruskal(progreso, grafo, desplazamiento, ultimo):
    paso = (
        0
        if desplazamiento is None
        else leer_paso_kruskal(progreso, grafo) + desplazamiento
    )
    return {"instancia": firma_instancia(grafo), "paso": max(0, min(ultimo, paso))}
