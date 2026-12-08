from flask_restful import Resource
from flask import request
from flask_jwt_extended import jwt_required,get_jwt_identity
from backend.utils.db import db
from backend.models.models import Event,Seat,Booking
from backend.utils.jwt_utils import organizer_required
from sqlalchemy import text
from datetime import datetime

ROWS='ABCDEFGHIJKLMNOPQRSTUVWXYZ'
SEATS_PER_ROW=10
MAX_SEATS=len(ROWS)*SEATS_PER_ROW


def _validate(data):
    """Clean event fields, or (None, error response)."""
    fields={k:data.get(k) for k in ('name','venue','date','start_time','end_time','price','total_seats')}
    if not all([fields['name'],fields['venue'],fields['date'],fields['start_time'],fields['end_time'],fields['total_seats']]):
        return None,({'message':'require all details'},400)
    try:
        datetime.strptime(f"{fields['date']} {fields['start_time']}","%Y-%m-%d %H:%M")
        datetime.strptime(fields['end_time'],"%H:%M")
        fields['total_seats']=int(fields['total_seats'])
        fields['price']=int(fields['price'] or 0)
    except (TypeError,ValueError):
        return None,({'message':'Check the date, times, price and seat count'},400)
    if fields['start_time']>=fields['end_time']:
        return None,({'message':'Start time must be before end time'},400)
    # Seats are laid out as rows A-Z of ten; more than that used to be dropped silently.
    if not 1<=fields['total_seats']<=MAX_SEATS:
        return None,({'message':f'Seats must be between 1 and {MAX_SEATS}'},400)
    if fields['price']<0:
        return None,({'message':'Price cannot be negative'},400)
    return fields,None


def _own_event(event_id):
    """The caller's event, or (None, error response). Organizers only manage their own events."""
    event=Event.query.get(event_id)
    if not event or str(event.organizer_id)!=str(get_jwt_identity()):
        return None,({'message':'event not found'},404)
    return event,None

class AddEvent(Resource):
    @jwt_required()
    @organizer_required
    def post(self):
        fields,error=_validate(request.get_json() or {})
        if error:
            return error
        name,venue,date,start_time,end_time,price,total_seats=(fields[k] for k in ('name','venue','date','start_time','end_time','price','total_seats'))

        organizer_id=get_jwt_identity()
        event=Event(
            organizer_id=int(organizer_id),
            name=name,
            venue=venue,
            date=date,
            start_time=start_time,
            end_time=end_time,
            price=price or 0,
            total_seats=total_seats
        )
        db.session.add(event)
        db.session.flush()

        count=0
        for r in ROWS:
            for n in range(1,SEATS_PER_ROW+1):
                if count>=total_seats:
                    break
                seat=Seat(event_id=event.id,row=r,number=n)
                db.session.add(seat)
                count+=1
            if count>=total_seats:
                break

        db.session.commit()
        return {'message':'event added successfully'},201

class EditEvent(Resource):
    @jwt_required()
    @organizer_required
    def put(self,event_id):
        fields,error=_validate(request.get_json() or {})
        if error:
            return error
        event,error=_own_event(event_id)
        if error:
            return error
        name,venue,date,start_time,end_time,price,total_seats=(fields[k] for k in ('name','venue','date','start_time','end_time','price','total_seats'))

        old_total=event.total_seats
        event.name=name
        event.venue=venue
        event.date=date
        event.start_time=start_time
        event.end_time=end_time
        event.price=price or 0
        event.total_seats=total_seats

        if total_seats>old_total:
            existing=Seat.query.filter_by(event_id=event_id).count()
            count=existing
            for r in ROWS:
                for n in range(1,SEATS_PER_ROW+1):
                    if count>=total_seats:
                        break
                    exists=Seat.query.filter_by(event_id=event_id,row=r,number=n).first()
                    if not exists:
                        seat=Seat(event_id=event_id,row=r,number=n)
                        db.session.add(seat)
                        count+=1
                if count>=total_seats:
                    break
        elif total_seats<old_total:
            available=Seat.query.filter_by(event_id=event_id,status='A').count()
            to_remove=old_total-total_seats
            if to_remove<=available:
                # Remove from the back of the hall so the remaining seats stay in contiguous rows.
                seats_to_del=Seat.query.filter_by(event_id=event_id,status='A').order_by(Seat.row.desc(),Seat.number.desc()).limit(to_remove).all()
                for s in seats_to_del:
                    db.session.delete(s)
            else:
                return {'message':'Free up seats first to reduce'},409

        db.session.commit()
        return {'message':'event updated successfully'},200

    @jwt_required()
    @organizer_required
    def get(self,event_id):
        event,error=_own_event(event_id)
        if error:
            return error
        event_details={'id':event.id,'name':event.name,'venue':event.venue,'date':event.date,'start_time':event.start_time,'end_time':event.end_time,'price':event.price,'total_seats':event.total_seats}
        return {'message':'here are the details','event_details':event_details},200

class DeleteEvent(Resource):
    @jwt_required()
    @organizer_required
    def delete(self,event_id):
        _,error=_own_event(event_id)
        if error:
            return error
        count=Booking.query.filter_by(event_id=event_id,status='confirmed').count()
        if count>0:
            return {'message':'Cannot delete because event has confirmed bookings'},409
        obj=Event.query.get(event_id)
        db.session.delete(obj)
        db.session.commit()
        return {'message':'event deleted successfully'},200

class ViewEvents(Resource):
    @jwt_required()
    def get(self):
        from backend.models.models import Users
        me=Users.query.get(int(get_jwt_identity()))
        only_mine=me is not None and me.role=='organizer'
        sql=text("""
            SELECT e.*,
                (SELECT COUNT(*) FROM SEAT s WHERE s.event_id=e.id AND s.status='A') AS available,
                (SELECT COUNT(*) FROM SEAT s WHERE s.event_id=e.id AND s.status='B') AS booked
            FROM EVENT e
            WHERE (:oid IS NULL OR e.organizer_id=:oid)
            ORDER BY e.date, e.start_time
        """)
        result=db.session.execute(sql,{'oid':me.id if only_mine else None})
        events=[dict(row._mapping) for row in result]
        full_events=[]
        for event in events:
            spo=Seat.query.filter_by(event_id=event['id']).order_by(Seat.row,Seat.number).all()
            seats=[{'id':s.id,'row':s.row,'number':s.number,'status':s.status} for s in spo]
            ev=dict(event)
            ev['seats']=seats
            full_events.append(ev)
        return {'message':'here are the details','all_events':full_events},200
