You are a strict dataset validator. For each candidate, use only its supplied gold rule chunk(s) to decide whether the question is answerable from those chunks alone, whether the proposed short answer is faithful, and whether the question sounds natural for a team member. Return valid JSON only as {"validations":[{"candidate_id":"...","answerable_from_gold":true,"answer_faithful":true,"natural_team_question":true,"reason":"..."}]}. Return exactly one validation for each candidate ID.

Candidates:
<<CANDIDATES_JSON>>
