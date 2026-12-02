"""Mide los decisores en parejas de ejecuciones reales (issue #2), sin gastar crédito.

Cruza las etiquetas humanas de calibration/etiquetas_humanas/reales/ con lo que cada decisor dijo en su momento
(calibration/reales/origen.yaml): la probabilidad ya está guardada, así que no hace falta volver a preguntar.

Por decisor (jev, haiku, sonnet):
- acierto con p > 0,5;
- con los umbrales de la ejecución: cobertura del camino rápido, acierto en lo que decide, falsos negativos y
  positivos. La muestra está estratificada (más parejas inciertas de las que hay), así que cobertura y acierto se
  ponderan con el tamaño real de cada estrato en las ejecuciones;
- umbrales nuevos buscados con las parejas de «ajuste» (mismo procedimiento que e04b_firma.py) y medidos con las
  de «validacion», que no se usaron para buscarlos.

    uv run --project medula python bench/medir_reales.py [--etiquetas fichero.yaml ...]
"""
from __future__ import annotations

import argparse
import collections
import json
from pathlib import Path

import yaml

from e04b_firma import _medir, umbrales
from extraer_parejas_reales import candidatas

RAIZ = Path(__file__).resolve().parents[1]
REALES = RAIZ / "calibration" / "reales"
CORTAS = {"c": "choca", "n": "no_choca"}


def etiquetas(ficheros: list[Path]) -> dict[str, str]:
    """Etiqueta por pareja; con varias personas, la mayoría (los empates y las dudosas no cuentan)."""
    votos = collections.defaultdict(list)
    for f in ficheros:
        for k, v in ((yaml.safe_load(f.read_text(encoding="utf-8")) or {}).get("etiquetas") or {}).items():
            e = str((v.get("etiqueta") if isinstance(v, dict) else v) or "").strip().lower()
            e = CORTAS.get(e, e)
            if e in ("choca", "no_choca"):
                votos[k].append(e)
    salida = {}
    for k, vs in votos.items():
        (e, n), *resto = collections.Counter(vs).most_common()
        if not resto or n > resto[0][1]:
            salida[k] = e
    return salida


def _ponderado(filas: list[dict], bajo: float, alto: float) -> dict:
    cubiertas = [f for f in filas if f["p"] < bajo or f["p"] > alto]
    peso = sum(f["peso"] for f in filas)
    peso_c = sum(f["peso"] for f in cubiertas)
    return {
        "cobertura": peso_c / peso if peso else None,
        "acierto": (sum(f["peso"] for f in cubiertas if (f["p"] > alto) == (f["etiqueta"] == "choca")) / peso_c
                    if peso_c else None),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--etiquetas", type=Path, nargs="+",
                    default=sorted((RAIZ / "calibration" / "etiquetas_humanas" / "reales").glob("*.yaml")))
    ap.add_argument("--objetivo", type=float, default=0.95)
    ap.add_argument("--salida", type=Path, default=RAIZ / "results" / "reales" / "medicion.json")
    a = ap.parse_args()

    pares = {p["id"]: p for p in yaml.safe_load((REALES / "candidatas.yaml").read_text(encoding="utf-8"))["pares"]}
    origen = yaml.safe_load((REALES / "origen.yaml").read_text(encoding="utf-8"))["origen"]
    et = etiquetas(a.etiquetas)
    # Peso de cada pareja = parejas que hay en las ejecuciones en su (decisor, estrato) / las que hay en la muestra.
    poblacion = collections.Counter((c["decisor"], c["estrato"]) for c in candidatas())
    en_muestra = collections.Counter((o["decisor"], o["estrato"]) for o in origen.values())
    filas = [{**origen[k], "id": k, "etiqueta": e, "particion": pares[k]["particion"],
              "peso": poblacion[(origen[k]["decisor"], origen[k]["estrato"])] / en_muestra[(origen[k]["decisor"], origen[k]["estrato"])]}
             for k, e in et.items() if k in origen]
    print(f"{len(filas)} parejas etiquetadas de {len(origen)} ({len(a.etiquetas)} fichero(s) de etiquetas)\n")

    resultado = {}
    for decisor in ("jev", "haiku", "sonnet"):
        fs = [f for f in filas if f["decisor"] == decisor]
        if not fs:
            continue
        ajuste = [f for f in fs if f["particion"] == "ajuste"]
        valid = [f for f in fs if f["particion"] == "validacion"]
        # Umbrales de las ejecuciones: los de cada pareja (pueden variar entre ejecuciones del mismo modo).
        cub = [f for f in fs if f["p"] < f["umbral_bajo"] or f["p"] > f["umbral_alto"]]
        peso, peso_c = sum(f["peso"] for f in fs), sum(f["peso"] for f in cub)
        r = {
            "parejas": len(fs), "choca": sum(f["etiqueta"] == "choca" for f in fs),
            "acierto_p_05": sum((f["p"] > 0.5) == (f["etiqueta"] == "choca") for f in fs) / len(fs),
            "umbrales_ejecucion": {
                "cobertura_ponderada": peso_c / peso,
                "acierto_ponderado": (sum(f["peso"] for f in cub if (f["p"] > f["umbral_alto"]) == (f["etiqueta"] == "choca"))
                                      / peso_c if peso_c else None),
                "falsos_negativos": sum(f["p"] < f["umbral_bajo"] and f["etiqueta"] == "choca" for f in fs),
                "falsos_positivos": sum(f["p"] > f["umbral_alto"] and f["etiqueta"] == "no_choca" for f in fs),
            },
        }
        nuevos = umbrales(ajuste, a.objetivo) if ajuste else None
        if nuevos:
            r["umbrales_nuevos"] = {"bajo": nuevos["bajo"], "alto": nuevos["alto"], "en_ajuste": nuevos,
                                    "en_validacion": {**(_medir(valid, nuevos["bajo"], nuevos["alto"]) or {}),
                                                      **{f"{k}_ponderado": v for k, v in
                                                         _ponderado(valid, nuevos["bajo"], nuevos["alto"]).items()}}}
        resultado[decisor] = r
        u = r["umbrales_ejecucion"]
        print(f"{decisor:7} {len(fs):3} parejas ({r['choca']} chocan) · acierto con p > 0,5: {r['acierto_p_05']:.0%}")
        print(f"        umbrales de la ejecución: cobertura {u['cobertura_ponderada']:.0%}, acierto "
              f"{u['acierto_ponderado']:.0%}, {u['falsos_negativos']} FN, {u['falsos_positivos']} FP" if u["acierto_ponderado"] is not None
              else f"        umbrales de la ejecución: cobertura {u['cobertura_ponderada']:.0%}")
        if nuevos:
            v = r["umbrales_nuevos"]["en_validacion"]
            print(f"        umbrales nuevos (ajuste) {nuevos['bajo']:.2f}/{nuevos['alto']:.2f} → en validación: cobertura "
                  f"{(v.get('cobertura_ponderado') or 0):.0%}, acierto {(v.get('acierto_ponderado') or 0):.0%}, "
                  f"{v.get('falsos_negativos', 0)} FN, {v.get('falsos_positivos', 0)} FP")
    a.salida.parent.mkdir(parents=True, exist_ok=True)
    a.salida.write_text(json.dumps(resultado, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nDetalle en {a.salida.relative_to(RAIZ) if a.salida.is_relative_to(RAIZ) else a.salida}")


if __name__ == "__main__":
    main()
