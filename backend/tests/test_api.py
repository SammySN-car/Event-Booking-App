"""API regression tests. Run from the repository root: python -m pytest backend/tests"""
import os
import tempfile

import pytest

os.environ['EVENT_DB_PATH'] = os.path.join(tempfile.mkdtemp(), 'test.db')

from backend.run import app  # noqa: E402  (needs the env var first)
from backend.models.models import Booking, Event, Seat, Users  # noqa: E402
from backend.utils.db import db  # noqa: E402
from backend.app.resources import auth  # noqa: E402


@pytest.fixture()
def client():
    app.config['TESTING'] = True
    auth._login_failures.clear()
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


def test_events_can_be_searched_filtered_and_sorted(client):
    organizer = signup(client, 'org@example.com', 'organizer')
    make_event(client, organizer, name='Jazz Night', venue='Hall A', date='2099-01-03', price=25)
    make_event(client, organizer, name='Rock Show', venue='Arena', date='2099-01-01', price=40)
    make_event(client, organizer, name='Old Gig', venue='Hall A', date='2000-01-01', price=10)
    user = signup(client, 'fan@example.com')

    def names(query):
        res = client.get(f'/admin/home?{query}', headers=user)
        assert res.status_code == 200
        return [e['name'] for e in res.get_json()['all_events']]

    assert names('') == ['Old Gig', 'Rock Show', 'Jazz Night']
    assert names('q=hall') == ['Old Gig', 'Jazz Night']
    assert names('q=rock') == ['Rock Show']
    assert names('upcoming=1') == ['Rock Show', 'Jazz Night']
    assert names('date_from=2099-01-02') == ['Jazz Night']
    assert names('sort=price&order=desc') == ['Rock Show', 'Jazz Night', 'Old Gig']
    assert client.get('/admin/home?date_from=tomorrow', headers=user).status_code == 400
    assert client.get('/admin/home?sort=seats', headers=user).status_code == 400


def test_sold_out_events_are_hidden_by_the_available_filter(client):
    organizer = signup(client, 'org@example.com', 'organizer')
    event = make_event(client, organizer, total_seats=1)
    make_event(client, organizer, name='Roomy')
    user = signup(client, 'fan@example.com')
    client.post(f"/user/book/{event['id']}", headers=user, json={'seat_id': event['seats'][0]['id']})
    events = client.get('/admin/home?available=1', headers=user).get_json()['all_events']
    assert [e['name'] for e in events] == ['Roomy']


def book(client, user, event, seat_index=0):
    return client.post(f"/user/book/{event['id']}", headers=user,
                       json={'event_id': event['id'], 'seat_id': event['seats'][seat_index]['id']})


def test_a_seat_cannot_be_booked_twice(client):
    organizer = signup(client, 'org@example.com', 'organizer')
    event = make_event(client, organizer)
    first, second = signup(client, 'a@example.com'), signup(client, 'b@example.com')
    assert book(client, first, event).status_code == 201
    assert book(client, second, event).status_code == 409
    assert client.post(f"/user/book/{event['id']}", headers=first, json={'seat_id': 'x'}).status_code == 400
    with app.app_context():
        assert Booking.query.count() == 1


def test_holders_cannot_cancel_after_the_event_starts_but_organizers_can(client):
    organizer = signup(client, 'org@example.com', 'organizer')
    event = make_event(client, organizer)
    holder = signup(client, 'fan@example.com')
    book(client, holder, event, 0)
    book(client, holder, event, 1)
    first, second = [b['id'] for b in client.get('/user/home', headers=holder).get_json()['all_bookings']]
    with app.app_context():
        db.session.get(Event, event['id']).date = '2000-01-01'
        db.session.commit()
    res = client.put(f'/user/release/{first}', headers=holder)
    assert res.status_code == 409 and 'started' in res.get_json()['message']
    assert client.put(f'/user/release/{second}', headers=organizer).status_code == 200


def test_bookings_can_be_filtered_by_status_and_event(client):
    organizer = signup(client, 'org@example.com', 'organizer')
    jazz = make_event(client, organizer)
    rock = make_event(client, organizer, name='Rock')
    user = signup(client, 'fan@example.com')
    book(client, user, jazz)
    book(client, user, rock)
    rock_booking = [b for b in client.get('/user/home', headers=user).get_json()['all_bookings']
                    if b['event_name'] == 'Rock'][0]
    client.put(f"/user/release/{rock_booking['id']}", headers=user)

    def names(headers, query):
        res = client.get(f'/user/home?{query}', headers=headers)
        assert res.status_code == 200
        return [b['event_name'] for b in res.get_json()['all_bookings']]

    assert names(user, 'status=confirmed') == ['Jazz Night']
    assert names(user, 'status=cancelled') == ['Rock']
    assert names(organizer, f"event_id={jazz['id']}") == ['Jazz Night']
    assert client.get('/user/home?status=pending', headers=user).status_code == 400


def test_hot_lookup_columns_are_indexed():
    from sqlalchemy import inspect
    with app.app_context():
        inspector = inspect(db.engine)
        names = {table: {i['name'] for i in inspector.get_indexes(table)} for table in ('EVENT', 'SEAT', 'BOOKING')}
    assert {'ix_event_organizer', 'ix_event_date'} <= names['EVENT']
    assert {'ux_seat_position', 'ix_seat_event_status'} <= names['SEAT']
    assert {'ix_booking_user', 'ix_booking_event_status'} <= names['BOOKING']


def test_health_reports_ok_without_a_token(client):
    res = client.get('/health')
    assert res.status_code == 200 and res.get_json() == {'status': 'ok', 'database': 'ok'}


def test_register_rejects_bad_email_and_non_json_body(client):
    res = client.post('/register', json={'full_name': 'x', 'email_id': 'not-an-email', 'password': 'pw', 'role': 'user'})
    assert res.status_code == 400
    assert client.post('/register', data='nope', content_type='text/plain').status_code == 400
    assert client.post('/login', data='nope', content_type='text/plain').status_code == 400


def test_repeated_failed_logins_are_rate_limited(client):
    signup(client, 'fan@example.com')
    for _ in range(auth.LOGIN_MAX_FAILURES):
        assert client.post('/login', json={'email_id': 'fan@example.com', 'password': 'bad'}).status_code == 401
    blocked = client.post('/login', json={'email_id': 'fan@example.com', 'password': 'pw'})
    assert blocked.status_code == 429 and int(blocked.headers['Retry-After']) > 0
    # Other accounts are unaffected.
    signup(client, 'other@example.com')


def test_emails_are_matched_case_insensitively(client):
    signup(client, 'fan@example.com')
    dup = client.post('/register', json={'full_name': 'Fan', 'email_id': 'Fan@Example.com',
                                         'password': 'pw', 'role': 'user'})
    assert dup.status_code == 409
    assert client.post('/login', json={'email_id': ' FAN@example.com', 'password': 'pw'}).status_code == 200
    # The seeded organizer is stored upper-case and must still be able to log in in lower case.
    seeded = client.post('/login', json={'email_id': 'organizer@gmail.com', 'password': 'organizer'})
    assert seeded.status_code == 200


def test_non_text_credentials_are_rejected_not_crashed(client):
    res = client.post('/register', json={'full_name': 'x', 'email_id': 'x@example.com', 'password': 1234,
                                         'role': 'user'})
    assert res.status_code == 400
    signup(client, 'fan@example.com')
    assert client.post('/login', json={'email_id': 'fan@example.com', 'password': 1234}).status_code == 400
    assert client.post('/login', json={'email_id': ['fan@example.com'], 'password': 'pw'}).status_code == 400


def test_unpadded_dates_and_times_are_normalised(client):
    organizer = signup(client, 'org@example.com', 'organizer')
    # "9:30" < "10:00" only once padded; unpadded it used to be rejected as starting after it ends.
    event = make_event(client, organizer, date='2099-1-5', start_time='9:30', end_time='10:00')
    assert (event['date'], event['start_time'], event['end_time']) == ('2099-01-05', '09:30', '10:00')
    # And an end before the start must not slip through string comparison ("10:00" < "9:30").
    res = client.post('/admin/add_lot', headers=organizer, json={**EVENT, 'start_time': '10:00', 'end_time': '9:30'})
    assert res.status_code == 400
    make_event(client, organizer, name='Later', date='2099-01-10')
    user = signup(client, 'fan@example.com')
    events = client.get('/admin/home?date_to=2099-01-06', headers=user).get_json()['all_events']
    assert [e['name'] for e in events] == ['Jazz Night']


def test_shrinking_an_event_keeps_cancelled_bookings_in_history(client):
    organizer = signup(client, 'org@example.com', 'organizer')
    event = make_event(client, organizer)  # 12 seats: A1-A10, B1, B2
    user = signup(client, 'fan@example.com')
    book(client, user, event, seat_index=11)  # B2, the back seat
    booking_id = client.get('/user/home', headers=user).get_json()['all_bookings'][0]['id']
    assert client.put(f'/user/release/{booking_id}', headers=user).status_code == 200
    assert client.put(f"/admin/edit_lot/{event['id']}", headers=organizer,
                      json={**EVENT, 'total_seats': 10}).status_code == 200
    history = client.get('/user/home', headers=user).get_json()['all_bookings']
    assert [b['status'] for b in history] == ['cancelled']
    seats = client.get('/admin/home', headers=organizer).get_json()['all_events'][0]['seats']
    assert [f"{s['row']}{s['number']}" for s in seats] == [f'A{n}' for n in range(1, 10)] + ['B2']
    # Growing again fills the gaps without duplicating positions.
    assert client.put(f"/admin/edit_lot/{event['id']}", headers=organizer,
                      json={**EVENT, 'total_seats': 13}).status_code == 200
    seats = client.get('/admin/home', headers=organizer).get_json()['all_events'][0]['seats']
    assert [f"{s['row']}{s['number']}" for s in seats] == [f'A{n}' for n in range(1, 11)] + ['B1', 'B2', 'B3']


def test_csv_export_neutralises_spreadsheet_formulas(client):
    organizer = signup(client, 'org@example.com', 'organizer')
    event = make_event(client, organizer, name='=HYPERLINK("http://evil")', venue='@SUM(A1)')
    user = signup(client, 'fan@example.com')
    book(client, user, event)
    name = client.get('/user/export_csv', headers=user).get_json()['file_name']
    body = client.get(f'/user/export_csv/{name}', headers=user).get_data(as_text=True)
    assert '\'=HYPERLINK' in body and "'@SUM(A1)" in body


def test_a_token_for_a_deleted_account_cannot_list_events(client):
    organizer = signup(client, 'org@example.com', 'organizer')
    make_event(client, organizer)
    ghost = signup(client, 'ghost@example.com')
    with app.app_context():
        Users.query.filter_by(email_id='ghost@example.com').delete()
        db.session.commit()
    assert client.get('/admin/home', headers=ghost).status_code == 401


def test_failed_login_tracking_is_bounded(client, monkeypatch):
    monkeypatch.setattr(auth, 'LOGIN_TRACKED_KEYS', 3)
    for i in range(10):
        client.post('/login', json={'email_id': f'nobody{i}@example.com', 'password': 'x'})
    assert len(auth._login_failures) <= 3
    # The most recent offender is still tracked.
    assert ('127.0.0.1', 'nobody9@example.com') in auth._login_failures


def test_non_json_or_non_object_bodies_get_a_400_everywhere(client):
    organizer = signup(client, 'org@example.com', 'organizer')
    event = make_event(client, organizer)
    user = signup(client, 'fan@example.com')
    plain = {'data': 'nope', 'content_type': 'text/plain'}
    assert client.post('/admin/add_lot', headers=organizer, **plain).status_code == 400
    assert client.put(f"/admin/edit_lot/{event['id']}", headers=organizer, **plain).status_code == 400
    assert client.post(f"/user/book/{event['id']}", headers=user, **plain).status_code == 400
    for path in ('/register', '/login'):
        assert client.post(path, json=['not', 'an', 'object']).status_code == 400
    assert client.post('/admin/add_lot', headers=organizer, json=[EVENT]).status_code == 400


@pytest.mark.parametrize('raw, expected', [(None, 7), ('', 7), ('abc', 7), ('0', 7), ('-3', 7), ('12', 12)])
def test_numeric_settings_tolerate_blank_or_bad_values(monkeypatch, raw, expected):
    if raw is None:
        monkeypatch.delenv('SOME_LIMIT', raising=False)
    else:
        monkeypatch.setenv('SOME_LIMIT', raw)
    assert auth.env_int('SOME_LIMIT', 7) == expected
