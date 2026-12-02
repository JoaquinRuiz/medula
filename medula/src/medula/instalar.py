"""`medula init`: instala Médula en un repositorio para las sesiones de Claude Code que se abran en él.

- Copia el hook a `.medula/medula-hook.sh`.
- Añade a `.claude/settings.json` del repositorio los hooks PreToolUse, PostToolUse y SessionEnd, y en `env` la URL
  del servidor y el plazo del hook. Lo que ya hubiera en el fichero se conserva.
- Añade `.medula/` al `.gitignore` (ahí van el hook y la base de datos).

`medula init --quitar` deshace lo anterior: quita solo las entradas de Médula.
"""
from __future__ import annotations

import json
import shutil
import stat
from importlib import resources
from pathlib import Path

CARPETA = ".medula"
HOOK = "medula-hook.sh"
EVENTOS = {  # evento de Claude Code -> (modo del hook, matcher, timeout en s)
    "PreToolUse": ("pre", "Edit|Write|Bash", None),
    "PostToolUse": ("post", "Edit|Write|Bash", 60),
    "SessionEnd": ("fin", None, 15),
}
VARIABLES = ("MEDULA_URL", "MEDULA_HOOK_TIMEOUT")


def _es_de_medula(grupo: dict) -> bool:
    return any(HOOK in str(h.get("command", "")) for h in grupo.get("hooks") or [])


def _leer(f: Path) -> dict:
    if not f.exists() or not f.read_text(encoding="utf-8").strip():
        return {}
    return json.loads(f.read_text(encoding="utf-8"))


def _escribir(f: Path, datos: dict) -> None:
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(datos, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _sin_medula(ajustes: dict) -> dict:
    hooks = ajustes.get("hooks") or {}
    for evento in list(hooks):
        hooks[evento] = [g for g in hooks[evento] if not _es_de_medula(g)]
        if not hooks[evento]:
            del hooks[evento]
    if "hooks" in ajustes and not hooks:
        del ajustes["hooks"]
    env = ajustes.get("env") or {}
    for v in VARIABLES:
        env.pop(v, None)
    if "env" in ajustes and not env:
        del ajustes["env"]
    return ajustes


def instalar(raiz: Path, puerto: int = 8787, espera_max: float = 60.0) -> list[str]:
    """Instala Médula en `raiz`. Es idempotente: volver a ejecutarlo deja una sola copia de cada entrada."""
    raiz = raiz.resolve()
    hecho = []
    carpeta = raiz / CARPETA
    carpeta.mkdir(exist_ok=True)
    destino = carpeta / HOOK
    with resources.as_file(resources.files("medula") / HOOK) as origen:
        shutil.copyfile(origen, destino)
    destino.chmod(destino.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    hecho.append(f"hook en {CARPETA}/{HOOK}")

    f = raiz / ".claude" / "settings.json"
    ajustes = _sin_medula(_leer(f))
    plazo = int(espera_max) + 100  # lo que Médula puede tener esperando a un agente, más margen para decidir
    ajustes.setdefault("env", {}).update({"MEDULA_URL": f"http://127.0.0.1:{puerto}",
                                          "MEDULA_HOOK_TIMEOUT": str(plazo)})
    hooks = ajustes.setdefault("hooks", {})
    for evento, (modo, matcher, timeout) in EVENTOS.items():
        h = {"type": "command", "command": f'"$CLAUDE_PROJECT_DIR"/{CARPETA}/{HOOK} {modo}',
             "timeout": timeout or plazo + 20}
        grupo = {"matcher": matcher, "hooks": [h]} if matcher else {"hooks": [h]}
        hooks.setdefault(evento, []).append(grupo)
    _escribir(f, ajustes)
    hecho.append("hooks y entorno en .claude/settings.json")

    gi = raiz / ".gitignore"
    lineas = gi.read_text(encoding="utf-8").splitlines() if gi.exists() else []
    if f"{CARPETA}/" not in lineas and CARPETA not in lineas:
        gi.write_text("\n".join(lineas + [f"{CARPETA}/"]) + "\n", encoding="utf-8")
        hecho.append(f"{CARPETA}/ en .gitignore")
    return hecho


def quitar(raiz: Path) -> list[str]:
    raiz = raiz.resolve()
    hecho = []
    f = raiz / ".claude" / "settings.json"
    if f.exists():
        ajustes = _sin_medula(_leer(f))
        if ajustes:
            _escribir(f, ajustes)
        else:
            f.unlink()
        hecho.append("entradas de Médula quitadas de .claude/settings.json")
    hook = raiz / CARPETA / HOOK
    if hook.exists():
        hook.unlink()
        hecho.append(f"{CARPETA}/{HOOK} borrado (la base de datos, si la hay, se queda en {CARPETA}/)")
    for carpeta in (raiz / ".claude", raiz / CARPETA):  # vacías, ya no pintan nada
        if carpeta.is_dir() and not any(carpeta.iterdir()):
            carpeta.rmdir()
    return hecho
