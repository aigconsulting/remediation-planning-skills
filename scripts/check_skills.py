#!/usr/bin/env python3
"""Controlli statici del catalogo (solo libreria standard).

Verifica: frontmatter (name = cartella, description non vuota), sezioni minime, link relativi esistenti
(SKILL.md e README), coerenza fra cartelle, README e `methodology-contracts.json`, presenza di fonti
ufficiali (URL nella sezione «Fonti ufficiali»), esempio JSON e casi di prova (10 righe a 4 colonne
con la riga «Stato:»). Non valida la correttezza metodologica né il comportamento agentico delle skill.
"""
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
REQUIRED = ("Obiettivo", "Input", "Procedura", "Stati ed esiti", "Domande", "Richieste fuori ambito",
            "Output", "Limiti", "Rinvii", "Fonti ufficiali")
CASES_HEADER = "| # | Scenario | Messaggio | Atteso |"


def skills():
    return sorted(p for p in ROOT.glob("*/SKILL.md"))


def section(text, name):
    m = re.search(rf"^## {re.escape(name)}\n(.*?)(?=^## |\Z)", text, re.S | re.M)
    return m.group(1) if m else None


def relative_links(text):
    return re.findall(r"\]\((?!https?:|#|mailto:)([^)\s]+)\)", text)


def check_cases(path):
    name = path.parents[1].name
    if not path.exists():
        return [f"{name}: references/test-cases.md mancante"]
    text = path.read_text(encoding="utf-8")
    errs = []
    if not re.search(r"^Stato: ", text, re.M):
        errs.append(f"{name}: test-cases.md senza la riga «Stato: …»")
    if CASES_HEADER not in text:
        errs.append(f"{name}: test-cases.md senza l'intestazione {CASES_HEADER}")
    rows = [line for line in text.splitlines() if re.match(r"^\| \d+ \|", line)]
    if len(rows) != 10:
        errs.append(f"{name}: test-cases.md deve avere 10 casi (trovati {len(rows)})")
    for line in rows:
        cells = [c for c in re.split(r"(?<!\\)\|", line)[1:-1]]
        if len(cells) != 4 or not all(c.strip() for c in cells):
            errs.append(f"{name}: caso '{line[:12]}…' non ha 4 colonne compilate")
    return errs


def check_skill(path, contracts):
    name = path.parent.name
    errs = []
    text = path.read_text(encoding="utf-8")
    m = re.match(r"---\nname: (.+)\ndescription: (.+)\n---\n", text)
    if not m:
        return [f"{name}: frontmatter assente o malformato"]
    if m.group(1).strip() != name:
        errs.append(f"{name}: name '{m.group(1)}' diverso dalla cartella")
    if len(m.group(2).strip()) < 20:
        errs.append(f"{name}: description troppo breve")
    for s in REQUIRED:
        if f"## {s}\n" not in text:
            errs.append(f"{name}: sezione mancante '{s}'")
    for link in relative_links(text):
        if not (path.parent / link.split("#")[0]).exists():
            errs.append(f"{name}: link relativo rotto '{link}'")
    fonti = section(text, "Fonti ufficiali")
    if fonti is not None and not re.search(r"https?://", fonti):
        errs.append(f"{name}: nessuna fonte ufficiale (URL) nella sezione Fonti ufficiali")
    if name not in contracts:
        errs.append(f"{name}: skill assente da methodology-contracts.json")
    if not (path.parent / "references" / "example.json").exists():
        errs.append(f"{name}: references/example.json mancante")
    errs += check_cases(path.parent / "references" / "test-cases.md")
    return errs


def check_readme(names, contracts):
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    linked = set(re.findall(r"\(([^/)]+)/SKILL\.md\)", readme))
    errs = [f"README: skill non elencata '{n}'" for n in sorted(set(names) - linked)]
    errs += [f"README: link a skill inesistente '{n}'" for n in sorted(linked - set(names))]
    errs += [f"methodology-contracts.json: skill senza cartella '{n}'" for n in sorted(set(contracts) - set(names))]
    m = re.search(r"Catalogo di (\d+) skill", readme)
    if not m:
        errs.append("README: manca la dichiarazione «Catalogo di N skill»")
    elif int(m.group(1)) != len(names):
        errs.append(f"README: dichiara {m.group(1)} skill, trovate {len(names)}")
    for link in relative_links(readme):
        if not (ROOT / link.split("#")[0]).exists():
            errs.append(f"README: link relativo rotto '{link}'")
    return errs


def main():
    try:
        contracts = json.loads((ROOT / "methodology-contracts.json").read_text(encoding="utf-8"))["skills"]
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f"ERRORE methodology-contracts.json illeggibile: {e}")
        return 1
    files = skills()
    errs = [e for f in files for e in check_skill(f, contracts)]
    errs += check_readme([f.parent.name for f in files], contracts)
    for e in errs:
        print("ERRORE", e)
    print(f"{len(files)} skill controllate, {len(errs)} errori")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
