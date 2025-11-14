import time

import requests
from flask_wtf import FlaskForm
from wtforms import StringField
from wtforms.validators import DataRequired
from flask import Flask, request, render_template, redirect, url_for, session
import sqlite3
import os
import deepl

app = Flask(__name__)
app.config['SECRET_KEY'] = '1234567890'
app.debug = True

DEEPL_API_KEY = "29140f9a-c15f-4f73-8fb8-269947f07028:fx"
translator = deepl.Translator(DEEPL_API_KEY)

@app.route('/')
def index():  # put application's code here
    return render_template('index.html')

# Supprime la base à chaque lancement
if os.path.exists('data.db'):
    os.remove('data.db')

def get_db_connection():
    return sqlite3.connect('data.db', check_same_thread=False)

# Crée la table automatiquement
def create_table():
    con = get_db_connection()
    cur = con.cursor()
    cur.execute('''CREATE TABLE IF NOT EXISTS Joueur
                   (
                       id
                       INTEGER
                       PRIMARY
                       KEY
                       AUTOINCREMENT,
                       Nom
                       TEXT
                       NOT
                       NULL,
                       Score
                       INT
                       NOT
                       NULL
                       DEFAULT
                       0,
                       Essais
                       INT
                       NOT
                       NULL
                       DEFAULT
                       0,
                       Cocktail
                       TEXT
                       NOT
                       NULL
                   )''')
    con.commit()
    con.close()

create_table()


@app.route('/scores')
def afficher_scores():
    con = get_db_connection()
    cur = con.cursor()
    cur.execute('SELECT Nom, Score, Essais, Cocktail FROM Joueur ORDER BY Score DESC')
    joueurs = cur.fetchall()
    con.close()
    return render_template('creationJoueur.html', joueurs=joueurs)


class NameForm(FlaskForm):
    nom = StringField('Votre nom', validators=[DataRequired()])

#code de Max
class GuessForm(FlaskForm):
    guess = StringField('Entrez un ingrédient ou devinez le Cocktail', validators=[DataRequired()])


# --- Fonctions utilitaires ---

def extract_ingredients(cocktail_data):
    if not isinstance(cocktail_data, dict):
        return set()
    ingredients_set = set()
    for i in range(1, 16):
        ingredient = cocktail_data.get(f'strIngredient{i}')
        if ingredient:
            ingredients_set.add(ingredient.strip().lower())
    return ingredients_set


def translate_text_safe(text: str, source_lang: str, target_lang: str) -> str:
    if not text:
        return ""

    if source_lang.upper().startswith('EN'):
        source_lang = 'EN'
    try:
        result = translator.translate_text(
            text,
            source_lang=source_lang,
            target_lang=target_lang
        )
        return result.text.strip()
    except Exception as e:
        if app.debug:
            print(f"Erreur de traduction ({source_lang}->{target_lang}): {e}. Fallback utilisé.")
        return text


def initialize_game_session():
    url = "https://www.thecocktaildb.com/api/json/v1/1/random.php"
    cocktail_data = None
    while not cocktail_data:
        cocktail_data = requests.get(url).json().get('drinks', [None])[0]

    all_ingredients_set = extract_ingredients(cocktail_data)
    cocktail_name_en = cocktail_data['strDrink'].strip()

    session['cocktail_name'] = cocktail_name_en.lower()  # Nom anglais en minuscule pour la comparaison
    session['cocktail_full_name'] = cocktail_name_en
    session['cocktail_image_url'] = cocktail_data.get('strDrinkThumb') or None
    session['cocktail_name_en'] = cocktail_name_en  # Nom anglais original (pour l'enregistrement)

    session['all_ingredients'] = list(all_ingredients_set)
    session['found_ingredients'] = []
    session['missed_guesses'] = []
    session['attempts'] = 0
    session['game_over'] = False
    session['final_score'] = 0
    session['start_time'] = os.times().elapsed  # Stocker le temps de début

    session['start_time'] = time.time()

# --- Routes de l'application ---

# --- Routes de l'application ---

@app.route('/form', methods=['GET', 'POST'])
def form():
    guess_form = GuessForm()
    name_form = NameForm()
    message = None

    if 'cocktail_name' not in session:
        initialize_game_session()

    all_ingredients = session['all_ingredients']
    found_ingredients = session['found_ingredients']
    missed_guesses = session['missed_guesses']
    attempts = session['attempts']
    start_time = session.get('start_time', time.time())
    elapsed_time = int(time.time() - start_time)
    session['elapsed'] = elapsed_time

    cocktail_full_name = session.get('cocktail_full_name')
    cocktail_image_url = session.get('cocktail_image_url')

    # --- Vérification victoire dès le GET ---
    if len(found_ingredients) == len(all_ingredients) and not session.get('game_over', False):
        # Calculer score si besoin
        time_taken = os.times().elapsed - session.get('start_time', 0)
        score = calculate_score(time_taken)
        session['game_over'] = True
        session['final_score'] = score
        session['final_time'] = round(time_taken, 2)
        session['final_ingredients'] = found_ingredients
        message = f"🎉 Gagné ! Votre score est de {score} points en {session['final_time']} secondes et {attempts} essais. Entrez votre nom pour enregistrer votre performance !"

    # --- Soumission POST ---
    if not session.get('game_over', False) and guess_form.validate_on_submit():
        input_text = guess_form.guess.data.strip().lower()
        session['attempts'] += 1
        attempts = session['attempts']

        # Vérification longueur minimale
        if len(input_text) < 2:
            message = "❌ Veuillez entrer au moins deux lettres."
            session['attempts'] -= 1
        else:
            # Traduction FR -> EN
            search_input = translate_text_safe(input_text, source_lang='FR', target_lang='EN-GB').lower()

            matched_ingredient = None
            for ingredient in all_ingredients:
                if search_input == ingredient or search_input in ingredient.split() or input_text in ingredient.split():
                    matched_ingredient = ingredient
                    break

            if matched_ingredient:
                ingredient_display = matched_ingredient
                if ingredient_display.lower() not in [ing.lower() for ing in found_ingredients]:
                    found_ingredients.append(ingredient_display)
                    session['found_ingredients'] = found_ingredients
                    message = f"✅ Oui ! Le cocktail contient {ingredient_display}."
                else:
                    message = f"🤔 Vous avez déjà trouvé {ingredient_display}."
            else:
                message = f"❌ Ce n'est pas un ingrédient de la recette."
                if input_text not in [mg.lower() for mg in missed_guesses]:
                    missed_guesses.append(input_text)
                    session['missed_guesses'] = missed_guesses

        # Vérification victoire après ce POST
        if len(found_ingredients) == len(all_ingredients):
            time_taken = os.times().elapsed - session.get('start_time', 0)
            score = calculate_score(time_taken)
            session['game_over'] = True
            session['final_score'] = score
            session['final_time'] = round(time_taken, 2)
            session['final_ingredients'] = found_ingredients
            message = f"🎉 Gagné ! Votre score est de {score} points en {session['final_time']} secondes et {attempts} essais. Entrez votre nom pour enregistrer votre performance !"

        guess_form.guess.data = ''

    # --- Enregistrement du nom si game_over ---
    if session.get('game_over', False) and name_form.validate_on_submit():
        return save_score_and_redirect(name_form)

    return render_template(
        'form.html',
        guess_form=guess_form,
        name_form=name_form,
        message=message,
        found_ingredients=found_ingredients,
        total_ingredients=len(all_ingredients),
        attempts=attempts,
        cocktail_full_name=cocktail_full_name,
        cocktail_image_url=cocktail_image_url,
        game_over=session.get('game_over', False),
        score=session.get('score', 0),
        elapsed_time=session.get('elapsed', 0),
        final_score=session.get('final_score', 0),
        final_time=session.get('final_time', 0),
        final_ingredients=session.get('final_ingredients', [])
    )

def calculate_score(time_taken):
    """
    Calcule le score uniquement selon le temps :
    - <30s : 3 points
    - 30-90s : 2 points
    - 90-180s : 1 point
    - >180s : 0 point
    """
    if time_taken < 30:
        return 3
    elif time_taken < 90:
        return 2
    elif time_taken < 180:
        return 1
    else:
        return 0


def save_score_and_redirect(name_form):
    """Enregistre le score dans la BDD et redirige."""
    nom = name_form.nom.data
    score = session.get('final_score', 0)
    essais = session.get('attempts', 0)
    cocktail = session.get('cocktail_name_en', "Inconnu")  # Nom anglais pour la BDD (cohérence)

    con = get_db_connection()
    cur = con.cursor()
    cur.execute(
        "INSERT INTO Joueur (Nom, Score, Essais, Cocktail) VALUES (?, ?, ?, ?)",
        (nom, score, essais, cocktail)
    )
    con.commit()
    con.close()

    session.clear()
    return redirect(url_for('afficher_scores'))


@app.route('/abandon')
def abandon_game():
    session.clear()
    return redirect(url_for('form'))

if __name__ == '__main__':
    # Définissez debug=True ici pour voir les erreurs DeepL de traduction
    app.run(debug=True)
