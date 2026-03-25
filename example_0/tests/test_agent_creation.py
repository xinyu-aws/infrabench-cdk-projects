import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
from stack import Agent

@pytest.fixture
def app():
    return cdk.App()

@pytest.fixture
def stack(app):
    return cdk.Stack(app, "TestStack")

@pytest.fixture
def template(stack):
    construct = Agent(
        stack,
        "TestAgent",
        action_groups=[],
        agent_name="TestAgentName",
        agent_description="Test Agent Description",
        foundation_model="anthropic.claude-v2",
        agent_instruction="Test Instruction"
    )
    return Template.from_stack(stack)

def test_agent_creation(template):
    # Test if the Bedrock agent is created
    template.resource_count_is("AWS::Bedrock::Agent", 1)

def test_agent_properties(template):
    # Test if the agent properties are set correctly
    template.has_resource_properties("AWS::Bedrock::Agent", {
        "AgentName": "TestAgentName",
        "Description": "Test Agent Description",
        "Instruction": "Test Instruction",
        "FoundationModel": "anthropic.claude-v2",
        "IdleSessionTTLInSeconds": 600,
        "AutoPrepare": True
    })

def test_agent_role(template):
    # Test if the agent role is set correctly
    template.has_resource_properties("AWS::Bedrock::Agent", {
        "AgentResourceRoleArn": {
            "Fn::GetAtt": [Match.string_like_regexp("Role*"), "Arn"]
        }
    })

def test_removal_policy(template):
    # Test if the removal policy is set to destroy
    template.has_resource(
        "AWS::Bedrock::Agent",
        {
            "DeletionPolicy": "Delete",
            "UpdateReplacePolicy": "Delete"
        }
    )

def test_action_groups(template):
    # Test that action groups are not set (empty list provided)
    template.has_resource_properties("AWS::Bedrock::Agent", {
        "ActionGroups": Match.absent()
    })

def test_agent_collaboration(template):
    # Test that agent collaboration is not set (no collaborators provided)
    template.has_resource_properties("AWS::Bedrock::Agent", {
        "AgentCollaboration": Match.absent(),
        "AgentCollaborators": Match.absent()
    })
