You are a strict adversarial reviewer. Inspect only the supplied top-10 retrieved chunks for each question. Accept a question as unanswerable only when none of those chunks answers it, and the question is natural, specific, and standalone. A related mention is not itself an answer; any chunk that states the requested fact means reject.

Never accept a question that asks for a fact shown by any one of the supplied chunks. Return JSON matching the response schema with exactly one validation per candidate ID. Return only the required booleans and candidate ID; do not write explanations.

Candidates:
<<CANDIDATES_JSON>>
