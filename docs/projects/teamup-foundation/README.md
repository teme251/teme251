# TeamUP — Rental Sales Agent Performance & Coaching

This project area exposes the recovered, sanitized source foundation from the original TeamUP coaching automation work. The code combines sales, customer-feedback, and structured behavior measures, normalizes agent/location keys, reshapes observations, and produces a deterministic coaching recommendation in offline demo mode.

## Source code in this folder
- `src/normalize/`: agent identifier normalization, location resolution, and behavior-observation reshaping.
- `src/pipeline/combine.py`: combines fictional sales, feedback, and behavior sample records.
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
Only fictional sample records and generic sample location labels are included. Employer data, credentials, production integrations, and internal mappings are excluded. The supplied TeamUP archive contained this Python foundation, not the advanced React dashboard; the front-end repositories above are separate prototypes and are not claimed to be the missing React application.
