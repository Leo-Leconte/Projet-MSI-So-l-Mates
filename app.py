import requests
from flask import Flask

app = Flask(__name__)


@app.route('/')
def hello_world():  # put application's code here
    return 'Hello World!'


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
