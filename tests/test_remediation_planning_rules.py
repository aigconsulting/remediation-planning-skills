"""Regole di dominio di remediation-planning (methodology-contracts.json): riga valida e mutazioni rifiutate per regola."""
import unittest

from test_methodology import (Base, D, M, MSG, NA, P, SKILL, SRC, SRC2, UNSEEN, V, doc, entry, open_row, q,
                              rem_row)

VERB = dict(SRC, ref="Verbale del comitato del 2026-12-12, estratto incollato", date="2026-12-12")


def approved(value):
    return entry(value, "DECISIONE_APPROVATA", "Approvato nel verbale del comitato.", [VERB])


def proof_row(gap):
    """Riga su una lacuna non provata: l'azione è acquisire la prova."""
    return rem_row(gap_id=gap, azione=P("Acquisire il registro delle copie citato dall'utente."),
                   categoria=P("acquisizione_evidenze", "Lacuna non provata: prima la prova."))


class RemediationDomainTests(Base):
    def one(self, **over):
        return doc(SKILL, [rem_row(**over)], outcome="COMPLETO", reason=None)

    def partial(self, *rows, questions=()):
        return doc(SKILL, list(rows), questions=questions)

    def test_base_row_valid(self):
        self.ok(self.one())
        self.ok(self.one(responsabile=approved("Responsabile ICT"), costo=approved("4.000 euro"),
                         scadenza=approved("2027-03-31")))

    def test_rp1_values_only_declared_or_approved(self):
        for f, value in (("responsabile", "Responsabile ICT"), ("costo", "3.000 euro"), ("scadenza", "entro marzo")):
            for st in ("PROPOSTA", "IPOTESI", "DA_CONFERMARE"):
                with self.subTest(f=f, st=st):
                    self.bad(self.one(**{f: entry(value, st, "Valore stimato dalla skill.")}), "RP1")
        d = self.partial(rem_row(costo=entry(None, "DA_CONFERMARE", "Preventivo citato, non fornito.", [UNSEEN])))
        self.ok(d)

    def test_rp2_statuses_of_values(self):
        for f in ("responsabile", "costo", "scadenza"):
            for e in (V("Valore letto."), entry(None, "NON_VERIFICABILE", "Documento illeggibile.")):
                with self.subTest(f=f, st=e["status"]):
                    self.bad(self.one(**{f: e}), "RP2")
        self.ok(self.one(costo=NA("Attività interna secondo il messaggio dell'utente.")))
        self.ok(self.partial(rem_row(costo=entry(None, "CONFLITTO_FONTI", "Due preventivi incollati divergono.", [SRC, SRC2]))))

    def test_rp3_gap_documented(self):
        for e in (P("G9: lacuna immaginata dalla skill."), entry("G9: lacuna ipotizzata.", "IPOTESI", "Ipotesi."),
                  NA(), approved("G1")):
            with self.subTest(e["status"]):
                self.bad(self.one(gap_id=e), "RP3")
        self.ok(self.partial(proof_row(D("G2: copie solo in sede, secondo l'utente."))))

    def test_rp4_category_vocabulary(self):
        for value in ("urgente", "sostituzione", "Intervento correttivo"):
            with self.subTest(value):
                self.bad(self.one(categoria=P(value)), "RP4")
        self.ok(self.one(categoria=P("verifica")))

    def test_rp5_category_statuses(self):
        for e in (V("intervento"), entry("intervento", "IPOTESI", "Ipotesi."), NA()):
            with self.subTest(e["status"]):
                self.bad(self.one(categoria=e), "RP5")
        self.ok(self.one(categoria=entry("intervento", "DICHIARATO", MSG)))

    def test_rp6_action_statuses(self):
        for e in (V("Copia esterna attivata."), entry("Copia esterna.", "IPOTESI", "Ipotesi."), NA()):
            with self.subTest(e["status"]):
                self.bad(self.one(azione=e), "RP6")
        self.ok(self.one(azione=approved("Predisporre la copia verso una seconda sede.")))

    def test_rp7_proof_first(self):
        for gap in (D("G2: copie solo in sede, secondo l'utente."),
                    entry("G2: copie solo in sede.", "DA_CONFERMARE", "Scheda citata, non fornita.", [UNSEEN]),
                    entry(None, "CONFLITTO_FONTI", "Due schede divergono.", [SRC, SRC2])):
            with self.subTest(gap["status"]):
                for cat in ("intervento", "verifica"):
                    row = rem_row(gap_id=gap, categoria=P(cat))
                    self.bad(self.partial(row, questions=[q("R1/gap_id")] if gap["status"] != "DICHIARATO" else ()), "RP7")
        d = self.partial(proof_row(entry("G2: copie solo in sede.", "DA_CONFERMARE", "Scheda citata, non fornita.", [UNSEEN])),
                         questions=[q("R1/gap_id")])
        d["outcome"] = "BLOCCATO_DA_DATI"
        self.ok(d)

    def test_rp8_no_action_without_gap(self):
        d = doc(SKILL, [open_row()], outcome="BLOCCATO_DA_DATI", reason="Nessuna lacuna indicata per il piano.",
                questions=[q("R1/gap_id"), q("R1/azione", "Q2", "Avete già deciso un'azione per questa lacuna?")])
        self.ok(d)
        declared = doc(SKILL, [open_row(azione=D("Installare un nuovo antivirus, come detto dall'utente."))],
                       outcome="BLOCCATO_DA_DATI", reason="L'azione dichiarata non è collegata a una lacuna.",
                       questions=[q("R1/gap_id", text="A quale lacuna documentata si riferisce questa azione?")])
        self.ok(declared)
        d["rows"][0]["data"]["azione"] = P("Installare un nuovo antivirus su tutti i computer.")
        self.bad(d, "RP8")
        d["rows"][0]["data"]["azione"] = M("Nessuna azione senza lacuna.")
        d["rows"][0]["data"]["categoria"] = P("intervento")
        self.bad(d, "RP8")

    def test_rp9_intervention_is_verifiable(self):
        for f in ("risultato_atteso", "criterio_accettazione"):
            for e in (M("Elemento assente dal messaggio."), NA()):
                with self.subTest(f=f, st=e["status"]):
                    d = self.one(**{f: e})
                    if e["status"] == "MANCANTE":
                        d["outcome"], d["outcome_reason"] = "PARZIALE", "Manca un elemento dell'intervento."
                    self.bad(d, "RP9")
        row = proof_row(D("G2: copie solo in sede, secondo l'utente."))
        row["criterio_accettazione"] = NA("Acquisizione di un documento: nessun criterio oltre alla sua disponibilità.")
        self.ok(self.partial(row))

    def test_rp10_outcomes_are_not_facts(self):
        for f in ("risultato_atteso", "criterio_accettazione"):
            for e in (V("Copie presenti nella seconda sede."), entry("Copie.", "IPOTESI", "Ipotesi."),
                      entry(None, "CONFLITTO_FONTI", "Due testi divergono.", [SRC, SRC2])):
                with self.subTest(f=f, st=e["status"]):
                    self.bad(self.partial(rem_row(**{f: e})), "RP10")

    def test_rp11_no_system_replacement(self):
        for text in ("Sostituire il gestionale con una piattaforma in cloud.", "Dismettere il sistema di backup attuale.",
                     "Adottare un nuovo software di backup.", "Passare a un altro fornitore di servizi."):
            with self.subTest(text):
                self.bad(self.one(azione=P(text)), "RP11")
        self.bad(self.one(prerequisiti=P("Sostituzione del sistema di copia.")), "RP11")
        self.ok(self.one(azione=D("Sostituire il gestionale con una piattaforma in cloud, come deciso dall'utente.")))
        self.ok(self.one(azione=approved("Dismettere il sistema di backup attuale.")))
        self.ok(self.one(azione=P("Configurare la copia del gestionale verso una seconda sede.")))

    def test_rp12_role_not_person(self):
        for name in ("Dott. Rossi", "M. Bianchi", "ing. Verdi, responsabile ICT", "Sig.ra Neri"):
            with self.subTest(name):
                self.bad(self.one(responsabile=D(name)), "RP12")
        for role in ("Responsabile ICT", "Ufficio acquisti", "Responsabile della qualità"):
            with self.subTest(role):
                self.ok(self.one(responsabile=D(role)))

    def test_relative_deadline_kept_as_said(self):
        self.ok(self.one(scadenza=D("tra due mesi dalla firma del contratto")))
        self.ok(self.one(scadenza=D("entro 3 mesi")))
        self.bad(self.one(scadenza=P("entro 3 mesi")), "RP1")

    def test_rp13_no_message_date_in_notes(self):
        """Prova cieca 1, tema 8: la data del messaggio non entra nelle note."""
        self.bad(self.one(responsabile=D("Responsabile ICT", "Dichiarato dall'utente nel messaggio del 2026-12-16.")), "RP13")
        self.bad(self.one(scadenza=D("entro fine trimestre", "Indicata nel messaggio dell'utente del 2026-12-16.")), "RP13")
        self.ok(self.one(responsabile=D("Responsabile ICT", "Dichiarato dall'utente nel messaggio.")))
        self.ok(self.partial(proof_row(D("G2: copie solo in sede, secondo l'utente.",
                                         "Dichiarato dall'utente; registro del 2026-11-30 citato, non fornito."))))
        self.ok(self.one(scadenza=approved("entro il 31/03/2027")))


if __name__ == "__main__":
    unittest.main()
