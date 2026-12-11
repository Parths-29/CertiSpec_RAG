You are a strict dataset validator. For each candidate, inspect only its supplied top-10 retrieved rule chunks. Accept it only if none of those chunks answers the question and the question sounds like a natural team-member question. Return valid JSON only as {"validations":[{"candidate_id":"...","none_of_chunks_answer":true,"natural_team_question":true,"reason":"..."}]}. Return exactly one validation for each candidate ID.

Candidates:
<<CANDIDATES_JSON>>
