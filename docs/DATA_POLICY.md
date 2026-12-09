# Data policy

- No PDFs or third-party datasets are committed to this repository.
- Download scripts store source documents locally under the gitignored `data/raw/` directory. `data/raw/MANIFEST.json` contains metadata only and may be committed; downloaded PDF files remain ignored.
- The rules PDFs downloaded for review were FS Rules 2024 v1.1, 2025 v1.1, 2026 v1.0, and 2026 v1.1. The 2025 v1.1 and 2026 v1.1 direct PDF links were verified from the [official 2025 rules page](https://www.formulastudent.de/fsg/rules/2025/) and [official 2026 rules page](https://www.formulastudent.de/fsg/rules/). The opening pages (pages 1-10) of each contain the title/contents/changelog and no copyright or licence notice.
- FSG's separate website usage notice says: “All documents, rules, and materials hosted on this website are protected by copyright law.” It further says they may not be reproduced, distributed, modified, publicly displayed, or hosted elsewhere without express written permission. Source: [FSG Rules & Documents](https://www.formulastudent.de/fsg/rules/).
- Do not redistribute PDFs or third-party datasets without express permission from their rights holders.

## Public-release plan

- Public evaluation releases will contain questions, gold rule IDs, and character offsets only.
- Rule chunk text will be rebuilt locally from the downloaded PDFs; PDFs and third-party datasets will not be redistributed in the repository or release artifacts.
