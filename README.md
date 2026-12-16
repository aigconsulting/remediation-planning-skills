# Remediation Planning Skills

Skill per pianificare azioni di remediation e piani correttivi

## Skill metodologici — proposta in revisione

- [remediation-planning](remediation-planning/SKILL.md)

Skill autonomi, senza dipendenze a runtime. Convenzione di stati coerente con skills-core 0.4.0, ancora in bozza. I nuovi skill non attestano conformità e non eseguono azioni operative. Validazione automatica e prove comportamentali dei nuovi skill da completare.

## Validazione degli skill metodologici

I contratti dei campi sono in [methodology-contracts.json](methodology-contracts.json). Ogni skill include un esempio JSON nella propria cartella references. Validare dalla radice con `python3 scripts/validate_methodology.py NOME_SKILL scheda.json` e avviare i test con `python3 -m unittest discover -s tests -p test_methodology.py -v`. Il workflow Methodology checks esegue questi test. La validazione è strutturale e non attesta veridicità, conformità, qualità editoriale o correttezza semantica. Le prove comportamentali con agenti isolati restano da eseguire.
