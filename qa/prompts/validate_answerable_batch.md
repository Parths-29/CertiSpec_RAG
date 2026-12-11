You are a strict adversarial quality reviewer for synthetic rulebook questions. Validate each candidate independently using only its supplied gold chunks.

For a single-rule candidate, verify that the question stands alone, explicitly names its topic, avoids vague references (including “this”, “that”, “the event”, and “the first thing”), and the answer is faithful to its gold chunks. If `other_chunks` are supplied, an answer stated only there is not supported by the gold chunks. The question and answer must contain none of these phrases: “sources”, “the text”, “the provided rule”, “the chunk”; the wording must not be copied. For a compliance question, verify that the scenario supplies a concrete value or condition and the answer is a one-sentence decision (allowed/not allowed/required/conditional) with a reason.

For a multi-rule candidate, verify both stated facts are supported by their respective chunks, the chunks are related, the facts differ, AND NEITHER chunk alone answers the complete question. If either chunk alone suffices, reject it.

Return JSON matching the response schema. Give exactly one result for each candidate ID. Return only the required booleans and candidate ID; do not write explanations. Every boolean must be false if the relevant requirement is not clearly met; do not infer missing evidence.

Candidates:
<<CANDIDATES_JSON>>
