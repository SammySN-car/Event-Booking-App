"""API regression tests. Run from the repository root: python -m pytest backend/tests"""
import os
import tempfile

import pytest

os.environ['EVENT_DB_PATH'] = os.path.join(tempfile.mkdtemp(), 'test.db')

from backend.run import app  # noqa: E402  (needs the env var first)
from backend.models.models import Booking, Event, Seat, Users  # noqa: E402
from backend.utils.db import db  # noqa: E402


@pytest.fixture()
def client():
    app.config['TESTING'] = True
    with app.app_context():
        for model in (Booking, Seat, Event):
            model.query.delete()
        Users.query.filter(Users.email_id != 'ORGANIZER@gmail.com').delete()
        db.session.commit()
    return app.test_client()


def signup(client, email, role='user'):
    res = client.post('/register', json={'full_name': email.split('@')[0], 'email_id': email,
                                         'password': 'pw', 'role': role})
    assert res.status_code == 201
    token = client.post('/login', json={'email_id': email, 'password': 'pw'}).get_json()['token']
    return {'Authorization': f'Bearer {token}'}


EVENT = {'name': 'Jazz Night', 'venue': 'Hall A', 'date': '2099-01-01',
         'start_time': '19:00', 'end_time': '21:00', 'price': 25, 'total_seats': 12}


def make_event(client, organizer, **changes):
    assert client.post('/admin/add_lot', headers=organizer, json={**EVENT, **changes}).status_code == 201
    events = client.get('/admin/home', headers=organizer).get_json()['all_events']
    return events[-1]


def test_organizers_only_manage_their_own_events(client):
    owner = signup(client, 'owner@example.com', 'organizer')
    other = signup(client, 'other@example.com', 'organizer')
    event = make_event(client, owner)
    assert client.get(f"/admin/edit_lot/{event['id']}", headers=other).status_code == 404
    assert client.put(f"/admin/edit_lot/{event['id']}", headers=other, json=EVENT).status_code == 404
    assert client.delete(f"/admin/delete_lot/{event['id']}", headers=other).status_code == 404
    # Each organizer's list shows only their events.
    assert client.get('/admin/home', headers=other).get_json()['all_events'] == []


def test_a_seat_from_another_event_cannot_be_booked(client):
    organizer = signup(client, 'org@example.com', 'organizer')
    first = make_event(client, organizer)
    second = make_event(client, organizer, name='Second')
    user = signup(client, 'fan@example.com')
    foreign_seat = second['seats'][0]['id']
    res = client.post(f"/user/book/{first['id']}", headers=user, json={'event_id': first['id'], 'seat_id': foreign_seat})
    assert res.status_code == 404
    ok = client.post(f"/user/book/{first['id']}", headers=user, json={'event_id': first['id'], 'seat_id': first['seats'][0]['id']})
    assert ok.status_code == 201 and ok.get_json()['seat'] == 'A1'


def test_only_the_holder_or_the_organizer_can_cancel(client):
    organizer = signup(client, 'org@example.com', 'organizer')
    event = make_event(client, organizer)
    holder = signup(client, 'fan@example.com')
    stranger = signup(client, 'stranger@example.com')
    client.post(f"/user/book/{event['id']}", headers=holder, json={'event_id': event['id'], 'seat_id': event['seats'][0]['id']})
    booking_id = client.get('/user/home', headers=holder).get_json()['all_bookings'][0]['id']
    assert client.put(f'/user/release/{booking_id}', headers=stranger).status_code == 404
    assert client.put(f'/user/release/{booking_id}', headers=organizer).status_code == 200


def test_seat_count_is_validated(client):
    organizer = signup(client, 'org@example.com', 'organizer')
    res = client.post('/admin/add_lot', headers=organizer, json={**EVENT, 'total_seats': 300})
    assert res.status_code == 400
    res = client.post('/admin/add_lot', headers=organizer, json={**EVENT, 'date': 'soon'})
    assert res.status_code == 400


def test_reducing_seats_removes_from_the_back(client):
    organizer = signup(client, 'org@example.com', 'organizer')
    event = make_event(client, organizer)
    assert client.put(f"/admin/edit_lot/{event['id']}", headers=organizer, json={**EVENT, 'total_seats': 10}).status_code == 200
    seats = client.get('/admin/home', headers=organizer).get_json()['all_events'][0]['seats']
    assert [f"{s['row']}{s['number']}" for s in seats] == [f'A{n}' for n in range(1, 11)]


def test_csv_export_produces_a_file(client):
    organizer = signup(client, 'org@example.com', 'organizer')
    event = make_event(client, organizer)
    user = signup(client, 'fan@example.com')
    client.post(f"/user/book/{event['id']}", headers=user, json={'event_id': event['id'], 'seat_id': event['seats'][0]['id']})
    name = client.get('/user/export_csv', headers=user).get_json()['file_name']
    res = client.get(f'/user/export_csv/{name}', headers=user)
    assert res.status_code == 200
    assert b'Jazz Night' in res.data
