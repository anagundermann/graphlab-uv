"""Mapeo educativo entre pasos de GraphLab y el código fuente Python REAL.

No ejecuta código de usuario y no altera modelos existentes.
Los bloques se localizan por texto en el archivo real para evitar números de línea
codificados que se desactualicen cuando alguien edite una función.
"""

from pathlib import Path
import io
import keyword
import tokenize
import builtins

from models.grafo_data import VERTICES
from models import kruskal, doble_arbol, christofides, comparacion
from models.grafo_activo import diagnosticar_instancia_activa
from models.contrato_grafo import validar_grafo
from models.instancia_tsp import preparar_instancia
from models.tsp_optimo import MENSAJE_SIN_OPTIMO, resolver_tsp_exacto

DIRECTORIO_MODELOS = Path(__file__).resolve().parent
NOMBRES = {
    "kruskal": "Kruskal",
    "doble_arbol": "Doble árbol · 2-TSP",
    "christofides": "Christofides",
}
VISTAS_CODIGO = {
    **NOMBRES,
    "comparacion": "Comparación",
    "tsp_optimo": "TSP exacto · Held–Karp",
}


def leer_codigo(algoritmo):
    """Leer sin alterar el archivo verdadero; solo aceptar nombres conocidos."""
    if algoritmo not in VISTAS_CODIGO:
        raise ValueError("Algoritmo no permitido")
    return (DIRECTORIO_MODELOS / f"{algoritmo}.py").read_text(encoding="utf-8")


def linea_del_codigo(codigo, fragmento, ocurrencia=0):
    halladas = [
        i for i, linea in enumerate(codigo.splitlines(), 1) if fragmento in linea
    ]
    if len(halladas) <= ocurrencia:
        raise ValueError(f"No se encontró el bloque del código: {fragmento}")
    return halladas[ocurrencia]


def bloque(codigo, inicio, fin=None, anterior=0, siguiente=0):
    """Rango de código auténtico inclusivo (1-indexado)."""
    i = linea_del_codigo(codigo, inicio)
    j = linea_del_codigo(codigo, fin) if fin else i
    return (max(1, i - anterior), min(len(codigo.splitlines()), j + siguiente))


def estado(algoritmo, paso=0, inicio="a", *, grafo=None, candidato=None):
    """El mismo estado ya calculado por los modelos, con explicación didáctica."""
    if algoritmo not in VISTAS_CODIGO:
        raise ValueError("Algoritmo no permitido")
    vertices = VERTICES
    if algoritmo == "kruskal" and grafo is not None:
        diagnosticar_instancia_activa(grafo)
        vertices = grafo["vertices"]
    instancia = None
    if algoritmo == "tsp_optimo" and grafo is not None:
        validar_grafo(grafo)
        vertices = grafo["vertices"]
    elif algoritmo not in ("kruskal", "tsp_optimo"):
        instancia = (
            doble_arbol.REFERENCIA if grafo is None else preparar_instancia(grafo)
        )
        vertices = instancia.vertices
    inicio = inicio if inicio in vertices else vertices[0]
    fuente = leer_codigo(algoritmo)
    if algoritmo in ("comparacion", "tsp_optimo"):
        return _referencia_tsp(algoritmo, fuente, grafo, instancia, inicio)
    if algoritmo == "kruskal":
        pasos = kruskal.PASOS if grafo is None else kruskal.calcular_pasos(grafo)
        cantidad_aristas = len(
            kruskal.ARISTAS_ORDENADAS if grafo is None else grafo["aristas"]
        )
        paso = max(0, min(paso if type(paso) is int else 0, len(pasos) - 1))
        actual = pasos[paso]
        if paso == 0:
            titulo = "Ordenar las aristas por peso"
            explicacion = (
                f"`sorted()` ordena las {cantidad_aristas} aristas por peso creciente. "
                "El orden de los extremos resuelve los empates."
            )
            a, b, peso = pasos[1]["arista"]
            aplicacion = f"Primero se examinará {a}–{b}, de peso {peso}."
            marcas = [
                bloque(fuente, "return sorted(aristas"),
                bloque(fuente, "aristas_ordenadas = ordenar_aristas(aristas)"),
            ]
        else:
            identificador = actual["actual"]
            aceptada = actual["estados"].get(identificador) == "aceptada"
            a, b, peso = actual["arista"]
            if aceptada:
                titulo = "Aceptar arista y unir componentes"
                explicacion = "`unir(u, v)` comprueba sus representantes; si son distintos, une los conjuntos y se suma el peso."
                marcas = [bloque(fuente, "if unir(u, v):", "aceptadas += 1")]
            else:
                titulo = "Rechazar arista que formaría un ciclo"
                explicacion = "Si ambos extremos ya tienen representante común, `unir()` devuelve `False` y la arista es rechazada."
                marcas = [
                    bloque(fuente, 'estados[arista_id] = "rechazada"', anterior=1)
                ]
            aplicacion = (
                f"Arista {a}–{b}, peso {peso}: {'aceptada' if aceptada else 'rechazada'}. "
                + (
                    f"El bosque pesa {actual['peso_total']} y tiene {actual['aceptadas']} aristas."
                    if aceptada
                    else f"El peso sigue en {actual['peso_total']}; no cambian las componentes."
                )
            )
            if paso == len(pasos) - 1:
                titulo += " · condición de término"
                marcas.append(
                    bloque(fuente, "if aceptadas == len(vertices) - 1:", siguiente=1)
                )
                aplicacion += (
                    f" Con {len(vertices) - 1} = |V|−1 aristas se obtiene un AGM."
                )
        componentes = " · ".join(", ".join(grupo) for grupo in actual["componentes"])
        aplicacion += f" Componentes ({len(actual['componentes'])}): {componentes}."
        total = len(pasos) - 1
        nombre_etapa = "AGM"
    else:
        if algoritmo == "doble_arbol":
            datos = doble_arbol.obtener_datos(inicio, instancia=instancia)
        else:
            emparejamiento = (
                christofides.REFERENCIA
                if grafo is None
                else christofides.preparar_emparejamiento(instancia)
            )
            datos = christofides.obtener_datos(inicio, emparejamiento=emparejamiento)
        pasos = datos["pasos"]
        paso = max(0, min(int(paso), len(pasos) - 1))
        actual = pasos[paso]
        etapa = actual["etapa"]
        avance = actual.get("avance", 0)
        nombre_etapa = etapa.capitalize()
        if algoritmo == "doble_arbol":
            if etapa == "arbol":
                titulo = "Obtener el árbol generador mínimo"
                explicacion = (
                    "Se reutilizan las aristas que Kruskal aceptó y se suman sus pesos."
                )
                aplicacion = f"El AGM tiene {len(instancia.aristas_arbol)} aristas y pesa {instancia.peso_arbol}."
                marcas = [bloque(fuente, "instancia = instancia or (")]
            elif etapa == "duplicado":
                titulo = "Duplicar conceptualmente las aristas"
                explicacion = "La búsqueda en profundidad recorrerá cada arista del árbol en ambos sentidos; equivale a recorrer sus dos copias."
                aplicacion = f"Las {len(instancia.aristas_arbol)} aristas generan {len(datos['travesias'])} travesías y un recorrido de costo {instancia.peso_doble}."
                marcas = [
                    bloque(
                        fuente, "recorrido.append(vecino)", "recorrido.append(actual)"
                    )
                ]
            elif etapa == "euler":
                titulo = "Recorrer la siguiente copia de arista"
                explicacion = "`zip()` visita cada travesía consecutiva del recorrido y `Counter` contabiliza las copias utilizadas."
                arista = datos["travesias"][avance - 1]
                aplicacion = f"Travesía {avance}/{len(datos['travesias'])}: {arista['origen']} → {arista['destino']}, peso {arista['peso']}, copia {arista['copia']}."
                marcas = [
                    bloque(
                        fuente,
                        "for origen, destino in zip(recorrido[:-1], recorrido[1:]):",
                        "veces[clave] += 1",
                    )
                ]
            elif etapa == "seleccion":
                titulo = "Conservar las primeras visitas"
                explicacion = "`dict.fromkeys(euler)` conserva el orden de aparición y elimina repeticiones de vértices."
                aplicacion = "Las visitas repetidas se omitirán para construir un ciclo hamiltoniano."
                marcas = [bloque(fuente, "primeras = list(dict.fromkeys(euler))")]
            elif etapa == "atajo":
                a = datos["atajos"][avance - 1]
                titulo = "Aplicar el siguiente atajo"
                explicacion = "Se reemplaza un tramo con vértices repetidos por la arista directa, respetando la desigualdad triangular."
                aplicacion = f"{a['origen']} → {a['destino']}: costo {a['costo_tramo']} → {a['costo_directo']}, ahorro {a['ahorro']}."
                marcas = [
                    bloque(
                        fuente,
                        "costo_directo = instancia.pesos[frozenset((origen, destino))]",
                        "atajos.append(",
                    )
                ]
            else:
                titulo = "Construir el ciclo hamiltoniano"
                explicacion = "Se cierra el recorrido de primeras visitas y se calcula su costo efectivo."
                aplicacion = f"Origen {inicio}: costo final {datos['peso_circuito']}."
                marcas = [
                    bloque(fuente, "circuito = primeras + [inicio]"),
                    bloque(fuente, "costo = peso_recorrido(circuito, instancia)"),
                ]
        else:
            if etapa == "arbol":
                titulo = "Obtener el árbol mínimo"
                explicacion = "El algoritmo reutiliza el mismo AGM de Kruskal."
                aplicacion = f"Peso del árbol: {instancia.peso_arbol}."
                marcas = [bloque(fuente, "instancia = emparejamiento.instancia")]
            elif etapa == "impares":
                titulo = "Encontrar vértices de grado impar"
                explicacion = "Se cuenta el grado de cada vértice del AGM y se seleccionan los grados impares."
                aplicacion = f"Vértices impares: {', '.join(emparejamiento.impares)}."
                marcas = [bloque(fuente, "impares = tuple(")]
            elif etapa == "auxiliar":
                titulo = "Construir el grafo auxiliar"
                explicacion = "Se toman los vértices impares y sus distancias originales del grafo métrico."
                aplicacion = (
                    f"El grafo auxiliar tiene {len(emparejamiento.impares)} vértices."
                )
                marcas = [
                    bloque(
                        fuente, "aristas_auxiliar = tuple(", "for v in impares[i + 1 :]"
                    )
                ]
            elif etapa == "candidato":
                indice = (
                    candidato
                    if type(candidato) is int
                    and 0 <= candidato < len(emparejamiento.opciones)
                    else avance
                )
                opcion = emparejamiento.opciones[indice]
                titulo = "Evaluar un emparejamiento candidato"
                explicacion = "Se enumeran las parejas posibles y se suman sus pesos."
                aplicacion = (
                    f"Alternativa {indice + 1} de {len(emparejamiento.opciones)}: "
                    + " + ".join(f"{u}–{v}" for u, v in opcion["parejas"])
                    + f"; costo {opcion['costo']}."
                )
                marcas = [
                    bloque(
                        fuente,
                        "for parejas in enumerar_emparejamientos(impares):",
                        "opciones.append((parejas, costo, sum(",
                    )
                ]
            elif etapa == "matching":
                titulo = "Elegir el matching de menor peso"
                explicacion = "`min()` elige el menor costo y conserva la primera alternativa si hay empate."
                aplicacion = f"Matching mínimo: peso {emparejamiento.mejor['costo']}."
                if len(emparejamiento.indices_minimos) > 1:
                    aplicacion += f" Hay {len(emparejamiento.indices_minimos)} alternativas de costo mínimo."
                marcas = [
                    bloque(
                        fuente,
                        "indice_mejor = min(range(len(opciones)), key=lambda i: costos_exactos[i])",
                    )
                ]
            elif etapa == "multigrafo":
                titulo = "Añadir el matching al árbol"
                explicacion = (
                    "Cada arista conserva un ID único para distinguir copias paralelas."
                )
                aplicacion = f"Costo: {instancia.peso_arbol} + {emparejamiento.mejor['costo']} = {emparejamiento.peso_multigrafo}."
                marcas = [
                    bloque(fuente, "for u, v in opciones[indice_mejor]", siguiente=9)
                ]
            elif etapa == "euler":
                t = datos["travesias"][avance - 1]
                titulo = "Recorrido euleriano de Hierholzer"
                explicacion = "Se avanza por aristas todavía no usadas, guardando sus identificadores en una pila."
                aplicacion = f"Travesía {avance}/{len(datos['travesias'])}: {t['origen']} → {t['destino']}, peso {t['peso']}."
                marcas = [bloque(fuente, "while pila_vertices:", "usados.add(ident)")]
            elif etapa == "seleccion":
                titulo = "Conservar las primeras visitas"
                explicacion = "`dict.fromkeys(euler)` mantiene cada vértice solo una vez, en el orden de primera aparición."
                aplicacion = (
                    "Se prepara el circuito hamiltoniano antes de calcular los atajos."
                )
                marcas = [bloque(fuente, "primeras = list(dict.fromkeys(euler))")]
            elif etapa == "atajo":
                a = datos["atajos"][avance - 1]
                titulo = "Sustituir un tramo repetido"
                explicacion = "El peso directo se compara con el tramo eliminado; la desigualdad triangular garantiza que no aumenta."
                aplicacion = f"{a['origen']} → {a['destino']}: {a['original']} → {a['directo']}; ahorro {a['ahorro']}."
                marcas = [
                    bloque(
                        fuente,
                        "nuevo = instancia.pesos[frozenset((origen, destino))]",
                        "atajos.append(",
                    )
                ]
            else:
                titulo = "Calcular el circuito final"
                explicacion = "Se reúnen las primeras visitas, se vuelve al origen y se suman los pesos."
                aplicacion = f"Origen {inicio}: costo final {datos['costo']}."
                marcas = [
                    bloque(fuente, "circuito = primeras + [inicio]"),
                    bloque(fuente, "costo = costo_camino(circuito, instancia)"),
                ]
        total = len(pasos) - 1
    return {
        "algoritmo": algoritmo,
        "paso": paso,
        "total": total,
        "inicio": inicio,
        "titulo": titulo,
        "explicacion": explicacion,
        "aplicacion": aplicacion,
        "marcas": marcas,
        "codigo": fuente,
        "etapa": nombre_etapa,
    }


def _referencia_tsp(algoritmo, fuente, grafo, instancia, inicio):
    if algoritmo == "comparacion":
        resultado = comparacion.datos_comparacion(
            inicio, christofides.preparar_emparejamiento(instancia)
        )
        titulo = "Comparar recorridos de una misma instancia"
        explicacion = "Se usan el mismo AGM, los mismos pesos y el mismo origen para ambos recorridos."
        aplicacion = (
            f"Origen {inicio} · Doble árbol: {resultado['costo_doble']} · "
            f"Christofides: {resultado['costo_christofides']}."
        )
        marca = bloque(
            fuente, "datos_doble = doble_arbol.obtener_datos", "datos_christofides ="
        )
    else:
        situacion, costo, circuito = resolver_tsp_exacto(grafo)
        titulo = "Calcular el óptimo exacto"
        explicacion = (
            "Cada estado guarda el menor costo para visitar un subconjunto y terminar en un vértice. "
            "Al cerrar el ciclo se recupera una solución óptima."
        )
        if situacion == "sin_ciclo":
            aplicacion = "Este grafo no tiene un ciclo hamiltoniano."
        elif situacion == "presupuesto":
            aplicacion = MENSAJE_SIN_OPTIMO
        else:
            aplicacion = f"Costo óptimo {costo} · {' → '.join(circuito)}."
        marca = bloque(
            fuente, "for mascara in range", "if mejor is not None:", siguiente=1
        )
    return {
        "algoritmo": algoritmo,
        "paso": 0,
        "total": 0,
        "inicio": inicio,
        "titulo": titulo,
        "explicacion": explicacion,
        "aplicacion": aplicacion,
        "marcas": [marca],
        "codigo": fuente,
        "etapa": "Referencia",
    }


def fragmentos_coloreados(codigo):
    """Tokenizador de Python estándar; ningún archivo se ejecuta para colorearlo.

    Devuelve [(texto, clase), ...] por línea, incluyendo espacios originales.
    """
    lineas = codigo.splitlines()
    estilos = [[] for _ in lineas]
    try:
        generador = tokenize.generate_tokens(io.StringIO(codigo).readline)
        anterior = None
        for token in generador:
            tipo, cadena, comienzo, fin, _ = token
            if tipo in (
                tokenize.ENDMARKER,
                tokenize.NL,
                tokenize.NEWLINE,
                tokenize.INDENT,
                tokenize.DEDENT,
            ):
                continue
            clase = "gl-tk-neutro"
            if tipo == tokenize.COMMENT:
                clase = "gl-tk-comentario"
            elif tipo == tokenize.STRING:
                clase = "gl-tk-cadena"
            elif tipo == tokenize.NUMBER:
                clase = "gl-tk-numero"
            elif tipo == tokenize.NAME:
                if keyword.iskeyword(cadena):
                    clase = "gl-tk-palabra"
                elif anterior in ("def", "class"):
                    clase = "gl-tk-funcion"
                elif cadena in dir(builtins):
                    clase = "gl-tk-builtin"
            elif tipo == tokenize.OP:
                clase = "gl-tk-operador"
            for numero in range(comienzo[0], fin[0] + 1):
                if numero < 1 or numero > len(lineas):
                    continue
                a = comienzo[1] if numero == comienzo[0] else 0
                b = fin[1] if numero == fin[0] else len(lineas[numero - 1])
                if b > a:
                    estilos[numero - 1].append((a, b, clase))
            if tipo not in (tokenize.ENCODING,):
                anterior = cadena
    except (tokenize.TokenError, IndentationError):
        pass  # El código sigue mostrándose incluso si alguien lo edita temporalmente.
    resultado = []
    for linea, rangos in zip(lineas, estilos):
        rangos.sort(key=lambda x: (x[0], x[1]))
        trozos, cursor = [], 0
        for a, b, estilo in rangos:
            if a < cursor:
                continue
            if a > cursor:
                trozos.append((linea[cursor:a], "gl-tk-neutro"))
            trozos.append((linea[a:b], estilo))
            cursor = b
        if cursor < len(linea):
            trozos.append((linea[cursor:], "gl-tk-neutro"))
        resultado.append(trozos or [(" ", "gl-tk-neutro")])
    return resultado
