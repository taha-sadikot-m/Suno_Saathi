# Suno Saathi — MVP Platform Capabilities Document

**Version:** 1.0  
**Date:** August 23, 2026  
**Status:** MVP Definition  

---

## 1. Vision & Purpose

Suno Saathi is a web-based accessible communication platform that enables natural, real-time conversation between people who would otherwise struggle to communicate — whether due to hearing loss, inability to speak, or a language barrier.

The platform's primary mission is to serve the accessibility community — deaf, hard-of-hearing, and non-speaking individuals — who are consistently overlooked by mainstream communication tools. At the same time, the architecture is designed so the same engine naturally supports cross-language communication, opening the door to a much larger market without building a separate product.

---

## 2. Target User Scenarios

### Scenario 1 — Accessibility (Primary Target)

This is the core problem Suno Saathi solves.

**Participants:**
- User A can hear and speak normally.
- User B is deaf, hard of hearing, or unable to speak.

**Experience during a call:**
- User A speaks normally.
- User B receives User A's speech as **live captions** in real time.
- If User B can speak, they reply by voice as usual.
- If User B cannot speak, they **type their response** during the call. The typed text is converted into **natural-sounding speech** and played to User A.

**Outcome:** A hearing person and a deaf, hard-of-hearing, or non-speaking person can have a fluid, natural conversation — no sign language interpreter needed, no awkward text-only chat.

### Scenario 2 — Language Barrier

The same communication engine supports users who speak different languages.

**Example:**
- User A speaks Hindi.
- User B speaks English.

**Experience during a call:**
- User A speaks in Hindi. User B hears a translated reply in English and sees English captions.
- User B speaks in English. User A hears a translated reply in Hindi and sees Hindi captions.

**Outcome:** Two people who share no common language can converse naturally, each hearing and reading in their own language.

---

## 3. MVP Scope & Constraints

The MVP is deliberately scoped to validate the core experience quickly:

| Dimension | MVP Scope |
|---|---|
| Call type | Audio only (no video) |
| Participants | 1:1 calls only |
| Languages | Hindi and English |
| Transcripts | Saved after each call |
| Authentication | Email and password |
| Platform | Web application (responsive) |
| Call initiation | Shareable link (no contact list) |

---

## 4. Platform Capabilities

### 4.1 User Registration & Accessibility Profile

**Registration:**
- Self-registration via email and password.
- Email verification to activate the account.

**Accessibility Profile Setup (during onboarding):**
Users configure their communication profile, which drives the entire in-call experience. The settings include:

- **Hearing status:** Hearing / Hard of hearing / Deaf
- **Speaking ability:** Can speak / Cannot speak
- **Preferred language:** Hindi / English
- **Caption preferences:** Font size (small, medium, large, extra-large), caption position on screen

These settings can be updated at any time from the user's profile/settings page.

### 4.2 Call Creation & Joining

- Any registered user can **create a call** from their dashboard.
- Creating a call generates a **unique shareable link**.
- The user shares this link with the other person (via any messaging app, email, etc.).
- The other person must be **registered and logged in** to join the call.
- When both participants join, the call begins and the system loads each participant's accessibility profile to configure the experience.

**Call states:** Waiting (host has joined, waiting for guest) → Active (both participants connected) → Ended (either participant hangs up or disconnects).

### 4.3 Real-Time Speech-to-Text (Live Captions)

- When a participant speaks, their speech is captured and transcribed in real time.
- The transcription is displayed as **live captions** on the other participant's screen.
- Captions appear in the **receiving user's preferred language** — if both users speak the same language, no translation is applied; if they speak different languages, the caption is translated before display.
- Caption display respects the user's configured font size and position preferences.
- Captions update incrementally (word-by-word or phrase-by-phrase) for a natural reading experience.

### 4.4 Text-to-Speech (Typed Response to Voice)

- Participants who **cannot speak** (as indicated in their accessibility profile) see a **text input area** prominently displayed in the call interface.
- They type their response and press Send (or hit Enter).
- The typed text is converted to **natural-sounding speech** and played to the other participant in real time.
- If the two participants speak different languages, the typed text is **translated** before being converted to speech, so the other participant hears it in their own language.
- The TTS voice matches the language of the recipient (Hindi voice for a Hindi-speaking recipient, English voice for an English-speaking recipient).

### 4.5 Real-Time Translation

- Translation is applied transparently whenever two participants have different preferred languages.
- It works in both directions:
  - **Speech → Captions:** Speech in Language A is transcribed, translated to Language B, and displayed as captions.
  - **Speech → Speech:** Speech in Language A is transcribed, translated, and synthesized as speech in Language B (for future enhancement beyond MVP — in MVP, translation is applied to captions and typed-response TTS).
  - **Typed text → Speech:** Typed text in Language A is translated to Language B and played as speech.
- For MVP, supported language pair: **Hindi ↔ English**.

### 4.6 Adaptive Call Interface

The call UI adapts automatically based on each participant's accessibility profile. No manual toggling is needed.

**For a hearing user:**
- Standard audio call interface.
- Hears the other person's voice (or TTS of their typed text).
- Captions are available but not prominent by default (can be toggled on).

**For a deaf or hard-of-hearing user:**
- **Large, prominent caption panel** takes center stage.
- Captions appear in real time with their configured font size.
- Audio is de-emphasized (volume controls available for HoH users who have some hearing).
- If the user can speak, they respond by voice. If not, the text input area is shown.

**For a non-speaking user:**
- **Text input area** is prominently displayed alongside the caption panel.
- Quick-send functionality (Enter to send, with a visual indicator that the message is being spoken).
- Captions show what the other person is saying.

### 4.7 Post-Call Transcripts

- When a call ends, a **full transcript** of the conversation is saved.
- The transcript includes:
  - All spoken words (from STT).
  - All typed messages (from the non-speaking user).
  - Timestamps for each message/segment.
  - Speaker identification (who said/typed what).
- Transcripts are stored in the **user's preferred language**.
- Users can **view and download** transcripts from their dashboard.

### 4.8 User Dashboard

- **Call history:** List of past calls with date, time, duration, and the other participant.
- **Transcript access:** View and download transcripts for any past call.
- **Create a call:** Button to generate a new call link.
- **Profile & settings:** Edit accessibility profile, language preference, caption display settings, and account details.

---

## 5. Tech Stack

### 5.1 Overview

| Layer | Technology | Role |
|---|---|---|
| Backend framework | **Python / Flask** | Full-stack web server — routes, templates, API, business logic |
| Real-time calling | **LiveKit** (self-hosted) | WebRTC-based audio streaming, room management, participant handling |
| Speech-to-Text | **Deepgram** (Nova-3) | Real-time transcription of speech to text (Hindi + English) |
| Text-to-Speech | **Google Cloud TTS** | Converting typed responses to natural-sounding speech (Hindi + English voices) |
| Translation | **Google Translate API** | Real-time Hindi ↔ English translation |
| Database | **PostgreSQL** | User accounts, profiles, call history, transcripts |
| Frontend | **HTML/CSS/JavaScript** (Jinja2 templates) | Server-rendered pages with JavaScript for real-time call UI |
| Authentication | **Flask-Login** + password hashing (bcrypt) | Session-based email/password authentication |

### 5.2 Why This Stack

**Flask (Python):** A single-server full-stack framework that lets us move fast. Python is also the native language for LiveKit's Agents framework, Deepgram's SDK, and Google Cloud client libraries — everything integrates naturally without language-switching.

**LiveKit (self-hosted):** Open-source WebRTC infrastructure. Self-hosting means zero calling costs during MVP. LiveKit's Python Agents framework is purpose-built for the STT → process → TTS pipeline Suno Saathi needs. When we're ready to scale, we can move to LiveKit Cloud without rewriting anything.

**Deepgram (Nova-3):** Provides $200 in free credits on signup, which translates to approximately 560 hours of real-time transcription — enough for extensive MVP testing. Nova-3 supports Hindi and has a native LiveKit plugin for seamless integration.

**Google Cloud TTS:** The most generous free tier among TTS providers — 4 million characters per month for standard voices, 1 million for neural/WaveNet voices. Supports natural Hindi and English voices.

**Google Translate API:** Best-in-class Hindi ↔ English translation accuracy. Free tier of 500,000 characters per month is sufficient for MVP testing volumes.

**PostgreSQL:** Robust, free, open-source relational database. Well-suited for structured data like user profiles, call records, and transcripts.

### 5.3 Free Tier Runway (MVP Testing Budget)

| Service | Free Tier | Estimated Capacity |
|---|---|---|
| LiveKit (self-hosted) | Unlimited | No per-minute costs |
| Deepgram STT | $200 one-time credit | ~560 hours of real-time calls |
| Google Cloud TTS | 4M chars/month (standard) | ~thousands of typed messages/month |
| Google Translate | 500K chars/month | ~thousands of translated messages/month |
| PostgreSQL | Self-hosted / free | No cost |

This stack provides months of real-world MVP testing with hundreds of users before any paid tier is needed.

---

## 6. High-Level Architecture

### 6.1 System Components

```
┌─────────────────────────────────────────────────────────┐
│                    User's Browser                        │
│  ┌─────────────┐  ┌──────────────┐  ┌───────────────┐  │
│  │  Audio I/O   │  │ Caption Panel │  │  Text Input   │  │
│  │ (Microphone  │  │ (Live STT    │  │  (Type-to-    │  │
│  │  & Speaker)  │  │  Display)    │  │   Speak)      │  │
│  └──────┬───────┘  └──────▲───────┘  └──────┬────────┘  │
│         │                 │                  │           │
│         └────────┬────────┴──────────────────┘           │
│                  │  LiveKit Client SDK (JS)              │
└──────────────────┼───────────────────────────────────────┘
                   │ WebRTC
                   ▼
┌──────────────────────────────────────────────────────────┐
│                 LiveKit Server (Self-Hosted)              │
│         Room management, audio track routing             │
└──────────────────┬───────────────────────────────────────┘
                   │
                   ▼
┌──────────────────────────────────────────────────────────┐
│              LiveKit Agents (Python)                      │
│  ┌────────────┐  ┌──────────────┐  ┌─────────────────┐  │
│  │  Deepgram   │  │   Google     │  │  Google Cloud   │  │
│  │  STT Plugin │──▶  Translate   │──▶  TTS            │  │
│  │  (Nova-3)   │  │   API        │  │                 │  │
│  └─────────────┘  └──────────────┘  └─────────────────┘  │
│                                                          │
│  Pipeline: Audio → Transcribe → Translate → TTS/Caption  │
└──────────────────────────────────────────────────────────┘
                   │
                   ▼
┌──────────────────────────────────────────────────────────┐
│                 Flask Application Server                  │
│  ┌─────────────┐  ┌──────────────┐  ┌─────────────────┐ │
│  │  Auth &      │  │  Call Mgmt   │  │  Transcript     │ │
│  │  User Mgmt   │  │  & Room API  │  │  Storage        │ │
│  └─────────────┘  └──────────────┘  └─────────────────┘ │
│  ┌─────────────┐  ┌──────────────┐                      │
│  │  Dashboard   │  │  Settings    │                      │
│  │  (Jinja2)    │  │  Pages       │                      │
│  └─────────────┘  └──────────────┘                      │
└──────────────────┬───────────────────────────────────────┘
                   │
                   ▼
┌──────────────────────────────────────────────────────────┐
│                    PostgreSQL                             │
│  Users │ Profiles │ Calls │ Transcripts                  │
└──────────────────────────────────────────────────────────┘
```

### 6.2 Call Flow — Step by Step

**Setup:**
1. User A logs in, clicks "Create Call," receives a shareable link.
2. User A shares the link with User B.
3. User B logs in and opens the link.
4. Flask validates both users, fetches their accessibility profiles, and creates a LiveKit room.
5. Both browsers connect to the LiveKit room via the LiveKit JS SDK.
6. A LiveKit Agent (Python) joins the room to handle the STT/translation/TTS pipeline.

**During the call (Accessibility Scenario — User A speaks, User B is deaf and cannot speak):**

1. **User A speaks** → microphone captures audio → sent to LiveKit server via WebRTC.
2. **LiveKit Agent** receives User A's audio track → sends to **Deepgram STT** → receives real-time transcript.
3. If User B's language differs from User A's, the transcript is sent to **Google Translate** → translated text returned.
4. Translated (or original) transcript is sent to **User B's browser** as **live captions**.
5. **User B types a response** → text is sent to the LiveKit Agent via a data channel.
6. If translation is needed, the typed text is sent to **Google Translate** first.
7. The (translated) text is sent to **Google Cloud TTS** → audio is generated.
8. The TTS audio is played to **User A** through the LiveKit audio track.
9. The typed text is also added to User B's caption panel so both sides see the full conversation.

**End of call:**
10. Either participant clicks "End Call."
11. The complete transcript (all STT results + typed messages, with timestamps and speaker labels) is saved to PostgreSQL.
12. Both users can access the transcript from their dashboard.

---

## 7. Data Model (Core Entities)

### Users
| Field | Type | Description |
|---|---|---|
| id | UUID | Primary key |
| email | String | Unique, used for login |
| password_hash | String | Bcrypt-hashed password |
| name | String | Display name |
| hearing_status | Enum | hearing / hard_of_hearing / deaf |
| speaking_ability | Enum | can_speak / cannot_speak |
| preferred_language | Enum | hi (Hindi) / en (English) |
| caption_font_size | Enum | small / medium / large / extra_large |
| created_at | Timestamp | Account creation date |
| updated_at | Timestamp | Last profile update |

### Calls
| Field | Type | Description |
|---|---|---|
| id | UUID | Primary key |
| room_id | String | LiveKit room identifier |
| host_user_id | UUID | FK to Users — who created the call |
| guest_user_id | UUID | FK to Users — who joined via link |
| invite_link | String | Unique shareable link |
| status | Enum | waiting / active / ended |
| started_at | Timestamp | When both participants connected |
| ended_at | Timestamp | When the call ended |
| duration_seconds | Integer | Calculated call duration |

### Transcripts
| Field | Type | Description |
|---|---|---|
| id | UUID | Primary key |
| call_id | UUID | FK to Calls |
| entries | JSONB | Array of transcript entries (see below) |
| created_at | Timestamp | When the transcript was saved |

**Transcript entry structure:**
```json
{
  "timestamp": "2026-08-23T14:30:05Z",
  "speaker_id": "user-uuid",
  "speaker_name": "Taha",
  "type": "speech | typed",
  "original_text": "Namaste, kaise ho?",
  "original_language": "hi",
  "translated_text": "Hello, how are you?",
  "translated_language": "en"
}
```

---

## 8. Page & Screen Inventory

| Page | Purpose | Key Elements |
|---|---|---|
| **Landing / Home** | Explain the product, prompt sign-up | Value proposition, sign-up CTA, login link |
| **Register** | Account creation | Email, password, name fields |
| **Onboarding** | Accessibility profile setup | Hearing status, speaking ability, language, caption preferences — step-by-step wizard |
| **Login** | Authentication | Email, password fields |
| **Dashboard** | Home for logged-in users | Create call button, call history list, quick access to transcripts |
| **Call (Waiting)** | Host waiting for guest | Shareable link with copy button, waiting indicator |
| **Call (Active)** | The live call experience | Adaptive UI based on profiles — caption panel, text input, audio controls, end call button |
| **Call (Ended)** | Post-call summary | Call duration, link to transcript |
| **Transcript View** | Read a past transcript | Full conversation with timestamps, speaker labels, download option |
| **Settings / Profile** | Edit preferences | Hearing status, speaking ability, language, caption font size, password change |

---

## 9. Non-Functional Requirements

### Performance
- Speech-to-text latency: under 500ms for captions to feel "live."
- TTS playback: typed message should be spoken within 1–2 seconds of sending.
- Translation: under 300ms per phrase to avoid noticeable delay in caption delivery.

### Accessibility (the product itself must be accessible)
- WCAG 2.1 AA compliance across all pages.
- Keyboard-navigable call interface (critical for non-speaking users who rely on typing).
- High-contrast caption display with configurable font sizes.
- Screen-reader-friendly dashboard and settings pages.
- Clear visual indicators for call state (connected, muted, speaking, message sent).

### Security & Privacy
- Passwords hashed with bcrypt.
- HTTPS everywhere.
- LiveKit room tokens are short-lived and scoped per user per call.
- Transcripts are private to the two participants of a call.
- User data stored in compliance with standard privacy practices.

### Browser Support
- Chrome (primary — best WebRTC support).
- Firefox, Edge (secondary).
- Safari (best-effort — WebRTC support varies).
- Mobile browsers (responsive layout, but not a native app).

---

## 10. What Is Explicitly Out of MVP Scope

These are features that may come later but are **not** part of the initial build:

- Video calls (audio only for MVP).
- Group calls (1:1 only for MVP).
- Languages beyond Hindi and English.
- Real-time speech-to-speech translation (speech → translated speech played directly; MVP translates speech to captions and typed text to speech).
- Contact list, friend system, or in-app messaging.
- Mobile native apps (iOS / Android).
- Guest access without registration.
- Custom TTS voice selection per user.
- Call recording (audio).
- Payment or subscription system.
- Admin panel or moderation tools.

---

## 11. Success Metrics for MVP

| Metric | Target | How Measured |
|---|---|---|
| Call completion rate | > 80% of calls reach "active" and end normally | Call status tracking in DB |
| Caption latency | < 500ms perceived delay | Manual testing + timestamps |
| TTS delivery time | < 2 seconds from send to playback | Manual testing + timestamps |
| User onboarding completion | > 90% of registrations complete the profile setup | Funnel tracking |
| Transcript accuracy | > 90% word accuracy (English), > 85% (Hindi) | Sample review against recordings |
| User satisfaction | Positive qualitative feedback from accessibility users | User interviews / feedback form |

---

*This document defines the MVP scope for Suno Saathi. All capabilities described above are confirmed for the initial build. Features listed in Section 10 are acknowledged as valuable but deferred to post-MVP iterations.*
