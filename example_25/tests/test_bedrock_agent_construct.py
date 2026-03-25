
import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
from bedrock_agent_construct import BedrockAgentConstruct

@pytest.fixture
def app():
    return cdk.App()

@pytest.fixture
def stack(app):
    return cdk.Stack(app, "TestStack")

@pytest.fixture
def template(stack):
    construct = BedrockAgentConstruct(
        stack,
        "TestBedrockAgent",
        agent_name="TestAgent",
        agent_alias_name="TestAlias",
        agent_model_id="anthropic.claude-v2",
        agent_description="Test Bedrock Agent"
    )
    return Template.from_stack(stack)

def test_bedrock_agent_action_groups(template):
    # Test the presence of two action groups
    template.resource_count_is("AWS::Bedrock::Agent", 1)
    template.has_resource_properties("AWS::Bedrock::Agent", {
        "ActionGroups": [
            {
                "ActionGroupExecutor": {
                    "Lambda": {
                        "Fn::GetAtt": [Match.string_like_regexp("TestBedrockAgentAgentGroupLambda.*"), "Arn"]
                    }
                },
                "FunctionSchema": {
                    "Functions": [
                        {
                            "Name": "get_current_temperature",
                            "Parameters": {
                                "city": {
                                    "Type": "string",
                                    "Required": True
                                }
                            }
                        },
                        {
                            "Name": "get_tomorrows_temperature",
                            "Parameters": {
                                "city": {
                                    "Type": "string",
                                    "Required": True
                                }
                            }
                        }
                    ]
                }
            }
        ]
    })

    # Test that action groups are linked to the Lambda function
    template.has_resource_properties("AWS::Lambda::Permission", {
        "Action": "lambda:InvokeFunction",
        "Principal": "bedrock.amazonaws.com",
        "SourceArn": {"Fn::GetAtt": Match.any_value()}
    })
