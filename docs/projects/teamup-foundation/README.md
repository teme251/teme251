# TeamUP — Rental Sales Agent Performance & Coaching

This folder exposes the recovered Python source foundation from the original coaching automation work. It includes the agent/location normalization modules, behavior-observation reshaping, source-combination pipeline, coaching recommendation function, prompt, synthetic sample records, and tests.

## Source code in this folder
- `src/normalize/`: agent identifier normalization, location resolution, and behavior-observation reshaping.
- `src/pipeline/combine.py`: combines fictional sales, customer-feedback, and behavior sample records.
- `src/coaching/coach.py`: builds the coaching prompt and supports an offline mock recommendation path.
- `prompts/`, `sample_data/`, `reference/`, and `tests/`: prompt, fictional records, fictional location crosswalk, and tests.

## Existing front-end components
The original public front-end prototypes are maintained in their own repositories:
- [Rental Sales Agent Monitor](https://github.com/teme251/rsa-monitor) — standalone sample-data performance dashboard.
- [Rental Sales Agent Operations Portal](https://github.com/teme251/rsa-ops-portal-v3) — structured observation capture interface.
- [Rental Sales Agent Performance Metrics](https://github.com/teme251/RSA-PMS-v3) — team and individual reporting views.

## Local run
```bash
pip install -r requirements.txt
python -m src.pipeline.combine
python -m src.coaching.coach --mock
pytest -q
```

## Confidentiality and scope
The CSV records and location labels in this folder are fictional. Employer records, credentials, production integrations, and internal mappings are excluded. The supplied TeamUP ZIP contained this Python foundation, not the advanced React TeamUP dashboard. The three front-end repositories above are separate prototypes and are not represented as that missing React application.
