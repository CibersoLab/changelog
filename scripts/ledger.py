#!/usr/bin/env python3
"""Registra cambios en ledger.json y regenera CHANGELOG.md.

Uso:
  python3 scripts/ledger.py pre    # PR mergeado en release/pre
  python3 scripts/ledger.py prod   # push a release/prod
"""
import json
import os
import subprocess
import sys
from datetime import datetime, timezone

LEDGER = "ledger.json"
CHANGELOG = "CHANGELOG.md"

def cargar():
    with open(LEDGER, encoding="utf-8") as f:
        return json.load(f)

def guardar(datos):
    with open(LEDGER, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, indent=2, sort_keys=True)
        f.write("\n")

def gh(ruta):
    res = subprocess.run(["gh", "api", ruta], capture_output=True, text=True, check=True)
    return json.loads(res.stdout)

def prs_merged_de_commit(repo, sha):
    return [pr for pr in gh(f"repos/{repo}/commits/{sha}/pulls") if pr.get("merged_at")]

def es_promocion(pr):
    return pr["head"]["ref"] == "release/pre" and pr["base"]["ref"] == "release/prod"

def registrar_pre(datos, p):
    clave = f"{p['repo']}#{p['pr_number']}"
    if clave in datos["changes"]:
        return  # ya registrado
    datos["changes"][clave] = {
        "tipo": "pr",
        "repo": p["repo"],
        "pr_number": p["pr_number"],
        "title": p["pr_title"],
        "url": p["pr_url"],
        "author": p["author"],
        "merged_pre_at": p["merged_at"],
        "prod_at": None,
        "promotion_pr": None,
    }

def registrar_prod(datos, p):
    repo = p["repo"]
    info = datos["repos"].setdefault(repo, {})
    base = info.get("prod_sha", "")
    if not base or base.startswith("PEGA_AQUI"):
        raise SystemExit(f"Falta prod_sha de {repo} en ledger.json")

    ahora = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    comparacion = gh(f"repos/{repo}/compare/{base}...{p['after']}")

    promocion = None
    for pr in prs_merged_de_commit(repo, p["after"]):
        if es_promocion(pr):
            promocion = pr["html_url"]

    for commit in comparacion["commits"]:
        sha = commit["sha"]
        prs = prs_merged_de_commit(repo, sha)
        if any(es_promocion(pr) for pr in prs):
            continue  # el propio PR de promoción no es un cambio
        if prs:
            pr = prs[0]
            clave = f"{repo}#{pr['number']}"
            nuevo = {
                "tipo": "pr",
                "repo": repo,
                "pr_number": pr["number"],
                "title": pr["title"],
                "url": pr["html_url"],
                "author": pr["user"]["login"],
                "merged_pre_at": None,
                "prod_at": None,
                "promotion_pr": None,
            }
        else:
            clave = f"{repo}@{sha[:7]}"
            nuevo = {
                "tipo": "directo",
                "repo": repo,
                "sha": sha,
                "title": commit["commit"]["message"].splitlines()[0],
                "url": commit["html_url"],
                "author": commit["commit"]["author"]["name"],
                "merged_pre_at": None,
                "prod_at": None,
                "promotion_pr": None,
            }
        entrada = datos["changes"].setdefault(clave, nuevo)
        if entrada["prod_at"] is None:
            entrada["prod_at"] = ahora
            entrada["promotion_pr"] = promocion

    info["prod_sha"] = p["after"]

def etiqueta(c):
    if c.get("tipo") == "directo":
        return f"[{c['repo']}@{c['sha'][:7]}]({c['url']}) {c['title']} (cambio directo)"
    return f"[{c['repo']}#{c['pr_number']}]({c['url']}) {c['title']}"

def linea(c):
    partes = [
        etiqueta(c),
        f"@{c['author']}",
        f"PRE: {c['merged_pre_at'] or '—'}",
        f"PROD: {c['prod_at'] or 'pendiente'}",
    ]
    if c["prod_at"] and not c["merged_pre_at"]:
        partes.append("⚠️ no pasó por PRE")
    if c["promotion_pr"]:
        partes.append(f"promoción: {c['promotion_pr']}")
    return "- " + " · ".join(partes)

def generar_changelog(datos):
    cambios = sorted(
        datos["changes"].values(),
        key=lambda c: c["prod_at"] or c["merged_pre_at"] or "",
        reverse=True,
    )
    lineas = ["# Changelog", ""]
    dia = None
    for c in cambios:
        fecha = (c["prod_at"] or c["merged_pre_at"] or "")[:10]
        if fecha != dia:
            lineas += ["", f"## {fecha or 'sin fecha'}", ""]
            dia = fecha
        lineas.append(linea(c))
    return "\n".join(lineas) + "\n"

def main():
    modo = sys.argv[1] if len(sys.argv) > 1 else "pre"
    p = json.loads(os.environ["PAYLOAD"])
    datos = cargar()
    if modo == "pre":
        registrar_pre(datos, p)
    elif modo == "prod":
        registrar_prod(datos, p)
    else:
        raise SystemExit(f"Modo desconocido: {modo}")
    guardar(datos)
    with open(CHANGELOG, "w", encoding="utf-8") as f:
        f.write(generar_changelog(datos))

if __name__ == "__main__":
    main()
