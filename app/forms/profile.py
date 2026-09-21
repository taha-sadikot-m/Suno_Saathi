from flask_wtf import FlaskForm
from wtforms import RadioField, StringField, SubmitField
from wtforms.validators import DataRequired, Length

from app.models.enums import (
    CaptionFontSize,
    CaptionPosition,
    HearingStatus,
    LANGUAGE_LABELS,
    PreferredLanguage,
    SpeakingAbility,
)


class CallProfileForm(FlaskForm):
    display_name = StringField(
        "Your name", validators=[DataRequired(), Length(min=2, max=120)]
    )
    hearing_status = RadioField(
        "Hearing status",
        choices=[(item.value, item.value) for item in HearingStatus],
        validators=[],
    )
    speaking_ability = RadioField(
        "Speaking ability",
        choices=[(item.value, item.value) for item in SpeakingAbility],
        validators=[],
    )
    preferred_language = RadioField(
        "Preferred language",
        choices=[(item.value, LANGUAGE_LABELS[item]) for item in PreferredLanguage],
        validators=[],
    )
    caption_font_size = RadioField(
        "Caption font size",
        choices=[(item.value, item.value) for item in CaptionFontSize],
        validators=[],
    )
    caption_position = RadioField(
        "Caption position",
        choices=[(item.value, item.value) for item in CaptionPosition],
        validators=[],
    )
    submit = SubmitField("Continue")

    def validate(self, extra_validators=None):
        valid = super().validate(extra_validators)
        required = (
            "hearing_status",
            "speaking_ability",
            "preferred_language",
            "caption_font_size",
            "caption_position",
        )
        for field_name in required:
            field = getattr(self, field_name)
            if not field.data:
                field.errors = list(field.errors) + ["This choice is required."]
                valid = False
        return valid
