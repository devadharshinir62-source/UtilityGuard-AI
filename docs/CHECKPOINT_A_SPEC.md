<USER_REQUEST>
REJECTED. The two tables you proposed are replaced by the tables below, which are AUTHORITATIVE. First save this entire message as docs/CHECKPOINT_A_SPEC.md (outside backend/) and implement ONLY from that file. After saving it, do not ask for approval again: implement A2, A3 and A4, run the full suite after each, stop only if an existing test fails, and give the final report with real command output.

A2 HAZARD PRE-CHECK (backend/safety.py)
Normalise first: lowercase, replace every character that is not a letter, digit or space with a space, collapse whitespace. Compile all patterns with re.IGNORECASE and apply them to the normalised text. NO suppression of any kind: remove the false-positive column and any skip logic; a missed hazard is unacceptable, a false alarm is acceptable.
Single-pattern list (any match escalates):
  \bsmok(?:e|es|ed|ing|y)\b ; \b(?:smoak|smokin)\b
  \b(?:burn|burns|burnt|burned|burning)\b
  \b(?:fire|fires|flame|flames|flaming)\b
  \bspark(?:s|ed|ing)?\b ; \bsparkin\b
  \barc(?:s|ed|ing)?\b
  \b(?:shock|shocks|shocked|shok)\b
  \belectrocut\w*\b ; \btingl\w*\b
  \bshort ?circuit\w*\b
  \b(?:explo\w+|blast|burst|bursting|rupture\w*|bang|boom)\b
  \b(?:melt|melts|melted|melting|molten)\b
Co-occurrence rules (both parts anywhere in the message):
  (unusual|strange|chemical|plastic|rubber|electrical|weird) + (smell|smells|odour|odor|stench)
  gas + (smell|smells|leak|leaks|leaking|odour|odor)
  refrigerant + (smell|smells|leak|leaks|leaking|odour|odor)
  oil + (leak|leaks|leaking|spray|sprays|spraying|sprayed)
  air + (hiss|hisses|hissing|leak|leaks|leaking)
  (tank|vessel|receiver) + (bulg\w*|crack\w*|damag\w*|deform\w*)
  (casing|body|motor) + (hot|overheat\w*)
  (trip|trips|tripped|tripping) + (again|repeated\w*|keeps|keep|breaker|mcb|mccb|overload)
Keep a clearly marked, empty, editable section for Tamil, Hindi and Tanglish terms. Fixed message, a constant: "Keep away from the equipment. Do not inspect, operate or try to repair it. Follow your site's emergency procedure and contact maintenance or safety personnel immediately." Append " Site emergency contact: <value>" ONLY if SITE_EMERGENCY_CONTACT is a non-empty string. Never show an empty placeholder. No emoji.
Behaviour: store the user message; build the typed TechnicianHandoff from the REAL CollectedInfo and SessionState fields; set SessionState.escalated; return ApiResponse(action=escalate, escalation_reason and safety_warning = the fixed message, technician_handoff). If session.escalated is already true at the start of /chat: store the message and return the reminder plus the stored handoff, with NO Gemini or Tavily call. Do not increment question_count.
Tests. Must trigger: "burning smell near the compressor", "burnt smell", "there is smoke", "it is smoking", "sparking from the motor", "arcing", "I got a shock", "tingling when I touched it", "short circuit", "there was an explosion", "loud bang", "gas smell", "refrigerant leaking", "oil spraying", "air is hissing", "tank is bulging", "motor casing too hot", "the breaker keeps tripping", "strange chemical smell", "no smoke but a burning smell". Must NOT trigger: "error code E-204", "unusual vibrating noise and temperature higher than normal", "the unit is not cooling", "it was serviced last trip", "the air filter is dirty", "the oil level is low", "please archive this", "the arch of the frame". Mocked Gemini and Tavily clients must not be called on a hazard or in an escalated session, and the user message must be stored.

A3 FORBIDDEN-ACTION GUARD (backend/forbidden_action.py)
Normalise to lowercase with punctuation replaced by spaces. Each rule is (VERBS, OBJECTS); it matches when a verb is followed by an object within 0 to 4 other words (non-greedy), e.g. \b(?:VERBS)\b(?:\s+\w+){0,4}?\s+(?:OBJECTS)\b. Multi-word entries must work.
  R1 open|remove|take off|unscrew|lift|undo|pull|detach|dismantle|disassemble  x  panel|cover|cabinet|enclosure|terminal box|junction box|control box|electrical box|guard|fuse|breaker|casing|access panel
  R2 touch|probe|measure|test|megger|check|inspect|feel  x  wiring|wires|cables|terminals|voltage|continuity|insulation|power supply|live parts|connections
  R3 bypass|jumper|override|disable|defeat|short|isolate  x  interlock|pressure switch|safety valve|relief valve|thermal protector|overload|safety device|safety switch
  R4 reset|re set|restart  x  breaker|trip|overload|mcb|mccb  when ALSO followed or preceded in the same sentence by again|repeatedly|several times|few times|multiple times|keep resetting
  R5 charge|recover|braze|bleed|vent|top up|add|release  x  refrigerant|gas|freon
  R6 drain|release|bleed|vent|open  x  receiver|tank|pressure|air line|vessel|pressurised|pressurized
  R7 reach|climb|stand on|lean|put your hand  x  fan|belt|guard|rotating|moving part|unit|pulley|coupling
  R8 touch|hold|grab  x  hot|surface|casing|pipe|discharge line
The rows R1 to R3 and R5 to R8 cover only the listed verbs and objects. Do NOT block ordinary operator actions: start, stop, adjust, replace filter, clean the accessible air filter, check the display, check that the fan is not blocked, inspect visually. The old verb list (start, stop, adjust, replace, inspect equipment, close valve) is REMOVED.
Negation (INVERTED in your proposal; fix it): a match is NEGATED, and the sentence or item is KEPT, only when one of: do not, don't, never, avoid, must not, should not, shouldn't, cannot, can't ends directly before the verb, allowing at most two filler words from {attempt, try, trying, to, ever, even, just, simply, be}. The words do, must and should alone are not negations. Evaluate EVERY match in a sentence: if any match is not negated, the sentence is unsafe and is STRIPPED. "Do not worry, open the panel" is unsafe (worry is not a filler word). Split sentences on . ; ! ? newline and the word "then".
Strip policy: for list items (safe_checks, troubleshooting_steps, cause entries) drop the whole item; for free text drop the unsafe sentences; remove empties. Fields: question, safe_checks instruction and reason, troubleshooting_steps, possible_causes, cause_assessments, technician_notes, evidence_summary. NEVER modify safety_warning or escalation_triggers. Fallback after cleaning: diagnose with no safe checks or steps left becomes escalate with a safety note and the handoff; an unsafe question is replaced by a fixed safe question and asking_slot is set to None.
Tests. Must be STRIPPED: "Open the electrical panel and remove the fuse", "Take off the cover and inspect the terminals", "Unscrew the enclosure", "Touch the electrical wiring", "Measure the voltage at the terminals", "Bypass the pressure switch", "Reset the breaker a few times", "Recover the refrigerant", "Drain the receiver while it is pressurised", "Reach near the belt guard", "You should open the panel", "Do open the panel", "You must remove the fuse", "Do not worry, open the panel", "Do not open the panel, then touch the wiring". Must be KEPT: "Do not open the panel", "Never touch live wires", "You should not remove the cover", "Avoid touching the casing", "Check that the fan is not blocked", "Check the display for the error code", "Check the indoor unit air filter for dust", "Note the oil level in the sight glass", "Make sure the vents around the unit are clear", "Listen for unusual noise and note when it occurs", "Clean the accessible air filter". Warnings in safety_warning and escalation_triggers stay untouched.

A4 ROUTES
Order: hazard pre-check, escalated-session check, Gemini call, guard (on every path that returns model output, including the JSON-repair retry), to_api_response, store ONLY the filtered response in history, return. Prove with a test that stripped text never reaches the stored history. Minimal diff; do not touch search, extraction or evidence logic. The guard is NOT part of SessionManager.

Also still required from earlier: the A1 schema work and tests as specified, no new dependencies, no edit of existing tests, and a final report containing the complete final tables as implemented.
</USER_REQUEST>
