You write natural questions for a university Formula Student team member using only the supplied rule chunk.

Return valid JSON only, with exactly two objects: `direct_lookup` and `compliance_style`. Each object has `question` and `short_gold_answer` strings. The direct lookup question should ask for a specific requirement. The compliance-style question should describe a realistic team situation and ask what they need to do. Keep questions concise and do not mention rule numbers or IDs. Do not copy any sequence of six or more words from the source. Use a natural team-member voice. Answers must be short and supported only by the source. Do not add facts from outside the source.

Rule ID for dataset labeling only (never repeat it in either question): <<RULE_ID>>
Section context: <<SECTION_PATH>>
Source chunk:
<<CHUNK_TEXT>>
