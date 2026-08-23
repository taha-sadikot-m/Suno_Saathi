from flask_wtf import FlaskForm
from wtforms import PasswordField, RadioField, SubmitField
from wtforms.validators import EqualTo, Length, Optional

from app.models.enums import (
    CaptionFontSize,
    CaptionPosition,
    HearingStatus,
    PreferredLanguage,
    SpeakingAbility,
)


class ProfileForm(FlaskForm):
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
        choices=[(item.value, item.value) for item in PreferredLanguage],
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
    current_password = PasswordField("Current password", validators=[Optional()])
    new_password = PasswordField(
        "New password", validators=[Optional(), Length(min=8, max=128)]
    )
    confirm_password = PasswordField(
        "Confirm new password",
        validators=[
            Optional(),
            EqualTo("new_password", message="Passwords must match."),
        ],
    )
    submit = SubmitField("Save changes")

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
        if self.new_password.data and not self.current_password.data:
            self.current_password.errors = list(self.current_password.errors) + [
                "Enter your current password to choose a new one."
            ]
            valid = False
        return valid


class OnboardingForm(ProfileForm):
    submit = SubmitField("Complete profile")
