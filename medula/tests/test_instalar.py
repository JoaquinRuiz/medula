import json
import os
import subprocess

from medula.cli import main
from medula.instalar import instalar, quitar


def _ajustes(raiz):
    return json.loads((raiz / ".claude" / "settings.json").read_text())


def test_init_instala_hook_ajustes_y_gitignore(tmp_path):
    instalar(tmp_path)
    hook = tmp_path / ".medula" / "medula-hook.sh"
    assert hook.exists() and os.access(hook, os.X_OK)
    a = _ajustes(tmp_path)
    assert a["env"] == {"MEDULA_URL": "http://127.0.0.1:8787", "MEDULA_HOOK_TIMEOUT": "160"}
    pre = a["hooks"]["PreToolUse"][0]
    assert pre["matcher"] == "Edit|Write|Bash"
    assert pre["hooks"][0]["command"] == '"$CLAUDE_PROJECT_DIR"/.medula/medula-hook.sh pre'
    assert pre["hooks"][0]["timeout"] == 180  # por encima del plazo del curl del hook
    assert set(a["hooks"]) == {"PreToolUse", "PostToolUse", "SessionEnd"}
    assert ".medula/" in (tmp_path / ".gitignore").read_text().splitlines()


def test_init_conserva_lo_que_habia_y_es_idempotente(tmp_path):
    (tmp_path / ".claude").mkdir()
    propio = {"permissions": {"allow": ["Bash(ls:*)"]}, "env": {"FOO": "1"},
              "hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "mi-hook.sh"}]}]}}
    (tmp_path / ".claude" / "settings.json").write_text(json.dumps(propio))
    (tmp_path / ".gitignore").write_text("node_modules/\n")
    instalar(tmp_path)
    instalar(tmp_path, puerto=9000)
    a = _ajustes(tmp_path)
    assert a["permissions"] == propio["permissions"] and a["env"]["FOO"] == "1"
    assert a["env"]["MEDULA_URL"] == "http://127.0.0.1:9000"
    assert [g["hooks"][0]["command"] for g in a["hooks"]["PreToolUse"]] == \
        ["mi-hook.sh", '"$CLAUDE_PROJECT_DIR"/.medula/medula-hook.sh pre']
    assert (tmp_path / ".gitignore").read_text().splitlines() == ["node_modules/", ".medula/"]


def test_quitar_deja_solo_lo_ajeno(tmp_path):
    (tmp_path / ".claude").mkdir()
    (tmp_path / ".claude" / "settings.json").write_text(json.dumps({"permissions": {"allow": []}}))
    instalar(tmp_path)
    quitar(tmp_path)
    assert _ajustes(tmp_path) == {"permissions": {"allow": []}}
    assert not (tmp_path / ".medula" / "medula-hook.sh").exists()


def test_quitar_borra_settings_si_solo_era_de_medula(tmp_path):
    instalar(tmp_path)
    quitar(tmp_path)
    assert not (tmp_path / ".claude").exists() and not (tmp_path / ".medula").exists()


def test_cli_init(tmp_path, capsys):
    assert main(["init", "--raiz", str(tmp_path)]) == 0
    assert "medula servir" in capsys.readouterr().out
    assert (tmp_path / ".medula" / "medula-hook.sh").exists()


def test_hook_instalado_funciona_sin_entorno(tmp_path):
    """Sin MEDULA_URL ni servidor en marcha, el hook instalado bloquea y dice cómo arrancarlo."""
    instalar(tmp_path, puerto=1)
    env = {k: v for k, v in os.environ.items() if not k.startswith("MEDULA_")}
    env["MEDULA_URL"] = "http://127.0.0.1:1"
    r = subprocess.run([str(tmp_path / ".medula" / "medula-hook.sh"), "pre"], input="{}", capture_output=True,
                       text=True, env=env, timeout=30)
    assert r.returncode == 2 and "medula servir" in r.stderr
