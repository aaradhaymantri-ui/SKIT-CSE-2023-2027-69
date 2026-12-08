# NEW FILE: Gamified-Environmental-Education-main/seed_quiz.py
# Run with:  python seed_quiz.py
from app import app, db
from quiz_models import QuizQuestion

# (category, question, A, B, C, D, correct letter)
QUESTIONS = [
    ("waste", "Which bin is used for plastic bottles?",
     "Organic", "Recyclable", "Hazardous", "Electronic", "b"),
    ("energy", "Which of these is a renewable energy source?",
     "Coal", "Natural gas", "Solar", "Diesel", "c"),
    ("climate", "Which gas is the main contributor to global warming?",
     "Oxygen", "Nitrogen", "Carbon dioxide", "Helium", "c"),
    ("water", "Roughly what share of Earth's water is fresh water?",
     "About 3%", "About 25%", "About 50%", "About 75%", "a"),
    ("waste", "Which of these is biodegradable?",
     "Plastic bag", "Banana peel", "Glass bottle", "Aluminium can", "b"),
    ("climate", "Which layer of the atmosphere protects us from harmful UV rays?",
     "Troposphere", "Ozone layer", "Mesosphere", "Exosphere", "b"),
    ("energy", "Which star rating on an appliance means the best energy saving?",
     "1 star", "5 star", "Unrated", "2 star", "b"),
    ("waste", "Reduce, Reuse and ___ are the three R's of waste management.",
     "Rebuild", "Recycle", "Rename", "Reply", "b"),
    ("water", "Which habit saves the most water?",
     "Taking a short shower", "Leaving the tap running while brushing",
     "Washing a car with a hosepipe", "Leaving a tap dripping", "a"),
    ("climate", "Which gas do trees absorb from the air?",
     "Methane", "Carbon dioxide", "Neon", "Hydrogen", "b"),
    ("pollution", "What is a major cause of smog in cities?",
     "Rainfall", "Vehicle and industrial emissions", "Wind", "Moonlight", "b"),
    ("energy", "Which of these is a fossil fuel?",
     "Wind", "Solar", "Coal", "Hydro", "c"),
    ("biodiversity", "What is a major effect of deforestation?",
     "More rainfall", "Loss of wildlife habitat", "Cleaner air", "Cooler cities", "b"),
    ("waste", "Which of these is an example of e-waste?",
     "An old mobile phone", "A banana peel", "A newspaper", "A glass jar", "a"),
    ("climate", "On which day is World Environment Day celebrated each year?",
     "22 March", "5 June", "22 April", "1 December", "b"),
    ("water", "What is rainwater harvesting?",
     "Burning rainwater", "Draining rainwater into the sea",
     "Collecting and storing rainwater for later use", "Making rain artificially", "c"),
    ("energy", "How do LED bulbs help the environment?",
     "They use less electricity", "They use more electricity",
     "They produce more heat", "They need no power at all", "a"),
    ("pollution", "Continuous loud honking causes which kind of pollution?",
     "Air pollution", "Water pollution", "Noise pollution", "Soil pollution", "c"),
    ("biodiversity", "Which animal is India's national animal and the focus of Project Tiger?",
     "Lion", "Tiger", "Elephant", "Leopard", "b"),
    ("waste", "Composting turns kitchen waste into what?",
     "Plastic", "Manure", "Metal", "Glass", "b"),
]

with app.app_context():
    db.create_all()
    added = 0
    for cat, q, a, b, c, d, correct in QUESTIONS:
        if not QuizQuestion.query.filter_by(question=q).first():
            db.session.add(QuizQuestion(
                category=cat, question=q,
                option_a=a, option_b=b, option_c=c, option_d=d,
                correct_option=correct,
            ))
            added += 1
    db.session.commit()
    print(f"Added {added} new questions. Total in database: {QuizQuestion.query.count()}")
