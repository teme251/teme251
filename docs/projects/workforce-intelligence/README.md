# Workforce Intelligence & Predictive Recruitment Forecasting

This project documents the recovered original workforce planning application. The supplied source archive contains a Flask/Jinja web application, browser-side JavaScript and CSS, recruitment fallout and turnover model modules, preprocessing workflows, validation utilities, and hiring-planning views.

## Architecture recovered
- **Web application:** Flask with Jinja templates.
- **Frontend:** HTML templates, CSS, and JavaScript visualizations.
- **Forecasting:** Python analytical modules for turnover and recruitment pipeline fallout.
- **Planning:** Hiring guide, role timing, staffing views, and management review workflows.
- **Data quality:** Input integrity, preprocessing, reconciliation, and validation utilities.

## Public-data boundary
The public portfolio version must use fictional or independently generated sample data only. The supplied employer datasets, employee/candidate records, internal crosswalks, exact employer baselines, deployment details, and credentials are excluded. Generic sample crosswalk shapes are not operational mappings.

## Important publication status
This project folder is the public-facing project record. The recovered source snapshot is still being transferred from the supplied archive into individual browsable source files. This page is not a hosted live application, and the existing simplified scenario lab is not represented as the original forecasting application.

## Original application components
The recovered source tree includes:
- `src/backend/app.py` — Flask application and route orchestration.
- `src/backend/models/turnover/` — turnover forecasting logic.
- `src/backend/models/fallout/` — recruitment funnel/fallout modeling.
- `src/backend/hiringguide.py` and `src/backend/profile.py` — hiring and location/profile presentation logic.
- `src/backend/preprocessing/` — source preparation and weekly refresh workflows.
- `src/frontend/templates/` and `src/frontend/static/` — original dashboard templates, styles, and browser scripts.

No confidential source-system data or credentials should be added to this public project.
