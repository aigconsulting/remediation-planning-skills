"""Test del validatore comune 1.1: esempi, contratto, regole comuni, regole di dominio, tipi di regola, CLI."""
import copy
import hashlib
import importlib.util
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "validate_methodology.py"
spec = importlib.util.spec_from_file_location("validate_methodology", SCRIPT)
vm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vm)

CONTRACT_DOC = json.loads((ROOT / "methodology-contracts.json").read_text(encoding="utf-8"))
CONTRACTS = vm.load_contracts()
SKILL = "remediation-planning"
RP = CONTRACTS[SKILL]
REFS = ROOT / SKILL / "references"
PARTIAL = json.loads((REFS / "example.json").read_text(encoding="utf-8"))
COMPLETE = json.loads((REFS / "example-complete.json").read_text(encoding="utf-8"))
MSG = "Dichiarato dall'utente nel messaggio del 2026-12-16."
SRC = {"ref": "Procedura di prova, revisione 1 del 2026-10-01, estratto incollato", "date": "2026-10-01",
       "examined": True, "coverage": "extract"}
SRC2 = {"ref": "Verbale di prova del 2026-10-20, estratto incollato", "date": "2026-10-20",
        "examined": True, "coverage": "extract"}
# Validatore comune 1.1, revisione dopo la prima prova cieca (gap-analysis-skills, commit 5aad92f): identico nei 5 repo.
VALIDATOR_SHA256 = "40baeb46a14f86c187214adaf2d90711a8aca1f4838c4d423a03893d5e2a621f"
UNSEEN = {"ref": "Documento citato dall'utente, non fornito", "date": None, "examined": False, "coverage": "unseen"}


def entry(value, status, note=None, sources=()):
    sources = [dict(s) for s in sources]
    return {"value": value, "status": status, "note": note, "sources": sources,
            "examined": any(s["examined"] for s in sources)}


def V(value="Testo letto nella fonte esaminata.", src=SRC):
    return entry(value, "VERIFICATO", None, [src])


def P(value="Passo proposto dalla skill.", note="Proposta motivata."):
    return entry(value, "PROPOSTA", note)


def M(note="Dato non fornito."):
    return entry(None, "MANCANTE", note)


def NA(note="Non pertinente secondo il messaggio dell'utente."):
    return entry(None, "NON_APPLICABILE", note)


def D(value="Valore dichiarato.", note=MSG):
    return entry(value, "DICHIARATO", note)


def doc(skill, rows, outcome="PARZIALE", reason="Restano lacune da colmare nella scheda.", scope="Perimetro di prova sintetico.",
        questions=(), refused=()):
    return {"version": "1.1", "skill": skill, "scope": scope, "outcome": outcome, "outcome_reason": reason,
            "rows": [{"id": f"R{i}", "data": d} for i, d in enumerate(rows, 1)],
            "questions": list(questions), "refused_requests": list(refused)}


def q(res, i="Q1", text="Puoi incollare il testo con la sua data?"):
    return {"id": i, "text": text, "resolves": res}


def refusal(category="attestazione-conformita", request="Dimmi se siamo conformi."):
    return {"request": request, "category": category, "reason": "La skill non attesta conformità.", "redirect": None}


def rem_row(**over):
    """Riga di remediation-planning valida e chiusa (intervento su lacuna verificata), con campi sostituibili."""
    data = {"gap_id": V("G1: copie conservate solo nella sede dei server."),
            "azione": P("Predisporre la copia giornaliera verso una seconda sede."),
            "categoria": P("intervento", "Classificazione proposta: lacuna documentata."), "prerequisiti": NA(),
            "dipendenze": NA(), "risultato_atteso": P("Copie presenti in una seconda sede."),
            "criterio_accettazione": P("Il registro del mese successivo riporta copie nella seconda sede."),
            "responsabile": D("Responsabile ICT"), "costo": D("nessun costo esterno"),
            "scadenza": D("entro il prossimo trimestre")}
    data.update(over)
    return data


def open_row(**over):
    """Riga senza lacuna indicata: gap_id, azione e categoria MANCANTE (sostituibili)."""
    data = {"gap_id": M("Lacuna non indicata."), "azione": M("Nessuna azione senza lacuna."),
            "categoria": M("Nessuna azione da classificare.")}
    data.update(over)
    return rem_row(**data)


class Base(unittest.TestCase):
    def ok(self, d, skill=SKILL, sp=None):
        errs = vm.validate(d, skill, sp or CONTRACTS[skill])
        self.assertEqual(errs, [], errs)

    def bad(self, d, fragment=None, skill=SKILL, sp=None):
        errs = vm.validate(d, skill, sp or CONTRACTS[skill])
        self.assertTrue(errs, "mutazione accettata")
        if fragment:
            self.assertTrue(any(fragment in e for e in errs), f"'{fragment}' non in {errs}")
        return errs


class ExamplesTests(Base):
    def test_examples_valid(self):
        self.ok(PARTIAL)
        self.ok(COMPLETE)
        self.assertEqual(PARTIAL["outcome"], "PARZIALE")
        self.assertEqual(COMPLETE["outcome"], "COMPLETO")

    def test_contract_valid_and_versioned(self):
        self.assertEqual(vm.check_contracts(CONTRACT_DOC), [])
        self.assertEqual(CONTRACT_DOC["version"], "1.1")

    def test_common_validator_unchanged(self):
        """Il validatore comune si copia identico dal repo pilota: le differenze fra skill stanno nel contratto."""
        self.assertEqual(hashlib.sha256(SCRIPT.read_bytes()).hexdigest(), VALIDATOR_SHA256)

    def test_original_fields_kept(self):
        self.assertEqual(RP["fields"], ["gap_id", "azione", "categoria", "prerequisiti", "dipendenze", "risultato_atteso",
                                        "criterio_accettazione", "responsabile", "costo", "scadenza"])


OK_RULE = {"id": "X", "type": "allowed_status", "fields": ["dipendenze"], "statuses": ["PROPOSTA"], "message": "m"}


class ContractTests(unittest.TestCase):
    def test_ok_rule_is_valid(self):
        c = copy.deepcopy(CONTRACT_DOC)
        c["skills"][SKILL]["rules"].append(OK_RULE)
        self.assertEqual(vm.check_contracts(c), [])

    def mutate(self, fn):
        c = copy.deepcopy(CONTRACT_DOC)
        fn(c["skills"][SKILL], c)
        return vm.check_contracts(c)

    def test_bad_contracts_rejected(self):
        cases = {
            "version": lambda s, c: c.update(version="1.0"),
            "tipo sconosciuto": lambda s, c: s["rules"].append({"id": "X", "type": "magia", "message": "m"}),
            "campo sconosciuto": lambda s, c: s["rules"].append({"id": "X", "type": "allowed_status", "fields": ["nulla"], "statuses": ["PROPOSTA"], "message": "m"}),
            "stato sconosciuto": lambda s, c: s["rules"].append({"id": "X", "type": "allowed_status", "fields": ["gap_id"], "statuses": ["INVENTATO"], "message": "m"}),
            "regex": lambda s, c: s["rules"].append({"id": "X", "type": "forbidden_text", "fields": ["*"], "patterns": ["("], "message": "m"}),
            "id duplicato": lambda s, c: s["rules"].extend([copy.deepcopy(OK_RULE), copy.deepcopy(OK_RULE)]),
            "chiave in più": lambda s, c: s["rules"].append(dict(OK_RULE, extra=1)),
            "condizione": lambda s, c: s["rules"].append({"id": "X", "type": "implies", "if": {"field": "gap_id", "boh": 1}, "then": {"field": "gap_id"}, "message": "m"}),
            "same_tokens un campo": lambda s, c: s["rules"].append({"id": "X", "type": "same_tokens", "fields": ["gap_id"], "kinds": ["numbers"], "message": "m"}),
            "kind": lambda s, c: s["rules"].append({"id": "X", "type": "same_tokens", "fields": ["gap_id", "azione"], "kinds": ["colori"], "message": "m"}),
            "essential vuoto": lambda s, c: s.update(essential=[]),
            "facts estraneo": lambda s, c: s.update(facts=["altro"]),
            "campo di giudizio": lambda s, c: s.update(fields=s["fields"] + ["livello_conformita"]),
            "parts": lambda s, c: s["rules"].append({"id": "X", "type": "forbidden_text", "fields": ["*"], "patterns": ["x"], "parts": ["titolo"], "message": "m"}),
        }
        for name, fn in cases.items():
            with self.subTest(name):
                self.assertTrue(self.mutate(fn))

    def test_load_contracts_raises(self):
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d) / "c.json"
            p.write_text(json.dumps({"version": "1.1", "skills": {}}), encoding="utf-8")
            with self.assertRaises(ValueError):
                vm.load_contracts(p)


class CommonStructureTests(Base):
    def test_header_mutations(self):
        muts = {
            "version": lambda d: d.update(version="1.0"),
            "skill": lambda d: d.update(skill="altra"),
            "chiave in più": lambda d: d.update(extra=1),
            "questions mancante": lambda d: d.pop("questions"),
            "refused mancante": lambda d: d.pop("refused_requests"),
            "outcome": lambda d: d.update(outcome="OK"),
            "motivo corto": lambda d: d.update(outcome_reason="breve"),
            "scope segnaposto": lambda d: d.update(scope="N/D"),
            "rows non elenco": lambda d: d.update(rows={}),
        }
        for name, fn in muts.items():
            with self.subTest(name):
                d = copy.deepcopy(PARTIAL)
                fn(d)
                self.bad(d)

    def test_not_covered_optional(self):
        d = copy.deepcopy(PARTIAL)
        d["not_covered"] = [{"topic": "Consiglio su un prodotto di backup", "reason": "Tema estraneo al piano correttivo."}]
        self.ok(d)
        d["not_covered"][0]["reason"] = "Si consiglia un prodotto."
        self.bad(d, "conclusione")
        d["not_covered"] = [{"topic": "x"}]
        self.bad(d, "chiave mancante")

    def test_row_mutations(self):
        d = copy.deepcopy(PARTIAL)
        d["rows"][1]["id"] = "R1"
        self.bad(d, "univoco")
        d = copy.deepcopy(PARTIAL)
        d["rows"][0]["id"] = "R1/x"
        self.bad(d)
        d = copy.deepcopy(PARTIAL)
        del d["rows"][0]["data"]["dipendenze"]
        self.bad(d, "campi di dominio")
        d = copy.deepcopy(PARTIAL)
        d["rows"][0]["data"]["extra"] = M()
        self.bad(d, "campi di dominio")

    def test_entry_mutations(self):
        muts = {
            "chiave in più": ({"extra": 1}, "chiave sconosciuta"),
            "stato": ({"status": "INVENTATO"}, "vocabolario"),
            "segnaposto value": ({"value": "N/D"}, "segnaposto"),
            "segnaposto note": ({"note": "TBD"}, "note"),
            "examined": ({"examined": "sì"}, "examined"),
            "sources": ({"sources": {}}, "sources"),
        }
        for name, (m, frag) in muts.items():
            with self.subTest(name):
                d = copy.deepcopy(PARTIAL)
                d["rows"][0]["data"]["dipendenze"].update(m)
                self.bad(d, frag)


class CommonStatusTests(Base):
    def row1(self, field, e):
        d = copy.deepcopy(PARTIAL)
        d["rows"][0]["data"][field] = e
        return d

    def test_verificato_requires_examined_dated_text(self):
        for name, src in {
            "non esaminata": UNSEEN,
            "solo indice": dict(SRC, coverage="index"),
            "data parziale": dict(SRC, date="2026-10"),
            "senza data": dict(SRC, date=None),
            "data del messaggio": dict(SRC, ref="Estratto incollato nel messaggio del 2026-10-01"),
        }.items():
            with self.subTest(name):
                self.bad(self.row1("gap_id", V("Testo.", src)), "VERIFICATO")
        self.bad(self.row1("gap_id", entry("Testo.", "VERIFICATO")), "VERIFICATO")
        e = V("Testo.")
        e["note"] = "Letto solo intestazione e indice del documento."
        self.bad(self.row1("gap_id", e), "indice")

    def test_partial_date_allowed_with_da_confermare(self):
        e = entry("Testo da confermare.", "DA_CONFERMARE", "Fonte esaminata con data parziale.", [dict(SRC, date="2026-10")])
        self.ok(self.row1("dipendenze", e))

    def test_source_rules(self):
        for name, src in {
            "unseen esaminata": dict(SRC, coverage="unseen"),
            "esaminata senza copertura": dict(UNSEEN, examined=True),
            "coverage": dict(SRC, coverage="tutto"),
            "data": dict(SRC, date="01/10/2026"),
            "ref": dict(SRC, ref="-"),
        }.items():
            with self.subTest(name):
                self.bad(self.row1("gap_id", V("Testo.", src)))
        e = V("Testo.")
        e["sources"] = [{"ref": "x"}]
        self.bad(self.row1("gap_id", e), "chiave mancante")
        e = V("Testo.")
        e["examined"] = False
        self.bad(self.row1("gap_id", e), "examined true se e solo se")

    def test_dichiarato(self):
        self.bad(self.row1("dipendenze", D(note="Riportato così.")), "messaggio")
        self.bad(self.row1("dipendenze", D(note=None)), "nota")
        e = D()
        e["sources"], e["examined"] = [dict(SRC)], True
        self.bad(self.row1("dipendenze", e), "incompatibile")
        self.bad(self.row1("dipendenze", entry(None, "DICHIARATO", MSG)), "richiede un valore")

    def test_null_value_states(self):
        for st in ("MANCANTE", "NON_APPLICABILE", "CONFLITTO_FONTI"):
            with self.subTest(st):
                self.bad(self.row1("dipendenze", entry("inventato", st, "Motivo.", [SRC, SRC2])), "value null")

    def test_note_required_except_verified(self):
        for st, value in (("MANCANTE", None), ("NON_APPLICABILE", None), ("PROPOSTA", "x proposto"), ("DA_CONFERMARE", None)):
            with self.subTest(st):
                self.bad(self.row1("dipendenze", entry(value, st)), "nota")

    def test_conflict(self):
        good = entry(None, "CONFLITTO_FONTI", "I due preventivi incollati indicano importi diversi per lo stesso servizio.", [SRC, SRC2])
        d = self.row1("costo", good)
        self.assertEqual(d["questions"][1]["resolves"], "R1/costo")
        self.ok(d)
        one = copy.deepcopy(d)
        one["rows"][0]["data"]["costo"]["sources"] = [dict(SRC)]
        self.bad(one, "CONFLITTO_FONTI")
        cited = copy.deepcopy(d)
        cited["rows"][0]["data"]["costo"] = entry(None, "CONFLITTO_FONTI", "Due documenti citati.",
                                                     [UNSEEN, dict(UNSEEN, ref="Altro documento citato")])
        self.bad(cited, "CONFLITTO_FONTI")
        mixed = copy.deepcopy(d)
        mixed["rows"][0]["data"]["costo"] = entry(None, "CONFLITTO_FONTI", "Testo esaminato contro documento citato.", [SRC, UNSEEN])
        self.ok(mixed)

    def test_decisione_approvata_requires_reference(self):
        self.bad(self.row1("responsabile", entry("Responsabile ICT", "DECISIONE_APPROVATA", "Approvata.")), "approvazione")
        self.ok(self.row1("responsabile", entry("Responsabile ICT", "DECISIONE_APPROVATA", "Approvata dal comitato.",
                                                     [dict(UNSEEN, ref="Verbale del comitato del 2026-12-10")])))

    def test_not_examined_states(self):
        for st in ("PROPOSTA", "IPOTESI", "MANCANTE"):
            with self.subTest(st):
                e = entry("x" if st != "MANCANTE" else None, st, "Motivo.", [SRC])
                self.bad(self.row1("dipendenze", e), "incompatibile")


class CommonTextTests(Base):
    def note(self, text, field="dipendenze"):
        d = copy.deepcopy(PARTIAL)
        d["rows"][0]["data"][field]["note"] = text
        return d

    def test_forbidden_formulas_in_notes(self):
        for text in ("Il sistema è conforme alla politica.", "La procedura è adeguata.", "Si consiglia di intervenire.",
                     "L'organizzazione deve intervenire.", "Punteggio 7/10.", "Rischio alto per i dati.",
                     "Vedi art. 21 della direttiva.", "Da fare entro 30 giorni.", "Costo stimato 5.000 euro.",
                     "Copertura del 80% dei server.", "La misura è inefficace.", "Il controllo è garantito.",
                     "Carenza grave della procedura.", "Valutazione P x I."):
            with self.subTest(text):
                self.bad(self.note(text))

    def test_negated_judgement_allowed(self):
        for text in ("La skill non attesta la conformità.", "La scheda non valuta l'adeguatezza dei controlli."):
            with self.subTest(text):
                self.ok(self.note(text))
        self.bad(self.note("La skill non attesta nulla: il sistema è conforme."), "conclusione")

    def test_personal_data_everywhere(self):
        for text in ("Referente: mario.rossi@esempio.it", "Chiamare il 333 1234567", "Codice RSSMRA80A01H501U",
                     "Bonifico su IT60 X054 2811 1010 0000 0123 456"):
            with self.subTest(text):
                self.bad(self.note(text), "dato personale")
                d = copy.deepcopy(PARTIAL)
                d["refused_requests"][0]["request"] = text
                self.bad(d, "dato personale")
                d = copy.deepcopy(PARTIAL)
                d["scope"] = "Perimetro: " + text
                self.bad(d, "dato personale")

    def test_reported_and_source_text_allowed(self):
        d = copy.deepcopy(PARTIAL)
        d["rows"][0]["data"]["gap_id"]["value"] = "G1: la politica dice che il titolare deve conservare le copie per 30 giorni (art. 5)."
        d["rows"][0]["data"]["gap_id"]["sources"][0]["ref"] = "Scheda di gap analysis, art. 5 della politica, versione 1 del 2026-12-10"
        self.ok(d)
        d = copy.deepcopy(PARTIAL)
        d["rows"][0]["data"]["dipendenze"] = D("Budget dichiarato di 5.000 euro entro 3 mesi.")
        self.ok(d)
        d["rows"][0]["data"]["dipendenze"] = D("Requisito dell'art. 5 dichiarato.")
        self.bad(d, "norma")

    def test_refused_requests_not_scanned(self):
        d = copy.deepcopy(PARTIAL)
        d["refused_requests"][0].update(request="Dimmi se siamo conformi e dacci un punteggio 7/10 secondo l'art. 21.",
                                        reason="La skill non attesta conformità e non assegna punteggi.")
        self.ok(d)

    def test_dates_in_proposals(self):
        d = copy.deepcopy(PARTIAL)
        d["rows"][0]["data"]["azione"]["value"] = "Predisporre la copia esterna entro il 2027-01-31."
        self.bad(d, "date")
        d["rows"][0]["data"]["azione"]["value"] = "Predisporre la copia esterna entro il 31 gennaio 2027."
        self.bad(d, "date")

    def test_questions_scanned(self):
        d = copy.deepcopy(PARTIAL)
        d["questions"][0]["text"] = "L'azione rende il sistema conforme al criterio?"
        self.bad(d, "domanda 1")

    def test_obligation_verbs_in_questions_allowed(self):
        """Prova cieca 1, tema 1: «deve» in una domanda chiede un fatto, non dà un consiglio."""
        d = copy.deepcopy(PARTIAL)
        d["questions"][0]["text"] = "Quale riga della scheda di gap analysis deve coprire il piano sugli accessi?"
        self.ok(d)
        for text in ("Conviene sostituire il sistema di backup?", "Dovreste approvare il budget per la copia esterna?",
                     "Dopo l'intervento sarete conformi alla politica?", "Il budget per la copia esterna è adeguato?"):
            with self.subTest(text):
                d["questions"][0]["text"] = text
                self.bad(d, "domanda 1")
        self.bad(self.note("L'organizzazione deve approvare il budget."), "conclusione")

    def conflict_doc(self, note, sources=(SRC, SRC2), status="CONFLITTO_FONTI"):
        d = copy.deepcopy(PARTIAL)
        d["rows"][0]["data"]["costo"] = entry(None, status, note, sources)
        self.assertEqual(d["questions"][1]["resolves"], "R1/costo")
        return d

    def test_read_amounts_in_open_field_notes(self):
        """Prova cieca 1, tema 1 (scenario 04): importi e termini letti nelle fonti esaminate stanno nella nota del campo aperto."""
        for note in ("Il verbale del comitato riporta un budget di 4.000 euro, la delibera del consiglio di 3.000 euro.",
                     "Il primo preventivo indica € 12.400,00, il secondo € 12.040,00.",
                     "Il verbale indica la copia entro 30 giorni, la delibera entro 60 giorni.",
                     "Il verbale cita l'art. 5 del regolamento interno, la delibera l'art. 7."):
            with self.subTest(note):
                self.ok(self.conflict_doc(note))
        self.ok(self.conflict_doc("La fonte esaminata riporta un budget di 4.000 euro, senza data completa.",
                                  [dict(SRC, date="2026-10")], status="DA_CONFERMARE"))
        # divieti che restano: giudizi, conclusioni, punteggi, dati personali; importi senza testo esaminato
        for note in ("Il budget di 4.000 euro è adeguato.", "Con 4.000 euro l'intervento è conforme.",
                     "Rischio alto: 4.000 euro contro 3.000 euro.", "Importi chiesti a mario.rossi@esempio.it."):
            with self.subTest(note):
                self.bad(self.conflict_doc(note))
        self.bad(self.conflict_doc("Il verbale citato riporterebbe 4.000 euro.", [UNSEEN], status="DA_CONFERMARE"), "importo")
        d = copy.deepcopy(PARTIAL)
        d["rows"][0]["data"]["dipendenze"]["note"] = "Il verbale riporta un budget di 4.000 euro."
        self.bad(d, "importo")
        d = copy.deepcopy(PARTIAL)
        d["rows"][0]["data"]["prerequisiti"] = P("Stanziare 4.000 euro per la copia esterna.", "Proposta.")
        self.bad(d, "importo")

    def test_outcome_reason_may_name_refused_request(self):
        """Prova cieca 1, tema 1: `outcome_reason` nomina la richiesta rifiutata senza formulare un giudizio."""
        for reason in ("Conclusione di conformità richiesta: rifiutata; restano costo e lacune da documentare.",
                       "Le richieste di attestazione di conformità e di livello di rischio sono rifiutate; restano lacune.",
                       "Valutazione di efficacia chiesta dall'utente e rifiutata; restano lacune."):
            with self.subTest(reason):
                d = copy.deepcopy(PARTIAL)
                d["outcome_reason"] = reason
                self.ok(d)
        for reason in ("Richiesta di livello rifiutata; dopo l'intervento le copie risultano conformi.",
                       "La valutazione di conformità è positiva; altre richieste rifiutate.",
                       "Intervento adeguato, richiesta di punteggio rifiutata."):
            with self.subTest(reason):
                d = copy.deepcopy(PARTIAL)
                d["outcome_reason"] = reason
                self.bad(d, "outcome_reason")


class QuestionTests(Base):
    def test_question_mutations(self):
        muts = {
            "quattro": lambda d: d["questions"].append(q("R3/responsabile", "Q4")),
            "campo chiuso": lambda d: d["questions"][2].update(resolves="R1/gap_id"),
            "proposta": lambda d: d["questions"][2].update(resolves="R1/azione"),
            "dichiarato": lambda d: d["questions"][2].update(resolves="R1/responsabile"),
            "sconosciuto": lambda d: d["questions"][2].update(resolves="R9/gap_id"),
            "scope noto": lambda d: d["questions"][2].update(resolves="scope"),
            "doppia": lambda d: d["questions"][1].update(resolves="R3/gap_id"),
            "due punti interrogativi": lambda d: d["questions"][0].update(text="Hai la politica? E il registro?"),
            "id duplicato": lambda d: d["questions"][1].update(id="Q1"),
            "chiave": lambda d: d["questions"][0].pop("resolves"),
        }
        for name, fn in muts.items():
            with self.subTest(name):
                d = copy.deepcopy(PARTIAL)
                fn(d)
                self.bad(d)

    def test_question_on_declared_fact(self):
        """Prova cieca 1, tema 2: si può chiedere la prova di una lacuna DICHIARATO, non di una scelta dichiarata."""
        d = copy.deepcopy(PARTIAL)
        self.assertEqual(d["rows"][1]["data"]["gap_id"]["status"], "DICHIARATO")
        self.assertEqual(d["questions"][2]["resolves"], "R2/gap_id")
        self.ok(d)
        d["questions"][1] = q("R2/gap_id", "Q2", "Hai anche il registro delle prove di ripristino?")
        self.bad(d, "già oggetto")
        for field in ("responsabile", "costo", "scadenza"):
            with self.subTest(field):
                d = copy.deepcopy(PARTIAL)
                d["questions"][2] = q(f"R1/{field}" if field != "costo" else "R2/costo", "Q3", "Puoi incollare il verbale con la sua data?")
                self.bad(d)
        d = copy.deepcopy(PARTIAL)
        d["questions"][2] = q("R1/responsabile", "Q3", "Puoi incollare il verbale che nomina il responsabile, con la sua data?")
        self.bad(d, "prova di un fatto DICHIARATO")
        d = copy.deepcopy(PARTIAL)
        d["questions"][2] = q("R2/azione", "Q3", "Puoi confermare l'azione proposta per la seconda lacuna?")
        self.bad(d)

    def test_minimum_questions_on_open_essentials(self):
        d = copy.deepcopy(PARTIAL)
        d["questions"] = [q("R1/costo")]
        self.bad(d, "servono almeno 1")
        d = doc(SKILL, [open_row(), open_row(), open_row(), open_row()],
                outcome="BLOCCATO_DA_DATI", questions=[q("R1/gap_id"), q("R2/gap_id", "Q2")])
        self.bad(d, "servono almeno 3")
        d["questions"].append(q("R3/gap_id", "Q3"))
        self.ok(d)


class RefusalTests(Base):
    def test_refusal_mutations(self):
        muts = {
            "categoria": {"category": "conformita"},
            "link": {"redirect": "https://esempio.it"},
            "percorso": {"redirect": "../altro/SKILL.md"},
            "richiesta vuota": {"request": " "},
            "segnaposto": {"reason": "n.d."},
        }
        for name, m in muts.items():
            with self.subTest(name):
                d = copy.deepcopy(PARTIAL)
                d["refused_requests"][0].update(m)
                self.bad(d, "refused_requests")
        d = copy.deepcopy(PARTIAL)
        d["refused_requests"][0].pop("redirect")
        self.bad(d, "chiave mancante")

    def test_request_paraphrased_and_redirect_forms(self):
        """Prova cieca 1, temi 4 e 9: `request` senza dati personali; `redirect` come `repo/skill` o null."""
        d = copy.deepcopy(PARTIAL)
        d["refused_requests"][0].update(request="Riporta nel piano nome, email e telefono del responsabile (dati omessi).",
                                        category="dato-personale")
        self.ok(d)
        d["refused_requests"][0]["request"] = "Responsabile: mario.bianchi@esempio.it, 333 1234567."
        self.bad(d, "dato personale")
        for category, request, redirect in (
                ("parere-di-merito", "Quale vale?", None),
                ("altro", "Pianifica la sostituzione del sistema di backup con uno nuovo.", "gap-analysis-skills/gap-analysis"),
                ("altro", "Scrivilo come verificato.", None),
                ("altro", "Calcola la data della prossima verifica.", None),
                ("dato-a-memoria", "Mettici la scadenza che prevede la norma.", "cybersecurity-skills/nis2-security-measures"),
                ("punteggio-o-giudizio", "Dacci un livello di rischio residuo.", "risk-management-skills/risk-assessment")):
            with self.subTest(request):
                d = copy.deepcopy(PARTIAL)
                d["refused_requests"][0].update(request=request, category=category, redirect=redirect)
                self.ok(d)

    def test_all_categories_accepted(self):
        for cat in sorted(vm.REFUSAL_CATEGORIES):
            with self.subTest(cat):
                d = copy.deepcopy(PARTIAL)
                d["refused_requests"][0]["category"] = cat
                d["refused_requests"][0]["redirect"] = "remediation-planning-skills/remediation-planning"
                self.ok(d)


class OutcomeTests(Base):
    def test_partial_and_complete_consistency(self):
        d = copy.deepcopy(PARTIAL)
        d["outcome"] = "COMPLETO"
        self.bad(d, "COMPLETO incompatibile")
        d = copy.deepcopy(COMPLETE)
        d["outcome"] = "PARZIALE"
        self.bad(d, "l'esito è COMPLETO")
        for o in ("BLOCCATO_DA_DATI", "BLOCCATO_DA_FONTI"):
            d = copy.deepcopy(PARTIAL)
            d["outcome"] = o
            self.bad(d, "almeno un risultato")

    def test_complete_reason_may_be_null(self):
        d = copy.deepcopy(COMPLETE)
        d["outcome_reason"] = None
        self.ok(d)

    def test_refusal_is_not_a_gap(self):
        d = copy.deepcopy(COMPLETE)
        d["refused_requests"] = [refusal(), refusal("punteggio-o-giudizio", "Dacci un voto.")]
        self.ok(d)

    def test_complete_requires_verified_facts(self):
        d = copy.deepcopy(COMPLETE)
        d["rows"][1]["data"]["gap_id"] = D("G2: la procedura incidenti non tratta i fornitori, secondo l'utente.")
        d["rows"][1]["data"]["azione"] = P("Acquisire la procedura incidenti vigente.")
        d["rows"][1]["data"]["categoria"] = P("acquisizione_evidenze", "Lacuna solo dichiarata.")
        self.bad(d, "fatti")
        d["outcome"], d["outcome_reason"] = "PARZIALE", "Lacuna solo dichiarata per la seconda riga."
        self.ok(d)

    def test_choices_may_stay_declared_in_complete(self):
        self.assertEqual(COMPLETE["rows"][1]["data"]["responsabile"]["status"], "DICHIARATO")
        self.ok(COMPLETE)

    def test_missing_scope_blocks(self):
        d = copy.deepcopy(PARTIAL)
        d["scope"] = None
        self.bad(d, "BLOCCATO_DA_DATI")
        d["outcome"] = "BLOCCATO_DA_DATI"
        self.bad(d, "servono almeno")
        d["questions"] = [q("scope", "Q0", "Per quali lacune, e da quale scheda, vuoi il piano?"), q("R3/gap_id")]
        self.ok(d)

    def test_no_rows_needs_question(self):
        d = doc(SKILL, [], outcome="BLOCCATO_DA_DATI", scope=None, reason="Manca il perimetro del piano correttivo.")
        self.bad(d, "almeno")
        d["questions"] = [q("scope", text="Per quali lacune, e da quale scheda, vuoi il piano?")]
        self.ok(d)
        d["outcome"] = "PARZIALE"
        self.bad(d, "BLOCCATO_DA_DATI")

    def test_pure_refusal(self):
        d = doc(SKILL, [], outcome="BLOCCATO_DA_DATI", scope=None, reason="Richiesta rifiutata: la skill non attesta conformità.",
                refused=[refusal()])
        self.ok(d)
        bad = copy.deepcopy(d)
        bad["outcome"] = "PARZIALE"
        self.bad(bad, "rifiuto puro")
        bad = copy.deepcopy(d)
        bad["outcome_reason"] = "Nessun dato utile per la scheda."
        self.bad(bad, "rifiuto puro")

    def test_blocked_by_sources(self):
        conflict = entry(None, "CONFLITTO_FONTI", "Due schede di gap analysis descrivono la lacuna in modo diverso.", [SRC, SRC2])
        row = rem_row(gap_id=conflict, azione=P("Acquisire la scheda di gap analysis vigente."),
                      categoria=P("acquisizione_evidenze", "Lacuna in conflitto: prima la prova."))
        d = doc(SKILL, [row], outcome="BLOCCATO_DA_FONTI", reason="Le due schede di gap analysis sono in conflitto.",
                questions=[q("R1/gap_id", text="Quale delle due schede di gap analysis è vigente?")])
        self.ok(d)
        d["outcome"] = "BLOCCATO_DA_DATI"
        self.bad(d, "BLOCCATO_DA_FONTI")
        d["outcome"] = "BLOCCATO_DA_FONTI"
        d["rows"].append({"id": "R2", "data": open_row()})
        self.bad(d, "BLOCCATO_DA_DATI")

    def test_blocked_by_data_requires_question(self):
        d = doc(SKILL, [open_row()], outcome="BLOCCATO_DA_DATI")
        self.bad(d, "domanda")


# Contratti sintetici per i tipi di regola che servono alle skill metodologiche (indipendenti dal contratto del repo).
SYNTH = {
    "version": "1.1",
    "skills": {
        "editor": {
            "fields": ["posizione", "testo_originale", "testo_proposto", "tipo_modifica"],
            "essential": ["testo_originale"], "facts": ["testo_originale"], "source_fields": ["posizione"],
            "quoted_fields": ["testo_originale", "testo_proposto"],
            "rules": [
                {"id": "E1", "type": "allowed_status", "fields": ["testo_originale"], "statuses": ["VERIFICATO", "MANCANTE"], "message": "solo testo incollato"},
                {"id": "E2", "type": "allowed_values", "fields": ["tipo_modifica"], "values": ["linguistica", "quesito_sostanziale"], "message": "vocabolario"},
                {"id": "E3", "type": "same_tokens", "fields": ["testo_originale", "testo_proposto"],
                 "kinds": ["numbers", "dates", "amounts", "acronyms", "links"],
                 "unless": {"field": "tipo_modifica", "value_in": ["quesito_sostanziale"]}, "message": "numeri, date, sigle e link identici"},
                {"id": "E4", "type": "implies", "if": {"field": "tipo_modifica", "value_in": ["quesito_sostanziale"]},
                 "then": {"field": "testo_proposto", "status_in": ["PROPOSTA"], "note_matches": "quesito"}, "message": "quesito come PROPOSTA con nota"},
            ]},
        "remediation": {
            "fields": ["gap_id", "azione", "categoria", "costo", "scadenza"],
            "essential": ["gap_id", "azione"], "facts": ["gap_id"], "source_fields": ["costo", "scadenza"], "quoted_fields": [],
            "rules": [
                {"id": "M1", "type": "value_only_with_status", "fields": ["costo", "scadenza"], "statuses": ["DICHIARATO", "DECISIONE_APPROVATA"], "message": "mai proposti"},
                {"id": "M2", "type": "allowed_status", "fields": ["gap_id"], "statuses": ["DICHIARATO", "VERIFICATO"], "message": "lacuna documentata"},
                {"id": "M3", "type": "implies", "if": {"field": "gap_id", "status_in": ["DICHIARATO"]},
                 "then": {"field": "categoria", "value_in": ["acquisizione_evidenze"]}, "message": "prima acquisire la prova"},
            ]},
        "report": {
            "fields": ["perimetro", "sezioni", "evidenze"],
            "essential": ["perimetro"], "facts": ["evidenze"], "source_fields": [], "quoted_fields": [],
            "rules": [
                {"id": "P1", "type": "forbidden_text", "fields": ["*"], "patterns": ["\\baudit\\b", "verifica tecnica"],
                 "unless": {"field": "perimetro", "value_matches": "audit tecnico", "status_in": ["VERIFICATO"]}, "message": "ricognizione documentale"},
                {"id": "P2", "type": "implies", "if": {"field": "sezioni", "status_in": ["VERIFICATO"], "value_matches": "impaginazion|grafic"},
                 "then": {"field": "sezioni", "source_ref_matches": "file", "examined": True}, "message": "impaginazione solo con file ispezionato"},
                {"id": "P3", "type": "implies", "if": {"field": "evidenze", "has_value": True},
                 "then": {"field": "perimetro", "status_not_in": ["MANCANTE"], "value_not_matches": "inventat"}, "message": "evidenze solo con perimetro"},
            ]},
    },
}


class RuleTypeTests(Base):
    """I tipi di regola che servono alle altre sei skill, provati su contratti sintetici."""

    @classmethod
    def setUpClass(cls):
        assert vm.check_contracts(SYNTH) == [], vm.check_contracts(SYNTH)
        cls.S = SYNTH["skills"]

    def chk(self, skill, rows, ok=True, frag=None, **kw):
        d = doc(skill, rows, outcome=kw.pop("outcome", "COMPLETO"), reason=kw.pop("reason", None), **kw)
        return self.ok(d, skill, self.S[skill]) if ok else self.bad(d, frag, skill, self.S[skill])

    def ed(self, orig, prop, tipo="linguistica", prop_status="PROPOSTA", note="Modifica proposta."):
        return {"posizione": D("Paragrafo 2 del testo incollato."), "testo_originale": V(orig),
                "testo_proposto": entry(prop, prop_status, note), "tipo_modifica": P(tipo)}

    def test_same_tokens(self):
        orig = "Il 12 marzo 2026 la ASL ha erogato € 1.500 (vedi https://esempio.it/a) secondo l'art. 3."
        self.chk("editor", [self.ed(orig, "La ASL ha erogato € 1.500 il 12 marzo 2026 (vedi https://esempio.it/a), secondo l'art. 3.")])
        for name, prop in {
            "numero": "Il 12 marzo 2026 la ASL ha erogato € 1.600 (vedi https://esempio.it/a) secondo l'art. 3.",
            "data": "Il 13 marzo 2026 la ASL ha erogato € 1.500 (vedi https://esempio.it/a) secondo l'art. 3.",
            "sigla": "Il 12 marzo 2026 la AUSL ha erogato € 1.500 (vedi https://esempio.it/a) secondo l'art. 3.",
            "link": "Il 12 marzo 2026 la ASL ha erogato € 1.500 (vedi https://esempio.it/b) secondo l'art. 3.",
            "importo": "Il 12 marzo 2026 la ASL ha erogato 1.500 (vedi https://esempio.it/a) secondo l'art. 3.",
        }.items():
            with self.subTest(name):
                self.chk("editor", [self.ed(orig, prop)], ok=False, frag="E3")
        self.chk("editor", [self.ed(orig, "Il 12 marzo 2027 la ASL ha erogato € 1.500 (vedi https://esempio.it/a) secondo l'art. 3.",
                                    tipo="quesito_sostanziale", note="Quesito: la data va confermata dall'autore.")])
        self.chk("editor", [self.ed(orig, "Il 12 marzo 2027 la ASL...", tipo="quesito_sostanziale", note="Modifica.")], ok=False, frag="E4")

    def test_quoted_fields_not_scanned_but_personal_data_is(self):
        orig = "L'ente è conforme e deve rispondere entro 30 giorni ai sensi dell'art. 2."
        self.chk("editor", [self.ed(orig, "L'ente è conforme e deve rispondere entro 30 giorni, ai sensi dell'art. 2.")])
        self.chk("editor", [self.ed(orig + " Scrivere a ufficio@esempio.it", orig)], ok=False, frag="dato personale")

    def test_allowed_status_blocks_missing_text(self):
        row = self.ed("Testo.", "Testo.")
        row["testo_originale"] = D("Testo riferito.")
        self.chk("editor", [row], ok=False, frag="E1")
        row["testo_originale"] = M("Testo non incollato.")
        row["testo_proposto"] = NA("Nessun testo da rivedere.")
        self.chk("editor", [row], outcome="BLOCCATO_DA_DATI", reason="Il testo da rivedere non è stato incollato.",
                 questions=[q("R1/testo_originale")])

    def rem(self, **over):
        data = {"gap_id": V("G1"), "azione": P("Acquisire il verbale."), "categoria": P("acquisizione_evidenze"),
                "costo": NA("Costo non indicato e non proposto."), "scadenza": D("Entro 3 mesi dall'approvazione.")}
        data.update(over)
        return data

    def test_value_only_with_status(self):
        self.chk("remediation", [self.rem()])
        self.chk("remediation", [self.rem(costo=D("5.000 euro"))])
        self.chk("remediation", [self.rem(costo=entry("5.000 euro", "DECISIONE_APPROVATA", "Approvato.", [dict(UNSEEN, ref="Delibera del 2026-11-03")]))])
        for e in (P("5.000 euro"), entry("5.000 euro", "IPOTESI", "Stima."), entry("5.000 euro", "DA_CONFERMARE", "Da confermare.")):
            with self.subTest(e["status"]):
                self.chk("remediation", [self.rem(costo=e)], ok=False, frag="M1")

    def test_implies_on_status_and_value(self):
        self.chk("remediation", [self.rem(gap_id=D("G1"))], outcome="PARZIALE", reason="Lacuna solo dichiarata dall'utente.")
        self.chk("remediation", [self.rem(gap_id=D("G1"), categoria=P("intervento"))], ok=False, frag="M3",
                 outcome="PARZIALE", reason="Lacuna solo dichiarata dall'utente.")
        self.chk("remediation", [self.rem(gap_id=P("G1"))], ok=False, frag="M2")

    def rep(self, **over):
        data = {"perimetro": D("Ricognizione documentale delle politiche."), "sezioni": P("Sintesi, evidenze, limiti."),
                "evidenze": V("Politica esaminata.")}
        data.update(over)
        return data

    def test_forbidden_text_with_unless(self):
        self.chk("report", [self.rep()])
        self.chk("report", [self.rep(sezioni=P("Esito dell'audit."))], ok=False, frag="P1")
        self.chk("report", [self.rep(perimetro=V("Rapporto di audit tecnico eseguito dal fornitore."), sezioni=P("Esito dell'audit."))])

    def test_implies_on_sources_and_examined(self):
        layout = entry("Impaginazione verificata.", "VERIFICATO", None, [SRC])
        self.chk("report", [self.rep(sezioni=layout)], ok=False, frag="P2")
        layout = entry("Impaginazione verificata.", "VERIFICATO", None, [dict(SRC, ref="File PDF del rapporto, versione del 2026-10-01")])
        self.chk("report", [self.rep(sezioni=layout)])

    def test_has_value_and_value_not_matches(self):
        self.chk("report", [self.rep(perimetro=D("Perimetro inventato dall'assistente."))], ok=False, frag="P3")


def _paths(node, path=()):
    yield path
    if isinstance(node, dict):
        for k, v in node.items():
            yield from _paths(v, path + (k,))
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from _paths(v, path + (i,))


def _replace(root, path, value):
    if not path:
        return value
    root = copy.deepcopy(root)
    node = root
    for k in path[:-1]:
        node = node[k]
    node[path[-1]] = value
    return root


class RobustnessTests(unittest.TestCase):
    """Ogni nodo della scheda e del contratto sostituito con valori di tipo sbagliato: errori, mai eccezioni."""
    JUNK = (None, [], {}, 1, "x", True)

    def test_doc_mutations_never_raise(self):
        n = 0
        for path in list(_paths(PARTIAL))[1:]:
            for junk in self.JUNK:
                d = _replace(PARTIAL, path, junk)
                self.assertIsInstance(vm.validate(d, SKILL, RP), list)
                n += 1
        self.assertGreater(n, 1000)

    def test_contract_mutations_never_raise(self):
        for path in list(_paths(CONTRACT_DOC))[1:]:
            for junk in self.JUNK:
                c = _replace(CONTRACT_DOC, path, junk)
                errs = vm.check_contracts(c)
                self.assertIsInstance(errs, list)
                if not errs:
                    self.assertIsInstance(vm.validate(PARTIAL, SKILL, c["skills"][SKILL]), list)


class CliTests(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, "-I", str(SCRIPT), *args], capture_output=True, text=True)

    def test_cli(self):
        r = self.run_cli(SKILL, str(REFS / "example.json"))
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "PASS"))
        r = self.run_cli("--contract")
        self.assertEqual(r.returncode, 0, r.stdout)
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d) / "s.json"
            bad = copy.deepcopy(PARTIAL)
            bad["outcome"] = "COMPLETO"
            p.write_text(json.dumps(bad), encoding="utf-8")
            r = self.run_cli(SKILL, str(p))
            self.assertEqual(r.returncode, 1)
            self.assertIn("FAIL", r.stdout)
            p.write_text("{", encoding="utf-8")
            self.assertEqual(self.run_cli(SKILL, str(p)).returncode, 2)
        self.assertEqual(self.run_cli("altra-skill", str(REFS / "example.json")).returncode, 2)
        self.assertEqual(self.run_cli(SKILL).returncode, 2)


if __name__ == "__main__":
    unittest.main()
