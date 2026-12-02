# /// script
# requires-python = ">=3.11"
# dependencies = ["pillow>=10", "rich>=13"]
# ///
"""Imágenes para la galería de Product Hunt (docs/producthunt/), a partir de datos guardados; nada se vuelve a ejecutar.

- results.png: tests de aceptación en verde por modo, media de las ejecuciones de v0.1.0 (results/summary.csv),
  con los conflictos reales detectados y los bloqueos innecesarios debajo de cada barra.
- htop.png: `medula htop` sobre la base de datos de la ejecución d2, en su estado final.
- thumbnail.png: miniatura cuadrada (240x240) con el nombre.

    uv run bench/galeria_producthunt.py
"""
from __future__ import annotations

import csv
import sqlite3
import statistics
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

RAIZ = Path(__file__).resolve().parents[1]
SALIDA = RAIZ / "docs" / "producthunt"
ANCHO, ALTO = 1270, 760  # tamaño recomendado por Product Hunt para la galería
FONDO, TEXTO, TENUE, REJILLA = (28, 28, 28), (236, 236, 236), (150, 150, 150), (58, 58, 58)
ACENTO, BASE = (58, 136, 230), (105, 105, 105)

# Las ejecuciones válidas de la matriz de v0.1.0, las mismas que la tabla «Results» del README.
MODOS = {
    "A": ("Sequential", ["a1", "a2"]),
    "B": ("Git branches + merge", ["b1", "b2", "b3", "b4", "b5"]),
    "C": ("File locks", ["c1", "c2", "c3"]),
    "D": ("Médula + Jev", ["d2", "d3", "d4"]),
    "E": ("Médula + Haiku", ["e1", "e2", "e3"]),
    "F": ("Médula + Sonnet", ["f1"]),
}


def fuente(nombre: str, tam: int, indice: int = 0) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(f"/System/Library/Fonts/{nombre}", tam, index=indice)


def resultados() -> None:
    filas = {f["run_id"]: f for f in csv.DictReader((RAIZ / "results" / "summary.csv").open(encoding="utf-8"))}
    media = lambda runs, col: statistics.mean(float(filas[r][col]) for r in runs)  # noqa: E731

    img = Image.new("RGB", (ANCHO, ALTO), FONDO)
    d = ImageDraw.Draw(img)
    titulo, sub, eje = fuente("Helvetica.ttc", 40, 1), fuente("Helvetica.ttc", 22), fuente("Helvetica.ttc", 18)
    valor, etiq, nota = fuente("Helvetica.ttc", 30, 1), fuente("Helvetica.ttc", 20, 1), fuente("Helvetica.ttc", 17)
    d.text((70, 50), "Acceptance tests passing, out of 37", font=titulo, fill=TEXTO)
    d.text((70, 104), "Six tasks, two hidden semantic conflicts that git merges cleanly. "
                      "Average per mode, v0.1.0 runs.", font=sub, fill=TENUE)

    x0, x1, y0, y1 = 110, ANCHO - 50, 610, 200  # y0 = 0 tests, y1 = 40 tests
    escala = lambda v: y0 - (y0 - y1) * v / 40  # noqa: E731
    for v in range(0, 41, 10):
        d.line((x0, escala(v), x1, escala(v)), fill=REJILLA, width=1)
        d.text((x0 - 14, escala(v)), str(v), font=eje, fill=TENUE, anchor="rm")
    paso = (x1 - x0) / len(MODOS)
    for i, (modo, (nombre, runs)) in enumerate(MODOS.items()):
        verdes = media(runs, "tests_verdes")
        cx, ancho = x0 + paso * (i + 0.5), paso * 0.52
        color = BASE if modo in "AB" else ACENTO
        d.rounded_rectangle((cx - ancho / 2, escala(verdes), cx + ancho / 2, y0), radius=4, fill=color,
                            corners=(True, True, False, False))
        d.text((cx, escala(verdes) - 10), f"{verdes:.0f}", font=valor, fill=TEXTO, anchor="ms")
        d.text((cx, y0 + 26), nombre, font=etiq, fill=TEXTO, anchor="mm")
        if modo in "AB":
            lineas = ["broken contract", "not detected"]
        else:
            detect = media(runs, "conflictos_detectados")
            bloq = media(runs, "bloqueos_innecesarios")
            lineas = [f"{detect:.1f} of 2 conflicts caught".replace(".0 ", " "),
                      f"{bloq:.1f} needless block{'' if bloq == 1 else 's'}".replace(".0 ", " ")]
        for j, linea in enumerate(lineas):
            d.text((cx, y0 + 56 + j * 24), linea, font=nota, fill=TENUE, anchor="mm")
    d.text((70, ALTO - 36), "github.com/JoaquinRuiz/medula · results/summary.csv", font=nota, fill=TENUE)
    img.save(SALIDA / "results.png")


def htop() -> None:
    sys.path.insert(0, str(RAIZ / "medula" / "src"))
    from rich.color import ColorType
    from rich.console import Console
    from rich.terminal_theme import MONOKAI

    from medula import htop as h

    db = RAIZ / "results" / "runs" / "d2" / "medula.db"
    ultima = sqlite3.connect(db).execute("SELECT MAX(ts) FROM decisiones").fetchone()[0]
    h.time.time = lambda: ultima  # la hora de la cabecera: la del final de la ejecución, no la de ahora

    columnas, tam = 150, 15
    consola = Console(width=columnas, color_system="truecolor", force_terminal=True, record=False)
    lineas = consola.render_lines(h.pantalla(db, None), consola.options.update(width=columnas), pad=True)
    normal, negrita = fuente("Menlo.ttc", tam), fuente("Menlo.ttc", tam, 1)
    celda, alto_linea, margen = normal.getlength("M"), tam + 6, 24
    fondo = MONOKAI.background_color
    img = Image.new("RGB", (int(celda * columnas + 2 * margen), alto_linea * len(lineas) + 2 * margen), tuple(fondo))
    d = ImageDraw.Draw(img)
    for n, linea in enumerate(lineas):
        x = margen
        for seg in linea:
            estilo = seg.style
            color = MONOKAI.foreground_color
            if estilo and estilo.color and estilo.color.type != ColorType.DEFAULT:
                color = estilo.color.get_truecolor(MONOKAI)
            rgb = tuple(color)
            if estilo and estilo.dim:
                rgb = tuple(int(c * 0.55 + b * 0.45) for c, b in zip(rgb, fondo))
            d.text((x, margen + n * alto_linea), seg.text, font=negrita if estilo and estilo.bold else normal, fill=rgb)
            x += celda * len(seg.text)
    # La galería pide 1270x760: se escala al ancho y se centra sobre el mismo fondo.
    img.thumbnail((ANCHO - 40, ALTO - 40))
    lienzo = Image.new("RGB", (ANCHO, ALTO), tuple(fondo))
    lienzo.paste(img, ((ANCHO - img.width) // 2, (ALTO - img.height) // 2))
    lienzo.save(SALIDA / "htop.png")


def miniatura() -> None:
    lado = 240
    img = Image.new("RGB", (lado, lado), (22, 24, 29))
    d = ImageDraw.Draw(img)
    for i, color in enumerate(((190, 140, 230), (110, 170, 235))):  # dos agentes, los colores de T1 y T2 en el GIF
        d.rounded_rectangle((48, 70 + i * 34, 192, 86 + i * 34), radius=8, fill=color)
    d.text((lado // 2, 178), "médula", font=fuente("Menlo.ttc", 36, 1), fill=(220, 223, 228), anchor="mm")
    img.save(SALIDA / "thumbnail.png")


if __name__ == "__main__":
    SALIDA.mkdir(parents=True, exist_ok=True)
    resultados()
    htop()
    miniatura()
    print(f"{SALIDA.relative_to(RAIZ)}: results.png, htop.png, thumbnail.png")
