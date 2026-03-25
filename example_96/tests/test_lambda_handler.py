import pytest
from unittest.mock import MagicMock, patch
import json
import importlib.util
import os
import sys

# Add the lambda directory to the Python path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'lambda')))

# Use importlib to import the handler module
spec = importlib.util.spec_from_file_location("handler", "lambda/handler.py")
handler = importlib.util.module_from_spec(spec)
spec.loader.exec_module(handler)

@pytest.fixture
def mock_dynamodb():
    with patch('boto3.resource') as mock_resource:
        mock_table = MagicMock()
        mock_resource.return_value.Table.return_value = mock_table
        yield mock_table

@pytest.fixture
def mock_uuid():
    with patch('uuid.uuid4') as mock_uuid:
        mock_uuid.return_value = "12345678-1234-5678-1234-567812345678"
        yield mock_uuid

def test_create_short_url(mock_dynamodb, mock_uuid, monkeypatch):
    monkeypatch.setenv('TABLE_NAME', 'test-table')
    event = {
        "queryStringParameters": {"targetUrl": "https://example.com"},
        "requestContext": {
            "domainName": "api.test.com",
            "path": "/prod/"
        }
    }
    context = {}
    
    response = handler.main(event, context)
    
    assert response['statusCode'] == 200
    assert "https://api.test.com/prod/12345678" in response['body']
    mock_dynamodb.put_item.assert_called_once_with(
        Item={'id': '12345678', 'target_url': 'https://example.com'}
    )

def test_read_short_url(mock_dynamodb, monkeypatch):
    monkeypatch.setenv('TABLE_NAME', 'test-table')
    mock_dynamodb.get_item.return_value = {
        'Item': {'target_url': 'https://example.com'}
    }
    event = {
        "queryStringParameters": None,
        "pathParameters": {"proxy": "12345678"}
    }
    context = {}
    
    response = handler.main(event, context)
    
    assert response['statusCode'] == 301
    assert response['headers']['Location'] == 'https://example.com'
    mock_dynamodb.get_item.assert_called_once_with(Key={'id': '12345678'})

def test_read_short_url_not_found(mock_dynamodb, monkeypatch):
    monkeypatch.setenv('TABLE_NAME', 'test-table')
    mock_dynamodb.get_item.return_value = {}
    event = {
        "queryStringParameters": None,
        "pathParameters": {"proxy": "12345678"}
    }
    context = {}
    
    response = handler.main(event, context)
    
    assert response['statusCode'] == 400
    assert "No redirect found for 12345678" in response['body']

