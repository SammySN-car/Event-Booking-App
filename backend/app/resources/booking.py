from flask_restful import Resource
from flask import request
from backend.utils.http import json_body
from flask_jwt_extended import jwt_required,get_jwt_identity
from backend.utils.db import db
from backend.models.models import Booking,Seat,Event,Users
from backend.utils.jwt_utils import user_required
from sqlalchemy import update
import datetime
import uuid


def _event_window(event):
    """(start, end) datetimes of the event, or (None, None) if its stored date/times do not parse."""
    try:
        start=datetime.datetime.strptime(f"{event.date} {event.start_time}","%Y-%m-%d %H:%M")
        end=datetime.datetime.strptime(f"{event.date} {event.end_time}","%Y-%m-%d %H:%M")
    except ValueError:
        return None,None
    return start,end

class BookTicket(Resource):
    @jwt_required()
    @user_required
    def post(self, lot_id):
        user_id=get_jwt_identity()
        data=json_body()
        event_id=data.get('event_id') or lot_id
        seat_id=data.get('seat_id')

        if not all([event_id,seat_id]):
            return {'message':'require all details'},400
        try:
            event_id,seat_id=int(event_id),int(seat_id)
        except (TypeError,ValueError):
            return {'message':'event_id and seat_id must be integers'},400

        event=db.session.get(Event,event_id)
        if not event:
            return {'message':'event not found'},404

        start,end=_event_window(event)
        now=datetime.datetime.now()
        if end and now>=end:
            return {'message': 'Event ended'}, 400
        if start and now>=start:
            return {'message': 'Event already started. Tickets cannot be booked.'}, 400

        seat=db.session.get(Seat,seat_id)
        if not seat or seat.event_id!=event.id:
            return {'message':'seat not found'},404
        # Claim the seat with a conditional update so two simultaneous requests cannot both book it.
        claimed=db.session.execute(update(Seat).where(Seat.id==seat.id,Seat.status=='A').values(status='B')).rowcount
        if not claimed:
            db.session.rollback()
            return {'message':'seat already booked'},409

        ticket_id='TKT-'+uuid.uuid4().hex[:8].upper()
        booking_timestamp=datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')

        booking=Booking(
            user_id=int(user_id),
            event_id=event_id,
            seat_id=seat_id,
            ticket_id=ticket_id,
            booking_timestamp=booking_timestamp
        )
        db.session.add(booking)
        db.session.commit()

        return {'message':'ticket booked successfully','ticket_id':ticket_id,'seat':f'{seat.row}{seat.number}'},201

class CancelBooking(Resource):
    @jwt_required()
    def put(self,reservation_id):
        booking=db.session.get(Booking,reservation_id)
        if not booking:
            return {'message':'booking not found'},404
        # Only the ticket holder or the event's organizer may cancel.
        event=booking.event
        caller=str(get_jwt_identity())
        if caller not in (str(booking.user_id),str(event.organizer_id) if event else None):
            return {'message':'booking not found'},404
        if booking.status=='cancelled':
            return {'message':'already cancelled'},409
        # Ticket holders cannot cancel once the event has started; the organizer still can.
        if event and caller!=str(event.organizer_id):
            start,_=_event_window(event)
            if start and datetime.datetime.now()>=start:
                return {'message':'Event already started. Tickets cannot be cancelled.'},409

        booking.status='cancelled'
        if booking.seat:
            booking.seat.status='A'
        db.session.commit()

        return {'message':'booking cancelled successfully'},200

class ViewBookings(Resource):
    """A user's own bookings, or every booking on an organizer's events.
    Optional query params: status=confirmed|cancelled, event_id."""

    @jwt_required()
    def get(self):
        user_id=int(get_jwt_identity())
        user=db.session.get(Users,user_id)
        if user is None:
            return {'message':'account not found, please log in again'},401

        if user.role=='organizer':
            query=Booking.query.join(Event).filter(Event.organizer_id==user_id)
        else:
            query=Booking.query.filter_by(user_id=user_id)

        status=request.args.get('status')
        if status:
            if status not in ('confirmed','cancelled'):
                return {'message':'status must be confirmed or cancelled'},400
            query=query.filter(Booking.status==status)
        event_filter=request.args.get('event_id')
        if event_filter:
            if not event_filter.isdigit():
                return {'message':'event_id must be an integer'},400
            query=query.filter(Booking.event_id==int(event_filter))
        bookings=query.order_by(Booking.id.desc()).all()

        all_bookings=[]
        for b in bookings:
            event,seat=b.event,b.seat
            all_bookings.append({
                'id':b.id,'ticket_id':b.ticket_id,'event_name':event.name if event else 'Unknown',
                'venue':event.venue if event else '','date':event.date if event else '',
                'seat':seat.row+str(seat.number) if seat else '','status':b.status,
                'booking_timestamp':b.booking_timestamp,'user_id':b.user_id,
                'start_time':event.start_time if event else '','end_time':event.end_time if event else '',
                'price':event.price if event else 0,'user_name':b.user.full_name if b.user else ''
            })

        return {'message':'here are the details','all_bookings':all_bookings},200
