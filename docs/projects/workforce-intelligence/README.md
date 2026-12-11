# Workforce Intelligence & Predictive Recruitment Forecasting

This project folder is the public-facing record for the recovered workforce planning application. The supplied archive contained the original Flask/Jinja application, browser-side assets, recruitment fallout and turnover models, preprocessing workflows, validation utilities, and hiring-planning views.

## Original architecture recovered
- **Web application:** Flask with Jinja templates.
- **Frontend:** HTML templates, CSS, and JavaScript visualizations.
- **Forecasting:** Python analytical modules for turnover and recruitment pipeline fallout.
- **Planning:** Hiring guide, role timing, staffing views, and management review workflows.
- **Data quality:** Input integrity, preprocessing, reconciliation, and validation utilities.

## Browsable source currently published
The following selected original backend modules are published as individual files in this folder:
- `src/backend/bootstrap.py` — environment initialization and secret-reference resolution.
- `src/backend/filtering.py` — shared analytical filtering rules.
- `src/backend/input_integrity.py` — raw-input fingerprinting and reproducibility checks.
- `src/backend/gateway_identity.py` — trusted gateway identity parsing.
- `src/backend/validation.py` — rolling-origin backtesting, WAPE, confidence, and prediction intervals.
- `src/backend/wsgi.py` and `src/backend/requirements.txt` — application entry-point contract and dependencies.

## Publication status and limitations
This is a **partial browsable source snapshot**, not the complete application or a hosted live demo. The main Flask route module, forecasting model packages, preprocessing modules, and dashboard templates/assets from the recovered archive are not yet published as individual files here. The previous ZIP downloads have been removed from the portfolio so the project is presented through browsable project pages rather than archive-download buttons.

## Public-data boundary
The public version must use fictional or independently generated sample data only. Employer datasets, employee/candidate records, private crosswalks, exact employer baselines, deployment details, and credentials are excluded. Generic crosswalk shapes must not be treated as operational mappings.
