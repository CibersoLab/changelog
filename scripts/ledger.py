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
            entrada = datos["changes"].setdefault(clave, {
                "tipo": "pr",
                "repo": repo,
                "pr_number": pr["number"],
                "title": pr["title"],
                "url": pr["html_url"],
                "author": pr["user"]["login"],
                "merged_pre_at": None,
                "prod_at": None,
