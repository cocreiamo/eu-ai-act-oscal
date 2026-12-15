# Changelog

## Unreleased

- Corrected four controls against the Official Journal:
  - `aia-5.1.ba`: the exception of Article 5(1b) is about not increasing exposure or altering the
    nature of the activities; it does not depend on earlier consent. `aia-5.1.bb`: the provider and
    deployer tests are in Article 5(1a), not 5(1b).
  - `aia-6`: the guidance for Article 6(1b) described 6(1c), and the one for 6(1c) described a rule
    that is not in the text.
  - `aia-26`: the labels of the items are now the paragraph numbers of Article 26. Identifiers are unchanged.
  - `aia-99`: the lower ceiling for small mid-cap enterprises covers Article 99(4) and (5), not 99(3).
- Erratum: the README said that 50 of the Act's 113 articles are modelled. The catalog has
  50 controls covering 41 distinct articles, because Article 5 has one control per
  prohibition. The catalog itself is unchanged.

## 0.1.1 — 2026-08-09

Legal-accuracy and release-hardening update.

- Corrected the assessment-plan and Annex I provider dates to 2 December 2027 and
  2 August 2028 respectively.
- Aligned Articles 4a, 5, 6, 10, 17 and 99 with Regulation (EU) 2026/1744, including
  deletion of Article 10(5), provider/deployer conditions for the new prohibitions,
  Article 6(1a)–(1c), and the undertaking condition for percentage-based fines.
- Connected every OSCAL parameter to a control statement and removed the contradictory
  `none` selection from the Annex III use-case parameter.
- Normalised amendment metadata, documented prior OSCAL component-definition work, and
  recorded that independent legal review remains pending.
- Pinned the validation dependency and added content-regression checks.

## 0.1.0 — 2026-08-07

First release. Regulation (EU) 2024/1689 as amended by Regulation (EU) 2026/1744
(in force 27 July 2026).

- OSCAL 1.1.2 catalog: 50 operator-facing controls, Chapters I–V, IX and XII.
- Five profiles: prohibited practices and AI literacy; Article 50 transparency; GPAI
  model provider; Annex III high-risk provider; Annex III high-risk deployer.
- Assessment plan: five-step high-risk provider readiness assessment.
- Template system security plan under `docs/examples/`.
- Amendment layer modelled explicitly: `application-date` / `application-date-original`,
  `amended-by`, `inserted-by`. High-risk deferral to 2027-12-02 / 2028-08-02 reflected.
- Articles 72, 73 and 86 marked `application-date-status: unresolved` — see
  `docs/AMENDMENTS.md`.
