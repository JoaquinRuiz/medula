"""La intención la construye Médula: la tarea asignada más lo que va a hacer la herramienta."""
from __future__ import annotations

import difflib
import re
import shlex
from dataclasses import dataclass
from pathlib import Path

MAX_TAREA = 600
MAX_CAMBIO = 1500
MAX_COMANDO = 300
MAX_ESTADO = 60_000  # caracteres; deja margen dentro de los 32k tokens de Jev


def _recortar(texto: str, n: int) -> str:
    texto = texto or ""
    return texto if len(texto) <= n else texto[: n - 1] + "…"


def resumen_tarea(tareas_dir: Path | None, tarea: str | None) -> str:
    """Título, objetivo y alcance de tasks/TN.md, recortados."""
    if not tarea:
        return ""
    if not tareas_dir or not (tareas_dir / f"{tarea}.md").exists():
        return tarea
    lineas = (tareas_dir / f"{tarea}.md").read_text(encoding="utf-8").splitlines()
    titulo = lineas[0].lstrip("# ").strip() if lineas else tarea
    partes, seccion = [], None
    for linea in lineas[1:]:
        if linea.startswith("## "):
            seccion = linea[3:].strip().lower()
            continue
        if seccion in ("objetivo", "alcance") and linea.strip():
            partes.append(linea.strip())
    return _recortar(titulo + ". " + " ".join(partes), MAX_TAREA)


MAX_CRITERIOS = 1500


def criterios_tarea(tareas_dir: Path | None, tarea: str | None) -> str:
    """La sección «Criterios de aceptación» de tasks/TN.md (para el camino lento)."""
    if not tarea or not tareas_dir or not (tareas_dir / f"{tarea}.md").exists():
        return ""
    lineas, dentro, salida = (tareas_dir / f"{tarea}.md").read_text(encoding="utf-8").splitlines(), False, []
    for linea in lineas:
        if linea.startswith("## "):
            dentro = linea[3:].strip().lower().startswith("criterios de aceptación")
            continue
        if dentro and linea.strip():
            salida.append(linea.strip())
    return _recortar("\n".join(salida), MAX_CRITERIOS)


# --- Bash de solo lectura -------------------------------------------------------

_LECTURA = {"ls", "cat", "head", "tail", "grep", "rg", "wc", "pwd", "echo", "which", "tree", "file", "stat", "cd",
            "true", "sleep", "diff", "less", "sort", "uniq", "cut", "jq"}
_GIT_LECTURA = {"status", "diff", "log", "show", "branch", "rev-parse", "ls-files", "blame"}
# Opciones globales de git que llevan valor: `git -C <ruta> status` no es el subcomando «<ruta>».
_GIT_GLOBALES_CON_VALOR = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path"}
# git branch: estas opciones cambian ramas; el resto de usos sin nombres de rama solo listan.
_GIT_BRANCH_ESCRIBE = {"-d", "-D", "--delete", "-m", "-M", "--move", "-c", "-C", "--copy", "-f", "--force",
                       "-u", "--set-upstream-to", "--unset-upstream", "--edit-description", "-t", "--track"}
_GIT_BRANCH_LISTA = {"--list", "-l", "-a", "--all", "-r", "--remotes"}  # con estas, los nombres son patrones


def _subcomando_git(args: list[str]) -> tuple[str, list[str]]:
    """(subcomando, argumentos que le siguen), saltando las opciones globales de git."""
    i = 0
    while i < len(args):
        t = args[i]
        if t in _GIT_GLOBALES_CON_VALOR:
            i += 2
            continue
        if t.startswith("-"):
            i += 1
            continue
        return t, args[i + 1:]
    return "", []


def _git_lectura(args: list[str]) -> bool:
    sub, resto = _subcomando_git(args)
    if sub == "stash" and resto[:1] and resto[0] in ("list", "show"):
        return not any(t == "--output" or t.startswith("--output=") for t in resto)
    if sub not in _GIT_LECTURA:
        return False
    if any(t == "--output" or t.startswith("--output=") for t in resto):  # git diff/log/show --output=f escribe
        return False
    if sub == "branch":
        opciones = {t.split("=")[0] for t in resto if t.startswith("-")}
        nombres = [t for t in resto if not t.startswith("-")]
        if opciones & _GIT_BRANCH_ESCRIBE:
            return False
        # `git branch nueva` crea una rama; con --list, -a o -r los nombres solo son patrones de listado.
        return not nombres or bool(opciones & _GIT_BRANCH_LISTA)
    return True


def _segmento_lectura(tokens: list[str]) -> bool:
    if not tokens:
        return True
    cmd, resto = tokens[0], tokens[1:]
    if cmd == "sort" and any(t.startswith("--output") or (t[:1] == "-" and t[1:2] != "-" and "o" in t[1:])
                             for t in resto):
        return False  # sort -o escribe el fichero de salida (también agrupada: -no salida); -o es su única opción con «o»
    if cmd == "tree" and "-o" in resto:
        return False  # tree -o escribe el fichero de salida
    if cmd == "uniq" and len([t for t in resto if not t.startswith("-")]) >= 2:
        return False  # uniq entrada salida escribe en salida
    if cmd in _LECTURA:
        return True
    if cmd == "find":
        if any(t in ("-delete", "-fprint", "-fprintf", "-fls") for t in resto):
            return False
        # -exec/-execdir/-ok: lectura si lo que ejecuta es de lectura (p. ej. `find … -exec cat {} \;`).
        for i, t in enumerate(resto):
            if t in ("-exec", "-execdir", "-ok", "-okdir"):
                sub = []
                for u in resto[i + 1:]:
                    if u in (";", "\\;", "+"):
                        break
                    sub.append(u)
                if not _segmento_lectura([x for x in sub if x != "{}"]):
                    return False
        return True
    if cmd == "sed":
        return "-i" not in resto and not any(t.startswith("-i") for t in resto)
    if cmd == "git":
        return _git_lectura(resto)
    if cmd in ("pytest",):
        return True
    if cmd == "python" and resto[:2] == ["-m", "pytest"]:
        return True
    if cmd == "uv" and resto[:1] == ["run"]:
        sub = [t for t in resto[1:] if not t.startswith("--")]
        # `uv run python -c` no: ejecuta código arbitrario, que puede escribir (p. ej. db.init_db()).
        if sub[:1] == ["pytest"] or sub[:3] == ["python", "-m", "pytest"]:
            return True
    return False


# --- git sobre todo el repositorio -------------------------------------------------

# Subcomandos que actúan sobre todo el árbol de trabajo o el índice: en un checkout compartido afectan al trabajo
# sin confirmar de todos los agentes, no solo al de quien los lanza (issue #13).
GIT_SOBRE_REPO = {"add", "commit", "checkout", "switch", "restore", "merge", "rebase", "reset", "stash", "pull",
                  "cherry-pick", "clean", "rm", "mv"}
GIT_CON_RECORDATORIO = {"commit", "merge", "pull", "rebase", "cherry-pick"}


def _tokens(comando: str) -> list[str] | None:
    try:
        lexer = shlex.shlex(comando, posix=True, punctuation_chars=";&|")
        lexer.whitespace_split = True
        return list(lexer)
    except ValueError:
        return None


def git_sobre_repo(comando: str) -> tuple[str, ...]:
    """Los subcomandos de git del comando que actúan sobre todo el repositorio (GIT_SOBRE_REPO), en orden."""
    tokens = _tokens(comando)
    if tokens is None:  # no se puede trocear: mejor tratarlo como git sobre el repo si lo parece
        patron = r"\bgit\b[^;&|]*?\b(" + "|".join(sorted(GIT_SOBRE_REPO, key=len, reverse=True)) + r")\b"
        return tuple(dict.fromkeys(re.findall(patron, comando)))
    segmentos, actual = [], []
    for t in tokens:
        if t in (";", "&&", "||", "|", "&"):
            segmentos.append(actual)
            actual = []
        else:
            actual.append(t)
    segmentos.append(actual)
    subs = []
    for seg in segmentos:
        if seg[:1] == ["git"]:
            sub, resto = _subcomando_git(seg[1:])
            if sub == "stash" and resto[:1] and resto[0] in ("list", "show"):
                continue
            if sub in GIT_SOBRE_REPO:
                subs.append(sub)
    return tuple(dict.fromkeys(subs))


def solo_lectura(comando: str) -> bool:
    """True si el comando de Bash no escribe nada (lista blanca). Ante la duda, False."""
    limpio = re.sub(r"\d?>&\d|\d?>\s*/dev/null", "", comando)
    if re.search(r"[<>]|\$\(|`", limpio):
        return False
    try:
        lexer = shlex.shlex(limpio, posix=True, punctuation_chars=";&|")
        lexer.whitespace_split = True
        tokens = list(lexer)
    except ValueError:
        return False
    segmento: list[str] = []
    for t in tokens:
        if t in (";", "&&", "||", "|", "&"):
            if not _segmento_lectura(segmento):
                return False
            segmento = []
        else:
            segmento.append(t)
    return _segmento_lectura(segmento)


# --- Acción --------------------------------------------------------------------

@dataclass
class Accion:
    herramienta: str
    objetivo: str
    cambio: str
    recurso: str
    escritura: bool
    git_repo: tuple[str, ...] = ()  # subcomandos de git sobre todo el repositorio (GIT_SOBRE_REPO)

    def para_estado(self) -> dict:
        return {"herramienta": self.herramienta, "objetivo": self.objetivo, "cambio": self.cambio}

    def resumen(self) -> str:
        return _recortar(f"{self.herramienta} {self.objetivo}", 120)


def _relativa(ruta: str, raiz: Path | None) -> str:
    if not ruta:
        return ""
    p = Path(ruta)
    if raiz:
        try:
            return str(p.resolve().relative_to(raiz.resolve()))
        except (ValueError, OSError):
            pass
    return str(p)


def accion_de(herramienta: str, entrada: dict, raiz: Path | None) -> Accion:
    entrada = entrada or {}
    if herramienta in ("Edit", "MultiEdit"):
        ruta = _relativa(entrada.get("file_path", ""), raiz)
        if herramienta == "MultiEdit":
            cambios = [f"- {e.get('old_string', '')}\n+ {e.get('new_string', '')}" for e in entrada.get("edits", [])]
            cambio = "\n".join(cambios)
        else:
            cambio = f"- {entrada.get('old_string', '')}\n+ {entrada.get('new_string', '')}"
        return Accion(herramienta, ruta, _recortar(cambio, MAX_CAMBIO), ruta, True)
    if herramienta == "Write":
        ruta_abs = entrada.get("file_path", "")
        ruta = _relativa(ruta_abs, raiz)
        nuevo = entrada.get("content", "")
        p = Path(ruta_abs) if Path(ruta_abs).is_absolute() else (raiz or Path.cwd()) / ruta_abs
        if p.exists():
            viejo = p.read_text(encoding="utf-8", errors="replace").splitlines()
            diff = difflib.unified_diff(viejo, nuevo.splitlines(), lineterm="", n=1)
            cambio = "\n".join(list(diff)[2:])
        else:
            cambio = "(fichero nuevo)\n" + nuevo
        return Accion(herramienta, ruta, _recortar(cambio, MAX_CAMBIO), ruta, True)
    if herramienta == "Bash":
        comando = entrada.get("command", "")
        cambio = entrada.get("description") or comando
        escritura = not solo_lectura(comando)
        return Accion("Bash", _recortar(comando, MAX_COMANDO), _recortar(cambio, MAX_COMANDO), "repo", escritura,
                      git_sobre_repo(comando) if escritura else ())
    return Accion(herramienta, "", _recortar(str(entrada), MAX_COMANDO), "", False)


# --- Estado para el decisor ----------------------------------------------------

def estado(agente: str, tarea: str, accion: Accion, otros: list[dict]) -> dict:
    """Misma forma que en E-03 y E-04. `otros`: [{agente, tarea, tiene, intencion}]."""
    est = {
        "solicitante": {"agente": agente, "tarea": tarea, "accion": accion.para_estado()},
        "otros_agentes": otros,
    }
    # Si no cabe, se recorta primero el historial de intenciones de los otros agentes.
    import json

    while len(json.dumps(est, ensure_ascii=False)) > MAX_ESTADO:
        mayor = max(est["otros_agentes"], key=lambda o: len(o.get("intencion", "")), default=None)
        if not mayor or len(mayor.get("intencion", "")) < 200:
            break
        mayor["intencion"] = _recortar(mayor["intencion"], len(mayor["intencion"]) // 2)
    return est


def intencion_de_lock(tarea: str, accion: Accion) -> dict:
    return {"tarea": tarea, **accion.para_estado()}


def resumen_intenciones(locks: list[dict], n: int = 4) -> str:
    """Las últimas escrituras de un agente, resumidas, para el estado de los demás."""
    partes = []
    for lk in locks[-n:]:
        i = lk["intencion"]
        partes.append(f"{i.get('herramienta')} {i.get('objetivo')}: {_recortar(i.get('cambio', ''), 300)}")
    return "\n".join(partes)
