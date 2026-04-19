# Triage Logic

The intake agent classifies each patient into one of three priority
categories based on the three answers collected during voice intake
(reason for visit, symptoms, duration).

## Classification tiers

| Tier | Token | Meaning | Typical response time |
|---|---|---|---|
| `CRITICAL` | 🔴 Red | Life-threatening; bypass the queue, go to emergency care | Immediate |
| `URGENT` | 🟡 Yellow | Serious but not immediately life-threatening | Minutes |
| `NON_URGENT` | 🟢 Green | Stable; standard queue | Hours |

This maps loosely to the top three levels of the [Emergency Severity Index
(ESI)](https://en.wikipedia.org/wiki/Emergency_Severity_Index) used in
many U.S. ERs, though the ESI has five levels and is only used for
educational framing here.

## Current implementation: keyword matching

The classifier concatenates `reason + symptoms + duration` into a single
lowercased string and checks for presence of keywords.

### CRITICAL keywords
`chest pain`, `can't breathe`, `cannot breathe`, `unconscious`, `stroke`,
`heart attack`, `collapse`, `severe bleeding`, `bleeding heavily`,
`blue lips`, `numb`, `emergency`, `passed out`.

### URGENT keywords
`fever`, `high temperature`, `dizzy`, `shortness of breath`, `breathing`,
`vomit`, `severe pain`, `fainted`, `broken`, `fracture`, `migraine`.

### NON_URGENT (default)
Anything that doesn't hit the above lists.

## Vitals selection

In addition to priority, we choose which vitals instruments to present:

| Symptom keywords | Instrument |
|---|---|
| fever, hot, chills, temperature, cold, flu | Thermometer |
| dizzy, breath, heart, pulse, weak, fatigue, faint, oxygen, chest | Pulse oximeter |
| headache, pressure, hypertension, blood pressure, migraine | BP cuff |
| (no match) | Thermometer + Pulse oximeter (default combo) |

Multiple instruments are presented in sequence if multiple categories match.

## Example walkthroughs

### Example 1 — "Chest pain, can't breathe, 20 minutes"
- Hits CRITICAL (`chest pain`, `can't breathe`).
- Matches pulse ox symptom keywords (`chest`, `breath`).
- Flow: greeting → pulse oximeter → 🔴 red token.

### Example 2 — "Fever and cough, 3 days"
- Hits URGENT (`fever`).
- Matches thermometer (`fever`) and pulse ox (`cough` has `breath`? no — falls back to default if nothing).
- Flow: greeting → thermometer → pulse oximeter → 🟡 yellow token.

### Example 3 — "Mild headache, since morning"
- No CRITICAL / URGENT match → NON_URGENT.
- Matches BP cuff (`headache`).
- Flow: greeting → BP cuff → 🟢 green token.

## Why keywords, not an LLM?

For a hackathon proof-of-concept, keywords are:

- **Deterministic** — same input always gives same output; easy to demo.
- **Fast** — no API latency, no token budget.
- **Offline** — works without internet.
- **Auditable** — every decision can be traced to a specific rule.

The tradeoff is that keywords miss nuance ("I feel okay but yesterday I
collapsed" is CRITICAL, not NON_URGENT). See "Next steps" below.

## Next steps — LLM-based triage

The `classify_triage()` and `select_vitals()` functions in
`intake_agent.py` have the same signature as any text classifier, so
swapping to an LLM is a drop-in change:

```python
def classify_triage(reason, symptoms, duration):
    resp = openai.chat.completions.create(
        model="gpt-4o",
        messages=[
            {"role": "system", "content": TRIAGE_SYSTEM_PROMPT},
            {"role": "user", "content": f"Reason: {reason}\nSymptoms: {symptoms}\nDuration: {duration}"},
        ],
        response_format={"type": "json_object"},
    )
    return json.loads(resp.choices[0].message.content)["triage"]
```

A proper medical LLM triage should:

1. Follow up with clarifying questions when confidence is low.
2. Produce a structured EHR-style note.
3. Justify its priority assignment with a short reasoning trace.
4. Escalate ambiguous cases to human review.
