# Host a reviewer link

Use [Render Web Services](https://dashboard.render.com/) for a temporary, read-only preview. The included preview uses a separate copy of the fictional portfolio with cached extraction results, disables external model calls and blocks registration, uploads, edits and decisions on the server. Local mode keeps the full workflow.

1. Create an empty GitHub repository. A private repository works if you authorize Render to read it. Push the **contents** of the project folder so `project.py` sits at the repository root. For a first push, replace YOUR-USERNAME below. Check the staged files before committing.
   
   ```powershell
   git init
   git add .
   git status --short
   ```
   
   Confirm `frontend/dist/index.html`, its assets and `backend/portfolio.seed` are included. Keep `.env`, working databases and personal files out of Git. The blank `.env.example` is safe to include.
   
   ```powershell
   git commit -m "Add TrustLendAI reviewer demo"
   git branch -M main
   git remote add origin https://github.com/YOUR-USERNAME/TrustLendAI.git
   git push -u origin main
   ```

2. In Render choose **New → Web Service**, connect the repository and use the settings below. Leave Root Directory blank. Select **Free** if available.

| Setting | Value |
|---|---|
| Runtime | Python 3 |
| Environment variable | `PYTHON_VERSION` = `3.12.10` |
| Build command | `pip install --only-binary=:all: -r backend/preview-requirements.txt` |
| Start command | `python -m uvicorn preview:app --app-dir backend --host 0.0.0.0 --port $PORT --workers 1` |
| Health check path | `/healthz` |

3. Choose **Create Web Service**. Once live, open the assigned HTTPS URL in a private window. Check the **Reviewer preview** banner, sign in as lender 1, open TL-1003 and ask Tara about the scores. Share the service URL and demo login. Anyone with the link can explore the fictional accounts.
4. Warm up the link before presenting. Free services can sleep after 15 idle minutes. The preview resets on restart. Never deploy the writable local entry point with these shared credentials.

[Render FastAPI guide](https://render.com/docs/deploy-fastapi) · [Free service limits](https://render.com/docs/free) · [Python versions](https://render.com/docs/python-version)
