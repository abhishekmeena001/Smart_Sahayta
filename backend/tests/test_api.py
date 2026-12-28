import os
import sys
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import app as app_module
from app import create_app
from models import db, User, FAQ


class TestConfig:
    TESTING = True
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'
    SECRET_KEY = 'test-secret-key'
    CONFIDENCE_THRESHOLD_HIGH = 0.60
    CONFIDENCE_THRESHOLD_LOW = 0.35
    OPENAI_API_KEY = ''
    RATE_LIMIT_PER_MINUTE = 100


@pytest.fixture
def app():
    app_module.rate_limit_store.clear()
    flask_app = create_app(TestConfig)

    with flask_app.app_context():
        db.create_all()

        # create_app() runs seed_database(), so guard against duplicate inserts
        owner = User.query.filter_by(email='owner@smarthelpdesk.com').first()
        if not owner:
            owner = User(email='owner@smarthelpdesk.com', role='owner')
            owner.set_password('Demo@12345')
            db.session.add(owner)

        faq_question = 'How do I reset my password?'
        if not FAQ.query.filter_by(question=faq_question).first():
            faq1 = FAQ(
                question=faq_question,
                answer='Click forgot password on login.',
                category='Security',
                keywords='password, reset, login',
                is_active=True
            )
            db.session.add(faq1)

        db.session.commit()
        yield flask_app

        db.session.remove()
        db.drop_all()
        app_module.rate_limit_store.clear()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def auth_token(client):
    resp = client.post('/api/auth/login', json={
        'email': 'owner@smarthelpdesk.com',
        'password': 'Demo@12345'
    })
    assert resp.status_code == 200
    data = resp.get_json() or {}
    assert 'token' in data
    return data['token']


def test_health_check(client):
    resp = client.get('/api/health')
    assert resp.status_code == 200
    data = resp.get_json()
    assert data['status'] == 'healthy'


def test_public_faqs(client):
    resp = client.get('/api/faqs')
    assert resp.status_code == 200
    faqs = resp.get_json()
    assert len(faqs) >= 1
    assert any(f['question'] == 'How do I reset my password?' for f in faqs)


def test_customer_chat_matched(client):
    resp = client.post('/api/chat', json={
        'question': 'How can I reset my password please?',
        'session_id': 'sess-123'
    })
    assert resp.status_code == 200
    data = resp.get_json()
    assert data['response_mode'] == 'retrieval_fallback'
    assert 'password' in data['answer'].lower()
    assert data['confidence_score'] > 0.35
    assert 'log_id' in data


def test_customer_chat_escalated(client):
    resp = client.post('/api/chat', json={
        'question': 'Quantum physics rocket propulsion equation?',
        'session_id': 'sess-999'
    })
    assert resp.status_code == 200
    data = resp.get_json()
    assert data['response_mode'] == 'escalated'
    assert 'support team' in data['answer'].lower()
    assert data['confidence_score'] < 0.35


def test_owner_login(client):
    resp = client.post('/api/auth/login', json={
        'email': 'owner@smarthelpdesk.com',
        'password': 'Demo@12345'
    })
    assert resp.status_code == 200
    data = resp.get_json()
    assert 'token' in data
    assert data['user']['email'] == 'owner@smarthelpdesk.com'


def test_owner_login_invalid(client):
    resp = client.post('/api/auth/login', json={
        'email': 'owner@smarthelpdesk.com',
        'password': 'WrongPassword'
    })
    assert resp.status_code == 401


def test_faq_crud(client, auth_token):
    headers = {'Authorization': f'Bearer {auth_token}'}

    # Create FAQ
    resp = client.post('/api/faqs', json={
        'question': 'What is the refund policy?',
        'answer': '14 days money back guarantee.',
        'category': 'Billing',
        'keywords': 'refund, money'
    }, headers=headers)
    assert resp.status_code == 201
    faq_id = resp.get_json()['id']

    # Update FAQ
    resp = client.put(f'/api/faqs/{faq_id}', json={
        'question': 'What is the refund policy?',
        'answer': '30 days money back guarantee.',
        'category': 'Billing'
    }, headers=headers)
    assert resp.status_code == 200
    assert '30 days' in resp.get_json()['answer']

    # Delete FAQ
    resp = client.delete(f'/api/faqs/{faq_id}', headers=headers)
    assert resp.status_code == 200


def test_chat_feedback(client):
    chat_resp = client.post('/api/chat', json={
        'question': 'How do I reset my password?'
    })
    assert chat_resp.status_code == 200
    log_id = chat_resp.get_json()['log_id']

    resp = client.post(f'/api/chat/{log_id}/feedback', json={
        'helpful': True
    })
    assert resp.status_code == 200
    assert resp.get_json()['helpful_feedback'] is True


def test_analytics(client, auth_token):
    client.post('/api/chat', json={'question': 'Reset password'})
    client.post('/api/chat', json={'question': 'Completely unknown spacecraft question'})

    resp = client.get('/api/analytics', headers={'Authorization': f'Bearer {auth_token}'})
    assert resp.status_code == 200
    data = resp.get_json()
    assert data['total_queries'] >= 2
    assert 'containment_rate' in data
    assert 'category_coverage' in data
    assert 'recent_chat_logs' in data


def test_unauthenticated_protected_route(client):
    resp = client.get('/api/analytics')
    assert resp.status_code == 401