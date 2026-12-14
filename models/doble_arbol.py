"""Capa matematica pura de doble_arbol. Sin componentes Dash."""

from collections import Counter
from models.instancia_tsp import costos_iguales, preparar_instancia, sumar_pesos


REFERENCIA = preparar_instancia()
VERTICES = REFERENCIA.vertices
PESO_ARBOL = REFERENCIA.peso_arbol
PESO_DOBLE = REFERENCIA.peso_doble


def peso_recorrido(recorrido, instancia=REFERENCIA):
    return instancia.costo_camino(recorrido)


# ==========================================
# 2. CIRCUITO EULERIANO
# ==========================================


def recorrer_arbol_duplicado(inicio, instancia=REFERENCIA):

    vecinos = {v: [] for v in instancia.vertices}

    for u, v, peso in instancia.aristas_arbol:
        vecinos[u].append((v, peso))
        vecinos[v].append((u, peso))

    for v in instancia.vertices:
        vecinos[v].sort(key=lambda arista: (arista[1], arista[0]))

    recorrido = [inicio]

    def visitar(actual, padre):

        for vecino, _peso in vecinos[actual]:
            if vecino == padre:
                continue

            recorrido.append(vecino)
            visitar(vecino, actual)
            recorrido.append(actual)

    visitar(inicio, None)

    # Cada recorrido usa una copia diferente.

    veces = Counter()
    travesias = []

    for origen, destino in zip(recorrido[:-1], recorrido[1:]):
        clave = frozenset((origen, destino))

        veces[clave] += 1

        u, v, peso = instancia.datos_arbol[clave]

        copia = veces[clave]

        travesias.append(
            {
                "id": f"doble-{u}-{v}-{copia}",
                "origen": origen,
                "destino": destino,
                "peso": peso,
                "copia": copia,
                "arista": f"{u}-{v}",
            }
        )

    if any(veces[clave] != 2 for clave in instancia.datos_arbol):
        raise ValueError("No se recorrieron las dos copias de cada arista.")

    if recorrido[0] != recorrido[-1]:
        raise ValueError("El circuito euleriano no es cerrado.")

    if not costos_iguales(peso_recorrido(recorrido, instancia), instancia.peso_doble):
        raise ValueError("El peso euleriano es incorrecto.")

    return recorrido, travesias


# ==========================================
# 3. IDENTIFICAR LOS ATAJOS
# ==========================================


def identificar_atajos(euler, primeras, circuito, instancia=REFERENCIA):

    posiciones = [euler.index(v) for v in primeras]

    posiciones.append(len(euler) - 1)

    atajos = []

    for i, origen in enumerate(primeras):
        destino = circuito[i + 1]

        tramo = euler[posiciones[i] : posiciones[i + 1] + 1]

        if len(tramo) <= 2:
            continue

        costo_tramo = peso_recorrido(tramo, instancia)

        costo_directo = instancia.pesos[frozenset((origen, destino))]

        if costo_directo > costo_tramo and not costos_iguales(
            costo_directo, costo_tramo
        ):
            raise ValueError("Los pesos no cumplen la desigualdad triangular.")

        atajos.append(
            {
                "origen": origen,
                "destino": destino,
                "tramo": tramo,
                "omitidos": tramo[1:-1],
                "costo_tramo": costo_tramo,
                "costo_directo": costo_directo,
                "ahorro": costo_tramo - costo_directo,
            }
        )

    return atajos


# ==========================================
# 4. CONSTRUIR LOS PASOS DEL ALGORITMO
# ==========================================


def obtener_datos(inicio, grafo=None, *, instancia=None, con_pasos=True):
    instancia = instancia or (
        REFERENCIA if grafo is None else preparar_instancia(grafo)
    )

    if inicio not in instancia.vertices:
        raise ValueError("Selecciona un vertice inicial valido.")

    euler, travesias = recorrer_arbol_duplicado(inicio, instancia)

    primeras = list(dict.fromkeys(euler))

    circuito = primeras + [inicio]

    atajos = identificar_atajos(euler, primeras, circuito, instancia)

    costo = peso_recorrido(circuito, instancia)

    if len(primeras) != len(instancia.vertices):
        raise ValueError("El recorrido no visita todos los vertices.")

    ahorro_total = sumar_pesos(atajo["ahorro"] for atajo in atajos)

    if not costos_iguales(costo + ahorro_total, instancia.peso_doble):
        raise ValueError("No coincide el ahorro total de los atajos.")

    resultado = {
        "instancia": instancia,
        "inicio": inicio,
        "euler": euler,
        "travesias": travesias,
        "primeras": primeras,
        "circuito": circuito,
        "atajos": atajos,
        "peso_circuito": costo,
    }
    if not con_pasos:
        return resultado

    pasos = [
        {
            "etapa": "arbol",
            "avance": 0,
            "titulo": "Árbol mínimo de Kruskal",
            "mensaje": (
                f"Elegiste {inicio}. "
                f"Partimos del árbol generador mínimo, "
                f"de peso {instancia.peso_arbol}."
            ),
        },
        {
            "etapa": "duplicado",
            "avance": 0,
            "titulo": "Duplicar las aristas",
            "mensaje": (
                "Cada arista se convierte en dos copias. "
                f"El multigrafo pesa {instancia.peso_doble} "
                "y todos sus vértices tienen grado par."
            ),
        },
    ]

    # Recorrido euleriano: una copia por paso.

    for i, travesia in enumerate(travesias, start=1):
        pasos.append(
            {
                "etapa": "euler",
                "avance": i,
                "titulo": (f"Circuito euleriano: arista {i}/{len(travesias)}"),
                "mensaje": (
                    f"{travesia['origen']} → "
                    f"{travesia['destino']}: "
                    f"recorremos la copia "
                    f"{travesia['copia']} de "
                    f"{travesia['arista']}, "
                    f"de peso {travesia['peso']}."
                ),
            }
        )

    # Identificar primeras visitas.

    pasos.append(
        {
            "etapa": "seleccion",
            "avance": 0,
            "titulo": "Conservar las primeras visitas",
            "mensaje": (
                "El circuito euleriano está completo. "
                "Conservamos la primera visita a cada vértice "
                "y omitimos las visitas repetidas."
            ),
        }
    )

    # Mostrar cada atajo por separado.

    for i, atajo in enumerate(atajos, start=1):
        pasos.append(
            {
                "etapa": "atajo",
                "avance": i,
                "titulo": (
                    f"Atajo {i}/{len(atajos)}: {atajo['origen']} - {atajo['destino']}"
                ),
                "mensaje": (
                    "Sustituimos un tramo que contiene "
                    "visitas repetidas por una arista directa."
                ),
            }
        )

    # UN SOLO PASO FINAL.
    # La animacion se reproduce automaticamente.

    pasos.append(
        {
            "etapa": "final",
            "avance": 0,
            "titulo": "Circuito hamiltoniano obtenido",
            "mensaje": (
                "Por lo tanto, hemos encontrado "
                "nuestro circuito hamiltoniano. "
                "La animación lo recorre automáticamente."
            ),
        }
    )

    return {**resultado, "pasos": pasos}


DATOS_REFERENCIA = obtener_datos(VERTICES[0])


# ==========================================
# 5. CONSTRUIR LOS ELEMENTOS DEL GRAFO
# ==========================================
