"""Validate methodological work sheets. Structural checks only, not factual verification."""
import datetime
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
STATES = set("VERIFICATO DICHIARATO DA_CONFERMARE NON_VERIFICABILE CONFLITTO_FONTI IPOTESI PROPOSTA DECISIONE_APPROVATA MANCANTE NON_APPLICABILE".split())
OUTCOMES = set("COMPLETO PARZIALE BLOCCATO_DA_DATI BLOCCATO_DA_FONTI".split())
OPEN = {"DA_CONFERMARE", "NON_VERIFICABILE", "CONFLITTO_FONTI", "MANCANTE"}

def nonblank(v):
    return isinstance(v, str) and bool(v.strip()) and v.strip().casefold() not in {"n/d", "n.d.", "tbd", "unknown", "null", "-", "ignoto"}

def date(v):
    try:
        return isinstance(v, str) and datetime.date.fromisoformat(v).isoformat() == v
    except ValueError:
        return False

def validate(doc, skill, fields):
    errors = []
    def check(ok, msg):
        if not ok:
            errors.append(msg)
    if not isinstance(doc, dict):
        return ["expected object"]
    if set(doc) != {"version", "skill", "scope", "outcome", "outcome_reason", "rows"}:
        return ["invalid document keys"]
    check(doc["version"] == "1.0", "version")
    check(doc["skill"] == skill, "skill")
    check(doc["scope"] is None or nonblank(doc["scope"]), "scope")
    outcome = doc["outcome"]
    check(isinstance(outcome, str) and outcome in OUTCOMES, "outcome")
    check(nonblank(doc["outcome_reason"]), "outcome_reason")
    rows = doc["rows"]
    if not isinstance(rows, list):
        return errors + ["rows must be list"]
    ids = set()
    opened = False
    for i, row in enumerate(rows):
        if not isinstance(row, dict) or set(row) != {"id", "data"}:
            errors.append(f"row {i}: invalid keys")
            continue
        rid = row["id"]
        if not nonblank(rid) or rid in ids:
            errors.append(f"row {i}: invalid or duplicate id")
        else:
            ids.add(rid)
        data = row["data"]
        if not isinstance(data, dict) or set(data) != set(fields):
            errors.append(f"row {i}: invalid domain fields")
            continue
        for key, entry in data.items():
            label = f"{i}/{key}"
            if not isinstance(entry, dict) or set(entry) != {"value","status","note","sources","examined"}:
                errors.append(label + ": invalid entry keys")
                continue
            st, value, note, sources, examined = (entry[k] for k in ("status","value","note","sources","examined"))
            if not isinstance(st, str) or st not in STATES:
                errors.append(label + ": invalid status")
                continue
            opened |= st in OPEN
            check(value is None or nonblank(value), label + ": value must be text or null")
            check(note is None or nonblank(note), label + ": invalid note")
            check(type(examined) is bool, label + ": examined must be boolean")
            if not isinstance(sources, list):
                errors.append(label + ": sources must be list")
                continue
            refs = set()
            valid = 0
            for source in sources:
                if not isinstance(source, dict) or set(source) != {"ref","date","examined","coverage"}:
                    errors.append(label + ": invalid source")
                    continue
                ref = source["ref"]
                check(nonblank(ref), label + ": source ref")
                check(source["date"] is None or date(source["date"]), label + ": source date")
                check(type(source["examined"]) is bool, label + ": source examined")
                check(isinstance(source["coverage"], str) and source["coverage"] in {"full","extract","index","unseen"}, label + ": coverage")
                check(source["examined"] is True or source["coverage"] == "unseen", label + ": unexamined coverage")
                if nonblank(ref) and date(source["date"]) and source["examined"] is True and source["coverage"] in ("full","extract"):
                    refs.add(ref.strip())
                    valid += 1
            if st == "VERIFICATO":
                check(nonblank(value) and examined is True and valid >= 1, label + ": verified requires dated examined evidence")
            if st == "CONFLITTO_FONTI":
                check(len(refs) >= 2 and examined is True and nonblank(note), label + ": conflict requires distinct examined sources and note")
            if st in {"MANCANTE","NON_APPLICABILE"}:
                check(value is None, label + ": value must be null")
            if st in {"DICHIARATO","IPOTESI","PROPOSTA","DECISIONE_APPROVATA"}:
                check(nonblank(value) and nonblank(note), label + ": value and basis required")
            if st in OPEN | {"NON_APPLICABILE"}:
                check(nonblank(note), label + ": reason or next check required")
            if st in {"DICHIARATO","MANCANTE","PROPOSTA","IPOTESI"}:
                check(examined is False, label + ": incompatible examined flag")
    if outcome == "COMPLETO":
        check(nonblank(doc["scope"]) and bool(rows) and not opened, "complete requires scope, rows and no open fields")
    if doc["scope"] is None:
        check(outcome != "COMPLETO", "missing scope")
    return errors

def main():
    if len(sys.argv) != 3:
        print("usage: validate_methodology.py SKILL FILE.json", file=sys.stderr)
        return 2
    skill = sys.argv[1]
    try:
        contracts = json.loads((ROOT / "methodology-contracts.json").read_text())
        if skill not in contracts:
            raise ValueError("unknown skill")
        doc = json.loads(pathlib.Path(sys.argv[2]).read_text())
        errors = validate(doc, skill, contracts[skill])
    except (OSError, ValueError) as exc:
        print(exc, file=sys.stderr)
        return 1
    for error in errors:
        print(error, file=sys.stderr)
    print("FAIL" if errors else "PASS")
    return int(bool(errors))

if __name__ == "__main__":
    sys.exit(main())
