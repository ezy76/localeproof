# LocaleProof

Small tool for checking AI translations before they ship. I translate a
lot of UI text and product copy with AI help, and the failure mode is
always the same: the sentence reads fine, but a number changed, a term got
translated three different ways, or the tone went from casual to corporate.

LocaleProof stores a source text and its translation on GenLayer, with an
optional glossary of terms that must be rendered a specific way. Calling
`judge` makes validators score three things from 0 to 5: meaning,
terminology, and tone. The pass/review/fail verdict is computed from those
scores in plain contract code, not by the model.

The consensus rule took some thought. Two validators running the same
prompt will not produce identical scores, so requiring exact equality
would fail most of the time. Instead validators agree when they reach the
same verdict and every score is within 1 point of the leader's. That is
strict enough to catch a bad translation and loose enough to converge.

Verdict rules:

- pass: meaning at least 4, and no bucket below 3
- fail: meaning 2 or below, or any bucket at 1 or below
- review: everything else, a human should look at it

## Contract

`contracts/localeproof.py`

- `submit_pair(source_lang, target_lang, source_text, translation, glossary_json)`
- `judge(pair_id)` returns pass, review, or fail
- `get_pair(pair_id)` returns scores, verdict, and the reviewer's note

Texts are capped at 1200 characters. This is meant for UI strings and
short paragraphs, not whole documents.

## Deploy

```
npm install genlayer-js
PRIVATE_KEY=0x... node scripts/deploy.mjs
```

The script deploys to StudioNet and judges one Indonesian to English pair
with a glossary, so you can see the scores it produces.

## Tests

`tests/test_logic.py` checks the verdict derivation and score clamping.

## Deployed

StudioNet: `0xe7199513d3a7189B3655E0055eFc46559c0c6D36`
Explorer: https://explorer-studio.genlayer.com/address/0xe7199513d3a7189B3655E0055eFc46559c0c6D36

First live run: an Indonesian shipping notice translated to English scored 5/5/5, verdict pass.
