# The Lost & Found Detective

An AI-assisted lost-property service that compares item descriptions, optional photos, time, and location, then guides a claimant through private ownership checks before a handover.

## Architecture

```mermaid
flowchart LR
  Browser[Accessible Jinja2 + vanilla JS] --> API[FastAPI routes + Pydantic]
  API --> Auth[Firebase Authentication]
  API --> Agent[Agent workflow]
  Agent --> Match[Hybrid matching]
  Agent --> Gemini[Gemini analyze / embed / verify]
  API --> Repo[Repository interface]
  Repo --> Firestore[(Firestore)]
  Agent --> Notify[In-app + optional SMTP notifier]
  API --> Maps[Google Maps / Places]
```

The repository uses a small memory adapter for local development and tests, and Firestore when `GOOGLE_CLOUD_PROJECT` is set. Item photos are limited to 5 MB and JPEG/PNG/WebP. The model adapter extracts typed visible attributes and computes an embedding once at report time. Matching prefilters opposite item types and category, then combines semantic similarity, attribute overlap, timestamp plausibility, and Haversine distance. Match explanations describe the strongest signals.

## Agent workflow

On every item report the API persists the report and automatically invokes the agent. It searches stored candidates and stores ranked matches. A likely match notifies both parties; found-item claims enter verification pending. The claimant requests questions derived from the finder's private details, submits answers, and the verifier returns a confidence score. Three attempts are allowed with a five-minute cooldown. Only a verified claim can trigger the owner's handover endpoint. Contact details are not returned by the API. Both-party recovery confirmation is a follow-on feature point; the current handover endpoint sets `NOTIFIED` and offers a public-place suggestion.

States: `REPORTED → MATCH_FOUND → VERIFICATION_PENDING → VERIFIED → NOTIFIED → RECOVERED`; unsuccessful claims become `REJECTED`.

## Google services

- **Gemini API (`google-genai`)**: multimodal attribute extraction, text embeddings, verification questions, and answer scoring. `GEMINI_MODEL` controls the model name.
- **Firestore**: persistent items, matches, claims, and notifications. Application Default Credentials are used in Cloud Run.
- **Firebase Authentication**: protected API identity via verified Firebase ID tokens; enable Google as a provider in Firebase Console.
- **Google Maps / Places**: optional map picker and location autocomplete. Plain address/lat/lng fields remain usable without the map.
- **Cloud Storage**: add a bucket-backed media adapter when persistent photo serving is enabled. The starter keeps photo processing in-memory and does not expose image bytes from the API.
- **Cloud Run + Secret Manager**: container hosting and runtime secret injection.

## Local setup

Requires Python 3.12.

```sh
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```

The local default is an in-memory demo identity (`demo-user`). Set `FIREBASE_AUTH_DISABLED=false` and `FIREBASE_PROJECT_ID` to require Firebase ID tokens. Add a Gemini key for AI-backed analysis; without it the app runs lightweight local matching fallbacks. Run `python scripts/seed.py` to print tiny text-only sample reports.

## Configuration

| Variable | Purpose |
|---|---|
| `GOOGLE_CLOUD_PROJECT` | Enables Firestore repository and selects GCP project |
| `GOOGLE_CLOUD_LOCATION` | Google Cloud region |
| `GEMINI_API_KEY` | Gemini credential (keep in Secret Manager in production) |
| `GEMINI_MODEL` | Multimodal and verification model name |
| `GEMINI_EMBEDDING_MODEL` | Text embedding model name |
| `FIREBASE_PROJECT_ID` | Firebase token verification project |
| `FIREBASE_AUTH_DISABLED` | Local demo switch; must be false in production |
| `GOOGLE_MAPS_API_KEY` | Optional browser Maps key, restricted by referrer/API |
| `ALLOWED_ORIGINS` | Comma-separated CORS origins |
| `MATCH_THRESHOLD`, `MATCH_LIMIT` | Candidate threshold and result count |
| `MAX_UPLOAD_BYTES` | Upload cap, default 5 MiB |
| `VERIFICATION_MAX_ATTEMPTS` | Failed/pass claim attempts cap |
| `VERIFICATION_COOLDOWN_SECONDS` | Minimum time between answer submissions |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` | Optional email notifier |

## Tests and lint

```sh
pytest -q
ruff check app tests scripts
```

GitHub Actions runs both on pushes and pull requests. Tests cover scoring, coordinate and answer validation, agent transitions/notifications, injection-safe output, and invalid uploads.

## Cloud Run deployment

Create the Firestore database and enable Cloud Run, Firestore, Cloud Build, and Secret Manager APIs. Create secrets before deploying:

```sh
gcloud secrets create gemini-api-key --data-file=-
# Paste the key, then Ctrl-Z/Enter on Windows or Ctrl-D on macOS/Linux.
gcloud run deploy lost-found-detective --source . --region us-central1 \
  --allow-unauthenticated \
  --set-env-vars GOOGLE_CLOUD_PROJECT=YOUR_PROJECT,FIREBASE_PROJECT_ID=YOUR_PROJECT,FIREBASE_AUTH_DISABLED=false,ALLOWED_ORIGINS=https://YOUR_DOMAIN \
  --set-secrets GEMINI_API_KEY=gemini-api-key:latest
```

Grant the Cloud Run service account Firestore access and Secret Manager Secret Accessor for the Gemini key. Set Maps and SMTP credentials through Secret Manager as needed. Restrict browser Maps keys to your deployed domain. Configure Firebase Authentication with Google provider and the deployed domain. The container listens on Cloud Run's `$PORT` and runs as a non-root user.

## Security and accessibility

Pydantic bounds descriptions, coordinates, answer counts, and private detail length. Upload MIME type and byte size are checked. Firebase tokens are verified on protected routes when production auth is enabled. Sensitive details and verification questions are excluded from public item/claim response models. User-provided prompt content is bracketed as untrusted, and Gemini outputs are validated. CSP, frame/content-type/referrer headers, and an explicit CORS allowlist are set. The UI has semantic landmarks, a skip link, labeled fields, live status announcements, visible keyboard focus, reduced-motion support, and non-map location entry.

Firebase browser sign-in uses FIREBASE_WEB_API_KEY, FIREBASE_AUTH_DOMAIN, and FIREBASE_APP_ID. Enable the Google provider and register your domains in Firebase Authentication.
