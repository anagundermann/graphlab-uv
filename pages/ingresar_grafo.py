"""Entrada a la pagina de creacion de grafos de GraphLab UV.

La construccion visual vive en components/editor_grafo_layout.py;
los datos y validaciones en models/grafo_personalizado.py; y
los eventos en callbacks/editor_grafo_callbacks.py.
"""

from components.editor_grafo_layout import crear_layout_editor_grafo


def crear_pagina(estado=None):
    return crear_layout_editor_grafo(estado)
