from flask import Flask
from flask_cors import CORS
from flask_restful import Api
from flask_jwt_extended import JWTManager
from backend.utils.db import db
import os
from werkzeug.security import generate_password_hash

app = Flask(__name__)
cors_origins = [o.strip() for o in os.getenv('CORS_ORIGINS', 'http://localhost:5173').split(',') if o.strip()]
CORS(app, resources={r"/*": {"origins": cors_origins}}, supports_credentials=True)

app.config['JWT_SECRET_KEY'] = os.getenv('JWT_SECRET_KEY') or 'dev-only-insecure-key-set-JWT_SECRET_KEY'
app.config['JWT_TOKEN_LOCATION'] = ['headers']
app.config['JWT_HEADER_NAME'] = 'Authorization'
app.config['JWT_HEADER_TYPE'] = 'Bearer'
jwt = JWTManager(app)

# EVENT_DB_PATH lets tests use a throwaway database.
db_path = os.getenv('EVENT_DB_PATH') or os.path.join(os.path.dirname(__file__), 'data', 'event.db')
os.makedirs(os.path.dirname(db_path), exist_ok=True)
app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{db_path}'
db.init_app(app)

from backend.models.models import Users

with app.app_context():
    db.create_all()
    # create_all skips tables that already exist, so add indexes to older databases explicitly.
    for table in db.metadata.tables.values():
        for index in table.indexes:
            index.create(db.engine, checkfirst=True)
    if not Users.query.filter_by(role='organizer').first():
        adm = Users(
            full_name='ORGANIZER',
            email_id=os.getenv('SEED_ORGANIZER_EMAIL') or 'ORGANIZER@gmail.com',
            password=generate_password_hash(os.getenv('SEED_ORGANIZER_PASSWORD') or 'organizer'),
            phone='0000000000',
            role='organizer'
        )
        db.session.add(adm)
        db.session.commit()
        print("Organizer account created")

from backend.app.resources.auth import Register, Login
from backend.app.resources.health import Health
from backend.app.resources.event import AddEvent, EditEvent, DeleteEvent, ViewEvents
from backend.app.resources.booking import BookTicket, CancelBooking, ViewBookings
from backend.app.resources.summary import OrganizerSummary, UserSummary, CSVExport, CSVDownload

api = Api(app)

api.add_resource(Health, '/health')
api.add_resource(Register, '/register')
api.add_resource(Login, '/login')
# Route names (lot, reservation) are historical; the frontend depends on them.
api.add_resource(AddEvent, '/admin/add_lot')
api.add_resource(EditEvent, '/admin/edit_lot/<int:event_id>')
api.add_resource(DeleteEvent, '/admin/delete_lot/<int:event_id>')
api.add_resource(ViewEvents, '/admin/home')
api.add_resource(BookTicket, '/user/book/<int:lot_id>')  # lot_id is the event id
api.add_resource(CancelBooking, '/user/release/<int:reservation_id>')  # reservation_id is the booking id
api.add_resource(ViewBookings, '/user/home')
api.add_resource(OrganizerSummary, '/admin/summary')
api.add_resource(UserSummary, '/user/summary')
api.add_resource(CSVExport, '/user/export_csv')
api.add_resource(CSVDownload, '/user/export_csv/<string:file_name>')

if __name__ == '__main__':
    app.run(debug=True, port=5000)
