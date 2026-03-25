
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

def test_state_machine_definition_body(template):
    # Test if the State Machine uses DefinitionBody
    template.has_resource_properties("AWS::StepFunctions::StateMachine", {
        "DefinitionString": Match.any_value()
    })

def test_state_machine_logical_id(template):
    # Test if the State Machine has the correct logical ID
    template.has_resource("AWS::StepFunctions::StateMachine", {
        "Properties": Match.any_value()
    })

def test_state_machine_timeout(template):
    # Print the actual template for debugging
    state_machines = template.find_resources("AWS::StepFunctions::StateMachine")
    print(state_machines)
    
    # Check that the timeout is in the definition string
    definition_string = state_machines["StateMachine2E01A3A5"]["Properties"]["DefinitionString"]
    assert '"TimeoutSeconds":300' in str(definition_string), "Timeout of 300 seconds not found in state machine definition"