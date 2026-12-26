"""Sports games for SportsHub. Pure Python, no Telegram code, no network."""
import random
import re
import unicodedata
from collections import OrderedDict

# ---------------------------------------------------------------- trivia
# category -> (label, [(question, [options], index of correct option)])
TRIVIA = OrderedDict([
    ("football", ("⚽ Football", [
        ("Which country won the first FIFA World Cup in 1930?", ["Brazil", "Uruguay", "Italy", "Argentina"], 1),
        ("Who is the all-time top scorer in men's World Cup history?", ["Ronaldo Nazário", "Miroslav Klose", "Gerd Müller", "Pelé"], 1),
        ("Which club has won the most European Cup / Champions League titles?", ["AC Milan", "Liverpool", "Real Madrid", "Bayern Munich"], 2),
        ("Which country won the 2022 FIFA World Cup?", ["France", "Argentina", "Croatia", "Brazil"], 1),
        ("What is the name of FC Barcelona's home stadium?", ["Camp Nou", "San Siro", "Mestalla", "Bernabéu"], 0),
        ("Which English club went unbeaten through the whole 2003-04 Premier League season?", ["Chelsea", "Manchester United", "Arsenal", "Liverpool"], 2),
        ("Who has won the most Ballon d'Or awards?", ["Cristiano Ronaldo", "Lionel Messi", "Michel Platini", "Johan Cruyff"], 1),
        ("How many players does each team have on the pitch in football?", ["9", "10", "11", "12"], 2),
    ])),
    ("usa", ("🏀 Basketball & US sports", [
        ("Which team did Michael Jordan win six NBA titles with?", ["Los Angeles Lakers", "Chicago Bulls", "Boston Celtics", "Detroit Pistons"], 1),
        ("Who is the NBA's all-time leading scorer?", ["Michael Jordan", "Kobe Bryant", "LeBron James", "Wilt Chamberlain"], 2),
        ("How many points is a shot from behind the three-point line worth in basketball?", ["2", "3", "4", "5"], 1),
        ("How many points is a touchdown worth in American football?", ["3", "6", "7", "10"], 1),
        ("How many innings are there in a standard baseball game?", ["7", "8", "9", "10"], 2),
        ("The Super Bowl is the championship game of which league?", ["NBA", "NHL", "MLB", "NFL"], 3),
        ("How many players per team are on the ice in ice hockey, including the goalie?", ["5", "6", "7", "8"], 1),
        ("Which NBA team did Kobe Bryant play for during his entire career?", ["Chicago Bulls", "Miami Heat", "Los Angeles Lakers", "Houston Rockets"], 2),
    ])),
    ("olympics", ("🏅 Olympics & athletics", [
        ("Where were the first modern Olympic Games held in 1896?", ["Paris", "London", "Athens", "Rome"], 2),
        ("How long is a marathon?", ["26.2 miles (42.195 km)", "20 miles (32 km)", "30 km", "50 km"], 0),
        ("Who holds the men's 100 metres world record of 9.58 seconds?", ["Carl Lewis", "Usain Bolt", "Justin Gatlin", "Tyson Gay"], 1),
        ("How many rings are on the Olympic flag?", ["4", "5", "6", "7"], 1),
        ("Which city hosted the 2016 Summer Olympics?", ["London", "Beijing", "Rio de Janeiro", "Tokyo"], 2),
        ("In which sport is the Tour de France contested?", ["Running", "Swimming", "Cycling", "Rowing"], 2),
        ("How often are the Summer Olympics normally held?", ["Every year", "Every 2 years", "Every 4 years", "Every 5 years"], 2),
        ("Which country hosted the Summer Olympics postponed from 2020 to 2021?", ["China", "Japan", "South Korea", "Australia"], 1),
    ])),
    ("more", ("🎾 Tennis, golf & more", [
        ("Which Grand Slam tennis tournament is played on clay?", ["Wimbledon", "US Open", "Australian Open", "French Open"], 3),
        ("How many Grand Slam tournaments are there in a tennis season?", ["3", "4", "5", "6"], 1),
        ("In golf, what is a score of one stroke under par on a hole called?", ["Eagle", "Birdie", "Bogey", "Albatross"], 1),
        ("Which sport uses a shuttlecock?", ["Tennis", "Squash", "Badminton", "Table tennis"], 2),
        ("How many players are in a cricket team on the field?", ["9", "10", "11", "12"], 2),
        ("In which sport do players score a 'try'?", ["Rugby", "Hockey", "Handball", "Water polo"], 0),
        ("The Masters tournament is held in which sport?", ["Tennis", "Golf", "Snooker", "Darts"], 1),
        ("How many rounds are in a standard men's world title boxing fight?", ["8", "10", "12", "15"], 2),
    ])),
])
TRIVIA_ROUNDS = 5


def new_trivia(category):
    if category == "mixed":
        pool = [q for _, qs in TRIVIA.values() for q in qs]
        label = "🎲 Mixed"
    else:
        label, pool = TRIVIA[category]
    questions = []
    for text, options, correct in random.sample(pool, min(TRIVIA_ROUNDS, len(pool))):
        order = list(range(len(options)))
        random.shuffle(order)
        questions.append({"q": text, "opts": [options[i] for i in order], "answer": order.index(correct)})
    return {"label": label, "qs": questions, "i": 0, "score": 0, "answered": False}


def trivia_verdict(score, total):
    if score == total:
        return "🏆 Perfect score - a true sports expert!"
    if score >= total - 1:
        return "🔥 Excellent!"
    if score >= total // 2 + 1:
        return "👏 Nice work!"
    return "💪 Keep practising - try again!"


# ---------------------------------------------------------------- guess the athlete
# (name, accepted answers, sport, clues from hardest to easiest)
ATHLETES = [
    ("Lionel Messi", ["messi", "lionel messi", "leo messi"], "Football", [
        "I was born in Rosario, Argentina, and joined a Spanish club's academy as a young teenager.",
        "I have won a record eight Ballon d'Or awards and famously wore number 10 at Barcelona.",
        "I finally lifted the World Cup with my country in 2022."]),
    ("Cristiano Ronaldo", ["ronaldo", "cristiano ronaldo", "cristiano", "cr7"], "Football", [
        "I was born on the island of Madeira in Portugal.",
        "I have played for Sporting, Manchester United, Real Madrid and Juventus.",
        "I am known for the number 7 and the 'Siuuu' celebration."]),
    ("Michael Jordan", ["jordan", "michael jordan", "mj"], "Basketball", [
        "I went to college in North Carolina and was drafted in 1984.",
        "I won six NBA titles and six Finals MVP awards with one team.",
        "I wore number 23 for the Chicago Bulls and starred in Space Jam."]),
    ("LeBron James", ["lebron", "lebron james", "king james"], "Basketball", [
        "I was born in Akron, Ohio, and went straight from high school to the NBA.",
        "I have won NBA titles with the Miami Heat, Cleveland Cavaliers and Los Angeles Lakers.",
        "I became the NBA's all-time leading scorer in 2023."]),
    ("Usain Bolt", ["bolt", "usain bolt"], "Athletics", [
        "I am from Jamaica and I am a sprinter.",
        "I won the 100 m and 200 m at three Olympic Games in a row.",
        "My world records of 9.58 s and 19.19 s still stand."]),
    ("Serena Williams", ["serena", "serena williams"], "Tennis", [
        "I learned to play tennis on the public courts of Compton, California.",
        "I won 23 Grand Slam singles titles, the most in the Open Era.",
        "My sister Venus is also a tennis champion."]),
    ("Roger Federer", ["federer", "roger federer"], "Tennis", [
        "I am from Basel, Switzerland.",
        "I won 20 Grand Slam singles titles, including eight at Wimbledon.",
        "I retired from professional tennis in 2022."]),
    ("Tiger Woods", ["tiger", "tiger woods", "woods"], "Golf", [
        "I was born in Cypress, California, and started playing golf as a toddler.",
        "I have won 15 major championships.",
        "I won the Masters in 2019 in a famous comeback."]),
    ("Lewis Hamilton", ["hamilton", "lewis hamilton", "lewis"], "Formula 1", [
        "I was born in Stevenage, England.",
        "I won my first world title with McLaren in 2008 and later raced for Mercedes and Ferrari.",
        "I have won seven Formula 1 world championships."]),
    ("Muhammad Ali", ["ali", "muhammad ali", "cassius clay"], "Boxing", [
        "I was born in Louisville, Kentucky, and won Olympic gold in 1960.",
        "I was born Cassius Clay.",
        "I said I would 'float like a butterfly, sting like a bee'."]),
    ("Michael Phelps", ["phelps", "michael phelps"], "Swimming", [
        "I was born in Baltimore, Maryland.",
        "I am a swimmer who competed at five Olympic Games.",
        "I won 23 Olympic gold medals, more than anyone in history."]),
    ("Simone Biles", ["biles", "simone biles", "simone"], "Gymnastics", [
        "I was born in Columbus, Ohio, and grew up in Texas.",
        "I won four gold medals at the 2016 Rio Olympics.",
        "I am one of the most decorated gymnasts of all time."]),
    ("Diego Maradona", ["maradona", "diego maradona", "diego armando maradona"], "Football", [
        "I was born in Buenos Aires and starred for Boca Juniors.",
        "I led Napoli to their first Serie A titles.",
        "I scored the 'Hand of God' goal and the 'Goal of the Century' in 1986."]),
]


def normalize(text):
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9 ]+", "", " ".join(text.split()))


def new_athlete():
    return {"a": random.choice(ATHLETES), "shown": 1}


def athlete_check(game, guess):
    return normalize(guess) in {normalize(a) for a in game["a"][1]}


# ---------------------------------------------------------------- penalty shootout
PK_ROUNDS = 5
PK_DIRS = OrderedDict([("l", "⬅️ Left"), ("c", "⬆️ Centre"), ("r", "➡️ Right")])


def new_penalties():
    return {"round": 0, "score": 0, "over": False}


def penalty_kick(game, direction, rng=random):
    """You shoot, the keeper dives. Returns (outcome, keeper_direction)."""
    keeper = rng.choice(list(PK_DIRS))
    if rng.random() < 0.08:
        outcome = "wide"
    elif keeper == direction:
        outcome = "saved"
    else:
        outcome = "goal"
    game["round"] += 1
    if outcome == "goal":
        game["score"] += 1
    game["over"] = game["round"] >= PK_ROUNDS
    return outcome, keeper


def penalty_verdict(score):
    if score == PK_ROUNDS:
        return "🏆 Perfect - 5 from 5!"
    if score >= 4:
        return "🔥 Clinical finishing!"
    if score >= 3:
        return "👏 Solid shootout!"
    return "💪 Keep practising those spot kicks!"


# ---------------------------------------------------------------- hangman
HANG_WORDS = OrderedDict([
    ("sports", ["football", "basketball", "tennis", "swimming", "cricket", "volleyball", "marathon", "badminton",
                "rugby", "gymnastics", "athletics", "baseball", "hockey", "boxing", "cycling", "handball"]),
    ("equipment", ["racket", "helmet", "goalpost", "skateboard", "bicycle", "trophy", "whistle", "stopwatch",
                   "trampoline", "javelin", "gloves", "goggles"]),
    ("terms", ["offside", "penalty", "dribble", "touchdown", "goalkeeper", "tournament", "champion", "medal",
               "substitute", "stadium", "referee", "tiebreak", "hattrick", "marathon"]),
])
MAX_WRONG = 6
HANG_ART = [
    "  +---+\n  |   |\n      |\n      |\n      |\n      |\n=========",
    "  +---+\n  |   |\n  O   |\n      |\n      |\n      |\n=========",
    "  +---+\n  |   |\n  O   |\n  |   |\n      |\n      |\n=========",
    "  +---+\n  |   |\n  O   |\n /|   |\n      |\n      |\n=========",
    "  +---+\n  |   |\n  O   |\n /|\\  |\n      |\n      |\n=========",
    "  +---+\n  |   |\n  O   |\n /|\\  |\n /    |\n      |\n=========",
    "  +---+\n  |   |\n  O   |\n /|\\  |\n / \\  |\n      |\n=========",
]


def new_hangman():
    cat = random.choice(list(HANG_WORDS))
    return {"word": random.choice(HANG_WORDS[cat]), "cat": cat, "guessed": set(), "wrong": 0}


def hangman_guess(game, letter):
    if letter in game["guessed"]:
        return "repeat"
    game["guessed"].add(letter)
    if letter in game["word"]:
        return "hit"
    game["wrong"] += 1
    return "miss"


def hangman_masked(game, reveal=False):
    return " ".join(c.upper() if (reveal or c in game["guessed"]) else "_" for c in game["word"])


def hangman_status(game):
    if all(c in game["guessed"] for c in game["word"]):
        return "won"
    return "lost" if game["wrong"] >= MAX_WRONG else "playing"
