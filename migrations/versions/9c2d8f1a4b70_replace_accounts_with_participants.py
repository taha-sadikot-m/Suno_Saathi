"""replace accounts with call participants and add Gujarati

Revision ID: 9c2d8f1a4b70
Revises: 1b8c4e7a91d2
Create Date: 2026-09-21 05:20:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = "9c2d8f1a4b70"
down_revision = "1b8c4e7a91d2"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("transcript_entries", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_transcript_entries_transcript_id"))
        batch_op.drop_index(batch_op.f("ix_transcript_entries_speaker_id"))
        batch_op.drop_index(batch_op.f("ix_transcript_entries_sequence"))

    op.drop_table("transcript_entries")
    with op.batch_alter_table("transcripts", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_transcripts_call_id"))
    op.drop_table("transcripts")

    with op.batch_alter_table("email_tokens", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_email_tokens_user_id"))
        batch_op.drop_index(batch_op.f("ix_email_tokens_token_hash"))
        batch_op.drop_index(batch_op.f("ix_email_tokens_purpose"))
        batch_op.drop_index(batch_op.f("ix_email_tokens_created_at"))
    op.drop_table("email_tokens")

    with op.batch_alter_table("calls", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_calls_status"))
        batch_op.drop_index(batch_op.f("ix_calls_room_name"))
        batch_op.drop_index(batch_op.f("ix_calls_invite_slug"))
        batch_op.drop_index(batch_op.f("ix_calls_host_user_id"))
        batch_op.drop_index(batch_op.f("ix_calls_guest_user_id"))
    op.drop_table("calls")

    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_users_email"))
    op.drop_table("users")

    op.create_table(
        "calls",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("room_name", sa.String(length=180), nullable=False),
        sa.Column("invite_slug", sa.String(length=64), nullable=False),
        sa.Column("invite_token_hash", sa.String(length=64), nullable=False),
        sa.Column("invite_expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("host_participant_id", sa.Uuid(), nullable=True),
        sa.Column("guest_participant_id", sa.Uuid(), nullable=True),
        sa.Column(
            "status",
            sa.Enum(
                "WAITING", "ACTIVE", "ENDED", "CANCELLED",
                name="callstatus",
                native_enum=False,
            ),
            nullable=False,
        ),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("duration_seconds", sa.Integer(), nullable=True),
        sa.Column("finalized_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "guest_participant_id IS NULL OR guest_participant_id <> host_participant_id",
            name="ck_calls_distinct_participants",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("invite_token_hash"),
    )
    with op.batch_alter_table("calls", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_calls_guest_participant_id"), ["guest_participant_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_calls_host_participant_id"), ["host_participant_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_calls_invite_slug"), ["invite_slug"], unique=True)
        batch_op.create_index(batch_op.f("ix_calls_room_name"), ["room_name"], unique=True)
        batch_op.create_index(batch_op.f("ix_calls_status"), ["status"], unique=False)

    op.create_table(
        "call_participants",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("call_id", sa.Uuid(), nullable=False),
        sa.Column(
            "role",
            sa.Enum("HOST", "GUEST", name="participantrole", native_enum=False),
            nullable=False,
        ),
        sa.Column("display_name", sa.String(length=120), nullable=False),
        sa.Column(
            "hearing_status",
            sa.Enum(
                "HEARING", "HARD_OF_HEARING", "DEAF",
                name="hearingstatus",
                native_enum=False,
            ),
            nullable=False,
        ),
        sa.Column(
            "speaking_ability",
            sa.Enum("CAN_SPEAK", "CANNOT_SPEAK", name="speakingability", native_enum=False),
            nullable=False,
        ),
        sa.Column(
            "preferred_language",
            sa.Enum(
                "ENGLISH", "HINDI", "GUJARATI",
                name="preferredlanguage",
                native_enum=False,
            ),
            nullable=False,
        ),
        sa.Column(
            "caption_font_size",
            sa.Enum(
                "SMALL", "MEDIUM", "LARGE", "EXTRA_LARGE",
                name="captionfontsize",
                native_enum=False,
            ),
            nullable=False,
        ),
        sa.Column(
            "caption_position",
            sa.Enum("TOP", "BOTTOM", name="captionposition", native_enum=False),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["call_id"], ["calls.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("call_id", "role", name="uq_call_participants_role"),
    )
    with op.batch_alter_table("call_participants", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_call_participants_call_id"), ["call_id"], unique=False)

    with op.batch_alter_table("calls", schema=None) as batch_op:
        batch_op.create_foreign_key(
            "fk_calls_host_participant",
            "call_participants",
            ["host_participant_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.create_foreign_key(
            "fk_calls_guest_participant",
            "call_participants",
            ["guest_participant_id"],
            ["id"],
            ondelete="SET NULL",
        )

    op.create_table(
        "transcripts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("call_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finalized_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["call_id"], ["calls.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("transcripts", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_transcripts_call_id"), ["call_id"], unique=True)

    op.create_table(
        "transcript_entries",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("transcript_id", sa.Uuid(), nullable=False),
        sa.Column("provider_event_id", sa.String(length=180), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("speaker_id", sa.Uuid(), nullable=False),
        sa.Column("speaker_name", sa.String(length=120), nullable=False),
        sa.Column(
            "entry_type",
            sa.Enum("SPEECH", "TYPED", name="transcriptentrytype", native_enum=False),
            nullable=False,
        ),
        sa.Column("original_text", sa.Text(), nullable=False),
        sa.Column(
            "original_language",
            sa.Enum(
                "ENGLISH", "HINDI", "GUJARATI",
                name="preferredlanguage",
                native_enum=False,
            ),
            nullable=False,
        ),
        sa.Column("translated_text", sa.Text(), nullable=True),
        sa.Column(
            "translated_language",
            sa.Enum(
                "ENGLISH", "HINDI", "GUJARATI",
                name="preferredlanguage",
                native_enum=False,
            ),
            nullable=True,
        ),
        sa.Column("is_final", sa.Boolean(), nullable=False),
        sa.Column("stt_latency_ms", sa.Float(), nullable=True),
        sa.Column("translation_latency_ms", sa.Float(), nullable=True),
        sa.Column("tts_latency_ms", sa.Float(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["speaker_id"], ["call_participants.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["transcript_id"], ["transcripts.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("transcript_id", "provider_event_id", name="uq_transcript_provider_event"),
    )
    with op.batch_alter_table("transcript_entries", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_transcript_entries_sequence"), ["sequence"], unique=False)
        batch_op.create_index(batch_op.f("ix_transcript_entries_speaker_id"), ["speaker_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_transcript_entries_transcript_id"), ["transcript_id"], unique=False)


def downgrade():
    raise RuntimeError("This migration drops account tables and cannot be reversed safely.")
