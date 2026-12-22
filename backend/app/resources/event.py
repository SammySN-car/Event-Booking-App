from flask_restful import Resource
from flask import request
from backend.utils.http import json_body
from flask_jwt_extended import jwt_required,get_jwt_identity
from backend.utils.db import db
from backend.models.models import Event,Seat,Booking,Users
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
        start=datetime.strptime(f"{fields['date']} {fields['start_time']}","%Y-%m-%d %H:%M")
        end=datetime.strptime(fields['end_time'],"%H:%M")
        fields['total_seats']=int(fields['total_seats'])
        fields['price']=int(fields['price'] or 0)
    except (TypeError,ValueError):
        return None,({'message':'Check the date, times, price and seat count'},400)
    # strptime accepts "2099-1-5" and "9:30"; store zero-padded values because the list filters,
    # sorting and the start/end check below compare these columns as strings.
    fields['date']=start.strftime("%Y-%m-%d")
    fields['start_time']=start.strftime("%H:%M")
    fields['end_time']=end.strftime("%H:%M")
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
    event=db.session.get(Event,event_id)
    if not event or str(event.organizer_id)!=str(get_jwt_identity()):
        return None,({'message':'event not found'},404)
    return event,None

class AddEvent(Resource):
    @jwt_required()
    @organizer_required
    def post(self):
        fields,error=_validate(json_body())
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
            price=price,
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
        fields,error=_validate(json_body())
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
        event.price=price
        event.total_seats=total_seats

        if total_seats>old_total:
            taken={(row,number) for row,number in db.session.query(Seat.row,Seat.number).filter_by(event_id=event_id)}
            free=((r,n) for r in ROWS for n in range(1,SEATS_PER_ROW+1) if (r,n) not in taken)
            for _ in range(total_seats-len(taken)):
                r,n=next(free)
                db.session.add(Seat(event_id=event_id,row=r,number=n))
        elif total_seats<old_total:
            to_remove=old_total-total_seats
            # Deleting a seat cascades to its bookings, so a seat that was booked and later cancelled
            # would take that cancelled booking out of the holder's history. Only remove seats that
            # have never been booked, starting from the back of the hall.
            never_booked=~Seat.bookings.any()
            seats_to_del=(Seat.query.filter(Seat.event_id==event_id,Seat.status=='A',never_booked)
                          .order_by(Seat.row.desc(),Seat.number.desc()).limit(to_remove).all())
            if len(seats_to_del)<to_remove:
                db.session.rollback()
                return {'message':'Free up seats first to reduce'},409
            for s in seats_to_del:
                db.session.delete(s)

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
        event,error=_own_event(event_id)
        if error:
            return error
        if Booking.query.filter_by(event_id=event_id,status='confirmed').count():
            return {'message':'Cannot delete because event has confirmed bookings'},409
        db.session.delete(event)
        db.session.commit()
        return {'message':'event deleted successfully'},200

def _event_filters(args):
    """SQL conditions and params for the optional /admin/home filters, or (None, None, error)."""
    conditions,params=[],{}
    q=(args.get('q') or '').strip()
    if q:
        conditions.append("(e.name LIKE :q OR e.venue LIKE :q)")
        params['q']=f'%{q}%'
    venue=(args.get('venue') or '').strip()
    if venue:
        conditions.append("e.venue = :venue")
        params['venue']=venue
    for key,op in (('date_from','>='),('date_to','<=')):
        value=args.get(key)
        if value:
            try:
                datetime.strptime(value,"%Y-%m-%d")
            except ValueError:
                return None,None,({'message':f'{key} must be YYYY-MM-DD'},400)
            conditions.append(f"e.date {op} :{key}")
            params[key]=value
    if args.get('upcoming') in ('1','true'):
        now=datetime.now()
        conditions.append("(e.date > :today OR (e.date = :today AND e.start_time > :now_time))")
        params['today']=now.strftime("%Y-%m-%d")
        params['now_time']=now.strftime("%H:%M")
    if args.get('available') in ('1','true'):
        conditions.append("EXISTS (SELECT 1 FROM SEAT s WHERE s.event_id=e.id AND s.status='A')")
    return conditions,params,None


SORTS={'date':'e.date, e.start_time','price':'e.price, e.date, e.start_time','name':'e.name COLLATE NOCASE'}


class ViewEvents(Resource):
    """Lists events (organizers see only their own). Optional query params:
    q (name/venue substring), venue, date_from, date_to, upcoming=1, available=1,
    sort=date|price|name, order=asc|desc."""

    @jwt_required()
    def get(self):
        me=db.session.get(Users,int(get_jwt_identity()))
        if me is None:
            # A token outliving its account used to fall through to the unfiltered list of every
            # organizer's events.
            return {'message':'account not found, please log in again'},401
        conditions,params,error=_event_filters(request.args)
        if error:
            return error
        sort=request.args.get('sort','date')
        order=request.args.get('order','asc')
        if sort not in SORTS or order not in ('asc','desc'):
            return {'message':f"sort must be one of {', '.join(SORTS)} and order asc or desc"},400
        if me.role=='organizer':
            conditions.append("e.organizer_id = :oid")
            params['oid']=me.id
        where=f"WHERE {' AND '.join(conditions)}" if conditions else ''
        order_by=', '.join(f'{col} {order.upper()}' for col in SORTS[sort].split(', '))
        sql=text(f"""
            SELECT e.*,
                (SELECT COUNT(*) FROM SEAT s WHERE s.event_id=e.id AND s.status='A') AS available,
                (SELECT COUNT(*) FROM SEAT s WHERE s.event_id=e.id AND s.status='B') AS booked
            FROM EVENT e
            {where}
            ORDER BY {order_by}
        """)
        events=[dict(row._mapping) for row in db.session.execute(sql,params)]
        seats_by_event={ev['id']:[] for ev in events}
        if events:
            seats=Seat.query.filter(Seat.event_id.in_(seats_by_event)).order_by(Seat.row,Seat.number).all()
            for s in seats:
                seats_by_event[s.event_id].append({'id':s.id,'row':s.row,'number':s.number,'status':s.status})
        for ev in events:
            ev['seats']=seats_by_event[ev['id']]
        return {'message':'here are the details','all_events':events},200
