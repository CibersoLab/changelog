#!/usr/bin/env python3
"""Registra en ledger.json un PR que llega a PRE y regenera CHANGELOG.md."""
import json
import os

LEDGER = "ledger.json"
CHANGELOG = "CHANGELOG.md"


def cargar():
    with open(LEDGER, encoding="utf-8") as f:
        return json.load(f)


def guardar(datos):
    with open(LEDGER, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, indent=2, sort_keys=True)
        f.write("\n")


def registrar_pre(datos, p):
    clave = f"{p['repo']}#{p['pr_number']}"
    if clave in datos["changes"]:
        return False  # ya registrado: no duplicar
    datos["changes"][clave] = {
        "repo": p["repo"],
        "pr_number": p["pr_number"],
        "title": p["pr_title"],
        "url": p["pr_url"],
        "author": p["author"],
        "merged_pre_at": p["merged_at"],
        "prod_at": None,
        "promotion_pr": None,
    }
    return True


def generar_changelog(datos):
    cambios = sorted(datos["changes"].values(),
                     key=lambda c: c["merged_pre_at"], reverse=True)
    lineas = ["# Changelog", ""]
    dia = None
    for c in cambios:
        fecha = c["merged_pre_at"][:10]
        if fecha != dia:
            lineas += ["", f"## {fecha}", ""]
            dia = fecha
        lineas.append(
            f"- [{c['repo']}#{c['pr_number']}]({c['url']}) {c['title']} "
            f"— @{c['author']} (PRE: {c['merged_pre_at']})"
        )
    return "\n".join(lineas) + "\n"


def main():
    p = json.loads(os.environ["PAYLOAD"])
    datos = cargar()
    if registrar_pre(datos, p):
        guardar(datos)
    with open(CHANGELOG, "w", encoding="utf-8") as f:
        f.write(generar_changelog(datos))


if __name__ == "__main__":
    main()
