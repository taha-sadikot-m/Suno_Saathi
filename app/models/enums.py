"""Domain enums persisted by SQLAlchemy."""

from enum import Enum


class ValueEnum(str, Enum):
    def __str__(self) -> str:
        return self.value


class HearingStatus(ValueEnum):
    HEARING = "hearing"
    HARD_OF_HEARING = "hard_of_hearing"
    DEAF = "deaf"


class SpeakingAbility(ValueEnum):
    CAN_SPEAK = "can_speak"
    CANNOT_SPEAK = "cannot_speak"


class PreferredLanguage(ValueEnum):
    ENGLISH = "en"
    HINDI = "hi"


class CaptionFontSize(ValueEnum):
    SMALL = "small"
    MEDIUM = "medium"
    LARGE = "large"
    EXTRA_LARGE = "extra_large"


class CaptionPosition(ValueEnum):
    TOP = "top"
    BOTTOM = "bottom"


class CallStatus(ValueEnum):
    WAITING = "waiting"
    ACTIVE = "active"
    ENDED = "ended"
    CANCELLED = "cancelled"


class TranscriptEntryType(ValueEnum):
    SPEECH = "speech"
    TYPED = "typed"


class EmailTokenPurpose(ValueEnum):
    VERIFY_EMAIL = "verify_email"
    RESET_PASSWORD = "reset_password"
