
import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
from infra.graphql_api_construct.api_auth_construct import ApiAuthConstruct

@pytest.fixture
def app():
    return cdk.App()

@pytest.fixture
def stack(app):
    return cdk.Stack(app, "TestStack")

@pytest.fixture
def template(stack):
    construct = ApiAuthConstruct(
        stack, 
        "TestApiAuth",
        agent_id="test-agent-id",
        agent_alias_id="test-alias-id",
        region="us-east-1",
        account="123456789012",
        redirect_uri="https://example.com"
    )
    return Template.from_stack(stack)

def test_appsync_log_config(template):
    # Test if the AppSync API has the correct log configuration
    template.has_resource_properties(
        "AWS::AppSync::GraphQLApi",
        {
            "LogConfig": {
                "FieldLogLevel": "ALL",
                "ExcludeVerboseContent": False,
                "CloudWatchLogsRoleArn": {
                    "Fn::GetAtt": [
                        Match.string_like_regexp("ApiLogsRole*"),
                        "Arn"
                    ]
                }
            },
            "XrayEnabled": True
        }
    )

def test_appsync_log_role(template):
    # Test if the IAM role for AppSync logging is created with correct policies
    template.has_resource_properties(
        "AWS::IAM::Role",
        {
            "AssumeRolePolicyDocument": {
                "Statement": [
                    {
                        "Action": "sts:AssumeRole",
                        "Effect": "Allow",
                        "Principal": {
                            "Service": "appsync.amazonaws.com"
                        }
                    }
                ]
            },
            "Policies": [
                {
                    "PolicyDocument": {
                        "Statement": [
                            {
                                "Action": [
                                    "logs:CreateLogGroup",
                                    "logs:CreateLogStream",
                                    "logs:PutLogEvents"
                                ],
                                "Effect": "Allow",
                                "Resource": Match.any_value()
                            }
                        ]
                    },
                    "PolicyName": "CloudWatchLogsPolicy"
                }
            ]
        }
    )
