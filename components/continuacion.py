"""Acción de continuación al pie de una conclusión."""

from dash import html


RUTA_SIGUIENTE = {
    "kruskal": ("doble_arbol", "Continuar a Doble Árbol →"),
    "doble_arbol": ("christofides", "Continuar a Christofides →"),
    "christofides": ("comparacion", "Comparar algoritmos →"),
}


def accion_continuar(pagina, *, inicio="", motivo=None):
    return html.Div(
        [
            html.P(motivo) if motivo else None,
            html.Button(
                "Editar grafo" if motivo else RUTA_SIGUIENTE[pagina][1],
                id={"type": "graphlab-continuar", "index": pagina, "inicio": inicio},
                n_clicks=0,
                type="button",
                className="graphlab-continuacion-boton",
            ),
        ],
        className="graphlab-continuacion",
    )
