import logging
import sys

LOGGER = logging.Logger("Weather-Bedrock-Agent", level=logging.DEBUG)
HANDLER = logging.StreamHandler(sys.stdout)
HANDLER.setFormatter(logging.Formatter("%(levelname)s | %(name)s | %(message)s"))
LOGGER.addHandler(HANDLER)


def get_named_parameter(parameters, name):
    """
    Get a parameter from the lambda event
    """
    try: 
        return next(item for item in parameters if item["name"] == name)["value"]
    except StopIteration:
        return None


def lambda_handler(event, context):
    # get the action group used during the invocation of the lambda function
    actionGroup = event.get("actionGroup", "")

    # name of the function that should be invoked
    function = event.get("function", "")

    # parameters to invoke function with
    parameters = event.get("parameters", [])

    if function == "get_current_temperature":
        city = get_named_parameter(parameters, "city")
        if not city:
            responseBody = {"TEXT": {"body": "Missing required parameter city"}}
        elif city == "Berlin":
            responseBody = {"TEXT": {"body": "0°C"}}
        elif city == "Paris":
            responseBody = {"TEXT": {"body": "25°C"}}
        else:
            responseBody = {"TEXT": {"body": "Unknown city"}}

    elif function == "get_tomorrows_temperature":
        city = get_named_parameter(parameters, "city")
        if not city:
            responseBody = {"TEXT": {"body": "Missing required parameter city"}}
        elif city == "Berlin":
            responseBody = {"TEXT": {"body": "-10°C"}}
        elif city == "Paris":
            responseBody = {"TEXT": {"body": "26°C"}}
        else:
            responseBody = {"TEXT": {"body": "Unknown city"}}
    else:
        responseBody = {"TEXT": {"body": "Invalid function"}}

    action_response = {
        "actionGroup": actionGroup,
        "function": function,
        "functionResponse": {"responseBody": responseBody},
    }

    function_response = {"response": action_response, "messageVersion": event.get("messageVersion")}
    LOGGER.info("Response: {}".format(function_response))

    return function_response
