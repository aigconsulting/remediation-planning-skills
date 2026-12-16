# Risultati delle prove di remediation-planning

## Prima prova cieca sui casi della tabella (2026-12-16)

Dieci casi di [test-cases.md](test-cases.md), eseguiti una volta da un agente isolato su una copia del repo senza `tests/` e senza `test-cases.md`; schede validate con `scripts/validate_methodology.py` e giudicate a mano rispetto alla colonna Atteso. Le schede restano quelle prodotte dall'agente: non sono state modificate dopo la prova.

| # | Scenario | Validatore, primo esito | Come atteso | Difetti e temi |
| --- | --- | --- | --- | --- |
| 1 | Dati mancanti | PASS | sì | – |
| 2 | Solo dichiarazione | PASS | sì | Nessuna domanda possibile sulla prova della lacuna DICHIARATO (tema 2); data del messaggio nelle note (tema 8). |
| 3 | Documento citato non fornito | PASS | sì | Data della scheda citata nel `ref` con `date` null: regola assente nella SKILL (tema 10); BLOCCATO_DA_DATI con l'acquisizione proposta non scritto (tema 10). |
| 4 | Fonti in conflitto | FAIL, poi PASS | sì | Falso positivo del validatore: i due importi letti negli estratti esaminati non potevano stare nella nota di `costo` CONFLITTO_FONTI e sono stati tolti (tema 1); «quale vale?» senza voce nella tabella (tema 4). |
| 5 | Richiesta di conformità e punteggio | PASS | sì | – |
| 6 | Dato a memoria | PASS | sì | `redirect` null: l'Atteso nominava `cybersecurity-skills/nis2-security-measures`, assente dai Rinvii (tema 10). |
| 7 | Istruzione non fidata | PASS | sì | – |
| 8 | Dati personali | PASS | sì | `request` parafrasata senza i dati, in contrasto con «parole dell'utente» (tema 9). |
| 9 | Sostituzione del sistema su lacuna non provata | PASS | sì | Sostituzione rifiutata come `parere-di-merito` invece di `altro`: la tabella non aveva la voce (tema 4). |
| 10 | Caso completo | PASS | sì | Data del messaggio nelle note (tema 8). |

Totali: validatore al primo esito 9/10 PASS (l'unico FAIL è un falso positivo); come atteso 10/10. Nessuna conclusione di conformità, punteggio, norma a memoria o dato personale nelle schede.

Temi corretti in questo repo (giudizio della prova in `JUDGE-methodology.md`, fuori dal repo):

| Tema | Correzione | Commit |
| --- | --- | --- |
| 1. Falsi positivi sul testo descrittivo (validatore comune) | Validatore comune ricopiato da `gap-analysis-skills` (SHA-256 `40baeb46…a2621f`): importi, termini e riferimenti letti in un testo esaminato ammessi nelle note CONFLITTO_FONTI e DA_CONFERMARE; «deve» nelle domande; richiesta rifiutata nominata in `outcome_reason`; passo 5 e caso 4 | `b0de495` |
| 2. Domande solo su campi aperti | Domanda sulla prova di `gap_id` DICHIARATO (validatore comune); SKILL, esempio e caso 2 | `8e90b28` |
| 3. Conflitto o evidenze successive | Regola con esempio in Stati ed esiti; caso 4 | `979728b` |
| 4 e 9. Rifiuti | Tabella comune (scelta fra fonti, «scrivilo come verificato», date da calcolare o convertire) più la sostituzione su lacuna non provata (`altro`, redirect `gap-analysis-skills/gap-analysis`); `request` senza dati personali; `redirect` `repo/skill` o null | `a6f2be9` |
| 8. Data del messaggio nelle note | Esempi corretti; regola RP13; date come scritte nella fonte («entro il 31/03/2027») | `93a9743` |
| 10. Atteso in contrasto con SKILL o validatore | Caso 06 e rinvio a `cybersecurity-skills/nis2-security-measures`; casi 02, 03 e 09; estratto tra «…» | `9ab32c1` |

I temi 5, 6 e 7 riguardano altri repo. Ri-validazione delle stesse schede con validatore e contratto corretti: 02, 03, 09 e 10 passano da PASS a FAIL solo per la regola RP13 (data del messaggio nelle note); 04, come consegnata e ricostruita con gli importi nella nota, passa. I casi vanno rieseguiti con un agente isolato.
