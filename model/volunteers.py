from datetime import datetime, timezone

from sqlalchemy.exc import SQLAlchemyError

from __init__ import db


class VolunteerApplication(db.Model):
    __tablename__ = "volunteer_applications"

    name = db.Column(db.String(255), nullable=False)
    email = db.Column(db.String(320), primary_key=True, nullable=False)
    role_interest = db.Column(db.String(100), nullable=False)
    message = db.Column(db.Text, nullable=True)
    submitted_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        primary_key=True,
        nullable=False,
    )
    status = db.Column(db.String(20), default="Pending", nullable=False)

    def create(self):
        try:
            db.session.add(self)
            db.session.commit()
            return self
        except SQLAlchemyError:
            db.session.rollback()
            raise

    def read(self):
        return {
            "name": self.name,
            "email": self.email,
            "role_interest": self.role_interest,
            "message": self.message,
            "submitted_at": self.submitted_at.replace(tzinfo=timezone.utc).isoformat(),
            "status": self.status,
        }


class VolunteerEventSignup(db.Model):
    __tablename__ = "volunteer_event_signups"
    __table_args__ = (
        db.UniqueConstraint("email", "event_id", name="uq_volunteer_event_signup"),
    )

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(255), nullable=False)
    email = db.Column(db.String(320), nullable=False, index=True)
    event_id = db.Column(db.String(180), nullable=False)
    event_title = db.Column(db.String(255), nullable=False)
    event_date = db.Column(db.Date, nullable=False, index=True)
    event_time = db.Column(db.String(5), nullable=False)
    event_end_time = db.Column(db.String(5), nullable=False)
    event_location = db.Column(db.String(255), nullable=True)
    message = db.Column(db.Text, nullable=True)
    submitted_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    def read(self):
        return {
            "id": self.id,
            "name": self.name,
            "email": self.email,
            "event_id": self.event_id,
            "event_title": self.event_title,
            "event_date": self.event_date.isoformat(),
            "event_time": self.event_time,
            "event_end_time": self.event_end_time,
            "event_location": self.event_location,
            "message": self.message,
            "submitted_at": self.submitted_at.replace(tzinfo=timezone.utc).isoformat(),
        }


def createVolunteerApplication(application):
    return application.create()


def getVolunteerApplications():
    return VolunteerApplication.query.order_by(
        VolunteerApplication.submitted_at.desc()
    ).all()


def createVolunteerEventSignups(signups):
    try:
        db.session.add_all(signups)
        db.session.commit()
        return signups
    except SQLAlchemyError:
        db.session.rollback()
        raise


def getVolunteerEventSignups():
    return VolunteerEventSignup.query.order_by(
        VolunteerEventSignup.event_date.asc(),
        VolunteerEventSignup.event_time.asc(),
        VolunteerEventSignup.name.asc(),
    ).all()
