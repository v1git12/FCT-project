# Test run: 10 names

Run against the live app (OFAC SDN + synthetic sample news), threshold 0.6. 'match' = top similarity ≥ 0.80.

| # | Query | Scenario | Result | Similarity | News | OK |
|---|---|---|---|---|---|---|
| 1 | Nicolas Maduro Moros | exact name on OFAC | Nicolas MADURO MOROS | 1.0 | 0 | yes |
| 2 | Maduro Nicolas | name order swapped | Nicolas MADURO MOROS | 0.765 | 0 | NO |
| 3 | Nicolas Maduro Moroz | one-letter typo | Nicolas MADURO MOROS | 0.85 | 0 | yes |
| 4 | Muhammad Zaydan | listed ALIAS of 'Abu ABBAS' | Abu ABBAS | 1.0 | 0 | yes |
| 5 | Banco Nacional de Cuba | company, exact | BANCO NACIONAL DE CUBA | 1.0 | 0 | yes |
| 6 | Aerocaribean Airlines | company, misspelled | AEROCARIBBEAN AIRLINES | 1.0 | 0 | yes |
| 7 | Иван Петров Тестов | Cyrillic spelling of synthetic entry (+news) | Ivan Petrov Testov | 1.0 | 2 | yes |
| 8 | Acme Shell Holdings | name without 'Ltd' (+news) | Acme Shell Holdings Ltd | 0.85 | 1 | yes |
| 9 | Bernie Madoff | fraudster, not sanctioned | no candidate |  | 0 | yes |
| 10 | Jane Elizabeth Carter | ordinary unlisted name | no candidate |  | 0 | yes |

## Notes
- **#2 is marked NO only because of my 0.80 cut-off.** The app did return the right entity as the top candidate (0.765) and shows it at the default 0.6 threshold. The query also drops the third name "Moros", which is why it scores below 1.0.
- #9 and #10 return no candidate because neither name is on the loaded lists. That is a correct result for these data, not proof that these people are clean.
- Full JSON for each query (explanation, audit block, evidence) is in `01.json` to `10.json`.
