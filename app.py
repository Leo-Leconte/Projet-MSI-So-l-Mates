import requests
from flask import Flask, render_template


app = Flask(__name__)


@app.route('/')
def index():  # put application's code here
    return render_template('index.html')


@app.route('/cocktails')
def cocktails():  # put application's code here
    return render_template('cocktails.html')


if __name__ == '__main__':
    app.run()

#code de Léo
@app.route('/cocktails')
# Ma méthode permet d'afficher le nom d'un cocktail random !
def cocktails():
    url="https://www.thecocktaildb.com/api/json/v1/1/random.php"
    r=requests.get(url)
    print(r.text)
    return r.json()['drinks'][0]['strDrink']
