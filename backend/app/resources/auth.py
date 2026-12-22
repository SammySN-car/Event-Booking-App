from backend.utils.db import db
from flask import request
from backend.utils.http import json_body
from flask_restful import Resource
from werkzeug.security import generate_password_hash,check_password_hash
from collections import deque
import datetime
import os
import re
import time
from flask_jwt_extended import create_access_token
from sqlalchemy import func
from backend.models.models import Users

EMAIL_RE=re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')


def env_int(name,default):
    """Positive integer from the environment; blank, malformed or non-positive values fall back to default
    instead of crashing the server at import (.env.example ships blank-able keys)."""
    try:
        value=int(os.getenv(name) or default)
    except ValueError:
        return default
    return value if value>0 else default


LOGIN_MAX_FAILURES=env_int('LOGIN_MAX_FAILURES',5)
LOGIN_WINDOW_SECONDS=env_int('LOGIN_WINDOW_SECONDS',900)
TOKEN_LIFETIME=datetime.timedelta(hours=env_int('JWT_EXPIRES_HOURS',24))

# Failed login timestamps per (client address, email). In-memory, so it resets on restart
# and is per-process; enough to slow down password guessing against a single server.
_login_failures={}
# Keys are only expired when looked up again, so cap the table: an attacker cycling through
# made-up emails would otherwise grow it without bound.
LOGIN_TRACKED_KEYS=10000


def _record_failure(key,attempts):
    if key not in _login_failures and len(_login_failures)>=LOGIN_TRACKED_KEYS:
        for stale in list(_login_failures):
            _recent_failures(stale)
        while len(_login_failures)>=LOGIN_TRACKED_KEYS:
            _login_failures.pop(next(iter(_login_failures)))
    attempts.append(time.monotonic())
    _login_failures[key]=attempts


def _recent_failures(key):
    attempts=_login_failures.get(key,deque())
    cutoff=time.monotonic()-LOGIN_WINDOW_SECONDS
    while attempts and attempts[0]<cutoff:
        attempts.popleft()
    if not attempts:
        _login_failures.pop(key,None)
    return attempts


def _find_user(email_id):
    """Look an account up by email, ignoring case (older rows may be stored in mixed case)."""
    return Users.query.filter(func.lower(Users.email_id)==email_id.strip().lower()).first()

class Register(Resource):
    """Create an organizer or user account; email_id must be unique."""
    def post(self):
        data=json_body()
        full_name=data.get('full_name')
        email_id=data.get('email_id')
        password=data.get('password')
        phone=data.get('phone')
        role=data.get('role')

        if not all([full_name,email_id,password,role]):
            return {'message':'Require all details'},400
        if not all(isinstance(v,str) for v in (full_name,email_id,password)):
            return {'message':'full_name, email_id and password must be text'},400
        email_id=email_id.strip().lower()

        if role not in ['organizer','user']:
            return {'message':'Role must be organizer or user'},400

        if not isinstance(email_id,str) or not EMAIL_RE.match(email_id):
            return {'message':'Enter a valid email address'},400
        
        if _find_user(email_id):
            return {"message":'User already exist'},409
        
        hashed_password=generate_password_hash(password)
        uses=Users(
            full_name=full_name,email_id=email_id,password=hashed_password,phone=phone,role=role
        )
        db.session.add(uses)
        db.session.commit()

        return {'message':'registered successfully'},201
    
class Login(Resource):
    def post(self):
        data=json_body()
        email_id=data.get('email_id')
        password=data.get('password')

        if not all([email_id,password]):
            return {'message':'require all details'},400
        if not isinstance(email_id,str) or not isinstance(password,str):
            return {'message':'email_id and password must be text'},400

        key=(request.remote_addr,email_id.strip().lower())
        failures=_recent_failures(key)
        if len(failures)>=LOGIN_MAX_FAILURES:
            retry_after=int(failures[0]+LOGIN_WINDOW_SECONDS-time.monotonic())+1
            return {'message':'Too many failed attempts. Try again later.'},429,{'Retry-After':str(retry_after)}

        user=_find_user(email_id)
        if not user or not check_password_hash(user.password,password):
            _record_failure(key,failures)
            return {"message":'wrong details'},401
        _login_failures.pop(key,None)

        access_token=create_access_token(identity=str(user.id),expires_delta=TOKEN_LIFETIME)

        return {'message':'logged in','token':access_token,'role':user.role,'id':user.id},200
