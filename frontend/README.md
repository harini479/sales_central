# Sales Central - Frontend UI

This folder is reserved for the Next.js (App Router) + Tailwind CSS web interface for the Sales Central Pitch Co-pilot & Advisor Engine.

It communicates with the Backend REST API (`/api/v1`):
- `POST /api/v1/auth/login` - Advisor and Internal Rep authentication
- `POST /api/v1/chat/start` - Initial 3-option quick reply menu
- `POST /api/v1/chat/intake` - State machine intake router (New Patient, Existing Patient, Feedback)
