from flask_wtf import FlaskForm
from wtforms import SubmitField


class ActionForm(FlaskForm):
    submit = SubmitField("Continue")


class JoinCallForm(FlaskForm):
    submit = SubmitField("Join call")
