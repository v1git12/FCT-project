# Step 3: Sub-Word Tokenization

**Goal:** make spelling and script variants of the same name match. "Petrov", "Petroff", "Pétrov" and "Петров" must produce the same normalised key and overlapping sub-word tokens.

## Tokens (`tokenizer.py`, no dependencies, no training)
For each word, after normalisation:
- `w:<word>`: the whole normalised word (exact matching).
- `g:<trigram>`: character trigrams over the boundary-marked word, e.g. `petrov` → `g:<pe g:pet g:etr g:tro g:rov g:ov>` (fuzzy matching, tolerates typos).

## Normalisation (`normalize_word`)
casefold → strip diacritics/combining marks (NFKD) → transliterate Cyrillic (simplified BGN/PCGN) → fold variants: `ph→f`, `ck→k`, `w→v`, `kh→h`, `y→i`, doubled letters collapsed, word-final `-of`→`-ov`.

The folding is lossy on purpose and is only for matching. Chunk text is never changed.

## Output
`TokenizedChunk` = the `Chunk`, its `tokens`, and `entity_keys` (normalised keys of `chunk.entities`, e.g. `ivan petrov testov`). Step 5 indexes `tokens` lexically and uses `entity_keys` for exact entity lookup; Step 6 uses them as graph node keys.

## Run it
`python3 -m amie.step3_tokenization` reads `out/chunks.jsonl`, writes `out/tokens.jsonl`.

## Known limits
- Only Latin/Cyrillic variants are folded. Arabic and CJK get diacritic stripping only, no transliteration. They still match themselves exactly.
- Aggressive folding can merge distinct names (e.g. Smith/Smyth). Step 6 should treat a key match as a candidate and score it, not as a confirmed hit.
- These tokens are for lexical matching. The embedding model in Step 4 uses its own tokenizer (BPE/WordPiece).
