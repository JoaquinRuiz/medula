"""Línea de órdenes: `medula init`, `medula servir` y `medula htop`."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .config import CADENAS, Config


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="medula", description="Médula: kernel de coordinación de agentes")
    sub = p.add_subparsers(dest="orden", required=True)

    i = sub.add_parser("init", help="instalar Médula en un repositorio para sus sesiones de Claude Code")
    i.add_argument("--raiz", type=Path, default=Path.cwd(), help="raíz del repositorio (por defecto, el actual)")
    i.add_argument("--puerto", type=int, default=8787)
    i.add_argument("--espera-max", type=float, default=60.0, help="la misma que se pase a `medula servir`")
    i.add_argument("--quitar", action="store_true", help="deshacer la instalación")

    s = sub.add_parser("servir", help="arrancar el servidor")
    s.add_argument("--db", type=Path, help="base de datos (por defecto, .medula/medula.db en --raiz)")
    s.add_argument("--decisor", choices=list(CADENAS),
                   help="por defecto, jev si hay OPENROUTER_API_KEY y, si no, locks (sin modelo ni coste)")
    s.add_argument("--raiz", type=Path, default=Path.cwd(),
                   help="directorio de trabajo de los agentes (por defecto, el actual)")
    s.add_argument("--tareas", type=Path, help="carpeta con TN.md")
    s.add_argument("--plan", type=Path, help="plan.yaml con el grafo de tareas")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--puerto", type=int, default=8787)
    s.add_argument("--pregunta", choices=["choca", "direccional"], default="choca", help="pregunta de Jev")
    s.add_argument("--regla-simbolos", action="store_true", help="regla de símbolos compartidos antes de Jev")
    s.add_argument("--umbral-bajo", type=float, default=0.2)
    s.add_argument("--umbral-alto", type=float, default=0.8)
    s.add_argument("--umbral-aviso", type=float, default=0.5)
    s.add_argument("--espera-max", type=float, default=60.0)
    s.add_argument("--coste-sonnet", type=float, help="coste medio por decisión de Sonnet, para el htop")
    s.add_argument("--duplicar-haiku", type=float, default=8.0,
                   help="segundos sin respuesta de Haiku tras los que se lanza una petición duplicada (0: nunca)")

    h = sub.add_parser("htop", help="interfaz de terminal sobre el SQLite")
    h.add_argument("--db", type=Path, default=Path(".medula") / "medula.db",
                   help="por defecto, .medula/medula.db en la carpeta actual")
    h.add_argument("--coste-sonnet", type=float, help="coste medio por decisión de Sonnet")
    h.add_argument("--una-vez", action="store_true", help="pintar una vez y salir")
    h.add_argument("--log", type=Path, help="log de la ejecución: se muestran sus últimas líneas")
    h.add_argument("--mientras-pid", type=int, help="salir cuando termine este proceso")

    a = p.parse_args(argv)
    if a.orden == "init":
        from .instalar import instalar, quitar

        hecho = quitar(a.raiz) if a.quitar else instalar(a.raiz, a.puerto, a.espera_max)
        for h in hecho:
            print(f"  · {h}")
        if not a.quitar:
            print(f"\nMédula instalada en {a.raiz.resolve()}. Ahora, en esa carpeta:\n"
                  f"  medula servir{' --puerto ' + str(a.puerto) if a.puerto != 8787 else ''}"
                  f"{' --espera-max ' + str(a.espera_max) if a.espera_max != 60.0 else ''}\n"
                  "y abre tus sesiones de Claude Code en el repositorio. Mientras el servidor no esté en marcha,\n"
                  "el hook bloquea las escrituras de los agentes (`medula init --quitar` lo desinstala).")
        return 0
    if a.orden == "servir":
        import uvicorn

        from . import plan
        from .servidor import crear_app

        import os

        decisor = a.decisor or ("jev" if os.environ.get("OPENROUTER_API_KEY") else "locks")
        if not a.decisor:
            print(f"Médula: decisor {decisor}" + ("" if decisor == "jev" else
                  " (sin OPENROUTER_API_KEY: locks por fichero, sin modelo; con la clave, Jev)"), file=sys.stderr)
        db = a.db or a.raiz / ".medula" / "medula.db"
        db.parent.mkdir(parents=True, exist_ok=True)
        config = Config(db=db, decisor=decisor, raiz=a.raiz, tareas_dir=a.tareas, plan=plan.cargar(a.plan),
                        pregunta=a.pregunta, regla_simbolos=a.regla_simbolos,
                        umbral_bajo=a.umbral_bajo, umbral_alto=a.umbral_alto, umbral_aviso=a.umbral_aviso,
                        espera_max=a.espera_max, coste_sonnet_por_decision=a.coste_sonnet,
                        duplicar_tras={"haiku": a.duplicar_haiku or None})
        if config.decisor != "locks" and not config.openrouter_key:
            print("Falta OPENROUTER_API_KEY (usa uv run --env-file .env ...)", file=sys.stderr)
            return 2
        uvicorn.run(crear_app(config), host=a.host, port=a.puerto, log_level="warning")
        return 0
    from .htop import ejecutar

    return ejecutar(a.db, a.coste_sonnet, a.una_vez, a.log, a.mientras_pid)


if __name__ == "__main__":
    sys.exit(main())
