"""Progreso por origen para la instancia que sigue activa en el navegador."""

from models.grafo_activo import firma_instancia


def leer_progreso(memoria, algoritmo, grafo, vertices, *, origen=None):
    registro = memoria.get(algoritmo, {}) if isinstance(memoria, dict) else {}
    if not isinstance(registro, dict) or registro.get("instancia") != firma_instancia(
        grafo
    ):
        registro = {}
    inicio = registro.get("inicio") if origen is None else origen
    if inicio not in vertices:
        inicio = (
            "g"
            if algoritmo == "comparacion" and grafo is None and "g" in vertices
            else vertices[0]
        )
    pasos = registro.get("pasos")
    paso = pasos.get(inicio, 0) if isinstance(pasos, dict) else 0
    return inicio, paso if type(paso) is int else 0


def leer_candidato(memoria, grafo, inicio, paso):
    registro = memoria.get("christofides", {}) if isinstance(memoria, dict) else {}
    if not isinstance(registro, dict) or registro.get("instancia") != firma_instancia(
        grafo
    ):
        return None
    candidatos = registro.get("candidatos")
    dato = candidatos.get(inicio) if isinstance(candidatos, dict) else None
    if (
        isinstance(dato, list)
        and len(dato) == 2
        and dato[0] == paso
        and type(dato[1]) is int
    ):
        return dato[1]
    return None


def guardar_progreso(
    memoria, algoritmo, grafo, vertices, inicio, paso, *, candidato=None
):
    firma = firma_instancia(grafo)
    # Solo se conservan registros de la instancia activa y de algoritmos conocidos.
    nuevo = {}
    for nombre in ("doble_arbol", "christofides", "comparacion"):
        registro = memoria.get(nombre) if isinstance(memoria, dict) else None
        if isinstance(registro, dict) and registro.get("instancia") == firma:
            nuevo[nombre] = registro
    anterior = nuevo.get(algoritmo, {}).get("pasos", {})
    pasos = {
        v: anterior[v]
        for v in vertices
        if isinstance(anterior, dict) and type(anterior.get(v)) is int
    }
    pasos[inicio] = paso
    registro = {"instancia": firma, "inicio": inicio, "pasos": pasos}
    if algoritmo == "christofides":
        candidatos = {
            v: [pasos[v], opcion]
            for v in pasos
            if v != inicio
            if (opcion := leer_candidato(memoria, grafo, v, pasos[v])) is not None
        }
        if candidato is not None:
            candidatos[inicio] = [paso, candidato]
        registro["candidatos"] = candidatos
    nuevo[algoritmo] = registro
    return nuevo
