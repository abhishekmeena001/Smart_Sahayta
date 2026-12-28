import jwt
from datetime import datetime, timedelta, timezone
from functools import wraps
from flask import request, jsonify, current_app
from models import db, User


def generate_token(user_id, email, role='owner'):
    payload = {
        'sub': str(user_id),
        'email': email,
        'role': role,
        'iat': datetime.now(timezone.utc),
        'exp': datetime.now(timezone.utc) + timedelta(hours=24)
    }
    secret = current_app.config['SECRET_KEY']
    return jwt.encode(payload, secret, algorithm='HS256')


def verify_token(token):
    try:
        secret = current_app.config['SECRET_KEY']
        payload = jwt.decode(token, secret, algorithms=['HS256'])
        return payload
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None


def token_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        auth_header = request.headers.get('Authorization')
        if not auth_header:
            return jsonify({
                'error': 'Authorization token is missing',
                'code': 401
            }), 401

        parts = auth_header.split()
        if len(parts) != 2 or parts[0].lower() != 'bearer':
            return jsonify({
                'error': 'Invalid Authorization header format. Expected Bearer <token>',
                'code': 401
            }), 401

        token = parts[1]
        payload = verify_token(token)
        if not payload:
            return jsonify({
                'error': 'Token is invalid or expired',
                'code': 401
            }), 401

        raw_user_id = payload.get('sub')
        try:
            user_id = int(raw_user_id)
        except (TypeError, ValueError):
            return jsonify({
                'error': 'Token is invalid or expired',
                'code': 401
            }), 401

        user = db.session.get(User, user_id)
        if not user:
            return jsonify({
                'error': 'User associated with token no longer exists',
                'code': 401
            }), 401

        request.current_user = user
        return f(*args, **kwargs)

    return decorated