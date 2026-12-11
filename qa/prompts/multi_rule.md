Write one natural, standalone question for a Formula Student team member that requires combining two related rules. The facts in the two rules differ. Related rules must be siblings or have an explicit cross-reference.

Return a JSON object matching the response schema with `question`, `short_gold_answer`, `fact_a`, and `fact_b`. `fact_a` must state the fact contributed by chunk A and `fact_b` the fact contributed by chunk B. The short answer must combine both facts and explain their relationship.

Neither rule chunk alone may answer the whole question. Never say “sources”, “the text”, “the provided rule”, or “the chunk” in a question or answer. Never mention rule IDs in the question. Do not copy any sequence of six or more words from either rule. Use only the supplied rules.

Related rule chunks:
<<SOURCES_JSON>>
