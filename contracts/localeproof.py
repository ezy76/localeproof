# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }
"""LocaleProof - translation-equivalence QA as a GenLayer primitive.

Localization teams ship AI translations with no independent check that the
meaning survived. LocaleProof records a source/translation pair (plus an
optional glossary of terms that must be rendered a specific way) and lets
validators judge equivalence on-chain.

Consensus design (numeric tolerance):
- The leader scores three buckets 0-5: meaning, terminology, tone.
- The verdict (pass / review / fail) is derived DETERMINISTICALLY from the
  buckets, in plain contract code - never asked of the model.
- Validators re-score independently and agree when the derived verdict is
  identical AND every bucket is within 1 point of the leader's. Exact
  score equality between LLM runs is unrealistic; verdict equality plus
  bounded drift is the equivalence rule that actually converges.
- Scores are clamped and type-checked before use, so a malformed model
  answer can never reach storage.
"""

import json
from dataclasses import dataclass
from genlayer import *
import genlayer.gl.vm as glvm

MAX_TEXT_CHARS = 1200
BUCKETS = ("meaning", "terminology", "tone")


def derive_verdict(meaning: int, terminology: int, tone: int) -> str:
    """Deterministic verdict from buckets. Pure function, unit-tested."""
    lowest = min(meaning, terminology, tone)
    if meaning >= 4 and lowest >= 3:
        return "pass"
    if meaning <= 2 or lowest <= 1:
        return "fail"
    return "review"


def clamp_bucket(value) -> int:
    try:
        n = int(value)
    except Exception:
        raise gl.vm.UserError("bucket score is not an integer")
    if n < 0:
        return 0
    if n > 5:
        return 5
    return n


@allow_storage
@dataclass
class Pair:
    id: str
    source_lang: str
    target_lang: str
    source_text: str
    translation: str
    glossary_json: str    # JSON object {source term: required rendering}
    submitter: str
    verdict: str          # "" until judged
    meaning: u256
    terminology: u256
    tone: u256
    note: str             # one-line reviewer note from the leader
    rounds: u256


class LocaleProof(gl.Contract):
    pairs: TreeMap[str, Pair]
    order: DynArray[str]
    counter: u256

    def __init__(self):
        self.counter = u256(0)

    @gl.public.write
    def submit_pair(
        self,
        source_lang: str,
        target_lang: str,
        source_text: str,
        translation: str,
        glossary_json: str,
    ) -> str:
        """Register a translation pair. glossary_json may be "{}"."""
        if not source_text.strip() or not translation.strip():
            raise gl.vm.UserError("source_text and translation are required")
        if len(source_text) > MAX_TEXT_CHARS or len(translation) > MAX_TEXT_CHARS:
            raise gl.vm.UserError("texts are limited to 1200 chars")
        try:
            glossary = json.loads(glossary_json or "{}")
        except Exception:
            raise gl.vm.UserError("glossary_json must be a JSON object")
        if not isinstance(glossary, dict):
            raise gl.vm.UserError("glossary_json must be a JSON object")

        self.counter = u256(int(self.counter) + 1)
        pair_id = "pair-" + str(int(self.counter))
        self.pairs[pair_id] = Pair(
            id=pair_id,
            source_lang=source_lang.strip(),
            target_lang=target_lang.strip(),
            source_text=source_text.strip(),
            translation=translation.strip(),
            glossary_json=json.dumps(glossary, sort_keys=True),
            submitter=gl.message.sender_address.as_hex,
            verdict="",
            meaning=u256(0),
            terminology=u256(0),
            tone=u256(0),
            note="",
            rounds=u256(0),
        )
        self.order.append(pair_id)
        return pair_id

    @gl.public.write
    def judge(self, pair_id: str) -> str:
        """Score the pair under validator consensus. Returns the verdict."""
        if pair_id not in self.pairs:
            raise gl.vm.UserError("unknown pair id")
        pair = self.pairs[pair_id]
        source_lang = pair.source_lang
        target_lang = pair.target_lang
        source_text = pair.source_text
        translation = pair.translation
        glossary_json = pair.glossary_json

        def score() -> dict:
            prompt = f"""You are a bilingual localization reviewer.
Source language: {source_lang}
Target language: {target_lang}
Required glossary (source term -> required rendering): {glossary_json}

SOURCE:
{source_text}

TRANSLATION:
{translation}

Score each bucket from 0 (broken) to 5 (flawless):
- meaning: is all information preserved, nothing added or dropped?
- terminology: are glossary terms rendered as required, and is domain
  vocabulary correct? If the glossary is empty, judge vocabulary alone.
- tone: does the register (formal/casual, urgency, politeness) match?

Answer with JSON only:
{{"meaning": <0-5>, "terminology": <0-5>, "tone": <0-5>,
  "note": "<one short sentence naming the biggest issue, or 'clean'>"}}"""
            raw = gl.nondet.exec_prompt(prompt, response_format="json")
            if not isinstance(raw, dict):
                raise gl.vm.UserError("model did not return a JSON object")
            return {
                "meaning": clamp_bucket(raw.get("meaning")),
                "terminology": clamp_bucket(raw.get("terminology")),
                "tone": clamp_bucket(raw.get("tone")),
                "note": str(raw.get("note", ""))[:200],
            }

        def validator_fn(leader_result) -> bool:
            if not isinstance(leader_result, glvm.Return):
                return False
            leader = leader_result.calldata
            if not isinstance(leader, dict):
                return False
            for bucket in BUCKETS:
                if bucket not in leader:
                    return False
            mine = score()
            leader_verdict = derive_verdict(
                int(leader["meaning"]), int(leader["terminology"]), int(leader["tone"])
            )
            my_verdict = derive_verdict(mine["meaning"], mine["terminology"], mine["tone"])
            if leader_verdict != my_verdict:
                return False
            # Numeric tolerance: buckets may drift by at most 1.
            return all(abs(int(leader[b]) - mine[b]) <= 1 for b in BUCKETS)

        result = glvm.run_nondet_unsafe(score, validator_fn)

        pair.meaning = u256(result["meaning"])
        pair.terminology = u256(result["terminology"])
        pair.tone = u256(result["tone"])
        pair.note = result["note"]
        pair.verdict = derive_verdict(
            result["meaning"], result["terminology"], result["tone"]
        )
        pair.rounds = u256(int(pair.rounds) + 1)
        self.pairs[pair_id] = pair
        return pair.verdict

    @gl.public.view
    def get_pair(self, pair_id: str) -> str:
        if pair_id not in self.pairs:
            raise gl.vm.UserError("unknown pair id")
        p = self.pairs[pair_id]
        return json.dumps({
            "id": p.id,
            "source_lang": p.source_lang,
            "target_lang": p.target_lang,
            "source_text": p.source_text,
            "translation": p.translation,
            "glossary": json.loads(p.glossary_json),
            "submitter": p.submitter,
            "verdict": p.verdict,
            "meaning": int(p.meaning),
            "terminology": int(p.terminology),
            "tone": int(p.tone),
            "note": p.note,
            "rounds": int(p.rounds),
        }, sort_keys=True)

    @gl.public.view
    def list_ids(self) -> str:
        return json.dumps([i for i in self.order])

    @gl.public.view
    def total(self) -> int:
        return int(self.counter)
