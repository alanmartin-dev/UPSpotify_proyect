"""Oráculo: las funciones de scriptexamen.py ("Sin pandas") en listas puras, con sus bugs corregidos.

Matrices término × documento, como en el script. Solo se usa en tests para comprobar que la
versión vectorizada (app/retrieval/tfidf.py) calcula exactamente lo mismo.
Correcciones: `import np as numpy` → math; `len(union)3` → sin el 3; `coseno_vectorial`
desindentada; idf solo sobre términos con df > 0.
"""

import math


def bag_words(vocabulario, documentos):
    return [[doc.count(token) for doc in documentos] for token in vocabulario]


def weight_tf(bg):
    return [[1 + math.log10(i) if i > 0 else 0 for i in fila] for fila in bg]


def document_frecuency(bg):
    return [sum(1 for v in fila if v > 0) for fila in bg]


def inverse_document_frecuency(bg, df):
    n = len(bg[0])
    return [math.log10(n / d) for d in df]


def tf_idf(wtf, idf):
    return [[v * idf[i] for v in fila] for i, fila in enumerate(wtf)]


def vectores_unitarios(matriz):
    filas, columnas = len(matriz), len(matriz[0])
    normas = []
    for j in range(columnas):
        norma = math.sqrt(sum(matriz[i][j] ** 2 for i in range(filas)))
        normas.append(norma if norma else 1)
    return [[matriz[i][j] / normas[j] for j in range(columnas)] for i in range(filas)]


def coseno_vectorial(unitarios):
    filas, columnas = len(unitarios), len(unitarios[0])
    coseno = []
    for a in range(columnas):
        fila = []
        for b in range(columnas):
            p = sum(unitarios[i][a] * unitarios[i][b] for i in range(filas))
            fila.append(min(max(p, 0), 1))
        coseno.append(fila)
    return coseno
