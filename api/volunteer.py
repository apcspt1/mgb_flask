import re
from datetime import date, datetime, time
from zoneinfo import ZoneInfo

from flask import Blueprint, current_app, request
from flask_restful import Api, Resource
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from api.authorize import token_required
from model.volunteers import (
    VolunteerApplication,
    VolunteerEventSignup,
    createVolunteerApplication,
    createVolunteerEventSignups,
    getVolunteerApplications,
    getVolunteerEventSignups,
)


volunteer_api = Blueprint("volunteer_api", __name__, url_prefix="/api/volunteers")
api = Api(volunteer_api)

VOLUNTEER_ROLES = {
    "Research & Education",
    "Webmaster",
    "Tool Kit Assembly leader",
    "Community Outreach & Events",
    "Video Content Creator",
    "I'm open to any role",
}
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
EVENT_ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]*:(\d{4}-\d{2}-\d{2})$")
EVENT_TIME_PATTERN = re.compile(r"^(?:[01]\d|2[0-3]):[0-5]\d$")


class VolunteerAPI:
    class _Applications(Resource):
        def post(self):
            data = request.get_json(silent=True)
            if not isinstance(data, dict):
                return {"message": "A JSON object is required."}, 400

            name = data.get("name")
            email = data.get("email")
            role_interest = data.get("role")
            message = data.get("message", "")

            if not isinstance(name, str) or not 2 <= len(name.strip()) <= 255:
                return {"message": "Name must be between 2 and 255 characters."}, 400
            if (
                not isinstance(email, str)
                or len(email.strip()) > 320
                or not EMAIL_PATTERN.fullmatch(email.strip())
            ):
                return {"message": "A valid email address is required."}, 400
            if not isinstance(role_interest, str) or role_interest not in VOLUNTEER_ROLES:
                return {"message": "Choose a valid volunteer role."}, 400
            if not isinstance(message, str) or len(message) > 2000:
                return {"message": "Message must be 2000 characters or fewer."}, 400

            application = VolunteerApplication(
                name=name.strip(),
                email=email.strip(),
                role_interest=role_interest,
                message=message.strip() or None,
            )
            try:
                createVolunteerApplication(application)
            except SQLAlchemyError:
                current_app.logger.exception("Failed to save volunteer application")
                return {"message": "Unable to save the application right now."}, 500

            return application.read(), 201

        @token_required("Admin")
        def get(self):
            applications = getVolunteerApplications()
            return [application.read() for application in applications]

    class _EventSignups(Resource):
        def post(self):
            data = request.get_json(silent=True)
            if not isinstance(data, dict):
                return {"message": "A JSON object is required."}, 400

            name = data.get("name")
            email = data.get("email")
            message = data.get("message", "")
            events = data.get("events")

            if not isinstance(name, str) or not 2 <= len(name.strip()) <= 255:
                return {"message": "Name must be between 2 and 255 characters."}, 400
            if (
                not isinstance(email, str)
                or len(email.strip()) > 320
                or not EMAIL_PATTERN.fullmatch(email.strip())
            ):
                return {"message": "A valid email address is required."}, 400
            if not isinstance(message, str) or len(message) > 2000:
                return {"message": "Message must be 2000 characters or fewer."}, 400
            if not isinstance(events, list) or not 1 <= len(events) <= 50:
                return {"message": "Choose between 1 and 50 upcoming events."}, 400

            signup_time = datetime.now(ZoneInfo("America/Los_Angeles"))
            signups = []
            seen_event_ids = set()
            for event in events:
                if not isinstance(event, dict):
                    return {"message": "Each selected event must be an object."}, 400

                event_id = event.get("id")
                title = event.get("title")
                event_date_value = event.get("date")
                event_time = event.get("time")
                event_end_time = event.get("end_time")
                location = event.get("location", "")

                if (
                    not isinstance(event_id, str)
                    or len(event_id) > 180
                    or not EVENT_ID_PATTERN.fullmatch(event_id)
                ):
                    return {"message": "A selected event has an invalid ID."}, 400
                if event_id in seen_event_ids:
                    return {"message": "Each event can only be selected once."}, 400
                seen_event_ids.add(event_id)
                if (
                    not isinstance(event_date_value, str)
                    or not isinstance(title, str)
                    or not 1 <= len(title.strip()) <= 255
                    or not isinstance(event_time, str)
                    or not EVENT_TIME_PATTERN.fullmatch(event_time)
                    or not isinstance(event_end_time, str)
                    or not EVENT_TIME_PATTERN.fullmatch(event_end_time)
                    or not isinstance(location, str)
                    or len(location) > 255
                ):
                    return {"message": "A selected event contains invalid details."}, 400

                try:
                    event_date = date.fromisoformat(event_date_value)
                    event_start = time.fromisoformat(event_time)
                    event_end = time.fromisoformat(event_end_time)
                except ValueError:
                    return {"message": "A selected event contains an invalid date or time."}, 400

                if event_id.rsplit(":", 1)[1] != event_date.isoformat():
                    return {"message": "A selected event ID does not match its date."}, 400
                if event_end <= event_start:
                    return {"message": "A selected event has an invalid time range."}, 400
                if datetime.combine(event_date, event_end, signup_time.tzinfo) <= signup_time:
                    return {"message": "One or more selected events have already ended."}, 400

                signups.append(VolunteerEventSignup(
                    name=name.strip(),
                    email=email.strip().lower(),
                    event_id=event_id,
                    event_title=title.strip(),
                    event_date=event_date,
                    event_time=event_time,
                    event_end_time=event_end_time,
                    event_location=location.strip() or None,
                    message=message.strip() or None,
                ))

            email_key = email.strip().lower()
            existing = VolunteerEventSignup.query.filter(
                VolunteerEventSignup.email == email_key,
                VolunteerEventSignup.event_id.in_(seen_event_ids),
            ).first()
            if existing:
                return {
                    "message": "You are already signed up for one or more selected events."
                }, 409

            try:
                createVolunteerEventSignups(signups)
            except IntegrityError:
                current_app.logger.info("Duplicate volunteer event signup rejected")
                return {
                    "message": "You are already signed up for one or more selected events."
                }, 409
            except SQLAlchemyError:
                current_app.logger.exception("Failed to save volunteer event signups")
                return {"message": "Unable to save the event signup right now."}, 500

            return {"signups": [signup.read() for signup in signups]}, 201

        @token_required("Admin")
        def get(self):
            signups = getVolunteerEventSignups()
            return [signup.read() for signup in signups]

    api.add_resource(_Applications, "", "/")
    api.add_resource(_EventSignups, "/events", "/events/")
