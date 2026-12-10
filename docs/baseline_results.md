# QA baseline results

No evaluation has run because no synthetic QA dataset has been generated yet. Set `LLM_API_KEY` in the process environment, run the capped five-chunk dry-run, review its measured cost, and complete generation before running `python -m eval.baseline`.

`eval.baseline` reports Recall@1/5/10, MRR, multi-rule full-coverage@10, and top-1 score distributions for unanswerable questions by partition, type, retrieval method, and plain/augmented embedding text. It does not tune retrieval parameters.
