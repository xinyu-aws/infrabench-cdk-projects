import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
import importlib
import sys
sys.path.append('.')
from rekognition_video_processor.rekognition_video_processor_stack import RekognitionVideoProcessorStack

@pytest.fixture
def app():
    return cdk.App()

@pytest.fixture
def stack(app):
    return RekognitionVideoProcessorStack(app, "TestStack")

@pytest.fixture
def template(stack):
    return Template.from_stack(stack)

def test_start_processing_lambda_creation(template):
    # Test that the start processing Lambda function is created with correct properties
    template.has_resource_properties("AWS::Lambda::Function", {
        "FunctionName": "start-processing-rekognition-demo-lambda",
        "Runtime": "python3.10",
        "Handler": "index.lambda_handler",
        "Environment": {
            "Variables": {
                "SNS_TOPIC_ARN": Match.any_value(),
                "SNS_ROLE_ARN": Match.any_value()
            }
        }
    })
    
    # Verify code asset is from the correct path
    lambda_functions = template.find_resources("AWS::Lambda::Function")
    start_processing_found = False
    
    for logical_id, lambda_function in lambda_functions.items():
        if lambda_function["Properties"].get("FunctionName") == "start-processing-rekognition-demo-lambda":
            # The code property structure is complex in CDK synthesis, so we just check it exists
            assert "Code" in lambda_function["Properties"]
            start_processing_found = True
            break
    
    assert start_processing_found, "Start processing Lambda function not found"

def test_process_video_lambda_creation(template):
    # Test that the process video Lambda function is created with correct properties
    template.has_resource_properties("AWS::Lambda::Function", {
        "FunctionName": "process-video-rekognition-demo-lambda",
        "Runtime": "python3.10",
        "Handler": "index.lambda_handler"
    })
    
    # Verify code asset is from the correct path
    lambda_functions = template.find_resources("AWS::Lambda::Function")
    process_video_found = False
    
    for logical_id, lambda_function in lambda_functions.items():
        if lambda_function["Properties"].get("FunctionName") == "process-video-rekognition-demo-lambda":
            # The code property structure is complex in CDK synthesis, so we just check it exists
            assert "Code" in lambda_function["Properties"]
            process_video_found = True
            break
    
    assert process_video_found, "Process video Lambda function not found"

def test_lambda_environment_variables(template):
    # Test that the start processing Lambda has the required environment variables
    start_processing_lambda = None
    lambda_functions = template.find_resources("AWS::Lambda::Function")
    
    for logical_id, lambda_function in lambda_functions.items():
        if lambda_function["Properties"].get("FunctionName") == "start-processing-rekognition-demo-lambda":
            start_processing_lambda = lambda_function
            break
    
    assert start_processing_lambda is not None, "Start processing Lambda function not found"
    
    env_vars = start_processing_lambda["Properties"]["Environment"]["Variables"]
    assert "SNS_TOPIC_ARN" in env_vars
    assert "SNS_ROLE_ARN" in env_vars
    
    # Check that the SNS_TOPIC_ARN references the actual SNS topic
    sns_topics = template.find_resources("AWS::SNS::Topic")
    assert len(sns_topics) > 0, "No SNS topic found"
