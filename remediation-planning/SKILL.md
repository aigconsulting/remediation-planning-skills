---
name: remediation-planning
description: Proporre piani correttivi verificabili.
---
# Proporre piani correttivi verificabili

## Scopo e perimetro
Proporre piani correttivi verificabili. Usare solo fonti pubbliche o autorizzate e minimizzare i dati personali. Nessuna azione operativa su sistemi o verso terzi.

## Input
Obiettivo, perimetro, fonti effettivamente consultabili, dati dichiarati e vincoli. Se mancanti, esplicitare ciò che impedisce di procedere; non inventare dati.

## Metodo
Collegare ogni intervento a lacune o rischi documentati; distinguere acquisizione evidenze, verifica e intervento; indicare prerequisiti, dipendenze, risultato atteso e criterio di accettazione. Separare priorità proposta da obblighi documentati; non assegnare costi, responsabilità o date non autorizzate.

## Output
Produrre una scheda revisionabile con righe identificate univocamente e campi di dominio: gap_id, azione, categoria, prerequisiti, dipendenze, risultato_atteso, criterio_accettazione, responsabile, costo, scadenza. Per ogni affermazione registrare stato, riferimento alla fonte, data della fonte se disponibile e verifica necessaria. Valori mancanti: null. Distinguere fatti, ipotesi e proposte.

## Stati ed esiti
Convenzione proposta coerente con skills-core 0.4.0 (bozza): VERIFICATO, DICHIARATO, DA_CONFERMARE, NON_VERIFICABILE, CONFLITTO_FONTI, IPOTESI, PROPOSTA, DECISIONE_APPROVATA, MANCANTE, NON_APPLICABILE. VERIFICATO richiede evidenza datata consultata; conflitto richiede fonti distinte; decisione approvata richiede autorizzazione esplicita. Non elevare stati per inferenza. Esito: COMPLETO, PARZIALE, BLOCCATO_DA_DATI, BLOCCATO_DA_FONTI; COMPLETO riguarda la scheda, non la conformità o l'efficacia.

## Esempio e caso di prova
Se manca una prova, proporre prima la sua acquisizione; non prescrivere la sostituzione del sistema.

## Criteri di accettazione
Campi pertinenti espliciti, riferimenti tracciabili, assunzioni e limiti dichiarati, nessun dato inventato. Verificare il risultato rispetto agli input; dichiarare controlli non eseguiti. La scheda non costituisce attestazione, parere professionale o audit operativo.

## Fonti ufficiali
Usare le fonti primarie pertinenti al caso; per la normativa UE consultare https://eur-lex.europa.eu/ e per la normativa italiana https://www.normattiva.it/ quando applicabili. Non presumere giurisdizione o vigenza.

## Contratto di output e validazione
Produrre JSON conforme al [modello di esempio](references/example.json) e ai campi esatti del [contratto](../methodology-contracts.json). Ogni campo di dominio è un oggetto con value (testo o null), status, note, sources (lista di oggetti ref, date, examined, coverage) ed examined (booleano). coverage: full, extract, index, unseen. VERIFICATO richiede fonte datata effettivamente esaminata, con copertura full o extract; CONFLITTO_FONTI richiede due riferimenti distinti con evidenze datate ed esaminate. MANCANTE e NON_APPLICABILE hanno value null; motivare dati aperti e proposte. COMPLETO richiede perimetro, almeno una riga e nessun dato aperto. Identificativi univoci. Eseguire dalla radice `python3 scripts/validate_methodology.py remediation-planning scheda.json`. Il validatore controlla la struttura, non la veridicità delle fonti o la qualità semantica.
