# Suno Saathi

Accessible 1:1 audio calls with live Hindi/English captions and typed-response
text-to-speech. Flask renders the product UI and owns authentication, calls,
and transcripts. LiveKit carries audio/data, and a Python agent runs Deepgram
STT plus Google translation and TTS.

## Services

- Flask, Flask-Login, SQLAlchemy, PostgreSQL
- Resend verification and password-reset email
- Self-hosted LiveKit 1.13.5 with Redis
- LiveKit Agents + Deepgram Nova-3
- Google Cloud Translation v3 and Text-to-Speech
- Tailwind/DaisyUI Jinja templates and `livekit-client`

Audio is never recorded. Only final speech/typed text, translations, speaker
identity, timestamps, and latency measurements are persisted.

## Environment

1. Copy `.env.example` to `.env`.
2. Generate independent random values for `SECRET_KEY` and
   `INTERNAL_AGENT_SECRET`.
3. Add a Resend API key and a sender on a verified domain.
4. Add Deepgram and Google Cloud credentials. Enable Cloud Translation and
   Text-to-Speech in the Google project.
5. Put the Google service-account JSON at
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

The suite covers auth/token lifecycle, onboarding/settings persistence, call
authorization and invite claiming, transcript privacy, idempotent agent
ingestion, and provider contracts.

## Real-service acceptance checklist

Use two verified accounts with different accessibility profiles:

1. Register account A and confirm that Resend delivers a working, single-use
   verification link. Repeat the resend cooldown and expired-link cases.
2. Request a password reset and confirm that its link expires after one hour
   and cannot be reused.
3. Complete both profiles; choose English/hearing for A and
   Hindi/deaf/cannot-speak for B.
4. Create a call as A, open the invite while logged in as B, and confirm a
   third account cannot claim or inspect it.
5. Confirm raw microphone audio in both directions and incremental Nova-3
   captions. B should receive Hindi captions when A speaks English.
6. Type a response as B. A should receive English TTS within two seconds;
   B should receive a visible “Message spoken” status.
7. Deny microphone access, interrupt the network, and reconnect. The UI must
   expose each state and keep End Call keyboard-accessible.
8. End from either account. Confirm duration and one idempotently finalized
   transcript containing final speech and typed entries.
9. Confirm each participant sees the transcript in their preferred language,
   can download it, and a third account receives HTTP 403.
10. Compare stored `stt_latency_ms`, `translation_latency_ms`, and
    `tts_latency_ms` with the MVP targets: 500 ms, 300 ms, and 2 seconds.

## Production notes

- Terminate HTTPS/WSS at a reverse proxy and set `SESSION_COOKIE_SECURE=true`.
- Replace development LiveKit keys and configure TURN/external IP for the
  deployment network.
- Use managed PostgreSQL/Redis backups and restricted service accounts.
- Run Flask and the agent as separate processes and monitor webhook failures,
  provider latency, room disconnects, and transcript-ingestion errors.
