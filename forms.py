"""Validated forms (continued from Laboratory Activity 10)."""
from flask_wtf import FlaskForm
from wtforms import BooleanField, PasswordField, StringField, SubmitField
from wtforms.validators import DataRequired, Email, EqualTo, Length, Regexp, ValidationError

from models import User


class RegisterForm(FlaskForm):
    username = StringField("Username", validators=[
        DataRequired(), Length(3, 30, message="Use 3 to 30 characters."),
        Regexp(r"^[A-Za-z0-9_.]+$", message="Use letters, numbers, underscores or dots only.")])
    email = StringField("Email", validators=[DataRequired(), Email(message="Enter a valid email address."),
                                             Length(max=120)])
    password = PasswordField("Password", validators=[
        DataRequired(), Length(min=8, message="Use at least 8 characters.")])
    confirm = PasswordField("Confirm password", validators=[
        DataRequired(), EqualTo("password", message="The two passwords do not match.")])
    submit = SubmitField("Create account")

    def validate_username(self, field):
        if User.query.filter(User.username.ilike(field.data.strip())).first():
            raise ValidationError("That username is taken. Try another one.")

    def validate_email(self, field):
        if User.query.filter(User.email.ilike(field.data.strip())).first():
            raise ValidationError("An account with this email already exists. Sign in instead.")


class LoginForm(FlaskForm):
    username = StringField("Username", validators=[DataRequired(message="Enter your username.")])
    password = PasswordField("Password", validators=[DataRequired(message="Enter your password.")])
    remember = BooleanField("Keep me signed in")
    submit = SubmitField("Sign in")