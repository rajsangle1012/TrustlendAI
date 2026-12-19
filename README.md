# TrustLendAI

TrustLendAI helps MSME lenders decide which applications they can review remotely and which may need a site visit.

[Technical brief](docs/TrustLendAI-Technical-Brief.pdf) · [Hosting guide](docs/HOSTING.md) · [All demo accounts](DEMO-ACCOUNTS.csv)

## 1. Run locally

Open the folder containing `project.py` in VS Code. Use PowerShell with 64-bit Python 3.12–3.14. No API key is required.

**Install once**

```powershell
py project.py setup
```

**Start the app**

```powershell
py project.py run
```

Open [localhost:8000](http://localhost:8000). Press **Ctrl+C** to stop.

## 2. Try a demo case

| Role | Email | Password |
|---|---|---|
| Lender | `lender1@trustlend.test` | `ReviewDemo8!` |
| Borrower | `borrower03@trustlend.test` | `BorrowDemo8!` |

1. Sign in as the lender and open **TL-1003**.
2. Expand **Submitted profile & evidence** to compare the business address with the photo and video locations.
3. Ask **Tara** to “Draft a request” for the borrower.

Use fictional data only. The hosted preview is read-only.

## 3. System architecture

```mermaid
flowchart TD
    A[Borrower · React] --> B[FastAPI]
    B <--> C[(SQLite)]
    B --> D[Document OCR and video frames]
    D --> E[Identity, location and cash-flow checks]
    E --> F[Scores and suggested review path]
    E --> G[Tara · Evidence retrieval]
    F --> H[Lender dashboard · React]
    G --> H
```
