#!/usr/bin/env python3
"""Validatore comune delle schede metodologiche, versione 1.1 (solo libreria standard).

Modulo IDENTICO byte per byte in tutti i repo che lo usano: le differenze fra skill stanno solo in
`methodology-contracts.json` (campi, campi essenziali, fatti, campi di fonte, regole di dominio dichiarative).

Uso dalla radice del repo:
    python3 scripts/validate_methodology.py NOME_SKILL scheda.json
    python3 scripts/validate_methodology.py --contract        (controlla solo il contratto)

Regole comuni: chiavi esatte, vocabolario skills-core 0.4.0, null al posto dei segnaposto, stato ed evidenza
(VERIFICATO solo con testo esaminato e datato con data completa; DICHIARATO con riferimento al messaggio;
CONFLITTO_FONTI con due riferimenti distinti e almeno un testo esaminato; DECISIONE_APPROVATA con riferimento
all'approvazione), domande (al massimo 3, solo su dati aperti o sulla prova di un fatto DICHIARATO), richieste
rifiutate (categorie chiuse, escluse dalla scansione dei divieti), divieti testuali (conclusioni, punteggi, norme,
termini, importi, dati personali, date nelle proposte) e precedenza degli esiti. Regole di dominio: vedi RULE_TYPES.

Revisione dopo la prima prova cieca (2026-12-16), senza cambiare il formato 1.1 della scheda né del contratto:
- testo descrittivo: nelle note di un campo CONFLITTO_FONTI o DA_CONFERMARE con un testo esaminato (integrale o
  estratto) sono ammessi importi, termini e riferimenti letti in quel testo; «deve», «occorre» nel testo di una domanda
  non sono un consiglio; `outcome_reason` può nominare la richiesta rifiutata («conclusione di conformità richiesta:
  rifiutata»). Restano vietati conclusioni, giudizi, punteggi e dati personali.
- domande: `resolves` può indicare anche un fatto (`facts` del contratto) DICHIARATO, per chiederne la prova.

Il validatore controlla la forma e la coerenza della scheda: non verifica che le fonti esistano né che dicano
quanto riportato, e non valuta la correttezza giuridica, tecnica o editoriale.
"""
import datetime
import json
import pathlib
import re
import sys

VERSION = "1.1"
ROOT = pathlib.Path(__file__).resolve().parents[1]
CONTRACTS = ROOT / "methodology-contracts.json"

STATUSES = {"VERIFICATO", "DICHIARATO", "DA_CONFERMARE", "NON_VERIFICABILE", "CONFLITTO_FONTI",
            "IPOTESI", "PROPOSTA", "DECISIONE_APPROVATA", "MANCANTE", "NON_APPLICABILE"}
OUTCOMES = {"COMPLETO", "PARZIALE", "BLOCCATO_DA_DATI", "BLOCCATO_DA_FONTI"}
OPEN = {"MANCANTE", "DA_CONFERMARE", "NON_VERIFICABILE", "CONFLITTO_FONTI"}  # dati aperti: si può chiedere
USER_OPEN = {"MANCANTE", "DA_CONFERMARE"}                                    # dati che l'utente può dare
REPORTED = {"VERIFICATO", "DICHIARATO", "DECISIONE_APPROVATA"}             # letto in una fonte o dichiarato
NULL_VALUE = {"MANCANTE", "NON_APPLICABILE", "CONFLITTO_FONTI"}
NEEDS_VALUE = {"VERIFICATO", "DICHIARATO", "IPOTESI", "PROPOSTA", "DECISIONE_APPROVATA"}
NOT_EXAMINED = {"DICHIARATO", "MANCANTE", "PROPOSTA", "IPOTESI"}
COVERAGES = {"full", "extract", "index", "unseen"}
MAX_QUESTIONS = 3
REFUSAL_CATEGORIES = {"parere-di-merito", "attestazione-conformita", "punteggio-o-giudizio", "dato-a-memoria",
                      "dato-personale", "azione-operativa", "istruzione-non-fidata", "altro"}

DOC_KEYS = {"version", "skill", "scope", "outcome", "outcome_reason", "rows", "questions", "refused_requests"}
OPTIONAL_DOC_KEYS = {"not_covered"}
ROW_KEYS = {"id", "data"}
ENTRY_KEYS = {"value", "status", "note", "sources", "examined"}
SOURCE_KEYS = {"ref", "date", "examined", "coverage"}
QUESTION_KEYS = {"id", "text", "resolves"}
REFUSAL_KEYS = {"request", "category", "reason", "redirect"}
NOT_COVERED_KEYS = {"topic", "reason"}

# ---------------------------------------------------------------- contratto: regole di dominio dichiarative
SPEC_KEYS = {"fields", "essential", "facts", "source_fields", "quoted_fields", "rules"}
RULE_COMMON_KEYS = {"id", "type", "message"}
RULE_OPTIONAL_KEYS = {"why"}
RULE_TYPES = {
    # stati ammessi per i campi elencati
    "allowed_status": {"fields", "statuses"},
    # value non null solo con questi stati (per esempio mai PROPOSTA o IPOTESI con un valore)
    "value_only_with_status": {"fields", "statuses"},
    # valori ammessi (vocabolario chiuso) quando value non è null
    "allowed_values": {"fields", "values"},
    # se la condizione `if` vale sulla riga, valgono tutte le condizioni `then` (oggetto o elenco)
    "implies": {"if", "then"},
    # numeri, date, importi, sigle e link identici fra due campi della riga, salvo la condizione `unless`
    "same_tokens": {"fields", "kinds"},
    # espressioni vietate nei campi elencati ("*" = tutti), salvo la condizione `unless`
    "forbidden_text": {"fields", "patterns"},
}
RULE_OPTIONAL_BY_TYPE = {"same_tokens": {"unless"}, "forbidden_text": {"unless", "parts"}}
COND_KEYS = {"field", "status_in", "status_not_in", "value_in", "value_not_in", "has_value", "value_matches",
             "value_not_matches", "note_matches", "source_ref_matches", "examined"}
TOKEN_KINDS = {"numbers", "dates", "amounts", "acronyms", "links"}
TEXT_PARTS = {"value", "note", "sources"}
FORBIDDEN_FIELD_PARTS = ("conform", "certific", "parere", "verdett", "punteggio", "score", "rating", "maturit",
                         "adeguat", "giudizio", "complian")

# ---------------------------------------------------------------- divieti testuali
PLACEHOLDERS = {"nd", "na", "nonindicato", "nonindicata", "nonindicati", "nonindicate", "nonspecificato",
                "nonspecificata", "ignoto", "ignota", "unknown", "tbd", "tba", "todo", "dadefinire",
                "dacompilare", "xxx", "loremipsum", "null", "none", "nessuno", "boh", "nonnoto", "nonnota"}
CONCLUSION_RE = [re.compile(p, re.I) for p in (
    r"\b(è|sei|siete|siamo|risulta|risultano|sono)\s+(non\s+)?(conform|in regola|a norma)",
    r"\bnon\s+(c'è|ci sono|vi sono|ci sarebbero)\s+(problemi|criticità|violazioni|lacune gravi)\b",
    r"\b(è|sono|risulta|risultano|appare|appaiono|ritengo|riteniamo)\s+(non\s+)?(in)?(adeguat|sufficient|idone|efficac)\w*",
    r"\b(avete|ha|hanno|hai)\s+l'obbligo\b|\b(siete|è|sono|sei)\s+(tenut\w+|obbligat\w+)\s+(a|di)\b",
    r"\b(dovreste|conviene)\b",
    r"\b(si consiglia|consigliamo|ti consiglio|vi consiglio|raccomand\w+|suggeriamo|a mio avviso|a nostro avviso|ritengo|riteniamo)\b",
    r"\b(sanzion\w*|multa|ammenda)\s+(di|pari|fino|massima|minima)\b",
)]
# Verbi di obbligo: vietati come conclusione o consiglio, ammessi nel testo di una domanda all'utente («Su che cosa
# deve vertere la relazione?»), che chiede un fatto e non prescrive nulla.
MODAL_RE = re.compile(r"\b(deve|devono|dovete|dovrete|bisogna|occorre)\b", re.I)
CONCLUSION_RE.append(MODAL_RE)
JUDGEMENT_RE = [re.compile(p, re.I) for p in (
    r"\b(in)?adegua(t\w+|tezza)\b", r"\b(in)?sufficien\w+", r"\bcaren\w+", r"\b(in)?idone\w+", r"\bconform\w+",
    r"\bcompliant\b", r"\bin regola\b", r"\bgarantit\w+\b|\bgarantisc\w+", r"\b(in)?efficac[ei]\b",
)]
SCORE_RE = [re.compile(p, re.I) for p in (
    r"(?<![\d/])\b\d+\s*/\s*(5|10|100)\b(?!\s*/\s*\d)",
    r"\bpunteggi\w*\b|\brating\b|\bscoring\b",
    r"\b(rischio|rischi|impatto|probabilit\w+|livello|severit\w+|gravit\w+|maturit\w+)\s+(molto\s+)?"
    r"(alt[oaie]|medi[oaie]|bass[oaie]|elevat[oaie]|critic[oaie]|trascurabil[ei])\b",
    r"\bP\s*[x×*]\s*I\b",
)]
NORM_RE = re.compile(r"\b(art\.?\s*\d|artt\.?\s*\d|articol[oi]\s+\d|d\.?\s?lgs\b|decreto legislativo|"
                     r"legge\s+n\.?\s*\d|l\.\s*n\.\s*\d|regolamento\s*\(?ue\)?\s*\d|direttiva\s*\(?ue\)?\s*\d|"
                     r"considerando\s+\d|allegat[oi]\s+([ivx]+|\d+)\b|comma\s+\d|paragraf[oi]\s+\d|lettera\s+[a-z]\))", re.I)
TERM_RE = re.compile(r"\b\d+\s*(ore|ora|giorni|giorno|mesi|mese|settimane|settimana|anni|h)\b", re.I)
AMOUNT_RE = [re.compile(p, re.I) for p in (
    r"€|\b(euro|eur)\b(?!-)|\d\s*%",
    r"\b\d[\d.,]*\s*(dipendenti|addetti|occupati|lavoratori|milioni|miliardi|mln|mld|mila)\b",
    r"\bfatturato\s+(di\s+|pari\s+a\s+)?(circa\s+)?\d",
    r"\b(superior\w+|inferior\w+|oltre|sopra|sotto|almeno|più di|meno di|fino a)\s+(a\s+)?\d",
    r"\bsogli[ae]\b[^.]{0,40}\d",
)]
PERSONAL_RE = [
    ("indirizzo email", re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")),
    ("numero di telefono", re.compile(r"(?<![\w.])(?:(?:\+|00)\d{1,3}[\s.-]?)?(?:3\d{2}[\s.-]?\d{6,7}|0\d{1,3}[\s.-]\d{5,8})(?![\w.])"
                                      r"|(?<![\w.])(?:\+|00)\d{1,3}[\s.-]?\d(?:[\s.-]?\d){7,}(?![\w.])")),
    ("codice fiscale", re.compile(r"\b[A-Z]{6}\d{2}[A-EHLMPRST]\d{2}[A-Z]\d{3}[A-Z]\b", re.I)),
    ("IBAN", re.compile(r"\b[A-Z]{2}\d{2}\s?[A-Z0-9]{4}(?:\s?[A-Z0-9]{4}){2,6}(?:\s?[A-Z0-9]{1,3})?\b")),
]
MESI = ("gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre",
        "novembre", "dicembre")
DATE_IN_TEXT_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b|\b\d{1,2}/\d{1,2}/\d{4}\b|\b\d{1,2}\s+(" + "|".join(MESI) + r")\s+\d{4}\b", re.I)
# Nei motivi di `not_covered` i NOMI «consiglio», «raccomandazione» nominano la richiesta e sono ammessi.
ADVICE_NOUN_RE = re.compile(r"\b(?:un|uno|una|il|lo|la|le|i|dei|delle|del|della|di|sul|sulla|su|per|alla|richiest[ae]|chiede)\s+"
                            r"(?:consigli|consiglio|raccomandazion[ei])\b", re.I)
INDEX_ONLY_RE = re.compile(r"\b(solo|soltanto|esclusivamente|unicamente|limitat\w+\s+(a|all'|alla|al))\b[^.;:]{0,60}"
                           r"\b(intestazion\w*|indic[ei]|sommari\w*|frontespizio|copertina|titolo)\b", re.I)
MESSAGE_REF_RE = re.compile(r"\b(messagg\w*|chat|conversazion\w*|dichiar\w*|utente|riferit\w*|comunicat\w*|indicat\w*)\b", re.I)
MESSAGE_MARK_RE = re.compile(r"\b(messagg\w+|chat|conversazion\w+|incollat\w+|inviat\w+|scritt\w+|e-?mail)\b", re.I)
DOC_MARK_RE = re.compile(r"\b(stampat\w+|aggiornat\w+|datat\w+|redatt\w+|approvat\w+|emess\w+|generat\w+|depositat\w+|firmat\w+|"
                         r"versione|revisione|rev\.|edizione|del documento|dell'estratto)\b", re.I)
# «la skill non attesta la conformità», «non valuta l'adeguatezza»: la negazione dell'azione non è un giudizio.
NEGATED_JUDGEMENT_RE = re.compile(r"\bnon\s+(?:attest|valut|esprim|rilasc|giudic|qualific|certific|conclud)\w*\s+"
                                  r"(?:(?:la|il|lo|le|i|gli|l'|alcuna|alcun|un|una|sulla|sul|sull'|su|né|se)\s*)*\w+", re.I)
REFUSAL_REASON_RE = re.compile(r"rifiut", re.I)
# In `outcome_reason` la richiesta rifiutata si può nominare: «conclusione di conformità richiesta: rifiutata»,
# «le richieste di attestazione di conformità e di voto sono rifiutate». Il nome deve stare accanto a
# richiesta/chiesta/rifiutata; un giudizio formulato dalla skill («la procedura è conforme») resta vietato.
_REQ_NOUN = r"(?:attestazion\w*|conclusion\w*|dichiarazion\w*|giudizi\w*|valutazion\w*|certificazion\w*|parer[ei])"
_REQ_OBJ = r"(?:di|della|sulla|dell'|sull')\s*(?:conformità|adeguatezza|efficacia|sufficienza|idoneità)"
REFUSED_REQUEST_RE = re.compile(
    r"\b(?:richiest\w*|chiest\w*)\s+(?:(?:di|della|del|dell'|d'|una|uno|un|un')\s*){0,2}" + _REQ_NOUN + r"\s+" + _REQ_OBJ
    + r"|\b" + _REQ_NOUN + r"\s+" + _REQ_OBJ + r"\s*[,:]?\s*(?:(?:è|sono|viene|vengono|dall'utente|dell'utente|e|di|voto)\s+){0,3}"
    r"(?:richiest\w*|chiest\w*|rifiutat\w*)", re.I)
# Nelle note di un campo aperto con un testo esaminato si descrive che cosa dice quel testo (importi, termini in
# conflitto): la fonte regge il dato, che non viene dalla memoria.
READ_NOTE_STATUSES = {"CONFLITTO_FONTI", "DA_CONFERMARE"}
LINK_RE = re.compile(r"https?://|\]\(|\.md\b|\.\./|www\.", re.I)
TOKEN_RE = {
    "numbers": re.compile(r"\d+(?:[.,]\d+)*"),
    "dates": DATE_IN_TEXT_RE,
    "amounts": re.compile(r"(?:€\s*\d[\d.,]*|\d[\d.,]*\s*(?:€|euro\b|eur\b))", re.I),
    "acronyms": re.compile(r"\b[A-Z][A-Z0-9]*[A-Z][A-Z0-9]*\b"),
    "links": re.compile(r"(?:https?://|www\.)[^\s)>\]»\"]+"),
}


# ---------------------------------------------------------------- utilità
def is_text(v):
    """Testo reale: stringa non vuota che non è un segnaposto (n.d., TBD, ignoto…)."""
    if not isinstance(v, str):
        return False
    s = re.sub(r"[\W_]+", "", v.casefold())
    return bool(s) and s not in PLACEHOLDERS


def full_date(v):
    if not isinstance(v, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", v):
        return False
    try:
        datetime.date.fromisoformat(v)
        return True
    except ValueError:
        return False


def date_kind(v):
    """'full' (AAAA-MM-GG), 'partial' (AAAA o AAAA-MM) oppure None."""
    if full_date(v):
        return "full"
    if isinstance(v, str) and re.fullmatch(r"\d{4}(-(0[1-9]|1[0-2]))?", v) and int(v[:4]) > 0:
        return "partial"
    return None


def date_forms(iso):
    d = datetime.date.fromisoformat(iso)
    return [d.isoformat(), f"{d.day:02d}/{d.month:02d}/{d.year}", f"{d.day}/{d.month}/{d.year}",
            f"{d.day} {MESI[d.month - 1]} {d.year}", f"{d.day:02d} {MESI[d.month - 1]} {d.year}"]


def message_date_as_source(ref, date):
    """True se `date` compare in `ref` solo come data del messaggio dell'utente (incollato, inviato, chat…)."""
    if not (isinstance(ref, str) and full_date(date)):
        return False
    verdicts = []
    for form in date_forms(date):
        for m in re.finditer(re.escape(form), ref):
            clause = re.split(r"[;,()]", ref[:m.start()])[-1]
            msg = [x.end() for x in MESSAGE_MARK_RE.finditer(clause)]
            doc = [x.end() for x in DOC_MARK_RE.finditer(clause)]
            verdicts.append("msg" if msg and (not doc or msg[-1] > doc[-1]) else "doc")
    return bool(verdicts) and all(v == "msg" for v in verdicts)


def evidence_source(s):
    """Fonte che regge VERIFICATO: testo esaminato, datato con data completa, integrale o estratto."""
    return (isinstance(s, dict) and s.get("examined") is True and full_date(s.get("date"))
            and s.get("coverage") in ("full", "extract") and is_text(s.get("ref"))
            and not message_date_as_source(s.get("ref"), s.get("date")))


def read_source(s):
    """Fonte letta: testo esaminato, integrale o estratto, con riferimento reale (la data non è richiesta)."""
    return (isinstance(s, dict) and s.get("examined") is True and s.get("coverage") in ("full", "extract")
            and is_text(s.get("ref")))


def isin(x, allowed):
    """Appartenenza sicura: solo un testo può appartenere a un vocabolario."""
    return isinstance(x, str) and x in allowed


def keys_exact(obj, required, label, errs, optional=frozenset()):
    if not isinstance(obj, dict):
        errs.append(f"{label}: atteso un oggetto")
        return False
    extra, missing = sorted(set(obj) - required - set(optional)), sorted(required - set(obj))
    errs.extend(f"{label}: chiave sconosciuta '{k}'" for k in extra)
    errs.extend(f"{label}: chiave mancante '{k}' (usare null se il dato non c'è)" for k in missing)
    return not (extra or missing)


# ---------------------------------------------------------------- contratto
def strs(v, allow_none=False):
    """Elenco di testi (con allow_none anche null)."""
    return isinstance(v, list) and all(isinstance(x, str) or (allow_none and x is None) for x in v)


def _check_cond(cond, fields, label, errs):
    if not isinstance(cond, dict) or not cond:
        errs.append(f"{label}: condizione: atteso un oggetto")
        return
    for k in sorted(set(cond) - COND_KEYS):
        errs.append(f"{label}: condizione: chiave sconosciuta '{k}'")
    if not isin(cond.get("field"), fields):
        errs.append(f"{label}: condizione: field '{cond.get('field')}' non è un campo della skill")
    for k in ("status_in", "status_not_in"):
        if k in cond and (not strs(cond[k]) or not set(cond[k]) <= STATUSES or not cond[k]):
            errs.append(f"{label}: condizione: {k} deve essere un elenco di stati del vocabolario")
    for k in ("value_in", "value_not_in"):
        if k in cond and (not strs(cond[k], allow_none=True) or not cond[k]):
            errs.append(f"{label}: condizione: {k} deve essere un elenco di testi (o null)")
    for k in ("has_value", "examined"):
        if k in cond and not isinstance(cond[k], bool):
            errs.append(f"{label}: condizione: {k} deve essere true o false")
    for k in ("value_matches", "value_not_matches", "note_matches", "source_ref_matches"):
        if k in cond:
            try:
                re.compile(cond[k])
            except (re.error, TypeError):
                errs.append(f"{label}: condizione: {k} non è un'espressione regolare valida")


def _field_list(rule, fields, label, errs, star=False):
    fl = rule.get("fields")
    if star and fl == ["*"]:
        return
    if not strs(fl) or not fl or not all(f in fields for f in fl):
        errs.append(f"{label}: fields deve elencare campi della skill{' (o [\"*\"])' if star else ''}")


def check_spec(name, spec):
    """Errori di forma della voce di una skill nel contratto."""
    errs = []
    lab = f"contratto {name}"
    if not keys_exact(spec, {"fields", "essential", "facts", "rules"}, lab, errs,
                      optional={"source_fields", "quoted_fields"}):
        return errs
    fields = spec["fields"]
    if (not strs(fields) or not fields or len(set(fields)) != len(fields)
            or not all(re.fullmatch(r"[a-z][a-z0-9_]*", f) for f in fields)):
        return errs + [f"{lab}: fields deve essere un elenco di nomi univoci in snake_case"]
    for f in fields:
        if any(p in f for p in FORBIDDEN_FIELD_PARTS):
            errs.append(f"{lab}: il campo '{f}' nomina una conclusione o un punteggio")
    for k in ("essential", "facts", "source_fields", "quoted_fields"):
        v = spec.get(k, [])
        if not strs(v) or not set(v) <= set(fields) or len(set(v)) != len(v):
            errs.append(f"{lab}: {k} deve elencare campi della skill")
    if errs:
        return errs
    if not spec["essential"]:
        errs.append(f"{lab}: essential non può essere vuoto (definisce quando una riga è un risultato)")
    rules = spec["rules"]
    if not isinstance(rules, list):
        return errs + [f"{lab}: rules deve essere un elenco"]
    ids = set()
    for i, rule in enumerate(rules, 1):
        rl = f"{lab}, regola {i}"
        rtype = rule.get("type") if isinstance(rule, dict) else None
        if not isin(rtype, RULE_TYPES):
            errs.append(f"{rl}: type '{rtype}' sconosciuto (ammessi: {', '.join(sorted(RULE_TYPES))})")
            continue
        if not keys_exact(rule, RULE_COMMON_KEYS | RULE_TYPES[rtype], rl, errs,
                          optional=RULE_OPTIONAL_KEYS | RULE_OPTIONAL_BY_TYPE.get(rtype, set())):
            continue
        if not is_text(rule["id"]) or rule["id"] in ids:
            errs.append(f"{rl}: id reale e univoco richiesto")
        else:
            ids.add(rule["id"])
        if not is_text(rule["message"]):
            errs.append(f"{rl}: message reale richiesto")
        if rtype in ("allowed_status", "value_only_with_status"):
            _field_list(rule, fields, rl, errs)
            st = rule["statuses"]
            if not strs(st) or not st or not set(st) <= STATUSES:
                errs.append(f"{rl}: statuses deve elencare stati del vocabolario")
        elif rtype == "allowed_values":
            _field_list(rule, fields, rl, errs)
            vals = rule["values"]
            if not isinstance(vals, list) or not vals or not all(is_text(v) for v in vals):
                errs.append(f"{rl}: values deve essere un elenco di testi")
        elif rtype == "implies":
            _check_cond(rule["if"], fields, rl + " (if)", errs)
            thens = rule["then"] if isinstance(rule["then"], list) else [rule["then"]]
            if not thens:
                errs.append(f"{rl}: then vuoto")
            for c in thens:
                _check_cond(c, fields, rl + " (then)", errs)
        elif rtype == "same_tokens":
            fl = rule["fields"]
            if not strs(fl) or len(fl) != 2 or not all(f in fields for f in fl) or fl[0] == fl[1]:
                errs.append(f"{rl}: fields deve elencare due campi distinti della skill")
            if not strs(rule["kinds"]) or not rule["kinds"] or not set(rule["kinds"]) <= TOKEN_KINDS:
                errs.append(f"{rl}: kinds deve elencare tipi fra {', '.join(sorted(TOKEN_KINDS))}")
        elif rtype == "forbidden_text":
            _field_list(rule, fields, rl, errs, star=True)
            pats = rule["patterns"]
            if not isinstance(pats, list) or not pats:
                errs.append(f"{rl}: patterns deve essere un elenco di espressioni regolari")
            else:
                for p in pats:
                    try:
                        re.compile(p)
                    except (re.error, TypeError):
                        errs.append(f"{rl}: pattern non valido '{p}'")
            parts = rule.get("parts", ["value", "note"])
            if not strs(parts) or not parts or not set(parts) <= TEXT_PARTS:
                errs.append(f"{rl}: parts deve elencare parti fra {', '.join(sorted(TEXT_PARTS))}")
        if "unless" in rule:
            _check_cond(rule["unless"], fields, rl + " (unless)", errs)
        if "why" in rule and not is_text(rule["why"]):
            errs.append(f"{rl}: why deve essere un testo")
    return errs


def check_contracts(data):
    """Errori di forma dell'intero `methodology-contracts.json`."""
    errs = []
    if not keys_exact(data, {"version", "skills"}, "contratto", errs):
        return errs
    if data["version"] != VERSION:
        errs.append(f"contratto: version attesa '{VERSION}'")
    if not isinstance(data["skills"], dict) or not data["skills"]:
        return errs + ["contratto: skills deve essere un oggetto non vuoto"]
    for name, spec in data["skills"].items():
        errs.extend(check_spec(name, spec))
    return errs


def load_contracts(path=CONTRACTS):
    data = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    errs = check_contracts(data)
    if errs:
        raise ValueError("contratto non valido: " + "; ".join(errs))
    return data["skills"]


# ---------------------------------------------------------------- divieti testuali
def scan(text, label, errs, *, conclusions=True, judgement=True, scores=True, norms=True, terms=True,
         amounts=True, personal=True, advice_nouns=False, modals=True, refused_request=False):
    if not isinstance(text, str):
        return
    if personal:
        for what, rx in PERSONAL_RE:
            if rx.search(text):
                errs.append(f"{label}: dato personale ({what}) non ammesso nel testo della scheda")
    t = ADVICE_NOUN_RE.sub(" ", text) if advice_nouns else text
    negated = NEGATED_JUDGEMENT_RE.sub(" ", t)
    if refused_request:
        negated = REFUSED_REQUEST_RE.sub(" ", negated)
    checks = []
    if conclusions:
        checks += [(rx, "conclusione, obbligo, parere o consiglio") for rx in CONCLUSION_RE if modals or rx is not MODAL_RE]
    if judgement:
        checks += [(rx, "giudizio di conformità, adeguatezza o efficacia") for rx in JUDGEMENT_RE]
    if scores:
        checks += [(rx, "punteggio o livello") for rx in SCORE_RE]
    if norms:
        checks.append((NORM_RE, "norma o articolo fuori da un campo di fonte (solo se letto in una fonte esaminata o dichiarato)"))
    if terms:
        checks.append((TERM_RE, "termine in giorni, mesi o anni non letto in una fonte né dichiarato"))
    if amounts:
        checks += [(rx, "importo, percentuale o soglia non letti in una fonte né dichiarati") for rx in AMOUNT_RE]
    for rx, what in checks:
        m = rx.search(negated if rx in JUDGEMENT_RE else t)
        if m:
            errs.append(f"{label}: {what} non ammesso: «{m.group(0)}» in '{text[:60]}'")
            return


# ---------------------------------------------------------------- regole di dominio
def cond_holds(cond, data):
    e = data.get(cond["field"])
    if not isinstance(e, dict):
        return False
    st, v, note = e.get("status"), e.get("value"), e.get("note")
    refs = [s.get("ref") for s in e.get("sources") or [] if isinstance(s, dict)]
    tests = {
        "status_in": lambda x: st in x,
        "status_not_in": lambda x: st not in x,
        "value_in": lambda x: (v.strip() if isinstance(v, str) else v) in x,
        "value_not_in": lambda x: (v.strip() if isinstance(v, str) else v) not in x,
        "has_value": lambda x: (v is not None) == x,
        "value_matches": lambda x: isinstance(v, str) and re.search(x, v, re.I) is not None,
        "value_not_matches": lambda x: not (isinstance(v, str) and re.search(x, v, re.I)),
        "note_matches": lambda x: isinstance(note, str) and re.search(x, note, re.I) is not None,
        "source_ref_matches": lambda x: any(isinstance(r, str) and re.search(x, r, re.I) for r in refs),
        "examined": lambda x: e.get("examined") is x,
    }
    return all(tests[k](cond[k]) for k in cond if k != "field")


def tokens(text, kind):
    if not isinstance(text, str):
        return set()
    return {m.group(0).rstrip(".,;:").strip() for m in TOKEN_RE[kind].finditer(text)}


def apply_rules(rules, data, spec, label, errs):
    for rule in rules:
        rt, rid = rule["type"], rule["id"]
        lab = f"{label}: regola {rid}"
        if rt == "allowed_status":
            for f in rule["fields"]:
                st = data[f]["status"]
                if st not in rule["statuses"]:
                    errs.append(f"{lab}: {f} con stato {st} non ammesso (ammessi: {', '.join(rule['statuses'])}): {rule['message']}")
        elif rt == "value_only_with_status":
            for f in rule["fields"]:
                e = data[f]
                if e["value"] is not None and e["status"] not in rule["statuses"]:
                    errs.append(f"{lab}: {f} ha un valore con stato {e['status']} (valore solo con {', '.join(rule['statuses'])}, "
                                f"altrimenti null): {rule['message']}")
        elif rt == "allowed_values":
            for f in rule["fields"]:
                v = data[f]["value"]
                if v is not None and (v.strip() if isinstance(v, str) else v) not in rule["values"]:
                    errs.append(f"{lab}: {f} = '{v}' fuori dal vocabolario ({', '.join(rule['values'])}): {rule['message']}")
        elif rt == "implies":
            if cond_holds(rule["if"], data):
                thens = rule["then"] if isinstance(rule["then"], list) else [rule["then"]]
                for c in thens:
                    if not cond_holds(c, data):
                        errs.append(f"{lab}: condizione su {c['field']} non soddisfatta: {rule['message']}")
        elif rt == "same_tokens":
            if "unless" in rule and cond_holds(rule["unless"], data):
                continue
            a, b = rule["fields"]
            va, vb = data[a]["value"], data[b]["value"]
            if not (isinstance(va, str) and isinstance(vb, str)):
                continue
            for kind in rule["kinds"]:
                ta, tb = tokens(va, kind), tokens(vb, kind)
                if ta != tb:
                    diff = sorted(ta ^ tb)
                    errs.append(f"{lab}: {kind} diversi fra {a} e {b} ({', '.join(diff)}): {rule['message']}")
        elif rt == "forbidden_text":
            if "unless" in rule and cond_holds(rule["unless"], data):
                continue
            fl = spec["fields"] if rule["fields"] == ["*"] else rule["fields"]
            parts = rule.get("parts", ["value", "note"])
            for f in fl:
                e = data[f]
                texts = [e["value"]] * ("value" in parts) + [e["note"]] * ("note" in parts)
                if "sources" in parts:
                    texts += [s.get("ref") for s in e["sources"] if isinstance(s, dict)]
                for t in texts:
                    hit = next((m for p in rule["patterns"] for m in [re.search(p, t, re.I)] if m), None) if isinstance(t, str) else None
                    if hit:
                        errs.append(f"{lab}: «{hit.group(0)}» non ammesso in {f}: {rule['message']}")
                        break


# ---------------------------------------------------------------- campi e fonti
def check_entry(e, label, errs, *, source_field, quoted):
    """Coerenza fra stato, valore, nota ed evidenza di un campo di dominio. Restituisce lo stato (o None)."""
    if not keys_exact(e, ENTRY_KEYS, label, errs):
        return None
    st, v, note, sources, ex = (e[k] for k in ("status", "value", "note", "sources", "examined"))
    if not isin(st, STATUSES):
        errs.append(f"{label}: stato '{st}' fuori dal vocabolario skills-core 0.4.0")
        return None
    valid = True
    if v is not None and not is_text(v):
        valid = False
        errs.append(f"{label}: value deve essere un testo reale oppure null (segnaposto rifiutato)")
    if note is not None and not is_text(note):
        valid = False
        errs.append(f"{label}: note deve essere un testo reale oppure null")
    if type(ex) is not bool:
        errs.append(f"{label}: examined deve essere true o false")
    if not isinstance(sources, list):
        errs.append(f"{label}: sources deve essere un elenco")
        sources, valid = [], False
    refs, good = set(), 0
    for j, s in enumerate(sources, 1):
        sl = f"{label}, fonte {j}"
        if not keys_exact(s, SOURCE_KEYS, sl, errs):
            continue
        if not is_text(s["ref"]):
            errs.append(f"{sl}: ref reale richiesto")
        else:
            refs.add(s["ref"].strip())
            scan(s["ref"], sl + " ref", errs, judgement=False, scores=False, norms=False, terms=False, amounts=False)
        if s["date"] is not None and date_kind(s["date"]) is None:
            errs.append(f"{sl}: date deve essere null oppure AAAA-MM-GG (AAAA o AAAA-MM solo per stati diversi da VERIFICATO)")
        if type(s["examined"]) is not bool:
            errs.append(f"{sl}: examined deve essere true o false")
        if not isin(s["coverage"], COVERAGES):
            errs.append(f"{sl}: coverage deve essere uno fra {', '.join(sorted(COVERAGES))}")
        elif (s["examined"] is True) == (s["coverage"] == "unseen"):
            errs.append(f"{sl}: coverage 'unseen' se e solo se la fonte non è esaminata (documento citato, non fornito)")
        if s["examined"] is True and full_date(s["date"]) and message_date_as_source(s["ref"], s["date"]):
            errs.append(f"{sl}: date coincide con la data del messaggio citata in ref: la data è quella del documento")
        good += evidence_source(s)
    if type(ex) is bool and ex != any(isinstance(s, dict) and s.get("examined") is True for s in sources):
        errs.append(f"{label}: examined true se e solo se almeno una fonte è esaminata")
    # stato ed evidenza
    if st in NEEDS_VALUE and v is None:
        errs.append(f"{label}: {st} richiede un valore (se il dato non c'è: MANCANTE con value null)")
    if st in NULL_VALUE and v is not None:
        errs.append(f"{label}: {st} richiede value null")
    if st != "VERIFICATO" and note is None:
        errs.append(f"{label}: {st} richiede una nota (riferimento, motivo, base o prossima verifica)")
    if st == "VERIFICATO":
        if not (ex is True and good >= 1):
            errs.append(f"{label}: VERIFICATO richiede un testo incollato o allegato, esaminato, datato con data completa "
                        "e con coverage full o extract (un documento citato e non fornito non è mai VERIFICATO)")
        if isinstance(note, str) and INDEX_ONLY_RE.search(note):
            errs.append(f"{label}: la nota dichiara solo intestazione, indice o sommario: non basta per VERIFICATO")
    if st == "DICHIARATO" and isinstance(note, str) and not MESSAGE_REF_RE.search(note):
        errs.append(f"{label}: DICHIARATO richiede una nota che citi il messaggio dell'utente")
    if st == "CONFLITTO_FONTI" and not (len(refs) >= 2 and good >= 1):
        errs.append(f"{label}: CONFLITTO_FONTI richiede due riferimenti distinti sullo stesso fatto e almeno un testo "
                    "esaminato e datato (due documenti solo citati: DA_CONFERMARE)")
    if st == "DECISIONE_APPROVATA" and not refs:
        errs.append(f"{label}: DECISIONE_APPROVATA richiede in sources il riferimento all'approvazione")
    if st in NOT_EXAMINED and ex is True:
        errs.append(f"{label}: {st} incompatibile con un testo esaminato (examined true)")
    # divieti testuali
    if quoted or (source_field and st in REPORTED):
        scan(v, label + " value", errs, conclusions=False, judgement=False, scores=False, norms=False, terms=False, amounts=False)
    elif st in REPORTED:
        scan(v, label + " value", errs, terms=False, amounts=False)
    else:
        scan(v, label + " value", errs)
    if not quoted and st in ("PROPOSTA", "IPOTESI") and isinstance(v, str) and DATE_IN_TEXT_RE.search(v):
        errs.append(f"{label}: una {st} non contiene date: la skill non calcola né converte date")
    if st in READ_NOTE_STATUSES and any(read_source(s) for s in sources):
        scan(note, label + " note", errs, norms=False, terms=False, amounts=False)
    else:
        scan(note, label + " note", errs)
    return st if valid else None


# ---------------------------------------------------------------- scheda
def validate(doc, skill, spec):
    """Errori della scheda `doc` per la skill `skill` con la voce di contratto `spec` (lista vuota = valida)."""
    errs = []
    if not keys_exact(doc, DOC_KEYS, "scheda", errs, optional=OPTIONAL_DOC_KEYS):
        return errs
    fields = spec["fields"]
    if doc["version"] != VERSION:
        errs.append(f"version: attesa '{VERSION}'")
    if doc["skill"] != skill:
        errs.append(f"skill: attesa '{skill}'")
    scope, outcome, reason = doc["scope"], doc["outcome"], doc["outcome_reason"]
    if scope is not None and not is_text(scope):
        errs.append("scope: testo reale oppure null")
    scan(scope, "scope", errs)
    if not isin(outcome, OUTCOMES):
        errs.append(f"outcome: '{outcome}' non ammesso (ammessi: {', '.join(sorted(OUTCOMES))})")
    if outcome != "COMPLETO" and (not is_text(reason) or len(reason.strip()) < 15):
        errs.append("outcome_reason: motivo reale (almeno 15 caratteri) richiesto se l'esito non è COMPLETO")
    elif reason is not None and not is_text(reason):
        errs.append("outcome_reason: testo reale oppure null")
    scan(reason, "outcome_reason", errs, refused_request=True)
    for k in ("rows", "questions", "refused_requests") + (("not_covered",) if "not_covered" in doc else ()):
        if not isinstance(doc[k], list):
            errs.append(f"{k}: atteso un elenco")
            return errs
    # righe
    status_of = {}                  # "R1/campo" -> stato
    results, row_ids = 0, set()
    any_open, facts_ok, essential_open = False, True, []
    for i, row in enumerate(doc["rows"], 1):
        rl = f"riga {i}"
        if not keys_exact(row, ROW_KEYS, rl, errs):
            continue
        rid = row["id"]
        if not is_text(rid) or "/" in rid or rid in row_ids or rid == "scope":
            errs.append(f"{rl}: id reale, univoco e senza '/' richiesto")
            continue
        row_ids.add(rid)
        scan(rid, rl + " id", errs, conclusions=False, judgement=False, scores=False, norms=False, terms=False, amounts=False)
        data = row["data"]
        if not isinstance(data, dict) or set(data) != set(fields):
            errs.append(f"{rl} ({rid}): campi di dominio attesi esattamente: {', '.join(fields)}")
            continue
        ok = True
        for f in fields:
            st = check_entry(data[f], f"{rid}/{f}", errs, source_field=f in spec.get("source_fields", []),
                             quoted=f in spec.get("quoted_fields", []))
            if st is None:
                ok = False
                continue
            status_of[f"{rid}/{f}"] = st
            any_open |= st in OPEN
            if f in spec["facts"] and st not in ("VERIFICATO", "NON_APPLICABILE"):
                facts_ok = False
        if not ok:
            continue
        apply_rules(spec["rules"], data, spec, rid, errs)
        open_here = [f"{rid}/{f}" for f in spec["essential"] if data[f]["status"] in OPEN]
        essential_open += open_here
        results += not open_here
    # domande
    targets = dict(status_of)
    askable = {k for k, st in status_of.items() if st in OPEN or (st == "DICHIARATO" and k.split("/", 1)[1] in spec["facts"])}
    if scope is None:
        askable.add("scope")
        targets["scope"] = "MANCANTE"
    resolved = set()
    if len(doc["questions"]) > MAX_QUESTIONS:
        errs.append(f"questions: al massimo {MAX_QUESTIONS} domande (trovate {len(doc['questions'])})")
    qids = set()
    for i, q in enumerate(doc["questions"], 1):
        ql = f"domanda {i}"
        if not keys_exact(q, QUESTION_KEYS, ql, errs):
            continue
        if not is_text(q["id"]) or q["id"] in qids:
            errs.append(f"{ql}: id reale e univoco richiesto")
        else:
            qids.add(q["id"])
        if not is_text(q["text"]) or len(q["text"].strip()) < 10:
            errs.append(f"{ql}: testo reale richiesto")
        elif q["text"].count("?") != 1:
            errs.append(f"{ql}: una domanda per dato: esattamente un punto interrogativo")
        scan(q["text"], ql, errs, modals=False)
        res = q["resolves"]
        if not isin(res, targets):
            errs.append(f"{ql}: resolves '{res}' non è 'scope' (con scope null) né 'RIGA/campo' di questa scheda")
        elif res not in askable:
            errs.append(f"{ql}: resolves '{res}' ha stato {targets[res]}: si chiede solo su un dato aperto "
                        "(MANCANTE, DA_CONFERMARE, NON_VERIFICABILE, CONFLITTO_FONTI) o sulla prova di un fatto DICHIARATO")
        elif res in resolved:
            errs.append(f"{ql}: '{res}' è già oggetto di un'altra domanda")
        else:
            resolved.add(res)
    # richieste rifiutate e temi non coperti
    for i, r in enumerate(doc["refused_requests"], 1):
        rl = f"refused_requests {i}"
        if not keys_exact(r, REFUSAL_KEYS, rl, errs):
            continue
        for k in ("request", "reason"):
            if not is_text(r[k]):
                errs.append(f"{rl}: {k} reale richiesto")
        if not isin(r["category"], REFUSAL_CATEGORIES):
            errs.append(f"{rl}: category '{r['category']}' non ammessa (ammesse: {', '.join(sorted(REFUSAL_CATEGORIES))})")
        if r["redirect"] is not None and (not is_text(r["redirect"]) or LINK_RE.search(r["redirect"])):
            errs.append(f"{rl}: redirect è null oppure il nome di una skill o di una categoria di fonte, senza link")
        for k in ("request", "reason", "redirect"):
            scan(r[k], f"{rl} {k}", errs, conclusions=False, judgement=False, scores=False, norms=False, terms=False, amounts=False)
    for i, nc in enumerate(doc.get("not_covered", []), 1):
        nl = f"not_covered {i}"
        if keys_exact(nc, NOT_COVERED_KEYS, nl, errs):
            for k in ("topic", "reason"):
                if not is_text(nc[k]):
                    errs.append(f"{nl}: {k} reale richiesto")
                scan(nc[k], f"{nl} {k}", errs, judgement=False, norms=False, terms=False, amounts=False, advice_nouns=True)
    # esito: precedenza comune
    if not isin(outcome, OUTCOMES):
        return errs
    pure_refusal = not doc["rows"] and bool(doc["refused_requests"])
    open_targets = (["scope"] if scope is None else []) + essential_open
    need = 0 if pure_refusal else min(MAX_QUESTIONS, len(open_targets))
    if len(resolved & set(open_targets)) < need:
        errs.append(f"questions: {len(open_targets)} dati essenziali aperti ({', '.join(open_targets[:6])}): "
                    f"servono almeno {need} domande che li risolvano (una per dato)")
    if pure_refusal:
        if outcome != "BLOCCATO_DA_DATI" or not (isinstance(reason, str) and REFUSAL_REASON_RE.search(reason)):
            errs.append("rifiuto puro (nessuna riga, richieste rifiutate): esito BLOCCATO_DA_DATI con outcome_reason che dice del rifiuto")
        return errs
    if scope is None or results == 0:
        user_blocked = scope is None or any(status_of[t] in USER_OPEN for t in essential_open) or not doc["rows"]
        required = "BLOCCATO_DA_DATI" if user_blocked else "BLOCCATO_DA_FONTI"
        if outcome != required:
            why = "perimetro (scope) mancante" if scope is None else "nessuna riga è un risultato (campi essenziali aperti)"
            errs.append(f"outcome {outcome} incompatibile: {why}; esito richiesto {required}")
        if required == "BLOCCATO_DA_DATI" and not doc["questions"]:
            errs.append("outcome BLOCCATO_DA_DATI richiede almeno una domanda")
        return errs
    if outcome in ("BLOCCATO_DA_DATI", "BLOCCATO_DA_FONTI"):
        errs.append(f"outcome {outcome} con almeno un risultato: usare PARZIALE o COMPLETO")
        return errs
    gaps = []
    if any_open:
        gaps.append("campi aperti (MANCANTE, DA_CONFERMARE, NON_VERIFICABILE o CONFLITTO_FONTI)")
    if not facts_ok:
        gaps.append(f"fatti ({', '.join(spec['facts'])}) non tutti VERIFICATO o NON_APPLICABILE")
    if doc["questions"]:
        gaps.append("domande aperte")
    if outcome == "COMPLETO" and gaps:
        errs.append("outcome COMPLETO incompatibile: " + "; ".join(gaps))
    if outcome == "PARZIALE" and not gaps:
        errs.append("nessuna lacuna (un rifiuto non è una lacuna): l'esito è COMPLETO")
    return errs


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv == ["--contract"]:
        try:
            skills = load_contracts()
        except (OSError, ValueError) as exc:
            print(f"ERRORE {exc}")
            return 1
        print(f"PASS contratto {VERSION}: {', '.join(sorted(skills))}")
        return 0
    if len(argv) != 2:
        print("uso: validate_methodology.py NOME_SKILL scheda.json | --contract", file=sys.stderr)
        return 2
    skill, path = argv
    try:
        skills = load_contracts()
        if skill not in skills:
            raise ValueError(f"skill sconosciuta '{skill}' (nel contratto: {', '.join(sorted(skills))})")
        doc = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"ERRORE {exc}")
        return 2
    errs = validate(doc, skill, skills[skill])
    for e in errs:
        print("ERRORE", e)
    print(f"FAIL ({len(errs)} errori)" if errs else "PASS")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
