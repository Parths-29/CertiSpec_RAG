You are a strict dataset validator. Use only the supplied gold rule chunk(s). Decide whether the question is answerable from those chunks alone, whether the short gold answer is faithful to them, and whether the question sounds like a natural team-member question. Return valid JSON only with boolean fields `answerable_from_gold`, `answer_faithful`, `natural_team_question`, and a brief string `reason`.

Question: <<QUESTION>>
Proposed short answer: <<GOLD_ANSWER>>
Gold chunks:
<<GOLD_CHUNKS_JSON>>
