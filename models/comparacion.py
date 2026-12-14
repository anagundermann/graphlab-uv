"""Capa matematica pura de comparacion. Sin componentes Dash."""

from dataclasses import dataclass

from models import doble_arbol, christofides
from models.instancia_tsp import costos_iguales, preparar_instancia
from models.tsp_optimo import obtener_optimo_exacto


def datos_comparacion(inicio, emparejamiento=christofides.REFERENCIA):
    """Reutilizar resultados autenticos de ambas paginas (no inventar rutas)."""
    instancia = emparejamiento.instancia
    datos_doble = doble_arbol.obtener_datos(
        inicio, instancia=instancia, con_pasos=False
    )
    datos_christofides = christofides.obtener_datos(
        inicio, emparejamiento=emparejamiento, con_pasos=False
    )

    circuito_doble = datos_doble["circuito"]
    circuito_christofides = datos_christofides["circuito"]
    costo_doble = datos_doble["peso_circuito"]
    costo_christofides = datos_christofides["costo"]

    for circuito, costo in (
        (circuito_doble, costo_doble),
        (circuito_christofides, costo_christofides),
    ):
        if (
            len(circuito) != len(instancia.vertices) + 1
            or circuito[0] != inicio
            or circuito[-1] != inicio
            or set(circuito[:-1]) != set(instancia.vertices)
            or len(set(circuito[:-1])) != len(instancia.vertices)
        ):
            raise ValueError("La comparacion recibio un circuito no hamiltoniano.")
        if not costos_iguales(instancia.costo_camino(circuito), costo):
            raise ValueError("El costo calculado no coincide con el circuito.")

    return {
        "inicio": inicio,
        "doble": circuito_doble,
        "christofides": circuito_christofides,
        "costo_doble": costo_doble,
        "costo_christofides": costo_christofides,
        "ahorro_doble": sum(a["ahorro"] for a in datos_doble["atajos"]),
        "ahorro_christofides": sum(a["ahorro"] for a in datos_christofides["atajos"]),
        "atajos_doble": len(datos_doble["atajos"]),
        "atajos_christofides": len(datos_christofides["atajos"]),
        "mismo_ciclo": conjunto_aristas(circuito_doble)
        == conjunto_aristas(circuito_christofides),
    }


def conjunto_aristas(circuito):
    """Comparar ciclos no dirigidos, independientemente del sentido de lectura."""
    return {frozenset((u, v)) for u, v in zip(circuito[:-1], circuito[1:])}


def interpretar_resultados(datos, costo_optimo=None):
    """Interpretar resultados sin depender del grafo, sus vertices ni su tamano.

    ``costo_optimo`` puede ser None si no se ha calculado un optimo exacto.
    Solo se interpreta como optimo un costo contrastado con esa referencia.
    Devuelve texto puro: la pagina Dash decide como presentarlo.
    """
    costo_doble = datos["costo_doble"]
    costo_christofides = datos["costo_christofides"]
    mismo_ciclo = datos["mismo_ciclo"]

    def numero(valor):
        return f"{valor:g}"

    empate = costos_iguales(costo_doble, costo_christofides)
    ganador = (
        None
        if empate
        else "Christofides"
        if costo_christofides < costo_doble
        else "Doble árbol"
    )

    # Una referencia obsoleta (p. ej. otro grafo) nunca debe generar
    # afirmaciones matematicas falsas sobre optimalidad.
    referencia_inconsistente = costo_optimo is not None and any(
        costo < costo_optimo and not costos_iguales(costo, costo_optimo)
        for costo in (costo_doble, costo_christofides)
    )
    if referencia_inconsistente:
        return {
            "titulo": "No se puede verificar la optimalidad con estos datos.",
            "detalle": "El óptimo proporcionado supera el costo de un recorrido válido.",
            "nota": "Revisa que el óptimo exacto y los recorridos correspondan al mismo grafo.",
            "alcanza_optimo": False,
        }

    if costo_optimo is None:
        if empate and mismo_ciclo:
            titulo = "Ambos algoritmos construyeron el mismo ciclo hamiltoniano."
            detalle = (
                "Aunque emplean procedimientos distintos, llegaron al mismo recorrido."
            )
        elif empate:
            titulo = "Empataron en costo, pero construyeron ciclos diferentes."
            detalle = "Un mismo costo no implica que los recorridos tengan las mismas aristas."
        else:
            titulo = f"{ganador} obtuvo la mejor aproximación de esta ejecución."
            detalle = "Los algoritmos construyeron recorridos de diferente costo."
        return {
            "titulo": titulo,
            "detalle": detalle,
            "nota": "Sin un óptimo exacto disponible, no se puede afirmar que alguna solución sea óptima.",
            "alcanza_optimo": False,
        }

    doble_optimo = costos_iguales(costo_doble, costo_optimo)
    chris_optimo = costos_iguales(costo_christofides, costo_optimo)

    if doble_optimo and chris_optimo:
        detalle = (
            "Aunque usan procedimientos diferentes, construyeron el mismo ciclo hamiltoniano."
            if mismo_ciclo
            else "Construyeron ciclos distintos con el mismo costo mínimo: puede haber varias soluciones óptimas."
        )
        return {
            "titulo": "Ambos algoritmos alcanzaron una solución óptima.",
            "detalle": detalle,
            "nota": "Alcanzar el óptimo en esta instancia no significa que ambos métodos lo garanticen siempre.",
            "alcanza_optimo": True,
        }

    if chris_optimo or doble_optimo:
        nombre = "Christofides" if chris_optimo else "Doble árbol"
        otro = "Doble árbol" if chris_optimo else "Christofides"
        return {
            "titulo": f"{nombre} encontró una solución óptima.",
            "detalle": f"{otro} también construyó un ciclo válido, pero no alcanzó el costo mínimo.",
            "nota": "En un TSP métrico, las garantías de aproximación no implican alcanzar siempre el óptimo.",
            "alcanza_optimo": True,
        }

    distancia_doble = numero(costo_doble - costo_optimo)
    distancia_chris = numero(costo_christofides - costo_optimo)
    if empate:
        titulo = "Ambos algoritmos empataron, sin alcanzar el óptimo."
        detalle = (
            "Construyeron el mismo ciclo hamiltoniano. "
            if mismo_ciclo
            else "Construyeron ciclos hamiltonianos distintos. "
        ) + f"Su costo supera el mínimo en {distancia_doble} unidades."
    else:
        titulo = f"{ganador} se acercó más al óptimo exacto."
        detalle = (
            f"Christofides quedó a {distancia_chris} unidades del mínimo; "
            f"Doble árbol, a {distancia_doble}."
        )

    return {
        "titulo": titulo,
        "detalle": detalle,
        "nota": (
            "En un TSP métrico, la garantía de Christofides no implica "
            "que siempre supere a Doble árbol en cada ejecución."
        ),
        "alcanza_optimo": False,
    }


@dataclass(frozen=True)
class ContextoComparacion:
    emparejamiento: christofides.Emparejamiento
    resultados: dict
    optimo: int | float | None

    @property
    def instancia(self):
        return self.emparejamiento.instancia


def preparar_comparacion(grafo=None):
    emparejamiento = (
        christofides.REFERENCIA
        if grafo is None
        else christofides.preparar_emparejamiento(preparar_instancia(grafo))
    )
    resultados = {
        v: datos_comparacion(v, emparejamiento)
        for v in emparejamiento.instancia.vertices
    }
    optimo, _ = obtener_optimo_exacto(grafo)
    return ContextoComparacion(emparejamiento, resultados, optimo)


REFERENCIA = preparar_comparacion()
RESULTADOS = REFERENCIA.resultados
