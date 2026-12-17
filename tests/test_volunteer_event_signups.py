import unittest
from datetime import date, timedelta

from flask import Flask
from flask_login import LoginManager

from __init__ import db
from model.persona import Persona, UserPersona
from api.volunteer import volunteer_api
from model.volunteers import VolunteerApplication, VolunteerEventSignup


class VolunteerEventSignupAPITests(unittest.TestCase):
    def setUp(self):
        self.app = Flask(__name__)
        self.app.config.update(
            SECRET_KEY="test-secret",
            JWT_TOKEN_NAME="test-token",
            SQLALCHEMY_DATABASE_URI="sqlite://",
            SQLALCHEMY_TRACK_MODIFICATIONS=False,
        )
        db.init_app(self.app)
        login_manager = LoginManager()
        login_manager.user_loader(lambda user_id: None)
        login_manager.init_app(self.app)
        self.app.register_blueprint(volunteer_api)
        self.client = self.app.test_client()
        self.assertIn(Persona.__tablename__, db.metadata.tables)
        self.assertIn(UserPersona.__tablename__, db.metadata.tables)

        with self.app.app_context():
            db.metadata.create_all(bind=db.engine, tables=[
                VolunteerApplication.__table__,
                VolunteerEventSignup.__table__,
            ])

    def tearDown(self):
        with self.app.app_context():
            db.metadata.drop_all(bind=db.engine, tables=[
                VolunteerApplication.__table__,
                VolunteerEventSignup.__table__,
            ])

    def event(self, days_ahead, slug):
        event_date = date.today() + timedelta(days=days_ahead)
        return {
            "id": f"{slug}:{event_date.isoformat()}",
            "title": "Community craft event",
            "date": event_date.isoformat(),
            "time": "10:00",
            "end_time": "12:00",
            "location": "San Diego",
        }

    def signup(self, events):
        return self.client.post(
            "/api/volunteers/events",
            json={
                "name": "Alex Rivera",
                "email": "alex@example.com",
                "events": events,
                "message": "",
            },
        )

    def test_saves_multiple_event_signups(self):
        response = self.signup([
            self.event(30, "craft-night"),
            self.event(31, "art-workshop"),
        ])

        self.assertEqual(response.status_code, 201)
        self.assertEqual(len(response.json["signups"]), 2)
        with self.app.app_context():
            self.assertEqual(VolunteerEventSignup.query.count(), 2)

    def test_rejects_an_event_that_has_ended(self):
        response = self.signup([self.event(-1, "past-workshop")])

        self.assertEqual(response.status_code, 400)
        self.assertIn("already ended", response.json["message"])
        with self.app.app_context():
            self.assertEqual(VolunteerEventSignup.query.count(), 0)

    def test_rejects_more_than_50_events(self):
        response = self.signup([
            self.event(30, f"workshop-{index}")
            for index in range(51)
        ])

        self.assertEqual(response.status_code, 400)
        self.assertIn("1 and 50", response.json["message"])

    def test_rejects_duplicate_signup_for_same_event(self):
        selected_event = self.event(30, "craft-night")

        self.assertEqual(self.signup([selected_event]).status_code, 201)
        response = self.signup([selected_event])

        self.assertEqual(response.status_code, 409)

    def test_preserves_general_volunteer_application_endpoint(self):
        response = self.client.post(
            "/api/volunteers",
            json={
                "name": "Alex Rivera",
                "email": "alex@example.com",
                "role": "Webmaster",
                "message": "",
            },
        )

        self.assertEqual(response.status_code, 201)
        with self.app.app_context():
            self.assertEqual(VolunteerApplication.query.count(), 1)

    def test_event_signup_list_requires_admin_authentication(self):
        response = self.client.get("/api/volunteers/events")

        self.assertEqual(response.status_code, 401)


if __name__ == "__main__":
    unittest.main()
