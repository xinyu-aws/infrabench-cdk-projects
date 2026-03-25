import json
import os
import uuid
import logging

import boto3

LOG = logging.getLogger()
LOG.setLevel(logging.INFO)

# requests examples:



def main(event, context):
    """
    Lambda handler for URL shortener service that handles both creation and redirection of short URLs.
    httpMethod will not be present in input
    Expected functionality:
    1. Create Short URL:
    - Input: 
        - event with queryStringParameters containing 'targetUrl'
        - requestContext with 'domainName' and 'path'
    - Process:
        - Generates ID using uuid.uuid4, take first 8-characters 
        - Stores mapping in DynamoDB with fields:
        - id: short URL identifier
        - target_url: original URL
    - Returns:
        - 200 status code
        - Body containing success message with created short URL (consequently unite https, domainName, path, id in one valid path)

    2. Redirect Short URL:
    - Input:
        - event with pathParameters containing 'proxy' (short URL ID)
    - Process:
        - Looks up short URL ID in DynamoDB
        - If found:
        - Returns 301 redirect to target URL
        - If not found:
        - Returns 400 with error message

    Returns:
        dict: API Gateway response object containing:
            - statusCode: 200/301/400
            - headers: Contains Location for redirects
            - body: Success/error message
    """
    LOG.info("EVENT: " + json.dumps(event))

    query_string_params = event["queryStringParameters"]
    if query_string_params is not None:
        target_url = query_string_params['targetUrl']
        if target_url is not None:
            return create_short_url(event)

    path_parameters = event['pathParameters']
    if path_parameters is not None:
        if path_parameters['proxy'] is not None:
            return read_short_url(event)

    return {
        'statusCode': 200,
        'body': 'usage: ?targetUrl=URL'
    }


def create_short_url(event):
    # Pull out the DynamoDB table name from environment
    table_name = os.environ.get('TABLE_NAME')

    # Parse targetUrl
    target_url = event["queryStringParameters"]['targetUrl']

    # Create a unique id (take first 8 chars)
    id = str(uuid.uuid4())[0:8]

    # Create item in DynamoDB
    dynamodb = boto3.resource('dynamodb')
    table = dynamodb.Table(table_name)
    table.put_item(Item={
        'id': id,
        'target_url': target_url
    })

    # Create the redirect URL
    url = "https://" \
        + event["requestContext"]["domainName"] \
        + event["requestContext"]["path"] \
        + id

    return {
        'statusCode': 200,
        'headers': {'Content-Type': 'text/plain'},
        'body': "Created URL: %s" % url
    }


def read_short_url(event):
    # Parse redirect ID from path
    id = event['pathParameters']['proxy']

    # Pull out the DynamoDB table name from the environment
    table_name = os.environ.get('TABLE_NAME')

    # Load redirect target from DynamoDB
    ddb = boto3.resource('dynamodb')
    table = ddb.Table(table_name)
    response = table.get_item(Key={'id': id})
    LOG.debug("RESPONSE: " + json.dumps(response))

    item = response.get('Item', None)
    if item is None:
        return {
            'statusCode': 400,
            'headers': {'Content-Type': 'text/plain'},
            'body': 'No redirect found for ' + id
        }

    # Respond with a redirect
    return {
        'statusCode': 301,
        'headers': {
            'Location': item.get('target_url')
        }
    }
