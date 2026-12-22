from flask import send_file
from flask_restful import Resource
from flask_jwt_extended import jwt_required,get_jwt_identity
from backend.utils.db import db
from backend.models.models import Booking
from backend.utils.jwt_utils import organizer_required
from sqlalchemy import text
import csv
import os

class OrganizerSummary(Resource):
    @jwt_required()
    @organizer_required
    def get(self):
        organizer_id=get_jwt_identity()

        revenue_sql=text("""
            SELECT e.name,e.price,
                (SELECT COUNT(*) FROM BOOKING b WHERE b.event_id=e.id AND b.status='confirmed') as confirmed_bookings,
                e.price*(SELECT COUNT(*) FROM BOOKING b WHERE b.event_id=e.id AND b.status='confirmed') as revenue
            FROM EVENT e WHERE e.organizer_id=:oid
        """)
        revenue_result=db.session.execute(revenue_sql,{'oid':int(organizer_id)})
        revenue_data=[dict(row._mapping) for row in revenue_result]

        occupancy_sql=text("""
            SELECT e.name,e.total_seats,
                (SELECT COUNT(*) FROM SEAT s WHERE s.event_id=e.id AND s.status='B') as booked
            FROM EVENT e WHERE e.organizer_id=:oid
        """)
        occupancy_result=db.session.execute(occupancy_sql,{'oid':int(organizer_id)})
        occupancy_data=[dict(row._mapping) for row in occupancy_result]

        return {'message':'here are the reports','revenue_data':revenue_data,'occupancy_data':occupancy_data},200

class UserSummary(Resource):
    @jwt_required()
    def get(self):
        user_id=get_jwt_identity()
        bookings=Booking.query.filter_by(user_id=int(user_id)).all()
        total_bookings=len(bookings)
        confirmed=sum(b.status=='confirmed' for b in bookings)
        cancelled=sum(b.status=='cancelled' for b in bookings)

        return {'message':'here are the reports','total_bookings':total_bookings,
                'confirmed':confirmed,'cancelled':cancelled},200

EXPORTS_DIR=os.path.abspath(os.path.join(os.path.dirname(__file__),'..','..','exports'))


def _cell(value):
    """Neutralise text a spreadsheet would run as a formula (event names and venues are organizer input)."""
    if isinstance(value,str) and value.startswith(('=','+','-','@','\t','\r')):
        return "'"+value
    return value


def write_export(user_id):
    """Write the caller's booking history to exports/user_<id>_export.csv."""
    os.makedirs(EXPORTS_DIR,exist_ok=True)
    path=os.path.join(EXPORTS_DIR,f"user_{user_id}_export.csv")
    rows=Booking.query.filter_by(user_id=int(user_id)).order_by(Booking.id).all()
    with open(path,'w',newline='',encoding='utf-8') as fh:
        out=csv.writer(fh)
        out.writerow(['ticket_id','event','venue','date','start_time','seat','price','status','booked_at'])
        for b in rows:
            e=b.event
            seat=f"{b.seat.row}{b.seat.number}" if b.seat else ''
            event_cols=[e.name,e.venue,e.date,e.start_time] if e else ['','','','']
            row=[b.ticket_id,*event_cols,seat,e.price if e else '']
            out.writerow([_cell(v) for v in row+[b.status,b.booking_timestamp]])
    return path


class CSVExport(Resource):
    @jwt_required()
    def get(self):
        user_id = get_jwt_identity()
        # Exports are small, so they are written inline rather than queued.
        write_export(user_id)
        return {'message': 'CSV export ready', 'file_name': f"user_{user_id}_export.csv"}, 202

class CSVDownload(Resource):
    @jwt_required()
    def get(self, file_name):
        user_id = get_jwt_identity()
        expected_file = f"user_{user_id}_export.csv"

        if file_name != expected_file:
            return {"message": "You are not authenticated for this file"}, 403

        file_path = os.path.join(EXPORTS_DIR, expected_file)

        if os.path.exists(file_path):
            return send_file(file_path, as_attachment=True)
        return {"message": "Either file has not been completed yet or you have not exported the file"}, 404

