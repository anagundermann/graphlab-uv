"""Controles de origen compartidos por los laboratorios de aproximación."""

from dash import dcc, html


def opciones_origen(identificador, clase, vertices, inicio):
    return dcc.RadioItems(
        id=identificador,
        options=[
            {
                "label": html.Span(
                    v, className="gl-origen-letra", **{"data-vertice": v}
                ),
                "value": v,
            }
            for v in vertices
        ],
        value=inicio,
        className=f"{clase} gl-origen-opciones",
        labelStyle={"display": "inline-flex"},
    )


def selector_origen(identificador, prefijo, vertices, inicio, ayuda):
    titulo = f"{identificador}-titulo"
    descripcion = f"{identificador}-ayuda"
    return html.Div(
        [
            html.Div(
                [
                    html.H3(
                        "Vértice inicial",
                        id=titulo,
                        className=f"{prefijo}-decision-pregunta",
                    ),
                    opciones_origen(
                        identificador, f"{prefijo}-decision-opciones", vertices, inicio
                    ),
                ],
                className=f"{prefijo}-decision-fila",
            ),
            html.P(ayuda, id=descripcion, className=f"{prefijo}-decision-ayuda"),
        ],
        className=f"{prefijo}-tarjeta {prefijo}-decision",
        role="group",
        **{"aria-labelledby": titulo, "aria-describedby": descripcion},
    )
