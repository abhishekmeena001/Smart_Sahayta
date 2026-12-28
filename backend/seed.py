from models import db, User, FAQ

def seed_database():
    # Seed owner account
    owner_email = "owner@smarthelpdesk.com"
    existing_owner = User.query.filter_by(email=owner_email).first()
    if not existing_owner:
        owner = User(email=owner_email, role='owner')
        owner.set_password("Demo@12345")
        db.session.add(owner)
        print("Seeded demo owner account.")
    else:
        # Ensure password is correct and idempotenly update if needed
        existing_owner.set_password("Demo@12345")
        print("Demo owner account already exists (updated password).")

    # Seed initial FAQs if none exist
    if FAQ.query.count() == 0:
        sample_faqs = [
            {
                "question": "What are your customer support working hours?",
                "answer": "Our customer support team is available 24/7 via live chat and email support.",
                "category": "General",
                "keywords": "hours, support, working hours, availability, time"
            },
            {
                "question": "How can I reset my account password?",
                "answer": "To reset your password, click on 'Forgot Password' on the login screen, enter your registered email, and follow the instructions sent to your inbox.",
                "category": "Account & Security",
                "keywords": "password, reset, forgot, login, security, account"
            },
            {
                "question": "What is your refund and cancellation policy?",
                "answer": "You can cancel your subscription at any time from your billing settings. We offer a full 14-day money-back guarantee on all new annual plans.",
                "category": "Billing & Refunds",
                "keywords": "refund, cancel, subscription, money back, billing, payment"
            },
            {
                "question": "How do I upgrade or change my subscription plan?",
                "answer": "Navigate to Settings > Billing in your dashboard, select your desired tier, and confirm the upgrade. Changes take effect immediately.",
                "category": "Billing & Refunds",
                "keywords": "upgrade, plan, subscription, tier, billing, change plan"
            },
            {
                "question": "Is my data secure and encrypted?",
                "answer": "Yes! All customer data is encrypted in transit using TLS 1.3 and at rest using AES-256 encryption standards.",
                "category": "Account & Security",
                "keywords": "security, data, encryption, privacy, tls, safe"
            }
        ]

        for f_data in sample_faqs:
            faq = FAQ(
                question=f_data["question"],
                answer=f_data["answer"],
                category=f_data["category"],
                keywords=f_data["keywords"],
                is_active=True
            )
            db.session.add(faq)
        print("Seeded initial FAQs.")

    db.session.commit()
