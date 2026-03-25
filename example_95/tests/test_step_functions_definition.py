
import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
from stepfunctions.stepfunctions_stack import JobPollerStack

@pytest.fixture
def app():
    return cdk.App()

@pytest.fixture
def stack(app):
    return JobPollerStack(app, "TestStack")

@pytest.fixture
def template(stack):
    return Template.from_stack(stack)

def test_state_machine_created(template):
    # Test if the State Machine is created
    template.resource_count_is("AWS::StepFunctions::StateMachine", 1)

def test_state_machine_definition(template):
    # Test the structure of the State Machine definition
    template.has_resource_properties("AWS::StepFunctions::StateMachine", {
        "DefinitionString": {
            "Fn::Join": ["", [
                Match.string_like_regexp('.*"States":\\{"Submit Job".*'),
                {"Ref": "AWS::Partition"},
                Match.string_like_regexp('.*:states:::lambda:invoke.*'),
                {"Fn::GetAtt": Match.array_with([Match.string_like_regexp("^submitLambda.*"), "Arn"])},
                Match.string_like_regexp('.*"Wait 30 Seconds".*'),
                {"Ref": "AWS::Partition"},
                Match.string_like_regexp('.*:states:::lambda:invoke.*'),
                {"Fn::GetAtt": Match.array_with([Match.string_like_regexp("^statusLambda.*"), "Arn"])},
                Match.string_like_regexp('.*"Job Complete\\?".*"Fail".*"Succeeded".*')
            ]]
        }
    })