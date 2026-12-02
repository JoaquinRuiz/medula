"""Línea de órdenes: `medula init`, `medula servir` y `medula htop`."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .config import CADENAS, Config


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="medula", description="Médula: coordination kernel for parallel coding agents")
    sub = p.add_subparsers(dest="orden", required=True)

    i = sub.add_parser("init", help="install Médula in a repository for its Claude Code sessions")
    i.add_argument("--raiz", type=Path, default=Path.cwd(), help="repository root (default: the current directory)")
    i.add_argument("--puerto", type=int, default=8787)
    i.add_argument("--espera-max", type=float, default=60.0, help="the same value you pass to `medula servir`")
    i.add_argument("--quitar", action="store_true", help="undo the installation")

    s = sub.add_parser("servir", help="start the server")
    s.add_argument("--db", type=Path, help="database (default: .medula/medula.db under --raiz)")
    s.add_argument("--decisor", choices=list(CADENAS),
                   help="default: jev if OPENROUTER_API_KEY is set, otherwise locks (no model, no cost)")
    s.add_argument("--raiz", type=Path, default=Path.cwd(),
                   help="the agents' working directory (default: the current directory)")
    s.add_argument("--tareas", type=Path, help="folder with the TN.md task files")
    s.add_argument("--plan", type=Path, help="plan.yaml with the task graph")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--puerto", type=int, default=8787)
    s.add_argument("--pregunta", choices=["choca", "direccional"], default="choca", help="question asked to Jev")
    s.add_argument("--regla-simbolos", action="store_true", help="shared-symbols rule before Jev")
    s.add_argument("--umbral-bajo", type=float, default=0.2)
    s.add_argument("--umbral-alto", type=float, default=0.8)
    s.add_argument("--umbral-aviso", type=float, default=0.5)
    s.add_argument("--espera-max", type=float, default=60.0)
    s.add_argument("--coste-sonnet", type=float, help="average Sonnet cost per decision, for the htop")
    s.add_argument("--duplicar-haiku", type=float, default=8.0,
                   help="seconds without a Haiku answer before a duplicate request is sent (0: never)")

    h = sub.add_parser("htop", help="terminal view of the SQLite database")
    h.add_argument("--db", type=Path, default=Path(".medula") / "medula.db",
                   help="default: .medula/medula.db in the current directory")
    h.add_argument("--coste-sonnet", type=float, help="average Sonnet cost per decision")
    h.add_argument("--una-vez", action="store_true", help="draw once and exit")
    h.add_argument("--log", type=Path, help="run log: its last lines are shown")
    h.add_argument("--mientras-pid", type=int, help="exit when this process ends")

    a = p.parse_args(argv)
    if a.orden == "init":
        from .instalar import instalar, quitar

        hecho = quitar(a.raiz) if a.quitar else instalar(a.raiz, a.puerto, a.espera_max)
        for h in hecho:
            print(f"  · {h}")
        if not a.quitar:
            print(f"\nMédula installed in {a.raiz.resolve()}. Now, in that folder:\n"
                  f"  medula servir{' --puerto ' + str(a.puerto) if a.puerto != 8787 else ''}"
                  f"{' --espera-max ' + str(a.espera_max) if a.espera_max != 60.0 else ''}\n"
                  "and open your Claude Code sessions in the repository. While the server is not running,\n"
                  "the hook blocks the agents' writes (`medula init --quitar` uninstalls it).")
        return 0
    if a.orden == "servir":
        import uvicorn

        from . import plan
        from .servidor import crear_app

        import os

        decisor = a.decisor or ("jev" if os.environ.get("OPENROUTER_API_KEY") else "locks")
        if not a.decisor:
            print(f"Médula: decider {decisor}" + ("" if decisor == "jev" else
                  " (no OPENROUTER_API_KEY: per-file locks, no model; with the key, Jev)"), file=sys.stderr)
        db = a.db or a.raiz / ".medula" / "medula.db"
        db.parent.mkdir(parents=True, exist_ok=True)
        config = Config(db=db, decisor=decisor, raiz=a.raiz, tareas_dir=a.tareas, plan=plan.cargar(a.plan),
                        pregunta=a.pregunta, regla_simbolos=a.regla_simbolos,
                        umbral_bajo=a.umbral_bajo, umbral_alto=a.umbral_alto, umbral_aviso=a.umbral_aviso,
                        espera_max=a.espera_max, coste_sonnet_por_decision=a.coste_sonnet,
                        duplicar_tras={"haiku": a.duplicar_haiku or None})
        if config.decisor != "locks" and not config.openrouter_key:
            print("OPENROUTER_API_KEY is missing (use uv run --env-file .env ...)", file=sys.stderr)
            return 2
        uvicorn.run(crear_app(config), host=a.host, port=a.puerto, log_level="warning")
        return 0
    from .htop import ejecutar

    return ejecutar(a.db, a.coste_sonnet, a.una_vez, a.log, a.mientras_pid)


if __name__ == "__main__":
    sys.exit(main())
