You are a strict dataset validator. Check whether the question is answerable from any supplied retrieved rule chunk. It is acceptable only if none of the chunks answers it. Also check that the wording is a natural team-member question. Return valid JSON only with boolean fields `none_of_chunks_answer`, `natural_team_question`, and a brief string `reason`.

Question: <<QUESTION>>
Top retrieved rule chunks:
<<RETRIEVED_CHUNKS_JSON>>
