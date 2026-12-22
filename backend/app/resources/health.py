from flask_restful import Resource
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from backend.utils.db import db


class Health(Resource):
    """Unauthenticated liveness check that also confirms the database answers."""

    def get(self):
        try:
            db.session.execute(text('SELECT 1'))
        except SQLAlchemyError:
            return {'status':'error','database':'unreachable'},503
        return {'status':'ok','database':'ok'},200
