import requests
from flask_wtf import FlaskForm
from wtforms import StringField
from wtforms.validators import DataRequired
from flask import Flask, request, render_template, redirect, url_for, session
import sqlite3
import os
import deepl

app = Flask(__name__)
# IMPORTANT: Mettre debug=True pour voir les erreurs DeepL en console
app.config['SECRET_KEY'] = '1234567890'
app.debug = True

DEEPL_API_KEY = "29140f9a-c15f-4f73-8fb8-269947f07028:fx"
translator = deepl.Translator(DEEPL_API_KEY)


@app.route('/')
def index():
    return render_template('index.html')


# Supprime la base à chaque lancement (À enlever en prod)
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
    # Le score est défini comme (total_ingredients * 100) / tentatives.
    cur.execute('SELECT Nom, Score, Essais, Cocktail FROM Joueur ORDER BY Score DESC')
    joueurs = cur.fetchall()
    con.close()
    return render_template('creationJoueur.html', joueurs=joueurs)


class NameForm(FlaskForm):
    nom = StringField('Votre nom', validators=[DataRequired()])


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


# --- Routes de l'application ---

# --- Routes de l'application ---

@app.route('/form', methods=['GET', 'POST'])
def form():
    guess_form = GuessForm()
    name_form = NameForm()
    message = None

    if 'cocktail_name' not in session:
        initialize_game_session()

    # Variables de session
    all_ingredients = session['all_ingredients']
    found_ingredients = session['found_ingredients']
    missed_guesses = session['missed_guesses']
    attempts = session['attempts']
    cocktail_full_name = session.get('cocktail_full_name')
    cocktail_image_url = session.get('cocktail_image_url')
    game_over = session.get('game_over', False)

    # Si la partie est terminée et qu'on soumet le nom pour enregistrer le score
    if game_over and name_form.validate_on_submit():
        return save_score_and_redirect(name_form)

    # Logique du jeu principal (devinette)
    if not game_over and guess_form.validate_on_submit():
        input_text = guess_form.guess.data.strip().lower()
        session['attempts'] += 1

        # 0. Vérification de la longueur minimale
        if len(input_text) < 2:
            message = "❌ Veuillez entrer au moins deux lettres."
            session['attempts'] -= 1
            guess_form.guess.data = ''
            return render_template(
                'form.html', guess_form=guess_form, name_form=name_form, message=message,
                found_ingredients=found_ingredients, total_ingredients=len(all_ingredients),
                attempts=session['attempts'], cocktail_full_name=cocktail_full_name,
                cocktail_image_url=cocktail_image_url
            )

        # 1. Traduction de l'entrée utilisateur (FR -> EN-US)
        search_input = translate_text_safe(input_text, source_lang='FR', target_lang='EN-US').lower()

        # 2. Recherche de l'ingrédient
        matched_ingredient = None

        for ingredient_recipe in all_ingredients:
            # A. Test de correspondance exacte (meilleure)
            if search_input == ingredient_recipe:
                matched_ingredient = ingredient_recipe
                break

            # B. Test de mot entier
            if search_input in ingredient_recipe.split():
                matched_ingredient = ingredient_recipe
                break

            # C. Fallback sur l'entrée FR
            if input_text in ingredient_recipe.split():
                matched_ingredient = ingredient_recipe
                break

        # 3. Traitement du résultat
        if matched_ingredient:
            # CORRECTION : Traduction en FR pour affichage et stockage
            ingredient_display = matched_ingredient

            if ingredient_display.lower() not in [ing.lower() for ing in found_ingredients]:
                found_ingredients.append(ingredient_display)  # Stockage FR
                session['found_ingredients'] = found_ingredients

                # Vérification de la victoire (Ce bloc se déclenche immédiatement si c'est le dernier ingrédient)
                if len(found_ingredients) == len(all_ingredients):

                    # CALCUL DU SCORE
                    time_taken = os.times().elapsed - session['start_time']
                    score = calculate_score(attempts, time_taken)

                    session['game_over'] = True
                    session['final_score'] = score
                    session['final_time'] = round(time_taken, 2)

                    # Les final_ingredients sont déjà en FR dans found_ingredients
                    session['final_ingredients'] = found_ingredients

                    # Le message de victoire sera affiché dans le render_template juste après
                    message = f"🎉 Gagné ! Votre score est de **{score} points** en {session['final_time']} secondes et {attempts} essais. Entrez votre nom pour enregistrer votre performance !"
                else:
                    message = f"✅ Oui ! Le cocktail contient du **{ingredient_display}**."  # Affichage FR
            else:
                message = f"🤔 Vous avez déjà trouvé **{ingredient_display}**."  # Affichage FR
        else:
            message = f"❌ Ce n'est pas un ingrédient de la recette."
            if input_text not in [mg.lower() for mg in missed_guesses]:
                missed_guesses.append(input_text)
                session['missed_guesses'] = missed_guesses

        # Reset du champ
        guess_form.guess.data = ''

    # Rendu du template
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
        game_over=game_over,  # Ceci est maintenant True si la victoire vient d'être déclenchée
        final_score=session.get('final_score', 0),
        final_time=session.get('final_time', 0),
        final_ingredients=session.get('final_ingredients', [])
    )

def calculate_score(attempts, time_taken):
    """Calcule un score basé sur le temps et les essais."""
    # Score simple : 1000 / (tentatives + temps en secondes / 10)
    score = 1000 / (attempts + time_taken / 10)
    return round(score, 0)  # Retourne un entier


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