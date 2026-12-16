# Remediation Planning Skills

Catalogo di 1 skill per pianificare azioni di remediation e piani correttivi collegati a lacune documentate, nel perimetro delle skill AIGConsulting.

**Stato:** skill metodologica in revisione, allineata al modello pilota degli altri repo di skill AIGConsulting; corretta dopo la prima prova cieca (2026-12-16). Produce schede di lavoro documentali, non audit, attestazioni né pareri.

## Skill disponibili

| Skill | Competenza |
| --- | --- |
| [`remediation-planning`](remediation-planning/SKILL.md) | Scheda di piano per lacuna: lacuna di riferimento (`gap_id`), azione, categoria (`acquisizione_evidenze`, `verifica`, `intervento`), prerequisiti, dipendenze, risultato atteso, criterio di accettazione, responsabile, costo e scadenza, con stato e fonte per ogni campo; prima la prova se la lacuna non è verificata; responsabile, costo e scadenza solo dichiarati o approvati |

La skill è autonoma: non richiede altre skill. Le sovrapposizioni sono dichiarate come rinvio testuale per nome: individuazione delle lacune in `gap-analysis-skills/gap-analysis`, rapporto in `report-generation-skills/report-generation`, valutazione e priorità dei rischi in `risk-management-skills/risk-assessment`, applicabilità di requisiti normativi in `cybersecurity-skills/compliance-assessment`, misure di sicurezza NIS2 in `cybersecurity-skills/nis2-security-measures`.

## Validatore

[`scripts/validate_methodology.py`](scripts/validate_methodology.py) (versione 1.1, libreria standard) è lo stesso file, identico byte per byte, nei repo metodologici; le regole di dominio di ogni skill stanno, in forma dichiarativa, in [`methodology-contracts.json`](methodology-contracts.json).

- Regole comuni: chiavi esatte (`version`, `skill`, `scope`, `outcome`, `outcome_reason`, `rows`, `questions`, `refused_requests`, facoltativo `not_covered`); ogni campo `{value, status, note, sources[{ref, date, examined, coverage}], examined}`; `null` al posto dei segnaposto; VERIFICATO solo con testo esaminato, datato con data completa e con copertura integrale o estratto; DICHIARATO con nota che cita il messaggio; CONFLITTO_FONTI con due riferimenti distinti e almeno un testo esaminato; DECISIONE_APPROVATA con il riferimento all'approvazione; al massimo 3 domande, solo su dati aperti o sulla prova di un fatto DICHIARATO; `refused_requests` con categorie chiuse ed esclusi dalla scansione dei divieti; divieti di conclusioni di conformità, adeguatezza o efficacia, punteggi e livelli, norme, termini, importi e soglie non letti né dichiarati, date nelle proposte, dati personali (email, telefoni, codici fiscali, IBAN); importi e termini letti in un testo esaminato ammessi nelle note dei campi in conflitto o da confermare, «deve» ammesso nelle domande, la richiesta rifiutata nominabile in `outcome_reason`; precedenza degli esiti.
- Regole di dominio di `remediation-planning`: responsabile, costo e scadenza con un valore solo se dichiarati o approvati, mai proposti, ipotizzati o VERIFICATO; `gap_id` solo da una lacuna documentata (VERIFICATO o DICHIARATO) o aperto; categoria a vocabolario chiuso; azione e categoria mai fatti; lacuna non provata ⇒ azione di acquisizione della prova; nessuna azione proposta senza lacuna; un intervento ha risultato atteso e criterio di accettazione, che non sono mai VERIFICATO; nessuna sostituzione di sistemi o fornitori proposta dalla skill; responsabile indicato come ruolo; nessuna data del messaggio nelle note.

```
python3 scripts/validate_methodology.py remediation-planning remediation-planning/references/example.json
python3 scripts/validate_methodology.py remediation-planning remediation-planning/references/example-complete.json
python3 scripts/validate_methodology.py --contract
```

Limiti: il validatore controlla forma e coerenza; non verifica che la scheda di gap analysis e le altre fonti esistano né che dicano quanto riportato, né che l'azione risolva la lacuna; i nomi di persona senza titolo o iniziale non sono riconosciuti.

## Stati ed esiti

Gli stati e gli esiti sono quelli del [vocabolario comune skills-core 0.4.0](https://github.com/aigconsulting/skills-core/blob/63b2779f2b6e09548ee006d0ac3c1d9373be2d90/status-vocabulary.md) (commit fissato in CI).

- Stati di ogni campo: VERIFICATO, DICHIARATO, DA_CONFERMARE, NON_VERIFICABILE, CONFLITTO_FONTI, IPOTESI, PROPOSTA, DECISIONE_APPROVATA, MANCANTE, NON_APPLICABILE.
- Esiti, in ordine di precedenza: BLOCCATO_DA_DATI (nessun risultato per dati che l'utente può dare; anche il rifiuto puro), BLOCCATO_DA_FONTI (l'unico ostacolo sono le fonti), PARZIALE (almeno un risultato e lacune), COMPLETO (nessun dato aperto). Un rifiuto non è una lacuna. COMPLETO riguarda la scheda, non la conformità.

## Cosa non fa

La skill non stima costi, non sceglie responsabili né scadenze, non attesta conformità, adeguatezza o efficacia, non assegna punteggi, livelli o priorità di rischio, non dà pareri legali, non cita norme, articoli, soglie, importi o termini a memoria, non calcola né converte date, non riporta dati personali, non prescrive la sostituzione di sistemi e non agisce su sistemi o verso terzi. Una scheda di gap analysis citata e non fornita non viene mai considerata esaminata.

## Comandi

Dalla radice del repo:

```
python3 scripts/check_skills.py
python3 -m unittest discover -s tests -v
python3 scripts/validate_methodology.py remediation-planning remediation-planning/references/example.json
python3 /percorso/skills-core/scripts/check_status_vocabulary.py . --strict
```

`check_skills.py` controlla frontmatter, sezioni obbligatorie, link relativi, coerenza fra README, cartelle e contratto, fonti ufficiali, esempio e casi di prova. La CI ([`ci.yml`](.github/workflows/ci.yml)) esegue gli stessi controlli su ogni pull request e push, con skills-core al commit fissato `63b2779f2b6e09548ee006d0ac3c1d9373be2d90`.

## Progetto e limiti

I casi di prova di [`remediation-planning/references/test-cases.md`](remediation-planning/references/test-cases.md) sono stati eseguiti una volta con un agente isolato (prima prova cieca del 2026-12-16: validatore 9/10 PASS al primo esito, con un falso positivo ora corretto, 10/10 come atteso); SKILL, contratto, validatore comune e colonna Atteso sono stati corretti di conseguenza e i casi vanno rieseguiti. Risultati e commit in [`remediation-planning/references/eval-results.md`](remediation-planning/references/eval-results.md). La presenza di `SKILL.md` non certifica il risultato prodotto da un agente; servono revisione metodologica e prove comportamentali.
