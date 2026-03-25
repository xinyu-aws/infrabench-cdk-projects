import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
from app import UrlShortenerStack

@pytest.fixture
def app():
    return cdk.App()

@pytest.fixture
def stack(app):
    return UrlShortenerStack(app, "TestUrlShortenerStack")

@pytest.fixture
def template(stack):
    return Template.from_stack(stack)

def test_dynamodb_table_created(template):
    template.resource_count_is("AWS::DynamoDB::Table", 1)
    template.has_resource_properties("AWS::DynamoDB::Table", {
        "KeySchema": [
            {
                "AttributeName": "id",
                "KeyType": "HASH"
            }
        ],
        "AttributeDefinitions": [
            {
                "AttributeName": "id",
                "AttributeType": "S"
            }
        ],
        "ProvisionedThroughput": {
            "ReadCapacityUnits": 10,
            "WriteCapacityUnits": 5
        }
    })

def test_lambda_function_created(template):
    template.resource_count_is("AWS::Lambda::Function", 1)
    template.has_resource_properties("AWS::Lambda::Function", {
        "Handler": "handler.main",
        "Runtime": "python3.7",
        "Timeout": 300
    })

def test_api_gateway_created(template):
    template.resource_count_is("AWS::ApiGateway::RestApi", 1)

def test_lambda_environment_variables(template):
    template.has_resource_properties("AWS::Lambda::Function", {
        "Environment": {
            "Variables": {
                "TABLE_NAME": Match.any_value()
            }
        }
    })

def test_lambda_dynamodb_permissions(template):
    template.has_resource_properties("AWS::IAM::Policy", {
        "PolicyDocument": {
            "Statement": Match.array_with([
                Match.object_like({
                    "Action": [
                        "dynamodb:BatchGetItem",
                        "dynamodb:GetRecords",
                        "dynamodb:GetShardIterator",
                        "dynamodb:Query",
                        "dynamodb:GetItem",
                        "dynamodb:Scan",
                        "dynamodb:ConditionCheckItem",
                        "dynamodb:BatchWriteItem",
                        "dynamodb:PutItem",
                        "dynamodb:UpdateItem",
                        "dynamodb:DeleteItem",
                        "dynamodb:DescribeTable"
                    ],
                    "Effect": "Allow",
                    "Resource": Match.any_value()
                })
            ])
        }
    })

def test_custom_domain_mapping(template):
    template.has_resource_properties("AWS::ApiGateway::DomainName", {
        "DomainName": "go.yourdomain.com"
    })
    template.has_resource_properties("AWS::Route53::RecordSet", {
        "Name": "go.yourdomain.com.",
        "Type": "A"
    })
