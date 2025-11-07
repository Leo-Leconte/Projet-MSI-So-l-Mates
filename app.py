import requests
import json
from flask_wtf import FlaskForm
from wtforms import StringField
from wtforms.validators import DataRequired, none_of
from flask import Flask, request, render_template, redirect, url_for
import sqlite3
import os

app = Flask(__name__)
app.config['SECRET_KEY'] = '1234567890'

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
                      Essais INT NOT NULL DEFAULT 0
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
    cur.execute('SELECT Nom, Score, Essais FROM Joueur ORDER BY Score DESC')
    joueurs = cur.fetchall()
    con.close()
    return render_template('creationJoueur.html', joueurs=joueurs)

if __name__ == '__main__':
    app.run()


# code de Léo
@app.route('/cocktails')
# Ma méthode permet d'afficher le nom d'un cocktail random !
def get_cocktail():
    url = "https://www.thecocktaildb.com/api/json/v1/1/random.php"
    r = requests.get(url)
    print(r.text)
    return r.json()['drinks'][0]['strDrink']

#code de Max
class GuessForm(FlaskForm):
    guess = StringField('Devinez le Cocktail', validators=[DataRequired()])
@app.route('/form', methods=['GET', 'POST'])
#Le but de cette fonction est de gérer l'ajout d'un form pour gérer le jeu
def form():
    cocktail = get_cocktail().strip().lower()
    form = GuessForm()
    message = None
    if form.validate_on_submit():
        user_guess = form.guess.data.strip().lower()


