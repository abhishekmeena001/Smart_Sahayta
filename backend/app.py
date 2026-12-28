import os
import uuid
import time 
from flask import Flask, request, jsonify, g
from flask_cors import CORS
from models import db, User, FAQ, ChatLog, UnansweredLog
from auth import token_required, generate_token
from ai_service import ai_service
from seed import seed_database
from config import Config

rate_limit_store = {}


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    CORS(app, resources={r"/api/*": {"origins": "*"}}, supports_credentials=True)
    db.init_app(app)

    with app.app_context():
        db.create_all()
        seed_database()
        ai_service.clear_cache()
        ai_service.build_index()

    @app.before_request
    def before_request_processing():
        g.request_id = request.headers.get('X-Request-ID', str(uuid.uuid4()))

        if request.path.startswith('/api/chat') and request.method == 'POST':
            client_ip = request.remote_addr or '127.0.0.1'
            now = time.time()
            limit = app.config.get('RATE_LIMIT_PER_MINUTE', 20)

            timestamps = rate_limit_store.get(client_ip, [])
            timestamps = [t for t in timestamps if now - t < 60]

            if len(timestamps) >= limit:
                return jsonify({
                    'error': 'Rate limit exceeded. Maximum 20 chat requests per minute.',
                    'code': 429,
                    'request_id': g.request_id
                }), 429

            timestamps.append(now)
            rate_limit_store[client_ip] = timestamps

    @app.after_request
    def after_request_processing(response):
        response.headers['X-Request-ID'] = getattr(g, 'request_id', '')
        return response

    @app.errorhandler(400)
    def bad_request(e):
        return jsonify({'error': 'Bad Request', 'message': str(e), 'code': 400}), 400

    @app.errorhandler(401)
    def unauthorized(e):
        return jsonify({'error': 'Unauthorized', 'message': str(e), 'code': 401}), 401

    @app.errorhandler(403)
    def forbidden(e):
        return jsonify({'error': 'Forbidden', 'message': str(e), 'code': 403}), 403

    @app.errorhandler(404)
    def not_found(e):
        return jsonify({'error': 'Not Found', 'message': str(e), 'code': 404}), 404

    @app.errorhandler(429)
    def ratelimit_handler(e):
        return jsonify({'error': 'Too Many Requests', 'message': str(e), 'code': 429}), 429

    @app.errorhandler(500)
    def internal_error(e):
        db.session.rollback()
        return jsonify({'error': 'Internal Server Error', 'message': 'An unexpected error occurred.', 'code': 500}), 500

    @app.route('/api/health', methods=['GET'])
    def health_check():
        return jsonify({
            'status': 'healthy',
            'app': 'Smart Sahayta Helpdesk API',
            'version': '1.0.0',
            'mode': 'retrieval_fallback' if not app.config.get('OPENAI_API_KEY') else 'ai_grounded'
        }), 200

    @app.route('/api/auth/login', methods=['POST'])
    def login():
        data = request.get_json() or {}
        email = data.get('email')
        password = data.get('password')

        if not email or not password:
            return jsonify({'error': 'Email and password are required', 'code': 400}), 400

        user = User.query.filter_by(email=email.strip().lower()).first()
        if not user or not user.check_password(password):
            return jsonify({'error': 'Invalid email or password', 'code': 401}), 401

        token = generate_token(user.id, user.email, user.role)
        return jsonify({
            'token': token,
            'user': user.to_dict()
        }), 200

    @app.route('/api/faqs', methods=['GET'])
    def get_public_faqs():
        category = request.args.get('category')
        query = FAQ.query.filter_by(is_active=True)
        if category:
            query = query.filter_by(category=category)
        faqs = query.order_by(FAQ.created_at.desc()).all()
        return jsonify([f.to_dict() for f in faqs]), 200

    @app.route('/api/faqs', methods=['POST'])
    @token_required
    def create_faq():
        data = request.get_json() or {}
        question = data.get('question')
        answer = data.get('answer')
        category = data.get('category', 'General')
        keywords = data.get('keywords', '')
        is_active = data.get('is_active', True)

        if not question or not answer:
            return jsonify({'error': 'Question and answer are required', 'code': 400}), 400

        if isinstance(keywords, list):
            keywords = ','.join(keywords)

        faq = FAQ(
            question=question.strip(),
            answer=answer.strip(),
            category=category.strip(),
            keywords=keywords.strip(),
            is_active=is_active
        )
        db.session.add(faq)
        db.session.commit()

        ai_service.clear_cache()
        ai_service.build_index()

        return jsonify(faq.to_dict()), 201

    @app.route('/api/faqs/<int:faq_id>', methods=['PUT'])
    @token_required
    def update_faq(faq_id):
        faq = FAQ.query.get(faq_id)
        if not faq:
            return jsonify({'error': 'FAQ not found', 'code': 404}), 404

        data = request.get_json() or {}
        faq.question = data.get('question', faq.question).strip()
        faq.answer = data.get('answer', faq.answer).strip()
        faq.category = data.get('category', faq.category).strip()

        kw = data.get('keywords', faq.keywords)
        if isinstance(kw, list):
            kw = ','.join(kw)
        faq.keywords = kw.strip() if kw else ''

        if 'is_active' in data:
            faq.is_active = bool(data['is_active'])

        db.session.commit()

        ai_service.clear_cache()
        ai_service.build_index()

        return jsonify(faq.to_dict()), 200

    @app.route('/api/faqs/<int:faq_id>', methods=['DELETE'])
    @token_required
    def delete_faq(faq_id):
        faq = FAQ.query.get(faq_id)
        if not faq:
            return jsonify({'error': 'FAQ not found', 'code': 404}), 404
        db.session.delete(faq)
        db.session.commit()
        ai_service.clear_cache()
        ai_service.build_index()
        return jsonify({'success': True, 'message': 'FAQ deleted successfully'}), 200

    @app.route('/api/chat', methods=['POST'])
    def customer_chat():
        data = request.get_json() or {}
        question = data.get('question')
        session_id = data.get('session_id', str(uuid.uuid4()))

        if not question or not question.strip():
            return jsonify({'error': 'Question cannot be empty', 'code': 400}), 400

        result = ai_service.process_query(question.strip(), session_id=session_id, config=app.config)
        return jsonify(result), 200

    @app.route('/api/chat/<int:log_id>/feedback', methods=['POST'])
    def chat_feedback(log_id):
        data = request.get_json() or {}
        helpful = data.get('helpful')

        if helpful is None or not isinstance(helpful, bool):
            return jsonify({'error': 'Boolean helpful parameter is required', 'code': 400}), 400

        chat_log = ChatLog.query.get(log_id)
        if not chat_log:
            return jsonify({'error': 'Chat log not found', 'code': 404}), 404

        chat_log.helpful_feedback = helpful
        db.session.commit()

        return jsonify({
            'success': True,
            'message': 'Feedback recorded successfully',
            'log_id': chat_log.id,
            'helpful_feedback': chat_log.helpful_feedback
        }), 200

    @app.route('/api/unanswered', methods=['GET'])
    @token_required
    def get_unanswered():
        status = request.args.get('status', 'pending')
        logs = UnansweredLog.query.filter_by(status=status).order_by(UnansweredLog.created_at.desc()).all()
        return jsonify([l.to_dict() for l in logs]), 200

    @app.route('/api/unanswered/<int:log_id>', methods=['DELETE'])
    @token_required
    def resolve_unanswered(log_id):
        log = UnansweredLog.query.get(log_id)
        if not log:
            return jsonify({'error': 'Unanswered log not found', 'code': 404}), 404

        log.status = 'resolved'
        db.session.commit()
        return jsonify({'success': True, 'message': 'Unanswered log marked as resolved'}), 200

    @app.route('/api/analytics', methods=['GET'])
    @token_required
    def get_analytics():
        total_queries = ChatLog.query.count()
        if total_queries == 0:
            return jsonify({
                'total_queries': 0,
                'containment_rate': 0.0,
                'average_confidence': 0.0,
                'average_latency_ms': 0.0,
                'helpfulness_rate': 0.0,
                'answered_count': 0,
                'escalated_count': 0,
                'top_unanswered_categories': [],
                'category_coverage': [],
                'recent_chat_logs': []
            }), 200

        escalated_count = ChatLog.query.filter_by(response_mode='escalated').count()
        answered_count = total_queries - escalated_count
        containment_rate = round((answered_count / total_queries) * 100, 2)

        avg_conf = db.session.query(db.func.avg(ChatLog.confidence_score)).scalar() or 0.0
        avg_lat = db.session.query(db.func.avg(ChatLog.latency_ms)).scalar() or 0.0

        feedback_given_logs = ChatLog.query.filter(ChatLog.helpful_feedback.isnot(None)).all()
        total_feedback = len(feedback_given_logs)
        if total_feedback > 0:
            thumbs_up = sum(1 for l in feedback_given_logs if l.helpful_feedback is True)
            helpfulness_rate = round((thumbs_up / total_feedback) * 100, 2)
        else:
            helpfulness_rate = 0.0

        unanswered_items = UnansweredLog.query.filter_by(status='pending').all()
        cat_counts = {}
        for item in unanswered_items:
            cat = item.category_hint or 'General'
            cat_counts[cat] = cat_counts.get(cat, 0) + 1

        top_unanswered_categories = [
            {'category': cat, 'count': count}
            for cat, count in sorted(cat_counts.items(), key=lambda x: x[1], reverse=True)
        ]

        faqs = FAQ.query.filter_by(is_active=True).all()
        faq_cat_counts = {}
        for f in faqs:
            faq_cat_counts[f.category] = faq_cat_counts.get(f.category, 0) + 1

        category_coverage = [
            {'category': cat, 'count': count}
            for cat, count in faq_cat_counts.items()
        ]

        recent_logs = ChatLog.query.order_by(ChatLog.created_at.desc()).limit(20).all()

        return jsonify({
            'total_queries': total_queries,
            'containment_rate': containment_rate,
            'average_confidence': round(avg_conf, 4),
            'average_latency_ms': round(avg_lat, 2),
            'helpfulness_rate': helpfulness_rate,
            'answered_count': answered_count,
            'escalated_count': escalated_count,
            'top_unanswered_categories': top_unanswered_categories,
            'category_coverage': category_coverage,
            'recent_chat_logs': [l.to_dict() for l in recent_logs]
        }), 200

    return app


if __name__ == '__main__':
    app = create_app(Config)
    port = int(os.getenv('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=True)