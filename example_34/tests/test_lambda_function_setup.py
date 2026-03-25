import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
from ctcwl_oss.ctcwl_oss_stack import CtcwlOssStack
import json

@pytest.fixture
def app():
    return cdk.App()

@pytest.fixture
def stack(app):
    return CtcwlOssStack(app, "TestStack")

@pytest.fixture
def template(stack):
    template_obj = Template.from_stack(stack)
    template_dict = template_obj.to_json()
    
    return template_obj

def test_lambda_function_created(template):
    template.has_resource_properties("AWS::Lambda::Function", {
        "FunctionName": "bulk_ingest_handler",
        "Handler": "index.handler",
        "Runtime": "python3.9",
        "MemorySize": 1024,
        "Timeout": 300
    })


def test_lambda_code_from_asset(template):
    template.has_resource_properties("AWS::Lambda::Function", {
        "Code": {
            "S3Bucket": Match.any_value(),
            "S3Key": Match.string_like_regexp(".*\.zip")
        }
    })

def test_lambda_environment_variables(template):
    # Get the template as a dictionary
    template_dict = template.to_json()
    
    # Find the Lambda function
    lambda_found = False
    for resource_id, resource in template_dict.get("Resources", {}).items():
        if (resource.get("Type") == "AWS::Lambda::Function" and 
            resource.get("Properties", {}).get("FunctionName") == "bulk_ingest_handler"):
            
            # Get environment variables
            env_vars = resource.get("Properties", {}).get("Environment", {}).get("Variables", {})
            
            # Check COLLECTION_ENDPOINT - should be a GetAtt reference to the collection endpoint
            collection_endpoint = env_vars.get("COLLECTION_ENDPOINT", {})
            assert isinstance(collection_endpoint, dict) and "Fn::GetAtt" in collection_endpoint, "COLLECTION_ENDPOINT should be a GetAtt reference"
            assert collection_endpoint["Fn::GetAtt"][0] == "ctcollection", "COLLECTION_ENDPOINT should reference ctcollection"
            
            # Check REGION - should be a reference to AWS::Region
            region = env_vars.get("REGION", {})
            assert isinstance(region, dict) and "Ref" in region, "REGION should be a Ref"
            assert region["Ref"] == "AWS::Region", "REGION should reference AWS::Region"
            
            # Check INDEX_NAME - should be a literal string "cwl"
            assert env_vars.get("INDEX_NAME") == "cwl", f"INDEX_NAME should be 'cwl', got: {env_vars.get('INDEX_NAME')}"
            
            lambda_found = True
            break
    
    assert lambda_found, "Lambda function with name 'bulk_ingest_handler' not found"

def test_lambda_iam_permissions(template):
    template.has_resource_properties("AWS::IAM::Policy", {
        "PolicyDocument": {
            "Statement": Match.array_with([
                Match.object_like({
                    "Action": "aoss:*",
                    "Effect": "Allow",
                    "Resource": "*"
                }),
                Match.object_like({
                    "Action": "logs:*",
                    "Effect": "Allow",
                    "Resource": "*"
                })
            ])
        }
    })
