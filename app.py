import requests
from flask import Flask, render_template
import json
from flask_wtf import FlaskForm
from wtforms import StringField
from wtforms.validators import DataRequired, none_of

app = Flask(__name__)
app.config['SECRET_KEY'] = '1234567890'

@app.route('/')
def index():  # put application's code here
    return render_template('index.html')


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


