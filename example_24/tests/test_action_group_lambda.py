import pytest
import importlib.util
import json

# Load the Lambda function
spec = importlib.util.spec_from_file_location("action_group", "assets/lambda/action_group/action_group.py")
action_group = importlib.util.module_from_spec(spec)
spec.loader.exec_module(action_group)

@pytest.fixture
def lambda_context():
    class LambdaContext:
        def __init__(self):
            self.function_name = "test_function"
            self.memory_limit_in_mb = 128
            self.invoked_function_arn = "arn:aws:lambda:eu-west-1:809313241:function:test_function"
            self.aws_request_id = "52fdfc07-2182-154f-163f-5f0f9a621d72"

    return LambdaContext()

def test_get_current_temperature_berlin(lambda_context):
    event = {
        "actionGroup": "TemperatureActionGroup",
        "function": "get_current_temperature",
        "parameters": [{"name": "city", "value": "Berlin"}],
        "messageVersion": "1.0"
    }
    response = action_group.lambda_handler(event, lambda_context)
    assert response["response"]["functionResponse"]["responseBody"]["TEXT"]["body"] == "0°C"

def test_get_current_temperature_paris(lambda_context):
    event = {
        "actionGroup": "TemperatureActionGroup",
        "function": "get_current_temperature",
        "parameters": [{"name": "city", "value": "Paris"}],
        "messageVersion": "1.0"
    }
    response = action_group.lambda_handler(event, lambda_context)
    assert response["response"]["functionResponse"]["responseBody"]["TEXT"]["body"] == "25°C"

def test_get_tomorrows_temperature_berlin(lambda_context):
    event = {
        "actionGroup": "TemperatureActionGroup",
        "function": "get_tomorrows_temperature",
        "parameters": [{"name": "city", "value": "Berlin"}],
        "messageVersion": "1.0"
    }
    response = action_group.lambda_handler(event, lambda_context)
    assert response["response"]["functionResponse"]["responseBody"]["TEXT"]["body"] == "-10°C"

def test_get_tomorrows_temperature_paris(lambda_context):
    event = {
        "actionGroup": "TemperatureActionGroup",
        "function": "get_tomorrows_temperature",
        "parameters": [{"name": "city", "value": "Paris"}],
        "messageVersion": "1.0"
    }
    response = action_group.lambda_handler(event, lambda_context)
    assert response["response"]["functionResponse"]["responseBody"]["TEXT"]["body"] == "26°C"

def test_unknown_city(lambda_context):
    event = {
        "actionGroup": "TemperatureActionGroup",
        "function": "get_current_temperature",
        "parameters": [{"name": "city", "value": "London"}],
        "messageVersion": "1.0"
    }
    response = action_group.lambda_handler(event, lambda_context)
    assert response["response"]["functionResponse"]["responseBody"]["TEXT"]["body"] == "Unknown city"

def test_missing_city_parameter(lambda_context):
    event = {
        "actionGroup": "TemperatureActionGroup",
        "function": "get_current_temperature",
        "parameters": [],
        "messageVersion": "1.0"
    }
    response = action_group.lambda_handler(event, lambda_context)
    assert response["response"]["functionResponse"]["responseBody"]["TEXT"]["body"] == "Missing required parameter city"

def test_invalid_function(lambda_context):
    event = {
        "actionGroup": "TemperatureActionGroup",
        "function": "invalid_function",
        "parameters": [{"name": "city", "value": "Berlin"}],
        "messageVersion": "1.0"
    }
    response = action_group.lambda_handler(event, lambda_context)
    assert response["response"]["functionResponse"]["responseBody"]["TEXT"]["body"] == "Invalid function"

def test_response_structure(lambda_context):
    event = {
        "actionGroup": "TemperatureActionGroup",
        "function": "get_current_temperature",
        "parameters": [{"name": "city", "value": "Berlin"}],
        "messageVersion": "1.0"
    }
    response = action_group.lambda_handler(event, lambda_context)
    assert "response" in response
    assert "actionGroup" in response["response"]
    assert "function" in response["response"]
    assert "functionResponse" in response["response"]
    assert "responseBody" in response["response"]["functionResponse"]
    assert "TEXT" in response["response"]["functionResponse"]["responseBody"]
    assert "body" in response["response"]["functionResponse"]["responseBody"]["TEXT"]
