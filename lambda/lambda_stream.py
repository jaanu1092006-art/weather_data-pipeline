import json
import boto3
import requests

# DynamoDB Resource
dynamodb = boto3.resource('dynamodb')
table = dynamodb.Table('apiweather')

# WeatherAPI Key
API_KEY = "https://api.open-meteo.com/v1/forecast"

def get_weather_data(city):
    api_url = f"https://api.open-meteo.com/v1/forecast{API_KEY}&q={city}"

    response = requests.get(api_url)

    if response.status_code != 200:
        raise Exception(response.text)

    return response.json()


def lambda_handler(event, context):

    city = "Kochi"

    weather = get_weather_data(city)

    item = {
        "id": city,
        "temperature": str(weather["current"]["temp_c"]),
        "humidity": str(weather["current"]["humidity"]),
        "weather": weather["current"]["condition"]["text"]
    }

    table.put_item(Item=item)

    return {
        "statusCode": 200,
        "body": json.dumps({
            "message": "Weather data stored in DynamoDB",
            "data": item
        })
    }

  
