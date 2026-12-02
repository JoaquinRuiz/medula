# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6"]
# ///
"""Parejas de calibración sacadas de las ejecuciones reales (issue #2).

Cada decisión de un decisor con modelo (jev, haiku, sonnet) guarda en medula.db el estado que se le envió: la
acción del solicitante y, por cada otro agente, su tarea, los ficheros que tiene y su intención. Cada (decisión,
otro agente) es una pareja con el mismo formato que calibration/candidatas.yaml, pero con estados reales: tareas
largas, varios ficheros, comandos de Bash.

Escribe dos ficheros:
  calibration/reales/candidatas.yaml  las parejas, a ciegas (sin lo que dijo el decisor): es lo que se etiqueta.
  calibration/reales/origen.yaml      de dónde sale cada una: ejecución, decisión, decisor, p, umbrales y estrato.
                                      No lo mires antes de etiquetar.

La muestra es estratificada por decisor y por lo que dijo con los umbrales de su ejecución (no choca / incierta /
choca), sin parejas repetidas. La partición separa ejecuciones enteras: «ajuste» para fijar umbrales y
«validacion» para medirlos con parejas que no se usaron al fijarlos.

    uv run bench/extraer_parejas_reales.py [--por-decisor 30] [--semilla 1]
"""
from __future__ import annotations

import argparse
import json
import random
import sqlite3
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parents[1]
RUNS = RAIZ / "results" / "runs"
DESTINO = RAIZ / "calibration" / "reales"
# Ejecuciones enteras para validar, una o dos por modo; el resto, para ajustar.
VALIDACION = {"d3", "d4", "e2", "e3", "f3"}
# Por cada decisor: cuántas de cada estrato (incierta / no choca / choca), en proporción.
REPARTO = {"incierta": 0.4, "no_choca": 0.3, "choca": 0.3}
# La demo fuerza una espera a propósito: no es un estado normal de una ejecución.
EXCLUIDAS = {"e08-demo"}


def _umbrales(run: Path) -> tuple[float, float]:
    r = json.loads((run / "run.json").read_text(encoding="utf-8"))
    return float(r.get("umbral_bajo", 0.2)), float(r.get("umbral_alto", 0.8))


def _estrato(p: float, bajo: float, alto: float) -> str:
    return "no_choca" if p < bajo else "choca" if p > alto else "incierta"


def candidatas() -> list[dict]:
    salida, vistas = [], set()
    for run in sorted(p for p in RUNS.iterdir() if (p / "medula.db").exists() and p.name not in EXCLUIDAS):
        bajo, alto = _umbrales(run)
        c = sqlite3.connect(run / "medula.db")
        filas = c.execute("SELECT id, decisor, estado_enviado, respuesta FROM decisiones WHERE tipo = 'acquire' "
                          "AND decisor IN ('jev', 'haiku', 'sonnet') AND estado_enviado IS NOT NULL ORDER BY id")
        for id_, decisor, est, resp in filas:
            estado = json.loads(est)
            veredictos = (json.loads(resp or "{}").get("veredictos")) or {}
            sol = estado["solicitante"]
            for otro in estado.get("otros_agentes", []):
                p = (veredictos.get(otro["agente"]) or {}).get("p")
                if p is None:
                    continue
                clave = (sol["tarea"][:3], json.dumps(sol["accion"], sort_keys=True), otro["tarea"][:3],
                         tuple(otro.get("tiene") or []), otro.get("intencion"))
                if clave in vistas:  # la misma acción frente al mismo estado del otro: ya está
                    continue
                vistas.add(clave)
                salida.append({"run": run.name, "decision": id_, "decisor": decisor, "p": round(p, 4),
                               "umbral_bajo": bajo, "umbral_alto": alto, "estrato": _estrato(p, bajo, alto),
                               "particion": "validacion" if run.name in VALIDACION else "ajuste",
                               "solicitante": sol, "otro": otro})
    return salida


def muestra(todas: list[dict], por_decisor: int, semilla: int) -> list[dict]:
    azar = random.Random(semilla)
    elegidas = []
    for decisor in ("jev", "haiku", "sonnet"):
        grupos = {e: [c for c in todas if c["decisor"] == decisor and c["estrato"] == e] for e in REPARTO}
        for g in grupos.values():
            azar.shuffle(g)
        cupo = {e: min(round(por_decisor * peso), len(grupos[e])) for e, peso in REPARTO.items()}
        # Lo que no llega un estrato (sonnet, con 0,55/0,55, casi no tiene banda incierta) se reparte entre los otros.
        while sum(cupo.values()) < por_decisor and any(cupo[e] < len(grupos[e]) for e in REPARTO):
            e = min((e for e in REPARTO if cupo[e] < len(grupos[e])), key=lambda e: cupo[e])
            cupo[e] += 1
        for e in REPARTO:
            elegidas += grupos[e][:cupo[e]]
    azar.shuffle(elegidas)  # que el orden de etiquetado no delate el estrato
    return elegidas


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--por-decisor", type=int, default=30)
    ap.add_argument("--semilla", type=int, default=1)
    a = ap.parse_args()
    todas = candidatas()
    elegidas = muestra(todas, a.por_decisor, a.semilla)
    pares, origen = [], {}
    for i, c in enumerate(elegidas, 1):
        id_ = f"R{i:03d}"
        pares.append({"id": id_, "particion": c["particion"], "solicitante": c["solicitante"], "otro": c["otro"]})
        origen[id_] = {k: c[k] for k in ("run", "decision", "decisor", "p", "umbral_bajo", "umbral_alto", "estrato")}
    DESTINO.mkdir(parents=True, exist_ok=True)
    cabecera = ("# Parejas reales del set de calibración (issue #2), sacadas por bench/extraer_parejas_reales.py.\n"
                "# Mismo formato que calibration/candidatas.yaml. Sin propuesta: se etiquetan a ciegas.\n")
    (DESTINO / "candidatas.yaml").write_text(cabecera + yaml.safe_dump(
        {"version": 1, "pares": pares}, allow_unicode=True, sort_keys=False, width=120), encoding="utf-8")
    (DESTINO / "origen.yaml").write_text(
        "# De dónde sale cada pareja real y qué dijo el decisor. No lo mires antes de etiquetar.\n"
        + yaml.safe_dump({"origen": origen}, allow_unicode=True, sort_keys=False), encoding="utf-8")
    print(f"{len(todas)} parejas distintas en las ejecuciones; muestra de {len(pares)} en {DESTINO}")
    for decisor in ("jev", "haiku", "sonnet"):
        de = [c for c in elegidas if c["decisor"] == decisor]
        print(f"  {decisor}: " + ", ".join(f"{e} {sum(c['estrato'] == e for c in de)}" for e in REPARTO)
              + f" · validación {sum(c['particion'] == 'validacion' for c in de)}")


if __name__ == "__main__":
    main()
