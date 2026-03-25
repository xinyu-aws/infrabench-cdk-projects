import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
from datetime import datetime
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

def test_bedrock_agent_created(template):
    template.resource_count_is("AWS::Bedrock::Agent", 1)

def test_bedrock_agent_properties(template):
    template.has_resource_properties("AWS::Bedrock::Agent", {
        "AgentName": "TestAgent",
        "AutoPrepare": True,
        "Description": Match.string_like_regexp(r".*\d{4}[-/]\d{2}[-/]\d{2}.*\d{2}:\d{2}.*"), 
        "FoundationModel": "anthropic.claude-v2",
        "IdleSessionTTLInSeconds": 1800,
        "KnowledgeBases": Match.exact([]),
        "Instruction": "You are an AI agent, specialized in giving current weather",
        "AgentResourceRoleArn": {
            "Fn::GetAtt": [Match.string_like_regexp("TestBedrockAgentAgentRole.*"), "Arn"]
        }
    })

def test_action_group_configuration(template):
    template.has_resource_properties("AWS::Bedrock::Agent", {
        "ActionGroups": [
            {
                "ActionGroupName": "TemperatureActionGroup",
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
