"""Capa matematica pura de christofides. Sin componentes Dash."""

from dataclasses import dataclass

from models.instancia_tsp import (
    InstanciaTSP,
    costos_iguales,
    escalar_pesos_exactos,
    preparar_instancia,
    sumar_pesos,
)


@dataclass(frozen=True)
class Emparejamiento:
    instancia: InstanciaTSP
    impares: tuple
    opciones: tuple
    indice_mejor: int
    indices_minimos: frozenset
    aristas_auxiliar: tuple
    aristas_multi: tuple
    grados_multi: dict

    @property
    def mejor(self):
        return self.opciones[self.indice_mejor]

    @property
    def peso_multigrafo(self):
        return self.instancia.peso_arbol + self.mejor["costo"]


def enumerar_emparejamientos(vertices):
    """Enumerar todos los emparejamientos perfectos de pocos vertices."""
    if not vertices:
        yield []
        return

    primero = vertices[0]
    for i in range(1, len(vertices)):
        segundo = vertices[i]
        restantes = vertices[1:i] + vertices[i + 1 :]
        for otros in enumerar_emparejamientos(restantes):
            yield [(primero, segundo)] + otros


def preparar_emparejamiento(instancia):
    impares = tuple(v for v in instancia.vertices if instancia.grados_arbol[v] % 2)
    enteros, _ = escalar_pesos_exactos(instancia.pesos)
    opciones = []
    for parejas in enumerar_emparejamientos(impares):
        claves = [frozenset((u, v)) for u, v in parejas]
        costo = sumar_pesos(instancia.pesos[clave] for clave in claves)
        opciones.append((parejas, costo, sum(enteros[clave] for clave in claves)))
    opciones.sort(key=lambda opcion: opcion[0])
    costos_exactos = [exacto for _, _, exacto in opciones]
    indice_mejor = min(range(len(opciones)), key=lambda i: costos_exactos[i])
    minimos = frozenset(
        i
        for i, exacto in enumerate(costos_exactos)
        if exacto == costos_exactos[indice_mejor]
    )
    opciones = tuple(
        {"parejas": parejas, "costo": costo} for parejas, costo, _ in opciones
    )
    aristas_auxiliar = tuple(
        (u, v, instancia.pesos[frozenset((u, v))])
        for i, u in enumerate(impares)
        for v in impares[i + 1 :]
    )

    aristas_multi = [
        {
            "id": f"arbol-{u}-{v}",
            "source": u,
            "target": v,
            "peso": peso,
            "tipo": "arbol",
        }
        for u, v, peso in instancia.aristas_arbol
    ]
    for u, v in opciones[indice_mejor]["parejas"]:
        aristas_multi.append(
            {
                "id": f"matching-{u}-{v}",
                "source": u,
                "target": v,
                "peso": instancia.pesos[frozenset((u, v))],
                "tipo": "matching",
            }
        )
    grados_multi = {
        v: sum(v in (a["source"], a["target"]) for a in aristas_multi)
        for v in instancia.vertices
    }
    return Emparejamiento(
        instancia,
        impares,
        opciones,
        indice_mejor,
        minimos,
        aristas_auxiliar,
        tuple(aristas_multi),
        grados_multi,
    )


REFERENCIA = preparar_emparejamiento(preparar_instancia())
VERTICES = REFERENCIA.instancia.vertices
PESO_ARBOL = REFERENCIA.instancia.peso_arbol
PESO_MATCHING = REFERENCIA.mejor["costo"]
PESO_MULTIGRAFO = REFERENCIA.peso_multigrafo


def circuito_euleriano(inicio, emparejamiento=REFERENCIA):
    """Hierholzer: utiliza cada ID de arista exactamente una vez."""
    vertices = emparejamiento.instancia.vertices
    adyacencia = {v: [] for v in vertices}

    for arista in emparejamiento.aristas_multi:
        u = arista["source"]
        v = arista["target"]
        adyacencia[u].append((v, arista["peso"], arista["id"]))
        adyacencia[v].append((u, arista["peso"], arista["id"]))

    for v in vertices:
        adyacencia[v].sort(key=lambda t: (t[1], t[0], t[2]))

    usados = set()
    pila_vertices = [inicio]
    pila_aristas = []
    salida_vertices = []
    salida_aristas = []

    while pila_vertices:
        actual = pila_vertices[-1]
        disponibles = [
            (vecino, ident)
            for vecino, _peso, ident in adyacencia[actual]
            if ident not in usados
        ]

        if disponibles:
            vecino, ident = disponibles[0]
            usados.add(ident)
            pila_vertices.append(vecino)
            pila_aristas.append(ident)
        else:
            salida_vertices.append(pila_vertices.pop())
            if pila_aristas:
                salida_aristas.append(pila_aristas.pop())

    euler = list(reversed(salida_vertices))
    ids = list(reversed(salida_aristas))

    if len(ids) != len(emparejamiento.aristas_multi) or len(usados) != len(
        emparejamiento.aristas_multi
    ):
        raise ValueError("El recorrido no uso todas las aristas del multigrafo.")
    if euler[0] != inicio or euler[-1] != inicio:
        raise ValueError("El circuito euleriano no se cierra en el origen.")

    aristas_por_id = {a["id"]: a for a in emparejamiento.aristas_multi}
    pasos = [
        {
            "id": ident,
            "origen": euler[i],
            "destino": euler[i + 1],
            "peso": aristas_por_id[ident]["peso"],
            "tipo": aristas_por_id[ident]["tipo"],
        }
        for i, ident in enumerate(ids)
    ]

    # Validar continuidad real del recorrido y el peso.
    for p in pasos:
        a = aristas_por_id[p["id"]]
        if {p["origen"], p["destino"]} != {a["source"], a["target"]}:
            raise ValueError("Una travesia no corresponde a su arista.")

    if not costos_iguales(
        sumar_pesos(p["peso"] for p in pasos), emparejamiento.peso_multigrafo
    ):
        raise ValueError("El circuito no pesa lo mismo que el multigrafo.")

    return euler, pasos


def costo_camino(vertices, instancia=REFERENCIA.instancia):
    return instancia.costo_camino(vertices)


def calcular_atajos(euler, primeras, circuito, instancia=REFERENCIA.instancia):
    posiciones = [euler.index(v) for v in primeras]
    posiciones.append(len(euler) - 1)
    atajos = []

    for i, origen in enumerate(primeras):
        tramo = euler[posiciones[i] : posiciones[i + 1] + 1]
        if len(tramo) <= 2:
            continue

        destino = circuito[i + 1]
        anterior = costo_camino(tramo, instancia)
        nuevo = instancia.pesos[frozenset((origen, destino))]

        if nuevo > anterior and not costos_iguales(nuevo, anterior):
            raise ValueError("Los datos no respetan la desigualdad triangular.")

        atajos.append(
            {
                "origen": origen,
                "destino": destino,
                "tramo": tramo,
                "omitidos": tramo[1:-1],
                "original": anterior,
                "directo": nuevo,
                "ahorro": anterior - nuevo,
            }
        )

    return atajos


def obtener_datos(inicio, grafo=None, *, emparejamiento=None, con_pasos=True):
    emparejamiento = emparejamiento or (
        REFERENCIA
        if grafo is None
        else preparar_emparejamiento(preparar_instancia(grafo))
    )
    instancia = emparejamiento.instancia
    if inicio not in instancia.vertices:
        raise ValueError("Selecciona un vertice inicial valido.")

    euler, travesias = circuito_euleriano(inicio, emparejamiento)
    primeras = list(dict.fromkeys(euler))
    circuito = primeras + [inicio]
    atajos = calcular_atajos(euler, primeras, circuito, instancia)
    costo = costo_camino(circuito, instancia)

    if len(primeras) != len(instancia.vertices):
        raise ValueError("No se visitaron todos los vertices.")

    if not costos_iguales(
        costo + sumar_pesos(a["ahorro"] for a in atajos), emparejamiento.peso_multigrafo
    ):
        raise ValueError("El costo no coincide con los atajos.")

    resultado = {
        "instancia": instancia,
        "emparejamiento": emparejamiento,
        "inicio": inicio,
        "euler": euler,
        "travesias": travesias,
        "primeras": primeras,
        "circuito": circuito,
        "atajos": atajos,
        "costo": costo,
    }
    if not con_pasos:
        return resultado

    pasos = [
        {"etapa": "arbol", "avance": 0, "titulo": "Árbol de Kruskal"},
        {"etapa": "impares", "avance": 0, "titulo": "Identificar grados impares"},
        {
            "etapa": "auxiliar",
            "avance": 0,
            "titulo": "Construir el grafo auxiliar completo",
        },
    ]

    for i in range(len(emparejamiento.opciones)):
        pasos.append(
            {
                "etapa": "candidato",
                "avance": i,
                "titulo": f"Emparejamiento candidato {i + 1}/{len(emparejamiento.opciones)}",
            }
        )

    pasos.extend(
        [
            {
                "etapa": "matching",
                "avance": 0,
                "titulo": "Elegir el emparejamiento mínimo",
            },
            {
                "etapa": "multigrafo",
                "avance": 0,
                "titulo": "Construir el multigrafo euleriano",
            },
        ]
    )

    for i in range(1, len(travesias) + 1):
        pasos.append(
            {
                "etapa": "euler",
                "avance": i,
                "titulo": f"Circuito euleriano: {i}/{len(travesias)} aristas",
            }
        )

    pasos.append(
        {
            "etapa": "seleccion",
            "avance": 0,
            "titulo": "Conservar las primeras visitas",
        }
    )

    for i, atajo in enumerate(atajos, start=1):
        pasos.append(
            {
                "etapa": "atajo",
                "avance": i,
                "titulo": f"Atajo {i}/{len(atajos)}: {atajo['origen']} → {atajo['destino']}",
            }
        )

    pasos.append(
        {"etapa": "final", "avance": 0, "titulo": "Circuito hamiltoniano final"}
    )

    return {**resultado, "pasos": pasos}


DATOS_REFERENCIA = obtener_datos(VERTICES[0])


# ==========================================
# 5. ELEMENTOS VISUALES DEL GRAFO
# ==========================================
