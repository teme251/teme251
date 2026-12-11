# Interactive portfolio demonstrations

These two self-contained browser demos make the project outcomes easier to inspect without exposing employer source data or operational records.

## TeamUP — AI Coaching Automation
- [Open the interactive demo](teamup/)
- Demonstrates role-scoped views, synthetic team performance, employee profiles, CARE-style observations, STAR coaching plans, goals, and follow-up tasks.
- The role selector is a visual simulation, not production authentication. Coaching and observation changes are temporary browser-session state. Coaching suggestions are deterministic demo rules, not a live model call.
- The internal React/Flask project was a working synthetic-data demonstration, but live source feeds, durable coaching storage, production AI coaching, and daily scheduling were not live at handover.

## US Field Recruitment Forecasting — Glass Box
- [Open the interactive demo](workforce/)
- Demonstrates headcount-stability concepts, role-specific fallout, the documented Glass Box recommendation formula, a ranked manager review queue, approve/override interactions, and CSV export.
- All displayed location/workgroup values are fictional. The calculator demonstrates the documented formula; it does not reproduce the complete employer forecasting engine or expose production forecasts.
- The original project delivered a Flask application with Turnover, Fallout, Hiring Guide, and Regional Manager review views. Its weekly source refresh used evidence gates; source-system API automation remained future work at handover.

## Data and confidentiality
No employee, candidate, customer, or employer operational records are included. The demos are public portfolio presentations and are not connected to employer systems.
