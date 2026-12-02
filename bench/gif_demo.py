# /// script
# requires-python = ">=3.11"
# dependencies = ["pillow>=10"]
# ///
"""GIF de demostración (docs/demo.gif): el conflicto T1-T2 de la ejecución d2, repetido desde su medula.db.

Todo lo que sale en pantalla son datos de results/runs/d2: horas, decisores, probabilidades, latencias, costes,
el motivo del camino lento (traducido al inglés) y el resultado de los tests. Nada se vuelve a ejecutar.

    uv run bench/gif_demo.py
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

RAIZ = Path(__file__).resolve().parents[1]
DB = RAIZ / "results" / "runs" / "d2" / "medula.db"
SALIDA = RAIZ / "docs" / "demo.gif"

ANCHO, ALTO, MARGEN, LINEA = 1200, 640, 36, 30
FONDO, TEXTO, TENUE = (22, 24, 29), (220, 223, 228), (120, 126, 138)
VERDE, ROJO, AMARILLO, AZUL, MORADO = (120, 200, 120), (235, 105, 100), (230, 190, 90), (110, 170, 235), (190, 140, 230)
FUENTE = ImageFont.truetype("/System/Library/Fonts/Menlo.ttc", 19)
NEGRITA = ImageFont.truetype("/System/Library/Fonts/Menlo.ttc", 19, index=1)
TITULO = ImageFont.truetype("/System/Library/Fonts/Menlo.ttc", 30, index=1)


def decision(id_: int) -> dict:
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return dict(c.execute("SELECT *, time(ts, 'unixepoch', 'localtime') AS hora FROM decisiones WHERE id = ?",
                          (id_,)).fetchone())


def lienzo(pie: str = "replay of recorded run d2 · results/runs/d2/medula.db") -> tuple[Image.Image, ImageDraw.ImageDraw]:
    img = Image.new("RGB", (ANCHO, ALTO), FONDO)
    d = ImageDraw.Draw(img)
    for i, color in enumerate(((237, 106, 94), (245, 191, 79), (98, 197, 84))):
        d.ellipse((MARGEN + i * 26, 18, MARGEN + i * 26 + 14, 32), fill=color)
    d.text((ANCHO // 2, 25), "médula · two Claude Code agents, one repository", font=FUENTE, fill=TENUE, anchor="mm")
    d.text((MARGEN, ALTO - 34), pie, font=FUENTE, fill=TENUE)
    return img, d


def pintar(lineas: list[tuple[str, tuple, ImageFont.FreeTypeFont]], pie: str | None = None) -> Image.Image:
    img, d = lienzo(pie) if pie else lienzo()
    y = 70
    for texto, color, fuente in lineas:
        d.text((MARGEN, y), texto, font=fuente, fill=color)
        y += LINEA
    return img


def main() -> None:
    t2, lento, t1, aviso, t2_ok = (decision(i) for i in (10, 15, 23, 28, 85))
    # Lo que se cita sale de la base: el docstring nuevo de auth.py y el aviso que recibió A2.
    assert "login con usuario, contraseña y OTP" in json.loads(t1["accion"])["cambio"]
    assert aviso["veredicto"] == "avisar:A2"
    p = t2["p_choca"]
    motivo = json.loads(lento["respuesta"])["salida"]
    assert motivo == "esperar" and t2_ok["veredicto"] == "conceder" and "otp" in json.loads(t2_ok["accion"])["cambio"]
    evaluacion = json.loads((RAIZ / "results/runs/d2/evaluation.json").read_text())["total"]

    T, N = TEXTO, FUENTE
    escenas: list[tuple[list, int]] = []

    portada, d = lienzo("")
    d.text((ANCHO // 2, 230), "Two coding agents. One repository.", font=TITULO, fill=TEXTO, anchor="mm")
    d.text((ANCHO // 2, 290), "Git merges their work cleanly, and the result is broken.", font=FUENTE, fill=TENUE, anchor="mm")
    d.text((ANCHO // 2, 330), "Médula catches it before the code is written.", font=FUENTE, fill=VERDE, anchor="mm")
    escenas.append(([portada], 2600))

    base = [
        ("T1 · add a second factor (OTP): login() will require otp", MORADO, NEGRITA),
        ("T2 · new GET /export, authenticating with login(username, password)", AZUL, NEGRITA),
        ("", T, N),
    ]
    paso1 = base + [
        (f"{t2['hora']}  T2 wants to Write app/routes_export.py", T, N),
        ("          login(credentials.username, credentials.password)", AMARILLO, N),
        ("", T, N),
        (f"          fast decider · Jev · p(collision) = {p:.2f} · {t2['latencia_ms']:.0f} ms · ${t2['coste_usd']:.5f}", T, N),
        ("          → not sure: escalate to the slow path", TENUE, N),
    ]
    escenas.append(([pintar(base), pintar(paso1[:5]), pintar(paso1)], 1700))
    paso2 = paso1 + [
        ("", T, N),
        (f"{lento['hora']}  slow path · Sonnet · {lento['latencia_ms'] / 1000:.1f} s → T2 WAITS for T1", ROJO, NEGRITA),
        ("          \"A2 calls login(username, password) directly; A1 is about to make", T, N),
        ("           otp required, so A2's call would break and have to be redone.\"", T, N),
    ]
    escenas.append(([pintar(paso2)], 4200))
    paso3 = base + [
        (f"{t1['hora']}  T1 edits app/auth.py: \"login with user, password and OTP\"", MORADO, N),
        (f"{aviso['hora']}  Médula → T2's mailbox (p = {aviso['p_choca']:.2f}): \"A1 just edited app/auth.py.", TENUE, N),
        ("          It may affect your plan: check whether you need to adapt.\"", TENUE, N),
        ("", T, N),
        (f"{t2_ok['hora']}  T2 writes app/routes_export.py again, now with the OTP:", T, N),
        ("          login(credentials.username, credentials.password, otp)", VERDE, N),
    ]
    escenas.append(([pintar(paso3[:5]), pintar(paso3)], 3000))
    final = base + [
        ("Acceptance tests on the final state", T, NEGRITA),
        ("", T, N),
        (f"  Médula (mode D, run d2)     {evaluacion['passed']} green / {evaluacion['failed']} red", VERDE, N),
        ("  git branches + merge (b1)   31 green / 6 red   ← no conflict between T1 and T2", ROJO, N),
        ("", T, N),
        ("github.com/JoaquinRuiz/medula · medula init in any repository", AZUL, N),
    ]
    escenas.append(([pintar(final, "recorded runs d2 and b1 · results/runs/")], 4500))

    fotogramas, duraciones = [], []
    for imgs, ms in escenas:
        for i, img in enumerate(imgs):
            fotogramas.append(img)
            duraciones.append(ms if i == len(imgs) - 1 else 1100)
    SALIDA.parent.mkdir(exist_ok=True)
    fotogramas[0].save(SALIDA, save_all=True, append_images=fotogramas[1:], duration=duraciones, loop=0,
                       optimize=True)
    print(f"{SALIDA.relative_to(RAIZ)}: {len(fotogramas)} fotogramas, {sum(duraciones) / 1000:.0f} s, "
          f"{SALIDA.stat().st_size // 1024} KiB")


if __name__ == "__main__":
    main()
