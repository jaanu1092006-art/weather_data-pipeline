import json
import urllib.request
import boto3

dynamodb = boto3.resource('dynamodb')
table = dynamodb.Table('apiweather')

API_KEY = "5697ec19602169d27edbcbb5393a872a"
CITY = "Kochi"

def lambda_handler(event, context):
    url = f"https://api.openweathermap.org/data/2.5/weather?q={CITY}&appid={API_KEY}&units=metric"

    with urllib.request.urlopen(url) as response:
        data = json.loads(response.read().decode("utf-8"))

    item = {
        "id": CITY,
        "temperature": str(data["main"]["temp"]),
        "humidity": str(data["main"]["humidity"]),
        "weather": data["weather"][0]["main"]
    }

    table.put_item(Item=item)

    return {
        "statusCode": 200,
        "body": json.dumps("Weather data saved successfully")
    }