FIX CSS DEFINITIVE

1. Stop every old uvicorn/python server (Ctrl+C).
2. Extract this ZIP to a NEW folder.
3. Open a terminal in the folder containing backend and frontend.
4. Run: python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
5. Open: http://127.0.0.1:8000/?v=20260918
6. Press Ctrl+Shift+R.

This version uses /css/style.css with cache busting and also embeds a CSS fallback in HTML.
Do not open an older extracted folder or a second server on port 8000.
