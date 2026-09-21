# Suno Saathi

Accessible 1:1 audio calls with live English/Hindi/Gujarati captions and
typed-response text-to-speech. Anyone can start or join a call without an
account. Flask renders the product UI and owns calls and transcripts. LiveKit
carries audio/data, and a Python agent runs Deepgram STT plus Google translation
and TTS.

## Services

- Flask, SQLAlchemy, PostgreSQL
- Self-hosted LiveKit 1.13.5 with Redis
- LiveKit Agents + Deepgram Nova-3
- Google Cloud Translation v3 and Text-to-Speech
- Tailwind/DaisyUI Jinja templates and `livekit-client`
- Separate `/admin` console from env credentials

Audio is never recorded. Only final speech/typed text, translations, speaker
identity, timestamps, and latency measurements are persisted.

## Environment

1. Copy `.env.example` to `.env`.
2. Generate independent random values for `SECRET_KEY` and
   `INTERNAL_AGENT_SECRET`.
3. Add Deepgram and Google Cloud credentials. Enable Cloud Translation and
   Text-to-Speech in the Google project.
4. Put the Google service-account JSON at
   `secrets/google-service-account.json`, or set
   `GOOGLE_APPLICATION_CREDENTIALS_HOST` to its host path.

For browser clients, `LIVEKIT_URL` must be reachable by the browser. The
Compose default is `ws://localhost:7880`; use `wss://` behind HTTPS outside
local development.

## Run with Docker

```shell
docker compose up --build
```

The app starts at `http://127.0.0.1:5000` and migrations run before Gunicorn.
LiveKit listens at `ws://127.0.0.1:7880`.

The development credentials in `livekit.yaml` are local-only. Replace both the
config and Compose values before exposing the system to a network.

## Run locally

Use Python 3.13. Python 3.14 currently triggers warnings in transitive
LiveKit/Pydantic tooling.

```shell
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
npm ci
npm run build
python -m flask --app run.py db upgrade
python run.py
```

Start LiveKit/Redis separately, then start the agent:

```shell
python -m agent.worker dev
```

## Database changes

```shell
python -m flask --app run.py db migrate -m "describe the change"
python -m flask --app run.py db upgrade
```

Review every generated migration before applying it to shared environments.

## Tests

Provider calls are replaced with fakes in the test configuration.

```shell
python -m pytest -q
npm run build
```

The suite covers anonymous start/join sessions, invite claiming, transcript
privacy, idempotent agent ingestion, Gujarati language handling, and provider
contracts.

## Real-service acceptance checklist

Use two browsers with no accounts:

1. Start a call as A with English/hearing. Copy the invite link.
2. Open the invite as B, choose Hindi or Gujarati and a deaf/cannot-speak profile.
3. Confirm a third browser cannot claim or inspect the call.
4. Confirm raw microphone audio in both directions and incremental Nova-3
   captions. B should receive captions in their chosen language when A speaks English.
5. Type a response as B. A should receive English TTS within two seconds;
   B should receive a visible “Message spoken” status.
6. Deny microphone access, interrupt the network, and reconnect. The UI must
   expose each state and keep End Call keyboard-accessible.
7. End from either browser. Confirm duration and one idempotently finalized
   transcript containing final speech and typed entries.
8. Confirm each participant sees the transcript in their preferred language
   in the same browser, can download it, and a third browser receives HTTP 403.
9. Compare stored `stt_latency_ms`, `translation_latency_ms`, and
   `tts_latency_ms` with the MVP targets: 500 ms, 300 ms, and 2 seconds.

## Deploy on Render

Two services from one repository. LiveKit stays on LiveKit Cloud and Postgres
stays managed; neither belongs on the web instance.

The web service needs migrations to finish before Gunicorn starts:

```shell
python -m flask --app run.py db upgrade && gunicorn --bind 0.0.0.0:$PORT --workers 2 --threads 4 --timeout 120 run:app
```

On a 512 MB instance use `--workers 1 --threads 8`. Never append
`python -m agent.worker start` to this command: `A && B & C` backgrounds the
migration instead of sequencing it, and the agent's memory use gets the web
process OOM-killed, which surfaces as a 502 on every path.

For a native Python service, build with
`pip install -r requirements.txt && npm ci && npm run build` and set
`PYTHON_VERSION=3.13`. Under Docker the image `CMD` already honours `PORT`, so
only the migration step needs an override.

Every variable in `ProductionConfig.validate()` must be set or the app raises
`Missing required production configuration` before binding the port. Because
that check reads the environment, uploading the Google key as a Render secret
file is not sufficient on its own:

```
GOOGLE_APPLICATION_CREDENTIALS=/etc/secrets/google-service-account.json
```

Also set `APP_BASE_URL` to the public URL, `SESSION_COOKIE_SECURE=true`, and
`LIVEKIT_URL` to the browser-reachable `wss://` endpoint.

The agent is the second service, started with `python -m agent.worker start`.
It needs the same credentials plus `INTERNAL_API_BASE_URL` pointing at the web
service's public URL. Without it, calls still connect and carry audio, but
captions, translation, and type-to-speak do not work.

A background worker is the right service type, but the free plan does not
include one. On free, deploy the agent as a second web service: it binds `PORT`
for its own health endpoint, which is enough to satisfy the platform. Free web
services also spin down after inactivity, and nothing sends the agent inbound
traffic, so keep it awake with an external uptime ping against its URL or
captions will stop until it wakes.

## Production notes

- Terminate HTTPS/WSS at a reverse proxy and set `SESSION_COOKIE_SECURE=true`.
- Replace development LiveKit keys and configure TURN/external IP for the
  deployment network.
- Use managed PostgreSQL/Redis backups and restricted service accounts.
- Run Flask and the agent as separate processes and monitor webhook failures,
  provider latency, room disconnects, and transcript-ingestion errors.
