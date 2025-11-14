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
    cur.execute('''CREATE TABLE IF NOT EXISTS Joueur (
                      id INTEGER PRIMARY KEY AUTOINCREMENT,
                      Nom TEXT NOT NULL,
                      Score INT NOT NULL DEFAULT 0,
                      Essais INT NOT NULL DEFAULT 0,
                      Cocktail TEXT NOT NULL
                   )''')
    con.commit()
    con.close()

create_table()

@app.route('/ajouter', methods=['POST'])
def ajouter_joueur():
    nom = request.form['nom']
    con = get_db_connection()
    cur = con.cursor()
    cur.execute('INSERT INTO Joueur (Nom) VALUES (?)', (nom,))
    con.commit()
    con.close()
    return redirect(url_for('afficher_scores'))

@app.route('/scores')
def afficher_scores():
    con = get_db_connection()
    cur = con.cursor()
    cur.execute('SELECT Nom, Score, Essais, Cocktail FROM Joueur ORDER BY Score DESC')
    joueurs = cur.fetchall()
    con.close()
    return render_template('creationJoueur.html', joueurs=joueurs)

# code de Léo
@app.route('/cocktails')
def cocktails():
    url = "https://www.thecocktaildb.com/api/json/v1/1/random.php"
    r = requests.get(url)
    return r.json()['drinks'][0]['strDrink']

#nahel , formulaire pour le nom a la fin d'une partie
class NameForm(FlaskForm):
    nom = StringField('Votre nom', validators=[DataRequired()])

#code de Max
class GuessForm(FlaskForm):
    guess = StringField('Entrez un ingrédient ou devinez le Cocktail', validators=[DataRequired()])


# Fontion qui sert à extraire les ingrédients du cocktail
def extract_ingredients(cocktail_data):
    if not isinstance(cocktail_data, dict):
        return set()

    ingredients_set = set()
    for i in range(1, 16):
        ingredient = cocktail_data.get(f'strIngredient{i}')
        if ingredient:
            ingredients_set.add(ingredient.strip().lower())
    return ingredients_set

# Assurez-vous d'avoir bien importé deepl et défini DEEPL_API_KEY et translator
# DEEPL_API_KEY = "..."
# translator = deepl.Translator(DEEPL_API_KEY)
def translate_text_safe(text: str, source_lang: str, target_lang: str) -> str:
    """
    Tente de traduire un texte en utilisant DeepL.
    Retourne le texte original en cas d'échec ou de quota dépassé.
    """
    if not text:
        return ""

    # Normalise la langue source pour DeepL si c'est EN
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
        # Affichage de l'erreur seulement si le mode debug est activé
        if app.debug:
            print(f"Erreur de traduction ({source_lang}->{target_lang}): {e}. Fallback utilisé.")
        return text  # Utilise le texte original en cas d'échec

def initialize_game_session():
    """Récupère un cocktail aléatoire, l'initialise et le stocke en session."""
    url = "https://www.thecocktaildb.com/api/json/v1/1/random.php"
    cocktail_data = None

    # Boucle pour s'assurer qu'on reçoit des données valides
    while not cocktail_data:
        cocktail_data = requests.get(url).json().get('drinks', [None])[0]

    all_ingredients_set = extract_ingredients(cocktail_data)
    cocktail_name_en = cocktail_data['strDrink'].strip()

    # Traduire le nom du cocktail en français pour l'affichage initial
    translated_cocktail_name = translate_text_safe(
        cocktail_name_en,
        source_lang="EN",
        target_lang="FR"
    )

    session['cocktail_name'] = cocktail_name_en.lower()  # Nom anglais en minuscule pour la comparaison
    session['cocktail_full_name'] = translated_cocktail_name  # Nom français pour l'affichage
    session['cocktail_image_url'] = cocktail_data.get('strDrinkThumb') or None

    session['all_ingredients'] = list(all_ingredients_set)
    session['found_ingredients'] = []
    session['missed_guesses'] = []
    session['attempts'] = 0

#Le but de cette fonction est de gérer l'ajout d'un form pour gérer le jeu
@app.route('/form', methods=['GET', 'POST'])
def form():
    guess_form = GuessForm()
    name_form = NameForm()
    message = None

    if 'cocktail_name' not in session:
        url = "https://www.thecocktaildb.com/api/json/v1/1/random.php"
        cocktail_data = requests.get(url).json().get('drinks', [None])[0]

        while not cocktail_data:
            cocktail_data = requests.get(url).json().get('drinks', [None])[0]

        all_ingredients_set = extract_ingredients(cocktail_data)

        # Correction : Stocker le nom complet pour l'affichage final
        session['cocktail_name'] = cocktail_data['strDrink'].strip().lower()
        session['cocktail_full_name'] = cocktail_data['strDrink'].strip()
        session['cocktail_image_url'] = cocktail_data.get('strDrinkThumb') or None

        session['all_ingredients'] = list(all_ingredients_set)
        session['found_ingredients'] = []
        session['missed_guesses'] = []
        session['attempts'] = 0

    cocktail_name = session['cocktail_name']
    all_ingredients = session['all_ingredients']
    found_ingredients = session['found_ingredients']
    missed_guesses = session['missed_guesses']
    attempts = session['attempts']
    cocktail_full_name = session.get('cocktail_full_name')
    cocktail_image_url = session.get('cocktail_image_url')

    if form.validate_on_submit():
        user_input = form.guess.data.strip().lower()
        session['attempts'] += 1

        # 1. Traduction de l'entrée utilisateur (FR -> EN) pour la recherche
        # Utilisation de EN-US comme cible pour être le plus proche des noms de l'API TheCocktailDB
        search_input = translate_text_safe(input_text, source_lang='FR', target_lang='EN-US').lower()

        # 2. Recherche de l'ingrédient
        matched_ingredient = None
        for ingredient_recipe in all_ingredients:
            if search_input in ingredient_recipe or input_text in ingredient_recipe:
                # Ajout de input_text pour un fallback immédiat si la traduction échoue
                matched_ingredient = ingredient_recipe
                break

        if matched_ingredient:
            # L'ingrédient trouvé (Anglais) est traduit en Français pour l'affichage
            ingredient_to_display_en = matched_ingredient.title()
            ingredient_formatted = translate_text_safe(ingredient_to_display_en, source_lang='EN', target_lang='FR')

            # Vérification de doublons (en comparant les minuscules)
            if ingredient_formatted.lower() not in [ing.lower() for ing in found_ingredients]:
                found_ingredients.append(ingredient_formatted)
                session['found_ingredients'] = found_ingredients

                if len(found_ingredients) == len(all_ingredients):
                    message = f"🎉 Gagné ! Vous avez trouvé tous les ingrédients en {attempts} essais ! C'était le {cocktail_full_name}."
                    # Récupère les noms anglais pour l'affichage final (si besoin)
                    final_ingredients = [translate_text_safe(ing, source_lang='FR', target_lang='EN') for ing in
                                         found_ingredients]
                    session.clear()

                    return render_template('form.html', form=form, message=message, game_over=True,
                                           final_ingredients=final_ingredients,
                                           cocktail_full_name=cocktail_full_name,
                                           cocktail_image_url=cocktail_image_url)

                message = f"✅ Oui ! Le cocktail contient du **{ingredient_formatted}** (vous avez trouvé '{input_text}' qui est dans la recette)."

            else:
                message = f"🤔 Vous avez déjà trouvé le **{ingredient_formatted}**."

        else:
            message = f"❌ Ce n'est pas un ingrédient de la recette."
            if input_text not in missed_guesses:
                missed_guesses.append(input_text)
                session['missed_guesses'] = missed_guesses

        if len(found_ingredients) == len(all_ingredients):
            session['score'] = len(found_ingredients)
            session['attempts'] = attempts
            session['final_ingredients'] = found_ingredients
            session['game_over'] = True
            message = f"🎉 Vous avez trouvé tous les ingrédients !"

        guess_form.guess.data = ''

    return render_template('form.html',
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
                           final_ingredients=session.get('final_ingredients', []))


@app.route('/fin', methods=['GET', 'POST'])
def fin():
    form = NameForm()

    if 'cocktail_full_name' not in session:
        return redirect(url_for('form'))

    if form.validate_on_submit():
        nom = form.nom.data
        score = session.get('score', 0)
        essais = session.get('attempts', 0)
        cocktail = session.get('cocktail_full_name', "Inconnu")


        con = get_db_connection()
        cur = con.cursor()
        cur.execute(
            "INSERT INTO Joueur (Nom, Score, Essais, Cocktail) VALUES (?, ?, ?, ?)",
            (nom, score, essais, cocktail)
        )
        con.commit()
        con.close()

        session.clear()
        return redirect(url_for('afficher_scores'))  # page de résultats

    return render_template('fin.html', form=form)
@app.route('/abandon')
def abandon_game():
    session.clear()
    return redirect(url_for('form'))


if __name__ == '__main__':
    app.run()