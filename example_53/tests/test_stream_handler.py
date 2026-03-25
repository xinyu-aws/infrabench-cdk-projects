
"""
Consolidated test file for the stream handler.
This file combines the functionality of conftest.py and test_stream_handler.py
to simplify testing setup and reduce file count.
"""

# Set environment variables before any imports
import os
os.environ['AGENT_SECRET_NAME'] = 'test-secret-name'

import json
import pytest
from unittest.mock import patch, MagicMock, call
import importlib

# Setup boto3 session mock
mock_session = MagicMock()
mock_secrets_client = MagicMock()
mock_session.client.return_value = mock_secrets_client
mock_secrets_client.get_secret_value.return_value = {
    'SecretString': json.dumps({
        'AGENT_ID': 'abc123xyz9',      # 10 chars max, alphanumeric
        'AGENT_ALIAS_ID': 'def456wxy8', # 10 chars max, alphanumeric
        'APPSYNC_API_ID': 'test-api-id',
        'APPSYNC_ENDPOINT': 'test-endpoint',
        'AWS_REGION': 'us-east-1'
    })
}

# Apply the patch globally before importing the module
session_patcher = patch('boto3.session.Session', return_value=mock_session)
session_patcher.start()

# Now import the module after environment setup
stream_handler = importlib.import_module("assets.lambda.functions.stream_handler.index")

# Clean up patchers after tests complete
def pytest_unconfigure(config):
    """Stop all global patches when pytest exits"""
    session_patcher.stop()

@pytest.fixture
def mock_bedrock_agent_runtime():
    with patch('assets.lambda.functions.stream_handler.index.bedrock_agent_runtime') as mock_client:
        mock_client.invoke_agent.return_value = {
            'completion': [
                {'chunk': {'bytes': b'<result>Test answer</result>'}},
                {'trace': {'trace': {'orchestrationTrace': {'rationale': {'text': 'Test rationale'}}}}}
            ]
        }
        yield mock_client.invoke_agent
@pytest.fixture
def mock_publish_to_appsync():
    with patch('assets.lambda.functions.stream_handler.index.publish_to_appsync') as mock_publish:
        yield mock_publish

@pytest.fixture
def spy_process_trace_step():
    with patch('assets.lambda.functions.stream_handler.index.process_trace_step', wraps=stream_handler.process_trace_step) as spy:
        yield spy

def test_lambda_handler_success(mock_bedrock_agent_runtime, mock_publish_to_appsync, spy_process_trace_step):
    event = {
        'sessionId': 'test-session',
        'question': 'Test question'
    }
    
    result = stream_handler._lambda_handler(event)
    
    # Verify the mock was called with the correct parameters
    mock_bedrock_agent_runtime.assert_called_once_with(
        agentId='abc123xyz9',
        agentAliasId='def456wxy8',
        sessionId='test-session',
        inputText='Test question',
        enableTrace=True
    )
    
    assert mock_bedrock_agent_runtime.call_count == 1
    # Verify process_trace_step was called
    assert spy_process_trace_step.call_count >= 2
    assert mock_publish_to_appsync.call_count >= 2

def test_lambda_handler_error(mock_bedrock_agent_runtime, mock_publish_to_appsync):
    mock_bedrock_agent_runtime.side_effect = Exception("Test error")
    
    event = {
        'sessionId': 'test-session',
        'question': 'Test question'
    }
    
    result = stream_handler._lambda_handler(event)
    
    assert mock_bedrock_agent_runtime.call_count == 1
    assert mock_publish_to_appsync.call_count >= 1

    args = mock_publish_to_appsync.call_args.args
    kwargs = mock_publish_to_appsync.call_args.kwargs
    
    # If called with positional args
    if args:
        session_id, content, status = args
        assert session_id == 'test-session'
        assert 'Test error' in content
        assert status == stream_handler.StreamStatus.ERROR
    # If called with keyword args
    else:
        assert kwargs['session_id'] == 'test-session'
        assert 'Test error' in kwargs['content']
        assert kwargs['status'] == stream_handler.StreamStatus.ERROR
